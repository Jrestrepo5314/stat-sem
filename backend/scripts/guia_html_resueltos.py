"""Guía en HTML (un solo archivo) con los ejemplos resueltos: el caso, cómo hacerlo en la app, los resultados que da
la app, la interpretación, el párrafo APA y los ejercicios. Usa las bases ya generadas en la carpeta de ejemplos y las
mismas funciones de la app, así que coincide con las soluciones en PDF.

    python scripts/guia_html_resueltos.py "<OneDrive>\\DatosEjemplos\\ejemplos-resueltos" "<OneDrive>\\DatosEjemplos\\GUIA_ejemplos_resueltos.html"
"""
from __future__ import annotations

import html
import os
import sys
import tempfile
from collections import OrderedDict
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
os.environ.setdefault("STATSEM_DATOS", tempfile.mkdtemp(prefix="statsem_guia_"))

import generar_resueltos as G  # noqa: E402
from resueltos_ejemplos2 import EJEMPLOS2  # noqa: E402
from app import transformar as TR  # noqa: E402
from app.almacen import Dataset  # noqa: E402
from app.analisis import CALCULADORAS, PROCEDIMIENTOS  # noqa: E402
from app.io_datos import leer_archivo  # noqa: E402

E = html.escape
ORDEN_TEMAS = ["Escala", "Estadísticos descriptivos", "Comparar medias", "Modelo lineal general", "Pruebas no paramétricas",
               "Correlaciones", "Regresión", "Reducción de dimensiones", "Clasificar", "Pronósticos", "SEM", "Bayes y simulación"]


def celda(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, int):
        return f"{v:,}"
    return E(str(v))


def tabla_html(b, omitir):
    if any(b.titulo.startswith(o) for o in omitir):
        return ""
    cab = "".join(f"<th>{E(str(c))}</th>" for c in b.columnas)
    filas = "".join("<tr>" + "".join(f"<td>{celda(v)}</td>" for v in f) + "</tr>" for f in b.filas)
    notas = "".join(f"<p class='nota'>{E(n)}</p>" for n in b.notas)
    return f"<div class='bloque'><h5>{E(b.titulo)}</h5><div class='tabla'><table><thead><tr>{cab}</tr></thead><tbody>{filas}</tbody></table></div>{notas}</div>"


def salida_html(s, omitir):
    partes = []
    for b in s.bloques:
        if b.tipo == "tabla":
            partes.append(tabla_html(b, omitir))
        elif b.tipo == "texto" and not b.texto.startswith("Referencias:"):
            partes.append(f"<p class='{'aviso' if b.nivel == 'aviso' else 'texto-app'}'>{E(b.texto)}</p>")
        elif b.tipo == "figura":         # la figura de la app va dibujada (es un SVG)
            notas = "".join(f"<p class='nota'>{E(n)}</p>" for n in b.notas)
            partes.append(f"<div class='bloque'><h5>{E(b.titulo)}</h5><div class='dibujo'>{b.svg}</div>{notas}</div>")
        elif b.tipo == "grafo":
            partes.append(f"<p class='figura'>En la app aparece aquí: {E(b.titulo)}</p>")
    return "".join(partes)


def resultados_de(ej, carpeta):
    ds = None
    if ej.get("archivo"):
        df, vs = leer_archivo(carpeta / ej["carpeta"] / ej["archivo"])
        ds = Dataset("guia", ej["archivo"], df, vs)
    res = OrderedDict()
    for clave, proc, params in ej["corridas"]:
        if proc == "calcular_variable":
            res[clave] = TR.calcular_variable(ds, **params)
        elif proc in CALCULADORAS:
            res[clave] = CALCULADORAS[proc](**params)
        else:
            res[clave] = PROCEDIMIENTOS[proc](ds, **params)
    variables = leer_archivo(carpeta / ej["carpeta"] / ej["archivo"])[1] if ej.get("archivo") else None
    return res, variables


