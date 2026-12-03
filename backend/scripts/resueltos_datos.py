"""Bases de los ejemplos resueltos de Estadística · SEM. Todas son SIMULADAS con fines didácticos (semilla fija):
cada una se genera con una estructura conocida para que el análisis enseñe algo concreto.
Cada función devuelve (df, metadatos de variables) con etiquetas de variable y de valor."""
from __future__ import annotations

import numpy as np
import pandas as pd

RNG = lambda s: np.random.default_rng(s)  # noqa: E731


def _likert(x, k=5):
    """Pasa una puntuación continua a una escala de 1 a k por cortes en los cuantiles normales."""
    cortes = np.linspace(-1.6, 1.6, k - 1)
    return np.digitize(x, cortes) + 1


def validez_contenido():
    """8 jueces califican 10 ítems de un cuestionario de clima organizacional de 1 a 4 en relevancia.
    it4 y it9 están mal redactados (los jueces los califican bajo); it7 divide a los jueces."""
    r = RNG(101)
    prob_fav = {1: .97, 2: .95, 3: .93, 4: .35, 5: .97, 6: .9, 7: .72, 8: .97, 9: .2, 10: .93}
    filas = []
    for j in range(8):
        fila = {"juez": j + 1}
        for i, p in prob_fav.items():
            fila[f"it{i}"] = int(r.choice([3, 4], p=[.35, .65])) if r.random() < p else int(r.choice([1, 2], p=[.4, .6]))
        filas.append(fila)
    df = pd.DataFrame(filas)
    enun = {1: "Me siento parte de un equipo de trabajo", 2: "Mi jefe me reconoce cuando hago bien mi trabajo",
            3: "Tengo los recursos que necesito para trabajar", 4: "La empresa es buena y bonita y me gusta",
            5: "Recibo información clara sobre mis tareas", 6: "Puedo proponer mejoras a mi jefe",
            7: "Mi salario es justo", 8: "Confío en mis compañeros", 9: "¿Cuántos años lleva en la empresa?",
            10: "Me gustaría seguir trabajando aquí el próximo año"}
    rel = {"1": "No relevante", "2": "Poco relevante", "3": "Relevante", "4": "Muy relevante"}
    meta = {"juez": ("Número del juez experto", {})}
    meta.update({f"it{i}": (f"Ítem {i}: {t}", rel) for i, t in enun.items()})
    return df, meta


def fiabilidad():
    """200 clientes responden seis ítems de satisfacción (1 a 5). sat4 está redactado al revés."""
    r = RNG(202)
    n = 200
    f = r.normal(size=n)
    df = pd.DataFrame({"cliente": np.arange(1, n + 1)})
    cargas = [.8, .75, .7, -.72, .78, .65]
    for i, c in enumerate(cargas, 1):
        df[f"sat{i}"] = _likert(c * f + np.sqrt(1 - c * c) * r.normal(size=n))
    acuerdo = {"1": "Muy en desacuerdo", "2": "En desacuerdo", "3": "Neutral", "4": "De acuerdo", "5": "Muy de acuerdo"}
    textos = ["El producto cumple lo que promete", "La atención fue amable", "Recomendaría la tienda a un amigo",
              "Tuve problemas que nadie me resolvió", "Volvería a comprar aquí", "El precio corresponde a la calidad"]
    meta = {"cliente": ("Número del cliente", {})}
    meta.update({f"sat{i}": (t, acuerdo) for i, t in enumerate(textos, 1)})
    return df, meta


def explorar():
    """Ventas anuales de 120 mipymes por tamaño: muy asimétricas a la derecha (log-normales)."""
    r = RNG(303)
    tam = r.choice([1, 2, 3], size=120, p=[.55, .3, .15])
    base = {1: 5.0, 2: 6.2, 3: 7.1}
    ventas = np.round(np.exp(np.array([base[t] for t in tam]) + r.normal(0, .8, 120)), 1)
    df = pd.DataFrame({"empresa": np.arange(1, 121), "tamano": tam, "ventas": ventas})
    meta = {"empresa": ("Número de la empresa", {}), "tamano": ("Tamaño de la empresa", {"1": "Micro", "2": "Pequeña", "3": "Mediana"}),
            "ventas": ("Ventas anuales (millones de pesos)", {})}
    return df, meta


