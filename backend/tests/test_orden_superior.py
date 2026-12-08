"""Constructos de orden superior: PLS-SEM en dos etapas y segundo orden en el SEM por covarianzas.

Referencias externas (scripts/validar_orden_superior.R, con la encuesta de demostración): seminr 2.5.0
(higher_composite con method = two_stage) para PLS y lavaan 0.6.21 para el segundo orden por covarianzas.
Los valores están en orden_superior_referencia.csv.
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
    "reflectivo": MEDICION + "actitud =~ clima + compromiso\ndesempeno ~ actitud",
    "formativo": MEDICION + "actitud <~ clima + compromiso\nactitud ~ antiguedad\ndesempeno ~ actitud + antiguedad",
}
REF = pd.read_csv(Path(__file__).parent / "orden_superior_referencia.csv", keep_default_na=False)


def _ref(modelo, tipo, a, b):
    f = REF[(REF.modelo == modelo) & (REF.tipo == tipo) & (REF.a == a) & (REF.b == b)]
    assert len(f) == 1, f"sin referencia para {modelo} {tipo} {a} {b}"
    return float(f.valor.iloc[0])


def _texto(salida, nivel):
    return " ".join(b["texto"] for b in salida["bloques"] if b["tipo"] == "texto" and b["nivel"] == nivel)


def _exacto(salida, titulo):
    return next(b for b in salida["bloques"] if b["tipo"] == "tabla" and b["titulo"] == titulo)


def test_la_sintaxis_separa_las_dos_etapas():
    esp = pls.leer_sintaxis(MODELOS["formativo"])
    assert esp.superiores == {"actitud": ["clima", "compromiso"]} and esp.modo["actitud"] == "B"
    assert esp.constructos == ["antiguedad", "actitud", "desempeno"]            # las dimensiones salen de la segunda etapa
    assert esp.bloques["actitud"] == ["clima", "compromiso"]
    e1 = esp.etapa1                                                              # y en la primera heredan las flechas del superior
    assert "actitud" not in e1.constructos
    assert e1.rutas == {"clima": ["antiguedad"], "compromiso": ["antiguedad"], "desempeno": ["clima", "compromiso", "antiguedad"]}
    assert set(esp.columnas_datos) == {"cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "antiguedad"}


@pytest.mark.parametrize("nombre", list(MODELOS))
def test_las_dos_etapas_reproducen_a_seminr(nombre, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MODELOS[nombre])
    est = pls.Estimador(esp)
    res = est.resolver(df[esp.columnas_datos].dropna().to_numpy(float))
    m, m1, r1 = est.motor, est.dimensiones, res["etapa1"]
    comparados = 0

    def igual(tipo, a, b, valor):
        nonlocal comparados
        assert valor == pytest.approx(_ref(nombre, tipo, a, b), abs=1e-8), f"{tipo} {a} {b}"
        comparados += 1

    for d, x in m.pares_ruta:
        igual("ruta", esp.constructos[x], esp.constructos[d], res["B"][d, x])
    k = m.pos["actitud"]
    for j, dim in enumerate(esp.bloques["actitud"]):
        i = m.cortes[k].start + j
        igual("peso", dim, "actitud", res["W"][i, k])
        igual("carga", dim, "actitud", res["cruzadas"][i, k])
    for q, c in enumerate(esp.constructos):
        if m.pred[q]:
            igual("r2", "Rsq", c, res["r2"][q])
    for d, x in m1.pares_ruta:
        igual("ruta1", m1.esp.constructos[x], m1.esp.constructos[d], r1["B"][d, x])
    for q, c in enumerate(m1.esp.constructos):
        for j, ind in enumerate(m1.esp.bloques[c]):
            igual("carga1", ind, c, r1["cruzadas"][m1.cortes[q].start + j, q])
    if nombre == "reflectivo":
        f = pls._fiabilidad(m, res["R"], res)["actitud"]
        for clave, col in (("alfa", "alpha"), ("rho_a", "rhoA"), ("cr", "rhoC"), ("ave", "AVE")):
            igual("fiabilidad", "actitud", col, f[clave])
        (par,) = [i for i, (a, b) in enumerate(m.pares_htmt) if {esp.constructos[a], esp.constructos[b]} == {"desempeno", "actitud"}]
        igual("htmt", "desempeno", "actitud", res["htmt"][par])
    assert comparados >= 16


def test_orden_superior_pls_en_la_api(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["reflectivo"], estimador="PLS", replicas=200)
    assert not _texto(s, "error")
    assert "dos etapas" in _texto(s, "parrafo")
    dims = bloque(s, "Modelo de medición de las dimensiones")
    assert {f[0] for f in dims["filas"]} == {"clima", "compromiso"} and len(dims["filas"]) == 6
    assert len(dims["columnas"]) == 10                                            # con remuestreo también en la primera etapa
    assert {f[0] for f in bloque(s, "Confiabilidad y validez convergente de las dimensiones")["filas"]} == {"clima", "compromiso"}
    assert len(bloque(s, "Validez discriminante de las dimensiones")["filas"]) == 3
    med = {(f[0], f[2]): f for f in bloque(s, "Modelo de medición (cargas y pesos)")["filas"]}
    assert med[("actitud", "compromiso")][4] == pytest.approx(0.679461151493535, abs=6e-4)
    fiab = {f[0]: f for f in _exacto(s, "Confiabilidad y validez convergente")["filas"]}
    assert fiab["actitud"][1] == 2 and "dimensiones" in fiab["actitud"][-1]
    rutas = bloque(s, "Modelo estructural")["filas"]
    assert [f[0] for f in rutas] == ["actitud → desempeno"] and rutas[0][1] == pytest.approx(0.395678810061648, abs=6e-4)
    assert rutas[0][4] == "<0.001"
    grafo = next(b for b in s["bloques"] if b["tipo"] == "grafo")
    tipo = {n["id"]: n["tipo"] for n in grafo["nodos"]}
    assert tipo["actitud"] == tipo["clima"] == tipo["compromiso"] == "latente" and tipo["cli1"] == "observada"
    aristas = {(a["origen"], a["destino"]): a for a in grafo["aristas"]}
    assert aristas[("actitud", "clima")]["tipo"] == "carga" and aristas[("clima", "cli1")]["tipo"] == "carga"
    assert aristas[("clima", "cli1")]["p"] is not None
    assert len({a["id"] for a in grafo["aristas"]}) == len(grafo["aristas"])


def test_orden_superior_formativo_y_con_moderacion(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["formativo"], estimador="PLS", replicas=0)
    med = {(f[0], f[2]): f for f in bloque(s, "Modelo de medición (cargas y pesos)")["filas"]}
    assert med[("actitud", "clima")][1] == "Formativo" and med[("actitud", "clima")][4] == pytest.approx(0.308851181440121, abs=6e-4)
    rutas = {f[0]: f[1] for f in bloque(s, "Modelo estructural")["filas"]}
    assert rutas["antiguedad → actitud"] == pytest.approx(0.0124581123354102, abs=6e-4)
    moderado = MEDICION + "actitud =~ clima + compromiso\ndesempeno ~ actitud + antiguedad + actitud:antiguedad"
    s = analizar(cliente, ds_id, "sem", sintaxis=moderado, estimador="PLS", replicas=0)
    assert not _texto(s, "error") and len(bloque(s, "Moderación")["filas"]) == 3


@pytest.mark.parametrize("sintaxis, pista", [
    (MEDICION + "actitud =~ clima + compromiso + cli1\ndesempeno ~ actitud", "mezcla constructos"),
    (MEDICION + "actitud =~ clima + compromiso\ndesempeno ~ actitud + clima", "no puede tener flechas propias"),
    (MEDICION + "actitud =~ clima\ndesempeno ~ actitud", "una sola dimensión"),
    (MEDICION + "actitud =~ clima + compromiso\ntodo =~ actitud + desempeno\nantiguedad ~ todo", "solo se admiten dos niveles"),
    (MEDICION + "actitud =~ clima + compromiso\notra =~ clima + desempeno\nantiguedad ~ actitud + otra", "dimensión de dos constructos"),
    (MEDICION.replace("desempeno =~ des1 + des2 + des3", "") + "actitud =~ clima + compromiso", "Falta conectar actitud"),
])
def test_los_modelos_que_no_sirven_se_explican(cliente, ds_id, sintaxis, pista):
    assert pista in _texto(analizar(cliente, ds_id, "sem", sintaxis=sintaxis, estimador="PLS", replicas=0), "error")


def test_el_multigrupo_pls_avisa_y_no_pierde_el_resultado(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["reflectivo"], estimador="PLS", replicas=0, grupo="sexo")
    assert "todavía no está disponible" in _texto(s, "aviso")
    assert bloque(s, "Modelo estructural")["filas"]


def test_segundo_orden_por_covarianzas_reproduce_a_lavaan(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["reflectivo"], estimador="ML")
    assert not _texto(s, "error")
    cargas = {(f[0], f[2]): f[4] for f in bloque(s, "Modelo de medición")["filas"]}
    assert cargas[("actitud", "clima")] == pytest.approx(_ref("lavaan", "=~", "actitud", "clima"), abs=2e-3)
    assert cargas[("actitud", "compromiso")] == pytest.approx(_ref("lavaan", "=~", "actitud", "compromiso"), abs=2e-3)
    reg = bloque(s, "Modelo estructural")["filas"]                                # las dimensiones ya no salen como regresiones
    assert [(f[0], f[2]) for f in reg] == [("desempeno", "actitud")]
    assert reg[0][4] == pytest.approx(_ref("lavaan", "~", "desempeno", "actitud"), abs=2e-3)
    ajuste = {f[0]: f[1] for f in bloque(s, "Índices de ajuste")["filas"]}
    assert ajuste["Chi-cuadrado"] == pytest.approx(_ref("lavaan", "ajuste", "chisq", ""), abs=0.02) and ajuste["gl"] == 24
    fiab = {f[0]: f for f in bloque(s, "Confiabilidad")["filas"]}
    assert fiab["actitud"][1] == 2 and fiab["actitud"][2] is None and 0.7 < fiab["actitud"][3] < 0.85
    fl = bloque(s, "Validez discriminante")
    pos = {c: i for i, c in enumerate(fl["columnas"])}
    corr = {(f[0], c): f[pos[c]] for f in fl["filas"] for c in fl["columnas"][1:]}
    for a, b in (("clima", "compromiso"), ("clima", "desempeno"), ("compromiso", "desempeno")):
        valor = corr[(b, a)] if corr[(b, a)] is not None else corr[(a, b)]
        assert valor == pytest.approx(_ref("lavaan", "corr", a, b), abs=3e-3)
    assert corr[("clima", "actitud")] == pytest.approx(_ref("lavaan", "=~", "actitud", "clima"), abs=2e-3)
    assert any("Se cumple para todos" in n for n in fl["notas"])
    assert [f[0] for f in bloque(s, "R cuadrado")["filas"]] == ["desempeno"]
    grafo = next(b for b in s["bloques"] if b["tipo"] == "grafo")
    aristas = {(a["origen"], a["destino"]): a["tipo"] for a in grafo["aristas"]}
    assert aristas[("actitud", "clima")] == "carga" and aristas[("actitud", "desempeno")] == "regresion"


def test_multigrupo_por_covarianzas_con_segundo_orden(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["reflectivo"], estimador="ML", grupo="sexo")
    assert not _texto(s, "error")
    assert len(bloque(s, "Invarianza")["filas"]) >= 3
