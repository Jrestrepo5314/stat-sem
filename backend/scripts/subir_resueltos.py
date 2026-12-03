"""Sube a la biblioteca de ejemplos resueltos todos los ejemplos de una carpeta generada por generar_resueltos.py.

    python scripts/subir_resueltos.py <carpeta con manifiesto.json> <archivo con la clave> [URL] [--reemplazar]

Con --reemplazar, un ejemplo con el mismo título ya publicado se borra y se sube de nuevo (para actualizarlo).

La clave se lee de la última línea no vacía del archivo que no empiece por espacio ni paréntesis (el formato de
CLAVE_ADMIN_biblioteca_SEM.txt) y nunca se imprime. Un ejemplo con el mismo título ya publicado se omite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx


def leer_clave(ruta: Path) -> str:
    lineas = [l.strip() for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]
    candidatas = [l for l in lineas if " " not in l and not l.startswith("(")]
    if not candidatas:
        sys.exit("No encontré la clave en el archivo.")
    return candidatas[0]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    carpeta, archivo_clave = Path(sys.argv[1]), Path(sys.argv[2])
    reemplazar = "--reemplazar" in sys.argv
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    url = (args[2] if len(args) > 2 else "https://sem.jarestrepo.com").rstrip("/")
    clave = leer_clave(archivo_clave)
    cab = {"X-Clave-Admin": clave, "User-Agent": "stat-sem-subir-resueltos/1.0"}
    with httpx.Client(timeout=120) as h:
        r = h.get(f"{url}/api/resueltos/admin", headers=cab)
        if r.status_code != 200:
            sys.exit(f"La clave no funcionó en {url}: {r.status_code} {r.text[:200]}")
        ya = {e["titulo"]: e["slug"] for e in h.get(f"{url}/api/resueltos").json()}
        manifiesto = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))
        # se suben en orden inverso para que la biblioteca (del más reciente al más antiguo) muestre el 01 primero
        for e in reversed(manifiesto):
            if e["titulo"] in ya:
                if not reemplazar:
                    print("ya estaba:", e["titulo"])
                    continue
                h.delete(f"{url}/api/resueltos/{ya[e['titulo']]}", headers=cab).raise_for_status()
            c = carpeta / e["carpeta"]
            campos = {k: e[k] for k in ("titulo", "descripcion", "tema", "procedimiento", "modelo")}
            campos["parametros"] = json.dumps(e["parametros"], ensure_ascii=False) if e.get("parametros") else ""
            archivos = {"solucion": (e["solucion"], open(c / e["solucion"], "rb"), "application/pdf")}
            if e.get("datos"):
                archivos["datos"] = (e["datos"], open(c / e["datos"], "rb"), "application/octet-stream")
            try:
                r = h.post(f"{url}/api/resueltos", headers=cab, data=campos, files=archivos)
            finally:
                for _, f, _ in archivos.values():
                    f.close()
            if r.status_code != 200:
                sys.exit(f"Falló {e['titulo']}: {r.status_code} {r.text[:300]}")
            print("publicado:", e["titulo"])
        print(f"Biblioteca: {len(h.get(f'{url}/api/resueltos').json())} ejemplos en {url}")


if __name__ == "__main__":
    main()
