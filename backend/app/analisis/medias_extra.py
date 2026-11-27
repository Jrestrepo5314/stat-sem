"""Lo que completa los capítulos 3 y 6 del libro: tamaño del efecto (d de Cohen), prueba para una proporción y ANOVA
de dos factores (diseño factorial con interacción o diseño en bloques sin ella).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.formula.api import ols

from ..almacen import Dataset
from ..formato import etiqueta, etiqueta_valor, p_valor, tabla, texto
from ..modelos import Salida

NOTA_D = "d de Cohen: alrededor de 0,2 es un efecto pequeño; 0,5, mediano; 0,8 o más, grande. La g de Hedges corrige el sesgo en muestras pequeñas."


def magnitud(d: float) -> str:
    a = abs(d)
    if math.isnan(a):
        return ""
    return "Muy pequeño" if a < 0.2 else "Pequeño" if a < 0.5 else "Mediano" if a < 0.8 else "Grande"


def hedges(d: float, gl: float) -> float:
    return d * (1 - 3 / (4 * gl - 1)) if gl > 1 else float("nan")


def d_una_muestra(s: pd.Series, valor: float) -> float:
    de = s.std(ddof=1)
    return (s.mean() - valor) / de if de > 0 else float("nan")


def d_independientes(a: pd.Series, b: pd.Series) -> float:
    gl = len(a) + len(b) - 2
    sp = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / gl) if gl > 0 else 0
    return (a.mean() - b.mean()) / sp if sp > 0 else float("nan")


def proporcion_una_muestra(ds: Dataset, variable: str, valor_exito, proporcion_prueba: float = 0.5) -> Salida:
    """Contraste de una proporción frente a un valor de referencia: prueba Z, binomial exacta e intervalos de confianza."""
    titulo = "Prueba para una proporción"
    try:
        p0 = float(proporcion_prueba)
    except (TypeError, ValueError):
        p0 = float("nan")
    if not 0 < p0 < 1:
        return Salida(titulo=titulo, procedimiento="proporcion_una_muestra",
                      bloques=[texto("La proporción de prueba debe estar entre 0 y 1 (por ejemplo, 0.5).", "error")])
    s = ds.perdidos_como_nan([variable])[variable].dropna()
    exito = valor_exito
    if pd.api.types.is_numeric_dtype(s):
        try:
            exito = float(valor_exito)
        except (TypeError, ValueError):
            return Salida(titulo=titulo, procedimiento="proporcion_una_muestra",
                          bloques=[texto(f"«{valor_exito}» no es un valor de {variable}: escriba el código tal como está en los datos.", "error")])
    else:
        s, exito = s.astype(str), str(valor_exito)
    n, x = len(s), int((s == exito).sum())
    if n == 0:
        return Salida(titulo=titulo, procedimiento="proporcion_una_muestra", bloques=[texto("No hay casos válidos.", "error")])
    p = x / n
    z = (p - p0) / math.sqrt(p0 * (1 - p0) / n)
    pz = 2 * stats.norm.sf(abs(z))
    exacta = stats.binomtest(x, n, p0).pvalue
    zc = stats.norm.ppf(0.975)
    wald = zc * math.sqrt(p * (1 - p) / n)
    centro = (p + zc ** 2 / (2 * n)) / (1 + zc ** 2 / n)
    semi = zc * math.sqrt(p * (1 - p) / n + zc ** 2 / (4 * n ** 2)) / (1 + zc ** 2 / n)
    h = 2 * math.asin(math.sqrt(p)) - 2 * math.asin(math.sqrt(p0))
    bloques = [
        tabla("Proporción observada", ["Variable", "Categoría de interés", "Casos", "N válido", "Proporción", "Porcentaje"],
              [[etiqueta(ds, variable), etiqueta_valor(ds, variable, exito), x, n, p, 100 * p]]),
        tabla(f"Contraste (proporción de prueba = {p0:g})".replace(".", ","),
              ["Prueba", "Estadístico", "Sig. (bilateral)"],
              [["Z (aproximación normal)", z, p_valor(pz)], ["Binomial exacta", None, p_valor(exacta)]],
              notas=["La aproximación normal vale cuando n·p₀ y n·(1 − p₀) son al menos 5"
                     + (f" (aquí {n * p0:.1f} y {n * (1 - p0):.1f})." if min(n * p0, n * (1 - p0)) >= 5
                        else f" (aquí {n * p0:.1f} y {n * (1 - p0):.1f}: use la binomial exacta)."),
                     f"Tamaño del efecto: h de Cohen = {h:.3f} ({magnitud(h).lower()})."]),
        tabla("Intervalo de confianza del 95 % para la proporción", ["Método", "Inferior", "Superior"],
              [["Wald (el de los libros de texto)", max(0.0, p - wald), min(1.0, p + wald)],
               ["Wilson (recomendado con muestras pequeñas o proporciones extremas)", centro - semi, centro + semi]]),
    ]
    if x == 0:
        bloques.insert(0, texto(f"Ningún caso tiene el valor «{valor_exito}» en {variable}: revise el código que escribió.", "aviso"))
    return Salida(titulo=titulo, procedimiento="proporcion_una_muestra", bloques=bloques)


def _tukey_modelo(medias: pd.Series, enes: pd.Series, mse: float, gl: float, ds: Dataset, factor: str) -> list[list]:
    """Tukey-Kramer con el error del modelo completo (así sirve también cuando hay un segundo factor o bloques)."""
    k, filas = len(medias), []
    niveles = list(medias.index)
    for i in range(k):
        for j in range(i + 1, k):
            a, b = niveles[i], niveles[j]
            dif = medias[a] - medias[b]
            se = math.sqrt(mse / 2 * (1 / enes[a] + 1 / enes[b]))
            p = float(stats.studentized_range.sf(abs(dif) / se, k, gl)) if se > 0 else float("nan")
            qc = float(stats.studentized_range.ppf(0.95, k, gl))
            filas.append([etiqueta_valor(ds, factor, a), etiqueta_valor(ds, factor, b), dif, p_valor(p),
                          dif - qc * se, dif + qc * se, "Sí" if p < 0.05 else "No"])
    return filas


def anova_dos_factores(ds: Dataset, dependiente: str, factor_a: str, factor_b: str, interaccion: bool = True,
                       post_hoc: bool = True) -> Salida:
    """ANOVA de dos factores con sumas de cuadrados tipo III. Con interacción es el diseño factorial; sin ella, el
    diseño en bloques completos al azar (el segundo factor es el bloque)."""
    titulo = "ANOVA de dos factores" + ("" if interaccion else " (diseño en bloques)")
    proc = "anova_dos_factores"
    if factor_a == factor_b:
        return Salida(titulo=titulo, procedimiento=proc, bloques=[texto("Los dos factores deben ser variables distintas.", "error")])
    df = ds.perdidos_como_nan([dependiente, factor_a, factor_b])
    sub = pd.DataFrame({"y": pd.to_numeric(df[dependiente], errors="coerce"), "a": df[factor_a], "b": df[factor_b]}).dropna()
    na, nb = sub["a"].nunique(), sub["b"].nunique()
    if na < 2 or nb < 2:
        return Salida(titulo=titulo, procedimiento=proc, bloques=[texto("Cada factor necesita al menos dos niveles con datos.", "error")])
    celdas = sub.groupby(["a", "b"])["y"].agg(["count", "mean", "std"])
    if interaccion and (len(celdas) < na * nb or (celdas["count"] < 2).any()):
        return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(
            "Para estimar la interacción cada combinación de niveles necesita al menos dos casos. "
            "Si tiene una sola observación por combinación (un diseño en bloques), desmarque «Incluir la interacción».", "error")])
    if len(sub) <= na + nb - 1 + ((na - 1) * (nb - 1) if interaccion else 0):
        return Salida(titulo=titulo, procedimiento=proc, bloques=[texto("No hay casos suficientes para estimar el error.", "error")])
    formula = "y ~ C(a, Sum) * C(b, Sum)" if interaccion else "y ~ C(a, Sum) + C(b, Sum)"
    modelo = ols(formula, data=sub).fit()
    aov = sm.stats.anova_lm(modelo, typ=3)
    sce, gle = float(aov.loc["Residual", "sum_sq"]), float(aov.loc["Residual", "df"])
    mse = sce / gle
    nombres = {"C(a, Sum)": etiqueta(ds, factor_a), "C(b, Sum)": etiqueta(ds, factor_b) + ("" if interaccion else " (bloque)"),
               "C(a, Sum):C(b, Sum)": f"{factor_a} × {factor_b}"}
    filas = []
    for clave, nombre in nombres.items():
        if clave not in aov.index:
            continue
        sc, gl, f, p = (float(aov.loc[clave, c]) for c in ("sum_sq", "df", "F", "PR(>F)"))
        filas.append([nombre, sc, gl, sc / gl, f, p_valor(p), sc / (sc + sce)])
    total = float(((sub["y"] - sub["y"].mean()) ** 2).sum())
    filas += [["Error", sce, gle, mse, None, None, None], ["Total corregido", total, len(sub) - 1, None, None, None, None]]
    coma = lambda x: f"{x:.3f}".replace(".", ",")  # noqa: E731
    notas = [f"Variable dependiente: {etiqueta(ds, dependiente)}. N = {len(sub)}. R cuadrado = {coma(modelo.rsquared)} (corregida = {coma(modelo.rsquared_adj)}).",
             "Sumas de cuadrados tipo III (las de SPSS). Eta cuadrado parcial = SC del efecto / (SC del efecto + SC del error): 0,01 pequeño, 0,06 mediano, 0,14 grande."]
    equilibrado = celdas["count"].nunique() == 1 and len(celdas) == na * nb
    if not equilibrado:
        notas.append("El diseño no es equilibrado (las combinaciones no tienen el mismo número de casos): por eso las sumas de los efectos no dan el total.")
    bloques = []
    desc = [[etiqueta_valor(ds, factor_a, a), etiqueta_valor(ds, factor_b, b), int(f["count"]), f["mean"], f["std"] if f["count"] > 1 else None]
            for (a, b), f in celdas.iterrows()]
    bloques.append(tabla("Estadísticos descriptivos", [etiqueta(ds, factor_a), etiqueta(ds, factor_b), "N", "Media", "Desv. típica"], desc))
    if interaccion:
        grupos = [g["y"].values for _, g in sub.groupby(["a", "b"])]
        lev_f, lev_p = stats.levene(*grupos, center="mean")
        bloques.append(tabla("Prueba de homogeneidad de varianzas (Levene)", ["Estadístico de Levene", "gl1", "gl2", "Sig."],
                             [[lev_f, len(grupos) - 1, len(sub) - len(grupos), p_valor(lev_p)]]))
    bloques.append(tabla("Pruebas de los efectos inter-sujetos", ["Fuente", "Suma de cuadrados tipo III", "gl", "Media cuadrática", "F", "Sig.", "Eta cuadrado parcial"],
                         filas, notas=notas))
    if interaccion and "C(a, Sum):C(b, Sum)" in aov.index:
        pi = float(aov.loc["C(a, Sum):C(b, Sum)", "PR(>F)"])
        bloques.append(texto(
            ("La interacción es significativa: el efecto de un factor cambia según el nivel del otro. Lea las medias de cada combinación "
             "antes que los efectos principales." if pi < 0.05 else
             "La interacción no es significativa: los efectos principales se pueden leer por separado."), "parrafo"))
    if not interaccion:
        # ¿valió la pena bloquear? Eficiencia relativa frente a un diseño completamente al azar (capítulo 6)
        scb, glb = float(aov.loc["C(b, Sum)", "sum_sq"]), float(aov.loc["C(b, Sum)", "df"])
        gla = float(aov.loc["C(a, Sum)", "df"])
        er = (glb * (scb / glb) + (gla + gla * glb) * mse) / ((glb + gla + gla * glb) * mse) if equilibrado and mse > 0 else None
        if er is not None:
            bloques.append(texto(f"Eficiencia relativa del bloqueo = {er:.2f}".replace(".", ",") + (
                ": bloquear redujo el error; un diseño sin bloques habría necesitado más repeticiones para la misma precisión." if er > 1
                else ": bloquear no mejoró la precisión con estos datos."), "parrafo"))
    for clave, factor in (("a", factor_a), ("b", factor_b)):
        g = sub.groupby(clave)["y"]
        medias, enes = g.mean(), g.count()
        bloques.append(tabla(f"Medias marginales · {etiqueta(ds, factor)}", ["Nivel", "N", "Media", "Error típ.", "IC 95 % inferior", "IC 95 % superior"],
                             [[etiqueta_valor(ds, factor, k), int(enes[k]), medias[k], math.sqrt(mse / enes[k]),
                               medias[k] - stats.t.ppf(0.975, gle) * math.sqrt(mse / enes[k]),
                               medias[k] + stats.t.ppf(0.975, gle) * math.sqrt(mse / enes[k])] for k in medias.index],
                             notas=["Medias observadas de cada nivel; el error típico usa la media cuadrática del error del modelo."]))
        if post_hoc and len(medias) > 2 and not (clave == "b" and not interaccion):
            bloques.append(tabla(f"Comparaciones múltiples (Tukey HSD) · {etiqueta(ds, factor)}",
                                 ["Nivel (I)", "Nivel (J)", "Diferencia de medias (I-J)", "Sig.", "IC 95 % inferior", "IC 95 % superior", "Diferencia significativa"],
                                 _tukey_modelo(medias, enes, mse, gle, ds, factor),
                                 notas=["Tukey-Kramer con la media cuadrática del error del modelo completo."]))
    res = modelo.resid
    if 3 <= len(res) <= 5000:
        w, p = stats.shapiro(res)
        bloques.append(tabla("Normalidad de los residuos", ["Prueba", "Estadístico", "gl", "Sig."], [["Shapiro-Wilk", w, len(res), p_valor(p)]],
                             notas=["El ANOVA supone residuos normales y varianzas parecidas entre grupos; con grupos de tamaño similar tolera desviaciones moderadas."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


def diagnostico_residuos(modelo, X) -> list:
    """Bloques de diagnóstico de una regresión: normalidad y homocedasticidad de los residuos (capítulo 4, paso 7)."""
    from statsmodels.stats.diagnostic import het_breuschpagan

    from .graficos import figura, svg_qq
    res = pd.Series(np.asarray(modelo.resid, dtype=float))
    filas = []
    if 3 <= len(res) <= 5000:
        w, p = stats.shapiro(res)
        filas.append(["Shapiro-Wilk (normalidad de los residuos)", w, len(res), p_valor(p)])
    try:
        lm, plm, _, _ = het_breuschpagan(modelo.resid, X)
        filas.append(["Breusch-Pagan (homocedasticidad)", lm, X.shape[1] - 1, p_valor(float(plm))])
    except Exception:  # noqa: BLE001 - un modelo degenerado no debe tumbar la regresión
        pass
    bloques = []
    if filas:
        bloques.append(tabla("Diagnóstico de los residuos", ["Prueba", "Estadístico", "gl", "Sig."], filas,
                             notas=["Con Sig. mayor que 0,05 no se rechaza el supuesto: residuos normales (Shapiro-Wilk) y varianza constante (Breusch-Pagan).",
                                    "Durbin-Watson (en el resumen del modelo) cerca de 2 indica residuos sin autocorrelación."]))
    if len(res) >= 3:
        bloques.append(figura("Gráfico Q-Q normal de los residuos", svg_qq(res, "los residuos", "Residuo"),
                              ["Si los puntos siguen la recta, los residuos se parecen a la normal."]))
    return bloques
