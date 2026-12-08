"""PLSpredict y mapa de importancia-rendimiento (IPMA) en PLS-SEM.

Referencias externas (scripts/validar_prediccion_ipma.R, con la encuesta de demostración): seminr 2.5.0
(predict_pls dejando un caso fuera, que no depende del azar) y cSEM (doIPMA con los datos llevados a 0-100).
Los valores están en prediccion_ipma_referencia.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from app.analisis import pls
from app.analisis import pls_prediccion as pp
from test_api import analizar, bloque

MEDICION = """
clima =~ cli1 + cli2 + cli3
compromiso =~ com1 + com2 + com3
desempeno =~ des1 + des2 + des3
"""
MEDIACION = MEDICION + "compromiso ~ clima\ndesempeno ~ clima + compromiso"
MIXTO = MEDICION + "compromiso ~ clima + antiguedad\ndesempeno ~ clima + compromiso + antiguedad"
REF = pd.read_csv(Path(__file__).parent / "prediccion_ipma_referencia.csv", keep_default_na=False)


def _ref(modelo, tipo, a, b=""):
    f = REF[(REF.modelo == modelo) & (REF.tipo == tipo) & (REF.a == a) & (REF.b == b)]
    assert len(f) == 1, f"sin referencia para {modelo} {tipo} {a} {b}"
    return float(f.valor.iloc[0])


def _textos(salida, nivel="aviso"):
    return " ".join(b["texto"] for b in salida["bloques"] if b["tipo"] == "texto" and b["nivel"] == nivel)


def test_plspredict_reproduce_a_seminr(sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MEDIACION)
    p = pp.Predictor(esp)
    v = p.validar(df[esp.indicadores].to_numpy(float), pliegues=0)          # un caso fuera cada vez
    assert v["uno_fuera"] and [esp.indicadores[i] for i in p.items] == ["com1", "com2", "com3", "des1", "des2", "des3"]
    for j, i in enumerate(p.items):
        n = esp.indicadores[i]
        assert v["rmse_pls"][j] == pytest.approx(_ref("mediacion", "PLS_out_of_sample", n, "RMSE"), abs=1e-9)
        assert v["mae_pls"][j] == pytest.approx(_ref("mediacion", "PLS_out_of_sample", n, "MAE"), abs=1e-9)
        assert v["rmse_lm"][j] == pytest.approx(_ref("mediacion", "LM_out_of_sample", n, "RMSE"), abs=1e-9)
        assert v["mae_lm"][j] == pytest.approx(_ref("mediacion", "LM_out_of_sample", n, "MAE"), abs=1e-9)
        assert v["q2_pls"][j] == pytest.approx(_ref("mediacion", "q2_pls", n), abs=1e-9)
        assert v["q2_lm"][j] == pytest.approx(_ref("mediacion", "q2_lm", n), abs=1e-9)


def test_los_pliegues_repetidos_son_reproducibles_y_cercanos_al_caso_fuera(sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MEDIACION)
    X = df[esp.indicadores].to_numpy(float)
    p = pp.Predictor(esp)
    a, b, uno = p.validar(X), p.validar(X), p.validar(X, pliegues=0)
    assert (a["pliegues"], a["repeticiones"]) == (10, 10)
    assert np.array_equal(a["rmse_pls"], b["rmse_pls"])                       # misma semilla, mismo resultado
    assert np.abs(a["rmse_pls"] - uno["rmse_pls"]).max() < 0.01
    assert np.abs(a["q2_pls"] - uno["q2_pls"]).max() < 0.02


@pytest.mark.parametrize("nombre, sintaxis", [("ipma", MEDIACION), ("ipma_mixto", MIXTO)])
def test_ipma_reproduce_a_csem(nombre, sintaxis, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(sintaxis)
    X = df[esp.indicadores].dropna().to_numpy(float)
    motor = pls.Motor(esp)
    res = motor.resolver(np.corrcoef(X, rowvar=False))
    medida = [c != "antiguedad" for c in esp.indicadores]                    # las preguntas van de 1 a 5; la antigüedad, de su mínimo a su máximo
    lo, hi = np.where(medida, 1.0, X.min(0)), np.where(medida, 5.0, X.max(0))
    r = pp.calcular_ipma(motor, res, X, lo, hi)
    alias = lambda c: "anti" if c == "antiguedad" else c                     # noqa: E731 - así se llama el constructo en el guion de R
    comparados = 0
    for k, c in enumerate(esp.constructos):
        assert r["rendimiento"][k] == pytest.approx(_ref(nombre, "rendimiento", alias(c)), abs=1e-4)
        for o, co in enumerate(esp.constructos):
            if abs(r["total"][k, o]) > 1e-12:
                assert r["total"][k, o] == pytest.approx(_ref(nombre, "importancia", alias(co), alias(c)), abs=1e-5)
                comparados += 1
                if o != k:
                    for i in range(motor.cortes[o].start, motor.cortes[o].stop):
                        assert r["pesos"][i, o] * r["total"][k, o] == pytest.approx(_ref(nombre, "importancia_indicador", esp.indicadores[i], alias(c)), abs=1e-5)
    for i, ind in enumerate(esp.indicadores):
        assert r["rendimiento_pregunta"][i] == pytest.approx(_ref(nombre, "rendimiento_indicador", ind), abs=1e-6)
    assert comparados >= 3 and not r["negativos"]


def test_prediccion_e_ipma_en_la_api(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="PLS", replicas=0, prediccion=True)
    pred = bloque(s, "Capacidad de predicción")
    assert [f[1] for f in pred["filas"]] == ["com1", "com2", "com3", "des1", "des2", "des3"]
    assert all(0 < f[2] < 0.5 and f[3] > 0 and f[4] > 0 for f in pred["filas"])
    assert any(n.startswith("compromiso: capacidad de predicción") for n in pred["notas"])
    assert any(n.startswith("desempeno: capacidad de predicción") for n in pred["notas"])
    mapa = bloque(s, "Mapa de importancia-rendimiento (IPMA) para desempeno")
    filas = {f[0]: f for f in mapa["filas"]}
    assert set(filas) == {"clima", "compromiso"}
    # las preguntas tienen etiquetas de valor de 1 a 5: el rendimiento usa esa escala, como la referencia
    assert filas["clima"][1] == pytest.approx(_ref("ipma", "importancia", "clima", "desempeno"), abs=6e-4)
    assert filas["clima"][2] == pytest.approx(_ref("ipma", "rendimiento", "clima"), abs=6e-3)
    assert filas["compromiso"][2] == pytest.approx(_ref("ipma", "rendimiento", "compromiso"), abs=6e-3)
    assert not any("mínimo y el máximo observados" in n for n in mapa["notas"])
    figuras = [b for b in s["bloques"] if b["tipo"] == "figura"]
    assert len(figuras) == 1 and figuras[0]["svg"].startswith("<svg") and "compromiso" in figuras[0]["svg"]
    preguntas = bloque(s, "Importancia y rendimiento de cada pregunta")
    assert len(preguntas["filas"]) == 6 and preguntas["filas"][0][2] >= preguntas["filas"][-1][2]
    assert s["bloques"][-1]["tipo"] == "grafo"


def test_con_una_variable_sin_escala_se_avisa_que_se_uso_lo_observado(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MIXTO, estimador="PLS", replicas=0, prediccion=True)
    mapa = bloque(s, "Mapa de importancia-rendimiento (IPMA) para desempeno")
    assert any("mínimo y el máximo observados en: antiguedad" in n for n in mapa["notas"])
    filas = {f[0]: f for f in mapa["filas"]}
    assert filas["antiguedad"][1] == pytest.approx(_ref("ipma_mixto", "importancia", "anti", "desempeno"), abs=6e-4)
    assert filas["antiguedad"][3].startswith("Efecto negativo")


def test_sin_pedirlo_la_salida_no_cambia(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="PLS", replicas=0)
    titulos = [b.get("titulo", "") for b in s["bloques"]]
    assert not any("predicción" in t or "IPMA" in t for t in titulos)
    cb = analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="ML", prediccion=True)     # en covarianzas se ignora
    assert not any("IPMA" in b.get("titulo", "") for b in cb["bloques"])


@pytest.mark.parametrize("sintaxis, pista", [
    (MEDICION + "desempeno ~ clima + compromiso + clima:compromiso", "moderación"),
    (MEDICION + "actitud =~ clima + compromiso\ndesempeno ~ actitud", "orden superior"),
    (MEDICION, "al menos una relación"),
])
def test_donde_no_aplica_se_explica(cliente, ds_id, sintaxis, pista):
    s = analizar(cliente, ds_id, "sem", sintaxis=sintaxis, estimador="PLS", replicas=0, prediccion=True)
    assert pista in _textos(s)
    assert s["bloques"][-1]["tipo"] == "grafo"
