"""Modelos de ecuaciones estructurales con semopy (sintaxis tipo lavaan)."""
from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
import semopy

from ..almacen import Dataset
from ..formato import p_valor, r, tabla, texto
from ..modelos import BloqueGrafo, Salida
from .sem_calidad import bloques_estructura, bloques_medicion

# MLM: máxima verosimilitud con errores típicos y chi-cuadrado robustos (Satorra-Bentler); la estimación es la misma de ML
ESTIMADORES = {"ML": "MLW", "MLM": "MLW", "ULS": "ULS", "GLS": "GLS", "DWLS": "DWLS", "FIML": "FIML"}
OPERADORES = {"=~": "Modelo de medición (cargas)", "~": "Modelo estructural (regresiones)", "~~": "Varianzas y covarianzas"}


def _srmr(modelo) -> float | None:
    """semopy no trae SRMR; se calcula desde la covarianza muestral y la implicada."""
    try:
        sigma, _ = modelo.calc_sigma()
        s = modelo.mx_cov
        d = np.sqrt(np.diag(s))
        res = (s - sigma) / np.outer(d, d)
        tri = res[np.tril_indices_from(res)]
        return float(np.sqrt(np.mean(tri ** 2)))
    except Exception:
        return None


def _variables_del_modelo(sintaxis: str) -> list[str]:
    nombres = set()
    for linea in sintaxis.splitlines():
        linea = linea.split("#")[0].strip()
        if not linea:
            continue
        for op in ("=~", "~~", "~"):
            if op in linea:
                izq, der = linea.split(op, 1)
                nombres.add(izq.strip())
                for term in der.split("+"):
                    term = term.strip()
                    if "*" in term:
                        term = term.split("*", 1)[1].strip()
                    if term:
                        nombres.add(term)
                break
    return sorted(nombres)


MAX_REPLICAS = 2000       # cada remuestreo vuelve a estimar el modelo entero: más de esto tarda demasiado en línea
SEP = "__x__"             # nombre interno de la columna producto de una interacción: a__x__b


def _interacciones(sintaxis: str) -> tuple[str, dict[str, tuple[str, str]]]:
    """Reescribe las interacciones (a:b) como una columna producto y devuelve {columna: (a, b)}.

    Con covarianzas solo se admite entre variables medidas: el producto de dos constructos latentes no se puede
    calcular con los datos (para eso está PLS-SEM)."""
    latentes = {l.split("#")[0].split("=~")[0].strip() for l in sintaxis.splitlines() if "=~" in l.split("#")[0]}
    productos: dict[str, tuple[str, str]] = {}
    lineas = []
    for cruda in sintaxis.splitlines():
        linea = cruda.split("#")[0]
        if ":" not in linea or "=~" in linea or "~~" in linea or "~" not in linea:
            lineas.append(cruda)
            continue
        izq, der = linea.split("~", 1)
        terminos = []
        for t in der.split("+"):
            if ":" not in t:
                terminos.append(t.strip())
                continue
            partes = [x.strip() for x in t.split("*")[-1].split(":")]
            if len(partes) != 2 or not all(partes) or partes[0] == partes[1]:
                raise ValueError(f"No se entiende la interacción «{t.strip()}»: se escribe con dos nombres distintos, como x:m.")
            en_latentes = [x for x in partes if x in latentes]
            if en_latentes:
                raise ValueError(f"Este modelo tiene una moderación entre conceptos ({partes[0]} × {partes[1]}) y el método elegido no puede calcularla. "
                                 "Qué hacer: cambie el método de estimación a «Mínimos cuadrados parciales (PLS-SEM)» y vuelva a estimar. "
                                 "(Con el método actual la moderación solo funciona entre variables medidas, no entre conceptos.)")
            faltan = [x for x in partes if x not in [y.strip() for y in der.split("+")]]
            if faltan:
                raise ValueError(f"Para estimar la interacción {partes[0]}:{partes[1]}, {' y '.join(faltan)} también debe ir como predictor en la misma línea.")
            col = f"{partes[0]}{SEP}{partes[1]}"
            productos[col] = (partes[0], partes[1])
            terminos.append(col)
        lineas.append(f"{izq.strip()} ~ {' + '.join(terminos)}")
    return "\n".join(lineas), productos


