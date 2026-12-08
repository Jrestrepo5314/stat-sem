"""Análisis multigrupo: ¿el modelo funciona igual en varios grupos (hombres y mujeres, áreas, países)?

Antes de comparar relaciones entre grupos hay que saber si el cuestionario mide lo mismo en todos: la invarianza de
medida. Cada método tiene su procedimiento:

- SEM por covarianzas: análisis factorial confirmatorio multigrupo por máxima verosimilitud, con cuatro niveles
  anidados (configural, métrica, escalar y estricta). Implementación propia, cotejada contra lavaan.
- PLS-SEM: MICOM (Henseler, Ringle y Sarstedt, 2016) y prueba de permutación de las diferencias entre rutas
  (Chin y Dibbern, 2010). Cotejado contra cSEM.

Referencia externa: scripts/validar_multigrupo.R y tests/test_multigrupo.py.
"""
from __future__ import annotations

import itertools
import math
import warnings

import numpy as np
import pandas as pd
import semopy
from scipy import optimize, stats

from ..almacen import Dataset
from ..formato import p_valor, tabla, texto
from . import pls

MIN_CASOS = 20            # por grupo
MAX_GRUPOS = 6
MAX_GRUPOS_PLS = 4        # en PLS todo se hace por parejas de grupos: con más de cuatro la salida no se puede leer
NIVELES = ("configural", "metrica", "escalar", "estricta")


class ErrorGrupos(ValueError):
    pass


def _rotulo_grupo(ds: Dataset, grupo: str, valor) -> str:
    """La etiqueta del valor si la tiene («Mujer»); si no, el valor («2»)."""
    clave = str(int(valor)) if isinstance(valor, (float, np.floating)) and float(valor).is_integer() else str(valor)
    try:
        return ds.variable(grupo).etiquetas_valores.get(clave) or clave
    except KeyError:
        return clave


def separar(ds: Dataset, grupo: str, columnas: list[str]) -> dict[str, pd.DataFrame]:
    """Casos completos de cada grupo, con el rótulo del valor como nombre."""
    if grupo not in ds.df.columns:
        raise ErrorGrupos(f"La variable de grupo «{grupo}» no está en los datos.")
    if grupo in columnas:
        raise ErrorGrupos(f"«{grupo}» ya forma parte del modelo: elija otra variable para formar los grupos.")
    df = ds.perdidos_como_nan(columnas + [grupo])
    df[columnas] = df[columnas].apply(pd.to_numeric, errors="coerce")
    df = df.dropna()
    valores = sorted(df[grupo].unique(), key=lambda v: (isinstance(v, str), v))
    if len(valores) < 2:
        raise ErrorGrupos(f"«{grupo}» tiene un solo valor entre los casos completos: no hay grupos que comparar.")
    if len(valores) > MAX_GRUPOS:
        raise ErrorGrupos(f"«{grupo}» tiene {len(valores)} valores distintos. Para comparar grupos use una variable con pocas categorías "
                          f"(hasta {MAX_GRUPOS}); si es una medida continua, recodifíquela primero en tramos.")
    grupos = {_rotulo_grupo(ds, grupo, v): df.loc[df[grupo] == v, columnas].reset_index(drop=True) for v in valores}
    chicos = [f"{g} ({len(d)})" for g, d in grupos.items() if len(d) < MIN_CASOS]
    if chicos:
        raise ErrorGrupos(f"Grupos con menos de {MIN_CASOS} casos completos: " + ", ".join(chicos) + ". Son muy pocos para estimar el modelo en cada uno: "
                          "una esas categorías con otra o exclúyalas (Datos → Seleccionar casos).")
    return grupos


# ================================================================ SEM por covarianzas: AFC multigrupo

