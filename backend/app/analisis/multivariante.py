"""Reducción de dimensiones y clasificación, como en SPSS: análisis factorial exploratorio (componentes principales
con rotación varimax, KMO y Bartlett) y conglomerados (K-medias y jerárquico con dendrograma)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats
from scipy.cluster import hierarchy
from scipy.cluster.vq import kmeans2

from ..almacen import Dataset
from ..formato import etiqueta, p_valor, tabla, texto
from ..modelos import Salida, Variable
from .graficos import AZUL, ROJO, TINTA, _Lienzo, _n, figura


def _error(titulo: str, proc: str, mensaje: str) -> Salida:
    return Salida(titulo=titulo, procedimiento=proc, bloques=[texto(mensaje, "error")])


def _guardar_grupo(ds: Dataset, nombre: str, filas: pd.Index, grupos: np.ndarray, descripcion: str) -> str:
    """Escribe en la base el conglomerado de cada caso (sin dato para los casos que no entraron en el análisis)."""
    import re
    nombre = str(nombre or "").strip()
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_]*", nombre):
        raise ValueError(f"«{nombre}» no sirve como nombre de variable: use letras, números y guion bajo, sin espacios")
    col = pd.Series(np.nan, index=ds.df.index)
    col.loc[filas] = grupos
    existia = nombre in ds.df.columns
    ds.df[nombre] = col.values
    var = Variable(nombre=nombre, tipo="numerica", decimales=0, etiqueta=descripcion[:200], medida="nominal",
                   etiquetas_valores={str(int(g)): f"Conglomerado {int(g)}" for g in sorted(set(grupos))})
    ds.variables = [var if v.nombre == nombre else v for v in ds.variables] if existia else ds.variables + [var]
    return f"{'Se reemplazó' if existia else 'Se creó'} la variable {nombre} con el conglomerado de cada caso. Úsela como factor en un ANOVA, en tablas cruzadas o en los gráficos."


def _datos(ds: Dataset, variables: list[str]) -> pd.DataFrame:
    return ds.perdidos_como_nan(variables).apply(pd.to_numeric, errors="coerce").dropna()


# ---------------------------------------------------------------- análisis factorial
def kmo(R: np.ndarray) -> tuple[float, np.ndarray]:
    """Medida de adecuación muestral de Kaiser-Meyer-Olkin, global y por variable."""
    inv = np.linalg.inv(R)
    d = np.sqrt(np.outer(np.diag(inv), np.diag(inv)))
    P = -inv / d                                 # correlaciones parciales
    np.fill_diagonal(P, 0)
    r2 = R ** 2
    np.fill_diagonal(r2, 0)
    p2 = P ** 2
    return float(r2.sum() / (r2.sum() + p2.sum())), r2.sum(axis=0) / (r2.sum(axis=0) + p2.sum(axis=0))


def bartlett(R: np.ndarray, n: int) -> tuple[float, int, float]:
    p = R.shape[0]
    chi = -(n - 1 - (2 * p + 5) / 6) * math.log(max(np.linalg.det(R), 1e-300))
    gl = p * (p - 1) // 2
    return chi, gl, float(stats.chi2.sf(chi, gl))


def varimax(L: np.ndarray, iteraciones: int = 100, tol: float = 1e-6) -> np.ndarray:
    """Rotación varimax con normalización de Kaiser (la de SPSS)."""
    h = np.sqrt((L ** 2).sum(axis=1))
    h[h == 0] = 1
    A = L / h[:, None]
    p, k = A.shape
    Rm = np.eye(k)
    previo = 0.0
    for _ in range(iteraciones):
        B = A @ Rm
        u, s, vt = np.linalg.svd(A.T @ (B ** 3 - B @ np.diag((B ** 2).sum(axis=0)) / p))
        Rm = u @ vt
        if s.sum() < previo * (1 + tol):
            break
        previo = s.sum()
    return (A @ Rm) * h[:, None]


def factorial_exploratorio(ds: Dataset, variables: list[str], n_factores: int | str = 0, rotacion: str = "varimax") -> Salida:
    titulo, proc = "Análisis factorial exploratorio", "factorial_exploratorio"
    if len(variables) < 3:
        return _error(titulo, proc, "Pase al menos tres variables.")
    df = _datos(ds, variables)
    n, p = len(df), len(variables)
    if n <= p:
        return _error(titulo, proc, f"Hay {n} casos completos para {p} variables: se necesitan más casos que variables (lo recomendable es al menos cinco por variable).")
    if (df.std(ddof=1) == 0).any():
        return _error(titulo, proc, "Alguna variable no varía (todos sus valores son iguales): retírela.")
    R = np.corrcoef(df.values, rowvar=False)
    if abs(np.linalg.det(R)) < 1e-12:
        return _error(titulo, proc, "La matriz de correlaciones es singular: hay variables repetidas o que son combinación exacta de otras.")
    bloques = []
    k_global, k_var = kmo(R)
    chi, gl, pb = bartlett(R, n)
    lectura = ("excelente" if k_global >= 0.9 else "muy buena" if k_global >= 0.8 else "aceptable" if k_global >= 0.7
               else "mediocre" if k_global >= 0.6 else "baja" if k_global >= 0.5 else "inaceptable")
    bloques.append(tabla("KMO y prueba de Bartlett", ["Medida", "Valor"],
                         [["Medida de adecuación muestral de Kaiser-Meyer-Olkin", k_global], ["Prueba de esfericidad de Bartlett: chi-cuadrado", chi],
                          ["gl", gl], ["Sig.", p_valor(pb)]],
                         notas=[f"KMO {lectura}: por encima de 0.70 los datos se prestan para el análisis factorial; por debajo de 0.50, no.",
                                "Bartlett con Sig. menor que 0.05: las variables están correlacionadas y tiene sentido buscar factores.", f"N = {n} casos completos."]))
    valores, vectores = np.linalg.eigh(R)
    orden = np.argsort(valores)[::-1]
    valores, vectores = valores[orden], vectores[:, orden]
    try:
        pedido = int(n_factores or 0)
    except (TypeError, ValueError):
        pedido = 0
    k = pedido if 1 <= pedido <= p else int(max(1, (valores > 1).sum()))
    L = vectores[:, :k] * np.sqrt(valores[:k])
    L = L * np.where(L.sum(axis=0) < 0, -1, 1)                     # signo: que la mayoría de cargas sea positiva
    rotada = varimax(L) if rotacion == "varimax" and k > 1 else L
    if rotacion == "varimax" and k > 1:
        peso = (rotada ** 2).sum(axis=0)
        rotada = rotada[:, np.argsort(peso)[::-1]]
        rotada = rotada * np.where(rotada.sum(axis=0) < 0, -1, 1)
    sc_rot = (rotada ** 2).sum(axis=0)
    filas = []
    for i in range(p):
        fila = [i + 1, valores[i], 100 * valores[i] / p, 100 * valores[: i + 1].sum() / p]
        fila += [sc_rot[i], 100 * sc_rot[i] / p, 100 * sc_rot[: i + 1].sum() / p] if i < k else [None, None, None]
        filas.append(fila)
    bloques.append(tabla("Varianza total explicada", ["Componente", "Autovalor inicial", "% de la varianza", "% acumulado",
                                                      "Suma de cargas al cuadrado" + (" (rotada)" if k > 1 and rotacion == "varimax" else ""), "% de la varianza ", "% acumulado "], filas,
                         notas=[f"Se extrajeron {k} {'componente' if k == 1 else 'componentes'}" + (" (los de autovalor mayor que 1, criterio de Kaiser)." if not (1 <= pedido <= p) else " (el número que usted pidió)."),
                                "Método de extracción: componentes principales."]))
    # gráfico de sedimentación
    lz = _Lienzo(0.5, p + 0.5, 0, max(valores) * 1.1, "Número de componente", "Autovalor", [str(i + 1) for i in range(p)] if p <= 20 else None)
    lz.p.append(f'<line x1="{lz.px(0.5):.1f}" y1="{lz.py(1):.1f}" x2="{lz.px(p + 0.5):.1f}" y2="{lz.py(1):.1f}" stroke="{ROJO}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    lz.p.append(f'<polyline points="{" ".join(f"{lz.px(i + 1):.1f},{lz.py(v):.1f}" for i, v in enumerate(valores))}" fill="none" stroke="{AZUL}" stroke-width="2"/>')
    for i, v in enumerate(valores):
        lz.p.append(f'<circle cx="{lz.px(i + 1):.1f}" cy="{lz.py(v):.1f}" r="4" fill="{AZUL}"><title>Componente {i + 1}: {_n(v)}</title></circle>')
    bloques.append(figura("Gráfico de sedimentación", lz.svg("Autovalores por componente"),
                          ["La línea punteada marca el autovalor 1. El «codo» de la curva es otra pista de cuántos factores retener."]))
    comunal = (L ** 2).sum(axis=1)
    bloques.append(tabla("Comunalidades", ["Variable", "Inicial", "Extracción", "KMO de la variable"],
                         [[etiqueta(ds, v), 1.0, comunal[i], k_var[i]] for i, v in enumerate(variables)],
                         notas=["La comunalidad es la parte de cada variable que explican los factores retenidos; por debajo de 0.40 la variable queda mal representada."]))
    cab = ["Variable"] + [f"Componente {j + 1}" for j in range(k)]
    asignada = np.argmax(np.abs(rotada), axis=1)
    orden_vars = sorted(range(p), key=lambda i: (asignada[i], -abs(rotada[i, asignada[i]])))
    nombre = "Matriz de componentes rotados" if k > 1 and rotacion == "varimax" else "Matriz de componentes"
    bloques.append(tabla(nombre, cab, [[etiqueta(ds, variables[i])] + [float(x) for x in rotada[i]] for i in orden_vars],
                         notas=[("Rotación varimax con normalización de Kaiser. " if k > 1 and rotacion == "varimax" else "")
                                + "Las variables van ordenadas por el componente donde más cargan. Una carga de 0.50 o más indica que la variable pertenece a ese componente; "
                                "si carga alto en dos, es ambigua."]))
    cruzadas = [variables[i] for i in range(p) if k > 1 and np.sort(np.abs(rotada[i]))[-2] >= 0.4 and np.max(np.abs(rotada[i])) >= 0.4]
    if cruzadas:
        bloques.append(texto("Variables con carga de 0.40 o más en dos componentes: " + ", ".join(cruzadas) + ". Revise si conviene retirarlas o si el concepto se reparte entre dos factores.", "aviso"))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


# ---------------------------------------------------------------- conglomerados
def _inercia(X: np.ndarray, centros: np.ndarray, etiquetas: np.ndarray) -> float:
    return float(((X - centros[etiquetas]) ** 2).sum())


def _kmedias(X: np.ndarray, k: int, semilla: int = 2026) -> tuple[np.ndarray, np.ndarray]:
    """K-medias con varios arranques (k-means++): se queda con la solución de menor inercia. Reproducible."""
    mejor = None
    for i in range(10):
        c, e = kmeans2(X, k, minit="++", seed=semilla + i, iter=100)
        if len(np.unique(e)) < k:
            continue
        w = _inercia(X, c, e)
        if mejor is None or w < mejor[0]:
            mejor = (w, c, e)
    if mejor is None:
        raise ValueError("no se pudo formar ese número de grupos con estos datos")
    return mejor[1], mejor[2]


def conglomerados_k_medias(ds: Dataset, variables: list[str], k: int | str = 3, estandarizar: bool = True, guardar_como: str = "") -> Salida:
    titulo, proc = "Conglomerados de K-medias", "conglomerados_k_medias"
    try:
        k = int(k)
    except (TypeError, ValueError):
        return _error(titulo, proc, "El número de conglomerados debe ser un entero (por ejemplo, 3).")
    df = _datos(ds, variables)
    n = len(df)
    if k < 2 or k > 10:
        return _error(titulo, proc, "El número de conglomerados debe estar entre 2 y 10.")
    if n < k * 2:
        return _error(titulo, proc, "No hay casos suficientes para ese número de conglomerados.")
    de = df.std(ddof=1).replace(0, 1)
    X = ((df - df.mean()) / de).values if estandarizar else df.values.astype(float)
    try:
        centros, etq = _kmedias(X, k)
    except ValueError as e:
        return _error(titulo, proc, f"K-medias falló: {e}.")
    orden = np.argsort(-np.bincount(etq, minlength=k))               # el grupo 1 es el más grande: salida estable
    mapa = {viejo: nuevo for nuevo, viejo in enumerate(orden)}
    etq = np.array([mapa[e] for e in etq])
    bloques = []
    if str(guardar_como or "").strip():
        try:
            bloques.append(texto(_guardar_grupo(ds, guardar_como, df.index, etq + 1, f"Conglomerado de K-medias (k = {k}) con {', '.join(variables)}")))
        except ValueError as e:
            bloques.append(texto(f"No se guardó la variable: {e}.", "aviso"))
    tam = np.bincount(etq, minlength=k)
    bloques.append(tabla("Número de casos en cada conglomerado", ["Conglomerado", "Casos", "%"],
                         [[j + 1, int(tam[j]), 100 * tam[j] / n] for j in range(k)] + [["Total", n, 100]], dec=1,
                         notas=["Variables tipificadas (media 0, desviación 1) antes de agrupar: así ninguna pesa más por estar en una escala mayor." if estandarizar
                                else "Variables en su escala original: las de números más grandes pesan más en la distancia."]))
    medias = df.groupby(etq).mean()
    bloques.append(tabla("Centros de los conglomerados (medias en la escala original)", ["Variable"] + [f"Conglomerado {j + 1}" for j in range(k)],
                         [[etiqueta(ds, v)] + [float(medias.loc[j, v]) for j in range(k)] for v in variables]))
    filas = []
    for v in variables:
        grupos = [df[v].values[etq == j] for j in range(k)]
        f, p = stats.f_oneway(*grupos)
        sce = sum(len(g) * (g.mean() - df[v].mean()) ** 2 for g in grupos)
        sct = float(((df[v] - df[v].mean()) ** 2).sum())
        filas.append([etiqueta(ds, v), f, p_valor(float(p)), sce / sct if sct > 0 else None])
    bloques.append(tabla("ANOVA", ["Variable", "F", "Sig.", "Eta cuadrado"], filas,
                         notas=["Sirve solo para ver qué variables separan más los grupos (F más alta): los grupos se formaron para maximizar esas diferencias, "
                                "así que estas significaciones no son una prueba de hipótesis."]))
    # método del codo
    ks = list(range(1, min(8, n // 2) + 1))
    inercias = [float(((X - X.mean(axis=0)) ** 2).sum())]
    for kk in ks[1:]:
        try:
            c, e = _kmedias(X, kk)
            inercias.append(_inercia(X, c, e))
        except ValueError:
            inercias.append(float("nan"))
    lz = _Lienzo(0.5, len(ks) + 0.5, 0, max(x for x in inercias if x == x) * 1.08, "Número de conglomerados (k)", "Suma de cuadrados dentro de los grupos", [str(x) for x in ks])
    pts = [(i + 1, w) for i, w in enumerate(inercias) if w == w]
    lz.p.append(f'<polyline points="{" ".join(f"{lz.px(a):.1f},{lz.py(b):.1f}" for a, b in pts)}" fill="none" stroke="{AZUL}" stroke-width="2"/>')
    for a, b in pts:
        lz.p.append(f'<circle cx="{lz.px(a):.1f}" cy="{lz.py(b):.1f}" r="{6 if a == k else 4}" fill="{ROJO if a == k else AZUL}"/>')
    bloques.append(figura("Método del codo", lz.svg("Suma de cuadrados dentro de los grupos según el número de conglomerados"),
                          ["El punto rojo es el número que usted eligió. Busque el «codo»: el k a partir del cual agregar otro grupo ya casi no reduce la suma de cuadrados."]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)


METODOS = {"ward": "Ward", "average": "Vinculación promedio entre grupos", "complete": "Vecino más lejano", "single": "Vecino más próximo"}


def conglomerados_jerarquico(ds: Dataset, variables: list[str], metodo: str = "ward", estandarizar: bool = True, guardar_como: str = "") -> Salida:
    titulo, proc = "Conglomerados jerárquicos", "conglomerados_jerarquico"
    df = _datos(ds, variables)
    n = len(df)
    if n < 3:
        return _error(titulo, proc, "Se necesitan al menos tres casos completos.")
    if n > 400:
        return _error(titulo, proc, f"Hay {n} casos: el conglomerado jerárquico y su dendrograma son para bases pequeñas (hasta 400). Con bases grandes use K-medias.")
    metodo = metodo if metodo in METODOS else "ward"
    de = df.std(ddof=1).replace(0, 1)
    X = ((df - df.mean()) / de).values if estandarizar else df.values.astype(float)
    Z = hierarchy.linkage(X, method=metodo, metric="euclidean")
    bloques = []
    ult = Z[-min(10, len(Z)):]
    filas = []
    for i, (a, b, d, tam) in enumerate(ult[::-1]):
        grupos = i + 1
        previo = ult[::-1][i + 1][2] if i + 1 < len(ult) else None
        filas.append([grupos, d, None if previo is None else d - previo, int(tam)])
    bloques.append(tabla("Historial de conglomeración (últimas etapas)", ["Grupos que quedan tras la fusión", "Distancia de fusión", "Salto frente a la etapa anterior", "Casos en el grupo formado"], filas,
                         notas=[f"Método: {METODOS[metodo]}; distancia euclídea" + ("; variables tipificadas." if estandarizar else "."),
                                "Un salto grande en la distancia indica que se están uniendo grupos muy distintos: el número de grupos anterior a ese salto suele ser una buena solución."]))
    saltos = [(f[2], f[0] + 1) for f in filas if f[2] is not None and f[0] + 1 <= 8]
    sugerido = max(saltos)[1] if saltos else 2
    etq = hierarchy.fcluster(Z, t=sugerido, criterion="maxclust")
    if str(guardar_como or "").strip():
        try:
            bloques.append(texto(_guardar_grupo(ds, guardar_como, df.index, etq, f"Conglomerado jerárquico ({METODOS[metodo]}, {sugerido} grupos) con {', '.join(variables)}")))
        except ValueError as e:
            bloques.append(texto(f"No se guardó la variable: {e}.", "aviso"))
    bloques.append(tabla(f"Solución sugerida: {sugerido} conglomerados", ["Conglomerado", "Casos", "%"] + [etiqueta(ds, v) for v in variables],
                         [[j, int((etq == j).sum()), 100 * (etq == j).sum() / n] + [float(df[v].values[etq == j].mean()) for v in variables] for j in sorted(set(etq))],
                         notas=["Es la solución anterior al salto más grande (entre 2 y 8 grupos). Las columnas de las variables son la media de cada grupo en la escala original."]))
    # dendrograma
    dn = hierarchy.dendrogram(Z, no_plot=True, color_threshold=0)
    xs = [x for seg in dn["icoord"] for x in seg]
    lz = _Lienzo(min(xs) - 5, max(xs) + 5, 0, max(Z[:, 2]) * 1.05, f"Casos ({n})", "Distancia de fusión", [])
    for ic, dc in zip(dn["icoord"], dn["dcoord"]):
        pts = " ".join(f"{lz.px(a):.1f},{lz.py(b):.1f}" for a, b in zip(ic, dc))
        lz.p.append(f'<polyline points="{pts}" fill="none" stroke="{AZUL}" stroke-width="1.3"/>')
    if len(Z) >= sugerido and sugerido >= 2:
        corte = (Z[-sugerido, 2] + Z[-sugerido + 1, 2]) / 2
        lz.p.append(f'<line x1="{lz.px(lz.x0):.1f}" y1="{lz.py(corte):.1f}" x2="{lz.px(lz.x1):.1f}" y2="{lz.py(corte):.1f}" stroke="{ROJO}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    if n <= 40:
        for pos, hoja in zip(sorted(set(x for seg, dseg in zip(dn["icoord"], dn["dcoord"]) for x, d in zip(seg, dseg) if d == 0)), dn["ivl"]):
            lz.p.append(f'<text x="{lz.px(pos):.1f}" y="{lz.py(0) + 14:.1f}" text-anchor="middle" font-size="9" fill="{TINTA}">{int(hoja) + 1}</text>')
    bloques.append(figura("Dendrograma", lz.svg("Dendrograma de los casos"),
                          [f"La línea punteada corta el árbol en {sugerido} grupos." + (" Los números de abajo son las filas de los casos." if n <= 40 else "")]))
    return Salida(titulo=titulo, procedimiento=proc, bloques=bloques)
