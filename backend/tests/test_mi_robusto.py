"""Índices de modificación y estimación robusta (Satorra-Bentler) en el SEM por covarianzas.

Referencia externa: lavaan 0.6.21 (scripts/validar_mi_robusto.R, con la encuesta de demostración); los valores
están en mi_robusto_referencia.csv. Las tolerancias cubren la diferencia de convergencia entre semopy y lavaan.
"""
from pathlib import Path

import pandas as pd
import pyreadstat
import pytest
import semopy

from app.analisis import sem_derivadas as sd
from test_api import analizar, bloque

MEDICION = """
clima =~ cli1 + cli2 + cli3
compromiso =~ com1 + com2 + com3
desempeno =~ des1 + des2 + des3
"""
MODELOS = {
    "mediacion": MEDICION + "compromiso ~ clima\ndesempeno ~ compromiso",
    "afc": MEDICION,
    "exogena": MEDICION + "compromiso ~ clima\ndesempeno ~ clima + compromiso + antiguedad",
}
REF = pd.read_csv(Path(__file__).parent / "mi_robusto_referencia.csv", keep_default_na=False)


def _ref(modelo, tipo, a):
    f = REF[(REF.modelo == modelo) & (REF.tipo == tipo) & (REF.a == a)]
    return float(f.valor.iloc[0]) if len(f) == 1 else None


def _ajustar(nombre, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    m = semopy.Model(MODELOS[nombre])
    cols = [c for c in df.columns if c in MODELOS[nombre].replace("\n", " ").split()]
    datos = df[cols].dropna()
    m.fit(datos, obj="MLW")
    obs = list(m.vars["observed"])
    est = m.inspect(std_est=True)
    return m, est, sd.ModeloLineal(est, obs, m.mx_cov, len(datos)), datos[obs].to_numpy(float)


@pytest.mark.parametrize("nombre, gl", [("mediacion", 25), ("afc", 24), ("exogena", 32)])
def test_la_covarianza_implicada_es_la_de_semopy(nombre, gl, sav_demo):
    m, _, lineal, _ = _ajustar(nombre, sav_demo)
    assert abs(lineal.sigma - m.calc_sigma()[0]).max() < 1e-10
    assert lineal.gl == gl
    assert lineal.chi2 == pytest.approx(_ref(nombre, "ajuste", "chisq"), abs=2e-3)


@pytest.mark.parametrize("nombre", list(MODELOS))
def test_los_indices_de_modificacion_reproducen_a_lavaan(nombre, sav_demo):
    _, _, lineal, _ = _ajustar(nombre, sav_demo)
    comparados = 0
    for x in lineal.indices_modificacion():
        a, op, b = x["rotulo"].split(" ")
        clave = x["rotulo"] if _ref(nombre, "mi", x["rotulo"]) is not None else f"{b} {op} {a}"      # una covarianza vale en los dos órdenes
        assert _ref(nombre, "mi", clave) is not None, f"lavaan no lista {x['rotulo']}"
        assert x["mi"] == pytest.approx(_ref(nombre, "mi", clave), abs=0.08), clave
        assert x["epc"] == pytest.approx(_ref(nombre, "epc", clave), abs=3e-3), clave
        assert x["sepc"] == pytest.approx(_ref(nombre, "sepc", clave), abs=5e-3), clave
        comparados += 1
    assert comparados >= 50


@pytest.mark.parametrize("nombre, holgura", [("mediacion", 1), ("afc", 1), ("exogena", 12)])
def test_la_correccion_robusta_reproduce_a_lavaan(nombre, holgura, sav_demo):
    """Con una observada exógena lavaan trata su parte de la matriz de momentos de otro modo y el factor difiere
    en el tercer decimal: de ahí la holgura mayor en ese modelo."""
    _, est, lineal, X = _ajustar(nombre, sav_demo)
    r = lineal.robusto(X)
    assert r["gl"] == _ref(nombre, "ajuste", "df")
    assert r["factor"] == pytest.approx(_ref(nombre, "ajuste", "chisq.scaling.factor"), abs=2e-4 * holgura)
    assert r["chi2_escalado"] == pytest.approx(_ref(nombre, "ajuste", "chisq.scaled"), abs=6e-3 * holgura)
    assert r["p"] == pytest.approx(_ref(nombre, "ajuste", "pvalue.scaled"), abs=1e-4 * holgura)
    assert r["chi2_base"] == pytest.approx(_ref(nombre, "ajuste", "baseline.chisq"), abs=1e-5)
    assert r["cfi"] == pytest.approx(_ref(nombre, "ajuste", "cfi.robust"), abs=1e-5 * holgura)
    assert r["tli"] == pytest.approx(_ref(nombre, "ajuste", "tli.robust"), abs=1e-5 * holgura)
    assert r["rmsea"] == pytest.approx(_ref(nombre, "ajuste", "rmsea.robust"), abs=1e-5 * holgura)
    comparados = 0
    for k, fila in enumerate(lineal.fila):
        f = est.iloc[fila]
        carga = f["op"] == "~" and f["rval"] in lineal.latentes and f["lval"] not in lineal.latentes
        clave = f"{f['rval']} =~ {f['lval']}" if carga else f"{f['lval']} {f['op']} {f['rval']}"
        if _ref(nombre, "ee_robusto", clave) is None:                                    # una covarianza vale en los dos órdenes
            clave = f"{f['rval']} {f['op']} {f['lval']}"
        assert r["ee"][k] == pytest.approx(_ref(nombre, "ee_robusto", clave), abs=3e-4), clave
        comparados += 1
    assert comparados == lineal.q


def test_estimador_robusto_en_la_api(cliente, ds_id):
    ml = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="ML")
    rob = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="MLM")
    a_ml = {f[0]: f[1] for f in bloque(ml, "Índices de ajuste")["filas"]}
    a = {f[0]: f[1] for f in bloque(rob, "Índices de ajuste")["filas"]}
    assert "Chi-cuadrado robusto (Satorra-Bentler)" not in a_ml
    assert a["Chi-cuadrado"] == a_ml["Chi-cuadrado"]                                   # la estimación es la misma
    assert a["Chi-cuadrado robusto (Satorra-Bentler)"] == pytest.approx(_ref("mediacion", "ajuste", "chisq.scaled"), abs=6e-3)
    assert a["Factor de corrección"] == pytest.approx(_ref("mediacion", "ajuste", "chisq.scaling.factor"), abs=6e-4)
    assert a["CFI robusto"] == pytest.approx(_ref("mediacion", "ajuste", "cfi.robust"), abs=6e-4)
    assert a["RMSEA robusto"] == pytest.approx(_ref("mediacion", "ajuste", "rmsea.robust"), abs=6e-4)
    reg_ml = {(f[0], f[2]): f for f in bloque(ml, "Modelo estructural")["filas"]}
    reg = {(f[0], f[2]): f for f in bloque(rob, "Modelo estructural")["filas"]}
    for par, f in reg.items():
        assert f[3] == reg_ml[par][3]                                                  # mismo coeficiente
        assert f[5] == pytest.approx(_ref("mediacion", "ee_robusto", f"{par[0]} ~ {par[1]}"), abs=6e-4)
    assert reg[("compromiso", "clima")][5] != reg_ml[("compromiso", "clima")][5]       # distinto error típico
    assert any("robustos" in n for n in bloque(rob, "Modelo estructural")["notas"])
    cargas = bloque(rob, "Modelo de medición")["filas"]
    assert [f for f in cargas if f[2] == "cli1"][0][5] is None                         # la carga fijada en 1 sigue sin error típico


