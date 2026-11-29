"""Exporta la lista vigente de suscriptores (sin los que se dieron de baja) a CSV, con su enlace de baja.

En el VPS:  cd /opt/stat-sem/backend && sudo -u statsem ../venv/bin/python scripts/exportar_suscriptores.py > /tmp/suscriptores.csv
Para importar en Brevo u otro servicio de correo: columnas correo, nombre, fecha, enlace_baja.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import suscriptores as S  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://sem.jarestrepo.com"
w = csv.writer(sys.stdout)
w.writerow(["correo", "nombre", "fecha", "enlace_baja"])
for e in S.vigentes():
    w.writerow([e["correo"], e.get("nombre", ""), e.get("fecha", ""), f"{BASE}/api/baja?correo={e['correo']}&firma={S.firma(e['correo'])}"])