def t_independientes():
    """150 mipymes: índice de satisfacción de los clientes (0 a 100) según vendan o no en línea."""
    r = RNG(404)
    linea = np.repeat([1, 2], [70, 80])
    sat = np.where(linea == 1, r.normal(74, 10, 150), r.normal(68, 11, 150))
    df = pd.DataFrame({"empresa": np.arange(1, 151), "vende_en_linea": linea, "satisfaccion": np.round(np.clip(sat, 0, 100), 1)})
    meta = {"empresa": ("Número de la empresa", {}), "vende_en_linea": ("¿Vende en línea?", {"1": "Sí", "2": "No"}),
            "satisfaccion": ("Índice de satisfacción de los clientes (0 a 100)", {})}
    return df, meta


def t_pareadas():
    """40 operarios: unidades producidas por hora antes y después de una capacitación."""
    r = RNG(505)
    antes = r.normal(42, 6, 40)
    despues = antes + r.normal(2.6, 4.2, 40)
    df = pd.DataFrame({"operario": np.arange(1, 41), "antes": np.round(antes, 1), "despues": np.round(despues, 1)})
    meta = {"operario": ("Número del operario", {}), "antes": ("Unidades por hora antes de la capacitación", {}),
            "despues": ("Unidades por hora después de la capacitación", {})}
    return df, meta


def anova():
    """160 empresas: margen de utilidad (%) por sector. Servicios tiene un margen mayor que Comercio y Agro."""
    r = RNG(606)
    sector = np.repeat([1, 2, 3, 4], 40)
    medias = {1: 8.0, 2: 10.0, 3: 12.5, 4: 8.8}
    margen = np.array([r.normal(medias[s], 3.5) for s in sector])
    df = pd.DataFrame({"empresa": np.arange(1, 161), "sector": sector, "margen": np.round(margen, 2)})
    meta = {"empresa": ("Número de la empresa", {}), "sector": ("Sector económico", {"1": "Comercio", "2": "Industria", "3": "Servicios", "4": "Agropecuario"}),
            "margen": ("Margen de utilidad neta (%)", {})}
    return df, meta


def tablas_cruzadas():
    """300 mipymes: ¿obtuvo crédito bancario el último año? según el tamaño."""
    r = RNG(707)
    tam = r.choice([1, 2, 3], size=300, p=[.5, .33, .17])
    p = {1: .32, 2: .5, 3: .66}
    credito = np.where(r.random(300) < np.array([p[t] for t in tam]), 1, 2)
    df = pd.DataFrame({"empresa": np.arange(1, 301), "tamano": tam, "credito": credito})
    meta = {"empresa": ("Número de la empresa", {}), "tamano": ("Tamaño de la empresa", {"1": "Micro", "2": "Pequeña", "3": "Mediana"}),
            "credito": ("¿Obtuvo crédito bancario el último año?", {"1": "Sí", "2": "No"})}
    return df, meta


def regresion_lineal():
    """120 mipymes: ventas explicadas por empleados, madurez digital y años de funcionamiento (este último sin efecto)."""
    r = RNG(808)
    n = 120
    emp = r.integers(2, 60, n)
    mad = np.clip(r.normal(55, 15, n), 10, 100).round(0)
    anios = r.integers(1, 30, n)
    ventas = 150 + 18 * emp + 6 * mad + 0 * anios + r.normal(0, 180, n)
    df = pd.DataFrame({"empresa": np.arange(1, n + 1), "ventas": np.round(ventas, 1), "empleados": emp, "madurez": mad, "anios": anios})
    meta = {"empresa": ("Número de la empresa", {}), "ventas": ("Ventas anuales (millones de pesos)", {}), "empleados": ("Número de empleados", {}),
            "madurez": ("Índice de madurez digital (0 a 100)", {}), "anios": ("Años de funcionamiento", {})}
    return df, meta


