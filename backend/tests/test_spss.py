"""Módulos tipo SPSS, Bayes y Montecarlo. Cada cifra se contrasta con un cálculo independiente: scipy, statsmodels,
numpy o la fórmula escrita a mano; y con datos generados cuya estructura se conoce de antemano."""
import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats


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


def _calcular(cliente, proc, **parametros):
    r = cliente.post(f"/api/calculadoras/{proc}", json=parametros)
    assert r.status_code == 200, r.text
    return r.json()


def _p(x):
    return 0.0005 if x == "<0.001" else float(x)


@pytest.fixture(scope="module")
def base(cliente):
    """400 casos: dos constructos de tres ítems cada uno, un resultado dicotómico, tres grupos y tres mediciones repetidas."""
    rng = np.random.default_rng(31)
    n = 400
    f1, f2 = rng.normal(size=n), rng.normal(size=n)
    d = {f"a{i}": 0.8 * f1 + rng.normal(scale=0.6, size=n) for i in (1, 2, 3)}
    d.update({f"b{i}": 0.8 * f2 + rng.normal(scale=0.6, size=n) for i in (1, 2, 3)})
    z = rng.normal(size=n)
    d["z"] = z
    d["x"] = 0.7 * z + rng.normal(scale=0.7, size=n)
    d["y"] = 0.7 * z + rng.normal(scale=0.7, size=n)             # x e y solo se parecen por z
    d["compra"] = (rng.random(n) < 1 / (1 + np.exp(-(0.2 + 1.1 * f1 - 0.6 * f2)))).astype(int)
    d["f1"], d["f2"] = f1, f2
    d["grupo"] = rng.integers(1, 4, n)
    d["nota"] = 50 + 4 * d["grupo"] + rng.normal(scale=8, size=n)
    d["t1"] = rng.normal(10, 2, n)
    d["t2"] = d["t1"] + rng.normal(0.4, 1, n)
    d["t3"] = d["t1"] + rng.normal(1.0, 1, n)
    d["antes"] = (rng.random(n) < 0.4).astype(int)
    d["despues"] = np.where(rng.random(n) < 0.25, 1, d["antes"])
    df = pd.DataFrame(d)
    return _subir(cliente, df, "spss.csv"), df


# ---------------------------------------------------------------- medias, parciales, logística, fiabilidad
def test_medias_por_grupo_y_eta(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "medias_por_grupo", dependientes=["nota"], factor="grupo")
    inf = _filas(_tabla(s, "Informe"))
    assert [f["N"] for f in inf] == [int((df.grupo == g).sum()) for g in (1, 2, 3)] + [400]
    assert abs(inf[0]["Media"] - df.nota[df.grupo == 1].mean()) < 0.001
    f, p = stats.f_oneway(*[df.nota[df.grupo == g] for g in (1, 2, 3)])
    a = _filas(_tabla(s, "Medidas de asociación"))[0]
    sce = sum((df.grupo == g).sum() * (df.nota[df.grupo == g].mean() - df.nota.mean()) ** 2 for g in (1, 2, 3))
    assert abs(a["F"] - f) < 0.001 and abs(a["Eta cuadrado"] - sce / ((df.nota - df.nota.mean()) ** 2).sum()) < 0.001


def test_correlacion_parcial_frente_a_la_formula(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "correlaciones_parciales", variables=["x", "y"], controles=["z"])
    t = _tabla(s, "Correlaciones parciales")["filas"]
    rxy, rxz, ryz = df.x.corr(df.y), df.x.corr(df.z), df.y.corr(df.z)
    esperada = (rxy - rxz * ryz) / math.sqrt((1 - rxz ** 2) * (1 - ryz ** 2))
    assert abs(t[0][3] - esperada) < 0.001                       # fila de x, columna de y
    assert abs(t[2][3] - rxy) < 0.001                            # la de orden cero
    assert abs(esperada) < 0.15 < rxy                            # al controlar z, la relación casi desaparece
    s = _analizar(cliente, id, "correlaciones_parciales", variables=["x", "y"], controles=["x"])
    assert s["bloques"][0]["nivel"] == "error"