def _con_productos(df: pd.DataFrame, productos: dict[str, tuple[str, str]]) -> pd.DataFrame:
    """Añade el producto de cada par de variables, centradas en su media (así los efectos principales se leen en la media)."""
    if not productos:
        return df
    df = df.copy()
    for col, (a, b) in productos.items():
        df[col] = (df[a] - df[a].mean()) * (df[b] - df[b].mean())
    return df


def _nombres_visibles(est: pd.DataFrame) -> pd.DataFrame:
    for col in ("lval", "rval"):
        est[col] = [str(x).replace(SEP, ":") for x in est[col]]
    return est


def _remuestrear(sintaxis: str, base: pd.DataFrame, productos: dict, obj: str, replicas: int, semilla: int = 20261207) -> list[dict]:
    """Bootstrap de casos: en cada remuestreo se vuelve a estimar el modelo y se guardan sus regresiones
    {(explicada, predictor): (coeficiente, estandarizado)}."""
    rng = np.random.default_rng(semilla)
    n = len(base)
    salida = []
    for _ in range(replicas):
        d = _con_productos(base.iloc[rng.integers(0, n, n)].reset_index(drop=True), productos)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = semopy.Model(sintaxis)
                m.fit(d, obj=obj)
                e = _nombres_visibles(m.inspect(std_est=True))
        except Exception:  # noqa: BLE001 - un remuestreo que no se puede estimar se descarta
            continue
        reg = e[e["op"] == "~"]
        fila = {(l, r_): (_float(v), _float(s)) for l, r_, v, s in zip(reg["lval"], reg["rval"], reg["Estimate"], reg["Est. Std"])}
        if all(math.isfinite(v) for v, _ in fila.values()):
            salida.append(fila)
    return salida


def _hay_error(salida: Salida) -> bool:
    return any(b.tipo == "texto" and b.nivel == "error" for b in salida.bloques)


def _con_grupos(salida: Salida, grupo: str, armar) -> Salida:
    """Antepone a la salida la comparación entre grupos; `armar` devuelve (grupos, bloques)."""
    from . import multigrupo as mg
    if _hay_error(salida):
        return salida
    try:
        grupos, bloques = armar(mg)
    except mg.ErrorGrupos as e:
        salida.bloques.insert(0, texto(f"No se hizo la comparación entre grupos. {e}", "aviso"))
        return salida
    except Exception as e:  # noqa: BLE001 - la comparación no debe tumbar la salida principal
        salida.bloques.insert(0, texto(f"No se pudo hacer la comparación entre grupos: {e}", "aviso"))
        return salida
    salida.bloques[:0] = mg.encabezado(grupo, grupos) + bloques + [texto(mg.CIERRE)]
    return salida


