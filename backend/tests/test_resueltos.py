"""Biblioteca de ejemplos resueltos: solo el administrador sube y borra; cualquiera lista, abre la base y baja la solución."""
import io

import pandas as pd
import pytest

CLAVE = "clave-de-prueba-123"


@pytest.fixture()
def admin(monkeypatch):
    monkeypatch.setenv("STATSEM_CLAVE_ADMIN", CLAVE)
    return {"X-Clave-Admin": CLAVE}


def _csv():
    return pd.DataFrame({"juez": [1, 2, 3], "it1": [3, 3, 2]}).to_csv(index=False).encode()


def test_sin_clave_configurada_no_se_sube(cliente, monkeypatch):
    monkeypatch.delenv("STATSEM_CLAVE_ADMIN", raising=False)
    from app import resueltos
    monkeypatch.setattr(resueltos, "ARCHIVO_HASH", resueltos.CARPETA / "no_existe.sha256")
    r = cliente.post("/api/resueltos", data={"titulo": "x"}, files={"datos": ("d.csv", _csv(), "text/csv")}, headers={"X-Clave-Admin": "lo-que-sea"})
    assert r.status_code == 403 and "no está habilitada" in r.json()["detail"]


def test_clave_incorrecta(cliente, admin):
    r = cliente.post("/api/resueltos", data={"titulo": "x"}, files={"datos": ("d.csv", _csv(), "text/csv")}, headers={"X-Clave-Admin": "otra"})
    assert r.status_code == 403
    assert cliente.get("/api/resueltos/admin", headers={"X-Clave-Admin": "otra"}).status_code == 403
    assert cliente.get("/api/resueltos/admin", headers=admin).json() == {"ok": True}


def test_ciclo_completo(cliente, admin):
    pdf = b"%PDF-1.4 solucion de prueba"
    r = cliente.post("/api/resueltos", headers=admin,
                     data={"titulo": "Validez de contenido: 7 jueces", "descripcion": "Paso a paso con Lawshe", "tema": "Escala",
                           "procedimiento": "validez_contenido"},
                     files={"datos": ("jueces_7.csv", _csv(), "text/csv"), "solucion": ("Solución Lawshe.pdf", pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    ej = r.json()
    assert ej["tiene_datos"] and ej["tiene_solucion"] and ej["procedimiento"] == "validez_contenido"
    slug = ej["slug"]
    assert any(e["slug"] == slug for e in cliente.get("/api/resueltos").json())
    # abrir la base crea un conjunto de datos del usuario
    a = cliente.post(f"/api/resueltos/{slug}/abrir")
    assert a.status_code == 200 and a.json()["n_filas"] == 3
    # la solución se descarga siempre como archivo, con su nombre original (tilde incluida)
    s = cliente.get(f"/api/resueltos/{slug}/solucion")
    assert s.status_code == 200 and s.content == pdf and s.headers["content-type"] == "application/pdf"
    assert "attachment" in s.headers["content-disposition"] and "Soluci%C3%B3n%20Lawshe.pdf" in s.headers["content-disposition"]
    assert cliente.get(f"/api/resueltos/{slug}/datos").content == _csv()
    # borrar exige la clave
    assert cliente.delete(f"/api/resueltos/{slug}").status_code == 403
    assert cliente.delete(f"/api/resueltos/{slug}", headers=admin).json() == {"ok": True}
    assert cliente.get(f"/api/resueltos/{slug}/solucion").status_code == 404


def test_validaciones(cliente, admin):
    r = cliente.post("/api/resueltos", headers=admin, data={"titulo": "sin archivos"})
    assert r.status_code == 400
    r = cliente.post("/api/resueltos", headers=admin, data={"titulo": "html no"}, files={"solucion": ("x.html", b"<script>", "text/html")})
    assert r.status_code == 400 and "Formato no admitido" in r.json()["detail"]
    r = cliente.post("/api/resueltos", headers=admin, data={"titulo": "base rota"}, files={"datos": ("x.sav", b"no es un sav", "application/octet-stream")})
    assert r.status_code == 400 and "no se pudo leer" in r.json()["detail"]


def test_slug_malicioso(cliente):
    assert cliente.get("/api/resueltos/..%2F..%2Fapp/solucion").status_code == 404
    assert cliente.post("/api/resueltos/../abrir").status_code in (404, 405)


def test_valores_del_cuadro_y_ejemplo_sin_base(cliente, admin):
    # una calculadora (Bayes, Montecarlo) no trae base: basta la solución, y el cuadro se abre con los valores del caso
    r = cliente.post("/api/resueltos", headers=admin,
                     data={"titulo": "Bayes de prueba", "procedimiento": "bayes_prueba", "parametros": '{"prevalencia": 2, "sensibilidad": 95}'},
                     files={"solucion": ("bayes.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200, r.text
    e = r.json()
    assert not e["tiene_datos"] and e["parametros"] == {"prevalencia": 2, "sensibilidad": 95}
    assert cliente.post(f"/api/resueltos/{e['slug']}/abrir").status_code == 404
    cliente.delete(f"/api/resueltos/{e['slug']}", headers=admin)
    for malo in ("no es json", "[1, 2]"):
        r = cliente.post("/api/resueltos", headers=admin, data={"titulo": "x", "parametros": malo}, files={"solucion": ("s.pdf", b"%PDF", "application/pdf")})
        assert r.status_code == 400
