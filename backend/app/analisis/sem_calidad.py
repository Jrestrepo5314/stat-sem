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
from .graficos import NOTA_PENDIENTES, figura, svg_pendientes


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
        if f["clase"] in ("~", "=~"):           # «=~» entre constructos: una dimensión que carga en su constructo de orden superior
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
    superiores = {lat: [i for i in m["items"] if i in med] for lat, m in med.items() if any(i in med for i in m["items"])}
    filas = [[lat, len(m["items"]), m["alfa"], m["cr"], m["ave"], math.sqrt(m["ave"]) if m["ave"] == m["ave"] and m["ave"] >= 0 else None,
              _juicio(m["alfa"], m["cr"], m["ave"], len(m["items"])).replace("ítems", "dimensiones" if lat in superiores else "ítems")] for lat, m in med.items()]
    bloques = [tabla("Confiabilidad y validez convergente", ["Constructo", "Ítems", "Alfa de Cronbach", "Confiabilidad compuesta (CR)",
                                                              "Varianza media extraída (AVE)", "Raíz de la AVE", "Lectura"], filas,
                     notas=["Referencias habituales: alfa y CR ≥ 0.70; AVE ≥ 0.50; cargas estandarizadas ≥ 0.70 (aceptables desde 0.50).",
                            "El alfa se calcula con los datos; la CR y la AVE, con las cargas estandarizadas del modelo estimado."]
                     + (["Constructos de orden superior (" + ", ".join(superiores) + "): sus «ítems» son las dimensiones, y la CR y la AVE salen de las cargas "
                         "de esas dimensiones. No tienen alfa porque no se miden con preguntas propias."] if superiores else []))]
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
                        propia = b in superiores.get(a, []) or a in superiores.get(b, [])    # una dimensión con su propio constructo
                        if raices and abs(R.loc[a, b]) >= min(raices) and not propia:
                            problemas.append(f"{a} y {b}")
                filas_fl.append(fila)
            bloques.append(tabla("Validez discriminante (criterio de Fornell-Larcker)", cab, filas_fl,
                                 notas=["En la diagonal, la raíz cuadrada de la AVE; debajo, las correlaciones entre constructos. "
                                        "Hay validez discriminante cuando cada valor de la diagonal supera las correlaciones de su fila y de su columna.",
                                        ("No se cumple entre: " + "; ".join(problemas) + ". Esos constructos se parecen demasiado: revise si miden cosas distintas."
                                         if problemas else "Se cumple para todos los pares de constructos.")]
                                 + (["La correlación de un constructo de orden superior con sus propias dimensiones es alta por construcción y no se cuenta como problema."]
                                    if superiores else [])))
    return bloques


def bloques_estructura(modelo, est: pd.DataFrame, boot: list[dict] | None = None, desv: dict[str, float] | None = None,
                       datos: pd.DataFrame | None = None) -> list:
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
    # coef[(predictor, explicada)] = (coeficiente, error típico, estandarizado, p)
    coef = {(f["rval"], f["lval"]): (_f(f["Estimate"]), _f(f.get("Std. Err")), _f(f.get("Est. Std")), _f(f.get("p-value"))) for _, f in reg.iterrows()}
    bloques += _moderacion(coef, boot, desv or {}, datos)
    cadenas = _cadenas(list(coef))
    indirectos = []
    for cad in cadenas[:MAX_CADENAS]:
        pasos = list(zip(cad[:-1], cad[1:]))
        b = [coef[p][0] for p in pasos]
        ee = [coef[p][1] for p in pasos]
        ind = math.prod(b)
        ind_std = math.prod(coef[p][2] for p in pasos)
        # método delta: cada coeficiente aporta (producto de los demás)² × su varianza
        se = (math.sqrt(sum((math.prod(b[:k] + b[k + 1:]) * ee[k]) ** 2 for k in range(len(b))))
              if not any(math.isnan(x) for x in ee) else float("nan"))
        z = ind / se if se and not math.isnan(se) and se > 0 else float("nan")
        p = 2 * stats.norm.sf(abs(z)) if not math.isnan(z) else float("nan")
        directo = coef.get((cad[0], cad[-1]))
        total_std = ind_std + (directo[2] if directo else 0)
        fila = [" → ".join(x.replace(":", " × ") for x in cad), ind, ind_std, se, z, p_valor(p)]
        sig = not math.isnan(p) and p < 0.05
        if boot:
            valores = np.array([math.prod(rep[(dep, pred)][0] for pred, dep in pasos) for rep in boot if all((dep, pred) in rep for pred, dep in pasos)])
            inf, sup = np.percentile(valores, [2.5, 97.5])
            sig = not (inf <= 0 <= sup)
            fila += [float(valores.std(ddof=1)), f"[{inf:.3f}; {sup:.3f}]".replace("-0.000", "0.000")]
        if boot and directo:
            tipo = ("Sin efecto indirecto" if not sig else "Mediación parcial (la ruta directa también es significativa)"
                    if not math.isnan(directo[3]) and directo[3] < 0.05 else "Mediación total (la ruta directa no es significativa)")
        else:
            tipo = ("Mediación parcial" if directo and sig else
                    "Efecto indirecto significativo; el modelo no incluye la ruta directa, así que no se puede afirmar mediación total: "
                    "añádala y compruebe que no es significativa" if not directo and sig else
                    "Sin efecto indirecto significativo")
        indirectos.append(fila + [directo[2] if directo else None, total_std, tipo])
    if indirectos:
        cab = ["Ruta", "Efecto indirecto", "Indirecto estandarizado", "Error típ. (Sobel)", "z", "Sig."]
        notas = ["Efecto indirecto = producto de los coeficientes de la ruta; error típico por el método delta (Sobel)."]
        if boot:
            cab += ["Error típ. (remuestreo)", "IC 95 % (remuestreo)"]
            notas.append("El intervalo del remuestreo es la prueba recomendada para la mediación: el efecto indirecto se da por cierto cuando el intervalo no incluye el cero. "
                         "La lectura de la última columna se basa en él.")
        else:
            notas.append("Sobel supone que el producto es normal y es conservador en muestras pequeñas: para un informe final, confirme con remuestreo (bootstrap).")
        if len(cadenas) > MAX_CADENAS:
            notas.append(f"Se muestran las {MAX_CADENAS} rutas más cortas de {len(cadenas)}.")
        bloques.append(tabla("Efectos indirectos (mediación)", cab + ["Directo estandarizado", "Total estandarizado", "Lectura"], indirectos, notas=notas))
    return bloques