def ajustar_sem(ds: Dataset, sintaxis: str, estimador: str = "ML", estandarizado: bool = True, replicas: int | None = None,
                grupo: str = "", prediccion: bool = False) -> Salida:
    grupo = (grupo or "").strip()
    if estimador == "PLS":                      # mínimos cuadrados parciales: otro método, misma sintaxis y mismo diagrama
        from . import pls
        replicas = 1000 if replicas is None else replicas
        salida = pls.ajustar_pls(ds, sintaxis, replicas=replicas, estandarizado=estandarizado, prediccion=bool(prediccion))
        if not grupo:
            return salida

        def armar_pls(mg):
            esp = pls.leer_sintaxis(sintaxis.strip())
            if esp.superiores:
                raise mg.ErrorGrupos("Con constructos de orden superior la comparación entre grupos en PLS-SEM todavía no está disponible: "
                                     "compare los grupos con el modelo de las dimensiones, sin el constructo de orden superior.")
            grupos = mg.separar(ds, grupo, esp.indicadores_base)
            return grupos, mg.bloques_pls(grupos, esp, max(0, min(int(replicas or 0), pls.MAX_REPLICAS)))
        return _con_grupos(salida, grupo, armar_pls)
    sintaxis = sintaxis.strip()
    if not sintaxis:
        return Salida(titulo="SEM", procedimiento="sem", bloques=[texto("La sintaxis del modelo está vacía.", "error")])
    if "<~" in sintaxis:
        return Salida(titulo="SEM", procedimiento="sem", bloques=[texto(
            "Los constructos formativos (<~) solo se estiman con mínimos cuadrados parciales: elija el método PLS-SEM.", "error")])
    try:
        sintaxis, productos = _interacciones(sintaxis)
    except ValueError as e:
        return Salida(titulo="SEM", procedimiento="sem", bloques=[texto(str(e), "error")])
    try:
        modelo = semopy.Model(sintaxis)
    except Exception as e:  # sintaxis mal formada
        return Salida(titulo="SEM", procedimiento="sem", bloques=[texto(f"No se pudo leer la sintaxis: {e}", "error")])
    latentes = set(modelo.vars.get("latent", []))
    observadas = [v for v in _variables_del_modelo(sintaxis) if v not in latentes and v not in productos]
    faltan = [v for v in observadas if v not in ds.df.columns]
    if faltan:
        return Salida(titulo="SEM", procedimiento="sem",
                      bloques=[texto(f"Variables observadas que no están en los datos: {', '.join(faltan)}", "error")])
    df = ds.perdidos_como_nan(observadas).apply(pd.to_numeric, errors="coerce")
    obj = ESTIMADORES.get(estimador, "MLW")
    if obj != "FIML" or productos:
        df = df.dropna()
    base = df
    df = _con_productos(base, productos)
    n = len(df)
    try:
        modelo.fit(df, obj=obj)
    except Exception as e:
        return Salida(titulo="SEM", procedimiento="sem", bloques=[texto(f"La estimación falló: {e}", "error")])

    est = _nombres_visibles(modelo.inspect(std_est=True))
    # el modelo como matrices con sus derivadas: de ahí salen los índices de modificación y la corrección robusta
    lineal = robusto = None
    aviso_robusto = None
    if obj == "MLW":
        try:
            from . import sem_derivadas
            en_datos = list(modelo.vars["observed"])
            lineal = sem_derivadas.ModeloLineal(est, [c.replace(SEP, ":") for c in en_datos], modelo.mx_cov, n)
            if estimador == "MLM":
                if len(en_datos) > sem_derivadas.MAX_VARIABLES:
                    aviso_robusto = f"La corrección robusta admite hasta {sem_derivadas.MAX_VARIABLES} variables observadas; el modelo tiene {len(en_datos)}. Se muestran los resultados de máxima verosimilitud sin corregir."
                else:
                    robusto = lineal.robusto(df[en_datos].to_numpy(float))
                    est = sem_derivadas.aplicar_robusto(est, lineal, robusto)
        except Exception:  # noqa: BLE001 - un cálculo adicional no debe tumbar la salida principal
            if estimador == "MLM" and robusto is None:
                aviso_robusto = "No se pudo calcular la corrección robusta: se muestran los resultados de máxima verosimilitud sin corregir."
    dimensiones = _dimensiones(sintaxis, latentes)
    est["clase"] = [_clase(f, latentes, dimensiones) for _, f in est.iterrows()]
    bloques = []
    for clase, titulo in OPERADORES.items():
        sub = est[est["clase"] == clase]
        if sub.empty:
            continue
        filas = []
        for _, fila in sub.iterrows():
            if clase == "=~":
                izq, der = fila["rval"], fila["lval"]      # semopy escribe indicador ~ latente
            else:
                izq, der = fila["lval"], fila["rval"]
            filas.append([izq.replace(":", " × "), clase, der.replace(":", " × "), _float(fila["Estimate"]), _float(fila.get("Est. Std")),
                          _float(fila.get("Std. Err")), _float(fila.get("z-value")),
                          p_valor(_float(fila.get("p-value")))])
        bloques.append(tabla(titulo, ["Variable", "Op.", "Variable", "Estimación", "Estandarizada",
                                      "Error típ.", "z", "Sig."], filas,
                             notas=(["Los parámetros sin error típico son los fijados a 1 para identificar el constructo."] if clase == "=~" else [])
                             + (["Errores típicos robustos (Satorra-Bentler): no suponen que las respuestas sigan la curva normal."] if robusto and clase != "~~" else [])))
    if aviso_robusto:
        bloques.append(texto(aviso_robusto, "aviso"))

    try:
        st = semopy.calc_stats(modelo).iloc[0]
        chi2, gl, p = st["chi2"], st["DoF"], st["chi2 p-value"]
        filas = [["Chi-cuadrado", chi2], ["gl", gl], ["Sig. (chi-cuadrado)", p_valor(_float(p))],
                 ["Chi-cuadrado / gl", chi2 / gl if gl else None],
                 ["CFI", st["CFI"]], ["TLI", st["TLI"]], ["NFI", st["NFI"]], ["GFI", st["GFI"]], ["AGFI", st["AGFI"]],
                 ["RMSEA", st["RMSEA"]], ["SRMR", _srmr(modelo)],
                 ["AIC", st["AIC"]], ["BIC", st["BIC"]], ["Log-verosimilitud", st["LogLik"]]]
        notas = [f"Estimador: {'máxima verosimilitud robusta (MLM, Satorra-Bentler)' if estimador == 'MLM' else estimador}. N = {n}.",
                 "Referencias habituales: CFI y TLI ≥ 0.90 (mejor ≥ 0.95); RMSEA ≤ 0.08 (mejor ≤ 0.06); SRMR ≤ 0.08."]
        if robusto:
            from . import sem_derivadas
            filas[4:4] = sem_derivadas.filas_ajuste_robusto(robusto)
            notas.append("Con el estimador robusto lea el chi-cuadrado, el CFI, el TLI y el RMSEA robustos: corrigen el efecto de las respuestas que no siguen la curva normal. "
                         "Un factor de corrección por encima de 1 indica colas más pesadas que las de la normal; cerca de 1, que la corrección casi no cambia nada.")
        bloques.append(tabla("Índices de ajuste global", ["Índice", "Valor"], filas, notas=notas))
        if lineal is not None:
            try:
                bloques.extend(sem_derivadas_bloques(lineal))
            except Exception as e:  # noqa: BLE001
                bloques.append(texto(f"No se pudieron calcular los índices de modificación: {e}", "aviso"))
    except Exception as e:
        bloques.append(texto(f"No se pudieron calcular los índices de ajuste: {e}", "aviso"))

    try:
        replicas = max(0, min(int(replicas or 0), MAX_REPLICAS))
    except (TypeError, ValueError):
        replicas = 0
    boot = _remuestrear(sintaxis, base, productos, obj, replicas) if replicas else None
    if replicas:
        if boot and len(boot) >= 30:
            bloques.append(texto(f"Remuestreo (bootstrapping): el modelo se volvió a estimar con {len(boot)} muestras sacadas de sus datos"
                                 + (f"; {replicas - len(boot)} no se pudieron estimar y se descartaron" if len(boot) < replicas else "")
                                 + ". De ahí salen los intervalos de los efectos indirectos" + (" y de la moderación." if productos else ".")))
        else:
            boot = None
            bloques.append(texto("No se pudo hacer el remuestreo: el modelo no se deja estimar en las muestras repetidas.", "aviso"))
    desv = {m: float(base[m].std(ddof=1)) for _, m in productos.values()}
    for armar, que in ((lambda: bloques_medicion(modelo, est, latentes, df), "la confiabilidad y la validez"),
                       (lambda: bloques_estructura(modelo, est, boot, desv, base), "el R cuadrado y los efectos indirectos")):
        try:
            bloques.extend(armar())
        except Exception as e:  # noqa: BLE001 - un cálculo adicional no debe tumbar la salida principal
            bloques.append(texto(f"No se pudo calcular {que}: {e}", "aviso"))

    bloques.append(_grafo(modelo, est, latentes, estandarizado))
    salida = Salida(titulo="Modelo de ecuaciones estructurales", procedimiento="sem", bloques=bloques)
    if not grupo:
        return salida

    def armar_cb(mg):
        grupos = mg.separar(ds, grupo, observadas)
        cargas = est[est["clase"] == "=~"]
        medicion = {lat: [i for i in cargas.loc[cargas["rval"] == lat, "lval"] if i not in latentes] for lat in dict.fromkeys(cargas["rval"])}
        medicion = {lat: items for lat, items in medicion.items() if items}     # un constructo de orden superior no tiene preguntas propias
        return grupos, (mg.bloques_invarianza_cb(grupos, medicion)
                        + mg.bloques_rutas_cb(grupos, sintaxis, obj, lambda d: _con_productos(d, productos)))
    return _con_grupos(salida, grupo, armar_cb)


