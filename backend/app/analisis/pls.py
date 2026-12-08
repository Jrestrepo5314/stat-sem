"""PLS-SEM: modelos de rutas por mínimos cuadrados parciales, con remuestreo (bootstrapping).

Implementación propia sobre la matriz de correlaciones de los indicadores (numpy, sin dependencias nuevas),
cotejada contra el paquete `seminr` de R (ver tests/test_pls.py y scripts/validar_pls_seminr.R).

- Medición reflectiva (`A =~ a1 + a2`): modo A. Medición formativa (`A <~ a1 + a2`): modo B.
- Una variable observada que entra en una regresión se trata como constructo de un solo indicador.
- Esquema interno de ponderación por rutas (el habitual); sin regresiones se usa el factorial entre todos
  los constructos, que sirve para revisar solo la medición.
- El signo de un constructo PLS es arbitrario: se orienta para que la suma de sus cargas sea positiva.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from ..almacen import Dataset
from ..formato import p_valor, r, tabla, texto
from .graficos import NOTA_PENDIENTES, figura, svg_pendientes
from ..modelos import BloqueGrafo, Salida

TITULO = "Modelo de rutas PLS-SEM"
MAX_REPLICAS = 5000
MAX_CADENAS = 60          # efectos indirectos específicos que se listan como máximo


class ErrorModelo(ValueError):
    """Un problema del modelo que se le explica al usuario tal cual."""


# ---------------------------------------------------------------- sintaxis

@dataclass
class Especificacion:
    constructos: list[str]                      # en el orden en que se estiman
    bloques: dict[str, list[str]]               # constructo -> indicadores
    modo: dict[str, str]                        # "A" reflectivo, "B" formativo, "U" un solo indicador
    rutas: dict[str, list[str]]                 # explicado -> predictores
    avisos: list[str] = field(default_factory=list)
    interacciones: dict[str, tuple[str, str]] = field(default_factory=dict)   # "X:M" -> (X, M): M modera el efecto de X
    # Orden superior: el constructo -> sus dimensiones. Aquí el «bloque» del constructo superior son los nombres de
    # sus dimensiones (sus puntajes hacen de indicadores) y las dimensiones ya no figuran entre los constructos.
    superiores: dict[str, list[str]] = field(default_factory=dict)
    etapa1: "Especificacion | None" = None      # el modelo de la primera etapa, con las dimensiones en lugar del superior

    @property
    def dimensiones(self) -> set[str]:
        return {d for ds in self.superiores.values() for d in ds}

    @property
    def columnas_datos(self) -> list[str]:
        """Las variables que se leen de los datos."""
        return self.etapa1.indicadores if self.etapa1 else self.indicadores_base

    @property
    def indicadores(self) -> list[str]:
        """Todas las columnas del modelo, incluido el producto de cada interacción (que se calcula, no está en los datos)."""
        return [i for c in self.constructos for i in self.bloques[c]]

    @property
    def indicadores_base(self) -> list[str]:
        return [i for i in self.indicadores if i not in self.interacciones]

    def sin_interacciones(self) -> "Especificacion":
        """El modelo de efectos principales: la primera de las dos etapas de la moderación."""
        fuera = set(self.interacciones)
        rutas = {d: [x for x in ps if x not in fuera] for d, ps in self.rutas.items()}
        return Especificacion([c for c in self.constructos if c not in fuera], {c: v for c, v in self.bloques.items() if c not in fuera},
                              {c: v for c, v in self.modo.items() if c not in fuera}, {d: ps for d, ps in rutas.items() if ps})


def _terminos(texto_der: str) -> list[str]:
    salida = []
    for t in texto_der.split("+"):
        t = t.strip()
        if "*" in t:                            # etiqueta o valor fijado: no aplican en PLS
            t = t.split("*", 1)[1].strip()
        if ":" in t:                            # interacción (moderación): X:M, sin espacios
            t = ":".join(x.strip() for x in t.split(":"))
        if t and t not in salida:
            salida.append(t)
    return salida


def leer_sintaxis(sintaxis: str) -> Especificacion:
    bloques: dict[str, list[str]] = {}
    modo: dict[str, str] = {}
    rutas: dict[str, list[str]] = {}
    avisos: list[str] = []
    for linea in sintaxis.splitlines():
        linea = linea.split("#")[0].strip()
        if not linea:
            continue
        op = next((o for o in ("=~", "<~", "~~", "~") if o in linea), None)
        if op is None:
            raise ErrorModelo(f"No se entiende la línea «{linea}»: falta =~, <~ o ~.")
        izq, der = (x.strip() for x in linea.split(op, 1))
        terminos = _terminos(der)
        if not izq or not terminos:
            raise ErrorModelo(f"La línea «{linea}» está incompleta.")
        if op in ("=~", "<~"):
            if izq in bloques and modo[izq] != ("A" if op == "=~" else "B"):
                raise ErrorModelo(f"El constructo {izq} aparece como reflectivo (=~) y como formativo (<~): elija uno.")
            bloques.setdefault(izq, [])
            bloques[izq] += [t for t in terminos if t not in bloques[izq]]
            modo[izq] = "A" if op == "=~" else "B"
        elif op == "~":
            rutas.setdefault(izq, [])
            rutas[izq] += [t for t in terminos if t not in rutas[izq]]
        elif "Las covarianzas (~~) no se usan en PLS-SEM y se omitieron." not in avisos:
            avisos.append("Las covarianzas (~~) no se usan en PLS-SEM y se omitieron.")
    if not bloques and not rutas:
        raise ErrorModelo("El modelo no tiene constructos ni rutas.")
    # interacciones (X:M): el producto de dos constructos entra como un predictor más
    interacciones: dict[str, tuple[str, str]] = {}
    for dep, preds in rutas.items():
        if ":" in dep:
            raise ErrorModelo(f"Una interacción ({dep}) solo puede ir a la derecha de ~, como predictor.")
        for t in preds:
            if ":" not in t:
                continue
            partes = t.split(":")
            if len(partes) != 2 or not all(partes) or partes[0] == partes[1]:
                raise ErrorModelo(f"No se entiende la interacción «{t}»: se escribe con dos nombres distintos, como X:M.")
            if (partes[1], partes[0]) in interacciones.values():
                raise ErrorModelo(f"La interacción entre {partes[0]} y {partes[1]} está escrita en los dos órdenes: use siempre el mismo.")
            interacciones[t] = (partes[0], partes[1])
            faltan = [x for x in partes if x not in preds]
            if faltan:
                raise ErrorModelo(f"Para estimar la interacción {t} sobre {dep}, {' y '.join(faltan)} también debe"
                                  f"{'n' if len(faltan) > 1 else ''} ir como predictor{'es' if len(faltan) > 1 else ''}: {dep} ~ {partes[0]} + {partes[1]} + {t}")
    superiores = _superiores(bloques, rutas, interacciones)
    # una observada que entra en una regresión es un constructo de un solo indicador
    for nombre in [n for dep, preds in rutas.items() for n in (dep, *preds)] + [x for par in interacciones.values() for x in par]:
        if nombre not in bloques:
            bloques[nombre] = [nombre]
            modo[nombre] = "U"
    for c, inds in bloques.items():
        if modo[c] != "U" and len(inds) == 1:
            modo[c] = "U"
        if c in inds and modo[c] != "U":
            raise ErrorModelo(f"El constructo {c} no puede ser indicador de sí mismo.")
    usados: dict[str, str] = {}
    for c, inds in bloques.items():
        if c in superiores:
            continue
        for i in inds:
            if i in usados:
                raise ErrorModelo(f"El indicador {i} está en dos constructos ({usados[i]} y {c}); en PLS-SEM cada indicador pertenece a uno solo.")
            usados[i] = c
    for dep, preds in rutas.items():
        if dep in preds:
            raise ErrorModelo(f"{dep} no puede explicarse a sí mismo.")
    if not superiores:
        return Especificacion(_orden_causal(list(bloques), rutas), bloques, modo, rutas, avisos, interacciones)
    # Dos etapas (enfoque disjunto; es el two_stage de seminr). Primera: el constructo superior se sustituye por sus
    # dimensiones, que reciben sus flechas. Segunda: los puntajes de las dimensiones son los indicadores del superior.
    dims = {d for ds in superiores.values() for d in ds}
    fuera = set(superiores) | set(interacciones)
    rutas1: dict[str, list[str]] = {}
    for dep, preds in rutas.items():
        for d in superiores.get(dep, [dep]):
            for x in preds:
                for q in superiores.get(x, [x]):
                    if q not in interacciones and q not in rutas1.setdefault(d, []):
                        rutas1[d].append(q)
    rutas1 = {d: ps for d, ps in rutas1.items() if ps}
    b1 = {c: v for c, v in bloques.items() if c not in fuera}
    etapa1 = Especificacion(_orden_causal(list(b1), rutas1), b1, {c: modo[c] for c in b1}, rutas1)
    b2 = {c: v for c, v in bloques.items() if c not in dims}
    return Especificacion(_orden_causal(list(b2), rutas), b2, {c: modo[c] for c in b2}, rutas, avisos, interacciones, superiores, etapa1)


def _superiores(bloques: dict[str, list[str]], rutas: dict[str, list[str]], interacciones: dict[str, tuple[str, str]]) -> dict[str, list[str]]:
    """Constructos de orden superior: los que se miden con otros constructos (G =~ F1 + F2) y no con preguntas."""
    superiores = {}
    for c, inds in bloques.items():
        hechos = [i for i in inds if i in bloques and i != c]
        if not hechos:
            continue
        if len(hechos) < len(inds):
            sueltos = [i for i in inds if i not in hechos]
            raise ErrorModelo(f"{c} mezcla constructos ({', '.join(hechos)}) con preguntas ({', '.join(sueltos)}). Un constructo de orden superior "
                              f"se mide solo con sus dimensiones: forme otra dimensión con esas preguntas o quítelas.")
        if len(inds) < 2:
            raise ErrorModelo(f"{c} tiene una sola dimensión ({inds[0]}): un constructo de orden superior necesita al menos dos.")
        superiores[c] = list(inds)
    dueno: dict[str, str] = {}
    for c, ds in superiores.items():
        for d in ds:
            if d in superiores:
                raise ErrorModelo(f"{d} es a la vez dimensión de {c} y constructo de orden superior: solo se admiten dos niveles.")
            if d in dueno:
                raise ErrorModelo(f"{d} es dimensión de dos constructos ({dueno[d]} y {c}); cada dimensión pertenece a uno solo.")
            dueno[d] = c
    en_rutas = set(rutas) | {x for ps in rutas.values() for x in ps} | {x for par in interacciones.values() for x in par}
    for d, c in dueno.items():
        if d in en_rutas:
            raise ErrorModelo(f"{d} es una dimensión de {c} y no puede tener flechas propias: las relaciones con otros constructos van por {c}. "
                              f"Si quiere estudiar {d} por separado, quítela de {c}.")
    return superiores


def _orden_causal(nombres: list[str], rutas: dict[str, list[str]]) -> list[str]:
    """Orden topológico; si hay un círculo (A explica a B y B a A) el modelo no es estimable por PLS."""
    pendientes = {n: set(rutas.get(n, [])) for n in nombres}
    orden: list[str] = []
    while pendientes:
        libres = [n for n in nombres if n in pendientes and not (pendientes[n] - set(orden))]
        if not libres:
            raise ErrorModelo("Las rutas forman un círculo (" + ", ".join(sorted(pendientes)) + "). PLS-SEM necesita un modelo sin retroalimentación.")
        for n in libres:
            orden.append(n)
            del pendientes[n]
    return orden


# ---------------------------------------------------------------- motor numérico

class Motor:
    """Todo se calcula desde la matriz de correlaciones R de los indicadores, así el remuestreo es barato."""

    def __init__(self, esp: Especificacion, tol: float = 1e-7, max_iter: int = 300):
        self.esp = esp
        self.tol, self.max_iter = tol, max_iter
        self.K = len(esp.constructos)
        self.pos = {c: k for k, c in enumerate(esp.constructos)}
        inicio = 0
        self.cortes: list[slice] = []
        for c in esp.constructos:
            self.cortes.append(slice(inicio, inicio + len(esp.bloques[c])))
            inicio += len(esp.bloques[c])
        self.p = inicio
        self.pred = [[self.pos[x] for x in esp.rutas.get(c, [])] for c in esp.constructos]
        self.suc = [[self.pos[d] for d, ps in esp.rutas.items() if c in ps] for c in esp.constructos]
        self.modoB = [esp.modo[c] == "B" for c in esp.constructos]
        self.sin_rutas = not esp.rutas
        self.pares_ruta = [(self.pos[d], self.pos[x]) for d in esp.constructos for x in esp.rutas.get(d, [])]   # (explicado, predictor)
        self.cadenas = self._cadenas()
        self.pares_htmt = [(a, b) for a in range(self.K) for b in range(a)
                           if esp.modo[esp.constructos[a]] != "B" and esp.modo[esp.constructos[b]] != "B"
                           and esp.constructos[a] not in esp.interacciones and esp.constructos[b] not in esp.interacciones]
        # moderación: (explicado, predictor, moderador, interacción) para cada interacción que entra en una regresión
        self.moderaciones = [(self.pos[d], self.pos[esp.interacciones[t][0]], self.pos[esp.interacciones[t][1]], self.pos[t])
                             for d in esp.constructos for t in esp.rutas.get(d, []) if t in esp.interacciones]
        self.pares_total = sorted({(c[0], c[-1]) for c in self.cadenas} | {(x, d) for d, x in self.pares_ruta})  # (origen, destino)

    def _cadenas(self) -> list[tuple[int, ...]]:
        """Todas las cadenas origen → … → destino con al menos un mediador."""
        salida: list[tuple[int, ...]] = []

        def seguir(camino: tuple[int, ...]):
            for s in self.suc[camino[-1]]:
                nuevo = camino + (s,)
                if len(nuevo) >= 3:
                    salida.append(nuevo)
                seguir(nuevo)

        for k in range(self.K):
            seguir((k,))
        return salida

    # --- algoritmo PLS
    def pesos(self, R: np.ndarray) -> tuple[np.ndarray, int, bool]:
        W = np.zeros((self.p, self.K))
        for k, s in enumerate(self.cortes):
            w = np.ones(s.stop - s.start)
            W[s, k] = w / math.sqrt(w @ R[s, s] @ w)
        convergio = False
        for it in range(1, self.max_iter + 1):
            C = W.T @ R @ W                               # correlaciones entre constructos
            E = np.zeros((self.K, self.K))                # E[j, k]: lo que el constructo j aporta al «vecindario» de k
            if self.sin_rutas:
                E = C - np.diag(np.diag(C))
            else:
                for k in range(self.K):
                    P = self.pred[k]
                    if P:
                        E[P, k] = np.linalg.solve(C[np.ix_(P, P)], C[P, k])
                    for s in self.suc[k]:
                        E[s, k] = C[s, k]
            G = R @ W @ E                                 # covarianza de cada indicador con el vecindario de cada constructo
            Wn = np.zeros_like(W)
            for k, s in enumerate(self.cortes):
                g = G[s, k]
                if s.stop - s.start == 1:
                    w = np.ones(1)
                elif self.modoB[k]:
                    w = np.linalg.solve(R[s, s], g)
                else:
                    w = g
                var = w @ R[s, s] @ w
                if not var > 0:
                    raise ErrorModelo(f"El constructo {self.esp.constructos[k]} quedó sin varianza: revise que esté conectado con otros.")
                Wn[s, k] = w / math.sqrt(var)
            delta = np.abs(Wn - W).sum()
            W = Wn
            if delta < self.tol:
                convergio = True
                break
        # orientación: la suma de las cargas de cada constructo debe ser positiva
        cargas = R @ W
        for k, s in enumerate(self.cortes):
            if cargas[s, k].sum() < 0:
                W[:, k] = -W[:, k]
        return W, it, convergio

    def resolver(self, R: np.ndarray) -> dict:
        W, it, ok = self.pesos(R)
        C = W.T @ R @ W
        cruzadas = R @ W                                  # carga de cada indicador en cada constructo
        B = np.zeros((self.K, self.K))                    # B[explicado, predictor]
        r2 = np.full(self.K, np.nan)
        for k in range(self.K):
            P = self.pred[k]
            if P:
                b = np.linalg.solve(C[np.ix_(P, P)], C[P, k])
                B[k, P] = b
                r2[k] = float(b @ C[P, k])
        total = np.linalg.inv(np.eye(self.K) - B) - np.eye(self.K)      # efectos totales: total[destino, origen]
        return {"W": W, "C": C, "cruzadas": cruzadas, "B": B, "r2": r2, "total": total, "iteraciones": it, "convergio": ok,
                "htmt": self.htmt(R)}

    def htmt(self, R: np.ndarray) -> np.ndarray:
        """Razón heterorrasgo-monorrasgo de las correlaciones, para cada par de constructos reflectivos."""
        A = np.abs(R)
        mono = []
        for s in self.cortes:
            k = s.stop - s.start
            mono.append((A[s, s].sum() - k) / (k * (k - 1)) if k > 1 else 1.0)
        salida = np.full(len(self.pares_htmt), np.nan)
        for i, (a, b) in enumerate(self.pares_htmt):
            den = mono[a] * mono[b]
            if den > 0:
                salida[i] = A[self.cortes[a], self.cortes[b]].mean() / math.sqrt(den)
        return salida

    def vector(self, res: dict) -> np.ndarray:
        """Los estadísticos que se remuestrean, en un solo vector."""
        propias = np.concatenate([res["cruzadas"][s, k] for k, s in enumerate(self.cortes)])
        pesos = np.concatenate([res["W"][s, k] for k, s in enumerate(self.cortes)])
        rutas = np.array([res["B"][d, x] for d, x in self.pares_ruta])
        cadenas = np.array([math.prod(res["B"][c[i + 1], c[i]] for i in range(len(c) - 1)) for c in self.cadenas])
        totales = np.array([res["total"][d, o] for o, d in self.pares_total])
        return np.concatenate([propias, pesos, rutas, cadenas, totales, res["htmt"], res.get("pendientes", np.empty(0))])

    def partes(self, v: np.ndarray) -> dict[str, np.ndarray]:
        cortes, i = {}, 0
        for nombre, n in (("cargas", self.p), ("pesos", self.p), ("rutas", len(self.pares_ruta)),
                          ("cadenas", len(self.cadenas)), ("totales", len(self.pares_total)), ("htmt", len(self.pares_htmt)),
                          ("pendientes", 3 * len(self.moderaciones))):
            cortes[nombre] = v[..., i:i + n]
            i += n
        return cortes


NIVELES = (-1.0, 0.0, 1.0)      # el moderador una desviación típica por debajo, en la media y una por encima


class Estimador:
    """Estima el modelo desde los datos. Con interacciones lo hace en dos etapas (Chin, Marcolin y Newsted; es el
    método two_stage de seminr y el que usa SmartPLS por defecto): primero el modelo de efectos principales, de donde
    salen los puntajes de cada constructo; después el modelo completo, con el producto de los puntajes como un
    predictor más."""

    def __init__(self, esp: Especificacion):
        self.esp = esp
        self.motor = Motor(esp)
        self.previo = Motor(esp.sin_interacciones()) if esp.interacciones else None
        self.columnas = {nombre: i for i, nombre in enumerate(esp.indicadores_base)}
        # orden superior: antes se estima el modelo con las dimensiones y sus puntajes pasan a ser indicadores
        self.dimensiones = Motor(esp.etapa1) if esp.etapa1 else None
        self.datos = {nombre: i for i, nombre in enumerate(esp.columnas_datos)}

    def resolver(self, X: np.ndarray) -> dict:
        """X: casos × columnas_datos. Devuelve el resultado del motor más la matriz R usada (y, con orden superior,
        el resultado de la primera etapa en «etapa1»)."""
        if self.dimensiones is None:
            return self._resolver(X)
        m1, dims = self.dimensiones, self.esp.dimensiones
        X1 = X[:, [self.datos[i] for i in m1.esp.indicadores]]
        R1 = np.corrcoef(X1, rowvar=False)
        res1 = m1.resolver(R1)
        res1["R"] = R1
        puntajes = ((X1 - X1.mean(0)) / X1.std(0)) @ res1["W"]
        X2 = np.column_stack([puntajes[:, m1.pos[i]] if i in dims else X[:, self.datos[i]]
                              for i in self.esp.indicadores_base])
        res = self._resolver(X2)
        res["etapa1"] = res1
        return res

    def vector(self, res: dict) -> np.ndarray:
        """Lo que se remuestrea: los estadísticos del modelo y, con orden superior, también los de la primera etapa."""
        v = self.motor.vector(res)
        return np.concatenate([v, self.dimensiones.vector(res["etapa1"])]) if self.dimensiones else v

    def _resolver(self, X: np.ndarray) -> dict:
        """X: casos × indicadores_base."""
        esp = self.esp
        if self.previo is None:
            R = np.corrcoef(X, rowvar=False)
            res = self.motor.resolver(R)
            res["R"] = R
            return res
        Z = (X - X.mean(0)) / X.std(0)
        orden1 = [self.columnas[i] for i in self.previo.esp.indicadores]
        Z1 = Z[:, orden1]
        R1 = Z1.T @ Z1 / len(Z1)
        W1, _, _ = self.previo.pesos(R1)
        puntajes = Z1 @ W1                                  # media 0 y varianza 1
        pos1 = self.previo.pos
        productos, desv = {}, {}
        for t, (a, b) in esp.interacciones.items():
            productos[t] = puntajes[:, pos1[a]] * puntajes[:, pos1[b]]
            desv[t] = productos[t].std()
        completa = np.column_stack([productos[i] if i in productos else X[:, self.columnas[i]] for i in esp.indicadores])
        R = np.corrcoef(completa, rowvar=False)
        res = self.motor.resolver(R)
        res["R"] = R
        # El coeficiente de la interacción se deja por unidad del producto de los puntajes estandarizados (no del
        # producto vuelto a estandarizar): así se suma directamente al efecto principal. Es la escala de seminr.
        n = len(X)
        for t in esp.interacciones:
            res["B"][:, self.motor.pos[t]] /= desv[t] * math.sqrt((n - 1) / n)
        res["total"] = np.linalg.inv(np.eye(self.motor.K) - res["B"]) - np.eye(self.motor.K)
        # pendientes simples: efecto del predictor sobre el explicado según el nivel del moderador
        pend = []
        for d, x, _m, t in self.motor.moderaciones:
            pend += [res["B"][d, x] + res["B"][d, t] * nivel for nivel in NIVELES]
        res["pendientes"] = np.array(pend)
        return res


def remuestrear(est: "Estimador", X: np.ndarray, replicas: int, semilla: int = 20261207) -> tuple[np.ndarray, int]:
    """Bootstrap de casos con reposición. Devuelve la matriz réplicas × estadísticos y cuántas réplicas sirvieron."""
    rng = np.random.default_rng(semilla)
    n = X.shape[0]
    filas = []
    motor = est.motor
    for _ in range(replicas):
        Xb = X[rng.integers(0, n, n)]
        try:
            with np.errstate(all="ignore"):
                res = est.resolver(Xb)
            if not np.isfinite(res["R"]).all():
                continue
            v = est.vector(res)
        except (np.linalg.LinAlgError, ErrorModelo):
            continue
        if np.isfinite(v[: 2 * motor.p]).all():
            filas.append(v)
    M = np.array(filas) if filas else np.empty((0, 0))
    return M, len(filas)


def _inferencia(est: np.ndarray, M: np.ndarray) -> dict[str, np.ndarray]:
    """Error típico, t, p bilateral (normal) e intervalo percentil del 95 %."""
    if est.size == 0:
        vacio = np.empty(0)
        return {"ee": vacio, "t": vacio, "p": vacio, "inf": vacio, "sup": vacio}
    with np.errstate(all="ignore"):
        ee = np.nanstd(M, axis=0, ddof=1)
        t = np.where(ee > 0, est / ee, np.nan)
        p = 2 * stats.norm.sf(np.abs(t))
        inf, sup = np.nanpercentile(M, [2.5, 97.5], axis=0)
    return {"ee": ee, "t": t, "p": p, "inf": inf, "sup": sup}


# ---------------------------------------------------------------- calidad de la medición

def _fiabilidad(motor: Motor, R: np.ndarray, res: dict) -> dict[str, dict]:
    salida = {}
    for k, c in enumerate(motor.esp.constructos):
        s = motor.cortes[k]
        n_ind = s.stop - s.start
        if motor.esp.modo[c] != "A" or n_ind < 2:
            continue
        S = R[s, s]
        lam = res["cruzadas"][s, k]
        w = res["W"][s, k]
        rbar = (S.sum() - n_ind) / (n_ind * (n_ind - 1))
        alfa = n_ind * rbar / (1 + (n_ind - 1) * rbar)
        cr = lam.sum() ** 2 / (lam.sum() ** 2 + (1 - lam ** 2).sum())
        ww = np.outer(w, w)
        den = w @ (ww - np.diag(np.diag(ww))) @ w
        rho_a = (w @ w) ** 2 * (w @ (S - np.diag(np.diag(S))) @ w) / den if den != 0 else float("nan")
        salida[c] = {"alfa": float(alfa), "rho_a": float(rho_a), "cr": float(cr), "ave": float((lam ** 2).mean())}
    return salida


def _vif(S: np.ndarray) -> np.ndarray:
    try:
        return np.diag(np.linalg.inv(S))
    except np.linalg.LinAlgError:
        return np.full(S.shape[0], np.nan)


def _lectura_fiab(f: dict, n_ind: int) -> str:
    partes = ["confiabilidad adecuada" if f["cr"] >= 0.7 else "confiabilidad baja (CR < 0.70)",
              "validez convergente adecuada" if f["ave"] >= 0.5 else "validez convergente débil (AVE < 0.50)"]
    if f["cr"] > 0.95:
        partes.append("CR por encima de 0.95: puede haber preguntas redundantes")
    if n_ind < 3:
        partes.append("menos de tres ítems")
    t = "; ".join(partes)
    return t[:1].upper() + t[1:]


def _f2_de_la_ruta(motor: Motor, R: np.ndarray, res: dict, d: int, x: int) -> float:
    """f² = (R² con la ruta − R² sin la ruta) / (1 − R² con la ruta), volviendo a estimar el modelo sin esa ruta
    (Hair et al.; es lo que hace seminr). Si al quitarla queda suelto un constructo de varios indicadores, que ya no
    se podría estimar, el R² «sin» sale de los mismos puntajes."""
    esp = motor.esp
    nombres = esp.constructos
    r2 = float(res["r2"][d])
    if not r2 < 1:
        return float("nan")
    otros = [q for q in motor.pred[d] if q != x]
    if not otros:
        return r2 / (1 - r2)
    C = res["C"]
    r2_sin = float(np.linalg.solve(C[np.ix_(otros, otros)], C[otros, d]) @ C[otros, d])
    rutas = {dep: [p for p in preds if not (dep == nombres[d] and p == nombres[x])] for dep, preds in esp.rutas.items()}
    rutas = {dep: preds for dep, preds in rutas.items() if preds}
    conectados = set(rutas) | {p for preds in rutas.values() for p in preds}
    sueltos = set(nombres) - conectados
    if rutas and all(len(esp.bloques[c]) == 1 for c in sueltos):   # un suelto de un solo indicador no estorba la reestimación
        try:
            sin = Motor(Especificacion(nombres, esp.bloques, esp.modo, rutas), motor.tol, motor.max_iter)   # mismo orden: R sigue valiendo
            r2_sin = float(sin.resolver(R)["r2"][d])
        except (ErrorModelo, np.linalg.LinAlgError):
            pass
    return (r2 - r2_sin) / (1 - r2)


def _f2(valor: float, interaccion: bool = False) -> str:
    if interaccion:      # los efectos de moderación son mucho más pequeños: referencias de Kenny (2018)
        return "Sin efecto" if valor < 0.005 else "Pequeño" if valor < 0.01 else "Mediano" if valor < 0.025 else "Grande"
    return "Sin efecto" if valor < 0.02 else "Pequeño" if valor < 0.15 else "Mediano" if valor < 0.35 else "Grande"


def _rotulo(nombre: str) -> str:
    """Una interacción se escribe X:M en la sintaxis y se muestra X × M."""
    return nombre.replace(":", " × ")


def _bloque_moderacion(motor: Motor, res: dict, inf: dict | None) -> list:
    """Pendientes simples: el efecto del predictor cuando el moderador está bajo, en la media y alto."""
    if not motor.moderaciones:
        return []
    c = motor.esp.constructos
    etiquetas = ("bajo (una desviación típica por debajo de la media)", "en la media", "alto (una desviación típica por encima de la media)")
    filas, lecturas, figuras = [], [], []
    for j, (d, x, m, t) in enumerate(motor.moderaciones):
        figuras.append(figura(f"Pendientes simples · {c[x]} → {c[d]} según {c[m]}",
                              svg_pendientes(c[x], c[d], c[m], rectas_pls(res["B"], d, x, m, t), -1.0, 1.0,
                                             f"{c[x]} (desviaciones típicas respecto a su media)", f"{c[d]} esperado (desviaciones típicas)"),
                              [NOTA_PENDIENTES, f"Todo va en puntajes estandarizados: el cero es la media. El eje horizontal recorre {c[x]} "
                               "desde una desviación típica por debajo de su media hasta una por encima."]))
        for q, etiqueta in enumerate(etiquetas):
            i = 3 * j + q
            fila = [f"{c[x]} → {c[d]}", f"{c[m]} {etiqueta}", res["pendientes"][i]]
            if inf:
                z = inf["pendientes"]
                fila += [z["ee"][i], z["t"][i], p_valor(float(z["p"][i])), _ic(z["inf"][i], z["sup"][i])]
            filas.append(fila)
        b3, b1 = res["B"][d, t], res["B"][d, x]
        if inf:
            k = motor.pares_ruta.index((d, t))
            if inf["rutas"]["inf"][k] <= 0 <= inf["rutas"]["sup"][k]:
                lecturas.append(f"No hay evidencia de que {c[m]} cambie el efecto de {c[x]} sobre {c[d]}: el intervalo de la interacción incluye el cero.")
                continue
        como = "más fuerte" if b3 * b1 > 0 else "más débil"
        lecturas.append(f"{c[m]} modera el efecto de {c[x]} sobre {c[d]}: cuanto más alto es {c[m]}, {como} es ese efecto "
                        f"(cambia {b3:+.3f} por cada desviación típica)." + ("" if inf else " Falta el remuestreo para saber si la diferencia es firme."))
    cab = ["Efecto", "Nivel del moderador", "Coeficiente"] + (["Error típ.", "t", "Sig.", "IC 95 %"] if inf else [])
    return [tabla("Moderación (pendientes simples)", cab, filas,
                  notas=["Cada fila es el efecto del predictor sobre el constructo explicado para un nivel del moderador. Si los tres coeficientes se parecen, el moderador no cambia la relación.",
                         "Se estima en dos etapas: primero los puntajes de cada constructo y después su producto como un predictor más."] + lecturas)] + figuras


def rectas_pls(B: np.ndarray, d: int, x: int, m: int, t: int) -> list[tuple[float, float]]:
    """Altura de cada recta de pendientes simples en x = −1 y x = +1, para el moderador bajo, en la media y alto:
    y = (b_x + b_xm · nivel) · x + b_m · nivel. Es el gráfico de SmartPLS y de slope_analysis de seminr."""
    return [(-(B[d, x] + B[d, t] * nivel) + B[d, m] * nivel, (B[d, x] + B[d, t] * nivel) + B[d, m] * nivel) for nivel in NIVELES]


def _ic(inf: float, sup: float) -> str | None:
    if inf is None or sup is None or math.isnan(inf) or math.isnan(sup):
        return None
    return f"[{inf:.3f}; {sup:.3f}]".replace("-0.000", "0.000")


# ---------------------------------------------------------------- procedimiento

def _error(mensaje: str) -> Salida:
    return Salida(titulo=TITULO, procedimiento="sem", bloques=[texto(mensaje, "error")])


def ajustar_pls(ds: Dataset, sintaxis: str, replicas: int = 1000, estandarizado: bool = True, prediccion: bool = False) -> Salida:
    sintaxis = (sintaxis or "").strip()
    if not sintaxis:
        return _error("La sintaxis del modelo está vacía.")
    try:
        esp = leer_sintaxis(sintaxis)
    except ErrorModelo as e:
        return _error(str(e))
    if len(esp.constructos) < 2 and esp.superiores:
        return _error(f"Falta conectar {esp.constructos[0]} con al menos otro constructo (por ejemplo, resultado ~ {esp.constructos[0]}): "
                      "en PLS-SEM un constructo de orden superior se estima apoyándose en los que explica o en los que lo explican.")
    if len(esp.constructos) < 2:
        return _error("PLS-SEM necesita al menos dos constructos: cada uno se estima apoyándose en los que tiene conectados.")
    if esp.rutas:
        sueltos = [c for c in esp.constructos if not esp.rutas.get(c) and not any(c in ps for ps in esp.rutas.values())]
        if sueltos:
            return _error("Constructos sin ninguna flecha hacia otro o desde otro: " + ", ".join(sueltos)
                          + ". En PLS-SEM cada constructo debe estar conectado; añada la ruta o quítelo del modelo.")
    indicadores = esp.columnas_datos
    faltan = [v for v in indicadores if v not in ds.df.columns]
    if faltan:
        return _error(f"Variables observadas que no están en los datos: {', '.join(faltan)}")
    df = ds.perdidos_como_nan(indicadores).apply(pd.to_numeric, errors="coerce")
    n_total = len(df)
    df = df.dropna()
    n = len(df)
    if n < 10:
        return _error(f"Quedan {n} casos completos: son muy pocos para estimar el modelo.")
    constantes = [c for c in indicadores if df[c].std(ddof=0) == 0]
    if constantes:
        return _error("Variables que no varían (todas las respuestas iguales): " + ", ".join(constantes) + ". Quítelas del modelo.")
    X = df[indicadores].to_numpy(float)
    try:
        est = Estimador(esp)
        motor = est.motor
        res = est.resolver(X)
        R = res["R"]
    except ErrorModelo as e:
        return _error(str(e))
    except np.linalg.LinAlgError:
        return _error("No se pudo estimar: hay indicadores o constructos que son combinación exacta de otros (colinealidad perfecta).")

    try:
        replicas = int(replicas)
    except (TypeError, ValueError):
        replicas = 1000
    replicas = max(0, min(replicas, MAX_REPLICAS))
    inf = inf1 = None
    utiles = 0
    m1, res1 = est.dimensiones, res.get("etapa1")
    if replicas:
        M, utiles = remuestrear(est, X, replicas)
        if utiles >= 30:
            v = motor.vector(res)
            rep = motor.partes(M[:, :v.size])
            inf = {k: _inferencia(x, rep[k]) for k, x in motor.partes(v).items()}
            if m1:
                rep1 = m1.partes(M[:, v.size:])
                inf1 = {k: _inferencia(x, rep1[k]) for k, x in m1.partes(m1.vector(res1)).items()}

    bloques: list = []
    resumen = (f"Estimación por mínimos cuadrados parciales (PLS-SEM) con {n} casos completos"
               + (f" de {n_total}" if n != n_total else "") + f". El algoritmo se detuvo en {res['iteraciones']} iteraciones.")
    if inf:
        resumen += (f" Los errores típicos, las pruebas y los intervalos salen de {utiles} remuestreos (bootstrapping)"
                    + (f"; {replicas - utiles} se descartaron porque no se pudieron estimar." if utiles < replicas else "."))
    elif replicas:
        resumen += " No se pudo hacer el remuestreo: la muestra es demasiado pequeña o inestable."
    else:
        resumen += " Sin remuestreo: no hay pruebas de significación. Elija un número de remuestreos para obtenerlas."
    bloques.append(texto(resumen))
    if not res["convergio"]:
        bloques.append(texto("El algoritmo no terminó de estabilizarse en 300 iteraciones: lea los resultados con cautela y revise el modelo.", "aviso"))
    for a in esp.avisos:
        bloques.append(texto(a, "aviso"))
    if n < 10 * max((len(motor.pred[k]) for k in range(motor.K)), default=1):
        bloques.append(texto("La muestra es pequeña para este modelo: una guía habitual pide al menos diez casos por cada flecha que llega al constructo más explicado.", "aviso"))

    if m1:
        partes = "; ".join(f"{c} ({'formativo' if esp.modo[c] == 'B' else 'reflectivo'}) con las dimensiones {', '.join(ds_)}" for c, ds_ in esp.superiores.items())
        bloques.append(texto(f"Constructos de orden superior: {partes}. Se estiman en dos etapas: en la primera cada dimensión se mide con sus preguntas "
                             "y recibe las flechas del constructo superior; en la segunda, los puntajes de las dimensiones hacen de indicadores del constructo superior."))
        bloques += _bloques_medicion(m1, res1["R"], res1, inf1, solo=esp.dimensiones)
    bloques += _bloques_medicion(motor, R, res, inf)
    if esp.rutas:
        bloques += _bloques_estructura(motor, R, res, inf, n)
    bloques += _bloque_ajuste(motor, res, m1)
    if prediccion:
        from . import pls_prediccion
        bloques += pls_prediccion.bloques_extra(ds, esp, motor, res, X)
    bloques.append(_grafo(motor, res, inf, m1, res1, inf1))
    return Salida(titulo=TITULO, procedimiento="sem", bloques=bloques)


def _bloques_medicion(motor: Motor, R: np.ndarray, res: dict, inf: dict | None, solo: set[str] | None = None) -> list:
    """Con «solo» (las dimensiones de un constructo de orden superior) se informa la primera etapa: únicamente esas
    dimensiones, y su validez discriminante entre sí y frente a los demás constructos."""
    esp = motor.esp
    bloques = []
    de = " de las dimensiones (primera etapa)" if solo else ""
    sup = esp.superiores
    # --- cargas y pesos
    filas, debiles, colineales = [], [], []
    for k, c in enumerate(esp.constructos):
        s = motor.cortes[k]
        if esp.modo[c] == "U" or (solo and c not in solo):
            continue
        vif = _vif(R[s, s])
        for j, ind in enumerate(esp.bloques[c]):
            i = s.start + j
            carga, peso = res["cruzadas"][i, k], res["W"][i, k]
            clave = "pesos" if esp.modo[c] == "B" else "cargas"       # en un formativo se prueba el peso
            fila = [c, "Formativo" if esp.modo[c] == "B" else "Reflectivo", ind, carga, peso, vif[j]]
            if inf:
                x = inf[clave]
                fila += [x["ee"][i], x["t"][i], p_valor(float(x["p"][i])), _ic(x["inf"][i], x["sup"][i])]
            filas.append(fila)
            if esp.modo[c] == "A" and abs(carga) < 0.708:
                debiles.append(f"{ind} en {c} ({carga:.2f})")
            if esp.modo[c] == "B" and vif[j] >= 5:
                colineales.append(f"{ind} en {c} (VIF {vif[j]:.1f})")
    if filas:
        cab = ["Constructo", "Medición", "Indicador", "Carga", "Peso", "VIF"]
        notas = ["Carga: correlación del indicador con su constructo; en un constructo reflectivo se espera 0.708 o más (aceptable desde 0.40 si la confiabilidad y la AVE se sostienen).",
                 "Peso: lo que aporta el indicador al formar el constructo; es lo que se lee en un constructo formativo, junto con el VIF (menos de 5; ideal menos de 3)."]
        if inf:
            cab += ["Error típ.", "t", "Sig.", "IC 95 %"]
            notas.append("Error típico, t, significación e intervalo: de la carga en los constructos reflectivos y del peso en los formativos.")
        if sup:
            notas.append("En " + ", ".join(sup) + " los indicadores son sus dimensiones: la carga o el peso dice cuánto representa cada dimensión al constructo de orden superior.")
        bloques.append(tabla("Modelo de medición" + (de if solo else " (cargas y pesos)"), cab, filas, notas=notas))
    if debiles:
        bloques.append(texto("Cargas por debajo de 0.708: " + "; ".join(debiles) + ". Si la confiabilidad compuesta o la AVE del constructo quedan cortas, "
                             "considere retirar esas preguntas (por debajo de 0.40 se retiran siempre).", "aviso"))
    if colineales:
        bloques.append(texto("Indicadores formativos con VIF de 5 o más: " + "; ".join(colineales) + ". Miden casi lo mismo que otros del bloque y sus pesos no son fiables.", "aviso"))

    # --- confiabilidad y validez convergente
    fiab = {c: f for c, f in _fiabilidad(motor, R, res).items() if not solo or c in solo}
    if fiab:
        filas = [[c, len(esp.bloques[c]), f["alfa"], f["rho_a"], f["cr"], f["ave"],
                  _lectura_fiab(f, len(esp.bloques[c])).replace("ítems", "dimensiones" if c in sup else "ítems")] for c, f in fiab.items()]
        notas = ["Referencias habituales: alfa, rho_A y CR entre 0.70 y 0.95; AVE de 0.50 o más.",
                 "rho_A (Dijkstra-Henseler) es la medida de confiabilidad más ajustada en PLS: suele quedar entre el alfa (que se queda corto) y la CR (que se pasa)."]
        otros = [c for c in esp.constructos if c not in fiab and not solo]
        if sup:
            notas.append("En un constructo de orden superior los «ítems» son sus dimensiones.")
        if otros:
            notas.append("No aplica a los constructos formativos ni a los de un solo indicador: " + ", ".join(otros) + ".")
        bloques.append(tabla("Confiabilidad y validez convergente" + de, ["Constructo", "Ítems", "Alfa de Cronbach", "rho_A", "Confiabilidad compuesta (CR)",
                                                                      "Varianza media extraída (AVE)", "Lectura"], filas, notas=notas))

    # --- validez discriminante
    pares = [(i, a, b) for i, (a, b) in enumerate(motor.pares_htmt)
             if not solo or esp.constructos[a] in solo or esp.constructos[b] in solo]
    if pares:
        filas, problemas = [], []
        for i, a, b in pares:
            v = res["htmt"][i]
            fila = [f"{esp.constructos[a]} ↔ {esp.constructos[b]}", v]
            malo = v >= 0.90
            if inf:
                sup = inf["htmt"]["sup"][i]
                fila.append(_ic(inf["htmt"]["inf"][i], sup))
                malo = malo or (not math.isnan(sup) and sup >= 1)
            fila.append("No se distinguen" if malo else "Se distinguen, con reserva (entre 0.85 y 0.90)" if v >= 0.85 else "Se distinguen")
            if malo:
                problemas.append(fila[0])
            filas.append(fila)
        cab = ["Par de constructos", "HTMT"] + (["IC 95 %"] if inf else []) + ["Lectura"]
        notas = ["HTMT: cuánto se parecen dos constructos según las correlaciones entre sus preguntas. Hay validez discriminante por debajo de 0.85 "
                 "(0.90 si los conceptos son cercanos)" + (" y cuando el intervalo no llega a 1." if inf else "."),
                 ("Sin validez discriminante entre: " + "; ".join(problemas) + ". Revise si esos constructos miden cosas distintas."
                  if problemas else "Todos los pares cumplen.")]
        if solo:
            notas.append("Dos dimensiones del mismo constructo de orden superior pueden parecerse bastante sin que sea un problema: miden facetas de lo mismo. "
                         "Lo que importa es que cada una se distinga de los demás constructos.")
        bloques.append(tabla("Validez discriminante" + (de if solo else " (HTMT)"), cab, filas, notas=notas))
    if solo:
        return bloques
    if motor.K >= 2 and fiab:
        cab = ["Constructo"] + [_rotulo(c) for c in esp.constructos]
        filas, problemas = [], []
        for a, ca in enumerate(esp.constructos):
            fila = [_rotulo(ca)]
            for b, cb in enumerate(esp.constructos):
                if b > a:
                    fila.append(None)
                elif a == b:
                    fila.append(math.sqrt(fiab[ca]["ave"]) if ca in fiab else None)
                else:
                    fila.append(float(res["C"][a, b]))
                    raices = [math.sqrt(fiab[x]["ave"]) for x in (ca, cb) if x in fiab]
                    if raices and abs(res["C"][a, b]) >= min(raices):
                        problemas.append(f"{ca} y {cb}")
            filas.append(fila)
        bloques.append(tabla("Validez discriminante (criterio de Fornell-Larcker)", cab, filas,
                             notas=["En la diagonal, la raíz cuadrada de la AVE; debajo, las correlaciones entre constructos. Cada valor de la diagonal debe superar "
                                    "las correlaciones de su fila y de su columna. Hoy se prefiere el HTMT, que detecta mejor los problemas.",
                                    ("No se cumple entre: " + "; ".join(problemas) + "." if problemas else "Se cumple para todos los pares de constructos.")]))
    # --- cargas cruzadas
    multi = [k for k, c in enumerate(esp.constructos) if esp.modo[c] != "U"]
    if len(multi) >= 2:
        filas = []
        for k in multi:
            for j, ind in enumerate(esp.bloques[esp.constructos[k]]):
                filas.append([ind] + [float(res["cruzadas"][motor.cortes[k].start + j, q]) for q in range(motor.K)])
        bloques.append(tabla("Cargas cruzadas", ["Indicador"] + [_rotulo(c) for c in esp.constructos], filas,
                             notas=["Cada pregunta debe cargar más en su propio constructo que en los demás."]))
    return bloques


def _bloques_estructura(motor: Motor, R: np.ndarray, res: dict, inf: dict | None, n: int) -> list:
    esp = motor.esp
    nombres = [_rotulo(c) for c in esp.constructos]
    C, B = res["C"], res["B"]
    bloques = []
    # --- rutas
    filas, vif_altos = [], []
    for i, (d, x) in enumerate(motor.pares_ruta):
        P = motor.pred[d]
        vif = _vif(C[np.ix_(P, P)])[P.index(x)] if len(P) > 1 else 1.0
        f2 = _f2_de_la_ruta(motor, R, res, d, x)
        fila = [f"{nombres[x]} → {nombres[d]}", B[d, x]]
        if inf:
            q = inf["rutas"]
            fila += [q["ee"][i], q["t"][i], p_valor(float(q["p"][i])), _ic(q["inf"][i], q["sup"][i])]
        fila += [f2, _f2(f2, esp.constructos[x] in esp.interacciones) if not math.isnan(f2) else None, vif]
        filas.append(fila)
        if vif >= 5:
            vif_altos.append(f"{nombres[x]} → {nombres[d]} (VIF {vif:.1f})")
    cab = ["Ruta", "Coeficiente"] + (["Error típ.", "t", "Sig.", "IC 95 %"] if inf else []) + ["f²", "Tamaño del efecto", "VIF"]
    notas = (["Una interacción (X × M) dice cuánto cambia el efecto de X por cada desviación típica que sube M; el efecto de X que aparece en su propia fila es el que tiene cuando M está en la media. "
              "Para una interacción el f² se lee con otra vara: 0.005 pequeño, 0.01 mediano, 0.025 grande."]
             if motor.moderaciones else [])
    notas = notas + ["Coeficientes estandarizados: van de −1 a 1 y se comparan entre sí."
             + (" Una ruta se sostiene cuando la significación es menor de 0.05 y el intervalo no incluye el cero." if inf else ""),
             "f²: cuánto baja el R cuadrado si se quita esa ruta y se vuelve a estimar el modelo (0.02 pequeño, 0.15 mediano, 0.35 grande). VIF por debajo de 5 (ideal menos de 3): los predictores no se pisan entre sí."]
    bloques.append(tabla("Modelo estructural (coeficientes de ruta)", cab, filas, notas=notas))
    bloques += _bloque_moderacion(motor, res, inf)
    if vif_altos:
        bloques.append(texto("Predictores con VIF de 5 o más: " + "; ".join(vif_altos) + ". Están tan relacionados entre sí que sus coeficientes no son fiables.", "aviso"))
    # --- R cuadrado
    filas = []
    for k, c in enumerate(nombres):
        if motor.pred[k]:
            r2 = float(res["r2"][k])
            kp = len(motor.pred[k])
            aj = 1 - (1 - r2) * (n - 1) / (n - kp - 1) if n - kp - 1 > 0 else float("nan")
            filas.append([c, r2, aj, "Débil" if r2 < 0.50 else "Moderado" if r2 < 0.75 else "Sustancial"])
    bloques.append(tabla("R cuadrado de los constructos explicados", ["Constructo", "R cuadrado", "R cuadrado ajustado", "Lectura"], filas,
                         notas=["Proporción de la varianza que explican sus predictores. Orientación habitual en PLS-SEM: 0.25 débil, 0.50 moderado, 0.75 sustancial; "
                                "en estudios de comportamiento, valores de 0.20 ya se consideran altos."]))
    # --- efectos indirectos
    if motor.cadenas:
        orden = sorted(range(len(motor.cadenas)), key=lambda i: (len(motor.cadenas[i]), motor.cadenas[i]))[:MAX_CADENAS]
        est = motor.partes(motor.vector(res))["cadenas"]
        filas = []
        for i in orden:
            cad = motor.cadenas[i]
            fila = [" → ".join(nombres[q] for q in cad), est[i]]
            if inf:
                q = inf["cadenas"]
                sig = not (q["inf"][i] <= 0 <= q["sup"][i])
                directo = B[cad[-1], cad[0]]
                hay_directo = cad[0] in motor.pred[cad[-1]]
                lectura = ("Sin efecto indirecto" if not sig else "Mediación parcial" if hay_directo and _ruta_sig(motor, inf, cad[-1], cad[0])
                           else "Mediación total (la ruta directa no es significativa)" if hay_directo
                           else "Efecto indirecto; añada la ruta directa para saber si la mediación es total o parcial")
                fila += [q["ee"][i], q["t"][i], p_valor(float(q["p"][i])), _ic(q["inf"][i], q["sup"][i]), directo if hay_directo else None, lectura]
            filas.append(fila)
        cab = ["Cadena", "Efecto indirecto"] + (["Error típ.", "t", "Sig.", "IC 95 %", "Efecto directo", "Lectura"] if inf else [])
        notas = ["Efecto indirecto: producto de los coeficientes a lo largo de la cadena."
                 + (" Se da por cierto cuando el intervalo del remuestreo no incluye el cero; es la prueba recomendada para la mediación." if inf else "")]
        if len(motor.cadenas) > MAX_CADENAS:
            notas.append(f"Se muestran las {MAX_CADENAS} cadenas más cortas de {len(motor.cadenas)}.")
        bloques.append(tabla("Efectos indirectos específicos (mediación)", cab, filas, notas=notas))
        est_t = motor.partes(motor.vector(res))["totales"]
        filas = []
        for i, (o, d) in enumerate(motor.pares_total):
            directo = B[d, o] if o in motor.pred[d] else 0.0
            hay_cadena = any(c[0] == o and c[-1] == d for c in motor.cadenas)
            fila = [f"{nombres[o]} → {nombres[d]}", directo if o in motor.pred[d] else None, est_t[i] - directo if hay_cadena else None, est_t[i]]
            if inf:
                q = inf["totales"]
                fila += [q["ee"][i], q["t"][i], p_valor(float(q["p"][i])), _ic(q["inf"][i], q["sup"][i])]
            filas.append(fila)
        bloques.append(tabla("Efectos totales", ["Relación", "Directo", "Indirecto", "Total"] + (["Error típ.", "t", "Sig.", "IC 95 %"] if inf else []), filas,
                             notas=["Total = directo + suma de todos los indirectos." + (" El error típico, la prueba y el intervalo son los del efecto total." if inf else "")]))
    return bloques


def correlaciones_implicadas(motor: Motor, res: dict, saturado: bool) -> np.ndarray:
    """Correlaciones entre los indicadores que el modelo reproduce (modelo de compuestos, como en cSEM): dentro de
    cada constructo, las observadas; entre dos constructos, carga × correlación entre constructos × carga. En el
    modelo saturado esa correlación es la observada; en el estimado, la que se deduce de las flechas dibujadas."""
    K, C, B = motor.K, res["C"], res["B"]
    if saturado:
        Ci = C
    else:
        Ci = np.eye(K)
        for k in range(K):                      # los constructos vienen en orden causal
            P = motor.pred[k]
            for j in range(k):
                Q = motor.pred[j]
                Ci[k, j] = Ci[j, k] = (B[k, P] @ Ci[P, j]) if P else (B[j, Q] @ Ci[Q, k]) if Q else C[k, j]
    L = res["cruzadas"]
    S = res["R"].copy()
    for a, sa in enumerate(motor.cortes):
        for b, sb in enumerate(motor.cortes):
            if a != b:
                S[sa, sb] = np.outer(L[sa, a], L[sb, b]) * Ci[a, b]
    return S


def ajuste_global(motor: Motor, res: dict) -> dict[str, dict[str, float]]:
    """SRMR y d_ULS del modelo saturado y del estimado (Henseler et al., 2014; Dijkstra y Henseler, 2015)."""
    R = res["R"]
    tri = np.tril_indices(len(R))
    salida = {}
    for caso in ("saturado", "estimado"):
        D = R - correlaciones_implicadas(motor, res, caso == "saturado")
        salida[caso] = {"srmr": float(np.sqrt((D[tri] ** 2).mean())), "d_uls": float(0.5 * (D ** 2).sum())}
    return salida


def _lectura_srmr(v: float) -> str:
    return "Buen ajuste" if v < 0.08 else "Ajuste aceptable" if v < 0.10 else "Ajuste insuficiente"


def _bloque_ajuste(motor: Motor, res: dict, m1: Motor | None) -> list:
    esp = motor.esp
    if esp.interacciones or m1:
        que = "moderación (X × M)" if esp.interacciones else "constructos de orden superior"
        return [texto(f"Ajuste global (SRMR): no se calcula en modelos con {que}, porque no hay una forma aceptada de hacerlo cuando el modelo se estima en dos etapas. "
                      "Valore el modelo con la medición, los R cuadrado y las rutas.")]
    a = ajuste_global(motor, res)
    filas = [["Saturado (los constructos se relacionan libremente)", a["saturado"]["srmr"], a["saturado"]["d_uls"], _lectura_srmr(a["saturado"]["srmr"])]]
    if esp.rutas:
        filas.append(["Estimado (solo con las flechas dibujadas)", a["estimado"]["srmr"], a["estimado"]["d_uls"], _lectura_srmr(a["estimado"]["srmr"])])
    notas = ["SRMR: diferencia promedio entre las correlaciones observadas en los datos y las que el modelo reproduce. Cuanto más cerca de cero, mejor: "
             "por debajo de 0.08 el ajuste es bueno; hasta 0.10 se acepta con reservas.",
             "El modelo saturado valora la medición (cómo las preguntas forman cada constructo); el estimado valora además las flechas. "
             "Informe el SRMR del modelo estimado."]
    if esp.rutas and a["estimado"]["srmr"] - a["saturado"]["srmr"] >= 0.02 and a["estimado"]["srmr"] >= 0.08:
        notas.append("El estimado ajusta bastante peor que el saturado: puede faltar alguna flecha entre constructos. Revise si la teoría justifica añadirla.")
    notas.append("d_ULS: la misma diferencia medida de otra forma (suma de las diferencias al cuadrado); no tiene un valor de corte y sirve para comparar modelos con los mismos datos. "
                 "En PLS-SEM el ajuste global es un apoyo: la decisión sobre el modelo se toma con la medición, los R cuadrado y las rutas.")
    return [tabla("Ajuste global del modelo", ["Modelo", "SRMR", "d_ULS", "Lectura"], filas, notas=notas)]


def _ruta_sig(motor: Motor, inf: dict, d: int, x: int) -> bool:
    i = motor.pares_ruta.index((d, x))
    return not (inf["rutas"]["inf"][i] <= 0 <= inf["rutas"]["sup"][i])


def _grafo(motor: Motor, res: dict, inf: dict | None, m1: Motor | None = None, res1: dict | None = None, inf1: dict | None = None) -> BloqueGrafo:
    esp = motor.esp
    nodos, aristas = [], []
    dims = esp.dimensiones
    for k, c in enumerate(esp.constructos):
        if esp.bloques[c] == [c]:                          # una observada que entra directo en las rutas
            nodos.append({"id": c, "tipo": "observada"})
            continue
        nodos.append({"id": c, "tipo": "latente"})
        formativo = esp.modo[c] == "B"
        clave = "pesos" if formativo else "cargas"
        for j, ind in enumerate(esp.bloques[c]):
            i = motor.cortes[k].start + j
            nodos.append({"id": ind, "tipo": "latente" if ind in dims else "observada"})
            valor = res["W"][i, k] if formativo else res["cruzadas"][i, k]
            aristas.append({"id": f"c{i}", "origen": c, "destino": ind, "tipo": "carga", "valor": r(float(valor), 3),
                            "p": r(float(inf[clave]["p"][i]), 3) if inf else None})
            if ind in dims:                                # la dimensión con sus preguntas, de la primera etapa
                q = m1.pos[ind]
                formativa = m1.esp.modo[ind] == "B"
                for j1, item in enumerate(m1.esp.bloques[ind]):
                    i1 = m1.cortes[q].start + j1
                    nodos.append({"id": item, "tipo": "observada"})
                    valor = res1["W"][i1, q] if formativa else res1["cruzadas"][i1, q]
                    aristas.append({"id": f"d{i1}", "origen": ind, "destino": item, "tipo": "carga", "valor": r(float(valor), 3),
                                    "p": r(float(inf1["pesos" if formativa else "cargas"]["p"][i1]), 3) if inf1 else None})
    for i, (d, x) in enumerate(motor.pares_ruta):
        aristas.append({"id": f"r{i}", "origen": esp.constructos[x], "destino": esp.constructos[d], "tipo": "regresion",
                        "valor": r(float(res["B"][d, x]), 3), "p": r(float(inf["rutas"]["p"][i]), 3) if inf else None})
    return BloqueGrafo(titulo="Diagrama de rutas (PLS-SEM)", nodos=nodos, aristas=aristas)
