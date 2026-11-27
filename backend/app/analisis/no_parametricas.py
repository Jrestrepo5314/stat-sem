"""Pruebas no paramétricas: U de Mann-Whitney y H de Kruskal-Wallis.

Son las alternativas a la prueba t y al ANOVA cuando la variable no es normal o es ordinal:
comparan rangos, no medias. La significación es la asintótica con corrección por empates, que
es la que da SPSS; con corrección de continuidad se obtiene la de R (wilcox.test), y se informa
en una nota para que el estudiante no se extrañe si las compara.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from ..almacen import Dataset
from ..formato import etiqueta, etiqueta_valor, p_valor, tabla, texto
from ..modelos import Salida


def _num(df: pd.DataFrame, v: str) -> pd.Series:
    return pd.to_numeric(df[v], errors="coerce")


def mann_whitney(ds: Dataset, variables: list[str], grupo: str, grupo1, grupo2) -> Salida:
    df = ds.perdidos_como_nan(variables + [grupo])
    g = df[grupo]
    # los grupos llegan como texto desde la interfaz; se comparan con el tipo de la columna
    if pd.api.types.is_numeric_dtype(g):
        grupo1, grupo2 = float(grupo1), float(grupo2)
    rangos, prueba, notas = [], [], []
    for v in variables:
        a = _num(df, v)[g == grupo1].dropna()
        b = _num(df, v)[g == grupo2].dropna()
        n1, n2 = len(a), len(b)
        if n1 < 1 or n2 < 1:
            prueba.append([etiqueta(ds, v)] + [None] * 6)
            continue
        r = stats.rankdata(pd.concat([a, b]).values)
        r1, r2 = r[:n1].sum(), r[n1:].sum()
        u1 = r1 - n1 * (n1 + 1) / 2          # veces que un valor del grupo 1 supera a uno del grupo 2
        u2 = n1 * n2 - u1
        n = n1 + n2
        # varianza de U con corrección por empates
        cuentas = pd.Series(r).value_counts().values
        emp = sum(t ** 3 - t for t in cuentas)
        var = n1 * n2 / 12 * ((n + 1) - emp / (n * (n - 1))) if n > 1 else 0.0
        if var <= 0:
            prueba.append([etiqueta(ds, v), u1, min(u1, u2), None, None, None, None])
            continue
        z = (u1 - n1 * n2 / 2) / math.sqrt(var)
        p = 2 * stats.norm.sf(abs(z))
        zc = (abs(u1 - n1 * n2 / 2) - 0.5) / math.sqrt(var)
        pc = 2 * stats.norm.sf(zc)
        biserial = (u1 - u2) / (n1 * n2)
        for nombre, s, suma, u in ((grupo1, a, r1, u1), (grupo2, b, r2, u2)):
            rangos.append([etiqueta(ds, v), etiqueta_valor(ds, grupo, nombre), len(s), suma / len(s), suma, s.median(), u])
        prueba.append([etiqueta(ds, v), u1, min(u1, u2), z, p_valor(p), biserial, abs(z) / math.sqrt(n)])
        notas.append(f"{etiqueta(ds, v)}: con corrección de continuidad (la que aplica R por defecto), Sig. = {pc:.3f}.")
    return Salida(titulo="U de Mann-Whitney", procedimiento="mann_whitney", bloques=[
        tabla("Rangos", ["Variable", etiqueta(ds, grupo), "N", "Rango promedio", "Suma de rangos", "Mediana", "U del grupo"], rangos),
        tabla("Estadísticos de contraste",
              ["Variable", "U de Mann-Whitney (grupo 1)", "U menor", "Z", "Sig. asintótica (bilateral)",
               "Correlación biserial de rangos", "r = |Z| / √N"], prueba,
              notas=["La U del grupo 1 cuenta las veces que un caso del grupo 1 supera a uno del grupo 2; SPSS informa la U menor. Las dos dan la misma Z y la misma significación.",
                     "Correlación biserial de rangos = (U₁ − U₂) / (n₁·n₂): va de −1 a 1; positiva si el grupo 1 tiende a valores más altos.",
                     "Significación asintótica con corrección por empates, sin corrección de continuidad (como SPSS).", *notas]),
    ])


def kruskal_wallis(ds: Dataset, dependientes: list[str], factor: str) -> Salida:
    df = ds.perdidos_como_nan(dependientes + [factor])
    bloques = []
    for v in dependientes:
        sub = pd.DataFrame({"y": _num(df, v), "g": df[factor]}).dropna()
        grupos = {g: s["y"] for g, s in sub.groupby("g", sort=True)}
        if len(grupos) < 2:
            bloques.append(texto(f"{etiqueta(ds, v)}: el factor necesita al menos dos grupos con datos.", "aviso"))
            continue
        sub = sub.assign(r=stats.rankdata(sub["y"].values))
        filas = [[etiqueta_valor(ds, factor, g), len(s), s["r"].mean(), s["y"].median()] for g, s in sub.groupby("g", sort=True)]
        filas.append(["Total", len(sub), None, sub["y"].median()])
        bloques.append(tabla(f"Rangos · {etiqueta(ds, v)}", ["Grupo", "N", "Rango promedio", "Mediana"], filas))
        try:
            h, p = stats.kruskal(*grupos.values())
        except ValueError:
            bloques.append(texto(f"{etiqueta(ds, v)}: todos los valores son iguales; no hay nada que comparar.", "aviso"))
            continue
        k, n = len(grupos), len(sub)
        bloques.append(tabla(f"Estadísticos de contraste · {etiqueta(ds, v)}",
                             ["H de Kruskal-Wallis", "gl", "Sig. asintótica", "Épsilon cuadrado"],
                             [[h, k - 1, p_valor(p), h / (n - 1) if n > 1 else None]],
                             notas=["H con corrección por empates; se compara con una chi-cuadrado con k − 1 grados de libertad.",
                                    "Épsilon cuadrado = H / (N − 1): proporción de la variación de los rangos que explica el factor."]))
    return Salida(titulo="H de Kruskal-Wallis", procedimiento="kruskal_wallis", bloques=bloques)


def wilcoxon(ds: Dataset, pares: list[list[str]]) -> Salida:
    """Prueba de los rangos con signo de Wilcoxon: la alternativa a la prueba T para muestras relacionadas."""
    cols = sorted({c for par in pares for c in par})
    df = ds.perdidos_como_nan(cols)
    rangos, prueba = [], []
    for i, (a_n, b_n) in enumerate(pares, 1):
        sub = df[[a_n, b_n]].apply(pd.to_numeric, errors="coerce").dropna()
        d = sub[b_n] - sub[a_n]                      # como SPSS: segunda variable menos la primera
        nz = d[d != 0]
        n = len(nz)
        par = f"{b_n} - {a_n}"
        if n < 1:
            prueba.append([f"Par {i}", par] + [None] * 5)
            continue
        r = stats.rankdata(nz.abs())
        pos, neg = r[nz.values > 0], r[nz.values < 0]
        for nombre, x in (("Rangos negativos", neg), ("Rangos positivos", pos)):
            rangos.append([f"Par {i}", par, nombre, len(x), x.mean() if len(x) else None, x.sum()])
        rangos.append([f"Par {i}", par, "Empates", int((d == 0).sum()), None, None])
        rangos.append([f"Par {i}", par, "Total", len(d), None, None])
        w_pos, w_neg = float(pos.sum()), float(neg.sum())
        media = n * (n + 1) / 4
        _, cuentas = np.unique(r, return_counts=True)
        var = n * (n + 1) * (2 * n + 1) / 24 - (cuentas ** 3 - cuentas).sum() / 48
        z = (min(w_pos, w_neg) - media) / math.sqrt(var) if var > 0 else float("nan")
        p = 2 * stats.norm.sf(abs(z)) if not math.isnan(z) else float("nan")
        rb = (w_pos - w_neg) / (w_pos + w_neg) if (w_pos + w_neg) > 0 else float("nan")
        prueba.append([f"Par {i}", par, min(w_pos, w_neg), z, p_valor(p), rb,
                       "Muy pequeño" if abs(rb) < 0.1 else "Pequeño" if abs(rb) < 0.3 else "Mediano" if abs(rb) < 0.5 else "Grande"])
    return Salida(titulo="Prueba de los rangos con signo de Wilcoxon", procedimiento="wilcoxon", bloques=[
        tabla("Rangos", ["Par", "Diferencia", "", "N", "Rango promedio", "Suma de rangos"], rangos,
              notas=["Rangos positivos: la segunda variable es mayor que la primera. Las diferencias iguales a cero (empates) no entran en la prueba."]),
        tabla("Estadísticos de contraste", ["Par", "Diferencia", "W (suma menor de rangos)", "Z", "Sig. asintótica (bilateral)",
                                             "Correlación biserial de rangos", "Magnitud"], prueba,
              notas=["Z con corrección por empates y sin corrección de continuidad, como SPSS.",
                     "Correlación biserial de rangos = (suma de rangos positivos − negativos) / suma total: 0.1 pequeño, 0.3 mediano, 0.5 grande."]),
    ])