def test_regresion_logistica_frente_a_statsmodels(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "regresion_logistica", dependiente="compra", independientes=["f1", "f2"])
    m = sm.Logit(df.compra, sm.add_constant(df[["f1", "f2"]])).fit(disp=0)
    ec = {f["Variable"]: f for f in _filas(_tabla(s, "Variables en la ecuación"))}
    assert abs(ec["f1"]["B"] - m.params["f1"]) < 0.001 and abs(ec["f2"]["B"] - m.params["f2"]) < 0.001
    assert abs(ec["f1"]["Exp(B)"] - math.exp(m.params["f1"])) < 0.002
    assert abs(ec["f1"]["Wald"] - (m.params["f1"] / m.bse["f1"]) ** 2) < 0.01
    assert ec["f1"]["Exp(B)"] > 1 > ec["f2"]["Exp(B)"]            # así se generaron los datos
    r = _filas(_tabla(s, "Resumen del modelo"))[0]
    n = len(df)
    cox = 1 - math.exp(2 * (m.llnull - m.llf) / n)
    assert abs(r["-2 log de la verosimilitud"] - (-2 * m.llf)) < 0.01
    assert abs(r["R cuadrado de Cox y Snell"] - cox) < 0.001
    assert abs(r["R cuadrado de Nagelkerke"] - cox / (1 - math.exp(2 * m.llnull / n))) < 0.001
    cl = _tabla(s, "Tabla de clasificación")["filas"]
    assert cl[0][1] + cl[0][2] + cl[1][1] + cl[1][2] == n
    acierto = ((m.predict() >= 0.5).astype(int) == df.compra).mean() * 100
    assert abs(cl[2][3] - acierto) < 0.1
    s = _analizar(cliente, id, "regresion_logistica", dependiente="grupo", independientes=["f1"])
    assert s["bloques"][0]["nivel"] == "error" and "dos valores" in s["bloques"][0]["texto"]


def test_fiabilidad_alfa_y_total_elemento(cliente, base):
    id, df = base
    items = ["a1", "a2", "a3"]
    s = _analizar(cliente, id, "fiabilidad", variables=items)
    sub = df[items]
    alfa = 3 / 2 * (1 - sub.var().sum() / sub.sum(axis=1).var())
    f = _filas(_tabla(s, "Estadísticos de fiabilidad"))[0]
    assert abs(f["Alfa de Cronbach"] - alfa) < 0.001 and f["N de ítems"] == 3 and alfa > 0.7
    te = {x["Ítem"]: x for x in _filas(_tabla(s, "Estadísticos total-elemento"))}
    assert abs(te["a1"]["Correlación ítem-total corregida"] - sub.a1.corr(sub.a2 + sub.a3)) < 0.001
    dos = df[["a2", "a3"]]
    assert abs(te["a1"]["Alfa si se elimina el ítem"] - 2 * (1 - dos.var().sum() / dos.sum(axis=1).var())) < 0.001
    # un ítem invertido se delata con correlación ítem-total negativa
    df2 = df[items].copy()
    df2["a3"] = -df2["a3"]
    id2 = _subir(cliente, df2, "invertido.csv")
    s2 = _analizar(cliente, id2, "fiabilidad", variables=items)
    assert any(b["tipo"] == "texto" and "invierta su puntuación" in b["texto"] for b in s2["bloques"])


# ---------------------------------------------------------------- no paramétricas
def test_friedman_ks_chi_y_mcnemar(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "friedman", variables=["t1", "t2", "t3"])
    chi, p = stats.friedmanchisquare(df.t1, df.t2, df.t3)
    f = _filas(_tabla(s, "Estadísticos de contraste"))[0]
    assert abs(f["Chi-cuadrado"] - chi) < 0.001 and f["gl"] == 2 and abs(f["W de Kendall"] - chi / (400 * 2)) < 0.001
    assert _analizar(cliente, id, "friedman", variables=["t1", "t2"])["bloques"][0]["nivel"] == "error"

    from statsmodels.stats.diagnostic import lilliefors
    s = _analizar(cliente, id, "ks_una_muestra", variables=["t1"])
    k = _filas(_tabla(s, "Prueba de normalidad"))[0]
    assert abs(k["D de Kolmogorov-Smirnov"] - lilliefors(df.t1, dist="norm", pvalmethod="table")[0]) < 0.001

    s = _analizar(cliente, id, "chi_bondad", variable="grupo")
    chi, p = stats.chisquare(df.grupo.value_counts().sort_index().values)
    c = _filas(_tabla(s, "Estadísticos de contraste"))[0]
    assert abs(c["Chi-cuadrado"] - chi) < 0.001 and c["gl"] == 2 and abs(_p(c["Sig. asintótica"]) - p) < 0.002

    s = _analizar(cliente, id, "mcnemar", pares=[["antes", "despues"]])
    b = int(((df.antes == 0) & (df.despues == 1)).sum())
    c_ = int(((df.antes == 1) & (df.despues == 0)).sum())
    m = _filas(_tabla(s, "Estadísticos de contraste"))[0]
    assert m["Casos que cambiaron"] == b + c_ and c_ == 0 and b > 0
    assert abs(_p(m["Sig. exacta (binomial)"]) - min(1, max(stats.binomtest(min(b, c_), b + c_, 0.5).pvalue, 0.0005))) < 0.001


