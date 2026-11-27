"""El diccionario de datos del estudiante: lo que un Excel o un CSV no traen.

Un `.sav` bien preparado lleva el enunciado de cada pregunta y el significado de cada número;
la base de un trabajo de grado casi nunca. Aquí está lo que lo remedia:

- una plantilla de Excel (variable, enunciado, valores, perdidos, medida) que el estudiante
  descarga con sus variables ya escritas, llena y vuelve a subir;
- la conversión de respuestas escritas («De acuerdo») a números, con el texto como etiqueta.
"""
from __future__ import annotations

import io
import re
import unicodedata
from typing import Any

import pandas as pd

from .modelos import Variable

COLUMNAS = ["variable", "enunciado", "valores", "perdidos", "medida"]
MEDIDAS = {"nominal": "nominal", "ordinal": "ordinal", "escala": "escala", "scale": "escala"}
EJEMPLO_VALORES = "1 = Totalmente en desacuerdo; 2 = En desacuerdo; 3 = Ni de acuerdo ni en desacuerdo; 4 = De acuerdo; 5 = Totalmente de acuerdo"


def _plano(texto: Any) -> str:
    s = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _clave(valor: Any) -> str:
    """El código de un valor como lo guarda la aplicación: 1.0 → «1»."""
    try:
        f = float(str(valor).replace(",", "."))
        return str(int(f)) if f == int(f) else str(f)
    except (TypeError, ValueError):
        return str(valor).strip()


def nombre_archivo(base: str) -> str:
    """Nombre seguro para la cabecera de descarga (solo ASCII)."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()) or "datos"


def valores_a_texto(v: Variable) -> str:
    return "; ".join(f"{k} = {t}" for k, t in v.etiquetas_valores.items())


def texto_a_valores(texto: str) -> dict[str, str]:
    """«1 = Nunca; 2 = A veces» (o uno por línea, o con dos puntos) → {"1": "Nunca", "2": "A veces"}."""
    out: dict[str, str] = {}
    for parte in re.split(r"[;\n]+", texto):
        m = re.match(r"\s*([^=:]+?)\s*[=:]\s*(.+?)\s*$", parte)
        if m:
            out[_clave(m.group(1))] = m.group(2)
    return out


def plantilla(variables: list[Variable]) -> bytes:
    """El Excel que el estudiante llena: una fila por variable, con lo que ya se sabe de cada una."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Diccionario"
    ws.append(COLUMNAS)
    for v in variables:
        ws.append([v.nombre, v.etiqueta, valores_a_texto(v), "; ".join(_clave(p) for p in v.perdidos if not isinstance(p, list)), v.medida])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F5F8B")
    for col, ancho in zip("ABCDE", (22, 70, 70, 14, 12)):
        ws.column_dimensions[col].width = ancho
    for fila in ws.iter_rows(min_row=2):
        for c in fila:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"

    ay = wb.create_sheet("Cómo llenarlo")
    for linea in (
        ["Diccionario de datos: cómo llenarlo"],
        [],
        ["variable", "El nombre de la columna en sus datos. NO lo cambie: con él se empareja cada fila."],
        ["enunciado", "La pregunta tal como la leyó el encuestado, o una descripción corta de la variable."],
        ["valores", "Qué significa cada número, separado por punto y coma. Ejemplo: " + EJEMPLO_VALORES],
        ["", "Déjelo en blanco en las variables que son cantidades (edad, salario, ventas)."],
        ["perdidos", "Códigos que significan «no respondió» (por ejemplo 9 o 99), separados por punto y coma. Opcional."],
        ["medida", "nominal (categorías sin orden: sexo, ciudad), ordinal (grados: de 1 a 5) o escala (cantidades). Opcional."],
        [],
        ["Consejo", "Nombre las preguntas de un mismo concepto con el mismo prefijo y un número (cli1, cli2, cli3): el asistente del SEM las agrupa solo."],
        ["Después", "Guarde el archivo y súbalo en la aplicación: Datos → Diccionario de datos."],
    ):
        ay.append(linea)
    ay["A1"].font = Font(bold=True, size=13)
    ay.column_dimensions["A"].width = 14
    ay.column_dimensions["B"].width = 120
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def leer_tabla(contenido: bytes, nombre: str) -> pd.DataFrame:
    if nombre.lower().endswith((".csv", ".txt")):
        df = pd.read_csv(io.BytesIO(contenido), sep=None, engine="python", dtype=str, encoding_errors="replace")
    else:
        df = pd.read_excel(io.BytesIO(contenido), sheet_name=0, dtype=str)
    df.columns = [_plano(c) for c in df.columns]
    return df.fillna("")


