"""Correlaciones y regresión lineal por mínimos cuadrados ordinarios."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson

from ..almacen import Dataset
from ..formato import etiqueta, p_valor, tabla, texto
from ..modelos import Salida

METODOS = {"pearson": stats.pearsonr, "spearman": stats.spearmanr, "kendall": stats.kendalltau}


def correlaciones(ds: Dataset, variables: list[str], metodo: str = "pearson") -> Salida:
    df = ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce")
    fn = METODOS.get(metodo, stats.pearsonr)
    cab = ["Variable", "Estadístico"] + [etiqueta(ds, v) for v in variables]
    filas = []
    for a in variables:
        r_fila, p_fila, n_fila = [], [], []
        for b in variables:
            sub = df[[a, b]].dropna()
            n = len(sub)
            if a == b:
                r_fila.append(1.0); p_fila.append(None); n_fila.append(n)
                continue
            if n < 3:
                r_fila.append(None); p_fila.append(None); n_fila.append(n)
                continue
            res = fn(sub[a], sub[b])
            r, p = (res[0], res[1]) if isinstance(res, tuple) else (res.statistic, res.pvalue)
            r_fila.append(r); p_fila.append(p_valor(p)); n_fila.append(n)
        filas.append([etiqueta(ds, a), "Coeficiente"] + r_fila)
        filas.append(["", "Sig. (bilateral)"] + p_fila)
        filas.append(["", "N"] + n_fila)
    nombre = {"pearson": "Correlación de Pearson", "spearman": "Rho de Spearman", "kendall": "Tau-b de Kendall"}[metodo]
    return Salida(titulo=nombre, procedimiento="correlaciones",
                  bloques=[tabla("Correlaciones", cab, filas, notas=["N por pares: cada coeficiente usa los casos válidos en sus dos variables."])])


def _escenarios(texto_pred: str, independientes: list[str]) -> list[dict[str, float]]:
    """«madurez = 50, empleados = 10», un escenario por línea. Deben venir todas las variables del modelo."""
    salida = []
    for i, linea in enumerate(str(texto_pred or "").splitlines(), 1):
        if not linea.strip():
            continue
        esc = {}
        for parte in linea.replace(";", ",").split(","):
            if not parte.strip():
                continue
            if "=" not in parte:
                raise ValueError(f"línea {i}: escriba variable = valor, separadas por comas («{parte.strip()}» no lleva signo igual)")
            nombre, valor = (x.strip() for x in parte.split("=", 1))
            if nombre not in independientes:
                raise ValueError(f"línea {i}: «{nombre}» no es una variable independiente del modelo ({', '.join(independientes)})")
            try:
                esc[nombre] = float(valor)
            except ValueError as e:
                raise ValueError(f"línea {i}: «{valor}» no es un número") from e
        faltan = [v for v in independientes if v not in esc]
        if faltan:
            raise ValueError(f"línea {i}: falta el valor de {', '.join(faltan)}")
        salida.append(esc)
    return salida


def regresion_lineal(ds: Dataset, dependiente: str, independientes: list[str], predecir: str = "") -> Salida:
    df = ds.perdidos_como_nan([dependiente] + independientes).apply(pd.to_numeric, errors="coerce").dropna()
    n = len(df)
    if n <= len(independientes) + 1:
        return Salida(titulo="Regresión lineal", procedimiento="regresion_lineal",
                      bloques=[texto("No hay casos suficientes para estimar el modelo.", "error")])
    X = sm.add_constant(df[independientes])
    y = df[dependiente]
    m = sm.OLS(y, X).fit()
    resumen = tabla("Resumen del modelo",
                    ["R", "R cuadrado", "R cuadrado corregida", "Error típ. de la estimación", "Durbin-Watson"],
                    [[math.sqrt(m.rsquared), m.rsquared, m.rsquared_adj, math.sqrt(m.mse_resid), durbin_watson(m.resid)]],
                    notas=[f"Variables predictoras: (Constante), {', '.join(independientes)}. Variable dependiente: {dependiente}. N = {n}."])
    anova = tabla("ANOVA", ["Fuente", "Suma de cuadrados", "gl", "Media cuadrática", "F", "Sig."],
                  [["Regresión", m.ess, m.df_model, m.ess / m.df_model, m.fvalue, p_valor(m.f_pvalue)],
                   ["Residual", m.ssr, m.df_resid, m.mse_resid, None, None],
                   ["Total", m.ess + m.ssr, m.df_model + m.df_resid, None, None, None]])
    ic = m.conf_int(0.05)
    sy = y.std(ddof=1)
    filas = []
    for i, nombre in enumerate(X.columns):
        beta = None if nombre == "const" else m.params[nombre] * df[nombre].std(ddof=1) / sy
        vif = None if nombre == "const" or len(independientes) < 2 else variance_inflation_factor(X.values, i)
        filas.append(["(Constante)" if nombre == "const" else etiqueta(ds, nombre),
                      m.params[nombre], m.bse[nombre], beta, m.tvalues[nombre], p_valor(m.pvalues[nombre]),
                      ic.loc[nombre, 0], ic.loc[nombre, 1], vif])
    coef = tabla("Coeficientes",
                 ["Modelo", "B", "Error típ.", "Beta", "t", "Sig.", "IC 95 % inferior", "IC 95 % superior", "FIV"], filas)
    from .medias_extra import diagnostico_residuos
    extra = []
    if str(predecir or "").strip():
        try:
            escenarios = _escenarios(predecir, independientes)
            nuevos = pd.DataFrame(escenarios)[independientes]
            pr = m.get_prediction(sm.add_constant(nuevos, has_constant="add")[X.columns]).summary_frame(alpha=0.05)
            fuera = [any(v < df[c].min() or v > df[c].max() for c, v in e.items()) for e in escenarios]
            extra.append(tabla("Predicciones", ["Escenario", "Valor pronosticado", "IC 95 % de la media: inferior", "IC 95 % de la media: superior",
                                                "Intervalo de predicción 95 %: inferior", "Intervalo de predicción 95 %: superior", "Fuera del rango de los datos"],
                               [[", ".join(f"{c} = {v:g}" for c, v in e.items()), pr["mean"].iloc[i], pr["mean_ci_lower"].iloc[i], pr["mean_ci_upper"].iloc[i],
                                 pr["obs_ci_lower"].iloc[i], pr["obs_ci_upper"].iloc[i], "Sí" if fuera[i] else "No"] for i, e in enumerate(escenarios)],
                               notas=["El intervalo de confianza de la media dice dónde está el PROMEDIO de todos los casos con esos valores; el intervalo de predicción, dónde caerá UN caso nuevo: por eso es más ancho.",
                                      "Un escenario fuera del rango de los datos es una extrapolación: el modelo no tiene evidencia de que la relación siga siendo la misma ahí."]))
        except ValueError as e:
            extra.append(texto(f"No se calcularon las predicciones: {e}.", "aviso"))
    return Salida(titulo="Regresión lineal", procedimiento="regresion_lineal", bloques=[resumen, anova, coef, *extra, *diagnostico_residuos(m, X.values)])
