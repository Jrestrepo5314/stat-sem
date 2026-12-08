"""Gráficos estadísticos: histograma con curva normal, diagrama de caja y gráfico Q-Q normal.

El servidor entrega cada figura como un SVG ya dibujado (sin librerías de gráficos): la pantalla lo muestra tal cual y
la exportación a HTML lo lleva incrustado. Los cálculos son los del capítulo 2 del libro: cuartiles, rango
intercuartílico y vallas a 1.5 veces el rango para marcar los valores atípicos.
"""
from __future__ import annotations

import math
from html import escape

import numpy as np
import pandas as pd
from scipy import stats

from ..almacen import Dataset
from ..formato import etiqueta, etiqueta_valor, tabla, texto
from ..modelos import BloqueFigura, Salida

AZUL, GRIS, ROJO, TINTA = "#2b6ca3", "#8a96a3", "#c0392b", "#1f2933"
ANCHO, ALTO = 640, 380
MI, MD, MS, MB = 62, 18, 16, 48          # márgenes: izquierdo, derecho, superior, inferior


def _n(x: float) -> str:
    """Número de un eje: sin ceros de más y con coma decimal, como el resto de la salida."""
    if abs(x) >= 1e6 or (0 < abs(x) < 1e-3):
        return f"{x:.2e}"
    return f"{x:.3f}".rstrip("0").rstrip(".") or "0"


def _marcas(lo: float, hi: float, n: int = 6) -> list[float]:
    """Marcas «redondas» (1, 2 o 5 por una potencia de diez) entre lo y hi."""
    if not math.isfinite(lo) or not math.isfinite(hi) or hi <= lo:
        return [lo]
    paso_bruto = (hi - lo) / max(n, 1)
    pot = 10 ** math.floor(math.log10(paso_bruto))
    paso = next(m * pot for m in (1, 2, 5, 10) if m * pot >= paso_bruto)
    k0 = math.ceil(lo / paso - 1e-9)
    return [round(k * paso, 10) for k in range(k0, int(math.floor(hi / paso + 1e-9)) + 1)]


class _Lienzo:
    """Un SVG con ejes: convierte datos en pixeles y acumula las piezas."""

    def __init__(self, x0: float, x1: float, y0: float, y1: float, titulo_x: str, titulo_y: str, categorias: list[str] | None = None):
        if x1 <= x0:
            x0, x1 = x0 - 0.5, x1 + 0.5
        if y1 <= y0:
            y0, y1 = y0 - 0.5, y1 + 0.5
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.p: list[str] = []
        self.p.append(f'<rect x="0" y="0" width="{ANCHO}" height="{ALTO}" fill="#ffffff"/>')
        for v in _marcas(y0, y1):
            y = self.py(v)
            self.p.append(f'<line x1="{MI}" y1="{y:.1f}" x2="{ANCHO - MD}" y2="{y:.1f}" stroke="#e3e8ee" stroke-width="1"/>')
            self.p.append(f'<text x="{MI - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="{TINTA}">{_n(v)}</text>')
        if categorias is None:
            for v in _marcas(x0, x1, 7):
                x = self.px(v)
                self.p.append(f'<line x1="{x:.1f}" y1="{ALTO - MB}" x2="{x:.1f}" y2="{ALTO - MB + 4}" stroke="{TINTA}" stroke-width="1"/>')
                self.p.append(f'<text x="{x:.1f}" y="{ALTO - MB + 17}" text-anchor="middle" font-size="11" fill="{TINTA}">{_n(v)}</text>')
        else:
            for i, c in enumerate(categorias):
                corto = c if len(c) <= 22 else c[:21] + "…"
                self.p.append(f'<text x="{self.px(i + 1):.1f}" y="{ALTO - MB + 17}" text-anchor="middle" font-size="11" fill="{TINTA}">{escape(corto)}</text>')
        self.p.append(f'<line x1="{MI}" y1="{ALTO - MB}" x2="{ANCHO - MD}" y2="{ALTO - MB}" stroke="{TINTA}" stroke-width="1"/>')
        self.p.append(f'<line x1="{MI}" y1="{MS}" x2="{MI}" y2="{ALTO - MB}" stroke="{TINTA}" stroke-width="1"/>')
        self.p.append(f'<text x="{(MI + ANCHO - MD) / 2:.0f}" y="{ALTO - 8}" text-anchor="middle" font-size="12" fill="{TINTA}">{escape(titulo_x)}</text>')
        self.p.append(f'<text x="14" y="{(MS + ALTO - MB) / 2:.0f}" text-anchor="middle" font-size="12" fill="{TINTA}" '
                      f'transform="rotate(-90 14 {(MS + ALTO - MB) / 2:.0f})">{escape(titulo_y)}</text>')

    def px(self, x: float) -> float:
        return MI + (x - self.x0) / (self.x1 - self.x0) * (ANCHO - MI - MD)

    def py(self, y: float) -> float:
        return ALTO - MB - (y - self.y0) / (self.y1 - self.y0) * (ALTO - MS - MB)

    def svg(self, descripcion: str) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {ALTO}" width="{ANCHO}" height="{ALTO}" '
                f'role="img" aria-label="{escape(descripcion, quote=True)}" font-family="Segoe UI, Arial, sans-serif">'
                f'<title>{escape(descripcion)}</title>{"".join(self.p)}</svg>')