def ruta_menu(proc):
    from re import findall
    ts = (RAIZ.parent / "frontend" / "src" / "procedimientos.ts").read_text(encoding="utf-8")
    for clave, titulo, menu in findall(r"clave: '([a-z_]+)', titulo: '([^']*)', menu: '([^']*)'", ts):
        if clave == proc:
            return f"Analizar → {menu} → {titulo}"
    return "SEM → Construir un modelo" if proc == "sem" else ""


WEB: dict = {}          # en modo web: {"url": ..., "slugs": {titulo: slug}}
APP = {"activo": False}  # en modo app: la guía vive dentro de la app y resuelve los enlaces con /api/resueltos


def seccion(i, ej, carpeta_rel, res, variables):
    ancla = ej["carpeta"]
    enlaces = []
    slug = WEB.get("slugs", {}).get(ej["titulo"]) if WEB else None
    if APP["activo"]:
        enlaces.append("<button type='button' class='abrir-app'>Abrir este ejemplo en la app</button>")
        if ej.get("archivo"):
            enlaces.append(f"<a class='enl-datos' href='#'>Descargar la base ({E(ej['archivo'])})</a>")
        enlaces.append("<a class='enl-solucion' href='#'>Descargar la solución en PDF</a>")
    elif WEB and slug:
        base = WEB["url"]
        if ej.get("archivo"):
            enlaces.append(f"<a href='{base}/api/resueltos/{slug}/datos' target='_blank' rel='noopener'>Descargar la base ({E(ej['archivo'])})</a>")
        enlaces.append(f"<a href='{base}/api/resueltos/{slug}/solucion' target='_blank' rel='noopener'>Descargar la solución en PDF</a>")
    else:
        if ej.get("archivo"):
            enlaces.append(f"<a href='{E(carpeta_rel)}/{E(ej['carpeta'])}/{E(ej['archivo'])}'>Base: {E(ej['archivo'])}</a>")
        enlaces.append(f"<a href='{E(carpeta_rel)}/{E(ej['carpeta'])}/Solucion_{E(ej['carpeta'])}.pdf'>Solución en PDF</a>")
    if variables:
        filas = "".join(f"<tr><td><code>{E(v.nombre)}</code></td><td>{E(v.etiqueta)}</td><td>{E('; '.join(f'{k} = {l}' for k, l in v.etiquetas_valores.items()))}</td></tr>" for v in variables)
        datos = f"<details><summary>Variables de la base ({len(variables)})</summary><div class='tabla'><table><thead><tr><th>Variable</th><th>Etiqueta</th><th>Valores</th></tr></thead><tbody>{filas}</tbody></table></div></details>"
    else:
        filas = "".join(f"<tr><td>{E(c)}</td><td><pre>{E(v)}</pre></td></tr>" for c, v in ej["entradas"])
        datos = f"<p>No usa una base de datos: los valores se escriben en la calculadora.</p><div class='tabla'><table><thead><tr><th>Campo</th><th>Valor</th></tr></thead><tbody>{filas}</tbody></table></div>"
    pasos = "".join(f"<li>{E(p)}</li>" for p in ej["pasos"])
    sintaxis = f"<p>Sintaxis del modelo:</p><pre>{E(ej['sintaxis'])}</pre>" if ej.get("sintaxis") else ""
    titulos = ej.get("titulos_corridas", {})
    resultados = ""
    for clave, s in res.items():
        if clave == "transformar":
            continue
        if titulos.get(clave):
            resultados += f"<h4 class='corrida'>{E(titulos[clave])}</h4>"
        resultados += salida_html(s, ej.get("omitir", []))
    interp = "".join(f"<p>{E(t)}</p>" for t in ej["interpretar"](res))
    apa = ej["apa"](res)
    practica = "".join(f"<li>{E(t)}</li>" for t in ej["practica"])
    caso = "".join(f"<p>{E(t)}</p>" for t in ej["caso"])
    return f"""
<section class="ejemplo" id="{ancla}" data-titulo="{E(ej['titulo'])}" data-buscar="{E((ej['titulo'] + ' ' + ej['tema'] + ' ' + ej['corta']).lower())}">
  <header><span class="num">{i:02d}</span><div><h2>{E(ej['titulo'])}</h2>
  <p class="meta"><span class="chip">{E(ej['tema'])}</span> {E(ruta_menu(ej['procedimiento']))}</p>
  <p class="enlaces">{('' if APP['activo'] else ' · ').join(enlaces)}</p></div></header>
  <h3>1. El caso</h3>{caso}{datos}
  <h3>2. Cómo hacerlo en la app</h3><ol>{pasos}</ol>{sintaxis}
  <h3>3. Lo que muestra la app</h3>
  <details class="resultados"><summary>Ver las tablas de resultados</summary>{resultados}</details>
  <h3>4. Cómo se interpreta</h3>{interp}
  <h3>5. Cómo reportarlo (APA)</h3>
  <div class="apa"><p>{E(apa)}</p><button class="copiar" type="button">Copiar</button></div>
  <h3>6. Para practicar</h3><ul>{practica}</ul>
  <p class="arriba"><a href="#indice">↑ Volver al índice</a></p>
</section>"""


