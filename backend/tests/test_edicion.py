"""Edición libre frente a institucional, registro con autorización de datos y baja del boletín."""
import pytest

from app import edicion as ed
from app import suscriptores as sus


@pytest.fixture
def libre(monkeypatch):
    monkeypatch.setattr(ed, "EDICION", "libre")
    yield


def test_institucional_permite_todo(cliente):
    assert ed.EDICION == "institucional"
    r = cliente.get("/api/edicion").json()
    assert r["edicion"] == "institucional" and r["registro"] is False and r["permitidos"] is None and r["donacion"] is None


def test_libre_anuncia_registro_y_donacion(cliente, libre):
    r = cliente.get("/api/edicion").json()
    assert r["registro"] is True and "frecuencias" in r["permitidos"] and "manova" not in r["permitidos"]
    assert r["donacion"]["breb"]


def test_libre_bloquea_procedimientos_avanzados_en_el_servidor(cliente, libre):
    r = cliente.post("/api/calculadoras/montecarlo", json={})
    assert r.status_code == 403 and "institucional" in r.json()["detail"]
    ok = cliente.post("/api/calculadoras/bayes_prueba", json={"prevalencia": 1, "sensibilidad": 90, "especificidad": 90})
    assert ok.status_code != 403


def test_libre_bloquea_analisis_y_transformaciones_avanzados(cliente, libre):
    ds = cliente.post("/api/datasets/ejemplo/encuesta_demo").json()
    r = cliente.post(f"/api/datasets/{ds['id']}/analisis/manova", json={})
    assert r.status_code == 403
    r = cliente.post(f"/api/datasets/{ds['id']}/transformar/agregar", json={})
    assert r.status_code == 403
    r = cliente.post(f"/api/datasets/{ds['id']}/analisis/frecuencias", json={"variables": ["sexo"]})
    assert r.status_code == 200
    cliente.delete(f"/api/datasets/{ds['id']}")


def test_registro_exige_autorizacion_y_correo_valido(cliente, libre):
    assert cliente.post("/api/registro", json={"correo": "ana@uni.edu.co", "acepta": False}).status_code == 400
    assert cliente.post("/api/registro", json={"correo": "no-es-correo", "acepta": True}).status_code == 400
    r = cliente.post("/api/registro", json={"correo": "Ana@Uni.edu.co", "nombre": "Ana", "acepta": True})
    assert r.status_code == 200 and r.json()["ok"]
    assert any(e["correo"] == "ana@uni.edu.co" for e in sus.vigentes())


def test_baja_con_firma_valida_y_rechazo_de_firma_falsa(cliente, libre):
    cliente.post("/api/registro", json={"correo": "luis@uni.edu.co", "acepta": True})
    assert "no es válido" in cliente.get("/api/baja", params={"correo": "luis@uni.edu.co", "firma": "falsa"}).text
    r = cliente.get("/api/baja", params={"correo": "luis@uni.edu.co", "firma": sus.firma("luis@uni.edu.co")})
    assert "dio de baja" in r.text
    assert not any(e["correo"] == "luis@uni.edu.co" for e in sus.vigentes())
