"""Transformaciones de la base de datos, como en los menús Datos y Transformar de SPSS: calcular una variable,
recodificar, ordenar los casos y seleccionar casos.

Calcular, recodificar y ordenar cambian la base abierta. Seleccionar casos NO borra nada: crea una base nueva con los
casos que cumplen la condición y deja la original como estaba.

Las fórmulas se leen con el analizador de Python, pero solo se aceptan números, nombres de variables, operaciones
aritméticas, comparaciones y las funciones de la lista: nada más se ejecuta.
"""
from __future__ import annotations

import ast
import re

import numpy as np
import pandas as pd

from .almacen import Dataset
from .formato import etiqueta, tabla, texto
from .modelos import Salida, Variable

NOMBRE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_]*")
_OPERADORES = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
_NODOS = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.Call, ast.Name, ast.Load, ast.Constant) + _OPERADORES
FUNCIONES = "ln, raiz, abs, exp, redondear, min, max, media, suma, si(condición, a, b), y(a, b), o(a, b), no(a)"


class _Evaluador:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.n = len(df)
        self.usadas: set[str] = set()

    def _serie(self, v) -> pd.Series:
        return v if isinstance(v, pd.Series) else pd.Series(float(v), index=self.df.index)

    def ev(self, nodo):
        if isinstance(nodo, ast.Expression):
            return self.ev(nodo.body)
        if isinstance(nodo, ast.Constant):
            if isinstance(nodo.value, bool) or not isinstance(nodo.value, (int, float)):
                raise ValueError("solo se admiten números (el texto no se puede usar en una fórmula)")
            return float(nodo.value)
        if isinstance(nodo, ast.Name):
            if nodo.id not in self.df.columns:
                raise ValueError(f"no existe la variable «{nodo.id}»")
            s = pd.to_numeric(self.df[nodo.id], errors="coerce")
            if s.notna().sum() == 0 and self.df[nodo.id].notna().sum() > 0:
                raise ValueError(f"«{nodo.id}» es una variable de texto: no se puede usar en una fórmula")
            self.usadas.add(nodo.id)
            return s.astype(float)
        if isinstance(nodo, ast.UnaryOp):
            v = self.ev(nodo.operand)
            return -v if isinstance(nodo.op, ast.USub) else v
        if isinstance(nodo, ast.BinOp):
            a, b = self.ev(nodo.left), self.ev(nodo.right)
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                if isinstance(nodo.op, ast.Add): r = a + b
                elif isinstance(nodo.op, ast.Sub): r = a - b
                elif isinstance(nodo.op, ast.Mult): r = a * b
                elif isinstance(nodo.op, ast.Div): r = a / b
                elif isinstance(nodo.op, ast.Pow): r = a ** b
                else: r = a % b
            return r.replace([np.inf, -np.inf], np.nan) if isinstance(r, pd.Series) else (r if np.isfinite(r) else float("nan"))
        if isinstance(nodo, ast.Compare):
            if len(nodo.ops) != 1:
                raise ValueError("escriba una sola comparación a la vez; para unir dos use y(a, b) u o(a, b)")
            a, b = self._serie(self.ev(nodo.left)), self._serie(self.ev(nodo.comparators[0]))
            op = nodo.ops[0]
            r = (a < b if isinstance(op, ast.Lt) else a <= b if isinstance(op, ast.LtE) else a > b if isinstance(op, ast.Gt)
                 else a >= b if isinstance(op, ast.GtE) else a == b if isinstance(op, ast.Eq) else a != b)
            return r.astype(float).where(a.notna() & b.notna())          # una comparación con un dato perdido queda perdida
        if isinstance(nodo, ast.Call):
            if not isinstance(nodo.func, ast.Name) or nodo.keywords:
                raise ValueError("función no admitida")
            f = nodo.func.id.lower()
            args = [self.ev(x) for x in nodo.args]
            una = {"abs": np.abs, "raiz": np.sqrt, "sqrt": np.sqrt, "ln": np.log, "log": np.log, "exp": np.exp, "redondear": np.round}
            if f in una and len(args) == 1:
                with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                    r = una[f](self._serie(args[0]))
                return r.replace([np.inf, -np.inf], np.nan)
            if f == "redondear" and len(args) == 2:
                return self._serie(args[0]).round(int(float(args[1]))) if not isinstance(args[1], pd.Series) else self._serie(args[0]).round()
            if f in ("min", "max", "media", "suma") and args:
                m = pd.concat([self._serie(x) for x in args], axis=1)
                if f == "media":
                    return m.mean(axis=1, skipna=True)                     # como MEAN de SPSS: con los valores que haya
                if f == "suma":
                    return m.sum(axis=1, skipna=False)
                return m.min(axis=1, skipna=False) if f == "min" else m.max(axis=1, skipna=False)
            if f == "si" and len(args) == 3:
                c = self._serie(args[0])
                return pd.Series(np.where(c != 0, self._serie(args[1]), self._serie(args[2])), index=self.df.index).where(c.notna())
            if f in ("y", "o") and len(args) >= 2:
                m = pd.concat([self._serie(x) for x in args], axis=1)
                r = (m != 0).all(axis=1) if f == "y" else (m != 0).any(axis=1)
                return r.astype(float).where(m.notna().all(axis=1))
            if f == "no" and len(args) == 1:
                c = self._serie(args[0])
                return (c == 0).astype(float).where(c.notna())
            raise ValueError(f"no conozco la función «{nodo.func.id}» (o le faltan datos). Funciones: {FUNCIONES}")
        raise ValueError("expresión no admitida")