def aplicar(variables: list[Variable], tabla: pd.DataFrame) -> dict[str, Any]:
    """Pone en las variables lo que diga el diccionario. Solo toca lo que la fila trae escrito."""
    alias = {"variable": ("variable", "nombre", "codigo", "columna"), "enunciado": ("enunciado", "etiqueta", "pregunta", "descripcion"),
             "valores": ("valores", "etiquetas de valor", "opciones", "respuestas"), "perdidos": ("perdidos", "no responde"), "medida": ("medida", "nivel de medida")}
    col = {k: next((a for a in als if a in tabla.columns), None) for k, als in alias.items()}
    if col["variable"] is None:
        raise ValueError("El archivo no tiene una columna «variable» con los nombres de las columnas de sus datos.")
    por_nombre = {v.nombre.lower(): v for v in variables}
    actualizadas: list[str] = []
    no_encontradas: list[str] = []
    avisos: list[str] = []
    for _, fila in tabla.iterrows():
        nombre = str(fila[col["variable"]]).strip()
        if not nombre:
            continue
        v = por_nombre.get(nombre.lower())
        if v is None:
            no_encontradas.append(nombre)
            continue
        cambio = False
        dato = lambda k: str(fila[col[k]]).strip() if col[k] else ""  # noqa: E731
        if dato("enunciado") and dato("enunciado") != v.etiqueta:
            v.etiqueta = dato("enunciado")
            cambio = True
        if dato("valores"):
            vals = texto_a_valores(dato("valores"))
            if not vals:
                avisos.append(f"{v.nombre}: no entendí los valores «{dato('valores')[:60]}». Escríbalos como «1 = Nunca; 2 = A veces».")
            elif vals != v.etiquetas_valores:
                v.etiquetas_valores = vals
                cambio = True
        if dato("perdidos"):
            ps: list[Any] = []
            for p in re.split(r"[;,\s]+", dato("perdidos")):
                if not p:
                    continue
                try:
                    ps.append(float(p.replace(",", ".")))
                except ValueError:
                    avisos.append(f"{v.nombre}: el código de perdido «{p}» no es un número.")
            if ps and ps != v.perdidos:
                v.perdidos = ps
                cambio = True
        if dato("medida"):
            med = MEDIDAS.get(_plano(dato("medida")))
            if med is None:
                avisos.append(f"{v.nombre}: la medida «{dato('medida')}» no es nominal, ordinal ni escala.")
            elif med != v.medida:
                v.medida = med  # type: ignore[assignment]
                cambio = True
        if cambio:
            actualizadas.append(v.nombre)
    return {"actualizadas": actualizadas, "no_encontradas": no_encontradas, "avisos": avisos,
            "sin_enunciado": [v.nombre for v in variables if not v.etiqueta.strip()]}


# ---------------------------------------------------------------------------
# Respuestas escritas → números
# ---------------------------------------------------------------------------