CSS = """
:root{--fondo:#f7f6f2;--papel:#fff;--tinta:#1f2937;--suave:#4b5563;--linea:#e5e1d8;--acento:#1f5f8b;--chip:#e8f0f7;--aviso:#92400e;--aviso-fondo:#fff7e6;--apa:#f1f6ee}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--fondo:#121722;--papel:#1b2231;--tinta:#e7ecf3;--suave:#aab4c3;--linea:#2c3546;--acento:#7cb7e6;--chip:#23324a;--aviso:#f4c27a;--aviso-fondo:#2b2414;--apa:#1e2a1f;color-scheme:dark}}
:root[data-theme="dark"]{--fondo:#121722;--papel:#1b2231;--tinta:#e7ecf3;--suave:#aab4c3;--linea:#2c3546;--acento:#7cb7e6;--chip:#23324a;--aviso:#f4c27a;--aviso-fondo:#2b2414;--apa:#1e2a1f;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--fondo);color:var(--tinta);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:980px;margin:0 auto;padding-block:24px 80px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
.ejemplo>*{min-width:0}
h1{font-size:30px;margin:8px 0}h2{font-size:21px;margin:0}h3{font-size:16px;margin:22px 0 6px;color:var(--acento)}h4.corrida{margin:16px 0 4px}h5{margin:12px 0 4px;font-size:14px}
.intro{color:var(--suave)}.aviso-gen{background:var(--aviso-fondo);color:var(--aviso);padding:10px 12px;border-radius:6px;font-size:14px}
#buscar{width:100%;padding:10px 12px;font-size:16px;border:1px solid var(--linea);border-radius:6px;background:var(--papel);color:var(--tinta);margin:12px 0}
.indice{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:4px 24px;margin:0 0 16px}
.indice h4{grid-column:1/-1;margin:14px 0 2px;color:var(--acento)}.indice a{color:var(--tinta);text-decoration:none;display:block;padding:2px 0}.indice a:hover{color:var(--acento)}
.ejemplo{scroll-margin-top:64px;background:var(--papel);border:1px solid var(--linea);border-radius:10px;padding:20px;margin:24px 0}
.ejemplo header{display:flex;gap:14px;align-items:flex-start}.num{font-size:28px;font-weight:700;color:var(--acento);line-height:1}
.meta{margin:4px 0;color:var(--suave);font-size:14px}.chip{background:var(--chip);border-radius:10px;padding:1px 9px;font-size:12px;margin-right:6px}
.enlaces{margin:2px 0;font-size:14px}a{color:var(--acento)}
.tabla{overflow-x:auto}table{border-collapse:collapse;font-size:13px;margin:4px 0;width:100%}th,td{border:1px solid var(--linea);padding:4px 7px;text-align:left;vertical-align:top}th{background:var(--chip)}
.nota{font-size:12.5px;color:var(--suave);margin:2px 0;font-style:italic}.aviso{color:var(--aviso);background:var(--aviso-fondo);padding:6px 10px;border-radius:6px;font-size:14px}
.texto-app{font-size:14px;color:var(--suave)}.figura{font-size:13px;font-style:italic;color:var(--suave)}.dibujo svg{max-width:100%;height:auto}
details{margin:8px 0}summary{cursor:pointer;color:var(--acento);font-weight:600}
pre{background:var(--fondo);padding:8px 10px;border-radius:6px;overflow-x:auto;font-size:13px;white-space:pre-wrap;margin:4px 0}code{font-size:13px}
.apa{background:var(--apa);border-radius:8px;padding:10px 14px;position:relative}.apa p{margin:0 64px 0 0}
.copiar{position:absolute;top:8px;right:8px;border:1px solid var(--linea);background:var(--papel);color:var(--tinta);border-radius:5px;padding:3px 9px;cursor:pointer;font-size:13px}
.arriba{text-align:right;font-size:13px;margin:12px 0 0}.oculto{display:none}
.barra-app{position:sticky;top:0;z-index:5;background:var(--papel);border-bottom:1px solid var(--linea);padding:8px max(16px,env(safe-area-inset-left,0px));display:flex;gap:12px;align-items:center}
.barra-app a,.barra-app button{font:inherit}.volver{background:var(--acento);color:var(--papel);border:none;border-radius:6px;padding:6px 12px;cursor:pointer;text-decoration:none;font-weight:600}
.abrir-app{background:var(--acento);color:var(--papel);border:none;border-radius:6px;padding:4px 10px;cursor:pointer;font:inherit;font-size:14px}
.enlaces{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}
@media print{details{display:block}details>summary{display:none}details>*{display:block}.copiar,#buscar,.arriba{display:none}.ejemplo{break-inside:auto;border:none;padding:0}}
@media (max-width:600px){.ejemplo{padding:14px}.apa p{margin:0 0 30px 0}h1{font-size:24px}}
"""

