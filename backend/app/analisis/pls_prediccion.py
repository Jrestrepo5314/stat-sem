"""PLS-SEM: capacidad de predicción fuera de la muestra (PLSpredict) y mapa de importancia-rendimiento (IPMA).

PLSpredict (Shmueli et al., 2016, 2019): validación cruzada en k pliegues repetida. En cada pliegue el modelo se estima
con el resto de los casos y se predicen las preguntas de los constructos explicados en los casos apartados, a partir de
sus antecedentes directos (la técnica predict_DA de seminr). Se compara con una regresión lineal de cada pregunta
sobre las preguntas de esos antecedentes y con la predicción ingenua de la media (Q² de predicción).

IPMA (Ringle y Sarstedt, 2016): importancia = efecto total sin estandarizar sobre el constructo de interés;
rendimiento = puntaje medio del constructo con las preguntas llevadas a una escala de 0 a 100.

Cotejado contra seminr (predict_pls) y cSEM (doIPMA): scripts/validar_prediccion_ipma.R y tests/test_prediccion_ipma.py.
"""
from __future__ import annotations

import math
from html import escape

import numpy as np
from scipy import stats

from ..almacen import Dataset
from ..formato import tabla, texto
from .graficos import AZUL, GRIS, ROJO, TINTA, _Lienzo, figura
from .pls import ErrorModelo, Especificacion, Motor

MIN_CASOS = 30
MAX_OBJETIVOS = 3


# ---------------------------------------------------------------- PLSpredict

class Predictor:
    def __init__(self, esp: Especificacion):
        self.esp = esp
        self.motor = m = Motor(esp)
        self.explicados = [k for k in range(m.K) if m.pred[k]]
        self.items = [i for k in self.explicados for i in range(m.cortes[k].start, m.cortes[k].stop)]      # columnas que se predicen
        self.dueno = {i: k for k in self.explicados for i in range(m.cortes[k].start, m.cortes[k].stop)}
        # la regresión de comparación usa las preguntas de los antecedentes directos de cada constructo
        self.antecedentes = {k: [i for x in m.pred[k] for i in range(m.cortes[x].start, m.cortes[x].stop)] for k in self.explicados}

    def _pls(self, Xe: np.ndarray, Xp: np.ndarray) -> np.ndarray:
        """Estima con Xe y predice las preguntas de los constructos explicados en Xp."""
        m = self.motor
        media, desv = Xe.mean(0), Xe.std(0, ddof=1)
        res = m.resolver(np.corrcoef(Xe, rowvar=False))
        puntajes = ((Xp - media) / desv) @ res["W"]
        previstos = puntajes @ res["B"].T                           # cada constructo explicado, desde sus antecedentes directos
        salida = np.empty((len(Xp), len(self.items)))
        for j, i in enumerate(self.items):
            salida[:, j] = previstos[:, self.dueno[i]] * res["cruzadas"][i, self.dueno[i]] * desv[i] + media[i]
        return salida

    def _lineal(self, Xe: np.ndarray, Xp: np.ndarray) -> np.ndarray:
        salida = np.empty((len(Xp), len(self.items)))
        for k in self.explicados:
            cols = self.antecedentes[k]
            A = np.column_stack([np.ones(len(Xe)), Xe[:, cols]])
            propios = [j for j, i in enumerate(self.items) if self.dueno[i] == k]
            coef, *_ = np.linalg.lstsq(A, Xe[:, [self.items[j] for j in propios]], rcond=None)
            salida[:, propios] = np.column_stack([np.ones(len(Xp)), Xp[:, cols]]) @ coef
        return salida

    def validar(self, X: np.ndarray, pliegues: int = 10, repeticiones: int = 10, semilla: int = 20261207) -> dict:
        """Predicciones fuera de la muestra, promediadas entre repeticiones. Con pliegues = 0 (o tantos como casos)
        se deja un caso fuera cada vez, que no depende del azar."""
        n = len(X)
        uno_fuera = pliegues <= 0 or pliegues >= n
        if uno_fuera:
            pliegues, repeticiones = n, 1
        rng = np.random.default_rng(semilla)
        q = len(self.items)
        pls, lm, ingenua = np.zeros((n, q)), np.zeros((n, q)), np.zeros((n, q))
        for _ in range(repeticiones):
            orden = np.arange(n) if uno_fuera else rng.permutation(n)
            for aparte in np.array_split(orden, pliegues):
                resto = np.setdiff1d(orden, aparte, assume_unique=True)
                Xe, Xp = X[resto], X[aparte]
                pls[aparte] += self._pls(Xe, Xp)
                lm[aparte] += self._lineal(Xe, Xp)
                ingenua[aparte] += Xe[:, self.items].mean(0)
        real = X[:, self.items]
        e_pls, e_lm, e_ing = real - pls / repeticiones, real - lm / repeticiones, real - ingenua / repeticiones
        sso = (e_ing ** 2).sum(0)
        with np.errstate(all="ignore"):
            return {"rmse_pls": np.sqrt((e_pls ** 2).mean(0)), "mae_pls": np.abs(e_pls).mean(0),
                    "rmse_lm": np.sqrt((e_lm ** 2).mean(0)), "mae_lm": np.abs(e_lm).mean(0),
                    "q2_pls": 1 - (e_pls ** 2).sum(0) / sso, "q2_lm": 1 - (e_lm ** 2).sum(0) / sso,
                    "asimetria": stats.skew(e_pls, axis=0), "pliegues": pliegues, "repeticiones": repeticiones, "uno_fuera": uno_fuera}