def regresion_logistica():
    """250 empresas: ¿exporta? según madurez digital, empleados y certificación de calidad."""
    r = RNG(909)
    n = 250
    mad = np.clip(r.normal(55, 15, n), 10, 100).round(0)
    emp = r.integers(5, 200, n)
    cert = r.choice([0, 1], n, p=[.6, .4])
    logit = -5.2 + 0.055 * mad + 0.008 * emp + 1.1 * cert
    exporta = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df = pd.DataFrame({"empresa": np.arange(1, n + 1), "exporta": exporta, "madurez": mad, "empleados": emp, "certificacion": cert})
    meta = {"empresa": ("Número de la empresa", {}), "exporta": ("¿Exporta?", {"0": "No", "1": "Sí"}),
            "madurez": ("Índice de madurez digital (0 a 100)", {}), "empleados": ("Número de empleados", {}),
            "certificacion": ("¿Tiene certificación de calidad?", {"0": "No", "1": "Sí"})}
    return df, meta


def factorial():
    """300 empleados responden 9 ítems sobre su jefe: tres dimensiones (comunicación, apoyo, exigencia) de 3 ítems."""
    r = RNG(1010)
    n = 300
    f = r.multivariate_normal([0, 0, 0], [[1, .35, .2], [.35, 1, .25], [.2, .25, 1]], n)
    df = pd.DataFrame({"empleado": np.arange(1, n + 1)})
    nombres = {"com": "Comunicación", "apo": "Apoyo", "exi": "Exigencia"}
    textos = {"com1": "Mi jefe explica con claridad lo que espera", "com2": "Mi jefe me mantiene informado", "com3": "Mi jefe escucha mis opiniones",
              "apo1": "Mi jefe me ayuda cuando tengo problemas", "apo2": "Mi jefe se preocupa por mi bienestar", "apo3": "Mi jefe me apoya frente a otros",
              "exi1": "Mi jefe fija metas altas", "exi2": "Mi jefe revisa con detalle mi trabajo", "exi3": "Mi jefe exige cumplir los plazos"}
    for k, (pref, _) in enumerate(nombres.items()):
        for i, c in enumerate([.82, .76, .7], 1):
            df[f"{pref}{i}"] = _likert(c * f[:, k] + np.sqrt(1 - c * c) * r.normal(size=n))
    acuerdo = {"1": "Muy en desacuerdo", "2": "En desacuerdo", "3": "Neutral", "4": "De acuerdo", "5": "Muy de acuerdo"}
    meta = {"empleado": ("Número del empleado", {})}
    meta.update({k: (t, acuerdo) for k, t in textos.items()})
    return df, meta


def sem():
    """350 usuarios de una app de banca móvil (modelo de aceptación tecnológica): la facilidad de uso influye en la
    utilidad percibida, y las dos en la intención de uso."""
    r = RNG(1111)
    n = 350
    fac = r.normal(size=n)
    uti = 0.55 * fac + np.sqrt(1 - .55 ** 2) * r.normal(size=n)
    inte = 0.45 * uti + 0.25 * fac + 0.75 * r.normal(size=n)
    inte = inte / inte.std()
    df = pd.DataFrame({"usuario": np.arange(1, n + 1)})
    textos = {"fu1": "Aprender a usar la app es fácil", "fu2": "Es fácil hacer en la app lo que quiero", "fu3": "La app es clara y comprensible",
              "up1": "La app me ahorra tiempo", "up2": "La app mejora el manejo de mi dinero", "up3": "La app me resulta útil",
              "iu1": "Pienso seguir usando la app", "iu2": "Usaré la app para más operaciones", "iu3": "Recomendaré la app"}
    for pref, lat in (("fu", fac), ("up", uti), ("iu", inte)):
        for i, c in enumerate([.85, .8, .75], 1):
            df[f"{pref}{i}"] = _likert(c * lat + np.sqrt(1 - c * c) * r.normal(size=n), 7)
    escala7 = {"1": "Totalmente en desacuerdo", "4": "Ni de acuerdo ni en desacuerdo", "7": "Totalmente de acuerdo"}
    meta = {"usuario": ("Número del usuario", {})}
    meta.update({k: (t, escala7) for k, t in textos.items()})
    return df, meta
