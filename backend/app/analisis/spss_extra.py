"""Procedimientos habituales de SPSS que faltaban: medias por grupos, correlaciones parciales, regresión logística
binaria, análisis de fiabilidad, más pruebas no paramétricas y los gráficos de dispersión y de barras."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from ..almacen import Dataset
from ..formato import etiqueta, etiqueta_valor, p_valor, tabla, texto
from ..modelos import Salida
from .graficos import AZUL, ROJO, TINTA, _Lienzo, _n, figura


def _num(df: pd.DataFrame, v: str) -> pd.Series:
    return pd.to_numeric(df[v], errors="coerce")


def _error(titulo: str, proc: str, mensaje: str) -> Salida:
    return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(mensaje, "error")])


# ---------------------------------------------------------------- Comparar medias → Medias
def medias_por_grupo(ds: Dataset, dependientes: list[str], factor: str) -> Salida:
    """El procedimiento «Medias» de SPSS: resumen de cada variable por grupo, con ANOVA y eta cuadrado."""
    df = ds.perdidos_como_nan(dependientes + [factor])
    bloques = []
    for v in dependientes:
        sub = pd.DataFrame({"y": _num(df, v), "g": df[factor]}).dropna()
        if sub.empty:
            bloques.append(texto(f"{etiqueta(ds, v)}: no hay casos válidos.", "aviso"))
            continue
        filas = [[etiqueta_valor(ds, factor, g), len(s), s.mean(), s.median(), s.std(ddof=1) if len(s) > 1 else None, s.min(), s.max()]
                 for g, s in sub.groupby("g", sort=True)["y"]]
        y = sub["y"]
        filas.append(["Total", len(y), y.mean(), y.median(), y.std(ddof=1), y.min(), y.max()])
        bloques.append(tabla(f"Informe · {etiqueta(ds, v)}", [etiqueta(ds, factor), "N", "Media", "Mediana", "Desv. típica", "Mínimo", "Máximo"], filas))
        grupos = [s.values for _, s in sub.groupby("g")["y"] if len(s) > 0]
        if len(grupos) >= 2 and len(y) > len(grupos):
            f, p = stats.f_oneway(*grupos)
            sce = sum(len(g) * (g.mean() - y.mean()) ** 2 for g in grupos)
            sct = float(((y - y.mean()) ** 2).sum())
            eta2 = sce / sct if sct > 0 else float("nan")
            bloques.append(tabla(f"Medidas de asociación · {etiqueta(ds, v)}", ["F", "Sig.", "Eta", "Eta cuadrado"],
                                 [[f, p_valor(p), math.sqrt(eta2) if eta2 >= 0 else None, eta2]],
                                 notas=["Eta cuadrado: proporción de la variación de la variable que se explica por el grupo (0.01 pequeño, 0.06 mediano, 0.14 grande)."]))
    return Salida(titulo="Medias por grupos", procedimiento="medias_por_grupo", bloques=bloques)


# ---------------------------------------------------------------- Correlaciones parciales
def correlaciones_parciales(ds: Dataset, variables: list[str], controles: list[str]) -> Salida:
    titulo, proc = "Correlaciones parciales", "correlaciones_parciales"
    if len(variables) < 2 or not controles:
        return _error(titulo, proc, "Pase al menos dos variables y una variable de control.")
    if set(variables) & set(controles):
        return _error(titulo, proc, "Una variable no puede estar a la vez en las dos listas.")
    df = ds.perdidos_como_nan(variables + controles).apply(pd.to_numeric, errors="coerce").dropna()
    n, k = len(df), len(controles)
    gl = n - 2 - k
    if gl < 1:
        return _error(titulo, proc, "No hay casos suficientes para controlar esas variables.")
    Z = sm.add_constant(df[controles])
    res = pd.DataFrame({v: sm.OLS(df[v], Z).fit().resid for v in variables})
    cab = ["Variable", "Estadístico"] + [etiqueta(ds, v) for v in variables]
    filas = []
    for a in variables:
        rs, ps, r0 = [], [], []
        for b in variables:
            if a == b:
                rs.append(1.0); ps.append(None); r0.append(1.0)
                continue
            r = float(np.corrcoef(res[a], res[b])[0, 1])
            t = r * math.sqrt(gl / max(1 - r * r, 1e-12))
            rs.append(r); ps.append(p_valor(2 * stats.t.sf(abs(t), gl))); r0.append(float(np.corrcoef(df[a], df[b])[0, 1]))
        filas += [[etiqueta(ds, a), "Correlación parcial"] + rs, ["", "Sig. (bilateral)"] + ps, ["", "Correlación de orden cero"] + r0]
    return Salida(titulo=titulo, procedimiento=proc, bloques=[tabla(
        "Correlaciones parciales", cab, filas,
        notas=[f"Variables de control: {', '.join(etiqueta(ds, c) for c in controles)}. N = {n}; gl = {gl}.",
               "La correlación parcial es la relación entre dos variables después de quitarles lo que comparten con las de control. "
               "Compárela con la de orden cero: si baja mucho, la relación se debía a la variable de control."])])


# ---------------------------------------------------------------- Regresión logística binaria
def regresion_logistica(ds: Dataset, dependiente: str, independientes: list[str]) -> Salida:
    titulo, proc = "Regresión logística binaria", "regresion_logistica"
    df = ds.perdidos_como_nan([dependiente] + independientes)
    X = df[independientes].apply(pd.to_numeric, errors="coerce")
    datos = pd.concat([df[dependiente], X], axis=1).dropna()
    valores = sorted(datos[dependiente].unique(), key=lambda x: (str(type(x)), x))
    if len(valores) != 2:
        return _error(titulo, proc, f"La variable dependiente debe tener exactamente dos valores; {dependiente} tiene {len(valores)}.")
    y = (datos[dependiente] == valores[1]).astype(int)
    Xc = sm.add_constant(datos[independientes].astype(float))
    n = len(datos)
    if n <= len(independientes) + 2:
        return _error(titulo, proc, "No hay casos suficientes para estimar el modelo.")
    try:
        m = sm.Logit(y, Xc).fit(disp=0, maxiter=200)
    except Exception as e:  # separación perfecta, matriz singular…
        return _error(titulo, proc, f"El modelo no se pudo estimar ({e}). Suele ocurrir cuando una variable separa por completo los dos grupos o hay variables repetidas.")
    ll, ll0 = float(m.llf), float(m.llnull)
    cox = 1 - math.exp(2 * (ll0 - ll) / n)
    nagel = cox / (1 - math.exp(2 * ll0 / n))
    chi = 2 * (ll - ll0)
    k = len(independientes)
    bloques = [
        tabla("Codificación de la variable dependiente", ["Valor original", "Valor interno", "Casos"],
              [[etiqueta_valor(ds, dependiente, valores[0]), 0, int((y == 0).sum())], [etiqueta_valor(ds, dependiente, valores[1]), 1, int((y == 1).sum())]],
              notas=[f"El modelo estima la probabilidad de «{etiqueta_valor(ds, dependiente, valores[1])}» (el valor mayor, codificado 1). "
                     f"La categoría de referencia es «{etiqueta_valor(ds, dependiente, valores[0])}»: los B y los Exp(B) se leen frente a ella. "
                     f"Para modelar la otra categoría, recodifique la variable para invertir los valores; los B cambian de signo. N = {n}."]),
        tabla("Pruebas ómnibus del modelo", ["Chi-cuadrado", "gl", "Sig."], [[chi, k, p_valor(float(stats.chi2.sf(chi, k)))]]),
        tabla("Resumen del modelo", ["-2 log de la verosimilitud", "R cuadrado de Cox y Snell", "R cuadrado de Nagelkerke", "R cuadrado de McFadden"],
              [[-2 * ll, cox, nagel, 1 - ll / ll0]]),
    ]
    pred = (m.predict(Xc) >= 0.5).astype(int)
    c00, c01 = int(((y == 0) & (pred == 0)).sum()), int(((y == 0) & (pred == 1)).sum())
    c10, c11 = int(((y == 1) & (pred == 0)).sum()), int(((y == 1) & (pred == 1)).sum())
    pct = lambda a, b: 100 * a / b if b else None  # noqa: E731
    bloques.append(tabla("Tabla de clasificación (punto de corte 0.5)", ["Observado", "Pronosticado 0", "Pronosticado 1", "Porcentaje correcto"],
                         [[etiqueta_valor(ds, dependiente, valores[0]), c00, c01, pct(c00, c00 + c01)],
                          [etiqueta_valor(ds, dependiente, valores[1]), c10, c11, pct(c11, c10 + c11)],
                          ["Porcentaje global", None, None, pct(c00 + c11, n)]], dec=1))
    ic = m.conf_int(0.05)
    filas = []
    for nombre in Xc.columns:
        b, se = float(m.params[nombre]), float(m.bse[nombre])
        wald = (b / se) ** 2 if se > 0 else float("nan")
        filas.append(["(Constante)" if nombre == "const" else etiqueta(ds, nombre), b, se, wald, 1, p_valor(float(stats.chi2.sf(wald, 1))),
                      math.exp(b), None if nombre == "const" else math.exp(ic.loc[nombre, 0]), None if nombre == "const" else math.exp(ic.loc[nombre, 1])])
    notas_ec = ["Exp(B) es la razón de momios (odds ratio): por cada unidad más de la variable, los momios del resultado se multiplican por ese valor. "
                "Mayor que 1 aumenta la probabilidad; menor que 1 la reduce; si el intervalo contiene 1, el efecto no es significativo."]
    categoricas = [v for v in independientes
                   if len(ds.variable(v).etiquetas_valores) > 2 and 2 < datos[v].nunique() <= 10]
    if categoricas:
        notas_ec.append("Atención: " + ", ".join(etiqueta(ds, v) for v in categoricas)
                        + (" tiene" if len(categoricas) == 1 else " tienen") + " etiquetas de valor y más de dos categorías, pero entra como numérica "
                        "(un solo B para toda la escala). Si las categorías no tienen orden, cree variables ficticias (0/1) con Transformar → Recodificar "
                        "y deje una categoría fuera como referencia.")
    bloques.append(tabla("Variables en la ecuación", ["Variable", "B", "Error típ.", "Wald", "gl", "Sig.", "Exp(B)", "IC 95 % inferior de Exp(B)", "IC 95 % superior de Exp(B)"], filas,
                         notas=notas_ec))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- Escala → Análisis de fiabilidad
def _alfa(df: pd.DataFrame) -> float:
    k = df.shape[1]
    vt = df.sum(axis=1).var(ddof=1)
    return k / (k - 1) * (1 - df.var(ddof=1).sum() / vt) if k > 1 and vt > 0 else float("nan")


def fiabilidad(ds: Dataset, variables: list[str]) -> Salida:
    titulo, proc = "Análisis de fiabilidad", "fiabilidad"
    if len(variables) < 2:
        return _error(titulo, proc, "Pase al menos dos ítems de la escala.")
    df = ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce")
    completos = df.dropna()
    n, k = len(completos), len(variables)
    if n < 3:
        return _error(titulo, proc, "No hay casos suficientes con todos los ítems respondidos.")
    alfa = _alfa(completos)
    r = completos.corr().values
    r_media = (r.sum() - k) / (k * (k - 1))
    alfa_std = k * r_media / (1 + (k - 1) * r_media)
    lectura = "excelente" if alfa >= 0.9 else "buena" if alfa >= 0.8 else "aceptable" if alfa >= 0.7 else "cuestionable" if alfa >= 0.6 else "baja"
    bloques = [
        tabla("Resumen del procesamiento de los casos", ["", "N", "%"],
              [["Válidos", n, 100 * n / len(df) if len(df) else None], ["Excluidos (con algún ítem sin responder)", len(df) - n, 100 * (len(df) - n) / len(df) if len(df) else None], ["Total", len(df), 100]], dec=1),
        tabla("Estadísticos de fiabilidad", ["Alfa de Cronbach", "Alfa basada en los ítems tipificados", "N de ítems", "Correlación media entre ítems"],
              [[alfa, alfa_std, k, r_media]],
              notas=[f"Consistencia interna {lectura}. Referencia habitual: 0.70 o más es aceptable; por encima de 0.95 los ítems pueden estar repitiéndose."]),
    ]
    total = completos.sum(axis=1)
    filas, sospechosos = [], []
    for v in variables:
        resto = total - completos[v]
        rit = float(np.corrcoef(completos[v], resto)[0, 1]) if resto.std() > 0 and completos[v].std() > 0 else float("nan")
        sin = _alfa(completos.drop(columns=[v])) if k > 2 else float("nan")
        filas.append([etiqueta(ds, v), completos[v].mean(), completos[v].std(ddof=1), resto.mean(), resto.var(ddof=1), rit, sin])
        if not math.isnan(rit) and rit < 0:
            sospechosos.append(v)
    bloques.append(tabla("Estadísticos total-elemento", ["Ítem", "Media", "Desv. típica", "Media de la escala si se elimina", "Varianza de la escala si se elimina",
                                                         "Correlación ítem-total corregida", "Alfa si se elimina el ítem"], filas,
                         notas=["Un ítem con correlación ítem-total por debajo de 0.30 aporta poco a la escala. Si el alfa sube al eliminarlo, revise su redacción."]))
    if sospechosos:
        bloques.append(texto("Correlación ítem-total negativa en: " + ", ".join(sospechosos) + ". Suele indicar un ítem redactado en sentido contrario: invierta su puntuación antes de calcular la fiabilidad.", "aviso"))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- No paramétricas
def friedman(ds: Dataset, variables: list[str]) -> Salida:
    """Tres o más mediciones relacionadas: la alternativa no paramétrica al ANOVA de medidas repetidas."""
    titulo, proc = "Prueba de Friedman", "friedman"
    if len(variables) < 3:
        return _error(titulo, proc, "Friedman necesita tres o más mediciones de los mismos casos. Con dos, use Wilcoxon.")
    df = ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce").dropna()
    n, k = len(df), len(variables)
    if n < 2:
        return _error(titulo, proc, "No hay casos suficientes con todas las mediciones.")
    rangos = df.rank(axis=1).mean()
    chi, p = stats.friedmanchisquare(*[df[v] for v in variables])
    w = chi / (n * (k - 1))
    return Salida(titulo=titulo, procedimiento=proc, bloques=[
        tabla("Rangos", ["Variable", "Rango promedio"], [[etiqueta(ds, v), rangos[v]] for v in variables]),
        tabla("Estadísticos de contraste", ["N", "Chi-cuadrado", "gl", "Sig. asintótica", "W de Kendall"], [[n, chi, k - 1, p_valor(p), w]],
              notas=["Con Sig. menor que 0.05, al menos una medición difiere de las demás. W de Kendall va de 0 a 1: 0.1 efecto pequeño, 0.3 mediano, 0.5 grande."]),
    ])


def ks_una_muestra(ds: Dataset, variables: list[str]) -> Salida:
    """Kolmogorov-Smirnov frente a la normal, con la corrección de Lilliefors (la media y la desviación salen de la muestra)."""
    from statsmodels.stats.diagnostic import lilliefors
    df = ds.perdidos_como_nan(variables)
    filas = []
    for v in variables:
        s = _num(df, v).dropna()
        if len(s) < 5 or s.std(ddof=1) == 0:
            filas.append([etiqueta(ds, v), len(s), None, None, None, None, None])
            continue
        d, p = lilliefors(s, dist="norm", pvalmethod="table")
        w, pw = stats.shapiro(s) if len(s) <= 5000 else (float("nan"), float("nan"))
        filas.append([etiqueta(ds, v), len(s), s.mean(), s.std(ddof=1), d, p_valor(float(p)), p_valor(float(pw)) if pw == pw else None])
    return Salida(titulo="Kolmogorov-Smirnov para una muestra", procedimiento="ks_una_muestra", bloques=[
        tabla("Prueba de normalidad", ["Variable", "N", "Media", "Desv. típica", "D de Kolmogorov-Smirnov", "Sig. (Lilliefors)", "Sig. de Shapiro-Wilk"], filas,
              notas=["Con Sig. menor que 0.05 la variable no sigue una distribución normal.",
                     "La significación lleva la corrección de Lilliefors, que es la que corresponde cuando la media y la desviación se estiman con la propia muestra. "
                     "Shapiro-Wilk es más potente con muestras pequeñas."])])


def chi_bondad(ds: Dataset, variable: str) -> Salida:
    """Chi-cuadrado de bondad de ajuste: ¿todas las categorías son igual de frecuentes?"""
    titulo, proc = "Chi-cuadrado de bondad de ajuste", "chi_bondad"
    s = ds.perdidos_como_nan([variable])[variable].dropna()
    cuentas = s.value_counts().sort_index()
    k, n = len(cuentas), len(s)
    if k < 2:
        return _error(titulo, proc, "La variable necesita al menos dos categorías con casos.")
    esperado = n / k
    chi, p = stats.chisquare(cuentas.values)
    filas = [[etiqueta_valor(ds, variable, c), int(o), esperado, o - esperado] for c, o in cuentas.items()]
    filas.append(["Total", n, n, None])
    notas = ["Hipótesis nula: todas las categorías tienen la misma frecuencia esperada. Con Sig. menor que 0.05, las frecuencias difieren de ese reparto."]
    if esperado < 5:
        notas.append(f"La frecuencia esperada ({_n(esperado)}) es menor que 5: la aproximación de chi-cuadrado no es fiable; agrupe categorías.")
    return Salida(titulo=titulo, procedimiento=proc, bloques=[
        tabla(etiqueta(ds, variable), ["Categoría", "N observado", "N esperado", "Residual"], filas, dec=1),
        tabla("Estadísticos de contraste", ["Chi-cuadrado", "gl", "Sig. asintótica"], [[chi, k - 1, p_valor(p)]], notas=notas)])


def mcnemar(ds: Dataset, pares: list[list[str]]) -> Salida:
    """Dos mediciones dicotómicas de los mismos casos (antes y después): ¿cambió la proporción?"""
    cols = sorted({c for par in pares for c in par})
    df = ds.perdidos_como_nan(cols)
    bloques = []
    for a_n, b_n in pares:
        sub = df[[a_n, b_n]].dropna()
        valores = sorted(set(sub[a_n].unique()) | set(sub[b_n].unique()), key=str)
        if len(valores) != 2:
            bloques.append(texto(f"{a_n} y {b_n}: McNemar necesita dos variables con los mismos dos valores (tienen {len(valores)}).", "error"))
            continue
        v0, v1 = valores
        t = [[int(((sub[a_n] == x) & (sub[b_n] == y)).sum()) for y in (v0, v1)] for x in (v0, v1)]
        b, c = t[0][1], t[1][0]
        bloques.append(tabla(f"{etiqueta(ds, a_n)} y {etiqueta(ds, b_n)}", [f"{a_n} \\ {b_n}", etiqueta_valor(ds, b_n, v0), etiqueta_valor(ds, b_n, v1)],
                             [[etiqueta_valor(ds, a_n, v0), t[0][0], t[0][1]], [etiqueta_valor(ds, a_n, v1), t[1][0], t[1][1]]]))
        exacta = float(stats.binomtest(min(b, c), b + c, 0.5).pvalue) if b + c > 0 else 1.0
        chi = (abs(b - c) - 1) ** 2 / (b + c) if b + c > 0 else 0.0
        bloques.append(tabla(f"Estadísticos de contraste · {a_n} y {b_n}", ["N", "Casos que cambiaron", "Chi-cuadrado (con corrección de continuidad)", "Sig. asintótica", "Sig. exacta (binomial)"],
                             [[len(sub), b + c, chi, p_valor(float(stats.chi2.sf(chi, 1))), p_valor(exacta)]],
                             notas=["Solo cuentan los casos que cambiaron de una medición a la otra. Con menos de 25 cambios lea la significación exacta."]))
    return Salida(titulo="Prueba de McNemar", procedimiento="mcnemar", bloques=bloques)


# ---------------------------------------------------------------- Gráficos de dispersión y de barras
def dispersion(ds: Dataset, x: str, y: str) -> Salida:
    titulo, proc = "Diagrama de dispersión", "dispersion"
    df = ds.perdidos_como_nan([x, y]).apply(pd.to_numeric, errors="coerce").dropna()
    if len(df) < 3:
        return _error(titulo, proc, "Se necesitan al menos tres casos con las dos variables.")
    a, b = df[x].values.astype(float), df[y].values.astype(float)
    mx, my = (a.max() - a.min()) * 0.05 or 1, (b.max() - b.min()) * 0.05 or 1
    lz = _Lienzo(a.min() - mx, a.max() + mx, b.min() - my, b.max() + my, etiqueta(ds, x), etiqueta(ds, y))
    notas = [f"N = {len(df)}."]
    if a.std() > 0 and b.std() > 0:
        reg = stats.linregress(a, b)
        lz.p.append(f'<line x1="{lz.px(lz.x0):.1f}" y1="{lz.py(reg.intercept + reg.slope * lz.x0):.1f}" x2="{lz.px(lz.x1):.1f}" y2="{lz.py(reg.intercept + reg.slope * lz.x1):.1f}" stroke="{ROJO}" stroke-width="2"/>')
        notas.append(f"Recta de regresión: {y} = {_n(reg.intercept)} + {_n(reg.slope)} × {x}. r = {reg.rvalue:.3f}; R cuadrado = {reg.rvalue ** 2:.3f}; Sig. = {'<0.001' if reg.pvalue < 0.001 else f'{reg.pvalue:.3f}'}.")
    for u, w in zip(a, b):
        lz.p.append(f'<circle cx="{lz.px(u):.1f}" cy="{lz.py(w):.1f}" r="3.4" fill="{AZUL}" fill-opacity="0.7"/>')
    return Salida(titulo=titulo, procedimiento=proc, bloques=[figura(f"{etiqueta(ds, y)} según {etiqueta(ds, x)}", lz.svg(f"Dispersión de {y} según {x}"), notas)])


def barras(ds: Dataset, variable: str) -> Salida:
    titulo, proc = "Gráfico de barras", "barras"
    s = ds.perdidos_como_nan([variable])[variable].dropna()
    cuentas = s.value_counts().sort_index()
    if cuentas.empty:
        return _error(titulo, proc, "No hay casos válidos.")
    if len(cuentas) > 20:
        return _error(titulo, proc, f"{variable} tiene {len(cuentas)} valores distintos: el gráfico de barras es para variables categóricas. Para una numérica use el histograma.")
    nombres = [etiqueta_valor(ds, variable, c) for c in cuentas.index]
    lz = _Lienzo(0.4, len(cuentas) + 0.6, 0, cuentas.max() * 1.12, etiqueta(ds, variable), "Frecuencia", nombres)
    ancho = min((lz.px(2) - lz.px(1)) * 0.6 if len(cuentas) > 1 else 120, 120)
    for i, (c, o) in enumerate(cuentas.items(), 1):
        lz.p.append(f'<rect x="{lz.px(i) - ancho / 2:.1f}" y="{lz.py(o):.1f}" width="{ancho:.1f}" height="{lz.py(0) - lz.py(o):.1f}" fill="{AZUL}" rx="3"/>')
        lz.p.append(f'<text x="{lz.px(i):.1f}" y="{lz.py(o) - 5:.1f}" text-anchor="middle" font-size="11" fill="{TINTA}">{int(o)} ({100 * o / len(s):.1f} %)</text>')
    return Salida(titulo=titulo, procedimiento=proc, bloques=[figura(etiqueta(ds, variable), lz.svg(f"Barras de {variable}"), [f"N = {len(s)}."])])