MAX_CADENAS = 60


def _cadenas(pares: list[tuple[str, str]]) -> list[tuple[str, ...]]:
    """Todas las rutas origen → … → destino con al menos un mediador, sin pasar dos veces por la misma variable."""
    sigue: dict[str, list[str]] = {}
    for pred, dep in pares:
        sigue.setdefault(pred, []).append(dep)
    salida: list[tuple[str, ...]] = []

    def seguir(camino: tuple[str, ...]):
        for s in sigue.get(camino[-1], []):
            if s in camino:
                continue
            nuevo = camino + (s,)
            if len(nuevo) >= 3:
                salida.append(nuevo)
            seguir(nuevo)

    for origen in sigue:
        seguir((origen,))
    return sorted(salida, key=lambda c: (len(c), c))


def rectas_observadas(datos: pd.DataFrame, coef: dict, x: str, m: str, dep: str) -> tuple[list[tuple[float, float]], float, float]:
    """Rectas de pendientes simples en las unidades de los datos: valor esperado de dep cuando x va de su media menos
    una desviación típica a su media más una, con m bajo, en la media y alto, y los demás predictores en su media.
    Devuelve las rectas y los dos extremos del eje horizontal."""
    mx, sx, sm = float(datos[x].mean()), float(datos[x].std(ddof=1)), float(datos[m].std(ddof=1))
    b1, b2, b3 = coef[(x, dep)][0], coef[(m, dep)][0], coef[(f"{x}:{m}", dep)][0]
    # el producto de las variables centradas no tiene media cero: se descuenta para que la recta pase por la media de dep
    base = (float(datos[dep].mean()) if dep in datos.columns else 0.0) - b3 * float(((datos[x] - mx) * (datos[m] - datos[m].mean())).mean())
    rectas = [tuple(base + (b1 + b3 * nivel * sm) * dx + b2 * nivel * sm for dx in (-sx, sx)) for nivel in (-1.0, 0.0, 1.0)]
    return rectas, mx - sx, mx + sx


def _moderacion(coef: dict, boot: list[dict] | None, desv: dict[str, float], datos: pd.DataFrame | None = None) -> list:
    """Pendientes simples de cada interacción x:m → y entre variables medidas."""
    filas, lecturas, figuras = [], [], []
    for (pred, dep), (b3, _, _, p3) in coef.items():
        if ":" not in pred:
            continue
        x, m = pred.split(":")
        if (x, dep) not in coef or m not in desv:
            continue
        b1 = coef[(x, dep)][0]
        if datos is not None and (m, dep) in coef and x in datos.columns and m in datos.columns:
            rectas, x0, x1 = rectas_observadas(datos, coef, x, m, dep)
            medida = dep in datos.columns
            figuras.append(figura(f"Pendientes simples · {x} → {dep} según {m}",
                                  svg_pendientes(x, dep, m, rectas, x0, x1, f"{x} (de su media menos una desviación típica a su media más una)",
                                                 f"{dep} esperado" + ("" if medida else " (respecto a su media)")),
                                  [NOTA_PENDIENTES, "Va en las unidades de los datos, con los demás predictores en su media."
                                   + ("" if medida else f" {dep} es un constructo: su media se toma como cero.")]))
        for etiqueta, nivel in (("bajo (una desviación típica por debajo de la media)", -1.0), ("en la media", 0.0),
                                ("alto (una desviación típica por encima de la media)", 1.0)):
            fila = [f"{x} → {dep}", f"{m} {etiqueta}", b1 + b3 * nivel * desv[m]]
            if boot:
                v = np.array([rep[(dep, x)][0] + rep[(dep, pred)][0] * nivel * desv[m] for rep in boot if (dep, x) in rep and (dep, pred) in rep])
                inf, sup = np.percentile(v, [2.5, 97.5])
                fila += [float(v.std(ddof=1)), f"[{inf:.3f}; {sup:.3f}]"]
            filas.append(fila)
        if not math.isnan(p3) and p3 < 0.05:
            lecturas.append(f"{m} modera el efecto de {x} sobre {dep}: cuanto más alto es {m}, "
                            f"{'más fuerte' if b3 * b1 > 0 else 'más débil'} es ese efecto.")
        else:
            lecturas.append(f"No hay evidencia de que {m} cambie el efecto de {x} sobre {dep}: la interacción no es significativa.")
    if not filas:
        return []
    cab = ["Efecto", "Nivel del moderador", "Coeficiente"] + (["Error típ. (remuestreo)", "IC 95 % (remuestreo)"] if boot else [])
    return [tabla("Moderación (pendientes simples)", cab, filas,
                  notas=["Cada fila es el efecto del predictor para un nivel del moderador (coeficientes sin estandarizar). "
                         "La interacción es el producto de las dos variables centradas en su media."] + lecturas)] + figuras
