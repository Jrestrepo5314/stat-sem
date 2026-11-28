"""Calculadoras que no necesitan una base de datos abierta: teorema de Bayes (capítulo 10 del libro) y simulación de
Montecarlo (capítulo 7), con las mismas distribuciones del Simulador Empresarial.

El modelo de Montecarlo lo escribe el usuario, una línea por variable:

    ventas = normal(1000, 150)
    precio = triangular(8, 10, 13)
    costo_fijo = 3000
    utilidad = ventas * precio * 0.4 - costo_fijo

La última línea es el resultado. Las fórmulas se leen con el analizador de Python, pero solo se aceptan números,
nombres ya definidos, operaciones aritméticas, comparaciones y las funciones de la lista: nada más se ejecuta.
"""
from __future__ import annotations

import ast
import math
import re

import numpy as np
from scipy import stats

from ..formato import tabla, texto
from ..modelos import Salida
from .graficos import AZUL, GRIS, ROJO, TINTA, _Lienzo, _n, figura


def _error(titulo: str, proc: str, mensaje: str) -> Salida:
    return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(mensaje, "error")])


def _prob(x, nombre: str) -> float:
    """Una probabilidad escrita en porcentaje (2 es 2 %; 0.5 es medio por ciento). Devuelve la proporción."""
    try:
        v = float(str(x).replace("%", "").replace(",", ".").strip())
    except ValueError as e:
        raise ValueError(f"«{x}» no es un número válido para {nombre}") from e
    if not 0 <= v <= 100:
        raise ValueError(f"{nombre} va en porcentaje, entre 0 y 100")
    return v / 100