def test_bonferroni_en_el_anova(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "anova_un_factor", dependientes=["nota"], factor="grupo", bonferroni=True)
    bf = {(f["Grupo (I)"], f["Grupo (J)"]): f for f in _filas(_tabla(s, "Comparaciones múltiples (Bonferroni)"))}
    g = {k: df.nota[df.grupo == k] for k in (1, 2, 3)}
    mse = sum(((x - x.mean()) ** 2).sum() for x in g.values()) / (400 - 3)
    dif = g[1].mean() - g[2].mean()
    se = math.sqrt(mse * (1 / len(g[1]) + 1 / len(g[2])))
    p = min(1, 2 * stats.t.sf(abs(dif / se), 397) * 3)
    f12 = bf[("1", "2")]
    assert abs(f12["Diferencia de medias (I-J)"] - dif) < 0.001 and abs(f12["Error típ."] - se) < 0.001
    assert abs(_p(f12["Sig."]) - max(p, 0.0005 if p < 0.001 else p)) < 0.001
    sin = _analizar(cliente, id, "anova_un_factor", dependientes=["nota"], factor="grupo")
    assert not any(b.get("titulo", "").startswith("Comparaciones múltiples (Bonferroni)") for b in sin["bloques"])


# ---------------------------------------------------------------- factorial y conglomerados
def test_factorial_recupera_los_dos_constructos(cliente, base):
    id, df = base
    items = ["a1", "b1", "a2", "b2", "a3", "b3"]                    # mezclados a propósito
    s = _analizar(cliente, id, "factorial_exploratorio", variables=items)
    R = np.corrcoef(df[items].values, rowvar=False)
    autov = np.sort(np.linalg.eigvalsh(R))[::-1]
    var = _filas(_tabla(s, "Varianza total explicada"))
    assert all(abs(var[i]["Autovalor inicial"] - autov[i]) < 0.001 for i in range(6))
    assert sum(1 for f in var if f["Suma de cargas al cuadrado (rotada)"] is not None) == 2          # Kaiser: dos factores
    assert abs(var[1]["% acumulado "] - 100 * autov[:2].sum() / 6) < 0.01                           # la rotación no cambia el total explicado
    rot = _tabla(s, "Matriz de componentes rotados")["filas"]
    grupos = [{f[0] for f in rot if abs(f[1]) > abs(f[2])}, {f[0] for f in rot if abs(f[2]) > abs(f[1])}]
    assert sorted(sorted(g) for g in grupos) == [["a1", "a2", "a3"], ["b1", "b2", "b3"]]
    assert all(max(abs(f[1]), abs(f[2])) > 0.7 and min(abs(f[1]), abs(f[2])) < 0.3 for f in rot)   # estructura simple
    com = {f["Variable"]: f for f in _filas(_tabla(s, "Comunalidades"))}
    for f in rot:
        assert abs(com[f[0]]["Extracción"] - (f[1] ** 2 + f[2] ** 2)) < 0.002                       # la comunalidad no cambia al rotar
    # KMO y Bartlett con sus fórmulas
    inv = np.linalg.inv(R)
    P = -inv / np.sqrt(np.outer(np.diag(inv), np.diag(inv)))
    r2, p2 = (R ** 2).sum() - 6, (P ** 2).sum() - 6
    k = {f[0]: f[1] for f in _tabla(s, "KMO y prueba de Bartlett")["filas"]}
    assert abs(k["Medida de adecuación muestral de Kaiser-Meyer-Olkin"] - r2 / (r2 + p2)) < 0.001
    assert abs(k["Prueba de esfericidad de Bartlett: chi-cuadrado"] - (-(400 - 1 - 17 / 6) * math.log(np.linalg.det(R)))) < 0.01
    assert k["gl"] == 15
    assert any(b["tipo"] == "figura" and b["titulo"] == "Gráfico de sedimentación" for b in s["bloques"])
    tres = _analizar(cliente, id, "factorial_exploratorio", variables=items, n_factores=3)
    assert len(_tabla(tres, "Matriz de componentes rotados")["columnas"]) == 4


