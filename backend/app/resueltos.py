"""Biblioteca de ejemplos resueltos: el autor sube cada ejemplo (la base de datos y un documento con la solución) y
cualquier usuario lo ve, abre la base en la app con un clic y descarga la solución.

- Solo el administrador sube y borra: la clave va en la cabecera X-Clave-Admin y se compara con la variable de entorno
  STATSEM_CLAVE_ADMIN o, si no está, con el hash SHA-256 guardado en data/clave_admin.sha256 (lo crea
  scripts/fijar_clave_admin.py en el servidor). Sin ninguna de las dos, la subida queda cerrada.
- La biblioteca es la misma para las dos ediciones: vive en backend/data/resueltos (o en STATSEM_RESUELTOS), fuera
  de STATSEM_DATOS, que separa las sesiones de cada edición. El despliegue NO la borra (está excluida del rsync).
- Cada ejemplo es una carpeta con meta.json, la base (opcional) y la solución (opcional; al menos una de las dos).
  La solución se entrega siempre como descarga, nunca se muestra dentro de la página.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import tempfile
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response

from . import almacen as _almacen
from .io_datos import leer_archivo
from .modelos import ResumenDataset

router = APIRouter(prefix="/api")

_BASE = Path(__file__).resolve().parent.parent / "data"
CARPETA = Path(os.environ.get("STATSEM_RESUELTOS") or (_BASE / "resueltos"))
ARCHIVO_HASH = _BASE / "clave_admin.sha256"

EXT_DATOS = {".sav", ".csv", ".txt", ".xlsx", ".xls"}
EXT_SOLUCION = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                ".spv": "application/octet-stream", ".zip": "application/zip"}
MAX_BYTES = 50 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


def _clave_valida(clave: str | None) -> bool:
    if not clave:
        return False
    env = os.environ.get("STATSEM_CLAVE_ADMIN", "")
    if env:
        return hmac.compare_digest(clave.encode(), env.encode())
    if ARCHIVO_HASH.exists():
        guardado = ARCHIVO_HASH.read_text(encoding="utf-8").strip()
        return hmac.compare_digest(hashlib.sha256(clave.encode()).hexdigest(), guardado)
    return False


def _exigir_admin(clave: str | None) -> None:
    if not os.environ.get("STATSEM_CLAVE_ADMIN") and not ARCHIVO_HASH.exists():
        raise HTTPException(403, "La subida de ejemplos no está habilitada en este servidor.")
    if not _clave_valida(clave):
        raise HTTPException(403, "Clave de administrador incorrecta.")


def _slug(titulo: str) -> str:
    plano = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:60] or "ejemplo"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _carpeta(slug: str) -> Path:
    if not SLUG.match(slug):
        raise HTTPException(404, "Ejemplo no encontrado")
    c = CARPETA / slug
    if not (c / "meta.json").exists():
        raise HTTPException(404, "Ejemplo no encontrado")
    return c


def _meta(c: Path) -> dict[str, Any]:
    return json.loads((c / "meta.json").read_text(encoding="utf-8"))


def _publico(m: dict[str, Any]) -> dict[str, Any]:
    return {"slug": m["slug"], "titulo": m["titulo"], "descripcion": m.get("descripcion", ""), "tema": m.get("tema", ""),
            "procedimiento": m.get("procedimiento", ""), "modelo": m.get("modelo", ""), "parametros": m.get("parametros") or {},
            "fecha": m.get("fecha", ""),
            "tiene_datos": bool(m.get("datos")), "tiene_solucion": bool(m.get("solucion")),
            "nombre_datos": m.get("datos_original", ""), "nombre_solucion": m.get("solucion_original", "")}


@router.get("/resueltos")
def listar() -> list[dict[str, Any]]:
    """Los ejemplos resueltos, del más reciente al más antiguo."""
    if not CARPETA.exists():
        return []
    metas = []
    for c in CARPETA.iterdir():
        if c.is_dir() and (c / "meta.json").exists():
            try:
                metas.append(_meta(c))
            except (ValueError, KeyError):
                continue
    metas.sort(key=lambda m: m.get("orden", 0), reverse=True)
    return [_publico(m) for m in metas]


@router.get("/resueltos/admin")
def comprobar_clave(clave: str | None = Header(default=None, alias="X-Clave-Admin")) -> dict[str, bool]:
    """La pantalla pregunta si la clave es correcta antes de mostrar el formulario de subida."""
    _exigir_admin(clave)
    return {"ok": True}


async def _leer_subida(archivo: UploadFile | None, permitidas: set[str] | dict[str, str], que: str) -> tuple[bytes, str, str] | None:
    if archivo is None or not archivo.filename:
        return None
    nombre = Path(archivo.filename).name
    ext = Path(nombre).suffix.lower()
    if ext not in permitidas:
        raise HTTPException(400, f"Formato no admitido para {que}: {ext or 'sin extensión'}. Admitidos: {', '.join(sorted(permitidas))}")
    contenido = await archivo.read()
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, f"El archivo de {que} supera los 50 MB")
    if not contenido:
        raise HTTPException(400, f"El archivo de {que} está vacío")
    return contenido, nombre, ext


@router.post("/resueltos")
async def subir(titulo: str = Form(...), descripcion: str = Form(""), tema: str = Form(""), procedimiento: str = Form(""),
                modelo: str = Form(""), parametros: str = Form(""), datos: UploadFile | None = None, solucion: UploadFile | None = None,
                clave: str | None = Header(default=None, alias="X-Clave-Admin")) -> dict[str, Any]:
    _exigir_admin(clave)
    titulo = titulo.strip()
    if not titulo:
        raise HTTPException(400, "Escriba el título del ejemplo.")
    params: dict[str, Any] = {}
    if parametros.strip():
        if len(parametros) > 8000:
            raise HTTPException(400, "Los valores del cuadro son demasiado largos.")
        try:
            params = json.loads(parametros)
        except ValueError:
            raise HTTPException(400, "Los valores del cuadro deben ser un objeto JSON, por ejemplo {\"variables\": [\"it1\", \"it2\"]}.")
        if not isinstance(params, dict):
            raise HTTPException(400, "Los valores del cuadro deben ser un objeto JSON.")
    d = await _leer_subida(datos, EXT_DATOS, "datos")
    s = await _leer_subida(solucion, EXT_SOLUCION, "la solución")
    if d is None and s is None:
        raise HTTPException(400, "Suba al menos la base de datos o el documento con la solución.")
    if d is not None:      # la base tiene que abrirse en la app: se prueba antes de guardar
        with tempfile.NamedTemporaryFile(suffix=d[2], delete=False) as tmp:
            tmp.write(d[0])
            ruta = Path(tmp.name)
        try:
            leer_archivo(ruta)
        except Exception as e:
            raise HTTPException(400, f"La base de datos no se pudo leer: {e}")
        finally:
            ruta.unlink(missing_ok=True)
    slug = _slug(titulo)
    c = CARPETA / slug
    c.mkdir(parents=True, exist_ok=False)
    meta: dict[str, Any] = {"slug": slug, "titulo": titulo[:200], "descripcion": descripcion.strip()[:3000], "tema": tema.strip()[:120],
                            "procedimiento": procedimiento.strip()[:60], "modelo": modelo.strip()[:5000], "parametros": params,
                            "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "orden": datetime.now(timezone.utc).timestamp()}
    if d is not None:
        (c / f"datos{d[2]}").write_bytes(d[0])
        meta.update(datos=f"datos{d[2]}", datos_original=d[1])
    if s is not None:
        (c / f"solucion{s[2]}").write_bytes(s[0])
        meta.update(solucion=f"solucion{s[2]}", solucion_original=s[1])
    (c / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return _publico(meta)


@router.delete("/resueltos/{slug}")
def borrar(slug: str, clave: str | None = Header(default=None, alias="X-Clave-Admin")) -> dict[str, bool]:
    _exigir_admin(clave)
    shutil.rmtree(_carpeta(slug))
    return {"ok": True}


@router.post("/resueltos/{slug}/abrir", response_model=ResumenDataset)
def abrir(slug: str, cliente: str = Header(default="anon", alias="X-Cliente")):
    """Abre la base del ejemplo como un conjunto de datos nuevo del usuario (su copia: el original no se toca)."""
    c = _carpeta(slug)
    m = _meta(c)
    if not m.get("datos"):
        raise HTTPException(404, "Este ejemplo no trae base de datos")
    df, variables = leer_archivo(c / m["datos"])
    return _almacen.almacen.crear(m.get("datos_original") or m["datos"], df, variables, cliente).resumen()


@router.get("/resueltos/{slug}/solucion")
def solucion(slug: str):
    c = _carpeta(slug)
    m = _meta(c)
    if not m.get("solucion"):
        raise HTTPException(404, "Este ejemplo no trae documento de solución")
    from .rutas import _descarga
    ext = Path(m["solucion"]).suffix.lower()
    return Response((c / m["solucion"]).read_bytes(), media_type=EXT_SOLUCION.get(ext, "application/octet-stream"),
                    headers={"Content-Disposition": _descarga(m.get("solucion_original") or m["solucion"])})


@router.get("/resueltos/{slug}/datos")
def descargar_datos(slug: str):
    """La base original, para quien quiera trabajarla en SPSS o en Excel."""
    c = _carpeta(slug)
    m = _meta(c)
    if not m.get("datos"):
        raise HTTPException(404, "Este ejemplo no trae base de datos")
    from .rutas import _descarga
    return Response((c / m["datos"]).read_bytes(), media_type="application/octet-stream",
                    headers={"Content-Disposition": _descarga(m.get("datos_original") or m["datos"])})
