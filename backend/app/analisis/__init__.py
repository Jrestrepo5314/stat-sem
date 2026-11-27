"""Procedimientos disponibles; cada uno recibe el dataset y los parámetros del cuadro de diálogo."""
from .descriptivos import descriptivos, explorar, frecuencias, tablas_cruzadas
from .graficos import graficos
from .medias import anova_un_factor, t_independientes, t_pareadas, t_una_muestra
from .medias_extra import anova_dos_factores, proporcion_una_muestra
from .no_parametricas import kruskal_wallis, mann_whitney, wilcoxon
from .relaciones import correlaciones, regresion_lineal
from .sem import ajustar_sem

PROCEDIMIENTOS = {
    "frecuencias": frecuencias,
    "descriptivos": descriptivos,
    "explorar": explorar,
    "graficos": graficos,
    "tablas_cruzadas": tablas_cruzadas,
    "t_una_muestra": t_una_muestra,
    "t_independientes": t_independientes,
    "t_pareadas": t_pareadas,
    "anova_un_factor": anova_un_factor,
    "anova_dos_factores": anova_dos_factores,
    "proporcion_una_muestra": proporcion_una_muestra,
    "mann_whitney": mann_whitney,
    "kruskal_wallis": kruskal_wallis,
    "wilcoxon": wilcoxon,
    "correlaciones": correlaciones,
    "regresion_lineal": regresion_lineal,
    "sem": ajustar_sem,
}