JS_APP = """
const enMarco = window.parent !== window;
const barra = document.querySelector('.barra-app .volver');
if (barra) { if (enMarco) { barra.addEventListener('click', (e) => { e.preventDefault(); window.parent.postMessage({ tipo: 'statsem-cerrar-guia' }, location.origin) }) } else { barra.textContent = '← Ir a la app'; barra.href = '/' } }
fetch('/api/resueltos').then((r) => r.json()).then((lista) => {
  const porTitulo = Object.fromEntries(lista.map((e) => [e.titulo, e.slug]));
  document.querySelectorAll('.ejemplo').forEach((s) => {
    const slug = porTitulo[s.dataset.titulo];
    const d = s.querySelector('.enl-datos'), so = s.querySelector('.enl-solucion'), b = s.querySelector('.abrir-app');
    if (!slug) { [d, so, b].forEach((x) => x && x.classList.add('oculto')); return }
    if (d) d.href = '/api/resueltos/' + slug + '/datos';
    if (so) so.href = '/api/resueltos/' + slug + '/solucion';
    if (b) b.addEventListener('click', () => { if (enMarco) window.parent.postMessage({ tipo: 'statsem-abrir-resuelto', titulo: s.dataset.titulo }, location.origin); else location.href = '/?resuelto=' + encodeURIComponent(slug) });
  });
}).catch(() => {});
const pedido = new URLSearchParams(location.search).get('titulo');
if (pedido) { const s = [...document.querySelectorAll('.ejemplo')].find((x) => x.dataset.titulo === pedido); if (s) setTimeout(() => s.scrollIntoView(), 50) }
"""

JS = """
document.querySelectorAll('.copiar').forEach(b=>b.addEventListener('click',async()=>{const t=b.parentElement.querySelector('p').innerText;try{await navigator.clipboard.writeText(t)}catch(e){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()}b.textContent='Copiado ✓';setTimeout(()=>b.textContent='Copiar',2000)}));
const plano=s=>s.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');
document.getElementById('buscar').addEventListener('input',e=>{const q=plano(e.target.value.trim());document.querySelectorAll('.ejemplo').forEach(s=>s.classList.toggle('oculto',q&&!plano(s.dataset.buscar).includes(q)));document.querySelectorAll('.indice a').forEach(a=>{const s=document.getElementById(a.getAttribute('href').slice(1));a.classList.toggle('oculto',s.classList.contains('oculto'))})});
"""