@pytest.fixture(scope="module")
def tres_grupos(cliente):
    rng = np.random.default_rng(8)
    centros = [(0, 0), (6, 6), (0, 9)]
    filas = [{"ingreso": cx * 1000 + rng.normal(0, 400), "edad": 30 + cy + rng.normal(0, 0.5)} for (cx, cy), n in zip(centros, (40, 30, 20)) for _ in range(n)]
    df = pd.DataFrame(filas).sample(frac=1, random_state=1).reset_index(drop=True)
    return _subir(cliente, df, "grupos.csv"), df


def test_k_medias_recupera_tres_grupos_y_es_reproducible(cliente, tres_grupos):
    id, df = tres_grupos
    s = _analizar(cliente, id, "conglomerados_k_medias", variables=["ingreso", "edad"], k=3)
    tam = [f["Casos"] for f in _filas(_tabla(s, "Número de casos"))]
    assert tam == [40, 30, 20, 90]                                # ordenados de mayor a menor
    centros = _tabla(s, "Centros de los conglomerados")["filas"]
    assert abs(centros[0][1]) < 300 and abs(centros[0][2] - 6000) < 300 and abs(centros[1][3] - 39) < 0.5
    assert s == _analizar(cliente, id, "conglomerados_k_medias", variables=["ingreso", "edad"], k=3)
    assert sum(1 for b in s["bloques"] if b["tipo"] == "figura") == 1
    assert _analizar(cliente, id, "conglomerados_k_medias", variables=["ingreso", "edad"], k=1)["bloques"][0]["nivel"] == "error"


def test_jerarquico_sugiere_tres_grupos(cliente, tres_grupos):
    id, df = tres_grupos
    s = _analizar(cliente, id, "conglomerados_jerarquico", variables=["ingreso", "edad"])
    sol = _tabla(s, "Solución sugerida")
    assert sol["titulo"] == "Solución sugerida: 3 conglomerados"
    assert sorted(f[1] for f in sol["filas"]) == [20, 30, 40]
    h = _filas(_tabla(s, "Historial de conglomeración"))
    assert h[0]["Grupos que quedan tras la fusión"] == 1 and h[0]["Casos en el grupo formado"] == 90
    assert all(h[i]["Distancia de fusión"] >= h[i + 1]["Distancia de fusión"] for i in range(len(h) - 1))
    fig = next(b for b in s["bloques"] if b["tipo"] == "figura")
    assert fig["titulo"] == "Dendrograma" and fig["svg"].count("<polyline") == 89 and "nan" not in fig["svg"]


def test_dispersion_y_barras(cliente, base):
    id, df = base
    s = _analizar(cliente, id, "dispersion", x="z", y="x")
    f = s["bloques"][0]
    assert f["tipo"] == "figura" and f["svg"].count("<circle") == 400 and f"r = {df.z.corr(df.x):.3f}" in f["notas"][1]
    s = _analizar(cliente, id, "barras", variable="grupo")
    assert s["bloques"][0]["svg"].count("<rect") == 4               # tres barras y el fondo
    assert _analizar(cliente, id, "barras", variable="nota")["bloques"][0]["nivel"] == "error"


# ---------------------------------------------------------------- Bayes
def test_bayes_prueba_el_caso_clasico(cliente):
    s = _calcular(cliente, "bayes_prueba", prevalencia=1, sensibilidad=90, especificidad=90, poblacion=10000)
    frec = _tabla(s, "Frecuencias naturales")["filas"]
    assert frec[0][1:] == [90, 990, 1080] and frec[1][1:] == [10, 8910, 8920]
    prob = {f[0]: f[1] for f in _tabla(s, "Probabilidades")["filas"]}
    assert prob["Probabilidad posterior si sale POSITIVO"] == "8.33 %"          # 90 / 1,080
    assert prob["Probabilidad posterior si sale NEGATIVO"] == "0.11 %"
    assert prob["Razón de verosimilitud positiva"] == 9
    # medio por ciento se escribe 0.5: las entradas van siempre en porcentaje
    s2 = _calcular(cliente, "bayes_prueba", prevalencia=0.5, sensibilidad=90, especificidad=90)
    assert _tabla(s2, "Frecuencias naturales")["filas"][2][1:] == [50, 9950, 10000]
    assert _calcular(cliente, "bayes_prueba", prevalencia=150)["bloques"][0]["nivel"] == "error"
    assert _calcular(cliente, "bayes_prueba", prevalencia=-3)["bloques"][0]["nivel"] == "error"


