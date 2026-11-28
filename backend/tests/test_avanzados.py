"""ANOVA de medidas repetidas, regresión ordinal, predicciones de la regresión y guardar el conglomerado como variable.
Cada cifra se contrasta con statsmodels, scipy o la fórmula escrita de otra manera."""
import io
import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats
from statsmodels.miscmodels.ordinal_model import OrderedModel
from statsmodels.stats.anova import AnovaRM


def _tabla(salida, titulo):
    return next(b for b in salida["bloques"] if b.get("titulo", "").startswith(titulo))


def _filas(tabla):
    return [dict(zip(tabla["columnas"], f)) for f in tabla["filas"]]


def _subir(cliente, df, nombre):
    r = cliente.post("/api/datasets", files={"archivo": (nombre, df.to_csv(index=False).encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _analizar(cliente, id, proc, **parametros):
    r = cliente.post(f"/api/datasets/{id}/analisis/{proc}", json=parametros)
    assert r.status_code == 200, r.text
    return r.json()


def _p(x):
    return 0.0005 if x == "<0.001" else float(x)


@pytest.fixture(scope="module")
def repetidas(cliente):
    """40 casos medidos tres veces, con varianzas muy distintas entre las diferencias (no hay esfericidad)."""
    rng = np.random.default_rng(12)
    base = rng.normal(50, 8, 40)
    df = pd.DataFrame({"t1": base + rng.normal(0, 1, 40), "t2": base + 2 + rng.normal(0, 1, 40), "t3": base + 3 + rng.normal(0, 9, 40)})
    return _subir(cliente, df, "rm.csv"), df


def test_medidas_repetidas_frente_a_statsmodels(cliente, repetidas):
    id, df = repetidas
    s = _analizar(cliente, id, "anova_medidas_repetidas", variables=["t1", "t2", "t3"])
    largo = df.reset_index().melt(id_vars="index", var_name="momento", value_name="y")
    ref = AnovaRM(largo, "y", "index", within=["momento"]).fit().anova_table
    ef = {f["Fuente"]: f for f in _filas(_tabla(s, "Pruebas de efectos intra-sujetos"))}
    asumida = ef["Esfericidad asumida"]
    assert abs(asumida["F"] - ref["F Value"].iloc[0]) < 0.001 and asumida["gl"] == 2
    assert abs(_p(asumida["Sig."]) - max(ref["Pr > F"].iloc[0], 0.0005 if ref["Pr > F"].iloc[0] < 0.001 else 0)) < 0.002
    assert ef["Error (esfericidad asumida)"]["gl"] == 78
    # épsilon de Greenhouse-Geisser por otro camino: con los autovalores de la covarianza doblemente centrada
    S = np.cov(df.values, rowvar=False)
    C = np.eye(3) - np.ones((3, 3)) / 3
    lam = np.linalg.eigvalsh(C @ S @ C)
    lam = lam[lam > 1e-9]
    gg = lam.sum() ** 2 / (2 * (lam ** 2).sum())
    mau = _filas(_tabla(s, "Prueba de esfericidad de Mauchly"))[0]
    assert abs(mau["Épsilon de Greenhouse-Geisser"] - gg) < 0.001
    assert abs(mau["W de Mauchly"] - lam.prod() / (lam.mean() ** 2)) < 0.001
    assert _p(mau["Sig."]) < 0.05 and gg < 0.75                                  # así se generaron los datos
    assert abs(ef["Greenhouse-Geisser"]["gl"] - 2 * gg) < 0.002
    assert _p(ef["Greenhouse-Geisser"]["Sig."]) >= _p(asumida["Sig."])           # la corrección nunca hace la prueba más fácil
    assert mau["Épsilon de Huynh-Feldt"] >= mau["Épsilon de Greenhouse-Geisser"]
    assert "Greenhouse-Geisser" in _tabla(s, "Pruebas de efectos intra-sujetos")["notas"][0]
    # comparaciones por pares: t pareada con Bonferroni
    par = {(f["Medición (I)"], f["Medición (J)"]): f for f in _filas(_tabla(s, "Comparaciones por pares"))}
    t = stats.ttest_rel(df.t1, df.t2)
    assert abs(par[("t1", "t2")]["Diferencia de medias (I-J)"] - (df.t1 - df.t2).mean()) < 0.001
    assert abs(_p(par[("t1", "t2")]["Sig."]) - max(min(1, t.pvalue * 3), 0.0005)) < 0.001
    assert s["bloques"][-1]["tipo"] == "figura" and "nan" not in s["bloques"][-1]["svg"]


def test_medidas_repetidas_con_dos_mediciones_equivale_a_la_t_pareada(cliente, repetidas):
    id, df = repetidas
    s = _analizar(cliente, id, "anova_medidas_repetidas", variables=["t1", "t2"])
    f = _filas(_tabla(s, "Pruebas de efectos intra-sujetos"))[0]
    assert abs(f["F"] - stats.ttest_rel(df.t1, df.t2).statistic ** 2) < 0.01     # con dos mediciones, F = t²
    assert not any(b.get("titulo", "").startswith(("Prueba de esfericidad", "Comparaciones por pares")) for b in s["bloques"])
    assert _analizar(cliente, id, "anova_medidas_repetidas", variables=["t1"])["bloques"][0]["nivel"] == "error"


@pytest.fixture(scope="module")
def ordinal(cliente):
    rng = np.random.default_rng(4)
    n = 500
    x1, x2 = rng.normal(size=n), rng.normal(size=n)
    latente = 1.2 * x1 - 0.7 * x2 + rng.logistic(size=n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "satisf": np.digitize(latente, [-1.5, 0, 1.5]) + 1, "grupo": rng.integers(1, 4, n)})
    return _subir(cliente, df, "ordinal.csv"), df


def test_regresion_ordinal_frente_a_statsmodels(cliente, ordinal):
    id, df = ordinal
    s = _analizar(cliente, id, "regresion_ordinal", dependiente="satisf", independientes=["x1", "x2"])
    y = pd.Categorical(df.satisf, categories=[1, 2, 3, 4], ordered=True)
    m = OrderedModel(y, df[["x1", "x2"]], distr="logit").fit(method="bfgs", disp=0)
    est = {f["Variable"]: f for f in _filas(_tabla(s, "Estimaciones de los parámetros"))}
    assert abs(est["x1"]["B"] - m.params["x1"]) < 0.002 and abs(est["x2"]["B"] - m.params["x2"]) < 0.002
    assert abs(est["x1"]["Exp(B)"] - math.exp(m.params["x1"])) < 0.01
    assert 0.9 < est["x1"]["B"] < 1.5 and -1.0 < est["x2"]["B"] < -0.4          # recupera los coeficientes con que se generó
    cortes = [f["Estimación"] for f in _filas(_tabla(s, "Umbrales"))]
    assert len(cortes) == 3 and cortes == sorted(cortes) and abs(cortes[1]) < 0.35 and abs(cortes[0] + 1.5) < 0.4
    # -2LL del modelo sin predictores: el de las proporciones observadas
    cuentas = df.satisf.value_counts()
    ll0 = float((cuentas * np.log(cuentas / len(df))).sum())
    aj = {f["Modelo"]: f for f in _filas(_tabla(s, "Información sobre el ajuste"))}
    assert abs(aj["Solo los umbrales"]["-2 log de la verosimilitud"] - (-2 * ll0)) < 0.01
    assert abs(aj["Final"]["Chi-cuadrado"] - 2 * (m.llf - ll0)) < 0.02 and aj["Final"]["gl"] == 2
    r2 = _filas(_tabla(s, "Pseudo R cuadrado"))[0]
    assert abs(r2["McFadden"] - (1 - m.llf / ll0)) < 0.001 and r2["Nagelkerke"] > r2["Cox y Snell"]
    cl = _filas(_tabla(s, "Clasificación"))[0]
    assert cl["N"] == 500 and cl["Porcentaje correcto"] > 100 * cuentas.max() / 500 - 1
    dos = pd.DataFrame({"y": [0, 1] * 30, "x": np.arange(60.0)})
    id2 = _subir(cliente, dos, "dos.csv")
    assert "logística binaria" in _analizar(cliente, id2, "regresion_ordinal", dependiente="y", independientes=["x"])["bloques"][0]["texto"]
    assert "continua" in _analizar(cliente, id, "regresion_ordinal", dependiente="x1", independientes=["x2"])["bloques"][0]["texto"]


def test_predicciones_de_la_regresion_lineal(cliente, ordinal):
    id, df = ordinal
    df = df.assign(y=3 + 2 * df.x1 - df.x2 + np.random.default_rng(1).normal(0, 1, len(df)))
    id = _subir(cliente, df, "pred.csv")
    s = _analizar(cliente, id, "regresion_lineal", dependiente="y", independientes=["x1", "x2"], predecir="x1 = 1, x2 = 0\nx2 = -1; x1 = 9")
    m = sm.OLS(df.y, sm.add_constant(df[["x1", "x2"]])).fit()
    ref = m.get_prediction(pd.DataFrame({"const": [1.0, 1.0], "x1": [1.0, 9.0], "x2": [0.0, -1.0]})).summary_frame(alpha=0.05)
    pr = _filas(_tabla(s, "Predicciones"))
    for i in range(2):
        assert abs(pr[i]["Valor pronosticado"] - ref["mean"].iloc[i]) < 0.001
        assert abs(pr[i]["IC 95 % de la media: inferior"] - ref["mean_ci_lower"].iloc[i]) < 0.001
        assert abs(pr[i]["Intervalo de predicción 95 %: superior"] - ref["obs_ci_upper"].iloc[i]) < 0.001
        assert pr[i]["Intervalo de predicción 95 %: inferior"] < pr[i]["IC 95 % de la media: inferior"]        # el de predicción es más ancho
    assert pr[0]["Fuera del rango de los datos"] == "No" and pr[1]["Fuera del rango de los datos"] == "Sí"      # x1 = 9 es una extrapolación
    # sin el campo, la salida es la de siempre; con un escenario incompleto, se avisa y la regresión sigue
    sin = _analizar(cliente, id, "regresion_lineal", dependiente="y", independientes=["x1", "x2"])
    assert not any(b.get("titulo") == "Predicciones" for b in sin["bloques"])
    mal = _analizar(cliente, id, "regresion_lineal", dependiente="y", independientes=["x1", "x2"], predecir="x1 = 1")
    aviso = next(b for b in mal["bloques"] if b["tipo"] == "texto")
    assert aviso["nivel"] == "aviso" and "falta el valor de x2" in aviso["texto"] and _tabla(mal, "Coeficientes")


def test_guardar_el_conglomerado_como_variable(cliente):
    rng = np.random.default_rng(8)
    filas = [{"ingreso": cx * 1000 + rng.normal(0, 300), "edad": 30 + cy + rng.normal(0, 0.5)} for (cx, cy), n in zip([(0, 0), (6, 6), (0, 9)], (40, 30, 20)) for _ in range(n)]
    df = pd.DataFrame(filas)
    df.loc[5, "edad"] = np.nan                                       # un caso incompleto: no entra en el análisis
    id = _subir(cliente, df, "seg.csv")
    s = _analizar(cliente, id, "conglomerados_k_medias", variables=["ingreso", "edad"], k=3, guardar_como="segmento")
    assert "Se creó la variable segmento" in s["bloques"][0]["texto"]
    det = cliente.get(f"/api/datasets/{id}").json()
    var = next(v for v in det["variables"] if v["nombre"] == "segmento")
    assert var["medida"] == "nominal" and var["etiquetas_valores"]["1"] == "Conglomerado 1"
    d = pd.read_csv(io.BytesIO(cliente.get(f"/api/datasets/{id}/exportar", params={"formato": "csv"}).content), sep=None, engine="python")
    assert math.isnan(d.segmento[5]) and d.segmento.notna().sum() == 89
    assert sorted(d.segmento.value_counts().tolist()) == [20, 30, 39]
    assert d.segmento[:5].nunique() == 1 and d.segmento[0] == 1     # los 40 primeros son el grupo más grande: conglomerado 1
    # la variable guardada sirve de factor en otro análisis
    an = _analizar(cliente, id, "anova_un_factor", dependientes=["ingreso"], factor="segmento")
    assert _p(_tabla(an, "ANOVA")["filas"][0][5]) < 0.001
    # el jerárquico también la guarda; un nombre inválido se avisa y no rompe el análisis
    s = _analizar(cliente, id, "conglomerados_jerarquico", variables=["ingreso", "edad"], guardar_como="grupo_j")
    assert any("Se creó la variable grupo_j" in b.get("texto", "") for b in s["bloques"])
    mal = _analizar(cliente, id, "conglomerados_k_medias", variables=["ingreso", "edad"], k=3, guardar_como="mi grupo")
    assert mal["bloques"][0]["nivel"] == "aviso" and _tabla(mal, "Centros de los conglomerados")
    assert "mi grupo" not in [v["nombre"] for v in cliente.get(f"/api/datasets/{id}").json()["variables"]]