def main(carpeta: Path, salida: Path) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ejemplos = G.EJEMPLOS + EJEMPLOS2
    carpeta_rel = os.path.relpath(carpeta, salida.parent).replace("\\", "/")
    secciones, por_tema = [], OrderedDict((t, []) for t in ORDEN_TEMAS)
    for i, ej in enumerate(ejemplos, 1):
        res, variables = resultados_de(ej, carpeta)
        secciones.append(seccion(i, ej, carpeta_rel, res, variables))
        por_tema.setdefault(ej["tema"], []).append((i, ej))
        print("listo", i, ej["carpeta"])
    indice = "".join(f"<h4>{E(t)}</h4>" + "".join(f"<a href='#{e['carpeta']}'>{i:02d}. {E(e['titulo'])}</a>" for i, e in lista) for t, lista in por_tema.items() if lista)
    cuerpo = f"""<main>
<p class="intro">Estadística · SEM · <a href="https://sem.jarestrepo.com" target="_blank" rel="noopener">sem.jarestrepo.com</a> (edición libre) y <a href="https://sem.xviaudeacademia.com" target="_blank" rel="noopener">sem.xviaudeacademia.com</a> (edición institucional)</p>
<h1>Ejemplos resueltos: cómo hacerlos en la app y cómo leer los resultados</h1>
<p class="intro">{len(ejemplos)} ejemplos. Cada uno trae el caso, los pasos en la app, las tablas que da la app (las mismas que obtendrá al repetirlo), la interpretación, un párrafo listo para copiar en estilo APA y ejercicios. En la app están en Archivo → Ejemplos resueltos: al abrir uno, el análisis aparece con las variables ya puestas.</p>
<p class="aviso-gen">Las bases son simuladas con fines didácticos: no describen empresas ni personas reales. En la edición libre, algunos análisis (los marcados como institucionales en el menú) solo se pueden abrir en la edición institucional; la base y la solución sí se descargan en las dos.</p>
<input id="buscar" type="search" placeholder="Buscar: Lawshe, regresión, Bayes, normalidad, interacción…" aria-label="Buscar ejemplos">
<nav class="indice" id="indice">{indice}</nav>
{''.join(secciones)}
<p class="intro">Generado el {date.today().isoformat()} con las funciones de la app. Cite la aplicación: Restrepo-Morales, J. A. (2026). Estadística · SEM. https://doi.org/10.5281/zenodo.24600176</p>
</main><script>{JS}</script>"""
    if APP["activo"]:
        barra = '<div class="barra-app"><a class="volver" href="#">← Volver a la app</a><span class="intro">Guía de ejemplos resueltos</span></div>'
        doc = (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
               f"<title>Guía de ejemplos resueltos · Estadística SEM</title><style>{CSS}</style></head><body>{barra}{cuerpo}<script>{JS_APP}</script></body></html>")
    elif WEB:
        doc = ('<title>Ejemplos resueltos SEM</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
               f"<style>{CSS}</style>\n{cuerpo}")
    else:
        doc = (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
               f"<title>Ejemplos resueltos · Estadística SEM</title><style>{CSS}</style></head><body>{cuerpo}</body></html>")
    salida.write_text(doc, encoding="utf-8")
    print(f"guía: {salida} ({salida.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    APP["activo"] = "--app" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    web = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--web=")), None)
    if web:
        import httpx
        WEB["url"] = web.rstrip("/")
        WEB["slugs"] = {e["titulo"]: e["slug"] for e in httpx.get(f"{WEB['url']}/api/resueltos", timeout=60).json()}
    main(Path(args[0]), Path(args[1]))
