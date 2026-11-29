"""Registro de usuarios de la edición libre: correo, autorización de datos (Ley 1581 de 2012) y boletín.

Cada registro y cada baja se añaden como una línea JSON a data/suscriptores.jsonl (nunca se reescribe el archivo):
así queda la prueba de cuándo y con qué texto de autorización aceptó cada persona. El enlace de baja lleva una
firma HMAC con un secreto que se crea en el servidor la primera vez (data/secreto_baja.txt) y no sale de él.
Para exportar la lista vigente: python scripts/exportar_suscriptores.py
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

DATOS = Path(os.environ.get("STATSEM_DATOS") or (Path(__file__).resolve().parent.parent / "data"))
ARCHIVO = DATOS / "suscriptores.jsonl"
SECRETO = DATOS / "secreto_baja.txt"
VERSION_AUTORIZACION = "2026-11-29"
TEXTO_AUTORIZACION = (
    "Autorizo a Jorge Aníbal Restrepo-Morales, desarrollador de Estadística · SEM, a tratar mi nombre y mi correo para "
    "enviarme el boletín del Grupo de Investigación RED y novedades de la aplicación, conforme a la Ley 1581 de 2012 y a la "
    "política de tratamiento de datos publicada. Puedo darme de baja en cualquier momento con el enlace de cada correo."
)
_cerrojo = threading.Lock()
_CORREO = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[a-zA-Z]{2,24}$")


def _secreto() -> bytes:
    DATOS.mkdir(parents=True, exist_ok=True)
    if not SECRETO.exists():
        SECRETO.write_text(secrets.token_hex(32), encoding="utf-8")
    return SECRETO.read_text(encoding="utf-8").strip().encode()


def firma(correo: str) -> str:
    return hmac.new(_secreto(), correo.strip().lower().encode(), hashlib.sha256).hexdigest()[:32]


def normalizar(correo: str) -> str:
    c = (correo or "").strip().lower()
    if not _CORREO.match(c):
        raise ValueError("escriba un correo válido, por ejemplo nombre@universidad.edu.co")
    return c


def _anotar(evento: dict) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    with _cerrojo, ARCHIVO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")


def registrar(correo: str, nombre: str, acepta: bool, cliente: str) -> dict:
    if not acepta:
        raise ValueError("para usar la aplicación debe aceptar la autorización de tratamiento de datos")
    c = normalizar(correo)
    _anotar({"tipo": "alta", "correo": c, "nombre": (nombre or "").strip()[:120], "cliente": (cliente or "")[:64],
             "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "autorizacion": VERSION_AUTORIZACION})
    return {"ok": True, "baja": f"/api/baja?correo={c}&firma={firma(c)}"}


def dar_de_baja(correo: str, firma_dada: str) -> bool:
    c = normalizar(correo)
    if not hmac.compare_digest(firma(c), (firma_dada or "").strip()):
        return False
    _anotar({"tipo": "baja", "correo": c, "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    return True


def vigentes() -> list[dict]:
    """La lista para enviar el boletín: el último alta de cada correo que no se haya dado de baja después."""
    estado: dict[str, dict] = {}
    if ARCHIVO.exists():
        for linea in ARCHIVO.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if e.get("tipo") == "alta":
                estado[e["correo"]] = e
            elif e.get("tipo") == "baja":
                estado.pop(e.get("correo"), None)
    return list(estado.values())