def evaluar(ds: Dataset, formula: str) -> tuple[pd.Series, set[str]]:
    formula = str(formula or "").strip().replace("^", "**")
    if not formula:
        raise ValueError("escriba la fórmula")
    try:
        arbol = ast.parse(formula, mode="eval")
    except SyntaxError as e:
        raise ValueError("la fórmula no se entiende; revise paréntesis y operadores. Para comparar use == (dos signos igual)") from e
    for n in ast.walk(arbol):
        if not isinstance(n, _NODOS):
            raise ValueError("la fórmula usa algo que no se admite (solo números, variables, + − * / ^, comparaciones y las funciones de la lista)")
    e = _Evaluador(ds.perdidos_como_nan())
    r = e.ev(arbol)
    return e._serie(r), e.usadas


def _nombre_valido(nombre: str) -> str:
    nombre = str(nombre or "").strip()
    if not NOMBRE.fullmatch(nombre):
        raise ValueError(f"«{nombre}» no sirve como nombre de variable: use letras, números y guion bajo, sin espacios, y empiece por una letra")
    return nombre


def _poner(ds: Dataset, nombre: str, valores: pd.Series, variable: Variable) -> bool:
    existia = nombre in ds.df.columns
    ds.df[nombre] = valores.values
    ds.variables = [v for v in ds.variables if v.nombre != nombre] + [variable] if not existia else [variable if v.nombre == nombre else v for v in ds.variables]
    return existia


def calcular_variable(ds: Dataset, nombre: str, formula: str, etiqueta_variable: str = "") -> Salida:
    titulo = "Calcular variable"
    nombre = _nombre_valido(nombre)
    valores, usadas = evaluar(ds, formula)
    if not usadas:
        raise ValueError("la fórmula no usa ninguna variable de la base")
    enteros = bool(valores.dropna().apply(float.is_integer).all()) if valores.notna().any() else False
    var = Variable(nombre=nombre, tipo="numerica", decimales=0 if enteros else 2, etiqueta=str(etiqueta_variable or "").strip() or f"Calculada: {str(formula).strip()}"[:200], medida="escala")
    existia = _poner(ds, nombre, valores, var)
    s = valores.dropna()
    filas = [[nombre, int(valores.notna().sum()), int(valores.isna().sum()), s.mean() if len(s) else None, s.std(ddof=1) if len(s) > 1 else None, s.min() if len(s) else None, s.max() if len(s) else None]]
    return Salida(titulo=titulo, procedimiento="calcular_variable", bloques=[
        texto(f"{'Se reemplazó' if existia else 'Se creó'} la variable {nombre} = {str(formula).strip()}. Está al final de la Vista de datos."),
        tabla("Variable calculada", ["Variable", "N válido", "Perdidos", "Media", "Desv. típica", "Mínimo", "Máximo"], filas,
              notas=["Un caso queda sin dato cuando le falta alguna de las variables de la fórmula (salvo en media(...), que promedia las que haya)."]),
    ])


