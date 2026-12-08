"""Ajuste global en PLS-SEM (SRMR y d_ULS) cotejado con cSEM (scripts/validar_ajuste_pls.R)."""
import csv
from pathlib import Path

import numpy as np
import pyreadstat
import pytest

from app.analisis import pls
from test_api import analizar

MED = "clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\n"
MODELOS = {
    "parcial": MED + "compromiso ~ clima\ndesempeno ~ clima + compromiso",
    "total": MED + "compromiso ~ clima\ndesempeno ~ compromiso",
    "cuatro": MED + "sat =~ satisfaccion\ncompromiso ~ clima\ndesempeno ~ compromiso\nsat ~ clima + desempeno",
}
COLUMNAS = ["cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "satisfaccion"]


def _referencia() -> dict:
    with open(Path(__file__).parent / "ajuste_pls_referencia.csv", encoding="utf-8") as f:
        return {(x["modelo"], x["caso"], x["que"]): float(x["valor"]) for x in csv.DictReader(f)}


@pytest.fixture(scope="module")
def demo(sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    return df[COLUMNAS].dropna()


def _ajuste(df, sintaxis: str) -> dict:
    esp = pls.leer_sintaxis(sintaxis)
    est = pls.Estimador(esp)
    X = df[esp.indicadores_base].to_numpy(float)
    return pls.ajuste_global(est.motor, est.resolver(X))


@pytest.mark.parametrize("modelo", list(MODELOS))
def test_srmr_y_d_uls_coinciden_con_csem(demo, modelo):
    ref = _referencia()
    a = _ajuste(demo, MODELOS[modelo])
    for caso in ("saturado", "estimado"):
        assert a[caso]["srmr"] == pytest.approx(ref[(modelo, caso, "srmr")], abs=1e-6)
        assert a[caso]["d_uls"] == pytest.approx(ref[(modelo, caso, "d_uls")], abs=1e-6)


def test_con_todas_las_flechas_saturado_y_estimado_son_iguales(demo):
    a = _ajuste(demo, MODELOS["parcial"])
    assert a["saturado"]["srmr"] == pytest.approx(a["estimado"]["srmr"], abs=1e-12)


def test_el_orden_en_que_se_escriben_los_constructos_no_cambia_el_ajuste(demo):
    """Un constructo sin predictores escrito después de uno explicado: la correlación implicada se deduce igual."""
    al_reves = ("desempeno =~ des1 + des2 + des3\ncompromiso =~ com1 + com2 + com3\nclima =~ cli1 + cli2 + cli3\n"
                "sat =~ satisfaccion\nsat ~ clima + desempeno\ndesempeno ~ compromiso\ncompromiso ~ clima")
    a, b = _ajuste(demo, MODELOS["cuatro"]), _ajuste(demo, al_reves)
    assert a["estimado"]["srmr"] == pytest.approx(b["estimado"]["srmr"], abs=1e-9)


def test_dos_predictores_sin_flecha_entre_ellos(demo):
    """Dos constructos de partida conservan su correlación observada; el modelo es saturado."""
    a = _ajuste(demo, MED + "desempeno ~ clima + compromiso")
    assert a["saturado"]["srmr"] == pytest.approx(a["estimado"]["srmr"], abs=1e-12)


def _tabla(salida, titulo):
    return next((b for b in salida["bloques"] if b["tipo"] == "tabla" and b["titulo"] == titulo), None)


def test_la_salida_trae_la_tabla_de_ajuste(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["total"], estimador="PLS", replicas=0)
    t = _tabla(s, "Ajuste global del modelo")
    assert t is not None and len(t["filas"]) == 2
    # la API usa todos los casos completos en las preguntas del modelo (algunos más que la referencia, que exige también «satisfaccion»)
    assert t["filas"][0][1] < t["filas"][1][1] < 0.05
    assert t["filas"][1][3] == "Buen ajuste"


def test_sin_rutas_solo_el_saturado(cliente, ds_id):
    t = _tabla(analizar(cliente, ds_id, "sem", sintaxis=MED, estimador="PLS", replicas=0), "Ajuste global del modelo")
    assert t is not None and len(t["filas"]) == 1


def test_con_moderacion_se_avisa_y_no_se_calcula(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MED + "desempeno ~ clima + compromiso + clima:compromiso", estimador="PLS", replicas=0)
    assert _tabla(s, "Ajuste global del modelo") is None
    assert any(b["tipo"] == "texto" and "Ajuste global (SRMR): no se calcula" in b["texto"] for b in s["bloques"])


def test_matriz_implicada_es_una_matriz_de_correlaciones(demo):
    esp = pls.leer_sintaxis(MODELOS["cuatro"])
    est = pls.Estimador(esp)
    res = est.resolver(demo[esp.indicadores_base].to_numpy(float))
    S = pls.correlaciones_implicadas(est.motor, res, False)
    assert np.allclose(S, S.T) and np.allclose(np.diag(S), 1)
