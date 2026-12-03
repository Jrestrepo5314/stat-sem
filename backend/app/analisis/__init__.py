"""Procedimientos disponibles; cada uno recibe el dataset y los parámetros del cuadro de diálogo."""
from .descriptivos import descriptivos, explorar, frecuencias, tablas_cruzadas
from .fase4 import analisis_discriminante, ancova, manova, regresion_multinomial, serie_tiempo
from .graficos import graficos
from .medias import anova_un_factor, t_independientes, t_pareadas, t_una_muestra
from .medias_extra import anova_dos_factores, proporcion_una_muestra
from .no_parametricas import kruskal_wallis, mann_whitney, wilcoxon
from .relaciones import correlaciones, regresion_lineal
from .avanzados import anova_medidas_repetidas, regresion_ordinal
from .calculadoras import bayes_hipotesis, bayes_prueba, montecarlo
from .multivariante import conglomerados_jerarquico, conglomerados_k_medias, factorial_exploratorio
from .sem import ajustar_sem
from .validez_contenido import validez_contenido
from .spss_extra import (barras, chi_bondad, correlaciones_parciales, dispersion, fiabilidad, friedman, ks_una_muestra,
                         mcnemar, medias_por_grupo, regresion_logistica)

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
    "medias_por_grupo": medias_por_grupo,
    "correlaciones_parciales": correlaciones_parciales,
    "regresion_logistica": regresion_logistica,
    "fiabilidad": fiabilidad,
    "friedman": friedman,
    "ks_una_muestra": ks_una_muestra,
    "chi_bondad": chi_bondad,
    "mcnemar": mcnemar,
    "dispersion": dispersion,
    "barras": barras,
    "factorial_exploratorio": factorial_exploratorio,
    "conglomerados_k_medias": conglomerados_k_medias,
    "conglomerados_jerarquico": conglomerados_jerarquico,
    "anova_medidas_repetidas": anova_medidas_repetidas,
    "regresion_ordinal": regresion_ordinal,
    "ancova": ancova,
    "manova": manova,
    "regresion_multinomial": regresion_multinomial,
    "analisis_discriminante": analisis_discriminante,
    "serie_tiempo": serie_tiempo,
    "validez_contenido": validez_contenido,
}

# Calculadoras: no usan una base de datos, solo los valores que escribe el usuario.
CALCULADORAS = {
    "bayes_prueba": bayes_prueba,
    "bayes_hipotesis": bayes_hipotesis,
    "montecarlo": montecarlo,
}
