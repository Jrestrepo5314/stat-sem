"""PLS-SEM: el motor propio debe reproducir a seminr (R) y la salida debe leerse bien desde la API.

Los valores de pls_seminr_referencia.csv los escribió scripts/validar_pls_seminr.R (seminr 2.5.0) con la misma
encuesta de demostración que usan estas pruebas.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from app.analisis import pls
from test_api import analizar, bloque

MEDICION = """
clima =~ cli1 + cli2 + cli3
compromiso =~ com1 + com2 + com3
desempeno =~ des1 + des2 + des3
"""
MODELOS = {
    "mediacion": MEDICION + "compromiso ~ clima\ndesempeno ~ clima + compromiso + antiguedad",
    "formativo": MEDICION.replace("clima =~", "clima <~") + "compromiso ~ clima\ndesempeno ~ clima + compromiso",
    "medicion": MEDICION,
}
REF = pd.read_csv(Path(__file__).parent / "pls_seminr_referencia.csv", keep_default_na=False)


def _ref(modelo, tipo, a, b):
    f = REF[(REF.modelo == modelo) & (REF.tipo == tipo) & (REF.a == a) & (REF.b == b)]
    assert len(f) == 1, f"sin referencia para {modelo} {tipo} {a} {b}"
    return float(f.valor.iloc[0])


@pytest.mark.parametrize("nombre", list(MODELOS))
def test_el_motor_reproduce_a_seminr(nombre, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MODELOS[nombre])
    R = np.corrcoef(df[esp.indicadores].dropna().to_numpy(float), rowvar=False)
    motor = pls.Motor(esp)
    res = motor.resolver(R)
    C = esp.constructos
    comparados = 0

    def igual(tipo, a, b, valor):
        nonlocal comparados
        assert valor == pytest.approx(_ref(nombre, tipo, a, b), abs=1e-6), (tipo, a, b)
        comparados += 1

    assert res["convergio"]
    for k, c in enumerate(C):
        for j, ind in enumerate(esp.bloques[c]):
            i = motor.cortes[k].start + j
            igual("carga", ind, c, res["cruzadas"][i, k])
            igual("peso", ind, c, res["W"][i, k])
    for c, f in pls._fiabilidad(motor, R, res).items():
        for col, clave in (("alpha", "alfa"), ("rhoA", "rho_a"), ("rhoC", "cr"), ("AVE", "ave")):
            igual("fiabilidad", c, col, f[clave])
    for i, (a, b) in enumerate(motor.pares_htmt):
        if esp.modo[C[a]] == "A" and esp.modo[C[b]] == "A":
            igual("htmt", C[a], C[b], res["htmt"][i])
    for a in range(motor.K):
        for b in range(a):
            igual("corr", C[a], C[b], res["C"][a, b])
    for d, x in motor.pares_ruta:
        igual("ruta", C[x], C[d], res["B"][d, x])
        igual("f2", C[x], C[d], pls._f2_de_la_ruta(motor, R, res, d, x))
        P = motor.pred[d]
        if len(P) > 1:
            igual("vif", C[x], C[d], pls._vif(res["C"][np.ix_(P, P)])[P.index(x)])
    for k, c in enumerate(C):
        if motor.pred[k]:
            igual("r2", "Rsq", c, res["r2"][k])
    for o, d in motor.pares_total:
        igual("total", C[o], C[d], res["total"][d, o])
    assert comparados >= 30


def test_pls_por_la_api_con_remuestreo(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="PLS", replicas=400)
    assert s["titulo"] == "Modelo de rutas PLS-SEM"
    assert not any(b["tipo"] == "texto" and b["nivel"] == "error" for b in s["bloques"]), s["bloques"]
    rutas = bloque(s, "Modelo estructural")
    assert rutas["columnas"] == ["Ruta", "Coeficiente", "Error típ.", "t", "Sig.", "IC 95 %", "f²", "Tamaño del efecto", "VIF"]
    por_ruta = {f[0]: f for f in rutas["filas"]}
    f = por_ruta["clima → compromiso"]
    assert f[1] == pytest.approx(0.463, abs=1e-3)
    assert 0.02 < f[2] < 0.08 and f[4] == "<0.001"
    inf, sup = (float(x) for x in f[5].strip("[]").split(";"))
    assert inf < f[1] < sup and inf > 0
    assert f[6] == pytest.approx(0.272, abs=1e-3) and f[7] == "Mediano"
    assert por_ruta["antiguedad → desempeno"][1] < 0
    # confiabilidad con rho_A, HTMT con intervalo, Fornell-Larcker y cargas cruzadas
    fiab = {f[0]: f for f in bloque(s, "Confiabilidad")["filas"]}
    assert set(fiab) == {"clima", "compromiso", "desempeno"}
    assert fiab["clima"][2] <= fiab["clima"][3] <= fiab["clima"][4]          # alfa ≤ rho_A ≤ CR
    htmt = bloque(s, "Validez discriminante (HTMT)")
    assert htmt["columnas"] == ["Par de constructos", "HTMT", "IC 95 %", "Lectura"]
    assert all(f[3] == "Se distinguen" for f in htmt["filas"])
    assert bloque(s, "Validez discriminante (criterio de Fornell-Larcker)")
    cruz = bloque(s, "Cargas cruzadas")
    col = {c: i for i, c in enumerate(cruz["columnas"])}
    for f in cruz["filas"]:
        propio = {"cli": "clima", "com": "compromiso", "des": "desempeno"}[f[0][:3]]
        assert abs(f[col[propio]]) == max(abs(v) for v in f[1:])
    # mediación: clima → compromiso → desempeno, con su intervalo y los efectos totales
    ind = bloque(s, "Efectos indirectos")["filas"]
    assert [f[0] for f in ind] == ["clima → compromiso → desempeno"]
    assert ind[0][1] == pytest.approx(0.4627 * 0.3241, abs=1e-3) and ind[0][-1].startswith("Mediación")
    tot = {f[0]: f for f in bloque(s, "Efectos totales")["filas"]}
    assert tot["clima → desempeno"][3] == pytest.approx(0.269, abs=1e-3)
    assert tot["clima → desempeno"][1] + tot["clima → desempeno"][2] == pytest.approx(tot["clima → desempeno"][3], abs=2e-3)
    # el diagrama usa el mismo contrato que el SEM por covarianzas
    grafo = next(b for b in s["bloques"] if b["tipo"] == "grafo")
    assert {n["id"] for n in grafo["nodos"] if n["tipo"] == "latente"} == {"clima", "compromiso", "desempeno"}
    assert {a["tipo"] for a in grafo["aristas"]} == {"carga", "regresion"}
    assert sum(a["tipo"] == "regresion" for a in grafo["aristas"]) == 4
    assert all(a["p"] is not None for a in grafo["aristas"])


def test_pls_es_reproducible_y_sin_remuestreo_no_inventa_pruebas(cliente, ds_id):
    a = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="PLS", replicas=200)
    b = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="PLS", replicas=200)
    assert bloque(a, "Modelo estructural")["filas"] == bloque(b, "Modelo estructural")["filas"]
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="PLS", replicas=0)
    assert bloque(s, "Modelo estructural")["columnas"] == ["Ruta", "Coeficiente", "f²", "Tamaño del efecto", "VIF"]
    assert "Sin remuestreo" in s["bloques"][0]["texto"]


def test_pls_formativo_y_solo_medicion(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["formativo"], estimador="PLS", replicas=200)
    med = bloque(s, "Modelo de medición")
    assert {f[1] for f in med["filas"] if f[0] == "clima"} == {"Formativo"}
    assert "clima" not in {f[0] for f in bloque(s, "Confiabilidad")["filas"]}
    assert all("clima" not in f[0] for f in bloque(s, "Validez discriminante (HTMT)")["filas"])
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDICION, estimador="PLS", replicas=0)
    assert bloque(s, "Modelo de medición") and bloque(s, "Validez discriminante (HTMT)")
    assert not any(b["tipo"] == "tabla" and b["titulo"].startswith("Modelo estructural") for b in s["bloques"])


@pytest.mark.parametrize("sintaxis, pista", [
    ("clima =~ cli1 + cli2 + cli3", "al menos dos constructos"),
    (MEDICION + "compromiso ~ clima\nclima ~ compromiso\ndesempeno ~ clima", "círculo"),
    (MEDICION + "compromiso ~ clima", "sin ninguna flecha"),
    ("clima =~ cli1 + cli2\ncompromiso =~ cli2 + com1\ncompromiso ~ clima", "dos constructos"),
    ("clima =~ cli1 + noexiste\ncompromiso =~ com1 + com2\ncompromiso ~ clima", "noexiste"),
    ("", "vacía"),
])
def test_pls_explica_los_modelos_que_no_puede_estimar(cliente, ds_id, sintaxis, pista):
    s = analizar(cliente, ds_id, "sem", sintaxis=sintaxis, estimador="PLS")
    errores = [b["texto"] for b in s["bloques"] if b["tipo"] == "texto" and b["nivel"] == "error"]
    assert errores and pista in errores[0], s["bloques"]
