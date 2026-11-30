"""ANCOVA, MANOVA, regresión multinomial, análisis discriminante, series de tiempo, agregar y fundir archivos.
Cada cifra se contrasta con statsmodels, con numpy o con la fórmula escrita de otra manera."""
import io
import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from statsmodels.formula.api import ols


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


def _datos(cliente, id):
    return pd.read_csv(io.BytesIO(cliente.get(f"/api/datasets/{id}/exportar", params={"formato": "csv"}).content), sep=None, engine="python")


def _p(x):
    return 0.0005 if x == "<0.001" else float(x)


@pytest.fixture(scope="module")
def grupos(cliente):
    """Tres grupos, dos resultados y una covariable que explica buena parte del primero."""
    rng = np.random.default_rng(21)
    n = 240
    g = np.repeat([1, 2, 3], n // 3)
    edad = rng.normal(40, 8, n) + 3 * g
    y1 = 10 + 0.5 * edad + 2.0 * (g == 3) + rng.normal(0, 2, n)
    y2 = 5 + 1.5 * (g == 2) + rng.normal(0, 1.5, n)
    y3 = rng.normal(0, 1, n) + 0.8 * (g == 1)
    df = pd.DataFrame({"g": g, "edad": edad, "y1": y1, "y2": y2, "y3": y3})
    return _subir(cliente, df, "grupos.csv"), df


def test_ancova_frente_a_statsmodels(cliente, grupos):
    id, df = grupos
    s = _analizar(cliente, id, "ancova", dependiente="y1", factor="g", covariables=["edad"])
    m = ols("y1 ~ C(g, Sum) + edad", data=df).fit()
    ref = sm.stats.anova_lm(m, typ=3)
    ef = {f["Fuente"].split(" (")[0]: f for f in _filas(_tabla(s, "Pruebas de los efectos"))}
    assert abs(ef["g"]["F"] - ref.loc["C(g, Sum)", "F"]) < 0.01 and abs(ef["edad"]["F"] - ref.loc["edad", "F"]) < 0.01
    sc, sce = ref.loc["C(g, Sum)", "sum_sq"], ref.loc["Residual", "sum_sq"]
    assert abs(ef["g"]["Eta cuadrado parcial"] - sc / (sc + sce)) < 0.001 and ef["Error"]["gl"] == 236
    # medias ajustadas: la predicción de cada grupo con la covariable en su media general
    aj = {f["g"]: f["Media ajustada"] for f in _filas(_tabla(s, "Medias marginales estimadas"))}
    for g in (1, 2, 3):
        esperado = float(m.predict(pd.DataFrame({"g": [g], "edad": [df.edad.mean()]})).iloc[0])
        assert abs(aj[str(g)] - esperado) < 0.001
    obs = df.groupby("g").y1.mean()
    assert (obs[3] - obs[1]) > (aj["3"] - aj["1"]) + 1          # sin ajustar, la diferencia se infla por la edad
    assert abs((aj["3"] - aj["1"]) - 2.0) < 0.9                 # ajustada, vuelve al efecto con que se generaron los datos
    pend = _filas(_tabla(s, "Homogeneidad de las pendientes"))[0]
    inter = ols("y1 ~ C(g, Sum) * edad", data=df).fit()
    assert abs(pend["F"] - sm.stats.anova_lm(m, inter)["F"].iloc[1]) < 0.01 and _p(pend["Sig."]) > 0.05
    assert _analizar(cliente, id, "ancova", dependiente="y1", factor="g", covariables=[])["bloques"][0]["nivel"] == "error"


def test_manova_lambda_de_wilks_por_determinantes(cliente, grupos):
    id, df = grupos
    s = _analizar(cliente, id, "manova", dependientes=["y1", "y2", "y3"], factor="g")
    X = df[["y1", "y2", "y3"]].values
    T = (X - X.mean(0)).T @ (X - X.mean(0))
    W = sum((X[df.g.values == k] - X[df.g.values == k].mean(0)).T @ (X[df.g.values == k] - X[df.g.values == k].mean(0)) for k in (1, 2, 3))
    c = {f["Estadístico"]: f for f in _filas(_tabla(s, "Contrastes multivariados"))}
    assert abs(c["Lambda de Wilks"]["Valor"] - np.linalg.det(W) / np.linalg.det(T)) < 0.0005
    vals = np.linalg.eigvals(np.linalg.inv(W) @ (T - W)).real
    assert abs(c["Traza de Pillai"]["Valor"] - (vals / (1 + vals)).sum()) < 0.0005
    assert abs(c["Traza de Hotelling-Lawley"]["Valor"] - vals.sum()) < 0.0005 and abs(c["Raíz mayor de Roy"]["Valor"] - vals.max()) < 0.0005
    assert all(_p(f["Sig."]) < 0.001 for f in c.values())
    uni = {f["Variable dependiente"]: f for f in _filas(_tabla(s, "Pruebas univariadas"))}
    assert abs(uni["y2"]["F"] - sm.stats.anova_lm(ols("y2 ~ C(g)", data=df).fit()).loc["C(g)", "F"]) < 0.01 and uni["y2"]["gl2"] == 237
    assert _analizar(cliente, id, "manova", dependientes=["y1"], factor="g")["bloques"][0]["nivel"] == "error"


def test_multinomial_frente_a_statsmodels(cliente, grupos):
    id, df = grupos
    s = _analizar(cliente, id, "regresion_multinomial", dependiente="g", independientes=["y2", "y3"])
    m = sm.MNLogit(df.g.values - 1, sm.add_constant(df[["y2", "y3"]])).fit(disp=0)
    est = {(f["Categoría (frente a la de referencia)"], f["Variable"]): f for f in _filas(_tabla(s, "Estimaciones de los parámetros"))}
    assert abs(est[("2", "y2")]["B"] - np.asarray(m.params)[1, 0]) < 0.002 and abs(est[("3", "y3")]["B"] - np.asarray(m.params)[2, 1]) < 0.002
    assert abs(est[("2", "y2")]["Exp(B)"] - math.exp(np.asarray(m.params)[1, 0])) < 0.01 and est[("2", "y2")]["Exp(B)"] > 1 > est[("2", "y3")]["Exp(B)"]
    aj = _filas(_tabla(s, "Información sobre el ajuste"))[0]
    assert abs(aj["-2 log de la verosimilitud"] - (-2 * m.llf)) < 0.01 and aj["gl"] == 4 and abs(aj["McFadden"] - m.prsquared) < 0.001
    cl = _tabla(s, "Clasificación")["filas"]
    assert sum(sum(f[1:4]) for f in cl[:3]) == 240
    assert abs(cl[3][4] - 100 * float((np.asarray(m.predict()).argmax(1) == df.g.values - 1).mean())) < 0.1
    dos = _subir(cliente, pd.DataFrame({"y": [0, 1] * 30, "x": np.arange(60.0)}), "dos.csv")
    assert "binaria" in _analizar(cliente, dos, "regresion_multinomial", dependiente="y", independientes=["x"])["bloques"][0]["texto"]


def test_discriminante_autovalores_wilks_y_clasificacion(cliente):
    rng = np.random.default_rng(6)
    centros = [(0, 0, 0), (4, 0, 1), (0, 4, 1)]
    filas = [{"g": k + 1, "a": c[0] + rng.normal(), "b": c[1] + rng.normal(), "c": c[2] + rng.normal()} for k, c in enumerate(centros) for _ in range(50)]
    df = pd.DataFrame(filas).sample(frac=1, random_state=2).reset_index(drop=True)
    id = _subir(cliente, df, "disc.csv")
    s = _analizar(cliente, id, "analisis_discriminante", grupo="g", variables=["a", "b", "c"])
    X = df[["a", "b", "c"]].values
    W = sum((X[df.g.values == k] - X[df.g.values == k].mean(0)).T @ (X[df.g.values == k] - X[df.g.values == k].mean(0)) for k in (1, 2, 3))
    T = (X - X.mean(0)).T @ (X - X.mean(0))
    vals = np.sort(np.linalg.eigvals(np.linalg.inv(W) @ (T - W)).real)[::-1][:2]
    au = _filas(_tabla(s, "Autovalores"))
    assert len(au) == 2 and all(abs(au[i]["Autovalor"] - vals[i]) < 0.001 for i in range(2))
    assert abs(au[0]["Correlación canónica"] - math.sqrt(vals[0] / (1 + vals[0]))) < 0.001 and abs(au[1]["% acumulado"] - 100) < 0.01
    lam = _filas(_tabla(s, "Lambda de Wilks"))
    assert abs(lam[0]["Lambda de Wilks"] - np.linalg.det(W) / np.linalg.det(T)) < 0.0005 and lam[0]["gl"] == 6 and lam[1]["gl"] == 2
    cl = _tabla(s, "Resultados de la clasificación")["filas"]
    assert cl[3][4] > 95 and sum(sum(f[1:4]) for f in cl[:3]) == 150            # grupos bien separados: casi todos bien clasificados
    cen = _tabla(s, "Funciones en los centroides")["filas"]
    assert abs(sum(50 * f[1] for f in cen)) < 0.01                               # las funciones están centradas en la media general
    # la varianza dentro de los grupos de cada función vale 1: es la escala que usa SPSS
    est = np.array([[f[1], f[2]] for f in _tabla(s, "Coeficientes estandarizados")["filas"]])
    coef = est / np.sqrt(np.diag(W / 147))[:, None]
    assert np.allclose(np.diag(coef.T @ (W / 147) @ coef), 1, atol=0.01)
    assert _analizar(cliente, id, "analisis_discriminante", grupo="g", variables=["a"])["bloques"][0]["nivel"] == "error"


def test_serie_de_tiempo_tendencia_y_estacionalidad(cliente):
    t = np.arange(1, 49)
    patron = np.tile([10, -5, 0, -5], 12)
    df = pd.DataFrame({"ventas": 100 + 2 * t + patron + np.random.default_rng(3).normal(0, 0.8, 48), "recta": 50 + 3.0 * t})
    id = _subir(cliente, df, "serie.csv")
    s = _analizar(cliente, id, "serie_tiempo", variable="ventas", periodo=4, pronosticos=8)
    pron = [f["Pronóstico"] for f in _filas(_tabla(s, "Pronósticos"))]
    esperado = 100 + 2 * np.arange(49, 57) + np.tile([10, -5, 0, -5], 2)
    assert np.abs(np.array(pron) - esperado).max() < 3                           # continúa la tendencia y repite el patrón
    est = [f["Efecto estacional"] for f in _filas(_tabla(s, "Índices estacionales"))]
    assert est.index(max(est)) == 0 and max(est) - min(est) > 12
    ajuste = {f[0]: f[1] for f in _tabla(s, "Bondad del ajuste")["filas"]}
    assert ajuste["Error porcentual absoluto medio (MAPE, %)"] < 2
    lim = _filas(_tabla(s, "Pronósticos"))
    assert (lim[7]["Límite superior 95 % (aprox.)"] - lim[7]["Límite inferior 95 % (aprox.)"]) > (lim[0]["Límite superior 95 % (aprox.)"] - lim[0]["Límite inferior 95 % (aprox.)"])
    fig = s["bloques"][-1]
    assert fig["tipo"] == "figura" and fig["svg"].count("<polyline") == 3 and "nan" not in fig["svg"]
    # sin estacionalidad, una recta perfecta se pronostica exacta
    r = _analizar(cliente, id, "serie_tiempo", variable="recta", periodo=0, pronosticos=3)
    assert np.allclose([f["Pronóstico"] for f in _filas(_tabla(r, "Pronósticos"))], [197, 200, 203], atol=0.5)
    assert not any(b.get("titulo") == "Índices estacionales" for b in r["bloques"])
    assert "dos ciclos" in _analizar(cliente, id, "serie_tiempo", variable="ventas", periodo=30)["bloques"][0]["texto"]
    hueco = _subir(cliente, pd.DataFrame({"t": range(1, 10), "v": [1, 2, None, 4, 5, 6, 7, 8, 9]}), "hueco.csv")
    assert "huecos" in _analizar(cliente, hueco, "serie_tiempo", variable="v")["bloques"][0]["texto"]
    # exportaciones no tradicionales de Colombia 2015-2019 (DANE, cap. 11 del libro): el óptimo deja los tres parámetros
    # en cero (lo confirma forecast::ets de R) y la salida debe explicarlo
    expo = [1027.9, 1120.0, 1170.2, 1259.3, 1217.4, 1249.1, 1225.0, 1108.7, 1203.3, 1150.6, 1030.6, 1172.9, 849.4, 1134.9, 1127.2, 1111.9, 1193.6, 1090.0, 823.7, 1301.1, 1205.0, 1162.2, 1251.9, 1337.5, 936.1, 1087.7, 1323.3, 1021.4, 1374.7, 1313.3, 1241.1, 1286.4, 1235.7, 1224.2, 1216.7, 1188.8, 1077.6, 1225.1, 1217.0, 1326.8, 1388.0, 1268.0, 1235.9, 1289.6, 1141.3, 1260.0, 1173.2, 1185.7, 1134.7, 1256.7, 1187.1, 1320.2, 1404.3, 1109.7, 1276.1, 1278.0, 1262.1, 1322.8, 1215.4, 1265.1]
    rz = _analizar(cliente, _subir(cliente, pd.DataFrame({"t": range(1, 61), "x": expo}), "expo.csv"), "serie_tiempo",
                   variable="x", periodo=12, pronosticos=0)
    par = {f[0]: f[1] for f in _tabla(rz, "Modelo")["filas"]}
    assert max(par["Alfa (nivel)"], par["Beta (tendencia)"], par["Gamma (estacionalidad)"]) < 0.01
    assert any("no es una falla del cálculo" in n for n in _tabla(rz, "Modelo")["notas"])


def test_agregar_y_fundir_archivos(cliente, grupos):
    id, df = grupos
    r = cliente.post(f"/api/datasets/{id}/transformar/agregar", json={"por": ["g"], "variables": ["y1", "y2"], "funcion": "media"})
    assert r.status_code == 200, r.text
    nuevo = r.json()["dataset_id"]
    a = _datos(cliente, nuevo)
    assert list(a.columns) == ["g", "N_casos", "y1_media", "y2_media"] and a.N_casos.tolist() == [80, 80, 80]
    assert np.allclose(a.y1_media, df.groupby("g").y1.mean()) and len(_datos(cliente, id)) == 240
    suma = cliente.post(f"/api/datasets/{id}/transformar/agregar", json={"por": ["g"], "variables": ["y3"], "funcion": "suma"}).json()["dataset_id"]
    assert np.allclose(_datos(cliente, suma).y3_suma, df.groupby("g").y3.sum())
    assert cliente.post(f"/api/datasets/{id}/transformar/agregar", json={"por": [], "variables": ["y1"]}).status_code == 400

    # añadir variables por una clave: la base agregada aporta la media del grupo a cada caso
    r = cliente.post(f"/api/datasets/{id}/transformar/fundir", json={"otra_base": nuevo, "modo": "variables", "clave": "g"})
    assert r.status_code == 200, r.text
    f = _datos(cliente, r.json()["dataset_id"])
    assert len(f) == 240 and "y1_media" in f.columns and np.allclose(f.y1_media, df.g.map(df.groupby("g").y1.mean()))
    # añadir casos: una base debajo de la otra; lo que falta en una queda sin dato
    otra = _subir(cliente, pd.DataFrame({"g": [9, 9], "y1": [1.0, 2.0], "extra": [7, 8]}), "otra.csv")
    r = cliente.post(f"/api/datasets/{id}/transformar/fundir", json={"otra_base": otra, "modo": "casos"})
    c = _datos(cliente, r.json()["dataset_id"])
    assert len(c) == 242 and c.extra.notna().sum() == 2 and c.edad.isna().sum() == 2
    # la clave debe ser única en la base que aporta, existir en las dos, y la otra base debe ser del mismo usuario
    mal = cliente.post(f"/api/datasets/{nuevo}/transformar/fundir", json={"otra_base": id, "modo": "variables", "clave": "g"})
    assert mal.status_code == 400 and "repetidos" in mal.json()["detail"]
    assert cliente.post(f"/api/datasets/{id}/transformar/fundir", json={"otra_base": otra, "modo": "variables", "clave": "noexiste"}).status_code == 400
    assert cliente.post(f"/api/datasets/{id}/transformar/fundir", json={"otra_base": id, "modo": "casos"}).status_code == 400
    assert cliente.post(f"/api/datasets/{id}/transformar/fundir", json={"otra_base": "inventado", "modo": "casos"}).status_code == 404


def test_media_recortada_como_spss():
    """5 % recortado: con n·a entero coincide con trim_mean; con n = 10 quita medio caso de cada extremo (SPSS)."""
    from scipy import stats as st
    from app.analisis.descriptivos import _media_recortada
    x = pd.Series(np.random.default_rng(1).lognormal(3, 1, 120))
    assert abs(_media_recortada(x, 0.05) - st.trim_mean(x, 0.05)) < 1e-9
    assert _media_recortada(pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 100.0]), 0.05) == 10.5
