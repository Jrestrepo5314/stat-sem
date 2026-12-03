"""Validez de contenido por juicio de expertos: Lawshe (CVR y CVI), Tristán-López (CVR'), Polit y Beck (I-CVI, kappa
modificada, S-CVI) y la V de Aiken con su intervalo de confianza.

Disposición de los datos (las dos son habituales):
- «jueces_filas»: cada caso es un juez y cada variable un ítem (como queda una encuesta a expertos en SPSS).
- «items_filas»: cada caso es un ítem y cada variable un juez (como suele llegar la planilla de Excel).

Fórmulas, con N = jueces que calificaron el ítem y ne = calificaciones favorables («esencial» o «relevante»):
- Lawshe (1975): CVR = (ne − N/2) / (N/2). Valor crítico EXACTO por la binomial (Ayre y Scally, 2014): el menor ne
  con P(X ≥ ne | N, 0.5) ≤ α (unilateral); la tabla original de Lawshe tenía errores (Wilson, Pan y Schumsky, 2012)
  y se muestra solo como referencia. CVI del instrumento = media de los CVR de los ítems aceptados.
- Tristán-López (2008): CVR' = ne / N, aceptable desde 0.5823; CVI' = media de los CVR' aceptados.
- Polit y Beck (2006) y Polit, Beck y Owen (2007): I-CVI = ne / N; probabilidad de acuerdo al azar
  pc = C(N, ne)·0.5^N; kappa modificada k* = (I-CVI − pc) / (1 − pc). S-CVI/Ave = media de los I-CVI;
  S-CVI/UA = proporción de ítems con I-CVI = 1.
- Aiken (1985): V = (media − mínimo) / (máximo − mínimo); intervalo de Penfield y Giacobbi (2004) por el método
  de puntuación.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
from scipy import stats

from ..almacen import Dataset
from ..formato import etiqueta, tabla, texto
from ..modelos import Salida

TITULO, PROC = "Validez de contenido (juicio de expertos)", "validez_contenido"

# Tabla original de Lawshe (1975), α = 0.05 unilateral. Solo de referencia: tiene errores conocidos.
LAWSHE_1975 = {5: 0.99, 6: 0.99, 7: 0.99, 8: 0.78, 9: 0.75, 10: 0.62, 11: 0.59, 12: 0.56, 13: 0.54, 14: 0.51,
               15: 0.49, 20: 0.42, 25: 0.37, 30: 0.33, 35: 0.31, 40: 0.29}
UMBRAL_TRISTAN = 0.5823


def _error(mensaje: str) -> Salida:
    return Salida(titulo=TITULO, procedimiento=PROC, bloques=[texto(mensaje, "error")])


def critico_exacto(n: int, alfa: float = 0.05) -> tuple[int | None, float | None]:
    """Menor número de favorables que rechaza el azar (p = 0.5) a nivel α unilateral, y su CVR."""
    for ne in range(n + 1):
        if stats.binom.sf(ne - 1, n, 0.5) <= alfa + 1e-12:
            return ne, (ne - n / 2) / (n / 2)
    return None, None


def v_aiken_ic(v: float, n: int, k: float, z: float = 1.959964) -> tuple[float, float]:
    """Intervalo de confianza de la V de Aiken (Penfield y Giacobbi, 2004); k = máximo − mínimo de la escala."""
    nk = n * k
    raiz = math.sqrt(max(4 * nk * v * (1 - v) + z * z, 0.0))
    den = 2 * (nk + z * z)
    return (2 * nk * v + z * z - z * raiz) / den, (2 * nk * v + z * z + z * raiz) / den


def leer_favorables(texto_fav: str, lo: float, hi: float) -> tuple[set[float], str]:
    """«3», «3,4», «4-5» o «4 a 5». Vacío: la categoría más alta en escalas de 3 puntos y las dos más altas en las demás."""
    t = (texto_fav or "").strip()
    if not t:
        if hi - lo <= 2:
            return {hi}, f"{_n(hi)} (la categoría más alta, como en Lawshe: «esencial»)"
        return {hi - 1, hi}, f"{_n(hi - 1)} y {_n(hi)} (las dos categorías más altas, como en Polit y Beck: «relevante»)"
    valores: set[float] = set()
    for parte in re.split(r"[;,]", t):
        parte = parte.strip()
        if not parte:
            continue
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:-|a|hasta)\s*(-?\d+(?:\.\d+)?)", parte)
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            if a > b:
                a, b = b, a
            valores.update(float(x) for x in np.arange(math.ceil(a), math.floor(b) + 1))
        else:
            try:
                valores.add(float(parte.replace(" ", "")))
            except ValueError:
                raise ValueError(f"No entiendo «{parte}» en los valores favorables. Escriba, por ejemplo, 3 o 3,4 o 4-5.")
    if not valores:
        raise ValueError("Escriba qué valores cuentan como favorables (por ejemplo 3 o 3,4).")
    return valores, ", ".join(_n(v) for v in sorted(valores))


def _n(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)


def _escala(ds: Dataset, columnas: list[str], valores: np.ndarray, lo: float | None, hi: float | None) -> tuple[float, float, str]:
    """Mínimo y máximo de la escala: los que escribe el usuario; si no, las etiquetas de valor; si no, lo observado."""
    if lo is not None and hi is not None and hi > lo:
        return lo, hi, "indicada por usted"
    codigos: list[float] = []
    for c in columnas:
        try:
            for k in ds.variable(c).etiquetas_valores:
                try:
                    codigos.append(float(k))
                except ValueError:
                    pass
        except KeyError:
            pass
    if len(set(codigos)) >= 2:
        return min(codigos), max(codigos), "tomada de las etiquetas de valor"
    obs = valores[~np.isnan(valores)]
    return float(obs.min()), float(obs.max()), "tomada de los valores observados (si ningún juez usó un extremo, escríbala a mano)"


def validez_contenido(ds: Dataset, variables: list[str], disposicion: str = "jueces_filas", variable_item: str | None = None,
                      favorables: str = "", escala_min: float | None = None, escala_max: float | None = None,
                      alfa: float = 0.05, indices: str = "todos") -> Salida:
    if disposicion not in ("jueces_filas", "items_filas"):
        return _error("Disposición desconocida.")
    if indices not in ("todos", "lawshe", "polit", "aiken"):
        return _error("Índices desconocidos.")
    try:
        alfa = float(alfa)
    except (TypeError, ValueError):
        return _error("El nivel de significación debe ser un número, por ejemplo 0.05.")
    if not 0 < alfa < 0.5:
        return _error("El nivel de significación debe estar entre 0 y 0.5 (lo habitual es 0.05).")
    escala_min = None if escala_min in (None, "") else float(escala_min)
    escala_max = None if escala_max in (None, "") else float(escala_max)
    if escala_min is not None and escala_max is not None and escala_min == 0 and escala_max == 0:
        escala_min = escala_max = None

    df = ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce")
    if disposicion == "jueces_filas":
        if len(variables) < 1:
            return _error("Pase los ítems (una variable por ítem; cada caso es un juez).")
        matriz = df[variables].to_numpy(dtype=float).T                 # ítems × jueces
        nombres = [etiqueta(ds, v) for v in variables]
        n_jueces_total = len(df)
    else:
        if len(variables) < 2:
            return _error("Pase las columnas de los jueces (una variable por juez; cada caso es un ítem).")
        matriz = df[variables].to_numpy(dtype=float)                   # ítems × jueces
        if variable_item:
            nombres = [str(x) if pd.notna(x) and str(x).strip() else f"Ítem {i + 1}" for i, x in enumerate(ds.df[variable_item].tolist())]
        else:
            nombres = [f"Ítem {i + 1}" for i in range(len(df))]
        n_jueces_total = len(variables)
    filas_validas = ~np.all(np.isnan(matriz), axis=1)
    matriz = matriz[filas_validas]
    nombres = [n for n, ok in zip(nombres, filas_validas) if ok]
    if matriz.size == 0 or len(nombres) == 0:
        return _error("No hay calificaciones numéricas en las variables elegidas.")

    lo, hi, origen = _escala(ds, variables, matriz, escala_min, escala_max)
    if hi <= lo:
        return _error("La escala debe tener al menos dos valores distintos: revise el mínimo y el máximo.")
    fuera = matriz[(~np.isnan(matriz)) & ((matriz < lo) | (matriz > hi))]
    if fuera.size:
        return _error(f"Hay calificaciones fuera de la escala {_n(lo)} a {_n(hi)} (por ejemplo {_n(float(fuera[0]))}). "
                      "Corrija los datos o escriba el mínimo y el máximo correctos.")
    try:
        fav, txt_fav = leer_favorables(favorables, lo, hi)
    except ValueError as e:
        return _error(str(e))

    z = float(stats.norm.ppf(0.975))
    filas_l, filas_p, filas_a = [], [], []
    cvr_ok, cvrp_ok, icvis, vs = [], [], [], []
    rechazados_l, rechazados_p, rechazados_a, sin_critico = [], [], [], []
    n_por_item = []
    for nombre, fila in zip(nombres, matriz):
        x = fila[~np.isnan(fila)]
        n = len(x)
        n_por_item.append(n)
        if n == 0:
            continue
        ne = int(sum(1 for v in x if float(v) in fav))
        cvr = (ne - n / 2) / (n / 2)
        ne_c, cvr_c = critico_exacto(n, alfa)
        if cvr_c is None:
            dec_l = "Sin valor crítico con tan pocos jueces"
            sin_critico.append(nombre)
        elif cvr >= cvr_c - 1e-12:
            dec_l = "Se conserva"
            cvr_ok.append(cvr)
        else:
            dec_l = "Revisar o eliminar"
            rechazados_l.append(nombre)
        cvrp = ne / n
        dec_t = "Aceptable" if cvrp >= UMBRAL_TRISTAN else "No aceptable"
        if cvrp >= UMBRAL_TRISTAN:
            cvrp_ok.append(cvrp)
        filas_l.append([nombre, n, ne, cvr, cvr_c, LAWSHE_1975.get(n) if abs(alfa - 0.05) < 1e-9 else None, dec_l, cvrp, dec_t])

        icvi = cvrp
        pc = math.comb(n, ne) * 0.5 ** n
        kappa = (icvi - pc) / (1 - pc) if pc < 1 else float("nan")
        exigido = 1.0 if n <= 5 else 0.78
        lectura_k = ("excelente" if kappa > 0.74 else "buena" if kappa >= 0.60 else "regular" if kappa >= 0.40 else "pobre") if kappa == kappa else "—"
        dec_p = "Adecuado" if icvi >= exigido - 1e-12 else "Revisar"
        if dec_p == "Revisar":
            rechazados_p.append(nombre)
        icvis.append(icvi)
        filas_p.append([nombre, n, ne, icvi, exigido, pc, kappa, lectura_k, dec_p])

        media = float(x.mean())
        v = (media - lo) / (hi - lo)
        li, ls = v_aiken_ic(v, n, hi - lo, z)
        dec_a = "Válido" if v >= 0.70 and li > 0.50 else "Revisar"
        if dec_a == "Revisar":
            rechazados_a.append(nombre)
        vs.append(v)
        filas_a.append([nombre, n, media, v, li, ls, dec_a])

    k_items = len(icvis)
    n_min, n_max = min(n_por_item), max(n_por_item)
    disp = "cada caso es un juez y cada variable un ítem" if disposicion == "jueces_filas" else "cada caso es un ítem y cada variable un juez"
    bloques = [tabla("Resumen", ["", "Valor"], [
        ["Ítems evaluados", k_items],
        ["Jueces", n_jueces_total if n_min == n_max == n_jueces_total else f"{n_min} a {n_max} por ítem (hay calificaciones en blanco)"],
        ["Escala", f"{_n(lo)} a {_n(hi)} ({origen})"],
        ["Cuentan como favorables («esencial» o «relevante»)", txt_fav],
        ["Disposición de los datos", disp],
        ["Nivel de significación (Lawshe)", alfa],
    ], notas=["Si sus jueces calificaron varios criterios (claridad, coherencia, relevancia, suficiencia), corra el análisis una vez por criterio."])]

    mostrar = {"lawshe": indices in ("todos", "lawshe"), "polit": indices in ("todos", "polit"), "aiken": indices in ("todos", "aiken")}
    if mostrar["lawshe"]:
        bloques.append(tabla("Lawshe: razón de validez de contenido (CVR) por ítem",
                             ["Ítem", "Jueces (N)", "Favorables (ne)", "CVR", "CVR crítico exacto", "Crítico de la tabla de Lawshe (1975)",
                              "Decisión (Lawshe)", "CVR' (Tristán-López)", "Decisión (Tristán-López)"], filas_l,
                             notas=["CVR = (ne − N/2) / (N/2); va de −1 a 1. El ítem se conserva si su CVR alcanza el valor crítico.",
                                    "El crítico exacto sale de la binomial (Ayre y Scally, 2014): con N jueces, el CVR que el azar alcanzaría con probabilidad menor que α. "
                                    "La tabla original de Lawshe tiene errores (Wilson, Pan y Schumsky, 2012) y se muestra solo como referencia.",
                                    f"CVR' = ne / N (Tristán-López, 2008); el ítem es aceptable desde {UMBRAL_TRISTAN}. Es la versión más usada en América Latina cuando hay pocos jueces."]))
        cvi = float(np.mean(cvr_ok)) if cvr_ok else None
        cvi_p = float(np.mean(cvrp_ok)) if cvrp_ok else None
        bloques.append(tabla("Lawshe y Tristán-López: índice de validez de contenido (CVI) del instrumento",
                             ["Índice", "Valor", "Ítems que entran"],
                             [["CVI de Lawshe (media de los CVR de los ítems que se conservan)", cvi, len(cvr_ok)],
                              ["CVI' de Tristán-López (media de los CVR' aceptables)", cvi_p, len(cvrp_ok)]],
                             notas=["El CVI se calcula solo con los ítems que superaron el criterio, como propuso Lawshe."]))
        if sin_critico:
            bloques.append(texto(f"Con {n_min} jueces ningún resultado alcanza la significación α = {alfa} en el modelo de Lawshe "
                                 "(ni siquiera el acuerdo total): use al menos 5 jueces, o lea el CVR' de Tristán-López y el I-CVI.", "aviso"))
    if mostrar["polit"]:
        bloques.append(tabla("Polit y Beck: índice de validez de contenido por ítem (I-CVI) y kappa modificada",
                             ["Ítem", "Jueces (N)", "Favorables", "I-CVI", "Mínimo exigido", "Acuerdo por azar (pc)", "Kappa modificada (k*)", "Lectura de k*", "Decisión"],
                             filas_p,
                             notas=["I-CVI = proporción de jueces que calificaron el ítem como relevante. Con 5 jueces o menos debe ser 1.00; con 6 o más, 0.78 o más (Lynn, 1986; Polit y Beck, 2006).",
                                    "La kappa modificada descuenta el acuerdo que se daría por azar (Polit, Beck y Owen, 2007): más de 0.74 excelente, 0.60 a 0.74 buena, 0.40 a 0.59 regular."]))
        s_ave = float(np.mean(icvis)) if icvis else None
        s_ua = float(np.mean([1.0 if abs(i - 1) < 1e-12 else 0.0 for i in icvis])) if icvis else None
        bloques.append(tabla("Polit y Beck: validez de contenido de la escala (S-CVI)", ["Índice", "Valor", "Referencia"],
                             [["S-CVI/Ave (media de los I-CVI)", s_ave, "0.90 o más"],
                              ["S-CVI/UA (proporción de ítems con acuerdo total)", s_ua, "0.80 o más"]],
                             notas=["Polit y Beck (2006) recomiendan informar el S-CVI/Ave; el S-CVI/UA se vuelve muy exigente cuando hay muchos jueces."]))
    if mostrar["aiken"]:
        bloques.append(tabla("V de Aiken por ítem, con intervalo de confianza del 95 %", ["Ítem", "Jueces (N)", "Media", "V de Aiken", "Límite inferior", "Límite superior", "Decisión"],
                             filas_a,
                             notas=["V = (media − mínimo) / (máximo − mínimo); va de 0 a 1 y usa toda la escala, no solo los favorables.",
                                    "Intervalo por el método de puntuación de Penfield y Giacobbi (2004). Criterio frecuente: V de 0.70 o más y límite inferior por encima de 0.50."]))

    # Lectura en palabras, lista para adaptar al informe
    partes = [f"La validez de contenido se evaluó con el juicio de {n_jueces_total if n_min == n_max else f'{n_min} a {n_max}'} expertos sobre {k_items} ítems "
              f"(escala de {_n(lo)} a {_n(hi)}; favorables: {txt_fav.split(' (')[0]})."]
    if mostrar["lawshe"]:
        _, crit_ref = critico_exacto(n_max, alfa)
        if crit_ref is not None:
            partes.append(f"Con el modelo de Lawshe (1975) y el valor crítico exacto de Ayre y Scally (2014) (CVR ≥ {crit_ref:.2f} con {n_max} jueces y α = {alfa}), "
                          f"se conservaron {len(cvr_ok)} de {k_items} ítems" + (f"; el CVI del instrumento fue {np.mean(cvr_ok):.2f}." if cvr_ok else "."))
        partes.append(f"Con la modificación de Tristán-López (2008), {len(cvrp_ok)} ítems superaron el CVR' de {UMBRAL_TRISTAN}"
                      + (f" (CVI' = {np.mean(cvrp_ok):.2f})." if cvrp_ok else "."))
    if mostrar["polit"] and icvis:
        partes.append(f"El S-CVI/Ave fue {np.mean(icvis):.2f} y {k_items - len(rechazados_p)} ítems alcanzaron el I-CVI mínimo (Polit y Beck, 2006).")
    if mostrar["aiken"] and vs:
        partes.append(f"La V de Aiken media fue {np.mean(vs):.2f}; {k_items - len(rechazados_a)} ítems tuvieron V ≥ 0.70 con el límite inferior del IC 95 % por encima de 0.50.")
    bloques.append(texto(" ".join(partes)))

    revisar = []
    if mostrar["lawshe"] and rechazados_l:
        revisar.append("según Lawshe: " + ", ".join(rechazados_l))
    if mostrar["polit"] and rechazados_p:
        revisar.append("según el I-CVI: " + ", ".join(rechazados_p))
    if mostrar["aiken"] and rechazados_a:
        revisar.append("según la V de Aiken: " + ", ".join(rechazados_a))
    if revisar:
        bloques.append(texto("Ítems para revisar o eliminar — " + "; ".join(revisar) + ". Lea las observaciones de los jueces antes de decidir: un ítem se puede reescribir y volver a evaluar.", "aviso"))
    else:
        bloques.append(texto("Todos los ítems cumplen los criterios de los índices mostrados.", "parrafo"))
    bloques.append(texto("Referencias: Aiken, L. R. (1985). Educational and Psychological Measurement, 45(1), 131-142. · Ayre, C., y Scally, A. J. (2014). Measurement and Evaluation in Counseling and Development, 47(1), 79-86. · "
                         "Lawshe, C. H. (1975). Personnel Psychology, 28(4), 563-575. · Lynn, M. R. (1986). Nursing Research, 35(6), 382-386. · Penfield, R. D., y Giacobbi, P. R. (2004). Measurement in Physical Education and Exercise Science, 8(4), 213-225. · "
                         "Polit, D. F., y Beck, C. T. (2006). Research in Nursing & Health, 29(5), 489-497. · Polit, D. F., Beck, C. T., y Owen, S. V. (2007). Research in Nursing & Health, 30(4), 459-467. · "
                         "Tristán-López, A. (2008). Avances en Medición, 6, 37-48. · Wilson, F. R., Pan, W., y Schumsky, D. A. (2012). Measurement and Evaluation in Counseling and Development, 45(3), 197-210."))
    return Salida(titulo=TITULO, procedimiento=PROC, bloques=bloques)