RANGO = re.compile(r"^\s*(-?\d+(?:\.\d+)?|min)\s+a\s+(-?\d+(?:\.\d+)?|max)\s*$", re.I)


def _regla(linea: str):
    """«1 a 3 = 1 Bajo» → (prueba, valor nuevo, etiqueta). El lado izquierdo admite un valor, una lista, un rango u «otros»."""
    if "=" not in linea:
        raise ValueError("falta el signo igual: escriba valores = valor nuevo")
    izq, der = linea.split("=", 1)
    partes = der.strip().split(None, 1)
    if not partes:
        raise ValueError("falta el valor nuevo")
    if partes[0].lower() in ("perdido", "sysmis", "vacio", "vacío"):
        nuevo = float("nan")
    else:
        try:
            nuevo = float(partes[0])
        except ValueError as e:
            raise ValueError(f"«{partes[0]}» no es un número; el valor nuevo debe ser un número (o «perdido»)") from e
    rotulo = partes[1].strip().strip('"«»') if len(partes) > 1 else ""
    izq = izq.strip().lower()
    if izq in ("otros", "resto", "else", "los demás", "los demas"):
        return None, nuevo, rotulo
    m = RANGO.match(izq)
    if m:
        lo = -np.inf if m.group(1).lower() == "min" else float(m.group(1))
        hi = np.inf if m.group(2).lower() == "max" else float(m.group(2))
        if lo > hi:
            raise ValueError("en un rango, el primer valor debe ser el menor")
        return (lambda s, lo=lo, hi=hi: (s >= lo) & (s <= hi)), nuevo, rotulo
    try:
        lista = [float(x) for x in izq.replace(";", ",").split(",") if x.strip()]
    except ValueError as e:
        raise ValueError("a la izquierda escriba un valor, varios separados por comas, un rango (1 a 3) u «otros»") from e
    if not lista:
        raise ValueError("faltan los valores que se van a recodificar")
    return (lambda s, lista=lista: s.isin(lista)), nuevo, rotulo