def _clases(s: pd.Series) -> int:
    """Número de clases por la regla de Sturges, entre 5 y 20."""
    return int(min(20, max(5, math.ceil(1 + math.log2(len(s))))))


def svg_histograma(s: pd.Series, nombre: str) -> str:
    cuentas, bordes = np.histogram(s, bins=_clases(s))
    ancho = bordes[1] - bordes[0]
    media, de = s.mean(), s.std(ddof=1)
    techo = max(cuentas.max(), (len(s) * ancho * stats.norm.pdf(media, media, de)) if de > 0 else 0) * 1.08
    lz = _Lienzo(bordes[0], bordes[-1], 0, techo, nombre, "Frecuencia")
    for c, a, b in zip(cuentas, bordes[:-1], bordes[1:]):
        x, w = lz.px(a), lz.px(b) - lz.px(a)
        lz.p.append(f'<rect x="{x + 1:.1f}" y="{lz.py(c):.1f}" width="{max(w - 2, 1):.1f}" height="{lz.py(0) - lz.py(c):.1f}" fill="{AZUL}" rx="2">'
                    f'<title>{_n(a)} a {_n(b)}: {int(c)} casos</title></rect>')
    if de > 0:      # curva normal con la media y la desviación de la muestra, a la escala de las frecuencias
        xs = np.linspace(bordes[0], bordes[-1], 120)
        pts = " ".join(f"{lz.px(x):.1f},{lz.py(len(s) * ancho * stats.norm.pdf(x, media, de)):.1f}" for x in xs)
        lz.p.append(f'<polyline points="{pts}" fill="none" stroke="{ROJO}" stroke-width="2"/>')
    return lz.svg(f"Histograma de {nombre} con la curva normal de su media y su desviación")


def _caja(s: pd.Series) -> dict:
    q1, q2, q3 = s.quantile(0.25), s.quantile(0.5), s.quantile(0.75)
    iqr = q3 - q1
    vi, vs = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    dentro = s[(s >= vi) & (s <= vs)]
    return {"q1": q1, "q2": q2, "q3": q3, "iqr": iqr, "valla_inf": vi, "valla_sup": vs,
            "bigote_inf": dentro.min() if len(dentro) else q1, "bigote_sup": dentro.max() if len(dentro) else q3,
            "atipicos": s[(s < vi) | (s > vs)]}