def _veredicto(mejores: int, total: int) -> str:
    if mejores == total:
        return "alta"
    if mejores == 0:
        return "nula"
    return "media" if mejores * 2 >= total else "baja"


def bloques_prediccion(esp: Especificacion, X: np.ndarray) -> list:
    """X: casos × esp.indicadores (sin interacciones ni orden superior)."""
    n = len(X)
    if n < MIN_CASOS:
        return [texto(f"Capacidad de predicción: con {n} casos completos no se puede apartar una parte para comprobar las predicciones (hacen falta al menos {MIN_CASOS}).", "aviso")]
    p = Predictor(esp)
    try:
        with np.errstate(all="ignore"):
            v = p.validar(X)
    except (np.linalg.LinAlgError, ErrorModelo):
        return [texto("Capacidad de predicción: el modelo no se pudo estimar en alguna de las partes en que se dividió la muestra.", "aviso")]
    if not np.isfinite(v["rmse_pls"]).all():
        return [texto("Capacidad de predicción: el modelo no se pudo estimar en alguna de las partes en que se dividió la muestra.", "aviso")]
    m = p.motor
    nombres = esp.indicadores
    filas, lecturas = [], []
    for k in p.explicados:
        propios = [j for j, i in enumerate(p.items) if p.dueno[i] == k]
        mejores = 0
        positivos = 0
        for j in propios:
            asim = abs(float(v["asimetria"][j])) > 1                 # errores muy asimétricos: se compara con el MAE
            a, b = ("mae_pls", "mae_lm") if asim else ("rmse_pls", "rmse_lm")
            gana = bool(v[a][j] < v[b][j])
            q2 = float(v["q2_pls"][j])
            mejores += gana and q2 > 0
            positivos += q2 > 0
            lectura = ("No predice mejor que la media" if q2 <= 0 else
                       "El modelo predice mejor que la regresión simple" if gana else "La regresión simple predice mejor")
            filas.append([esp.constructos[k], nombres[p.items[j]], q2, float(v["rmse_pls"][j]), float(v["rmse_lm"][j]),
                          float(v["mae_pls"][j]), float(v["mae_lm"][j]), lectura + (" (comparado con el MAE)" if asim and q2 > 0 else "")])
        c = esp.constructos[k]
        if positivos < len(propios):
            lecturas.append(f"{c}: en {len(propios) - positivos} de {len(propios)} preguntas el modelo no mejora a la simple media (Q² de predicción de cero o menos); "
                            f"su capacidad de predecir {c} es insuficiente.")
        else:
            nivel = _veredicto(mejores, len(propios))
            lecturas.append(f"{c}: capacidad de predicción {nivel}" + (f" (el modelo gana a la regresión simple en {mejores} de {len(propios)} preguntas)." if len(propios) > 1
                                                                      else " (el modelo gana a la regresión simple)." if mejores else " (la regresión simple predice mejor)."))
    como = ("dejando un caso fuera cada vez" if v["uno_fuera"]
            else f"en {v['pliegues']} partes, repetido {v['repeticiones']} veces")
    notas = [f"Predicción fuera de la muestra (PLSpredict): el modelo se estima con una parte de los casos y se comprueba qué tan bien predice las respuestas de los demás ({como}). "
             "Se predicen las preguntas de cada constructo explicado a partir de sus antecedentes directos.",
             "Q² de predicción: por encima de cero, el modelo predice mejor que usar la media. RMSE y MAE: tamaño del error en las unidades de la pregunta; cuanto más bajo, mejor.",
             "La regresión simple predice cada pregunta directamente con las preguntas de los antecedentes, sin el modelo. Si el modelo tiene menos error en todas las preguntas, "
             "su capacidad de predicción es alta; en la mayoría, media; en pocas, baja; en ninguna, nula (Shmueli et al., 2019)."] + lecturas
    return [tabla("Capacidad de predicción (PLSpredict)", ["Constructo", "Pregunta", "Q² de predicción", "RMSE del modelo", "RMSE de la regresión simple",
                                                           "MAE del modelo", "MAE de la regresión simple", "Lectura"], filas, notas=notas)]