def recodificar(ds: Dataset, variable: str, reglas: str, nombre_nuevo: str = "") -> Salida:
    titulo = "Recodificar en distinta variable"
    if variable not in ds.df.columns:
        raise ValueError(f"no existe la variable {variable}")
    nombre = _nombre_valido(nombre_nuevo or f"{variable}_r")
    origen = pd.to_numeric(ds.perdidos_como_nan([variable])[variable], errors="coerce")
    if origen.notna().sum() == 0:
        raise ValueError(f"{variable} no tiene valores numéricos. Si es una variable de texto, conviértala primero a números")
    lineas = [(i, l.strip()) for i, l in enumerate(str(reglas or "").splitlines(), 1) if l.strip()]
    if not lineas:
        raise ValueError("escriba al menos una regla, por ejemplo: 1 a 3 = 1 Bajo")
    nuevo = pd.Series(np.nan, index=origen.index)
    hecho = pd.Series(False, index=origen.index)
    etiquetas: dict[str, str] = {}
    resumen, otros = [], None
    for i, l in lineas:
        try:
            prueba, valor, rotulo = _regla(l)
        except ValueError as e:
            raise ValueError(f"línea {i} («{l}»): {e}") from e
        if prueba is None:
            otros = (valor, rotulo, l)
            continue
        m = prueba(origen) & ~hecho & origen.notna()
        nuevo[m] = valor
        hecho |= m
        if rotulo and valor == valor:
            etiquetas[str(int(valor)) if float(valor).is_integer() else str(valor)] = rotulo
        resumen.append([l.split("=", 1)[0].strip(), valor if valor == valor else "perdido", rotulo, int(m.sum())])
    if otros:
        valor, rotulo, l = otros
        m = ~hecho & origen.notna()
        nuevo[m] = valor
        hecho |= m
        if rotulo and valor == valor:
            etiquetas[str(int(valor)) if float(valor).is_integer() else str(valor)] = rotulo
        resumen.append(["otros", valor if valor == valor else "perdido", rotulo, int(m.sum())])
    sin_regla = int((~hecho & origen.notna()).sum())
    enteros = bool(nuevo.dropna().apply(float.is_integer).all()) if nuevo.notna().any() else True
    var = Variable(nombre=nombre, tipo="numerica", decimales=0 if enteros else 2, etiqueta=f"{etiqueta(ds, variable).split(' — ')[-1]} (recodificada)"[:200],
                   etiquetas_valores=etiquetas, medida="ordinal" if nuevo.nunique() <= 10 else "escala")
    existia = _poner(ds, nombre, nuevo, var)
    bloques = [texto(f"{'Se reemplazó' if existia else 'Se creó'} la variable {nombre} a partir de {variable}. La original no cambió."),
               tabla("Reglas aplicadas", ["Valores de " + variable, "Valor nuevo", "Etiqueta", "Casos"], resumen)]
    if sin_regla:
        bloques.append(texto(f"{sin_regla} casos tienen valores que ninguna regla cubre: quedaron sin dato en {nombre}. Si quiere darles un valor, agregue una línea «otros = …».", "aviso"))
    return Salida(titulo=titulo, procedimiento="recodificar", bloques=bloques)


def ordenar_casos(ds: Dataset, variables: list[str], descendente: bool = False) -> Salida:
    faltan = [v for v in variables if v not in ds.df.columns]
    if not variables or faltan:
        raise ValueError("elija al menos una variable para ordenar" if not variables else f"no existe la variable {', '.join(faltan)}")
    ds.df = ds.df.sort_values(by=variables, ascending=not descendente, kind="stable", na_position="last").reset_index(drop=True)
    return Salida(titulo="Ordenar casos", procedimiento="ordenar_casos", bloques=[
        texto(f"Los {len(ds.df)} casos quedaron ordenados por {', '.join(variables)}, de {'mayor a menor' if descendente else 'menor a mayor'}. Los casos sin dato van al final.")])


def seleccionar_casos(ds: Dataset, condicion: str) -> tuple[Salida, pd.DataFrame]:
    """Devuelve la salida y la base filtrada; quien llama la guarda como una base NUEVA."""
    valores, usadas = evaluar(ds, condicion)
    if not usadas:
        raise ValueError("la condición no usa ninguna variable de la base")
    cumple = (valores != 0) & valores.notna()
    n = int(cumple.sum())
    if n == 0:
        raise ValueError("ningún caso cumple la condición. Para comparar use == (dos signos igual): por ejemplo, sector == 2")
    sub = ds.df[cumple.values].reset_index(drop=True)
    salida = Salida(titulo="Seleccionar casos", procedimiento="seleccionar_casos", bloques=[
        texto(f"Cumplen la condición «{str(condicion).strip()}» {n} de {len(ds.df)} casos ({100 * n / len(ds.df):.1f} %). "
              "Se abrió una base nueva con esos casos; la original sigue disponible en la lista de conjuntos abiertos."),
        tabla("Selección", ["", "Casos", "%"], [["Cumplen la condición", n, 100 * n / len(ds.df)], ["No la cumplen o les falta el dato", len(ds.df) - n, 100 * (len(ds.df) - n) / len(ds.df)],
                                                 ["Total", len(ds.df), 100]], dec=1)])
    return salida, sub