def test_bayes_varias_hipotesis(cliente):
    # tres proveedores: 50 %, 30 % y 20 % de las piezas; defectuosas 2 %, 3 % y 5 %
    s = _calcular(cliente, "bayes_hipotesis", hipotesis="Proveedor A; 50; 2\nProveedor B; 30; 3\nProveedor C; 20; 5")
    f = {x["Hipótesis"]: x for x in _filas(_tabla(s, "Actualización bayesiana"))}
    total = 0.5 * 0.02 + 0.3 * 0.03 + 0.2 * 0.05
    assert abs(f["Total"]["Conjunta (%)"] - 100 * total) < 0.01
    assert abs(f["Proveedor C"]["Posterior (%)"] - 100 * 0.01 / total) < 0.01
    assert abs(sum(f[h]["Posterior (%)"] for h in ("Proveedor A", "Proveedor B", "Proveedor C")) - 100) < 0.02
    assert "Proveedor A" in s["bloques"][0]["texto"] or "Proveedor C" in s["bloques"][0]["texto"]
    mal = _calcular(cliente, "bayes_hipotesis", hipotesis="A; 50\nB; 50; 10")
    assert mal["bloques"][0]["nivel"] == "error" and "Línea 1" in mal["bloques"][0]["texto"]
    re = _calcular(cliente, "bayes_hipotesis", hipotesis="A; 30; 10\nB; 30; 20")          # previas que no suman 1: se reescalan y se avisa
    assert any("reescalaron" in n for n in _tabla(re, "Actualización bayesiana")["notas"])


# ---------------------------------------------------------------- Montecarlo
MODELO = "ventas = normal(1000, 150)\ncosto = normal(600, 80)\nfijo = 250\nutilidad = ventas - costo - fijo"


def test_montecarlo_coincide_con_la_teoria_y_se_repite_con_la_semilla(cliente):
    s = _calcular(cliente, "montecarlo", modelo=MODELO, iteraciones=40000, semilla=7, umbral=0)
    r = {f[0]: f[1] for f in _tabla(s, "Resultado: utilidad")["filas"]}
    de = math.sqrt(150 ** 2 + 80 ** 2)                               # suma de normales independientes
    assert abs(r["Media"] - 150) < 3 and abs(r["Desv. típica"] - de) < 3
    assert abs(r["Percentil 50 (mediana)"] - 150) < 4 and abs(r["Percentil 95"] - (150 + 1.645 * de)) < 6
    riesgo = {f[0]: f[1] for f in _tabla(s, "Riesgo")["filas"]}
    teorica = 100 * stats.norm.cdf(0, 150, de)
    assert abs(riesgo["Probabilidad de un resultado negativo (menor que 0)"] - teorica) < 1
    sens = _filas(_tabla(s, "Análisis de sensibilidad"))
    assert [f["Variable de entrada"] for f in sens] == ["ventas", "costo"]            # ventas varía más: manda
    assert sens[0]["Correlación de rangos con el resultado"] > 0 > sens[1]["Correlación de rangos con el resultado"]
    assert abs(sum(f["Contribución a la variación (%)"] for f in sens) - 100) < 0.01
    assert s == _calcular(cliente, "montecarlo", modelo=MODELO, iteraciones=40000, semilla=7, umbral=0)
    otra = _calcular(cliente, "montecarlo", modelo=MODELO, iteraciones=40000, semilla=8, umbral=0)
    assert otra != s
    assert [b["titulo"] for b in s["bloques"] if b["tipo"] == "figura"] == ["Distribución de utilidad", "Gráfico de tornado", "Gráfico de araña"]


