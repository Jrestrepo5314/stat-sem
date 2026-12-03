"""Fija la clave de administrador de la biblioteca de ejemplos resueltos.

Guarda solo el hash SHA-256 en backend/data/clave_admin.sha256: la clave misma no queda en el servidor.
    echo -n 'CLAVE' | python scripts/fijar_clave_admin.py          (la lee de la entrada estándar)
    python scripts/fijar_clave_admin.py --generar                  (genera una clave al azar y la imprime una vez)
"""
from __future__ import annotations

import hashlib
import secrets
import sys
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "data" / "clave_admin.sha256"


def main() -> None:
    if "--generar" in sys.argv:
        clave = secrets.token_urlsafe(18)
        print(clave)
    else:
        clave = sys.stdin.read().strip()
    if len(clave) < 10:
        sys.exit("La clave debe tener al menos 10 caracteres.")
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(hashlib.sha256(clave.encode()).hexdigest() + "\n", encoding="utf-8")
    print(f"Hash guardado en {DESTINO}", file=sys.stderr)


if __name__ == "__main__":
    main()