class AFCMultigrupo:
    """AFC multigrupo por máxima verosimilitud con estructura de medias.

    Identificación como lavaan: la primera carga de cada factor fija en 1; medias de los factores en 0, salvo desde el
    nivel escalar, donde quedan libres en todos los grupos menos el primero."""

    def __init__(self, bloques: dict[str, list[str]], datos: list[np.ndarray]):
        self.factores = list(bloques)
        self.items = list(dict.fromkeys(i for inds in bloques.values() for i in inds))
        self.p, self.k, self.G = len(self.items), len(self.factores), len(datos)
        pos = {i: j for j, i in enumerate(self.items)}
        self.fijas = [(pos[inds[0]], f) for f, inds in enumerate(bloques.values())]
        self.libres = [(pos[i], f) for f, inds in enumerate(bloques.values()) for i in inds[1:]]
        self.tri = np.tril_indices(self.k)
        self.n = np.array([len(x) for x in datos], float)
        self.N = self.n.sum()
        self.m = [x.mean(0) for x in datos]
        self.S = [np.cov(x, rowvar=False, bias=True) for x in datos]
        self.logdetS = [np.linalg.slogdet(s)[1] for s in self.S]

    # --- disposición de los parámetros según el nivel de invarianza
    def _indices(self, nivel: str, libres: frozenset = frozenset()) -> tuple[list[dict], int]:
        """libres: parámetros que quedan sin igualar entre grupos aunque el nivel los iguale (invarianza parcial):
        ("lam", q) es la carga q de self.libres y ("nu", j) el intercepto del ítem j."""
        orden = NIVELES.index(nivel)
        cuenta = 0

        def tomar(cuantos: int) -> np.ndarray:
            nonlocal cuenta
            idx = np.arange(cuenta, cuenta + cuantos)
            cuenta += cuantos
            return idx

        comun = {"lam": tomar(len(self.libres)) if orden >= 1 else None, "nu": tomar(self.p) if orden >= 2 else None,
                 "th": tomar(self.p) if orden >= 3 else None}
        grupos = []
        def propio(que: str, g: int, cuantos: int) -> np.ndarray:
            """Los índices de un bloque para el grupo g: los comunes, salvo los liberados (cada grupo tiene el suyo)."""
            if comun[que] is None:
                return tomar(cuantos)
            idx = comun[que].copy()
            if g > 0:
                for q in sorted(k for t, k in libres if t == que):
                    idx[q] = tomar(1)[0]
            return idx

        for g in range(self.G):
            grupos.append({"lam": propio("lam", g, len(self.libres)),
                           "nu": propio("nu", g, self.p),
                           "th": comun["th"] if comun["th"] is not None else tomar(self.p),
                           "phi": tomar(len(self.tri[0])),
                           "kap": tomar(self.k) if orden >= 2 and g > 0 else None})
        return grupos, cuenta

    def _inicio(self, idx: list[dict], total: int) -> np.ndarray:
        x = np.zeros(total)
        marcadores = [j for j, _ in self.fijas]
        for g, ix in enumerate(idx):
            S = self.S[g]
            x[ix["lam"]] = 1.0
            x[ix["nu"]] = self.m[g]
            x[ix["th"]] = 0.5 * np.diag(S)
            phi = 0.5 * S[np.ix_(marcadores, marcadores)]
            phi[np.diag_indices(self.k)] = 0.5 * np.diag(S)[marcadores]
            x[ix["phi"]] = phi[self.tri]
        return x

    def _matrices(self, x: np.ndarray, ix: dict):
        L = np.zeros((self.p, self.k))
        for j, f in self.fijas:
            L[j, f] = 1.0
        if self.libres:
            fil, col = zip(*self.libres)
            L[fil, col] = x[ix["lam"]]
        Phi = np.zeros((self.k, self.k))
        Phi[self.tri] = x[ix["phi"]]
        Phi = Phi + Phi.T - np.diag(np.diag(Phi))
        kap = x[ix["kap"]] if ix["kap"] is not None else np.zeros(self.k)
        return L, Phi, x[ix["th"]], x[ix["nu"]], kap

    def _objetivo(self, x: np.ndarray, idx: list[dict]) -> tuple[float, np.ndarray]:
        total, grad = 0.0, np.zeros_like(x)
        for g, ix in enumerate(idx):
            L, Phi, th, nu, kap = self._matrices(x, ix)
            Sigma = L @ Phi @ L.T + np.diag(th)
            try:
                c = np.linalg.cholesky(Sigma)
            except np.linalg.LinAlgError:
                return 1e10, np.zeros_like(x)
            inv = np.linalg.inv(Sigma)
            d = self.m[g] - nu - L @ kap
            n = self.n[g] / self.N
            total += n * (2 * np.log(np.diag(c)).sum() + np.sum(inv * self.S[g]) + d @ inv @ d - self.logdetS[g] - self.p)
            Gs = n * (inv - inv @ (self.S[g] + np.outer(d, d)) @ inv)
            gmu = -2 * n * inv @ d
            dL = 2 * Gs @ L @ Phi + np.outer(gmu, kap)
            if self.libres:
                fil, col = zip(*self.libres)
                np.add.at(grad, ix["lam"], dL[fil, col])
            A = L.T @ Gs @ L
            dPhi = 2 * A - np.diag(np.diag(A))
            np.add.at(grad, ix["phi"], dPhi[self.tri])
            np.add.at(grad, ix["th"], np.diag(Gs))
            np.add.at(grad, ix["nu"], gmu)
            if ix["kap"] is not None:
                np.add.at(grad, ix["kap"], L.T @ gmu)
        return total, grad

    def ajustar(self, nivel: str, libres: frozenset = frozenset()) -> dict:
        idx, total = self._indices(nivel, frozenset(libres))
        x0 = self._inicio(idx, total)
        r = optimize.minimize(self._objetivo, x0, args=(idx,), jac=True, method="BFGS", options={"gtol": 1e-7, "maxiter": 3000})
        if not np.isfinite(r.fun) or r.fun >= 1e9:
            raise ErrorGrupos("El modelo de medición no se pudo estimar en los grupos.")
        chi2 = float(self.N * r.fun)
        gl = self.G * (self.p * (self.p + 1) // 2 + self.p) - total
        base = float(sum(n * (np.log(np.diag(S)).sum() - ld) for n, S, ld in zip(self.n, self.S, self.logdetS)))
        gl_base = self.G * self.p * (self.p - 1) // 2
        exceso, exceso_base = max(chi2 - gl, 0.0), max(base - gl_base, 0.0)
        cfi = 1 - exceso / max(exceso_base, exceso) if max(exceso_base, exceso) > 0 else 1.0
        tli = ((base / gl_base) - (chi2 / gl)) / ((base / gl_base) - 1) if gl > 0 and gl_base > 0 and base != gl_base else float("nan")
        rmsea = math.sqrt(self.G) * math.sqrt(max((chi2 - gl) / (gl * self.N), 0.0)) if gl > 0 else float("nan")
        return {"nivel": nivel, "chi2": chi2, "gl": gl, "p": float(stats.chi2.sf(chi2, gl)) if gl > 0 else float("nan"),
                "cfi": cfi, "tli": tli, "rmsea": rmsea, "parametros": total, "x": r.x, "idx": idx, "convergio": bool(r.success) or r.status == 2}

    def candidatos(self, que: str, libres: frozenset) -> list[tuple[str, int]]:
        """Parámetros que aún se pueden liberar: cada constructo debe conservar al menos dos preguntas iguales entre
        grupos (Byrne, Shavelson y Muthén, 1989). En las cargas, la primera de cada constructo (fija en 1) cuenta como igual."""
        salida = []
        for f in range(self.k):
            if que == "lam":
                propios = [q for q, (_, ff) in enumerate(self.libres) if ff == f]
                iguales = 1 + sum(("lam", q) not in libres for q in propios)
            else:
                propios = [j for j, ff in self.fijas + self.libres if ff == f]
                iguales = sum(("nu", j) not in libres for j in propios)
            if iguales > 2:
                salida += [(que, q) for q in propios if (que, q) not in libres]
        return salida

    def nombre(self, parametro: tuple[str, int]) -> str:
        que, q = parametro
        if que == "lam":
            j, f = self.libres[q]
            return f"Carga de {self.items[j]} en {self.factores[f]}"
        return f"Punto de partida (intercepto) de {self.items[q]}"

    def valores(self, ajuste: dict, parametro: tuple[str, int]) -> list[float]:
        """El valor estimado del parámetro en cada grupo (sin estandarizar)."""
        que, q = parametro
        return [float(ajuste["x"][ix[que][q]]) for ix in ajuste["idx"]]

    def _momentos(self, x: np.ndarray, idx: list[dict]) -> np.ndarray:
        """Medias y covarianzas implicadas de todos los grupos, en un solo vector (grupo a grupo: medias y luego Sigma)."""
        partes = []
        for ix in idx:
            L, Phi, th, nu, kap = self._matrices(x, ix)
            partes += [nu + L @ kap, (L @ Phi @ L.T + np.diag(th)).ravel()]
        return np.concatenate(partes)

    def covarianza(self, ajuste: dict) -> np.ndarray:
        """Matriz de covarianzas de los parámetros estimados, por la información esperada (la que usa lavaan con ML):
        I = suma por grupos de n_g/N · [Jmu' Sigma^-1 Jmu + 1/2 tr(Sigma^-1 dSigma_a Sigma^-1 dSigma_b)]; Cov = I^-1 / N.
        El jacobiano de los momentos se saca por diferencias centradas (los momentos son polinomios de los parámetros)."""
        x, idx = ajuste["x"], ajuste["idx"]
        q, p, h = len(x), self.p, 1e-5
        J = np.empty((self.G * (p + p * p), q))
        for a in range(q):
            d = np.zeros(q)
            d[a] = h
            J[:, a] = (self._momentos(x + d, idx) - self._momentos(x - d, idx)) / (2 * h)
        info = np.zeros((q, q))
        for g, ix in enumerate(idx):
            L, Phi, th, _, _ = self._matrices(x, ix)
            inv = np.linalg.inv(L @ Phi @ L.T + np.diag(th))
            base = g * (p + p * p)
            Jmu = J[base:base + p]
            A = np.einsum("ij,jka->aik", inv, J[base + p:base + p + p * p].reshape(p, p, q))      # Sigma^-1 dSigma_a
            info += self.n[g] / self.N * (Jmu.T @ inv @ Jmu + 0.5 * np.einsum("aij,bji->ab", A, A))
        return np.linalg.inv(info) / self.N

    def medias_latentes(self, ajuste: dict) -> list[dict]:
        """Diferencia de la media de cada constructo entre cada par de grupos (el segundo menos el primero), con su
        error típico (método delta) y la diferencia estandarizada con la desviación típica conjunta del constructo.
        Solo tiene sentido desde el nivel escalar, donde las medias de los constructos quedan libres."""
        x, idx = ajuste["x"], ajuste["idx"]
        V = self.covarianza(ajuste)
        salida = []
        for f in range(self.k):
            var = []
            for ix in idx:
                _, Phi, _, _, _ = self._matrices(x, ix)
                var.append(Phi[f, f])
            for a, b in itertools.combinations(range(self.G), 2):
                c = np.zeros(len(x))
                if a > 0:
                    c[idx[a]["kap"][f]] = -1.0
                c[idx[b]["kap"][f]] = 1.0
                dif = float(c @ x)
                ee = float(math.sqrt(max(c @ V @ c, 0.0)))
                conjunta = math.sqrt((self.n[a] * var[a] + self.n[b] * var[b]) / (self.n[a] + self.n[b]))
                salida.append({"factor": self.factores[f], "a": a, "b": b, "dif": dif, "ee": ee, "d": dif / conjunta if conjunta > 0 else float("nan")})
        return salida

    def cargas_estandarizadas(self, ajuste: dict) -> list[dict[tuple[str, str], float]]:
        salida = []
        for ix in ajuste["idx"]:
            L, Phi, th, _, _ = self._matrices(ajuste["x"], ix)
            Sigma = L @ Phi @ L.T + np.diag(th)
            est = L * np.sqrt(np.diag(Phi))[None, :] / np.sqrt(np.diag(Sigma))[:, None]
            salida.append({(self.factores[f], self.items[j]): float(est[j, f]) for j, f in self.fijas + self.libres})
        return salida


LECTURA_NIVEL = {
    "configural": "Misma estructura: los mismos conceptos con las mismas preguntas en todos los grupos.",
    "metrica": "Mismas cargas: las preguntas pesan igual en cada grupo. Permite comparar relaciones (rutas, correlaciones).",
    "escalar": "Mismos puntos de partida: permite comparar promedios de los conceptos entre grupos.",
    "estricta": "Mismos errores de medición. Rara vez se exige.",
}
NOMBRE_NIVEL = {"configural": "Configural", "metrica": "Métrica", "escalar": "Escalar", "estricta": "Estricta"}


def se_sostiene(a: dict, previo: dict) -> bool:
    """Un nivel se sostiene frente al anterior si el chi-cuadrado no empeora de forma significativa o el CFI no baja más de 0.010."""
    d_gl = a["gl"] - previo["gl"]
    p = float(stats.chi2.sf(max(a["chi2"] - previo["chi2"], 0.0), d_gl)) if d_gl > 0 else float("nan")
    return (not math.isnan(p) and p >= 0.05) or a["cfi"] - previo["cfi"] >= -0.010


PARCIAL = {"metrica": "lam", "escalar": "nu"}      # qué se libera cuando el nivel no se sostiene


def buscar_parcial(afc: "AFCMultigrupo", nivel: str, previo: dict, actual: dict, libres: frozenset) -> tuple[dict, frozenset, list[dict]] | None:
    """Invarianza parcial: libera de a un parámetro (el que más baja el chi-cuadrado) hasta que el nivel se sostenga
    frente al anterior. Devuelve el ajuste final, lo liberado y los pasos; None si no se logra dejando al menos dos
    preguntas iguales por constructo."""
    pasos = []
    while not se_sostiene(actual, previo):
        mejor = None
        for cand in afc.candidatos(PARCIAL[nivel], libres):
            try:
                a = afc.ajustar(nivel, libres | {cand})
            except (ErrorGrupos, np.linalg.LinAlgError):
                continue
            if mejor is None or a["chi2"] < mejor[1]["chi2"]:
                mejor = (cand, a)
        if mejor is None:
            return None
        cand, a = mejor
        baja, d_gl = actual["chi2"] - a["chi2"], actual["gl"] - a["gl"]
        pasos.append({"parametro": cand, "baja": baja, "gl": d_gl, "p": float(stats.chi2.sf(max(baja, 0.0), d_gl))})
        libres, actual = libres | {cand}, a
    return actual, libres, pasos


def bloques_invarianza_cb(grupos: dict[str, pd.DataFrame], bloques_med: dict[str, list[str]]) -> list:
    """Tabla de invarianza de medida por niveles anidados (con invarianza parcial cuando un nivel no se sostiene) y
    cargas por grupo."""
    bloques_med = {f: inds for f, inds in bloques_med.items() if len(inds) >= 2}
    if not bloques_med:
        return [texto("La invarianza de medida necesita al menos un constructo con dos o más preguntas.", "aviso")]
    items = list(dict.fromkeys(i for inds in bloques_med.values() for i in inds))
    afc = AFCMultigrupo(bloques_med, [d[items].to_numpy(float) for d in grupos.values()])
    try:
        base = afc.ajustar("configural")
    except (ErrorGrupos, np.linalg.LinAlgError):
        base = None
    if base is None or base["gl"] < 0:
        return [texto("El modelo de medición no se puede estimar por separado en cada grupo (pide más de lo que los datos dan): no hay prueba de invarianza.", "aviso")]
    ajustes = [base]

    def fila_de(nombre: str, a: dict, ref: dict, lectura: str) -> list:
        d_gl = a["gl"] - ref["gl"]
        p = float(stats.chi2.sf(max(a["chi2"] - ref["chi2"], 0.0), d_gl)) if d_gl > 0 else float("nan")
        return [nombre, a["chi2"], a["gl"], p_valor(a["p"]), a["cfi"], a["rmsea"], a["chi2"] - ref["chi2"], d_gl, p_valor(p), a["cfi"] - ref["cfi"], lectura]

    bien = base["cfi"] >= 0.90
    filas = [["Configural", base["chi2"], base["gl"], p_valor(base["p"]), base["cfi"], base["rmsea"], None, None, None, None,
              "Punto de partida: " + ("ajuste aceptable." if bien else "el ajuste es flojo (CFI < 0.90); revise primero el modelo de medición.")]]
    alcanzado, roto = ("configural" if bien else None), not bien
    previo = anterior = base            # previo: el último nivel que se sostuvo; anterior: el último estimado
    libres: frozenset = frozenset()
    liberados: list[tuple[str, dict, dict]] = []      # (nivel, paso, ajuste con que se aceptó el nivel)
    escalar = None                                    # el modelo escalar (completo o parcial) que se sostuvo: de ahí salen las medias
    parciales: list[str] = []
    sin_parcial = None
    for nivel in NIVELES[1:]:
        try:
            a = afc.ajustar(nivel, libres)
        except (ErrorGrupos, np.linalg.LinAlgError):
            break
        ajustes.append(a)
        nombre = NOMBRE_NIVEL[nivel] + (" (con lo liberado antes)" if libres else "")
        if roto:
            filas.append(fila_de(nombre, a, anterior, "No se evalúa: el nivel anterior no se sostuvo"))
        elif se_sostiene(a, previo):
            filas.append(fila_de(nombre, a, previo, "Se sostiene"))
            alcanzado, previo = nivel, a
            escalar = a if nivel == "escalar" else escalar
        else:
            filas.append(fila_de(nombre, a, previo, "No se sostiene"))
            hallado = buscar_parcial(afc, nivel, previo, a, libres) if nivel in PARCIAL else None
            if hallado:
                parcial, libres, pasos = hallado
                liberados += [(nivel, paso, parcial) for paso in pasos]
                filas.append(fila_de(NOMBRE_NIVEL[nivel] + " parcial", parcial, previo, "Se sostiene al liberar " + ", ".join(afc.nombre(x["parametro"]).lower() for x in pasos)))
                parciales.append(nivel)
                alcanzado, previo, a = nivel, parcial, parcial
                escalar = parcial if nivel == "escalar" else escalar
            else:
                roto, sin_parcial = True, nivel if nivel in PARCIAL else None
        anterior = a
    nombres = list(grupos)
    conclusion = {
        None: "No se alcanza ni la invarianza configural: el cuestionario no tiene la misma estructura en los grupos y no conviene compararlos.",
        "configural": "Solo se sostiene la invarianza configural: la estructura es la misma, pero las preguntas no pesan igual en cada grupo. "
                      "Comparar relaciones o promedios entre grupos no es seguro; mire en la tabla de cargas qué pregunta se comporta distinto.",
        "metrica": "Se sostiene la invarianza métrica: puede comparar las relaciones (rutas) entre grupos, pero no los promedios de los conceptos.",
        "escalar": "Se sostiene la invarianza escalar: puede comparar entre grupos tanto las relaciones como los promedios de los conceptos.",
        "estricta": "Se sostiene incluso la invarianza estricta: el cuestionario mide igual en todos los grupos.",
    }[alcanzado]
    if parciales:
        que = "el nivel " + {"metrica": "métrico", "escalar": "escalar"}[parciales[0]] if len(parciales) == 1 else "los niveles métrico y escalar"
        conclusion = {
            "metrica": "Se sostiene la invarianza métrica parcial: salvo lo liberado, las preguntas pesan igual en los grupos. Puede comparar las relaciones (rutas) entre grupos, pero no los promedios de los conceptos.",
            "escalar": f"Se sostiene la invarianza escalar, con invarianza parcial en {que}: puede comparar entre grupos las relaciones y los promedios de los conceptos, "
                       "porque cada concepto conserva al menos dos preguntas que se comportan igual.",
            "estricta": f"Se sostiene hasta la invarianza estricta, con invarianza parcial en {que}: salvo lo liberado, el cuestionario mide igual en todos los grupos.",
        }[alcanzado] + " Lo liberado está en la tabla siguiente: son las preguntas que no se comportan igual y conviene mencionarlas en el informe."
    if sin_parcial:
        conclusion += (f" Se buscó la invarianza {NOMBRE_NIVEL[sin_parcial].lower()} parcial y no se alcanzó dejando al menos dos preguntas iguales por concepto.")
    salida = [tabla("Invarianza de medida entre grupos (" + ", ".join(nombres) + ")",
                    ["Nivel", "Chi-cuadrado", "gl", "Sig.", "CFI", "RMSEA", "Δ Chi-cuadrado", "Δ gl", "Sig. del cambio", "Δ CFI", "Lectura"], filas,
                    notas=["Cada nivel añade una exigencia al anterior. " + " ".join(f"{NOMBRE_NIVEL[n]}: {LECTURA_NIVEL[n]}" for n in NIVELES),
                           "Un nivel se sostiene cuando el ajuste no empeora al exigirlo: el cambio del chi-cuadrado no es significativo (Sig. ≥ 0.05) "
                           "o el CFI no baja más de 0.010. Con muestras grandes el chi-cuadrado es muy sensible y se prefiere el criterio del CFI.",
                           "Se evalúa solo el modelo de medición (los conceptos y sus preguntas), sin las flechas entre conceptos.",
                           conclusion])]
    if liberados:
        filas_l = [[i, NOMBRE_NIVEL[nivel], afc.nombre(paso["parametro"]), *afc.valores(aj, paso["parametro"]), paso["baja"], paso["gl"], p_valor(paso["p"])]
                   for i, (nivel, paso, aj) in enumerate(liberados, 1)]
        salida.append(tabla("Invarianza parcial: lo que se dejó libre entre grupos", ["Paso", "Nivel", "Parámetro liberado", *nombres, "Baja del chi-cuadrado", "gl", "Sig."], filas_l,
                            notas=["Cuando un nivel no se sostiene, la app deja de exigir la igualdad de a un parámetro: el que más mejora el ajuste. Se detiene cuando el nivel se sostiene.",
                                   "Las columnas de los grupos traen el valor estimado en cada uno (sin estandarizar): ahí se ve en qué grupo la pregunta pesa más o parte de más arriba.",
                                   "Nunca se liberan todas: cada concepto conserva al menos dos preguntas iguales entre grupos (Byrne, Shavelson y Muthén, 1989). "
                                   "Es una búsqueda guiada por los datos: confirme que la diferencia tiene sentido (redacción de la pregunta, traducción, contexto del grupo)."]))
    salida += _bloque_medias(afc, escalar, nombres, bool(parciales))
    est = afc.cargas_estandarizadas(ajustes[0])
    filas = []
    for clave in est[0]:
        valores = [e[clave] for e in est]
        filas.append([clave[0], clave[1], *valores, max(valores) - min(valores)])
    salida.append(tabla("Cargas estandarizadas por grupo (modelo configural)", ["Constructo", "Indicador", *nombres, "Mayor diferencia"], filas,
                        notas=["Si la invarianza métrica no se sostiene, las preguntas con mayor diferencia entre grupos son las primeras sospechosas."]))
    return salida


def _tamano_d(d: float) -> str:
    x = abs(d)
    return "Casi nula" if x < 0.2 else "Pequeña" if x < 0.5 else "Mediana" if x < 0.8 else "Grande"


def _bloque_medias(afc: "AFCMultigrupo", escalar: dict | None, nombres: list[str], parcial: bool) -> list:
    """Medias latentes: ¿en qué grupo es más alto cada concepto? Solo con invarianza escalar (completa o parcial)."""
    if escalar is None:
        return [texto("No se comparan los promedios de los conceptos entre grupos: para eso hace falta la invarianza escalar (completa o parcial), y no se sostuvo.")]
    try:
        medias = afc.medias_latentes(escalar)
    except np.linalg.LinAlgError:
        return [texto("No se pudieron calcular los errores típicos de los promedios de los conceptos.", "aviso")]
    filas, lecturas = [], []
    for m in medias:
        a, b = nombres[m["a"]], nombres[m["b"]]
        z = m["dif"] / m["ee"] if m["ee"] > 0 else float("nan")
        p = float(2 * stats.norm.sf(abs(z))) if not math.isnan(z) else float("nan")
        inf, sup = m["dif"] - 1.959964 * m["ee"], m["dif"] + 1.959964 * m["ee"]
        filas.append([m["factor"], f"{b} − {a}", m["dif"], m["ee"], z, p_valor(p), f"[{inf:.3f}; {sup:.3f}]".replace("-0.000", "0.000"), m["d"], _tamano_d(m["d"])])
        if not math.isnan(p) and p < 0.05:
            lecturas.append(f"{m['factor']} es más {'alto' if m['dif'] > 0 else 'bajo'} en {b} que en {a} (diferencia {_tamano_d(m['d']).lower()}).")
    notas = ["Compara el promedio de cada concepto (no el de sus preguntas sueltas) entre grupos, con el modelo de invarianza escalar"
             + (" parcial: la comparación se apoya en las preguntas que quedaron iguales entre grupos." if parcial else "."),
             "Diferencia: en las unidades de la primera pregunta de cada concepto; positiva si el concepto es más alto en el grupo que se nombra primero. "
             "Diferencia estandarizada (d): la misma en desviaciones típicas del concepto (0.2 pequeña, 0.5 mediana, 0.8 grande).",
             " ".join(lecturas) if lecturas else "Ninguna diferencia es significativa: los grupos tienen promedios parecidos en todos los conceptos."]
    return [tabla("Medias latentes: diferencias entre grupos", ["Constructo", "Comparación", "Diferencia", "Error típ.", "z", "Sig.", "IC 95 %", "Diferencia estandarizada (d)", "Tamaño"],
                  filas, notas=notas)]


def bloques_rutas_cb(grupos: dict[str, pd.DataFrame], sintaxis: str, obj: str, preparar) -> list:
    """El modelo completo estimado en cada grupo y la prueba z de la diferencia de cada ruta entre cada par de grupos."""
    por_grupo = {}
    for nombre, d in grupos.items():
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = semopy.Model(sintaxis)
                m.fit(preparar(d), obj=obj)
                e = m.inspect(std_est=True)
        except Exception as ex:  # noqa: BLE001
            return [texto(f"El modelo no se pudo estimar en el grupo «{nombre}»: {ex}", "aviso")]
        latentes = set(m.vars.get("latent", []))
        reg = e[(e["op"] == "~") & ~((e["rval"].isin(latentes)) & (~e["lval"].isin(latentes)))]
        por_grupo[nombre] = {(str(r_), str(l)): (_f(v), _f(se), _f(s)) for l, r_, v, se, s in
                             zip(reg["lval"], reg["rval"], reg["Estimate"], reg["Std. Err"], reg["Est. Std"])}
    nombres = list(grupos)
    rutas = list(por_grupo[nombres[0]])
    if not rutas:
        return []
    pares = list(itertools.combinations(nombres, 2))
    filas = []
    for ruta in rutas:
        fila = [f"{ruta[0]} → {ruta[1]}".replace("__x__", " × ")]
        for g in nombres:
            b, _, std = por_grupo[g].get(ruta, (float("nan"),) * 3)
            fila += [b, std]
        for a, b in pares:
            (b1, s1, _), (b2, s2, _) = por_grupo[a].get(ruta, (float("nan"),) * 3), por_grupo[b].get(ruta, (float("nan"),) * 3)
            den = math.sqrt(s1 ** 2 + s2 ** 2) if not (math.isnan(s1) or math.isnan(s2)) else float("nan")
            z = (b1 - b2) / den if den and not math.isnan(den) else float("nan")
            fila += [b1 - b2, p_valor(float(2 * stats.norm.sf(abs(z)))) if not math.isnan(z) else None]
        filas.append(fila)
    cab = ["Ruta"] + [c for g in nombres for c in (f"{g}: coeficiente", f"{g}: estandarizado")] \
        + [c for a, b in pares for c in (f"Diferencia {a} − {b}", f"Sig. {a} − {b}")]
    return [tabla("Relaciones por grupo y diferencias entre grupos", cab, filas,
                  notas=["El modelo completo se estima por separado en cada grupo. La diferencia se prueba sobre los coeficientes sin estandarizar "
                         "(prueba z): una significación menor de 0.05 indica que la relación no es igual en los dos grupos.",
                         "Estas comparaciones solo valen si arriba se sostiene al menos la invarianza métrica (completa o parcial)."])]


def _f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


# ================================================================ PLS-SEM: MICOM y permutación

def _estandarizar(X: np.ndarray) -> np.ndarray:
    return (X - X.mean(0)) / X.std(0, ddof=1)


class ComparacionPLS:
    """Dos grupos frente a frente: invarianza de las compuestas (MICOM) y diferencias entre rutas, por permutación."""

    def __init__(self, esp: pls.Especificacion, Xa: np.ndarray, Xb: np.ndarray):
        self.esp = esp
        self.est = pls.Estimador(esp)
        self.motor = self.est.motor
        self.na = len(Xa)
        self.X = np.vstack([Xa, Xb])
        # constructos propios (sin las interacciones) y dónde están sus indicadores en la matriz de datos
        self.propios = [k for k, c in enumerate(esp.constructos) if c not in esp.interacciones]
        # Los puntajes se calculan sobre los datos de los dos grupos juntos, estandarizados (Henseler, Ringle y Sarstedt,
        # 2016). cSEM aplica los pesos a los datos sin estandarizar, lo que da el mismo resultado solo si todas las
        # preguntas tienen la misma escala; con self.Z = self.X se reproduce a cSEM (así lo comprueba la prueba).
        self.Z = _estandarizar(self.X)

    def _pesos(self, res: dict) -> np.ndarray:
        """Pesos de cada constructo propio sobre las columnas de datos: indicadores_base × constructos propios."""
        W = np.zeros((self.X.shape[1], len(self.propios)))
        for q, k in enumerate(self.propios):
            s = self.motor.cortes[k]
            for j, ind in enumerate(self.esp.bloques[self.esp.constructos[k]]):
                W[self.est.columnas[ind], q] = res["W"][s.start + j, k]
        return W

    def _una(self, orden: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Correlación de las compuestas (paso 2) y diferencia de rutas, para un reparto de los casos en dos grupos."""
        ra, rb = self.est.resolver(self.X[orden[: self.na]]), self.est.resolver(self.X[orden[self.na:]])
        Sa, Sb = self.Z @ self._pesos(ra), self.Z @ self._pesos(rb)
        c = np.array([np.corrcoef(Sa[:, q], Sb[:, q])[0, 1] for q in range(len(self.propios))])
        dif = np.array([ra["B"][d, x] - rb["B"][d, x] for d, x in self.motor.pares_ruta])
        return c, dif

    def _paso3(self, puntajes: np.ndarray, orden: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        a, b = puntajes[orden[: self.na]], puntajes[orden[self.na:]]
        return a.mean(0) - b.mean(0), np.log(a.var(0, ddof=1)) - np.log(b.var(0, ddof=1))

    def calcular(self, permutaciones: int, semilla: int = 20261207) -> dict:
        n = len(self.X)
        natural = np.arange(n)
        c, dif = self._una(natural)
        ra, rb = self.est.resolver(self.X[: self.na]), self.est.resolver(self.X[self.na:])
        conjunto = self.est.resolver(self.X)
        puntajes = self.Z @ self._pesos(conjunto)
        medias, varianzas = self._paso3(puntajes, natural)
        rng = np.random.default_rng(semilla)
        pc, pd_, pm, pv = [], [], [], []
        for _ in range(permutaciones):
            orden = rng.permutation(n)
            m_, v_ = self._paso3(puntajes, orden)
            pm.append(m_)
            pv.append(v_)
            try:
                with np.errstate(all="ignore"):
                    c_, d_ = self._una(orden)
            except (np.linalg.LinAlgError, pls.ErrorModelo):
                continue
            if np.isfinite(c_).all() and np.isfinite(d_).all():
                pc.append(c_)
                pd_.append(d_)
        salida = {"c": c, "dif": dif, "medias": medias, "varianzas": varianzas, "ra": ra, "rb": rb, "utiles": len(pc)}
        if len(pc) >= 30:
            pc, pd_, pm, pv = (np.array(x) for x in (pc, pd_, pm, pv))
            salida.update(
                p_c=(pc <= c).mean(0), c_5=np.percentile(pc, 5, axis=0),
                p_dif=(np.abs(pd_) >= np.abs(dif)).mean(0) if dif.size else np.empty(0),
                p_medias=(np.abs(pm) >= np.abs(medias)).mean(0), ic_medias=np.percentile(pm, [2.5, 97.5], axis=0),
                p_varianzas=(np.abs(pv) >= np.abs(varianzas)).mean(0), ic_varianzas=np.percentile(pv, [2.5, 97.5], axis=0))
        return salida


def bloques_pls(grupos: dict[str, pd.DataFrame], esp: pls.Especificacion, permutaciones: int) -> list:
    nombres = list(grupos)
    if len(nombres) > MAX_GRUPOS_PLS:
        return [texto(f"En PLS-SEM los grupos se comparan por parejas: con {len(nombres)} grupos saldrían demasiadas tablas. "
                      f"Use una variable con {MAX_GRUPOS_PLS} categorías como máximo.", "aviso")]
    datos = {g: d[esp.indicadores_base].to_numpy(float) for g, d in grupos.items()}
    constantes = [f"{c} en {g}" for g, d in grupos.items() for c in esp.indicadores_base if d[c].std(ddof=0) == 0]
    if constantes:
        return [texto("Variables que no varían dentro de un grupo: " + ", ".join(constantes) + ". Así no se puede estimar el modelo en ese grupo.", "aviso")]
    bloques, por_grupo = [], {}
    rotulos = [pls._rotulo(c) for c in esp.constructos]
    for a, b in itertools.combinations(nombres, 2):
        try:
            comp = ComparacionPLS(esp, datos[a], datos[b])
            r = comp.calcular(permutaciones)
        except (pls.ErrorModelo, np.linalg.LinAlgError) as e:
            return [texto(f"No se pudo comparar {a} con {b}: {e}", "aviso")]
        por_grupo[a], por_grupo[b] = r["ra"], r["rb"]
        motor, hay = comp.motor, "p_c" in r
        # --- MICOM
        filas, veredictos = [], []
        for q, k in enumerate(comp.propios):
            fila = [rotulos[k], r["c"][q]]
            if hay:
                paso2 = r["p_c"][q] >= 0.05
                paso3m, paso3v = r["p_medias"][q] >= 0.05, r["p_varianzas"][q] >= 0.05
                veredicto = ("Total" if paso2 and paso3m and paso3v else "Parcial" if paso2 else "No establecida")
                veredictos.append(veredicto)
                fila += [r["c_5"][q], p_valor(float(r["p_c"][q])), "Sí" if paso2 else "No",
                         r["medias"][q], p_valor(float(r["p_medias"][q])), r["varianzas"][q], p_valor(float(r["p_varianzas"][q])), veredicto]
            else:
                fila += [r["medias"][q], r["varianzas"][q]]
            filas.append(fila)
        cab = (["Constructo", "Correlación c", "Cuantil 5 %", "Sig. (c)", "¿Compuesta invariante?", "Diferencia de medias", "Sig. (medias)",
                "Diferencia de varianzas (log)", "Sig. (varianzas)", "Invarianza"] if hay else
               ["Constructo", "Correlación c", "Diferencia de medias", "Diferencia de varianzas (log)"])
        notas = ["MICOM en tres pasos. Paso 1 (configural): mismo modelo, mismas preguntas y mismo tratamiento de los datos en los dos grupos; se cumple por construcción.",
                 "Paso 2 (composicional): c es la correlación entre los puntajes del constructo calculados con los pesos de un grupo y con los del otro. "
                 "Debe estar cerca de 1: se cumple cuando c no queda por debajo del cuantil 5 % de la permutación (Sig. ≥ 0.05).",
                 "Paso 3: igualdad de medias y de varianzas de los puntajes (Sig. ≥ 0.05). Con los pasos 2 y 3 la invarianza es total; solo con el paso 2 es parcial, "
                 "y basta para comparar las rutas entre grupos."]
        if hay:
            if all(v != "No establecida" for v in veredictos):
                notas.append("Todos los constructos alcanzan al menos la invarianza parcial: las rutas de los dos grupos se pueden comparar."
                             + (" La invarianza es total: también se podrían analizar los datos juntos." if all(v == "Total" for v in veredictos) else ""))
            else:
                notas.append("Hay constructos sin invarianza composicional: no significan lo mismo en los dos grupos y las diferencias entre rutas no son interpretables.")
        else:
            notas.append("Sin permutaciones no hay prueba: elija un número de remuestreos.")
        bloques.append(tabla(f"Invarianza de medida (MICOM): {a} frente a {b}", cab, filas, notas=notas))
        # --- diferencias entre rutas
        if motor.pares_ruta:
            filas = []
            for i, (d, x) in enumerate(motor.pares_ruta):
                fila = [f"{rotulos[x]} → {rotulos[d]}", r["ra"]["B"][d, x], r["rb"]["B"][d, x], r["dif"][i]]
                if hay:
                    p = float(r["p_dif"][i])
                    fila += [p_valor(p), "La relación es distinta en los dos grupos" if p < 0.05 else "Sin diferencia entre los grupos"]
                filas.append(fila)
            bloques.append(tabla(f"Diferencias entre grupos en las rutas: {a} frente a {b}",
                                 ["Ruta", a, b, "Diferencia"] + (["Sig. (permutación)", "Lectura"] if hay else []), filas,
                                 notas=[f"Prueba de permutación con {r['utiles']} repartos al azar de los casos entre los dos grupos: la significación es la proporción de repartos "
                                        "que dan una diferencia tan grande como la observada." if hay else "Sin permutaciones no hay prueba de las diferencias.",
                                        "Solo se interpretan si arriba hay al menos invarianza parcial."]))
    # --- resumen por grupo
    motor = pls.Motor(esp)
    filas = [[f"{rotulos[x]} → {rotulos[d]}"] + [por_grupo[g]["B"][d, x] for g in nombres] for d, x in motor.pares_ruta]
    filas += [[f"R cuadrado de {rotulos[k]}"] + [por_grupo[g]["r2"][k] for g in nombres] for k in range(motor.K) if motor.pred[k]]
    if filas:
        bloques.insert(0, tabla("Coeficientes de ruta por grupo", ["Ruta", *nombres], filas,
                                notas=["El modelo se estima por separado en cada grupo. Las tablas siguientes dicen si los grupos son comparables y si las diferencias son firmes."]))
    return bloques


# ================================================================ entrada común

def encabezado(grupo: str, grupos: dict[str, pd.DataFrame]) -> list:
    return [texto(f"Comparación entre grupos según «{grupo}»: " + ", ".join(f"{g} ({len(d)} casos)" for g, d in grupos.items())
                  + ". Primero se comprueba si el cuestionario mide lo mismo en todos (invarianza de medida); solo entonces tiene sentido comparar las relaciones.")]


CIERRE = "Hasta aquí la comparación entre grupos. Lo que sigue son los resultados con todos los casos juntos."