def test_montecarlo_las_distribuciones_del_simulador(cliente):
    modelo = ("a = triangular(10, 20, 60)\nb = uniforme(0, 10)\nc = pert(10, 20, 60)\nd = lognormal(100, 30)\ne = poisson(4)\n"
              "f = bernoulli(0.3)\ntotal = a + b + c + d + e + f")
    s = _calcular(cliente, "montecarlo", modelo=modelo, iteraciones=60000, semilla=3)
    ent = {f["Variable"]: f for f in _filas(_tabla(s, "Variables de entrada"))}
    assert abs(ent["a"]["Media simulada"] - 30) < 0.3                 # (10 + 20 + 60) / 3
    assert abs(ent["b"]["Media simulada"] - 5) < 0.1
    assert abs(ent["c"]["Media simulada"] - 25) < 0.3                 # (10 + 4·20 + 60) / 6
    assert abs(ent["d"]["Media simulada"] - 100) < 1 and abs(ent["d"]["Desv. típica"] - 30) < 1     # media y desviación de la variable, no del logaritmo
    assert abs(ent["e"]["Media simulada"] - 4) < 0.05 and abs(ent["f"]["Media simulada"] - 0.3) < 0.01
    cond = _calcular(cliente, "montecarlo", modelo="d = normal(100, 20)\nventa = min(d, 110)\nmulta = si(d > 130, 50, 0)\nneto = venta * 2 - multa", iteraciones=20000)
    r = {f[0]: f[1] for f in _tabla(cond, "Resultado: neto")["filas"]}
    assert r["Máximo"] <= 220.0001


@pytest.mark.parametrize("modelo, pista", [
    ("x = normal(1, 2)\ny = __import__('os').system('echo hola')", "no se admite"),
    ("x = normal(1, 2)\ny = x.real", "no se admite"),
    ("x = normal(1, 2)\ny = [x, x]", "no se admite"),
    ("x = normal(1, 2)\ny = z + 1", "no está definida"),
    ("x = normal(1)\ny = x", "lleva 2 datos"),
    ("x = triangular(5, 3, 9)\ny = x", "en orden"),
    ("x = 5\ny = x * 2", "incertidumbre"),
    ("x = normal(1, 2)\ny = lambda: 1", "no se"),
    ("x = normal(1, 2)\nnormal = x", "distribución"),
    ("x = normal(1, 2)\ny = 3", "no cambia"),
])
def test_montecarlo_rechaza_lo_que_no_es_una_formula(cliente, modelo, pista):
    s = _calcular(cliente, "montecarlo", modelo=modelo)
    assert s["bloques"][0]["nivel"] == "error" and pista in s["bloques"][0]["texto"], s["bloques"][0]["texto"]


def test_las_calculadoras_no_aceptan_otros_procedimientos(cliente):
    assert cliente.post("/api/calculadoras/sem", json={}).status_code == 404
    assert cliente.post("/api/calculadoras/montecarlo", json={"modelo": MODELO, "otro": 1}).status_code == 400


def test_logistica_avisa_referencia_y_predictor_categorico(cliente):
    rng = np.random.default_rng(7)
    n = 300
    estrato = rng.integers(1, 4, n)
    x = rng.normal(size=n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(0.8 * x + 0.3 * estrato - 0.6)))).astype(int)
    id = _subir(cliente, pd.DataFrame({"y": y, "x": x, "estrato": estrato}), "logit_cat.csv")
    vs = cliente.get(f"/api/datasets/{id}").json()["variables"]
    for v in vs:
        if v["nombre"] == "estrato":
            v["etiquetas_valores"] = {"1": "Bajo", "2": "Medio", "3": "Alto"}
        if v["nombre"] == "y":
            v["etiquetas_valores"] = {"0": "No", "1": "Sí"}
    assert cliente.put(f"/api/datasets/{id}/variables", json=vs).status_code == 200
    s = _analizar(cliente, id, "regresion_logistica", dependiente="y", independientes=["x", "estrato"])
    nota = " ".join(_tabla(s, "Codificación")["notas"])
    assert "Sí» (el valor mayor" in nota and "referencia es «0 No»" in nota
    aviso = " ".join(_tabla(s, "Variables en la ecuación")["notas"])
    assert "Atención" in aviso and "estrato" in aviso and "x" not in aviso.split("Atención")[1].split("tiene")[0].replace("estrato", "")
    s = _analizar(cliente, id, "regresion_logistica", dependiente="y", independientes=["x"])
    assert "Atención" not in " ".join(_tabla(s, "Variables en la ecuación")["notas"])
