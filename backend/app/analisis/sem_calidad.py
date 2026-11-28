"""Calidad de la medición y efectos indirectos de un modelo SEM (capítulo 8 del libro, paso 6).

Para cada constructo: alfa de Cronbach (con los datos), confiabilidad compuesta y varianza media extraída (con las
cargas estandarizadas). Con dos o más constructos, el criterio de Fornell-Larcker. Para el modelo estructural, el R
cuadrado de cada variable explicada y los efectos indirectos y totales por producto de coeficientes.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from ..formato import p_valor, tabla, texto


def _f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def alfa_cronbach(df: pd.DataFrame) -> float:
    k = df.shape[1]
    if k < 2 or len(df) < 3:
        return float("nan")
    var_total = df.sum(axis=1).var(ddof=1)
    return k / (k - 1) * (1 - df.var(ddof=1).sum() / var_total) if var_total > 0 else float("nan")


def medicion(est: pd.DataFrame, latentes: set[str], df: pd.DataFrame) -> dict[str, dict]:
    """Indicadores, cargas estandarizadas, alfa, confiabilidad compuesta y AVE de cada constructo."""
    cargas = est[est["clase"] == "=~"]
    salida: dict[str, dict] = {}
    for lat in sorted(latentes):
        sub = cargas[cargas["rval"] == lat]
        if sub.empty:
            continue
        items = list(sub["lval"])
        lam = np.array([_f(x) for x in sub["Est. Std"]]) if "Est. Std" in sub.columns else np.array([])
        if len(lam) and not np.isnan(lam).any():
            num = lam.sum() ** 2
            cr = num / (num + (1 - lam ** 2).sum())
            ave = float((lam ** 2).mean())
        else:
            cr = ave = float("nan")
        presentes = [i for i in items if i in df.columns]
        completos = df[presentes].dropna() if presentes else pd.DataFrame()
        salida[lat] = {"items": items, "cargas": lam, "alfa": alfa_cronbach(completos) if len(presentes) == len(items) else float("nan"),
                       "cr": float(cr), "ave": ave}
    return salida


def _juicio(alfa: float, cr: float, ave: float, k: int) -> str:
    partes = []
    if not math.isnan(cr):
        partes.append("confiabilidad adecuada" if cr >= 0.7 else "confiabilidad baja (CR < 0.70)")
    elif not math.isnan(alfa):
        partes.append("confiabilidad adecuada" if alfa >= 0.7 else "confiabilidad baja (alfa < 0.70)")
    if not math.isnan(ave):
        partes.append("validez convergente adecuada" if ave >= 0.5 else "validez convergente débil (AVE < 0.50)")
    if k < 3:
        partes.append("menos de tres ítems")
    t = "; ".join(partes)
    return t[:1].upper() + t[1:]  # sin capitalize(): bajaría «AVE» y «CR» a minúscula


def _correlaciones_implicadas(est: pd.DataFrame, nombres: list[str]) -> pd.DataFrame | None:
    """Covarianza implicada de las latentes, Φ = (I − B)⁻¹ Ψ (I − B)⁻ᵀ, y de ahí sus correlaciones."""
    k = len(nombres)
    pos = {n: i for i, n in enumerate(nombres)}
    B, Psi = np.zeros((k, k)), np.zeros((k, k))
    for _, f in est.iterrows():
        a, b, v = f["lval"], f["rval"], _f(f["Estimate"])
        if a not in pos or b not in pos or math.isnan(v):
            continue
        if f["clase"] == "~":
            B[pos[a], pos[b]] = v
        elif f["clase"] == "~~":
            Psi[pos[a], pos[b]] = Psi[pos[b], pos[a]] = v
    if not np.all(np.diag(Psi) > 0):
        return None
    try:
        inv = np.linalg.inv(np.eye(k) - B)
    except np.linalg.LinAlgError:
        return None
    Phi = inv @ Psi @ inv.T
    d = np.sqrt(np.diag(Phi))
    if not np.all(d > 0):
        return None
    return pd.DataFrame(Phi / np.outer(d, d), index=nombres, columns=nombres)


def bloques_medicion(modelo, est: pd.DataFrame, latentes: set[str], df: pd.DataFrame) -> list:
    med = medicion(est, latentes, df)
    if not med:
        return []
    filas = [[lat, len(m["items"]), m["alfa"], m["cr"], m["ave"], math.sqrt(m["ave"]) if m["ave"] == m["ave"] and m["ave"] >= 0 else None,
              _juicio(m["alfa"], m["cr"], m["ave"], len(m["items"]))] for lat, m in med.items()]
    bloques = [tabla("Confiabilidad y validez convergente", ["Constructo", "Ítems", "Alfa de Cronbach", "Confiabilidad compuesta (CR)",
                                                              "Varianza media extraída (AVE)", "Raíz de la AVE", "Lectura"], filas,
                     notas=["Referencias habituales: alfa y CR ≥ 0.70; AVE ≥ 0.50; cargas estandarizadas ≥ 0.70 (aceptables desde 0.50).",
                            "El alfa se calcula con los datos; la CR y la AVE, con las cargas estandarizadas del modelo estimado."])]
    debiles = [(lat, i, c) for lat, m in med.items() for i, c in zip(m["items"], m["cargas"]) if not math.isnan(c) and abs(c) < 0.5]
    if debiles:
        bloques.append(texto("Cargas estandarizadas por debajo de 0.50: " + "; ".join(f"{i} en {lat} ({c:.2f})" for lat, i, c in debiles)
                             + ". Un ítem así casi no mide su constructo: revise su redacción o considere retirarlo.", "aviso"))
    nombres = list(med)
    if len(nombres) >= 2:
        R = _correlaciones_implicadas(est, nombres)
        if R is not None:
            cab = ["Constructo"] + nombres
            filas_fl, problemas = [], []
            for i, a in enumerate(nombres):
                fila = [a]
                for j, b in enumerate(nombres):
                    if j > i:
                        fila.append(None)
                    elif i == j:
                        fila.append(math.sqrt(med[a]["ave"]) if med[a]["ave"] == med[a]["ave"] else None)
                    else:
                        fila.append(float(R.loc[a, b]))
                        raices = [math.sqrt(med[x]["ave"]) for x in (a, b) if med[x]["ave"] == med[x]["ave"]]
                        if raices and abs(R.loc[a, b]) >= min(raices):
                            problemas.append(f"{a} y {b}")
                filas_fl.append(fila)
            bloques.append(tabla("Validez discriminante (criterio de Fornell-Larcker)", cab, filas_fl,
                                 notas=["En la diagonal, la raíz cuadrada de la AVE; debajo, las correlaciones entre constructos. "
                                        "Hay validez discriminante cuando cada valor de la diagonal supera las correlaciones de su fila y de su columna.",
                                        ("No se cumple entre: " + "; ".join(problemas) + ". Esos constructos se parecen demasiado: revise si miden cosas distintas."
                                         if problemas else "Se cumple para todos los pares de constructos.")]))
    return bloques


def bloques_estructura(modelo, est: pd.DataFrame) -> list:
    """R cuadrado de las variables explicadas y efectos indirectos y totales (producto de coeficientes, error típico por el método delta)."""
    reg = est[est["clase"] == "~"]
    if reg.empty:
        return []
    bloques = []
    # R cuadrado = 1 − varianza residual estandarizada
    var = est[(est["clase"] == "~~") & (est["lval"] == est["rval"])]
    filas = []
    for dep in dict.fromkeys(reg["lval"]):
        v = var[var["lval"] == dep]
        if not v.empty and "Est. Std" in v.columns and not math.isnan(_f(v.iloc[0]["Est. Std"])):
            r2 = 1 - _f(v.iloc[0]["Est. Std"])
            filas.append([dep, r2, "Débil" if r2 < 0.33 else "Moderado" if r2 < 0.67 else "Sustancial"])
    if filas:
        bloques.append(tabla("R cuadrado de las variables explicadas", ["Variable", "R cuadrado", "Lectura"], filas,
                             notas=["Proporción de la varianza que explican sus predictores. Orientación habitual: 0.19 débil, 0.33 moderado, 0.67 sustancial."]))
    # efectos indirectos x → m → y (un mediador) con el error típico de Sobel
    coef = {(f["rval"], f["lval"]): (_f(f["Estimate"]), _f(f.get("Std. Err")), _f(f.get("Est. Std"))) for _, f in reg.iterrows()}
    indirectos = []
    for (x, m), (a, sa, a_std) in coef.items():
        for (m2, y), (b, sb, b_std) in coef.items():
            if m2 != m or y == x:
                continue
            ind = a * b
            se = math.sqrt(a * a * sb * sb + b * b * sa * sa) if not (math.isnan(sa) or math.isnan(sb)) else float("nan")
            z = ind / se if se and not math.isnan(se) and se > 0 else float("nan")
            p = 2 * stats.norm.sf(abs(z)) if not math.isnan(z) else float("nan")
            directo = coef.get((x, y))
            total_std = a_std * b_std + (directo[2] if directo else 0)
            tipo = ("Mediación parcial" if directo and not math.isnan(p) and p < 0.05 else
                    "Efecto indirecto significativo; el modelo no incluye la ruta directa, así que no se puede afirmar mediación total: "
                    "añádala y compruebe que no es significativa" if not directo and not math.isnan(p) and p < 0.05 else
                    "Sin efecto indirecto significativo")
            indirectos.append([f"{x} → {m} → {y}", ind, a_std * b_std, se, z, p_valor(p),
                               directo[2] if directo else None, total_std, tipo])
    if indirectos:
        bloques.append(tabla("Efectos indirectos (mediación)", ["Ruta", "Efecto indirecto", "Indirecto estandarizado", "Error típ. (Sobel)", "z", "Sig.",
                                                                 "Directo estandarizado", "Total estandarizado", "Lectura"], indirectos,
                             notas=["Efecto indirecto = producto de los dos coeficientes de la ruta; error típico por el método delta (Sobel).",
                                    "Sobel supone que el producto es normal y es conservador en muestras pequeñas: para un informe final, confirme con remuestreo (bootstrap).",
                                    "Se listan las rutas con un solo mediador."]))
    return bloques
