"""ANOVA de medidas repetidas (un factor intra-sujetos) y regresión ordinal, como en los menús de SPSS
«Modelo lineal general → Medidas repetidas» y «Regresión → Ordinal»."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from ..almacen import Dataset
from ..formato import etiqueta, etiqueta_valor, p_valor, tabla, texto
from ..modelos import Salida
from .graficos import AZUL, TINTA, _Lienzo, figura


def _error(titulo: str, proc: str, mensaje: str) -> Salida:
    return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(mensaje, "error")])


def _contrastes(k: int) -> np.ndarray:
    """Contrastes ortonormales (Helmert): k − 1 filas que suman cero y son perpendiculares entre sí."""
    C = np.zeros((k - 1, k))
    for i in range(k - 1):
        C[i, : i + 1] = 1.0
        C[i, i + 1] = -(i + 1.0)
        C[i] /= np.linalg.norm(C[i])
    return C


def esfericidad(X: np.ndarray) -> dict:
    """W de Mauchly y las épsilon de Greenhouse-Geisser y Huynh-Feldt, a partir de la covarianza de los contrastes."""
    n, k = X.shape
    C = _contrastes(k)
    S = C @ np.cov(X, rowvar=False) @ C.T
    S = np.atleast_2d(S)
    traza = float(np.trace(S))
    gg = traza ** 2 / ((k - 1) * float((S ** 2).sum())) if traza > 0 else 1.0
    gg = min(1.0, max(1.0 / (k - 1), gg))
    hf = (n * (k - 1) * gg - 2) / ((k - 1) * (n - 1 - (k - 1) * gg)) if (n - 1 - (k - 1) * gg) > 0 else 1.0
    hf = min(1.0, max(gg, hf))
    if k < 3:
        return {"w": 1.0, "chi": None, "gl": 0, "p": None, "gg": 1.0, "hf": 1.0}
    w = float(np.linalg.det(S) / (traza / (k - 1)) ** (k - 1))
    w = min(1.0, max(w, 1e-300))
    d = k - 1
    chi = -(n - 1 - (2 * d * d + d + 2) / (6 * d)) * math.log(w)
    gl = k * (k - 1) // 2 - 1
    return {"w": w, "chi": chi, "gl": gl, "p": float(stats.chi2.sf(chi, gl)), "gg": gg, "hf": hf}


def anova_medidas_repetidas(ds: Dataset, variables: list[str], post_hoc: bool = True) -> Salida:
    titulo, proc = "ANOVA de medidas repetidas", "anova_medidas_repetidas"
    if len(variables) < 2:
        return _error(titulo, proc, "Pase dos o más mediciones de los mismos casos (por ejemplo, antes, durante y después).")
    df = ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce").dropna()
    n, k = df.shape
    if n < 3 or n <= k - 1:
        return _error(titulo, proc, "No hay casos suficientes con todas las mediciones completas.")
    X = df.values.astype(float)
    gm = X.mean()
    sc_cond = n * float(((X.mean(axis=0) - gm) ** 2).sum())
    sc_suj = k * float(((X.mean(axis=1) - gm) ** 2).sum())
    sc_err = float(((X - gm) ** 2).sum()) - sc_cond - sc_suj
    gl1, gl2 = k - 1, (k - 1) * (n - 1)
    if sc_err <= 0:
        return _error(titulo, proc, "Las mediciones cambian exactamente igual en todos los casos: no hay variación de error para calcular la prueba.")
    f = (sc_cond / gl1) / (sc_err / gl2)
    e = esfericidad(X)
    bloques = [tabla("Estadísticos descriptivos", ["Medición", "N", "Media", "Desv. típica", "Error típ."],
                     [[etiqueta(ds, v), n, df[v].mean(), df[v].std(ddof=1), df[v].std(ddof=1) / math.sqrt(n)] for v in variables])]
    if k >= 3:
        bloques.append(tabla("Prueba de esfericidad de Mauchly", ["W de Mauchly", "Chi-cuadrado aprox.", "gl", "Sig.", "Épsilon de Greenhouse-Geisser", "Épsilon de Huynh-Feldt"],
                             [[e["w"], e["chi"], e["gl"], p_valor(e["p"]), e["gg"], e["hf"]]],
                             notas=["Con Sig. menor que 0.05 no se cumple la esfericidad: lea la fila de Greenhouse-Geisser en la tabla siguiente.",
                                    "La esfericidad pide que las diferencias entre cada par de mediciones tengan una varianza parecida."]))
    eta = sc_cond / (sc_cond + sc_err)
    filas = []
    for nombre, eps in (("Esfericidad asumida", 1.0), ("Greenhouse-Geisser", e["gg"]), ("Huynh-Feldt", e["hf"])):
        filas.append([nombre, sc_cond, gl1 * eps, sc_cond / (gl1 * eps), f, p_valor(float(stats.f.sf(f, gl1 * eps, gl2 * eps))), eta])
        if k < 3:
            break
    filas.append(["Error (esfericidad asumida)", sc_err, gl2, sc_err / gl2, None, None, None])
    viola = k >= 3 and e["p"] is not None and e["p"] < 0.05
    bloques.append(tabla("Pruebas de efectos intra-sujetos", ["Fuente", "Suma de cuadrados", "gl", "Media cuadrática", "F", "Sig.", "Eta cuadrado parcial"], filas,
                         notas=[("No se cumple la esfericidad: use la fila de Greenhouse-Geisser." if viola else "Se puede leer la fila de esfericidad asumida."),
                                f"N = {n} casos con todas las mediciones. Eta cuadrado parcial: 0.01 pequeño, 0.06 mediano, 0.14 grande."]))
    if post_hoc and k >= 3:
        m = k * (k - 1) // 2
        pares = []
        for i in range(k):
            for j in range(i + 1, k):
                d = X[:, i] - X[:, j]
                se = d.std(ddof=1) / math.sqrt(n)
                t = d.mean() / se if se > 0 else float("nan")
                p = min(1.0, 2 * float(stats.t.sf(abs(t), n - 1)) * m) if se > 0 else float("nan")
                tc = stats.t.ppf(1 - 0.05 / (2 * m), n - 1)
                pares.append([variables[i], variables[j], d.mean(), se, p_valor(p), d.mean() - tc * se, d.mean() + tc * se, "Sí" if p < 0.05 else "No"])
        bloques.append(tabla("Comparaciones por pares (Bonferroni)", ["Medición (I)", "Medición (J)", "Diferencia de medias (I-J)", "Error típ.", "Sig.",
                                                                       "IC 95 % inferior", "IC 95 % superior", "Diferencia significativa"], pares,
                             notas=[f"Pruebas t de muestras relacionadas; la significación se multiplica por las {m} comparaciones."]))
    # perfil de medias con su intervalo de confianza
    medias = X.mean(axis=0)
    ee = X.std(axis=0, ddof=1) / math.sqrt(n)
    tc = stats.t.ppf(0.975, n - 1)
    lo, hi = float((medias - tc * ee).min()), float((medias + tc * ee).max())
    margen = (hi - lo) * 0.1 or 1
    lz = _Lienzo(0.5, k + 0.5, lo - margen, hi + margen, "Medición", "Media", [v for v in variables])
    lz.p.append(f'<polyline points="{" ".join(f"{lz.px(i + 1):.1f},{lz.py(m_):.1f}" for i, m_ in enumerate(medias))}" fill="none" stroke="{AZUL}" stroke-width="2"/>')
    for i, (m_, s_) in enumerate(zip(medias, ee), 1):
        lz.p.append(f'<line x1="{lz.px(i):.1f}" y1="{lz.py(m_ - tc * s_):.1f}" x2="{lz.px(i):.1f}" y2="{lz.py(m_ + tc * s_):.1f}" stroke="{TINTA}" stroke-width="1.4"/>')
        for y in (m_ - tc * s_, m_ + tc * s_):
            lz.p.append(f'<line x1="{lz.px(i) - 7:.1f}" y1="{lz.py(y):.1f}" x2="{lz.px(i) + 7:.1f}" y2="{lz.py(y):.1f}" stroke="{TINTA}" stroke-width="1.4"/>')
        lz.p.append(f'<circle cx="{lz.px(i):.1f}" cy="{lz.py(m_):.1f}" r="4.5" fill="{AZUL}"/>')
    bloques.append(figura("Perfil de las medias", lz.svg("Media de cada medición con su intervalo de confianza del 95 %"),
                          ["Las barras son el intervalo de confianza del 95 % de cada media."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


def regresion_ordinal(ds: Dataset, dependiente: str, independientes: list[str]) -> Salida:
    """Regresión logística ordinal (momios proporcionales): para una variable de respuesta con categorías ordenadas."""
    from statsmodels.miscmodels.ordinal_model import OrderedModel
    titulo, proc = "Regresión ordinal", "regresion_ordinal"
    df = ds.perdidos_como_nan([dependiente] + independientes).apply(pd.to_numeric, errors="coerce").dropna()
    niveles = sorted(df[dependiente].unique())
    k, n = len(niveles), len(df)
    if k < 3:
        return _error(titulo, proc, f"La variable dependiente tiene {k} categorías: para dos use la regresión logística binaria; la ordinal necesita tres o más categorías ordenadas.")
    if k > 12:
        return _error(titulo, proc, f"La variable dependiente tiene {k} valores distintos: parece numérica continua. Use la regresión lineal o agrúpela con «Recodificar».")
    if n <= len(independientes) + k:
        return _error(titulo, proc, "No hay casos suficientes para estimar el modelo.")
    y = pd.Categorical(df[dependiente], categories=niveles, ordered=True)
    try:
        m = OrderedModel(y, df[independientes].astype(float), distr="logit").fit(method="bfgs", disp=0, maxiter=500)
    except Exception as e:  # noqa: BLE001 - separación o falta de convergencia
        return _error(titulo, proc, f"El modelo no se pudo estimar ({e}). Suele ocurrir con categorías casi vacías o variables que separan por completo los grupos.")
    cuentas = pd.Series(y).value_counts().reindex(niveles)
    ll0 = float((cuentas * np.log(cuentas / n)).sum())           # modelo con solo los umbrales: reproduce las proporciones observadas
    ll = float(m.llf)
    chi = 2 * (ll - ll0)
    q = len(independientes)
    cox = 1 - math.exp(2 * (ll0 - ll) / n)
    nagel = cox / (1 - math.exp(2 * ll0 / n))
    bloques = [
        tabla("Resumen del procesamiento de los casos", ["Categoría de " + dependiente, "N", "%"],
              [[etiqueta_valor(ds, dependiente, c), int(cuentas[c]), 100 * cuentas[c] / n] for c in niveles] + [["Total", n, 100]], dec=1),
        tabla("Información sobre el ajuste del modelo", ["Modelo", "-2 log de la verosimilitud", "Chi-cuadrado", "gl", "Sig."],
              [["Solo los umbrales", -2 * ll0, None, None, None], ["Final", -2 * ll, chi, q, p_valor(float(stats.chi2.sf(chi, q)))]],
              notas=["Con Sig. menor que 0.05, las variables independientes mejoran el modelo frente a no usar ninguna."]),
        tabla("Pseudo R cuadrado", ["Cox y Snell", "Nagelkerke", "McFadden"], [[cox, nagel, 1 - ll / ll0]]),
    ]
    ic = m.conf_int(0.05)
    filas = []
    for nombre in independientes:
        b, se = float(m.params[nombre]), float(m.bse[nombre])
        wald = (b / se) ** 2 if se > 0 else float("nan")
        filas.append([etiqueta(ds, nombre), b, se, wald, 1, p_valor(float(stats.chi2.sf(wald, 1))), math.exp(b), math.exp(ic.loc[nombre, 0]), math.exp(ic.loc[nombre, 1])])
    bloques.append(tabla("Estimaciones de los parámetros", ["Variable", "B", "Error típ.", "Wald", "gl", "Sig.", "Exp(B)", "IC 95 % inferior de Exp(B)", "IC 95 % superior de Exp(B)"], filas,
                         notas=["Exp(B) es la razón de momios: por cada unidad más de la variable, los momios de estar en una categoría MÁS ALTA se multiplican por ese valor.",
                                "El modelo supone momios proporcionales: el efecto de cada variable es el mismo en todos los cortes entre categorías."]))
    # los umbrales: statsmodels guarda el primero tal cual y los demás como incrementos en logaritmo
    cortes = m.model.transform_threshold_params(m.params.values[q:])[1:-1]
    bloques.append(tabla("Umbrales", ["Corte", "Estimación"],
                         [[f"{etiqueta_valor(ds, dependiente, niveles[i])} | {etiqueta_valor(ds, dependiente, niveles[i + 1])}", float(c)] for i, c in enumerate(cortes)],
                         notas=["Cada umbral es el punto, en la escala del modelo, que separa una categoría de la siguiente."]))
    pred = np.asarray(m.predict()).argmax(axis=1)
    obs = pd.Series(y).cat.codes.values
    bloques.append(tabla("Clasificación", ["Casos bien clasificados", "N", "Porcentaje correcto"], [[int((pred == obs).sum()), n, 100 * float((pred == obs).mean())]], dec=1,
                         notas=[f"Como referencia, asignar a todos la categoría más frecuente acierta el {100 * cuentas.max() / n:.1f} %."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)
