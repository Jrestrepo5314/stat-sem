"""Lo que completa el libro: tamaño del efecto, proporción, Wilcoxon, ANOVA de dos factores, gráficos, diagnóstico de la
regresión y calidad de la medición del SEM. Cada cifra se contrasta con un cálculo independiente (scipy, statsmodels o
la fórmula escrita a mano), no con la propia salida de la aplicación."""
import io
import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.multicomp import pairwise_tukeyhsd


def _tabla(salida, titulo):
    return next(b for b in salida["bloques"] if b.get("titulo", "").startswith(titulo))


def _filas(tabla):
    return [dict(zip(tabla["columnas"], f)) for f in tabla["filas"]]


def _subir(cliente, df: pd.DataFrame, nombre: str) -> str:
    r = cliente.post("/api/datasets", files={"archivo": (nombre, df.to_csv(index=False).encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _analizar(cliente, id, proc, **parametros):
    r = cliente.post(f"/api/datasets/{id}/analisis/{proc}", json=parametros)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def gar03(cliente):
    r = cliente.post("/api/datasets/ejemplo/gar03")
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.fixture(scope="module")
def datos_gar03(cliente, gar03):
    """Los mismos datos, bajados de la aplicación, para rehacer los cálculos por fuera."""
    r = cliente.get(f"/api/datasets/{gar03}/exportar", params={"formato": "csv"})
    assert r.status_code == 200, r.text
    return pd.read_csv(io.BytesIO(r.content), sep=None, engine="python")


# ---------------------------------------------------------------- tamaño del efecto
def test_d_de_cohen_en_las_tres_pruebas_t(cliente, gar03, datos_gar03):
    d = datos_gar03
    a, b = d.loc[d["vende_en_linea"] == 1, "madurez"].dropna(), d.loc[d["vende_en_linea"] == 2, "madurez"].dropna()
    sp = math.sqrt(((len(a) - 1) * a.var() + (len(b) - 1) * b.var()) / (len(a) + len(b) - 2))
    esperado = (a.mean() - b.mean()) / sp
    s = _analizar(cliente, gar03, "t_independientes", variables=["madurez"], grupo="vende_en_linea", grupo1="1", grupo2="2")
    f = _filas(_tabla(s, "Tamaño del efecto"))[0]
    assert abs(f["d de Cohen"] - esperado) < 0.001
    assert abs(f["g de Hedges"] - esperado * (1 - 3 / (4 * (len(a) + len(b) - 2) - 1))) < 0.001
    assert f["Magnitud"] in ("Muy pequeño", "Pequeño", "Mediano", "Grande")

    x = d["madurez"].dropna()
    s = _analizar(cliente, gar03, "t_una_muestra", variables=["madurez"], valor_prueba=50)
    assert abs(_filas(_tabla(s, "Tamaño del efecto"))[0]["d de Cohen"] - (x.mean() - 50) / x.std()) < 0.001

    par = d[["ventas", "ln_ventas"]].dropna()
    dif = par["ventas"] - par["ln_ventas"]
    s = _analizar(cliente, gar03, "t_pareadas", pares=[["ventas", "ln_ventas"]])
    assert abs(_filas(_tabla(s, "Tamaño del efecto"))[0]["d de Cohen"] - dif.mean() / dif.std()) < 0.001


# ---------------------------------------------------------------- proporción
def test_proporcion_frente_a_scipy(cliente, gar03, datos_gar03):
    col = datos_gar03["vende_en_linea"].dropna()
    n, x = len(col), int((col == 1).sum())
    s = _analizar(cliente, gar03, "proporcion_una_muestra", variable="vende_en_linea", valor_exito="1", proporcion_prueba=0.5)
    obs = _filas(_tabla(s, "Proporción observada"))[0]
    assert obs["Casos"] == x and obs["N válido"] == n and abs(obs["Proporción"] - x / n) < 0.001
    pruebas = {f["Prueba"]: f for f in _filas(_tabla(s, "Contraste"))}
    z = (x / n - 0.5) / math.sqrt(0.25 / n)
    assert abs(pruebas["Z (aproximación normal)"]["Estadístico"] - z) < 0.001
    assert abs(float(pruebas["Z (aproximación normal)"]["Sig. (bilateral)"]) - 2 * stats.norm.sf(abs(z))) < 0.001
    assert abs(float(pruebas["Binomial exacta"]["Sig. (bilateral)"]) - stats.binomtest(x, n, 0.5).pvalue) < 0.001
    ic = {f["Método"][:6]: f for f in _filas(_tabla(s, "Intervalo de confianza"))}
    lo, hi = stats.binomtest(x, n).proportion_ci(0.95, method="wilson")
    assert abs(ic["Wilson"]["Inferior"] - lo) < 0.001 and abs(ic["Wilson"]["Superior"] - hi) < 0.001


def test_proporcion_avisa_si_el_valor_no_existe_o_la_referencia_es_imposible(cliente, gar03):
    s = _analizar(cliente, gar03, "proporcion_una_muestra", variable="vende_en_linea", valor_exito="9", proporcion_prueba=0.5)
    assert s["bloques"][0]["tipo"] == "texto" and "Ningún caso" in s["bloques"][0]["texto"]
    s = _analizar(cliente, gar03, "proporcion_una_muestra", variable="vende_en_linea", valor_exito="1", proporcion_prueba=50)
    assert s["bloques"][0]["nivel"] == "error" and "entre 0 y 1" in s["bloques"][0]["texto"]


# ---------------------------------------------------------------- Wilcoxon
def test_wilcoxon_frente_a_scipy(cliente):
    rng = np.random.default_rng(7)
    antes = rng.normal(50, 10, 40).round(0)
    despues = (antes + rng.normal(3, 6, 40)).round(0)      # redondeado: habrá empates y diferencias cero
    id = _subir(cliente, pd.DataFrame({"antes": antes, "despues": despues}), "wilcoxon.csv")
    s = _analizar(cliente, id, "wilcoxon", pares=[["antes", "despues"]])
    f = _filas(_tabla(s, "Estadísticos de contraste"))[0]
    ref = stats.wilcoxon(antes, despues, zero_method="wilcox", correction=False, method="approx")
    assert f["W (suma menor de rangos)"] == ref.statistic
    assert abs(float(f["Sig. asintótica (bilateral)"]) - ref.pvalue) < 0.001
    rangos = _filas(_tabla(s, "Rangos"))
    n_sin_cero = int((despues != antes).sum())
    assert sum(r["N"] for r in rangos if r[""].startswith("Rangos")) == n_sin_cero
    assert next(r["N"] for r in rangos if r[""] == "Empates") == 40 - n_sin_cero
    assert abs(sum(r["Suma de rangos"] for r in rangos if r[""].startswith("Rangos")) - n_sin_cero * (n_sin_cero + 1) / 2) < 1e-6


# ---------------------------------------------------------------- ANOVA de dos factores
@pytest.fixture(scope="module")
def factorial(cliente):
    """Factorial 2 × 3 desequilibrado, con interacción de verdad."""
    rng = np.random.default_rng(11)
    filas = []
    for a in (1, 2):
        for b in (1, 2, 3):
            for _ in range(8 + a + b):
                filas.append({"empaque": a, "mercado": b, "ventas": 20 + 3 * a + 2 * b + (4 if (a, b) == (2, 3) else 0) + rng.normal(0, 3)})
    df = pd.DataFrame(filas)
    return _subir(cliente, df, "factorial.csv"), df


def test_anova_factorial_tipo_iii_frente_a_statsmodels(cliente, factorial):
    id, df = factorial
    s = _analizar(cliente, id, "anova_dos_factores", dependiente="ventas", factor_a="empaque", factor_b="mercado")
    ref = sm.stats.anova_lm(ols("ventas ~ C(empaque, Sum) * C(mercado, Sum)", data=df).fit(), typ=3)
    filas = {f["Fuente"]: f for f in _filas(_tabla(s, "Pruebas de los efectos"))}
    for fuente, clave in (("empaque", "C(empaque, Sum)"), ("mercado", "C(mercado, Sum)"), ("empaque × mercado", "C(empaque, Sum):C(mercado, Sum)")):
        f = filas[fuente]
        assert abs(f["Suma de cuadrados tipo III"] - ref.loc[clave, "sum_sq"]) < 0.01, fuente
        assert abs(f["F"] - ref.loc[clave, "F"]) < 0.01, fuente
        assert f["gl"] == ref.loc[clave, "df"]
        sc, sce = ref.loc[clave, "sum_sq"], ref.loc["Residual", "sum_sq"]
        assert abs(f["Eta cuadrado parcial"] - sc / (sc + sce)) < 0.001
    assert abs(filas["Error"]["Suma de cuadrados tipo III"] - ref.loc["Residual", "sum_sq"]) < 0.01
    assert abs(filas["Total corregido"]["Suma de cuadrados tipo III"] - ((df.ventas - df.ventas.mean()) ** 2).sum()) < 0.01
    titulos = [b.get("titulo", "") for b in s["bloques"]]
    assert any(t.startswith("Comparaciones múltiples (Tukey HSD) · mercado") for t in titulos)          # tres niveles
    assert not any(t.startswith("Comparaciones múltiples (Tukey HSD) · empaque") for t in titulos)     # dos niveles: no hace falta
    assert any(b["tipo"] == "texto" and "interacción" in b["texto"] for b in s["bloques"])
    assert any("no es equilibrado" in n for n in _tabla(s, "Pruebas de los efectos")["notas"])


def test_bloques_una_observacion_por_celda_y_tukey_con_el_error_del_modelo(cliente):
    """DBCA: 4 tratamientos en 5 bloques, una observación por celda. La interacción no se puede estimar."""
    rng = np.random.default_rng(3)
    df = pd.DataFrame([{"programa": t, "region": b, "y": 10 + 2 * t + 5 * b + rng.normal(0, 1)} for t in (1, 2, 3, 4) for b in (1, 2, 3, 4, 5)])
    id = _subir(cliente, df, "bloques.csv")
    con = _analizar(cliente, id, "anova_dos_factores", dependiente="y", factor_a="programa", factor_b="region")
    assert con["bloques"][0]["nivel"] == "error" and "desmarque" in con["bloques"][0]["texto"]
    s = _analizar(cliente, id, "anova_dos_factores", dependiente="y", factor_a="programa", factor_b="region", interaccion=False)
    m = ols("y ~ C(programa) + C(region)", data=df).fit()
    ref = sm.stats.anova_lm(m, typ=2)                 # equilibrado: los tipos I, II y III coinciden
    filas = {f["Fuente"].split(" (")[0]: f for f in _filas(_tabla(s, "Pruebas de los efectos"))}
    assert abs(filas["programa"]["F"] - ref.loc["C(programa)", "F"]) < 0.01
    assert abs(filas["region"]["F"] - ref.loc["C(region)", "F"]) < 0.01
    assert filas["Error"]["gl"] == 12
    # Tukey del tratamiento con el error del modelo: la diferencia 4 − 1 debe salir significativa y coincidir con la fórmula
    tk = {(f["Nivel (I)"], f["Nivel (J)"]): f for f in _filas(_tabla(s, "Comparaciones múltiples (Tukey HSD) · programa"))}
    medias = df.groupby("programa")["y"].mean()
    f14 = tk[("1", "4")]
    assert abs(f14["Diferencia de medias (I-J)"] - (medias[1] - medias[4])) < 0.001
    q = abs(medias[1] - medias[4]) / math.sqrt(m.mse_resid / 5)
    assert abs(float(str(f14["Sig."]).replace("<0,001", "0.0005")) - min(float(stats.studentized_range.sf(q, 4, 12)), 0.0005 if stats.studentized_range.sf(q, 4, 12) < 0.001 else 1)) < 0.001
    assert not any(t.get("titulo", "").startswith("Comparaciones múltiples (Tukey HSD) · region") for t in s["bloques"])   # del bloque no se comparan niveles
    assert any(b["tipo"] == "texto" and "Eficiencia relativa" in b["texto"] for b in s["bloques"])


def test_anova_dos_factores_equilibrado_coincide_con_el_de_un_factor_en_el_tukey(cliente):
    """Sin segundo efecto real y con un solo factor de interés, el Tukey propio debe dar lo mismo que statsmodels en un diseño de un factor."""
    rng = np.random.default_rng(5)
    df = pd.DataFrame({"g": np.repeat([1, 2, 3], 20), "y": np.concatenate([rng.normal(m, 2, 20) for m in (10, 11, 13)])})
    from app.analisis.medias_extra import _tukey_modelo

    class _DS:
        def variable(self, n):
            raise KeyError(n)
    medias, enes = df.groupby("g")["y"].mean(), df.groupby("g")["y"].count()
    mse = sum(((x - x.mean()) ** 2).sum() for _, x in df.groupby("g")["y"]) / (60 - 3)
    propio = {(f[0], f[1]): f for f in _tukey_modelo(medias, enes, mse, 57, _DS(), "g")}
    ref = pairwise_tukeyhsd(df["y"].values, df["g"].astype(str).values)
    for g1, g2, dif, p_adj, lo, hi, _ in ref.summary().data[1:]:
        f = propio[(str(g1), str(g2))]
        assert abs(f[2] - (-dif)) < 0.001                       # statsmodels informa J − I
        assert abs(f[4] - (-hi)) < 0.01 and abs(f[5] - (-lo)) < 0.01
        if p_adj >= 0.001:
            assert abs(float(f[3]) - p_adj) < 0.002


# ---------------------------------------------------------------- gráficos
def test_graficos_svg_y_tabla_de_atipicos(cliente, gar03, datos_gar03):
    s = _analizar(cliente, gar03, "graficos", variables=["ventas"])
    figuras = [b for b in s["bloques"] if b["tipo"] == "figura"]
    assert [f["titulo"].split(" · ")[0] for f in figuras] == ["Histograma", "Diagrama de caja", "Gráfico Q-Q normal"]
    for f in figuras:
        assert f["svg"].startswith("<svg") and f["svg"].endswith("</svg>") and "<script" not in f["svg"] and "NaN" not in f["svg"] and "nan" not in f["svg"]
    x = datos_gar03["ventas"].dropna()
    q1, q3 = x.quantile(0.25), x.quantile(0.75)
    fuera = int(((x < q1 - 1.5 * (q3 - q1)) | (x > q3 + 1.5 * (q3 - q1))).sum())
    t = _filas(_tabla(s, "Cuartiles y valores atípicos"))[0]
    assert t["Atípicos"] == fuera and fuera > 0                     # ventas es muy asimétrica: tiene atípicos
    assert abs(t["Mediana"] - x.median()) < 0.001
    assert figuras[1]["svg"].count("<circle") == fuera
    assert figuras[0]["svg"].count("<rect") - 1 == min(20, max(5, math.ceil(1 + math.log2(len(x)))))   # las clases de Sturges más el fondo
    por = _analizar(cliente, gar03, "graficos", variables=["madurez"], tipos=["caja"], factor="tamano")
    assert len([b for b in por["bloques"] if b["tipo"] == "figura"]) == 1
    assert len(_tabla(por, "Cuartiles y valores atípicos")["filas"]) == datos_gar03["tamano"].nunique()
    explorar = _analizar(cliente, gar03, "explorar", variables=["ventas"])
    est = {f[0]: f[1] for f in explorar["bloques"][0]["filas"]}
    assert abs(est["Coeficiente de variación (%)"] - 100 * x.std() / x.mean()) < 0.01
    assert est["Valores atípicos (fuera de 1,5 × RIC)"] == fuera


# ---------------------------------------------------------------- regresión
def test_regresion_trae_diagnostico_de_residuos(cliente, gar03, datos_gar03):
    d = datos_gar03[["ln_ventas", "madurez", "empleados"]].dropna()
    s = _analizar(cliente, gar03, "regresion_lineal", dependiente="ln_ventas", independientes=["madurez", "empleados"])
    X = sm.add_constant(d[["madurez", "empleados"]])
    m = sm.OLS(d["ln_ventas"], X).fit()
    filas = {f["Prueba"].split(" (")[0]: f for f in _filas(_tabla(s, "Diagnóstico de los residuos"))}
    assert abs(filas["Shapiro-Wilk"]["Estadístico"] - stats.shapiro(m.resid)[0]) < 0.001
    lm, plm, _, _ = het_breuschpagan(m.resid, X.values)
    assert abs(filas["Breusch-Pagan"]["Estadístico"] - lm) < 0.001
    assert s["bloques"][-1]["tipo"] == "figura" and "residuos" in s["bloques"][-1]["titulo"]


# ---------------------------------------------------------------- SEM: medición y estructura
@pytest.fixture(scope="module")
def sem_mediacion(cliente):
    """Tres constructos con cargas conocidas y una cadena X → M → Y con efecto directo."""
    rng = np.random.default_rng(2026)
    n = 600
    x = rng.normal(size=n)
    m = 0.6 * x + rng.normal(scale=0.8, size=n)
    y = 0.5 * m + 0.2 * x + rng.normal(scale=0.8, size=n)
    datos = {}
    for nombre, lat, cargas in (("x", x, (0.9, 0.8, 0.7)), ("m", m, (0.85, 0.8, 0.75)), ("y", y, (0.9, 0.85, 0.6))):
        for i, c in enumerate(cargas, 1):
            datos[f"{nombre}{i}"] = c * lat + rng.normal(scale=0.5, size=n)
    df = pd.DataFrame(datos)
    sintaxis = "X =~ x1 + x2 + x3\nM =~ m1 + m2 + m3\nY =~ y1 + y2 + y3\nM ~ X\nY ~ M + X"
    id = _subir(cliente, df, "sem.csv")
    return _analizar(cliente, id, "sem", sintaxis=sintaxis), df


def test_sem_confiabilidad_cr_y_ave_con_las_cargas_del_propio_modelo(sem_mediacion):
    s, df = sem_mediacion
    cargas = _tabla(s, "Modelo de medición")["filas"]
    conf = {f["Constructo"]: f for f in _filas(_tabla(s, "Confiabilidad y validez convergente"))}
    for lat, items in (("X", ["x1", "x2", "x3"]), ("M", ["m1", "m2", "m3"]), ("Y", ["y1", "y2", "y3"])):
        lam = np.array([f[4] for f in cargas if f[0] == lat])
        assert len(lam) == 3
        cr = lam.sum() ** 2 / (lam.sum() ** 2 + (1 - lam ** 2).sum())
        assert abs(conf[lat]["Confiabilidad compuesta (CR)"] - cr) < 0.002
        assert abs(conf[lat]["Varianza media extraída (AVE)"] - (lam ** 2).mean()) < 0.002
        sub = df[items]
        alfa = 3 / 2 * (1 - sub.var().sum() / sub.sum(axis=1).var())
        assert abs(conf[lat]["Alfa de Cronbach"] - alfa) < 0.001
        assert conf[lat]["Ítems"] == 3 and "adecuada" in conf[lat]["Lectura"]


def test_sem_fornell_larcker_r2_y_efecto_indirecto(sem_mediacion):
    s, df = sem_mediacion
    fl = _tabla(s, "Validez discriminante")
    filas = {f[0]: f for f in fl["filas"]}
    conf = {f["Constructo"]: f for f in _filas(_tabla(s, "Confiabilidad y validez convergente"))}
    orden = fl["columnas"][1:]
    for i, a in enumerate(orden):
        assert abs(filas[a][1 + i] - math.sqrt(conf[a]["Varianza media extraída (AVE)"])) < 0.002      # la diagonal es la raíz de la AVE
    # correlación entre X y M: con datos generados con 0,6 y ruido 0,8 debe rondar 0,6 (lo que mide el constructo, no los ítems)
    i, j = sorted((orden.index("X"), orden.index("M")))
    r_xm = filas[orden[j]][1 + i]
    assert 0.5 < r_xm < 0.72
    # y debe coincidir con el coeficiente estandarizado de M ~ X, porque X es su único predictor
    est = _tabla(s, "Modelo estructural")["filas"]
    coef = {(f[0], f[2]): {"Estimación": f[3], "Estandarizada": f[4], "Error típ.": f[5]} for f in est}
    assert abs(r_xm - coef[("M", "X")]["Estandarizada"]) < 0.005
    assert "Se cumple" in fl["notas"][1]
    r2 = {f["Variable"]: f["R cuadrado"] for f in _filas(_tabla(s, "R cuadrado"))}
    assert abs(r2["M"] - coef[("M", "X")]["Estandarizada"] ** 2) < 0.005                                # un solo predictor: R² = β²
    assert 0.25 < r2["Y"] < 0.6
    ind = _filas(_tabla(s, "Efectos indirectos"))
    assert len(ind) == 1 and ind[0]["Ruta"] == "X → M → Y"
    a, b = coef[("M", "X")], coef[("Y", "M")]
    assert abs(ind[0]["Efecto indirecto"] - a["Estimación"] * b["Estimación"]) < 0.002
    se = math.sqrt(a["Estimación"] ** 2 * b["Error típ."] ** 2 + b["Estimación"] ** 2 * a["Error típ."] ** 2)
    assert abs(ind[0]["Error típ. (Sobel)"] - se) < 0.002
    assert abs(ind[0]["Total estandarizado"] - (a["Estandarizada"] * b["Estandarizada"] + coef[("Y", "X")]["Estandarizada"])) < 0.003
    assert ind[0]["Lectura"] == "Mediación parcial"


def test_sem_solo_medicion_no_inventa_estructura(cliente, sem_mediacion):
    _, df = sem_mediacion
    id = _subir(cliente, df, "afc.csv")
    s = _analizar(cliente, id, "sem", sintaxis="X =~ x1 + x2 + x3\nM =~ m1 + m2 + m3")
    titulos = [b.get("titulo", "") for b in s["bloques"]]
    assert "Confiabilidad y validez convergente" in titulos
    assert not any(t.startswith(("R cuadrado", "Efectos indirectos")) for t in titulos)