def sem_derivadas_bloques(lineal) -> list:
    from . import sem_derivadas
    return sem_derivadas.bloques_modificacion(lineal)


def _float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def _dimensiones(sintaxis: str, latentes: set[str]) -> set[tuple[str, str]]:
    """Orden superior: los pares (dimensión, constructo superior) de las líneas `G =~ F1 + F2` en las que F1 y F2 son
    constructos. semopy las devuelve igual que una regresión F1 ~ G; hay que saber cuáles se declararon como medición."""
    pares = set()
    for linea in sintaxis.splitlines():
        linea = linea.split("#")[0]
        if "=~" not in linea:
            continue
        izq, der = linea.split("=~", 1)
        for termino in der.split("+"):
            termino = termino.split("*", 1)[-1].strip()
            if termino in latentes and termino != izq.strip():
                pares.add((termino, izq.strip()))
    return pares


def _clase(fila, latentes: set[str], dimensiones: set[tuple[str, str]] = frozenset()) -> str:
    """semopy usa '~' tanto para cargas (indicador ~ latente) como para regresiones."""
    if fila["op"] == "~~":
        return "~~"
    if fila["op"] == "~" and fila["rval"] in latentes and (fila["lval"] not in latentes or (fila["lval"], fila["rval"]) in dimensiones):
        return "=~"
    return "~"