def svg_cajas(series: list[tuple[str, pd.Series]], nombre: str, titulo_x: str) -> str:
    todos = pd.concat([s for _, s in series])
    margen = (todos.max() - todos.min()) * 0.06 or 1
    lz = _Lienzo(0.4, len(series) + 0.6, todos.min() - margen, todos.max() + margen, titulo_x, nombre, [n for n, _ in series])
    medio = (lz.px(2) - lz.px(1)) * 0.28 if len(series) > 1 else 70
    medio = min(medio, 70)
    for i, (rotulo, s) in enumerate(series, 1):
        c, x = _caja(s), lz.px(i)
        lz.p.append(f'<line x1="{x:.1f}" y1="{lz.py(c["bigote_sup"]):.1f}" x2="{x:.1f}" y2="{lz.py(c["q3"]):.1f}" stroke="{TINTA}" stroke-width="1.5"/>')
        lz.p.append(f'<line x1="{x:.1f}" y1="{lz.py(c["q1"]):.1f}" x2="{x:.1f}" y2="{lz.py(c["bigote_inf"]):.1f}" stroke="{TINTA}" stroke-width="1.5"/>')
        for b in ("bigote_sup", "bigote_inf"):
            lz.p.append(f'<line x1="{x - medio / 2:.1f}" y1="{lz.py(c[b]):.1f}" x2="{x + medio / 2:.1f}" y2="{lz.py(c[b]):.1f}" stroke="{TINTA}" stroke-width="1.5"/>')
        lz.p.append(f'<rect x="{x - medio:.1f}" y="{lz.py(c["q3"]):.1f}" width="{2 * medio:.1f}" height="{max(lz.py(c["q1"]) - lz.py(c["q3"]), 1):.1f}" '
                    f'fill="#cfe0f0" stroke="{AZUL}" stroke-width="1.5"><title>{escape(rotulo)}: Q1 {_n(c["q1"])}, mediana {_n(c["q2"])}, Q3 {_n(c["q3"])}</title></rect>')
        lz.p.append(f'<line x1="{x - medio:.1f}" y1="{lz.py(c["q2"]):.1f}" x2="{x + medio:.1f}" y2="{lz.py(c["q2"]):.1f}" stroke="{TINTA}" stroke-width="2.5"/>')
        for v in c["atipicos"]:
            lz.p.append(f'<circle cx="{x:.1f}" cy="{lz.py(v):.1f}" r="4" fill="#ffffff" stroke="{ROJO}" stroke-width="1.5"><title>Atípico: {_n(v)}</title></circle>')
    return lz.svg(f"Diagrama de caja de {nombre}")


def svg_qq(s: pd.Series, nombre: str, titulo_y: str = "Valor observado") -> str:
    """Q-Q normal: cuantiles teóricos (posiciones de Blom) contra los valores observados, con la recta de la normal."""
    y = np.sort(s.values.astype(float))
    n = len(y)
    z = stats.norm.ppf((np.arange(1, n + 1) - 0.375) / (n + 0.25))
    media, de = y.mean(), y.std(ddof=1)
    my = (y.max() - y.min()) * 0.06 or 1
    lz = _Lienzo(z.min() - 0.2, z.max() + 0.2, min(y.min(), media + de * (z.min() - 0.2)) - my, max(y.max(), media + de * (z.max() + 0.2)) + my,
                 "Cuantil teórico de la normal (Z)", titulo_y)
    lz.p.append(f'<line x1="{lz.px(lz.x0):.1f}" y1="{lz.py(media + de * lz.x0):.1f}" x2="{lz.px(lz.x1):.1f}" y2="{lz.py(media + de * lz.x1):.1f}" stroke="{ROJO}" stroke-width="2"/>')
    for a, b in zip(z, y):
        lz.p.append(f'<circle cx="{lz.px(a):.1f}" cy="{lz.py(b):.1f}" r="3.2" fill="{AZUL}" fill-opacity="0.75"/>')
    return lz.svg(f"Gráfico Q-Q normal de {nombre}: si los puntos siguen la recta, la distribución se parece a la normal")


def svg_pendientes(nombre_x: str, nombre_y: str, nombre_m: str, lineas: list[tuple[float, float]], x0: float, x1: float,
                   titulo_x: str, titulo_y: str) -> str:
    """Pendientes simples: una recta por nivel del moderador (bajo, en la media, alto). Cada recta se da por su altura
    en x0 y en x1. Las tres se distinguen por el color y también por el trazo, para que se lean en blanco y negro."""
    ys = [y for par in lineas for y in par]
    rango = (max(ys) - min(ys)) or 1.0
    lz = _Lienzo(x0, x1, min(ys) - rango * 0.08, max(ys) + rango * 0.26, titulo_x, titulo_y)    # arriba queda sitio para la leyenda
    estilos = ((ROJO, "7 5", "bajo (−1 DT)"), (GRIS, "2 4", "en la media"), (AZUL, "", "alto (+1 DT)"))
    corto = nombre_m if len(nombre_m) <= 16 else nombre_m[:15] + "…"
    paso = (ANCHO - MI - MD) / 3
    for i, ((ya, yb), (color, trazo, rotulo)) in enumerate(zip(lineas, estilos)):
        guion = f' stroke-dasharray="{trazo}"' if trazo else ""
        lz.p.append(f'<line x1="{lz.px(x0):.1f}" y1="{lz.py(ya):.1f}" x2="{lz.px(x1):.1f}" y2="{lz.py(yb):.1f}" stroke="{color}" stroke-width="2.5"{guion}/>')
        for x, y in ((x0, ya), (x1, yb)):
            lz.p.append(f'<circle cx="{lz.px(x):.1f}" cy="{lz.py(y):.1f}" r="3.5" fill="{color}"/>')
        lx = MI + 10 + i * paso
        lz.p.append(f'<line x1="{lx:.1f}" y1="{MS + 12}" x2="{lx + 26:.1f}" y2="{MS + 12}" stroke="{color}" stroke-width="2.5"{guion}/>')
        lz.p.append(f'<text x="{lx + 32:.1f}" y="{MS + 16}" font-size="11" fill="{TINTA}">{escape(corto)} {rotulo}</text>')
    return lz.svg(f"Pendientes simples: efecto de {nombre_x} sobre {nombre_y} cuando {nombre_m} está bajo, en la media y alto")