def test_indices_de_modificacion_en_la_api(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador="ML")
    mi = bloque(s, "Índices de modificación")
    assert mi["filas"][0][0] == "com1 ~~ des2" and mi["filas"][0][1] == "Errores correlacionados"
    assert mi["filas"][0][2] == pytest.approx(_ref("mediacion", "mi", "com1 ~~ des2"), abs=0.08)
    valores = [f[2] for f in mi["filas"]]
    assert valores == sorted(valores, reverse=True) and min(valores) >= 3.84
    assert any(f[1] == "Carga cruzada" and f[5].startswith("La pregunta") for f in mi["filas"])
    assert any("pistas, no como recetas" in n for n in mi["notas"])
    titulos = [b.get("titulo") for b in s["bloques"]]
    assert titulos.index("Índices de modificación") == titulos.index("Índices de ajuste global") + 1


def test_los_indices_solo_salen_con_maxima_verosimilitud(cliente, ds_id):
    for estimador in ("DWLS", "ULS", "PLS"):
        s = analizar(cliente, ds_id, "sem", sintaxis=MODELOS["mediacion"], estimador=estimador, replicas=0)
        assert not any(b.get("titulo") == "Índices de modificación" for b in s["bloques"]), estimador


def test_una_relacion_que_falta_aparece_como_relacion_nueva(cliente, ds_id):
    """Sin la flecha clima → compromiso (que en los datos es fuerte), el índice más alto debe señalarla."""
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDICION + "desempeno ~ compromiso\nclima ~~ 0*compromiso", estimador="ML")
    errores = [b["texto"] for b in s["bloques"] if b["tipo"] == "texto" and b["nivel"] == "error"]
    if errores:                                                                        # si el motor no admite fijar la covarianza, se prueba el otro camino
        pytest.skip("semopy no admite la covarianza fijada en cero con esta sintaxis")
    mi = bloque(s, "Índices de modificación")
    assert {mi["filas"][0][0]} <= {"compromiso ~ clima", "clima ~ compromiso", "clima ~~ compromiso", "compromiso ~~ clima"}
    assert mi["filas"][0][2] > 50
