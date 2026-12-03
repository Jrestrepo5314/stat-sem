"""ANCOVA, MANOVA, regresión logística multinomial, análisis discriminante y series de tiempo (suavizado exponencial
con pronóstico), como en SPSS."""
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
from .graficos import AZUL, GRIS, ROJO, TINTA, _Lienzo, _n, figura


def _error(titulo: str, proc: str, mensaje: str) -> Salida:
    return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(mensaje, "error")])


def _base(ds: Dataset, numericas: list[str], grupo: str | None = None) -> pd.DataFrame:
    df = ds.perdidos_como_nan(numericas + ([grupo] if grupo else []))
    out = df[numericas].apply(pd.to_numeric, errors="coerce")
    if grupo:
        out[grupo] = df[grupo]
    return out.dropna()


# ---------------------------------------------------------------- ANCOVA
def ancova(ds: Dataset, dependiente: str, factor: str, covariables: list[str]) -> Salida:
    titulo, proc = "ANCOVA (análisis de covarianza)", "ancova"
    if not covariables:
        return _error(titulo, proc, "Pase al menos una covariable. Sin covariables, use el ANOVA de un factor.")
    if dependiente in covariables or factor in covariables or factor == dependiente:
        return _error(titulo, proc, "La dependiente, el factor y las covariables deben ser variables distintas.")
    df = _base(ds, [dependiente] + covariables, factor)
    n, k = len(df), df[factor].nunique()
    if k < 2 or n <= k + len(covariables) + 1:
        return _error(titulo, proc, "Se necesitan al menos dos grupos y más casos que parámetros.")
    d = pd.DataFrame({"y": df[dependiente].astype(float), "g": df[factor]})
    cov = [f"c{i}" for i in range(len(covariables))]
    for nombre, c in zip(cov, covariables):
        d[nombre] = df[c].astype(float)
    m = ols("y ~ C(g, Sum) + " + " + ".join(cov), data=d).fit()
    aov = sm.stats.anova_lm(m, typ=3)
    sce, gle = float(aov.loc["Residual", "sum_sq"]), float(aov.loc["Residual", "df"])
    filas = []
    for clave, nombre in [("C(g, Sum)", etiqueta(ds, factor))] + [(c, etiqueta(ds, v) + " (covariable)") for c, v in zip(cov, covariables)]:
        sc, gl, f, p = (float(aov.loc[clave, x]) for x in ("sum_sq", "df", "F", "PR(>F)"))
        filas.append([nombre, sc, gl, sc / gl, f, p_valor(p), sc / (sc + sce)])
    filas.append(["Error", sce, gle, sce / gle, None, None, None])
    bloques = [tabla("Estadísticos descriptivos", [etiqueta(ds, factor), "N", "Media observada", "Desv. típica"],
                     [[etiqueta_valor(ds, factor, g), len(x), x["y"].mean(), x["y"].std(ddof=1)] for g, x in d.groupby("g", sort=True)])]
    # supuesto de la ANCOVA: la pendiente de la covariable es la misma en todos los grupos
    inter = ols("y ~ C(g, Sum) * (" + " + ".join(cov) + ")", data=d).fit()
    comp = sm.stats.anova_lm(m, inter)
    p_pend = float(comp["Pr(>F)"].iloc[1])
    bloques.append(tabla("Homogeneidad de las pendientes de regresión", ["F", "gl1", "gl2", "Sig."],
                         [[float(comp["F"].iloc[1]), float(comp["df_diff"].iloc[1]), float(comp["df_resid"].iloc[1]), p_valor(p_pend)]],
                         notas=["Contrasta la interacción entre el factor y las covariables. " + (
                             "Sig. menor que 0.05: la covariable no actúa igual en todos los grupos y la ANCOVA no es apropiada; interprete con cautela."
                             if p_pend < 0.05 else "Sig. mayor que 0.05: se cumple el supuesto y la ANCOVA se puede interpretar.")]))
    bloques.append(tabla("Pruebas de los efectos inter-sujetos", ["Fuente", "Suma de cuadrados tipo III", "gl", "Media cuadrática", "F", "Sig.", "Eta cuadrado parcial"], filas,
                         notas=[f"Variable dependiente: {etiqueta(ds, dependiente)}. N = {n}. R cuadrado = {m.rsquared:.3f} (corregida = {m.rsquared_adj:.3f}).",
                                "El efecto del factor ya descuenta lo que explican las covariables."]))
    # medias ajustadas: lo que valdría cada grupo si todos tuvieran la covariable en su media general
    nuevos = pd.DataFrame({"g": sorted(d["g"].unique(), key=str)})
    for c in cov:
        nuevos[c] = d[c].mean()
    pr = m.get_prediction(nuevos).summary_frame(alpha=0.05)
    bloques.append(tabla("Medias marginales estimadas (ajustadas por las covariables)", [etiqueta(ds, factor), "Media ajustada", "Error típ.", "IC 95 % inferior", "IC 95 % superior"],
                         [[etiqueta_valor(ds, factor, g), pr["mean"].iloc[i], pr["mean_se"].iloc[i], pr["mean_ci_lower"].iloc[i], pr["mean_ci_upper"].iloc[i]] for i, g in enumerate(nuevos["g"])],
                         notas=["Covariables evaluadas en su media: " + "; ".join(f"{v} = {_n(d[c].mean())}" for c, v in zip(cov, covariables)) + ".",
                                "Compare estas medias, no las observadas: son las que quedan después de igualar a los grupos en las covariables."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- MANOVA
def manova(ds: Dataset, dependientes: list[str], factor: str) -> Salida:
    from statsmodels.multivariate.manova import MANOVA
    titulo, proc = "MANOVA (análisis multivariante de la varianza)", "manova"
    if len(dependientes) < 2:
        return _error(titulo, proc, "El MANOVA necesita dos o más variables dependientes. Con una sola, use el ANOVA de un factor.")
    df = _base(ds, dependientes, factor)
    n, k, p = len(df), df[factor].nunique(), len(dependientes)
    if k < 2 or n <= k + p:
        return _error(titulo, proc, "Se necesitan al menos dos grupos y más casos que grupos más variables.")
    d = pd.DataFrame({f"y{i}": df[v].astype(float).values for i, v in enumerate(dependientes)})
    d["g"] = df[factor].values
    try:
        r = MANOVA.from_formula(" + ".join(f"y{i}" for i in range(p)) + " ~ C(g)", data=d).mv_test()
    except Exception as e:  # noqa: BLE001 - matrices singulares
        return _error(titulo, proc, f"El MANOVA no se pudo calcular ({e}). Suele ocurrir cuando una variable dependiente es combinación exacta de otras.")
    t = r.results["C(g)"]["stat"]
    nombres = {"Wilks' lambda": "Lambda de Wilks", "Pillai's trace": "Traza de Pillai", "Hotelling-Lawley trace": "Traza de Hotelling-Lawley", "Roy's greatest root": "Raíz mayor de Roy"}
    filas = [[nombres[i], float(t.loc[i, "Value"]), float(t.loc[i, "F Value"]), float(t.loc[i, "Num DF"]), float(t.loc[i, "Den DF"]), p_valor(float(t.loc[i, "Pr > F"]))] for i in nombres]
    bloques = [tabla("Estadísticos descriptivos", [etiqueta(ds, factor), "N"] + [etiqueta(ds, v) for v in dependientes],
                     [[etiqueta_valor(ds, factor, g), len(x)] + [float(x[f"y{i}"].mean()) for i in range(p)] for g, x in d.groupby("g", sort=True)],
                     notas=["Las columnas de las variables son la media de cada grupo."]),
               tabla("Contrastes multivariados", ["Estadístico", "Valor", "F", "gl de la hipótesis", "gl del error", "Sig."], filas,
                     notas=["Los cuatro contrastan lo mismo: si los grupos difieren en el conjunto de las variables. La traza de Pillai es la más robusta cuando los grupos son de distinto tamaño.",
                            f"N = {n}."])]
    uni = []
    for i, v in enumerate(dependientes):
        grupos = [x[f"y{i}"].values for _, x in d.groupby("g")]
        f, pv = stats.f_oneway(*grupos)
        y = d[f"y{i}"]
        sce = sum(len(g) * (g.mean() - y.mean()) ** 2 for g in grupos)
        uni.append([etiqueta(ds, v), f, k - 1, n - k, p_valor(float(pv)), p_valor(min(1.0, float(pv) * p)), sce / float(((y - y.mean()) ** 2).sum())])
    bloques.append(tabla("Pruebas univariadas (un ANOVA por variable)", ["Variable dependiente", "F", "gl1", "gl2", "Sig.", "Sig. con Bonferroni", "Eta cuadrado"], uni,
                         notas=["Léalas solo si el contraste multivariado es significativo. La columna con Bonferroni corrige por el número de variables."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- regresión logística multinomial
def regresion_multinomial(ds: Dataset, dependiente: str, independientes: list[str]) -> Salida:
    titulo, proc = "Regresión logística multinomial", "regresion_multinomial"
    df = _base(ds, independientes, dependiente)
    niveles = sorted(df[dependiente].unique(), key=str)
    k, n, q = len(niveles), len(df), len(independientes)
    if k < 3:
        return _error(titulo, proc, f"La variable dependiente tiene {k} categorías: con dos use la regresión logística binaria.")
    if k > 8:
        return _error(titulo, proc, f"La variable dependiente tiene {k} categorías: son demasiadas para este modelo. Agrúpelas con «Recodificar».")
    if n <= (k - 1) * (q + 1) + 5:
        return _error(titulo, proc, "No hay casos suficientes para estimar el modelo.")
    y = pd.Categorical(df[dependiente], categories=niveles).codes
    X = sm.add_constant(df[independientes].astype(float))
    try:
        m = sm.MNLogit(y, X).fit(disp=0, maxiter=300)
    except Exception as e:  # noqa: BLE001
        return _error(titulo, proc, f"El modelo no se pudo estimar ({e}). Suele ocurrir con categorías casi vacías o variables que separan por completo los grupos.")
    ll, ll0 = float(m.llf), float(m.llnull)
    chi, gl = 2 * (ll - ll0), (k - 1) * q
    cox = 1 - math.exp(2 * (ll0 - ll) / n)
    cuentas = pd.Series(y).value_counts().sort_index()
    bloques = [
        tabla("Resumen del procesamiento de los casos", ["Categoría de " + dependiente, "N", "%"],
              [[etiqueta_valor(ds, dependiente, c), int(cuentas[i]), 100 * cuentas[i] / n] for i, c in enumerate(niveles)] + [["Total", n, 100]], dec=1,
              notas=[f"Categoría de referencia: {etiqueta_valor(ds, dependiente, niveles[0])} (la primera). Cada bloque de coeficientes compara una categoría con ella."]),
        tabla("Información sobre el ajuste del modelo", ["-2 log de la verosimilitud", "Chi-cuadrado", "gl", "Sig.", "Cox y Snell", "Nagelkerke", "McFadden"],
              [[-2 * ll, chi, gl, p_valor(float(stats.chi2.sf(chi, gl))), cox, cox / (1 - math.exp(2 * ll0 / n)), 1 - ll / ll0]]),
    ]
    params, errores = np.asarray(m.params), np.asarray(m.bse)
    filas = []
    for j in range(k - 1):
        for i, nombre in enumerate(X.columns):
            b, se = float(params[i, j]), float(errores[i, j])
            wald = (b / se) ** 2 if se > 0 else float("nan")
            filas.append([etiqueta_valor(ds, dependiente, niveles[j + 1]), "(Constante)" if nombre == "const" else etiqueta(ds, nombre), b, se, wald,
                          p_valor(float(stats.chi2.sf(wald, 1))), None if nombre == "const" else math.exp(b)])
    bloques.append(tabla("Estimaciones de los parámetros", ["Categoría (frente a la de referencia)", "Variable", "B", "Error típ.", "Wald", "Sig.", "Exp(B)"], filas,
                         notas=["Exp(B) mayor que 1: al subir la variable, aumentan los momios de pertenecer a esa categoría en vez de a la de referencia."]))
    pred = np.asarray(m.predict(X)).argmax(axis=1)
    cl = [[etiqueta_valor(ds, dependiente, niveles[i])] + [int(((y == i) & (pred == j)).sum()) for j in range(k)] + [100 * float((pred[y == i] == i).mean()) if (y == i).any() else None] for i in range(k)]
    cl.append(["Porcentaje global"] + [None] * k + [100 * float((pred == y).mean())])
    bloques.append(tabla("Clasificación", ["Observado"] + [f"Pronosticado: {etiqueta_valor(ds, dependiente, c)}" for c in niveles] + ["Porcentaje correcto"], cl, dec=1))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- análisis discriminante
def analisis_discriminante(ds: Dataset, grupo: str, variables: list[str]) -> Salida:
    titulo, proc = "Análisis discriminante", "analisis_discriminante"
    if len(variables) < 2:
        return _error(titulo, proc, "Pase al menos dos variables independientes.")
    df = _base(ds, variables, grupo)
    niveles = sorted(df[grupo].unique(), key=str)
    k, n, p = len(niveles), len(df), len(variables)
    if k < 2 or k > 10:
        return _error(titulo, proc, "La variable de agrupación debe tener entre 2 y 10 grupos.")
    X = df[variables].values.astype(float)
    g = pd.Categorical(df[grupo], categories=niveles).codes
    tam = np.bincount(g, minlength=k)
    if (tam <= 1).any() or n - k <= p:
        return _error(titulo, proc, "Cada grupo necesita al menos dos casos, y en total más casos que variables.")
    medias = np.array([X[g == j].mean(axis=0) for j in range(k)])
    W = sum((X[g == j] - medias[j]).T @ (X[g == j] - medias[j]) for j in range(k))
    T = (X - X.mean(axis=0)).T @ (X - X.mean(axis=0))
    B = T - W
    try:
        Winv = np.linalg.inv(W)
    except np.linalg.LinAlgError:
        return _error(titulo, proc, "Las variables están repetidas o una es combinación exacta de otras: retire alguna.")
    vals, vecs = np.linalg.eig(Winv @ B)
    orden = np.argsort(-vals.real)
    nf = min(k - 1, p)
    vals, vecs = vals.real[orden][:nf], vecs.real[:, orden][:, :nf]
    vals = np.clip(vals, 0, None)
    Sw = W / (n - k)
    escala = np.sqrt(np.einsum("ij,jk,ki->i", vecs.T, Sw, vecs))          # que cada función tenga varianza intra-grupo igual a 1
    coef = vecs / escala
    coef = coef * np.where((coef * np.sqrt(np.diag(Sw))[:, None]).sum(axis=0) < 0, -1, 1)
    bloques = [tabla("Estadísticos de grupo", [etiqueta(ds, grupo), "N"] + [etiqueta(ds, v) for v in variables],
                     [[etiqueta_valor(ds, grupo, c), int(tam[j])] + [float(x) for x in medias[j]] for j, c in enumerate(niveles)], notas=["Las columnas de las variables son la media de cada grupo."])]
    total = vals.sum() or 1
    bloques.append(tabla("Autovalores", ["Función", "Autovalor", "% de varianza", "% acumulado", "Correlación canónica"],
                         [[i + 1, vals[i], 100 * vals[i] / total, 100 * vals[: i + 1].sum() / total, math.sqrt(vals[i] / (1 + vals[i]))] for i in range(nf)]))
    filas = []
    for i in range(nf):
        lam = float(np.prod(1 / (1 + vals[i:])))
        chi = -(n - 1 - (p + k) / 2) * math.log(lam)
        gl = (p - i) * (k - i - 1)
        filas.append([f"{i + 1} a {nf}" if i < nf - 1 else str(nf), lam, chi, gl, p_valor(float(stats.chi2.sf(chi, gl)))])
    bloques.append(tabla("Lambda de Wilks", ["Contraste de las funciones", "Lambda de Wilks", "Chi-cuadrado", "gl", "Sig."], filas,
                         notas=["Sig. menor que 0.05 en la primera fila: las variables, en conjunto, separan a los grupos."]))
    est = coef * np.sqrt(np.diag(Sw))[:, None]
    bloques.append(tabla("Coeficientes estandarizados de las funciones discriminantes", ["Variable"] + [f"Función {i + 1}" for i in range(nf)],
                         [[etiqueta(ds, v)] + [float(x) for x in est[i]] for i, v in enumerate(variables)],
                         notas=["El valor absoluto indica cuánto pesa cada variable para separar los grupos."]))
    centro = X.mean(axis=0)
    bloques.append(tabla("Funciones en los centroides de los grupos", [etiqueta(ds, grupo)] + [f"Función {i + 1}" for i in range(nf)],
                         [[etiqueta_valor(ds, grupo, c)] + [float(x) for x in (medias[j] - centro) @ coef] for j, c in enumerate(niveles)],
                         notas=["Los grupos con centroides alejados en una función son los que esa función distingue."]))
    # clasificación con la covarianza común y probabilidades previas iguales a los tamaños de grupo
    Sinv = np.linalg.inv(Sw)
    dist = np.array([np.einsum("ij,jk,ik->i", X - medias[j], Sinv, X - medias[j]) - 2 * math.log(tam[j] / n) for j in range(k)]).T
    pred = dist.argmin(axis=1)
    cl = [[etiqueta_valor(ds, grupo, niveles[i])] + [int(((g == i) & (pred == j)).sum()) for j in range(k)] + [100 * float((pred[g == i] == i).mean())] for i in range(k)]
    cl.append(["Porcentaje global"] + [None] * k + [100 * float((pred == g).mean())])
    bloques.append(tabla("Resultados de la clasificación", ["Grupo real"] + [f"Pronosticado: {etiqueta_valor(ds, grupo, c)}" for c in niveles] + ["Porcentaje correcto"], cl, dec=1,
                         notas=[f"Clasificados con los mismos casos que estimaron las funciones, así que el porcentaje es optimista. Por azar se acertaría alrededor del {100 * float(((tam / n) ** 2).sum()):.1f} %."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- series de tiempo
def serie_tiempo(ds: Dataset, variable: str, periodo=0, pronosticos=6) -> Salida:
    """Suavizado exponencial (Holt, o Holt-Winters si hay estacionalidad) con pronóstico. Los casos van en orden de tiempo."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    titulo, proc = "Serie de tiempo: suavizado y pronóstico", "serie_tiempo"
    try:
        m_, h = int(float(periodo or 0)), int(float(pronosticos or 0))
    except (TypeError, ValueError):
        return _error(titulo, proc, "El periodo estacional y el número de pronósticos deben ser números enteros.")
    y = pd.to_numeric(ds.perdidos_como_nan([variable])[variable], errors="coerce")
    if y.isna().any():
        return _error(titulo, proc, f"La serie tiene {int(y.isna().sum())} casos sin dato: una serie de tiempo no puede tener huecos. Complete o retire esos periodos.")
    n = len(y)
    if n < 8:
        return _error(titulo, proc, "Se necesitan al menos 8 periodos.")
    if not 0 <= h <= 60:
        return _error(titulo, proc, "El número de pronósticos debe estar entre 0 y 60.")
    if m_ == 1 or m_ < 0:
        m_ = 0
    if m_ and n < 2 * m_:
        return _error(titulo, proc, f"Para una estacionalidad de {m_} periodos se necesitan al menos {2 * m_} datos (dos ciclos completos); la serie tiene {n}.")
    y = y.astype(float).reset_index(drop=True)
    try:
        modelo = ExponentialSmoothing(y, trend="add", seasonal="add" if m_ else None, seasonal_periods=m_ or None, initialization_method="estimated").fit()
    except Exception as e:  # noqa: BLE001
        return _error(titulo, proc, f"El modelo no se pudo ajustar ({e}).")
    ajuste = np.asarray(modelo.fittedvalues, dtype=float)
    res = y.values - ajuste
    rmse = float(np.sqrt((res ** 2).mean()))
    mape = float(np.mean(np.abs(res[y.values != 0] / y.values[y.values != 0])) * 100) if (y.values != 0).any() else float("nan")
    par = modelo.params
    suaves = [float(par["smoothing_level"]), float(par["smoothing_trend"])] + ([float(par["smoothing_seasonal"])] if m_ else [])
    notas_modelo = ["Los parámetros van de 0 a 1: cerca de 1, el modelo reacciona rápido a los datos recientes; cerca de 0, cambia despacio."]
    if max(suaves) < 0.01:
        notas_modelo.append("Todos los parámetros quedaron en cero o casi: no es una falla del cálculo, son los valores que dan el menor "
                            "error de los pronósticos de un paso. El modelo queda como una recta de tendencia"
                            + (" más un patrón estacional fijo" if m_ else "") + ": los vaivenes de un periodo a otro se tratan como "
                            "ruido que no anuncia nada. Otros programas que fijan el arranque de otra forma (como HoltWinters de R) "
                            "pueden dar parámetros distintos.")
    elif suaves[0] < 0.01:
        notas_modelo.append("Alfa quedó en cero o casi: el nivel no se corrige con los datos nuevos y sigue la tendencia estimada.")
    bloques = [tabla("Modelo", ["Característica", "Valor"],
                     [["Método", "Holt-Winters aditivo (nivel, tendencia y estacionalidad)" if m_ else "Holt (nivel y tendencia)"], ["Periodos observados", n],
                      ["Periodo estacional", m_ if m_ else "Sin estacionalidad"], ["Alfa (nivel)", float(par["smoothing_level"])], ["Beta (tendencia)", float(par["smoothing_trend"])]]
                     + ([["Gamma (estacionalidad)", float(par["smoothing_seasonal"])]] if m_ else []),
                     notas=notas_modelo),
               tabla("Bondad del ajuste", ["Medida", "Valor"],
                     [["Error cuadrático medio (RMSE)", rmse], ["Error absoluto medio (MAE)", float(np.abs(res).mean())], ["Error porcentual absoluto medio (MAPE, %)", mape]],
                     notas=["RMSE y MAE están en las unidades de la variable; el MAPE, en porcentaje: por debajo de 10 % suele considerarse un buen ajuste."])]
    if m_:
        est = np.asarray(modelo.season[:m_], dtype=float)
        bloques.append(tabla("Índices estacionales", ["Posición en el ciclo", "Efecto estacional"], [[i + 1, float(v)] for i, v in enumerate(est)],
                             notas=["Cuánto se aleja cada posición del ciclo (mes, trimestre…) del nivel de la serie. Positivo: periodo alto."]))
    pron = np.asarray(modelo.forecast(h), dtype=float) if h else np.array([])
    if h:
        z = stats.norm.ppf(0.975)
        ancho = [z * rmse * math.sqrt(i + 1) for i in range(h)] if not m_ else [z * rmse * math.sqrt(1 + i // m_) for i in range(h)]
        bloques.append(tabla("Pronósticos", ["Periodo", "Pronóstico", "Límite inferior 95 % (aprox.)", "Límite superior 95 % (aprox.)"],
                             [[n + i + 1, float(pron[i]), float(pron[i] - ancho[i]), float(pron[i] + ancho[i])] for i in range(h)],
                             notas=["Los límites son aproximados (se abren con el horizonte a partir del error del ajuste): mientras más lejos el pronóstico, menos confiable."]))
    todo = np.concatenate([y.values, pron, ajuste])
    lo, hi = float(todo.min()), float(todo.max())
    margen = (hi - lo) * 0.08 or 1
    lz = _Lienzo(1, n + max(h, 1), lo - margen, hi + margen, "Periodo", etiqueta(ds, variable))
    lz.p.append(f'<polyline points="{" ".join(f"{lz.px(i + 1):.1f},{lz.py(v):.1f}" for i, v in enumerate(y.values))}" fill="none" stroke="{AZUL}" stroke-width="2"/>')
    lz.p.append(f'<polyline points="{" ".join(f"{lz.px(i + 1):.1f},{lz.py(v):.1f}" for i, v in enumerate(ajuste))}" fill="none" stroke="{GRIS}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    if h:
        pts = [(n, float(y.values[-1]))] + [(n + i + 1, float(v)) for i, v in enumerate(pron)]
        lz.p.append(f'<polyline points="{" ".join(f"{lz.px(a):.1f},{lz.py(b):.1f}" for a, b in pts)}" fill="none" stroke="{ROJO}" stroke-width="2.2"/>')
        lz.p.append(f'<line x1="{lz.px(n):.1f}" y1="{lz.py(lz.y0):.1f}" x2="{lz.px(n):.1f}" y2="{lz.py(lz.y1):.1f}" stroke="{TINTA}" stroke-width="1" stroke-dasharray="3 4"/>')
    bloques.append(figura("Serie, ajuste y pronóstico", lz.svg(f"Serie de {variable} con su ajuste y su pronóstico"),
                          ["Azul: datos observados. Gris punteado: lo que el modelo ajusta. Rojo: pronóstico. Los casos deben estar en orden de tiempo."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)