# ---------------------------------------------------------------- Bayes
def bayes_prueba(prevalencia=1, sensibilidad=90, especificidad=90, poblacion=10000) -> Salida:
    """Una prueba, un filtro o una alarma: de la probabilidad previa a la probabilidad después de ver el resultado."""
    titulo, proc = "Teorema de Bayes: una prueba o señal", "bayes_prueba"
    try:
        p, se, es = _prob(prevalencia, "la probabilidad previa"), _prob(sensibilidad, "la sensibilidad"), _prob(especificidad, "la especificidad")
        n = int(float(poblacion))
    except ValueError as e:
        m = str(e)
        return _error(titulo, proc, m[:1].upper() + m[1:] + ".")
    if n < 100:
        return _error(titulo, proc, "La población de referencia debe ser de al menos 100 casos.")
    vp, fn = n * p * se, n * p * (1 - se)
    fp, vn = n * (1 - p) * (1 - es), n * (1 - p) * es
    pos, neg = vp + fp, fn + vn
    vpp = vp / pos if pos > 0 else float("nan")
    vpn = vn / neg if neg > 0 else float("nan")
    pct = lambda x: f"{100 * x:.2f} %" if x == x else "—"  # noqa: E731
    ent = lambda x: f"{x:,.0f}" if abs(x - round(x)) < 0.05 else f"{x:,.1f}"  # noqa: E731
    bloques = [
        texto(f"De cada {n:,} casos, {ent(n * p)} tienen la condición. La prueba marca como positivos a {ent(vp)} de ellos, y también a {ent(fp)} de los {ent(n * (1 - p))} que no la tienen. "
              f"Por eso, de los {ent(pos)} positivos, solo {ent(vp)} son verdaderos: {pct(vpp)}."),
        tabla(f"Frecuencias naturales en {n:,} casos", ["", "Tiene la condición", "No la tiene", "Total"],
              [["Resultado positivo", vp, fp, pos], ["Resultado negativo", fn, vn, neg], ["Total", n * p, n * (1 - p), n]], dec=1),
        tabla("Probabilidades", ["Medida", "Valor", "Cómo se lee"],
              [["Probabilidad previa (prevalencia)", pct(p), "Lo que se sabía antes de la prueba"],
               ["Sensibilidad", pct(se), "De los que tienen la condición, cuántos salen positivos"],
               ["Especificidad", pct(es), "De los que no la tienen, cuántos salen negativos"],
               ["Probabilidad de un resultado positivo", pct(pos / n), "Positivos verdaderos más falsos"],
               ["Probabilidad posterior si sale POSITIVO", pct(vpp), "Valor predictivo positivo: P(condición | positivo)"],
               ["Probabilidad posterior si sale NEGATIVO", pct(1 - vpn) if vpn == vpn else "—", "P(condición | negativo): lo que queda de riesgo"],
               ["Razón de verosimilitud positiva", round(se / (1 - es), 2) if es < 1 else "∞", "Cuánto multiplica los momios un positivo"],
               ["Razón de verosimilitud negativa", round((1 - se) / es, 3) if es > 0 else "∞", "Cuánto los reduce un negativo"]],
              notas=["Teorema de Bayes: P(condición | positivo) = sensibilidad × previa / [sensibilidad × previa + (1 − especificidad) × (1 − previa)].",
                     "Cuando la condición es poco frecuente, hasta una prueba muy buena produce más falsos positivos que verdaderos: es la paradoja de la tasa base."]),
    ]
    lz = _Lienzo(0.4, 3.6, 0, 100, "", "Probabilidad de tener la condición (%)", ["Antes de la prueba", "Si sale positivo", "Si sale negativo"])
    for i, (v, color) in enumerate(((p, GRIS), (vpp, ROJO), (1 - vpn if vpn == vpn else 0, AZUL)), 1):
        v = 0 if v != v else v
        lz.p.append(f'<rect x="{lz.px(i) - 55:.1f}" y="{lz.py(100 * v):.1f}" width="110" height="{lz.py(0) - lz.py(100 * v):.1f}" fill="{color}" rx="3"/>')
        lz.p.append(f'<text x="{lz.px(i):.1f}" y="{lz.py(100 * v) - 6:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{TINTA}">{100 * v:.1f} %</text>')
    bloques.append(figura("Cómo cambia la probabilidad con el resultado", lz.svg("Probabilidad antes y después de la prueba"),
                          ["La barra gris es lo que se creía antes; la roja y la azul, lo que conviene creer según el resultado."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


def bayes_hipotesis(hipotesis: str = "") -> Salida:
    """Varias hipótesis que compiten: cada línea «nombre; probabilidad previa (%); probabilidad de la evidencia si es cierta (%)»."""
    titulo, proc = "Teorema de Bayes: varias hipótesis", "bayes_hipotesis"
    filas_in = []
    for i, linea in enumerate(str(hipotesis or "").splitlines(), 1):
        if not linea.strip():
            continue
        partes = [x.strip() for x in linea.split(";")]
        if len(partes) != 3:
            return _error(titulo, proc, f"Línea {i}: escriba tres datos separados por punto y coma: nombre; probabilidad previa (%); probabilidad de la evidencia (%). Recibí «{linea.strip()}».")
        try:
            filas_in.append((partes[0] or f"H{i}", _prob(partes[1], "la probabilidad previa"), _prob(partes[2], "la probabilidad de la evidencia")))
        except ValueError as e:
            return _error(titulo, proc, f"Línea {i}: {e}.")
    if len(filas_in) < 2:
        return _error(titulo, proc, "Escriba al menos dos hipótesis, una por línea.")
    suma = sum(p for _, p, _ in filas_in)
    notas = []
    if abs(suma - 1) > 0.005:
        notas.append(f"Las probabilidades previas sumaban {100 * suma:.1f} %: se reescalaron para que sumen 100 % (las hipótesis deben cubrir todas las posibilidades y no solaparse).")
    previas = [p / suma for _, p, _ in filas_in] if suma > 0 else [1 / len(filas_in)] * len(filas_in)
    conj = [pr * v for pr, (_, _, v) in zip(previas, filas_in)]
    total = sum(conj)
    if total <= 0:
        return _error(titulo, proc, "La evidencia tiene probabilidad cero bajo todas las hipótesis: revise los datos.")
    post = [c / total for c in conj]
    filas = [[nombre, 100 * pr, 100 * v, 100 * c, 100 * po, (po / pr) if pr > 0 else None]
             for (nombre, _, v), pr, c, po in zip(filas_in, previas, conj, post)]
    filas.append(["Total", 100, None, 100 * total, 100, None])
    gana = max(zip(post, (f[0] for f in filas_in)))[1]
    notas += ["Conjunta = previa × verosimilitud. Posterior = conjunta / suma de las conjuntas (la probabilidad total de la evidencia).",
              "El factor dice cuánto cambió la creencia en cada hipótesis: mayor que 1, la evidencia la favorece; menor que 1, la debilita."]
    bloques = [texto(f"Después de ver la evidencia, la hipótesis más probable es «{gana}» ({100 * max(post):.1f} %). La evidencia tenía una probabilidad total de {100 * total:.2f} %."),
               tabla("Actualización bayesiana", ["Hipótesis", "Previa (%)", "Verosimilitud: P(evidencia | hipótesis) (%)", "Conjunta (%)", "Posterior (%)", "Factor de cambio"], filas, dec=2, notas=notas)]
    k = len(filas_in)
    lz = _Lienzo(0.4, k + 0.6, 0, 100, "", "Probabilidad (%)", [f[0] for f in filas_in])
    ancho = min((lz.px(2) - lz.px(1)) * 0.36 if k > 1 else 60, 60)
    for i, (pr, po) in enumerate(zip(previas, post), 1):
        lz.p.append(f'<rect x="{lz.px(i) - ancho - 2:.1f}" y="{lz.py(100 * pr):.1f}" width="{ancho:.1f}" height="{lz.py(0) - lz.py(100 * pr):.1f}" fill="{GRIS}" rx="3"><title>Previa: {100 * pr:.1f} %</title></rect>')
        lz.p.append(f'<rect x="{lz.px(i) + 2:.1f}" y="{lz.py(100 * po):.1f}" width="{ancho:.1f}" height="{lz.py(0) - lz.py(100 * po):.1f}" fill="{AZUL}" rx="3"><title>Posterior: {100 * po:.1f} %</title></rect>')
    bloques.append(figura("Antes y después de la evidencia", lz.svg("Probabilidad previa y posterior de cada hipótesis"), ["Gris: probabilidad previa. Azul: probabilidad posterior."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- Montecarlo
PASOS_ARANA = [-0.2, -0.1, 0.0, 0.1, 0.2]          # los mismos pasos del Simulador Empresarial
COLORES_ARANA = ["#2b6ca3", "#c0392b", "#2e8b57", "#d68910", "#7d3c98", "#17a2b8", "#8a6d3b", "#555f6b"]
MI_LEYENDA = 74

DISTRIBUCIONES = {
    "normal": "normal(media, desviación)", "triangular": "triangular(mínimo, más probable, máximo)", "uniforme": "uniforme(mínimo, máximo)",
    "pert": "pert(mínimo, más probable, máximo)", "lognormal": "lognormal(media, desviación)", "poisson": "poisson(eventos esperados)",
    "bernoulli": "bernoulli(probabilidad)",
}
_OPERADORES = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
_NODOS = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.Call, ast.Name, ast.Load, ast.Constant) + _OPERADORES


class _Modelo:
    def __init__(self, iteraciones: int, semilla: int):
        self.n = iteraciones
        self.rng = np.random.default_rng(semilla)
        self.valores: dict[str, np.ndarray] = {}
        self.aleatorias: list[str] = []
        self.usa_azar = False

    def _dist(self, nombre: str, args: list) -> np.ndarray:
        self.usa_azar = True
        a = [np.asarray(x, dtype=float) for x in args]
        necesita = {"normal": 2, "triangular": 3, "uniforme": 2, "pert": 3, "lognormal": 2, "poisson": 1, "bernoulli": 1}[nombre]
        if len(a) != necesita:
            raise ValueError(f"{nombre} lleva {necesita} {'dato' if necesita == 1 else 'datos'}: {DISTRIBUCIONES[nombre]}")
        if nombre == "normal":
            if np.any(a[1] < 0):
                raise ValueError("la desviación de la normal no puede ser negativa")
            return self.rng.normal(a[0], a[1], self.n)
        if nombre == "uniforme":
            if np.any(a[1] < a[0]):
                raise ValueError("en uniforme(mínimo, máximo) el máximo debe ser mayor que el mínimo")
            return self.rng.uniform(a[0], a[1], self.n)
        if nombre in ("triangular", "pert"):
            lo, mo, hi = a
            if np.any(lo > mo) or np.any(mo > hi) or np.any(hi <= lo):
                raise ValueError(f"en {nombre}(mínimo, más probable, máximo) los tres valores deben ir en orden y el máximo ser mayor que el mínimo")
            if nombre == "triangular":
                return self.rng.triangular(lo, mo, hi, self.n)
            alfa, beta = 1 + 4 * (mo - lo) / (hi - lo), 1 + 4 * (hi - mo) / (hi - lo)
            return lo + (hi - lo) * self.rng.beta(alfa, beta, self.n)
        if nombre == "lognormal":       # media y desviación de la VARIABLE, no de su logaritmo
            if np.any(a[0] <= 0) or np.any(a[1] < 0):
                raise ValueError("en lognormal(media, desviación) la media debe ser positiva")
            s2 = np.log(1 + (a[1] / a[0]) ** 2)
            return self.rng.lognormal(np.log(a[0]) - s2 / 2, np.sqrt(s2), self.n)
        if nombre == "poisson":
            if np.any(a[0] < 0):
                raise ValueError("en poisson(eventos esperados) el valor no puede ser negativo")
            return self.rng.poisson(a[0], self.n).astype(float)
        if np.any(a[0] < 0) or np.any(a[0] > 1):
            raise ValueError("en bernoulli(probabilidad) la probabilidad va entre 0 y 1")
        return (self.rng.random(self.n) < a[0]).astype(float)

    def evaluar(self, nodo):
        if isinstance(nodo, ast.Expression):
            return self.evaluar(nodo.body)
        if isinstance(nodo, ast.Constant):
            if isinstance(nodo.value, bool) or not isinstance(nodo.value, (int, float)):
                raise ValueError("solo se admiten números")
            return float(nodo.value)
        if isinstance(nodo, ast.Name):
            if nodo.id not in self.valores:
                raise ValueError(f"«{nodo.id}» no está definida en una línea anterior")
            return self.valores[nodo.id]
        if isinstance(nodo, ast.UnaryOp):
            v = self.evaluar(nodo.operand)
            return -v if isinstance(nodo.op, ast.USub) else v
        if isinstance(nodo, ast.BinOp):
            a, b = self.evaluar(nodo.left), self.evaluar(nodo.right)
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                if isinstance(nodo.op, ast.Add): return a + b
                if isinstance(nodo.op, ast.Sub): return a - b
                if isinstance(nodo.op, ast.Mult): return a * b
                if isinstance(nodo.op, ast.Div): return a / b
                if isinstance(nodo.op, ast.Pow): return np.power(a, b)
                if isinstance(nodo.op, ast.Mod): return np.mod(a, b)
            raise ValueError("operación no admitida")
        if isinstance(nodo, ast.Compare):
            if len(nodo.ops) != 1:
                raise ValueError("escriba una sola comparación a la vez")
            a, b = self.evaluar(nodo.left), self.evaluar(nodo.comparators[0])
            op = nodo.ops[0]
            r = (a < b if isinstance(op, ast.Lt) else a <= b if isinstance(op, ast.LtE) else a > b if isinstance(op, ast.Gt)
                 else a >= b if isinstance(op, ast.GtE) else a == b if isinstance(op, ast.Eq) else a != b)
            return np.asarray(r, dtype=float)
        if isinstance(nodo, ast.Call):
            if not isinstance(nodo.func, ast.Name) or nodo.keywords:
                raise ValueError("función no admitida")
            f = nodo.func.id.lower()
            args = [self.evaluar(x) for x in nodo.args]
            if f in DISTRIBUCIONES:
                return self._dist(f, args)
            una = {"abs": np.abs, "raiz": np.sqrt, "sqrt": np.sqrt, "ln": np.log, "log": np.log, "exp": np.exp, "redondear": np.round}
            if f in una and len(args) == 1:
                with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                    return una[f](args[0])
            if f in ("min", "minimo") and len(args) >= 2:
                return np.minimum.reduce([np.broadcast_to(x, (self.n,)) for x in args])
            if f in ("max", "maximo") and len(args) >= 2:
                return np.maximum.reduce([np.broadcast_to(x, (self.n,)) for x in args])
            if f == "si" and len(args) == 3:
                return np.where(np.asarray(args[0]) != 0, args[1], args[2])
            raise ValueError(f"no conozco la función «{nodo.func.id}». Distribuciones: {', '.join(DISTRIBUCIONES)}; otras: min, max, abs, raiz, ln, exp, redondear, si(condición, a, b)")
        raise ValueError("expresión no admitida")


def _parsear(linea: str) -> tuple[str, ast.Expression]:
    if "=" not in linea:
        raise ValueError("falta el signo igual: escriba nombre = fórmula")
    nombre, formula = linea.split("=", 1)
    nombre = nombre.strip()
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_]*", nombre):
        raise ValueError(f"«{nombre}» no sirve como nombre: use letras, números y guion bajo, sin espacios")
    if nombre.lower() in DISTRIBUCIONES:
        raise ValueError(f"«{nombre}» es el nombre de una distribución: elija otro")
    formula = formula.replace("^", "**")
    try:
        arbol = ast.parse(formula.strip(), mode="eval")
    except SyntaxError as e:
        raise ValueError("la fórmula no se entiende; revise paréntesis y operadores") from e
    for n in ast.walk(arbol):
        if not isinstance(n, _NODOS):
            raise ValueError("la fórmula usa algo que no se admite (solo números, nombres, + − × ÷ ^, comparaciones y las funciones de la lista)")
    return nombre, arbol


def montecarlo(modelo: str = "", iteraciones=10000, semilla=2026, umbral="") -> Salida:
    titulo, proc = "Simulación de Montecarlo", "montecarlo"
    try:
        n = int(float(iteraciones))
        sem = int(float(semilla))
    except (TypeError, ValueError):
        return _error(titulo, proc, "Las iteraciones y la semilla deben ser números enteros.")
    if not 100 <= n <= 200000:
        return _error(titulo, proc, "El número de iteraciones debe estar entre 100 y 200,000 (10,000 es lo habitual).")
    lineas = [(i, l.split("#")[0].strip()) for i, l in enumerate(str(modelo or "").splitlines(), 1)]
    lineas = [(i, l) for i, l in lineas if l]
    if len(lineas) < 2:
        return _error(titulo, proc, "Escriba al menos una variable con incertidumbre y la fórmula del resultado, una por línea. Ejemplo: ventas = normal(1000, 150)")
    if len(lineas) > 60:
        return _error(titulo, proc, "El modelo admite hasta 60 líneas.")
    m = _Modelo(n, sem)
    definiciones: dict[str, str] = {}
    arboles: list[tuple[str, ast.Expression]] = []
    for i, linea in lineas:
        try:
            nombre, arbol = _parsear(linea)
            arboles.append((nombre, arbol))
            if nombre in m.valores:
                raise ValueError(f"«{nombre}» ya estaba definida")
            m.usa_azar = False
            v = np.asarray(m.evaluar(arbol), dtype=float)
            v = np.broadcast_to(v, (n,)).copy() if v.ndim == 0 or v.shape != (n,) else v
            if isinstance(arbol.body, ast.Call) and isinstance(arbol.body.func, ast.Name) and arbol.body.func.id.lower() in DISTRIBUCIONES:
                m.aleatorias.append(nombre)
            m.valores[nombre] = v
            definiciones[nombre] = linea.split("=", 1)[1].strip()
        except ValueError as e:
            return _error(titulo, proc, f"Línea {i} («{linea}»): {e}.")
    resultado = lineas[-1][1].split("=", 1)[0].strip()
    y = m.valores[resultado]
    validos = y[np.isfinite(y)]
    if len(validos) < n * 0.5:
        return _error(titulo, proc, f"El resultado «{resultado}» no se pudo calcular en más de la mitad de las iteraciones (división por cero o raíz de un negativo): revise la fórmula.")
    if not m.aleatorias:
        return _error(titulo, proc, "Ninguna variable tiene incertidumbre: use al menos una distribución, por ejemplo ventas = normal(1000, 150).")
    if float(np.std(validos)) == 0:
        return _error(titulo, proc, f"El resultado «{resultado}» no cambia entre iteraciones: no depende de ninguna variable con incertidumbre.")
    bloques = []
    pcts = [5, 10, 25, 50, 75, 90, 95]
    q = np.percentile(validos, pcts)
    media, de = float(validos.mean()), float(validos.std(ddof=1))
    ee = de / math.sqrt(len(validos))
    bloques.append(tabla("Variables de entrada con incertidumbre", ["Variable", "Distribución", "Media simulada", "Desv. típica", "Percentil 5", "Percentil 95"],
                         [[a, definiciones[a], float(m.valores[a].mean()), float(m.valores[a].std(ddof=1)), float(np.percentile(m.valores[a], 5)), float(np.percentile(m.valores[a], 95))] for a in m.aleatorias]))
    bloques.append(tabla(f"Resultado: {resultado}", ["Estadístico", "Valor"],
                         [["Iteraciones", len(validos)], ["Media", media], ["IC 95 % de la media: inferior", media - 1.96 * ee], ["IC 95 % de la media: superior", media + 1.96 * ee],
                          ["Desv. típica", de], ["Coeficiente de variación (%)", 100 * de / abs(media) if media else None], ["Mínimo", float(validos.min())]]
                         + [[f"Percentil {p}" + (" (mediana)" if p == 50 else ""), float(v)] for p, v in zip(pcts, q)] + [["Máximo", float(validos.max())]],
                         notas=[f"Fórmula: {resultado} = {definiciones[resultado]}. Semilla {sem}: con la misma semilla y el mismo modelo, los resultados se repiten exactos.",
                                f"El 90 % de los escenarios cae entre {_n(q[0])} y {_n(q[-1])} (percentiles 5 y 95)."]))
    riesgos = [["Probabilidad de un resultado negativo (menor que 0)", 100 * float((validos < 0).mean())]]
    u = None
    if str(umbral).strip() != "":
        try:
            u = float(str(umbral).replace(",", ""))
            riesgos += [[f"Probabilidad de quedar por debajo de {_n(u)}", 100 * float((validos < u).mean())], [f"Probabilidad de igualar o superar {_n(u)}", 100 * float((validos >= u).mean())]]
        except ValueError:
            bloques.append(texto(f"No entendí el valor de referencia «{umbral}»: escriba solo el número.", "aviso"))
    bloques.append(tabla("Riesgo", ["Medida", "Probabilidad (%)"], riesgos, dec=2,
                         notas=["Cada probabilidad es la proporción de iteraciones en que ocurrió. Con 10,000 iteraciones su margen de error ronda un punto porcentual."]))
    # histograma del resultado
    cuentas, bordes = np.histogram(validos, bins=40)
    lz = _Lienzo(bordes[0], bordes[-1], 0, cuentas.max() * 1.08, resultado, "Frecuencia")
    for c, a, b in zip(cuentas, bordes[:-1], bordes[1:]):
        color = ROJO if (u is not None and b <= u) or (u is None and b <= 0) else AZUL
        lz.p.append(f'<rect x="{lz.px(a) + 0.5:.1f}" y="{lz.py(c):.1f}" width="{max(lz.px(b) - lz.px(a) - 1, 1):.1f}" height="{lz.py(0) - lz.py(c):.1f}" fill="{color}"/>')
    for v, rot in ((q[0], "P5"), (q[3], "Mediana"), (q[-1], "P95")):
        lz.p.append(f'<line x1="{lz.px(v):.1f}" y1="{lz.py(0):.1f}" x2="{lz.px(v):.1f}" y2="{lz.py(cuentas.max() * 1.04):.1f}" stroke="{TINTA}" stroke-width="1.2" stroke-dasharray="5 4"/>')
        lz.p.append(f'<text x="{lz.px(v):.1f}" y="{lz.py(cuentas.max() * 1.04) - 3:.1f}" text-anchor="middle" font-size="10.5" fill="{TINTA}">{rot}</text>')
    bloques.append(figura(f"Distribución de {resultado}", lz.svg(f"Histograma de {resultado} en {len(validos)} iteraciones"),
                          ["En rojo, los escenarios " + (f"por debajo de {_n(u)}." if u is not None else "con resultado negativo.") + " Las líneas punteadas marcan los percentiles 5, 50 y 95."]))
    # sensibilidad: qué entrada mueve más el resultado (correlación de rangos)
    fin = np.isfinite(y)
    sens = []
    for a in m.aleatorias:
        x = m.valores[a][fin]
        if np.std(x) > 0:
            rho = float(stats.spearmanr(x, y[fin]).statistic)
            sens.append((a, rho))
    sens.sort(key=lambda t: -abs(t[1]))
    total2 = sum(r * r for _, r in sens) or 1
    bloques.append(tabla("Análisis de sensibilidad", ["Variable de entrada", "Correlación de rangos con el resultado", "Contribución a la variación (%)", "Efecto"],
                         [[a, r, 100 * r * r / total2, "Al subir, sube el resultado" if r > 0.05 else "Al subir, baja el resultado" if r < -0.05 else "Casi no lo mueve"] for a, r in sens],
                         notas=["Ordenadas de la que más mueve el resultado a la que menos. La contribución reparte la variación explicada entre las entradas (aproximación por correlaciones de rangos)."]))
    if len(sens) >= 2:
        lz = _Lienzo(-1, 1, 0.4, len(sens) + 0.6, "Correlación de rangos con el resultado", "", None)
        lz.p = [x for x in lz.p if 'text-anchor="end"' not in x]            # el eje vertical lleva nombres, no números
        for i, (a, r) in enumerate(sens[::-1], 1):
            x0, x1 = sorted((lz.px(0), lz.px(r)))
            lz.p.append(f'<rect x="{x0:.1f}" y="{lz.py(i) - 11:.1f}" width="{max(x1 - x0, 1):.1f}" height="22" fill="{AZUL if r >= 0 else ROJO}" rx="3"><title>{a}: {r:.3f}</title></rect>')
            lz.p.append(f'<text x="{lz.px(-1) + 4:.1f}" y="{lz.py(i) - 14:.1f}" font-size="11" fill="{TINTA}">{a}</text>')
        lz.p.append(f'<line x1="{lz.px(0):.1f}" y1="{lz.py(0.4):.1f}" x2="{lz.px(0):.1f}" y2="{lz.py(len(sens) + 0.6):.1f}" stroke="{TINTA}" stroke-width="1"/>')
        bloques.append(figura("Gráfico de tornado", lz.svg("Sensibilidad del resultado a cada variable de entrada"),
                              ["Barras largas: las variables donde conviene invertir en reducir la incertidumbre. Azul: relación directa; rojo: inversa."]))
    # gráfico de araña: cada entrada se mueve de −20 % a +20 % de su valor central, con las demás quietas en el suyo
    centrales = {a: float(np.mean(m.valores[a])) for a in m.aleatorias}

    def resultado_con(fijos: dict[str, float]) -> float:
        mm = _Modelo(1, sem)
        for nombre, arbol in arboles:
            mm.valores[nombre] = np.array([fijos[nombre]]) if nombre in fijos else np.broadcast_to(np.asarray(mm.evaluar(arbol), dtype=float), (1,)).copy()
        return float(mm.valores[resultado][0])

    try:
        base = resultado_con(centrales)
        series = []
        for a, _ in sens[:8]:
            if centrales[a] == 0:
                continue
            ys = [resultado_con({**centrales, a: centrales[a] * (1 + paso)}) for paso in PASOS_ARANA]
            if all(np.isfinite(ys)):
                series.append((a, ys))
        if series and np.isfinite(base):
            bloques.append(tabla("Sensibilidad: el resultado al mover cada variable", ["Variable de entrada", "Valor central"] + [f"{int(100 * x):+d} %" for x in PASOS_ARANA] + ["Amplitud"],
                                 [[a, centrales[a]] + ys + [max(ys) - min(ys)] for a, ys in series],
                                 notas=[f"Cada fila mueve UNA variable desde −20 % hasta +20 % de su valor central y deja las demás en el suyo. Con todas en su valor central, {resultado} = {_n(base)}.",
                                        "La amplitud es la diferencia entre el resultado más alto y el más bajo de la fila: a mayor amplitud, más sensible es el resultado a esa variable."]))
            todos = [y for _, ys in series for y in ys]
            margen = (max(todos) - min(todos)) * 0.08 or 1
            lz = _Lienzo(-22, 22, min(todos) - margen, max(todos) + margen, "Cambio en la variable de entrada (%)", resultado)
            lz.p.append(f'<line x1="{lz.px(0):.1f}" y1="{lz.py(lz.y0):.1f}" x2="{lz.px(0):.1f}" y2="{lz.py(lz.y1):.1f}" stroke="{TINTA}" stroke-width="1" stroke-dasharray="3 4"/>')
            for k, (a, ys) in enumerate(series):
                color = COLORES_ARANA[k % len(COLORES_ARANA)]
                pts = " ".join(f"{lz.px(100 * x):.1f},{lz.py(y):.1f}" for x, y in zip(PASOS_ARANA, ys))
                lz.p.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"><title>{a}</title></polyline>')
                for x, y in zip(PASOS_ARANA, ys):
                    lz.p.append(f'<circle cx="{lz.px(100 * x):.1f}" cy="{lz.py(y):.1f}" r="3.2" fill="{color}"><title>{a} {int(100 * x):+d} %: {_n(y)}</title></circle>')
                lz.p.append(f'<rect x="{MI_LEYENDA}" y="{22 + 16 * k}" width="12" height="4" fill="{color}"/>')
                lz.p.append(f'<text x="{MI_LEYENDA + 17}" y="{27 + 16 * k}" font-size="11" fill="{TINTA}">{a}</text>')
            bloques.append(figura("Gráfico de araña", lz.svg(f"Resultado al mover cada variable de entrada entre −20 % y +20 %"),
                                  ["Cada línea es una variable de entrada. Las más inclinadas son las que más mueven el resultado; una línea casi horizontal apenas influye. "
                                   "Si una línea se curva, el efecto no es proporcional."]))
    except ValueError:
        pass        # un modelo que no se deja recalcular con valores fijos se queda sin araña; lo demás ya está en la salida
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)