NOTA_PENDIENTES = ("Cada recta es la relación para un nivel del moderador. Si las tres van paralelas, el moderador no cambia el efecto; "
                   "cuanto más se abren o se cruzan, más lo cambia. DT: desviación típica.")


def figura(titulo: str, svg: str, notas: list[str] | None = None) -> BloqueFigura:
    return BloqueFigura(titulo=titulo, svg=svg, notas=notas or [])


TIPOS = ("histograma", "caja", "qq")
NOTA_CAJA = ("La caja va del primer al tercer cuartil y la línea gruesa es la mediana. Los bigotes llegan al último valor dentro de "
             "1.5 veces el rango intercuartílico; los círculos son valores atípicos.")


def graficos(ds: Dataset, variables: list[str], tipos: list[str] | None = None, factor: str | None = None) -> Salida:
    """Histograma, diagrama de caja y Q-Q de una o varias variables numéricas; la caja se puede partir por un factor."""
    tipos = [t for t in (tipos or list(TIPOS)) if t in TIPOS] or list(TIPOS)
    df = ds.perdidos_como_nan(variables + ([factor] if factor else []))
    bloques = []
    for v in variables:
        s = pd.to_numeric(df[v], errors="coerce").dropna()
        nombre = etiqueta(ds, v)
        if len(s) < 3:
            bloques.append(texto(f"{nombre}: se necesitan al menos tres casos válidos para graficar.", "aviso"))
            continue
        if "histograma" in tipos:
            bloques.append(figura(f"Histograma · {nombre}", svg_histograma(s, nombre),
                                  [f"N = {len(s)}. La curva roja es la normal con la media ({_n(s.mean())}) y la desviación típica ({_n(s.std(ddof=1))}) de la muestra."]))
        if "caja" in tipos:
            if factor:
                sub = pd.DataFrame({"y": pd.to_numeric(df[v], errors="coerce"), "g": df[factor]}).dropna()
                series = [(etiqueta_valor(ds, factor, g), x["y"]) for g, x in sub.groupby("g", sort=True) if len(x) >= 1][:12]
                eje = etiqueta(ds, factor)
            else:
                series, eje = [(v, s)], ""
            bloques.append(figura(f"Diagrama de caja · {nombre}" + (f" por {etiqueta(ds, factor)}" if factor else ""),
                                  svg_cajas(series, nombre, eje), [NOTA_CAJA]))
            filas = []
            for rotulo, x in series:
                c = _caja(x)
                filas.append([rotulo, len(x), c["q1"], c["q2"], c["q3"], c["iqr"], c["valla_inf"], c["valla_sup"], len(c["atipicos"]),
                              ", ".join(_n(a) for a in sorted(c["atipicos"])[:12]) + (" …" if len(c["atipicos"]) > 12 else "")])
            bloques.append(tabla(f"Cuartiles y valores atípicos · {nombre}",
                                 ["Grupo" if factor else "Variable", "N", "Q1", "Mediana", "Q3", "Rango intercuartílico",
                                  "Valla inferior", "Valla superior", "Atípicos", "Valores atípicos"], filas,
                                 notas=["Vallas: Q1 − 1.5 × RIC y Q3 + 1.5 × RIC. Un valor fuera de ellas es atípico; revíselo antes de decidir si se queda."]))
        if "qq" in tipos:
            notas = ["Si los puntos siguen la recta, la variable se parece a la normal; una curva en forma de S o de arco indica colas pesadas o asimetría."]
            if 3 <= len(s) <= 5000:
                w, p = stats.shapiro(s)
                notas.append(f"Shapiro-Wilk: W = {w:.3f}, Sig. = {'<0.001' if p < 0.001 else f'{p:.3f}'}.")
            bloques.append(figura(f"Gráfico Q-Q normal · {nombre}", svg_qq(s, nombre), notas))
    return Salida(titulo="Gráficos", procedimiento="graficos", bloques=bloques)