# Escalas habituales, de menor a mayor. La coincidencia es por texto sin tildes ni mayúsculas.
ESCALAS: list[list[str]] = [
    ["totalmente en desacuerdo", "en desacuerdo", "ni de acuerdo ni en desacuerdo", "de acuerdo", "totalmente de acuerdo"],
    ["muy en desacuerdo", "en desacuerdo", "ni de acuerdo ni en desacuerdo", "de acuerdo", "muy de acuerdo"],
    ["totalmente en desacuerdo", "en desacuerdo", "neutral", "de acuerdo", "totalmente de acuerdo"],
    ["muy insatisfecho", "insatisfecho", "ni satisfecho ni insatisfecho", "satisfecho", "muy satisfecho"],
    ["nunca", "casi nunca", "a veces", "casi siempre", "siempre"],
    ["nunca", "rara vez", "a veces", "frecuentemente", "siempre"],
    ["nunca", "raramente", "ocasionalmente", "frecuentemente", "muy frecuentemente"],
    ["muy malo", "malo", "regular", "bueno", "muy bueno"],
    ["muy bajo", "bajo", "medio", "alto", "muy alto"],
    ["nada importante", "poco importante", "moderadamente importante", "importante", "muy importante"],
    ["nada", "poco", "algo", "bastante", "mucho"],
    ["strongly disagree", "disagree", "neither agree nor disagree", "agree", "strongly agree"],
    ["no", "si"],
    ["no", "yes"],
    ["falso", "verdadero"],
]
SIN_RESPUESTA = {"no sabe", "no responde", "ns/nr", "ns", "nr", "no sabe / no responde", "no aplica", "n/a", "na", "prefiero no responder"}
MAX_CATEGORIAS = 11


def candidatas(df: pd.DataFrame, variables: list[Variable]) -> list[dict[str, Any]]:
    """Variables de texto con pocas respuestas distintas: casi siempre son una escala escrita."""
    out = []
    for v in variables:
        if v.tipo != "texto" or v.nombre not in df.columns:
            continue
        s = df[v.nombre].dropna().astype(str).str.strip()
        s = s[s != ""]
        cuenta = s.value_counts()
        if not (2 <= len(cuenta) <= MAX_CATEGORIAS):
            continue
        textos = list(cuenta.index)
        planos = {t: _plano(t) for t in textos}
        validos = [t for t in textos if planos[t] not in SIN_RESPUESTA]
        orden, reconocida = None, False
        for escala in ESCALAS:
            # la escala sirve si todas las respuestas válidas están en ella
            if validos and all(planos[t] in escala for t in validos):
                orden = {t: escala.index(planos[t]) + (0 if escala[0] in ("no", "falso") else 1) for t in validos}
                reconocida = True
                break
        if orden is None:
            orden = {t: i + 1 for i, t in enumerate(sorted(validos, key=_plano))}
        out.append({
            "variable": v.nombre, "etiqueta": v.etiqueta, "reconocida": reconocida,
            "respuestas": [{"texto": t, "casos": int(cuenta[t]), "numero": orden.get(t), "sin_respuesta": planos[t] in SIN_RESPUESTA} for t in textos],
        })
    return out


def recodificar(df: pd.DataFrame, v: Variable, mapa: dict[str, float | None]) -> int:
    """Convierte la columna de texto en números según el mapa; el texto queda como etiqueta de valor.
    Lo que el mapa deja sin número (o no nombra) pasa a perdido. Devuelve los casos convertidos."""
    s = df[v.nombre].astype(object)
    limpio = s.map(lambda x: str(x).strip() if x is not None and x == x else None)
    numeros = {t: n for t, n in mapa.items() if n is not None}
    if len(set(numeros.values())) != len(numeros):
        raise ValueError("Dos respuestas distintas no pueden llevar el mismo número.")
    df[v.nombre] = pd.to_numeric(limpio.map(numeros), errors="coerce")
    v.tipo = "numerica"
    v.decimales = 0
    v.alineacion = "derecha"
    v.medida = "ordinal" if len(numeros) > 2 else "nominal"
    v.etiquetas_valores = {_clave(n): t for t, n in sorted(numeros.items(), key=lambda p: p[1])}
    v.perdidos = []
    return int(df[v.nombre].notna().sum())