def _grafo(modelo, est: pd.DataFrame, latentes: set[str], estandarizado: bool) -> BloqueGrafo:
    nodos, vistos = [], set()
    for _, fila in est.iterrows():
        for nombre in (fila["lval"], fila["rval"]):
            if nombre in vistos:
                continue
            vistos.add(nombre)
            nodos.append({"id": nombre, "tipo": "latente" if nombre in latentes else "observada"})
    aristas = []
    col = "Est. Std" if estandarizado and "Est. Std" in est.columns else "Estimate"
    for i, fila in est.iterrows():
        op = fila["clase"] if "clase" in est.columns else fila["op"]
        valor = r(_float(fila[col]), 3)
        p = _float(fila.get("p-value"))
        if op == "=~":
            aristas.append({"id": f"e{i}", "origen": fila["rval"], "destino": fila["lval"], "tipo": "carga",
                            "valor": valor, "p": r(p, 3)})
        elif op == "~":
            aristas.append({"id": f"e{i}", "origen": fila["rval"], "destino": fila["lval"], "tipo": "regresion",
                            "valor": valor, "p": r(p, 3)})
        elif op == "~~" and fila["lval"] != fila["rval"]:
            aristas.append({"id": f"e{i}", "origen": fila["lval"], "destino": fila["rval"], "tipo": "covarianza",
                            "valor": valor, "p": r(p, 3)})
    return BloqueGrafo(titulo="Diagrama de rutas" + (" (estandarizado)" if estandarizado else ""),
                       nodos=nodos, aristas=aristas)