# ---------------------------------------------------------------- IPMA

def rangos_de_escala(ds: Dataset, columnas: list[str], X: np.ndarray) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Mínimo y máximo de cada pregunta: los de su escala si tiene etiquetas de valor que cubren lo observado
    (una escala de 1 a 5 va de 1 a 5 aunque nadie haya respondido 1); si no, los observados."""
    por_nombre = {v.nombre: v for v in ds.variables}
    lo, hi, observados = X.min(0).astype(float), X.max(0).astype(float), []
    for j, c in enumerate(columnas):
        v = por_nombre.get(c)
        codigos = []
        for k in (v.etiquetas_valores if v else {}):
            try:
                x = float(k)
            except (TypeError, ValueError):
                continue
            if not any(_igual(x, p) for p in v.perdidos):
                codigos.append(x)
        if len(codigos) >= 2 and min(codigos) <= lo[j] and max(codigos) >= hi[j]:
            lo[j], hi[j] = min(codigos), max(codigos)
        else:
            observados.append(c)
    return lo, hi, observados


def _igual(x: float, p) -> bool:
    try:
        return float(p) == x
    except (TypeError, ValueError):
        return False


def calcular_ipma(motor: Motor, res: dict, X: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> dict:
    """Importancia (efectos totales sin estandarizar) y rendimiento (0-100) de constructos y preguntas."""
    X100 = (X - lo) / (hi - lo) * 100
    desv = X100.std(0, ddof=1)
    W = np.zeros((motor.p, motor.K))
    for k, s in enumerate(motor.cortes):
        w = res["W"][s, k] / desv[s]
        W[s, k] = w / w.sum()                                       # pesos sin estandarizar que suman 1: el puntaje queda entre 0 y 100
    puntajes = X100 @ W
    dp = puntajes.std(0, ddof=1)
    total = res["total"] * dp[:, None] / dp[None, :]                 # total[destino, origen], sin estandarizar
    return {"total": total, "rendimiento": puntajes.mean(0), "pesos": W, "rendimiento_pregunta": X100.mean(0),
            "negativos": bool((res["W"][W != 0] < 0).any())}


def _cuadrante(imp: float, ren: float, imp_media: float, ren_media: float) -> str:
    if imp < 0:
        return "Efecto negativo: cuando sube, el resultado baja"
    if imp >= imp_media:
        return "Prioridad: importa mucho y rinde poco" if ren < ren_media else "Mantener: importa mucho y rinde bien"
    return "Baja prioridad: importa poco y rinde poco" if ren < ren_media else "Sin urgencia: rinde bien e importa poco"


def _mapa(puntos: list[tuple[str, float, float]], objetivo: str) -> str:
    xs, ys = [p[1] for p in puntos], [p[2] for p in puntos]
    margen = max(0.05, (max(xs) - min(xs)) * 0.15)
    lz = _Lienzo(min(0.0, min(xs)) - margen * 0.3, max(xs) + margen, max(0.0, min(ys) - 10), min(100.0, max(ys) + 10),
                 f"Importancia (efecto total sobre {objetivo})", "Rendimiento (0 a 100)")
    if len(puntos) > 1:
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        lz.p.append(f'<line x1="{lz.px(mx):.1f}" y1="{lz.py(lz.y0):.1f}" x2="{lz.px(mx):.1f}" y2="{lz.py(lz.y1):.1f}" stroke="{GRIS}" stroke-width="1" stroke-dasharray="5 4"/>')
        lz.p.append(f'<line x1="{lz.px(lz.x0):.1f}" y1="{lz.py(my):.1f}" x2="{lz.px(lz.x1):.1f}" y2="{lz.py(my):.1f}" stroke="{GRIS}" stroke-width="1" stroke-dasharray="5 4"/>')
        lz.p.append(f'<text x="{lz.px(lz.x1) - 4:.1f}" y="{lz.py(lz.y0) - 6:.1f}" text-anchor="end" font-size="11" fill="{ROJO}">Prioridad: importa mucho y rinde poco</text>')
    for nombre, x, y in puntos:
        lz.p.append(f'<circle cx="{lz.px(x):.1f}" cy="{lz.py(y):.1f}" r="5.5" fill="{AZUL}"/>')
        ancla, dx = ("end", -9) if lz.px(x) > 480 else ("start", 9)
        lz.p.append(f'<text x="{lz.px(x) + dx:.1f}" y="{lz.py(y) + 4:.1f}" text-anchor="{ancla}" font-size="12" fill="{TINTA}">{escape(nombre)}</text>')
    return lz.svg(f"Mapa de importancia y rendimiento para {objetivo}")


def bloques_ipma(ds: Dataset, esp: Especificacion, motor: Motor, res: dict, X: np.ndarray) -> list:
    """X: casos × esp.indicadores (sin interacciones ni orden superior)."""
    lo, hi, observados = rangos_de_escala(ds, esp.indicadores, X)
    r = calcular_ipma(motor, res, X, lo, hi)
    c = esp.constructos
    bloques = []
    if r["negativos"]:
        bloques.append(texto("Mapa de importancia-rendimiento: hay preguntas con peso negativo en su constructo. El rendimiento de 0 a 100 deja de leerse bien: "
                             "revise si esas preguntas están redactadas en sentido contrario (y recodifíquelas) antes de usar el mapa.", "aviso"))
    finales = [k for k in range(motor.K) if motor.pred[k] and not motor.suc[k]]
    for k in finales[:MAX_OBJETIVOS]:
        origenes = [o for o in range(motor.K) if o != k and abs(r["total"][k, o]) > 1e-12]
        if not origenes:
            continue
        imp = [float(r["total"][k, o]) for o in origenes]
        ren = [float(r["rendimiento"][o]) for o in origenes]
        im, rm = sum(imp) / len(imp), sum(ren) / len(ren)
        varios = len(origenes) > 1
        filas = [[c[o], imp[j], ren[j]] + ([_cuadrante(imp[j], ren[j], im, rm)] if varios else []) for j, o in enumerate(origenes)]
        orden = sorted(range(len(filas)), key=lambda j: -imp[j])
        notas = [f"Importancia: cuánto sube {c[k]} (en su escala de 0 a 100) por cada punto que sube el constructo; es su efecto total, directo más indirecto, sin estandarizar. "
                 f"Rendimiento: nivel medio del constructo, de 0 (el mínimo de la escala) a 100 (el máximo). El rendimiento de {c[k]} es {r['rendimiento'][k]:.1f}.",
                 "Para mejorar el resultado conviene trabajar primero donde la importancia es alta y el rendimiento bajo."
                 + (" La lectura compara cada constructo con el promedio de los demás." if varios else "")]
        if observados:
            notas.append("Sin etiquetas de valor que digan la escala, se tomaron como extremos el mínimo y el máximo observados en: " + ", ".join(observados) + ".")
        bloques.append(tabla(f"Mapa de importancia-rendimiento (IPMA) para {c[k]}", ["Constructo", "Importancia", "Rendimiento"] + (["Lectura"] if varios else []),
                             [filas[j] for j in orden], notas=notas))
        bloques.append(figura(f"Mapa de importancia-rendimiento para {c[k]}", _mapa([(c[o], imp[j], ren[j]) for j, o in enumerate(origenes)], c[k]),
                              ["Abajo a la derecha queda lo prioritario: mucha importancia y poco rendimiento. Las líneas punteadas son los promedios."] if varios else []))
        # por pregunta: qué aspecto concreto mover
        filas_p = []
        for o in origenes:
            s = motor.cortes[o]
            if s.stop - s.start < 2:
                continue
            for i in range(s.start, s.stop):
                filas_p.append([c[o], esp.indicadores[i], float(r["pesos"][i, o] * r["total"][k, o]), float(r["rendimiento_pregunta"][i])])
        if filas_p:
            filas_p.sort(key=lambda f: -f[2])
            bloques.append(tabla(f"Importancia y rendimiento de cada pregunta para {c[k]}", ["Constructo", "Pregunta", "Importancia", "Rendimiento"], filas_p,
                                 notas=["La importancia de una pregunta es su peso dentro del constructo por la importancia del constructo. Sirve para saber qué aspecto concreto atender primero."]))
    if len(finales) > MAX_OBJETIVOS:
        bloques.append(texto(f"El mapa se muestra para los {MAX_OBJETIVOS} primeros constructos finales del modelo de {len(finales)}.", "aviso"))
    return bloques


def bloques_extra(ds: Dataset, esp: Especificacion, motor: Motor, res: dict, X: np.ndarray) -> list:
    if esp.interacciones or esp.superiores:
        que = "moderación" if esp.interacciones else "constructos de orden superior"
        return [texto(f"La capacidad de predicción (PLSpredict) y el mapa de importancia-rendimiento (IPMA) todavía no están disponibles en modelos con {que}.", "aviso")]
    if not esp.rutas:
        return [texto("La capacidad de predicción y el mapa de importancia-rendimiento necesitan al menos una relación entre constructos.", "aviso")]
    bloques = bloques_prediccion(esp, X)
    try:
        bloques += bloques_ipma(ds, esp, motor, res, X)
    except (np.linalg.LinAlgError, ZeroDivisionError, FloatingPointError):
        bloques.append(texto("No se pudo calcular el mapa de importancia-rendimiento.", "aviso"))
    return bloques
