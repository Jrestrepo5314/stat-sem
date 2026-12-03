"""Edición de la app: la libre (sem.jarestrepo.com) y la institucional, que se licencia (sem.xviaudeacademia.com).

Es el mismo código; la variable de entorno STATSEM_EDICION elige cuál corre:
- «libre»: pide registro con correo (autorización de datos y boletín), muestra la invitación a donar y ofrece los
  procedimientos del curso básico.
- «institucional»: todos los procedimientos, sin registro ni avisos.
La lista de lo que es libre está aquí, en un solo lugar; el servidor la hace cumplir (no basta con apagar el menú).
"""
from __future__ import annotations

import os

EDICION = os.environ.get("STATSEM_EDICION", "libre").strip().lower()
if EDICION not in ("libre", "institucional"):
    EDICION = "libre"

URL_INSTITUCIONAL = "https://sem.xviaudeacademia.com"

# Procedimientos de la edición libre: el curso básico (descriptivos, gráficos, comparar medias, no paramétricas,
# correlación y regresión lineal, fiabilidad, Bayes con una prueba, el modelo SEM y las transformaciones sencillas).
LIBRES = frozenset({
    # estadísticos descriptivos y gráficos
    "frecuencias", "descriptivos", "explorar", "graficos", "barras", "dispersion", "tablas_cruzadas",
    # comparar medias y proporciones
    "t_una_muestra", "t_independientes", "t_pareadas", "medias_por_grupo", "anova_un_factor", "proporcion_una_muestra",
    # pruebas no paramétricas
    "mann_whitney", "kruskal_wallis", "wilcoxon", "friedman", "mcnemar", "chi_bondad", "ks_una_muestra",
    # correlación, regresión lineal y escala
    "correlaciones", "regresion_lineal", "fiabilidad", "validez_contenido",
    # calculadora y modelo de ecuaciones estructurales
    "bayes_prueba", "sem",
    # transformaciones sencillas
    "calcular_variable", "recodificar", "ordenar_casos", "seleccionar_casos",
})

DONACION = {
    "breb": os.environ.get("STATSEM_DONACION_BREB", "3042464643"),
    "titular": os.environ.get("STATSEM_DONACION_TITULAR", "Jorge Aníbal Restrepo-Morales"),
    "paypal": os.environ.get("STATSEM_DONACION_PAYPAL", "https://paypal.me/JRestrepoMorales"),   # vacío = no se muestra
}


def permitido(procedimiento: str) -> bool:
    return EDICION == "institucional" or procedimiento in LIBRES


def mensaje_bloqueo(procedimiento: str) -> str:
    return (f"Este procedimiento está en la edición institucional de Estadística · SEM ({URL_INSTITUCIONAL}). "
            "La edición libre ofrece los análisis del curso básico.")


def resumen() -> dict:
    """Lo que la interfaz necesita saber para adaptarse."""
    libre = EDICION == "libre"
    return {
        "edicion": EDICION,
        "registro": libre,
        "donacion": DONACION if libre else None,
        "permitidos": sorted(LIBRES) if libre else None,     # None = todos
        "url_institucional": URL_INSTITUCIONAL,
    }
