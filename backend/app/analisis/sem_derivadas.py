"""SEM por covarianzas: índices de modificación y estimación robusta (Satorra-Bentler).

semopy estima el modelo; aquí se reconstruye su covarianza implicada, Σ = F (I − B)⁻¹ Ψ (I − B)⁻ᵀ Fᵀ, con sus
derivadas respecto de cada parámetro, que es lo que hace falta para:

- Índices de modificación: prueba de puntuación (multiplicador de Lagrange) de cada parámetro que el modelo deja
  en cero: cuánto bajaría el chi-cuadrado si se liberara, y cuánto valdría (cambio esperado).
- Estimación robusta ante respuestas que no siguen la curva normal: errores típicos «sándwich» y chi-cuadrado
  escalado de Satorra-Bentler, con CFI, TLI y RMSEA robustos (es el estimador MLM de lavaan).

Cotejado contra lavaan (scripts/validar_mi_robusto.R, tests/test_mi_robusto.py).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from ..formato import p_valor, tabla, texto

UMBRAL_MI = 3.84            # chi-cuadrado con un grado de libertad al 5 %
MAX_MI = 20
MAX_VARIABLES = 70          # la corrección robusta trabaja con matrices del orden de p²/2 × p²/2


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


class ModeloLineal:
    """El modelo ya estimado, como matrices. `est` es la tabla de semopy (lval, op, rval, Estimate, Std. Err):
    «~» es una flecha (también las cargas: indicador ~ constructo) y «~~» una varianza o covarianza."""

    def __init__(self, est: pd.DataFrame, observadas: list[str], S: np.ndarray, n: int):
        self.observadas = list(observadas)
        self.S, self.n = np.asarray(S, float), int(n)
        otros = [v for col in ("lval", "rval") for v in est[col] if v not in self.observadas]
        self.nombres = self.observadas + list(dict.fromkeys(otros))
        self.pos = {v: i for i, v in enumerate(self.nombres)}
        self.p, self.m = len(self.observadas), len(self.nombres)
        self.latentes = set(self.nombres[self.p:])
        self.B, self.Psi = np.zeros((self.m, self.m)), np.zeros((self.m, self.m))
        self.libres: list[tuple[str, int, int]] = []          # ("B" | "P", i, j) de cada parámetro estimado
        self.fila: list[int] = []                              # su fila en la tabla de estimaciones
        con_varianza = set()
        for k, (_, f) in enumerate(est.iterrows()):
            i, j, v = self.pos[f["lval"]], self.pos[f["rval"]], _num(f["Estimate"])
            if f["op"] == "~":
                self.B[i, j] = v
                tipo = "B"
            elif f["op"] == "~~":
                self.Psi[i, j] = self.Psi[j, i] = v
                tipo = "P"
                if i == j:
                    con_varianza.add(i)
            else:
                continue
            if not math.isnan(_num(f.get("Std. Err"))):
                self.libres.append((tipo, i, j))
                self.fila.append(k)
        # las observadas que solo explican (sin varianza en la tabla) quedan fijas en sus valores muestrales
        self.fijas = [i for i in range(self.p) if i not in con_varianza]
        for a in self.fijas:
            for b in self.fijas:
                self.Psi[a, b] = self.S[a, b]
        self.A = np.linalg.inv(np.eye(self.m) - self.B)
        self.Fa = self.A[: self.p]                             # filas de las observadas
        self.cov_todas = self.A @ self.Psi @ self.A.T          # covarianza implicada de todas las variables
        self.sigma = self.cov_todas[: self.p, : self.p]
        self.W = np.linalg.inv(self.sigma)
        self.q = len(self.libres)
        self.gl = self.p * (self.p + 1) // 2 - self.q - len(self.fijas) * (len(self.fijas) + 1) // 2

    # --- derivadas de Σ
    def derivada(self, tipo: str, i: int, j: int) -> np.ndarray:
        if tipo == "B":
            x = np.outer(self.Fa[:, i], (self.A @ self.Psi @ self.Fa.T)[j])
            return x + x.T
        x = np.outer(self.Fa[:, i], self.Fa[:, j])
        return x if i == j else x + x.T

    def _fijos(self) -> list[tuple[str, int, int]]:
        """Varianzas y covarianzas de las observadas fijas en sus valores muestrales: no se informan, pero se estiman."""
        return [("P", a, b) for k, a in enumerate(self.fijas) for b in self.fijas[: k + 1]]

    def _info(self, derivadas: list[np.ndarray]) -> np.ndarray:
        """Información esperada por caso: ½ tr(W dΣa W dΣb)."""
        H = [self.W @ d @ self.W for d in derivadas]
        return np.array([[0.5 * float(np.sum(Ha * db)) for db in derivadas] for Ha in H])

    @property
    def chi2(self) -> float:
        _, logdet = np.linalg.slogdet(self.sigma)
        _, logdet_s = np.linalg.slogdet(self.S)
        return self.n * float(logdet - logdet_s + np.trace(self.S @ self.W) - self.p)

    # --- índices de modificación
    def candidatos(self) -> list[tuple[str, int, int, str, str]]:
        """Parámetros que el modelo deja en cero y tendría sentido liberar: (tipo, i, j, clase, rótulo)."""
        N, B, Psi = self.nombres, self.B, self.Psi
        lat = [self.pos[v] for v in self.nombres[self.p:]]
        indicador = {i: [l for l in lat if B[i, l] != 0] for i in range(self.p)}
        inds = [i for i in range(self.p) if indicador[i]]
        salida = []
        for l in lat:                                           # cargas cruzadas
            if not any(B[i, l] != 0 for i in inds):
                continue                                        # solo constructos medidos con preguntas
            for i in inds:
                if B[i, l] == 0:
                    salida.append(("B", i, l, "carga", f"{N[l]} =~ {N[i]}"))
        for a in range(len(inds)):                              # errores correlacionados entre preguntas
            for b in range(a):
                i, j = inds[a], inds[b]
                if Psi[i, j] == 0:
                    salida.append(("P", i, j, "error", f"{N[j]} ~~ {N[i]}"))
        alcanza = np.linalg.matrix_power(np.eye(self.m) + (B != 0), self.m) > 0     # alcanza[i, j]: j llega a i
        for a in lat:                                           # relaciones entre constructos
            for b in lat:
                if a == b or B[a, b] != 0 or B[b, a] != 0:
                    continue
                if not alcanza[b, a]:                           # b → a no cierra un círculo
                    salida.append(("B", a, b, "regresion", f"{N[a]} ~ {N[b]}"))
                if a < b and Psi[a, b] == 0 and not alcanza[a, b] and not alcanza[b, a]:
                    salida.append(("P", a, b, "covarianza", f"{N[a]} ~~ {N[b]}"))
        return salida

    def indices_modificacion(self) -> list[dict]:
        d_libres = [self.derivada(*x) for x in self.libres + self._fijos()]
        I_bb = self._info(d_libres)
        I_bb_inv = np.linalg.pinv(I_bb)
        R = self.W @ (self.S - self.sigma) @ self.W
        Wd = [self.W @ d @ self.W for d in d_libres]
        desv = np.sqrt(np.clip(np.diag(self.cov_todas), 0, None))
        salida = []
        for tipo, i, j, clase, rotulo in self.candidatos():
            d = self.derivada(tipo, i, j)
            g = 0.5 * float(np.sum(R * d))                      # puntuación por caso
            I_ab = np.array([0.5 * float(np.sum(w * d)) for w in Wd])
            v = 0.5 * float(np.sum((self.W @ d @ self.W) * d)) - float(I_ab @ I_bb_inv @ I_ab)
            if not v > 1e-12:
                continue
            epc = g / v
            if tipo == "B":
                est = epc * desv[j] / desv[i] if desv[i] > 0 else float("nan")
            else:                                                # como lavaan: correlación entre las partes sin explicar
                den = math.sqrt(self.Psi[i, i] * self.Psi[j, j]) if self.Psi[i, i] > 0 and self.Psi[j, j] > 0 else 0.0
                est = epc / den if den > 0 else float("nan")
            salida.append({"rotulo": rotulo, "clase": clase, "mi": self.n * g * g / v, "epc": epc, "sepc": est,
                           "a": self.nombres[i], "b": self.nombres[j]})
        return salida

    # --- estimación robusta
    def robusto(self, X: np.ndarray) -> dict:
        """Errores típicos sándwich y chi-cuadrado escalado de Satorra-Bentler. X: casos × observadas."""
        p, n = self.p, self.n
        I, J = np.tril_indices(p)
        Z = X - X.mean(0)
        M = Z[:, I] * Z[:, J]
        M = M - M.mean(0)
        Gamma = M.T @ M / n                                     # covarianza asintótica de las varianzas y covarianzas muestrales
        doble = np.where(I == J, 1.0, 2.0)

        def pesada(d: np.ndarray, W: np.ndarray) -> np.ndarray:  # V·vech(dΣ), con V = ½ Dᵀ(W⊗W)D
            return (0.5 * (W @ d @ W))[I, J] * doble

        def traza_v_gamma(W: np.ndarray) -> float:
            f = np.where(I == J, 0.5, 1.0)
            V = np.outer(f, f) * (W[np.ix_(I, I)] * W[np.ix_(J, J)] + W[np.ix_(I, J)] * W[np.ix_(J, I)])
            return float(np.sum(V * Gamma))

        def factor(derivadas: list[np.ndarray], W: np.ndarray, gl: int) -> tuple[float, np.ndarray, np.ndarray]:
            D = np.column_stack([d[I, J] for d in derivadas])
            G = np.column_stack([pesada(d, W) for d in derivadas])
            E = np.linalg.inv(D.T @ G)
            medio = G.T @ Gamma @ G
            return (traza_v_gamma(W) - float(np.sum(E * medio))) / gl, E, medio

        derivadas = [self.derivada(*x) for x in self.libres + self._fijos()]
        c, E, medio = factor(derivadas, self.W, self.gl)
        cov = E @ medio @ E / n
        ee = np.sqrt(np.clip(np.diag(cov), 0, None))[: self.q]
        # modelo de independencia, para los índices incrementales
        s = np.diag(self.S)
        base = []
        for a in range(p):
            d = np.zeros((p, p))
            d[a, a] = 1.0
            base.append(d)
        gl0 = p * (p - 1) // 2
        c0, _, _ = factor(base, np.diag(1 / s), gl0)
        chi0 = n * float(np.sum(np.log(s)) - np.linalg.slogdet(self.S)[1])
        chi, gl = self.chi2, self.gl
        exceso, exceso0 = max(chi - c * gl, 0.0), max(chi0 - c0 * gl0, 0.0)
        return {"ee": ee, "factor": c, "chi2": chi, "chi2_escalado": chi / c, "gl": gl, "p": float(stats.chi2.sf(chi / c, gl)),
                "cfi": 1 - exceso / max(exceso0, exceso, 1e-300),
                "tli": 1 - ((chi - c * gl) * gl0) / ((chi0 - c0 * gl0) * gl) if gl > 0 and chi0 - c0 * gl0 > 0 else float("nan"),
                "rmsea": math.sqrt(exceso / (n * gl)) if gl > 0 else float("nan"),
                "factor_base": c0, "chi2_base": chi0, "gl_base": gl0}


# ---------------------------------------------------------------- bloques de salida

_CLASE = {"carga": "Carga cruzada", "error": "Errores correlacionados", "regresion": "Relación nueva", "covarianza": "Covarianza nueva"}


def _en_palabras(x: dict) -> str:
    if x["clase"] == "carga":
        return f"La pregunta {x['a']} también mide {x['b']}"
    if x["clase"] == "error":
        return f"{x['b']} y {x['a']} comparten algo que su constructo no recoge"
    if x["clase"] == "regresion":
        return f"{x['b']} influye en {x['a']}"
    return f"{x['a']} y {x['b']} se mueven juntos por algo fuera del modelo"


def bloques_modificacion(modelo: ModeloLineal) -> list:
    todos = sorted(modelo.indices_modificacion(), key=lambda x: -x["mi"])
    altos = [x for x in todos if x["mi"] >= UMBRAL_MI]
    if not altos:
        return [texto("Índices de modificación: ninguno llega a 3.84. No hay un cambio puntual (una carga cruzada, dos errores correlacionados o una relación nueva) "
                      "que mejore el ajuste de forma apreciable.")]
    filas = [[x["rotulo"], _CLASE[x["clase"]], x["mi"], x["epc"], x["sepc"], _en_palabras(x)] for x in altos[:MAX_MI]]
    notas = ["Índice de modificación: cuánto bajaría, aproximadamente, el chi-cuadrado si se añadiera ese parámetro al modelo. Por encima de 3.84 la mejora sería significativa; "
             "por encima de 10 ya es considerable. Cambio esperado: el valor que tomaría el parámetro (y su versión estandarizada).",
             "Úselos como pistas, no como recetas: añada un cambio solo si tiene sentido teórico, de uno en uno, y vuelva a estimar. "
             "Ajustar el modelo a punta de índices lo acomoda a esta muestra y deja de ser una prueba de la teoría."]
    if len(altos) > MAX_MI:
        notas.append(f"Se muestran los {MAX_MI} más altos de {len(altos)} que superan 3.84.")
    return [tabla("Índices de modificación", ["Parámetro que se añadiría", "Qué es", "Índice de modificación", "Cambio esperado", "Cambio esperado estandarizado", "En palabras"],
                  filas, notas=notas)]


def aplicar_robusto(est: pd.DataFrame, modelo: ModeloLineal, r: dict) -> pd.DataFrame:
    """Sustituye en la tabla de estimaciones los errores típicos, z y p por los robustos."""
    est = est.copy()
    for col in ("Std. Err", "z-value", "p-value"):
        est[col] = est[col].astype(object)
    for k, fila in enumerate(modelo.fila):
        ee = float(r["ee"][k])
        if not ee > 0:
            continue
        z = _num(est.iloc[fila]["Estimate"]) / ee
        est.iat[fila, est.columns.get_loc("Std. Err")] = ee
        est.iat[fila, est.columns.get_loc("z-value")] = z
        est.iat[fila, est.columns.get_loc("p-value")] = float(2 * stats.norm.sf(abs(z)))
    return est


def filas_ajuste_robusto(r: dict) -> list[list]:
    return [["Chi-cuadrado robusto (Satorra-Bentler)", r["chi2_escalado"]], ["Factor de corrección", r["factor"]],
            ["Sig. (chi-cuadrado robusto)", p_valor(r["p"])], ["CFI robusto", r["cfi"]], ["TLI robusto", r["tli"]], ["RMSEA robusto", r["rmsea"]]]
