"""Genera los ejemplos resueltos de Estadística · SEM: por cada ejemplo, una carpeta con la base (.sav con etiquetas),
su descripción (.txt, la que usa subir_ejemplos.py de DatosEjemplos) y la solución paso a paso en Word.

Las tablas de la solución salen de las MISMAS funciones de la app, así que lo que el estudiante obtiene al repetir el
análisis es idéntico a lo que dice el documento. Las cifras de la interpretación se leen de esas tablas.

    python scripts/generar_resueltos.py "C:\\Users\\user\\OneDrive\\DatosEjemplos\\ejemplos-resueltos"
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
import os  # noqa: E402

os.environ.setdefault("STATSEM_DATOS", tempfile.mkdtemp(prefix="statsem_gen_"))

from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

import resueltos_datos as D  # noqa: E402
from app import transformar as TR  # noqa: E402
from app.almacen import Dataset  # noqa: E402
from app.analisis import CALCULADORAS, PROCEDIMIENTOS  # noqa: E402
from app.io_datos import _variables_desde_df, escribir_sav, leer_archivo  # noqa: E402

AVISO = "Datos simulados con fines didácticos: no describen empresas ni personas reales."


# ----------------------------------------------------------------------------- utilidades de lectura de la salida
def T(s, prefijo):
    return next(b for b in s.bloques if b.tipo == "tabla" and b.titulo.startswith(prefijo))


def fila(t, empieza):
    return next(dict(zip(t.columnas, f)) for f in t.filas if str(f[0]).startswith(empieza))


def n(x, d=2):
    """Número con punto decimal, como lo muestra la app."""
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    if float(x).is_integer() and d == 0:
        return f"{int(x):,}"
    return f"{x:,.{d}f}"


def p(x):
    """p en estilo APA: p < .001 o p = .316."""
    if x == "<0.001":
        return "p < .001"
    return "p = " + f"{float(x):.3f}".lstrip("0")


def a(x, d=2):
    """Coeficiente sin cero inicial (APA, para valores que no pasan de 1)."""
    s = f"{float(x):.{d}f}"
    return s.replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s


def armar_ds(fn):
    out = fn()
    df, meta = out[0].copy(), out[1]
    perdidos = out[2] if len(out) > 2 else {}
    vs = _variables_desde_df(df)
    for v in vs:
        if v.nombre in perdidos:
            v.perdidos = list(perdidos[v.nombre])
        if v.nombre in meta:
            v.etiqueta, v.etiquetas_valores = meta[v.nombre][0], dict(meta[v.nombre][1])
        if v.etiquetas_valores:
            v.medida = "ordinal" if len(v.etiquetas_valores) > 2 and v.nombre[:3] not in ("tam", "sec", "ven", "cre", "exp", "cer") else "nominal"
            v.decimales = 0
    return Dataset("gen", "gen", df, vs)


# ----------------------------------------------------------------------------- los ejemplos
SEM_TAM = ("facilidad =~ fu1 + fu2 + fu3\nutilidad =~ up1 + up2 + up3\nintencion =~ iu1 + iu2 + iu3\n"
           "utilidad ~ facilidad\nintencion ~ utilidad + facilidad")


def _i_validez(r):
    s = r["principal"]
    lw = T(s, "Lawshe: razón")
    cvi = T(s, "Lawshe y Tristán")
    sc = {f[0]: f[1] for f in T(s, "Polit y Beck: validez de contenido de la escala").filas}
    malos = [f[0].split(" — ")[0] for f in lw.filas if f[6] != "Se conserva"]
    it6 = fila(lw, "it6")
    it4 = fila(lw, "it4")
    it9 = fila(lw, "it9")
    return [
        f"Con 8 jueces, el valor crítico exacto del CVR es {n(it6['CVR crítico exacto'])}: un ítem se conserva solo si al menos 7 de los 8 jueces lo califican como relevante (3 o 4). "
        f"Cumplen {len(lw.filas) - len(malos)} de los 10 ítems. Los que no cumplen son {', '.join(malos)}.",
        f"El ítem 4 («La empresa es buena y bonita y me gusta») recibió solo {it4['Favorables (ne)']} calificaciones favorables (CVR = {n(it4['CVR'])}). Es un ítem doble (pregunta dos cosas a la vez) "
        f"y vago; los jueces lo rechazan. El ítem 9 («¿Cuántos años lleva en la empresa?») tuvo {it9['Favorables (ne)']} favorables: es un dato sociodemográfico, no mide el clima, y debe ir en la ficha de datos generales.",
        f"El ítem 6 es el caso que vale la pena discutir: {it6['Favorables (ne)']} de 8 jueces lo aprueban (CVR = {n(it6['CVR'])}). No alcanza el crítico de Lawshe, pero sí el CVR' de Tristán-López "
        f"({n(it6["CVR' (Tristán-López)"])} ≥ 0.58) y la V de Aiken lo da por válido. Antes de eliminarlo conviene leer las observaciones de los dos jueces que no lo aprobaron: "
        "muchas veces basta con reescribirlo.",
        f"Para el instrumento, el CVI de Lawshe es {n(cvi.filas[0][1])} (con los {cvi.filas[0][2]} ítems que se conservan) y el S-CVI/Ave de Polit y Beck es "
        f"{n(sc['S-CVI/Ave (media de los I-CVI)'])}, por debajo del 0.90 recomendado porque incluye los ítems débiles. Si se eliminan el 4 y el 9 y se reescribe el 6, el instrumento queda en buena forma.",
    ]


def _apa_validez(r):
    s = r["principal"]
    lw = T(s, "Lawshe: razón")
    cvi = T(s, "Lawshe y Tristán")
    conserv = sum(1 for f in lw.filas if f[6] == "Se conserva")
    return (f"La validez de contenido se evaluó mediante el juicio de ocho expertos, que calificaron la relevancia de cada ítem en una escala de 1 a 4. "
            f"Con el modelo de Lawshe (1975) y los valores críticos exactos de Ayre y Scally (2014) (CVR crítico = .75), se conservaron {conserv} de los 10 ítems; "
            f"el índice de validez de contenido del instrumento fue CVI = {a(cvi.filas[0][1])}. Los ítems 4 y 9 se eliminaron y el ítem 6 se reescribió según las observaciones de los jueces.")


def _i_fiab(r):
    s1, s2 = r["principal"], r["corregida"]
    e1, e2 = T(s1, "Estadísticos de fiabilidad").filas[0], T(s2, "Estadísticos de fiabilidad").filas[0]
    s4 = fila(T(s1, "Estadísticos total-elemento"), "sat4")
    return [
        f"La primera corrida da un alfa de Cronbach de {n(e1[0])}, que se leería como baja. Pero la tabla total-elemento muestra la causa: sat4 tiene una correlación ítem-total de "
        f"{n(s4['Correlación ítem-total corregida'])} (negativa) y, si se elimina, el alfa sube a {n(s4['Alfa si se elimina el ítem'])}. La app avisa del problema debajo de la tabla.",
        "sat4 («Tuve problemas que nadie me resolvió») está redactado al revés: estar de acuerdo con él indica insatisfacción, mientras que en los demás ítems indica satisfacción. "
        "No hay que eliminarlo, hay que invertir su puntuación: en una escala de 1 a 5, el valor invertido es 6 menos el valor original (un 5 pasa a 1, un 4 a 2, y así).",
        f"Con sat4_inv en lugar de sat4, el alfa queda en {n(e2[0])}: la consistencia interna es {'excelente' if e2[0] >= .9 else 'buena' if e2[0] >= .8 else 'aceptable'}. "
        "Ningún ítem tiene ahora correlación ítem-total por debajo de 0.30. La lección: un alfa bajo no siempre significa una mala escala; antes de descartar ítems, revise si alguno está redactado en sentido contrario.",
    ]


def _apa_fiab(r):
    e2 = T(r["corregida"], "Estadísticos de fiabilidad").filas[0]
    return (f"La escala de satisfacción (seis ítems, 1 a 5) mostró una consistencia interna {'buena' if e2[0] >= .8 else 'aceptable'} (α de Cronbach = {a(e2[0])}, n = 200), "
            "una vez invertida la puntuación del ítem 4, redactado en sentido negativo.")


def _i_explorar(r):
    s, s2 = r["principal"], r["log"]
    mi = T(s, "ventas — Ventas anuales (millones de pesos) · tamano — Tamaño de la empresa = 1 Micro")
    media, mediana = fila(mi, "Media")["Valor"], fila(mi, "Mediana")["Valor"]
    sw = [T(s, f"Prueba de normalidad · ventas — Ventas anuales (millones de pesos) · tamano — Tamaño de la empresa = {k}").filas[0] for k in ("1 Micro", "2 Pequeña", "3 Mediana")]
    sw2 = [T(s2, f"Prueba de normalidad · ln_ventas").filas[0]] if any(b.tipo == "tabla" and b.titulo.startswith("Prueba de normalidad · ln_ventas") for b in s2.bloques) else []
    return [
        f"En las microempresas la media de ventas es {n(media, 1)} millones, pero la mediana es {n(mediana, 1)}: la media está inflada por unas pocas empresas que venden mucho. "
        "Cuando la media supera claramente a la mediana, la variable es asimétrica a la derecha. Lo mismo ocurre en las pequeñas y las medianas.",
        "Shapiro-Wilk rechaza la normalidad en los tres tamaños (" + "; ".join(f"W = {n(f[1], 3)}, {p(f[3])}" for f in sw) + "). "
        "Con estos datos no conviene comparar medias con una prueba t o un ANOVA sin más: los valores atípicos pesan demasiado.",
        "Dos caminos razonables: usar pruebas no paramétricas (Mann-Whitney, Kruskal-Wallis), que comparan rangos, o transformar la variable con el logaritmo natural, "
        "que acerca a la normal las variables monetarias. " + (f"Con ln_ventas, Shapiro-Wilk ya no rechaza la normalidad (W = {n(sw2[0][1], 3)}, {p(sw2[0][3])})." if sw2 else ""),
    ]


def _apa_explorar(r):
    mi = T(r["principal"], "ventas — Ventas anuales (millones de pesos) · tamano — Tamaño de la empresa = 1 Micro")
    return (f"Las ventas anuales mostraron una fuerte asimetría positiva en los tres tamaños de empresa (en las microempresas, M = {n(fila(mi, 'Media')['Valor'], 1)} y Mdn = {n(fila(mi, 'Mediana')['Valor'], 1)} millones de pesos), "
            "y la prueba de Shapiro-Wilk rechazó la normalidad en todos los grupos (p < .01). Por ello, los análisis posteriores se hicieron con el logaritmo natural de las ventas.")


def _i_t(r):
    s = r["principal"]
    g = T(s, "Estadísticos de grupo").filas
    pr = T(s, "Prueba de muestras independientes")
    iguales = pr.filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    return [
        f"Las empresas que venden en línea tienen una satisfacción media de {n(g[0][3])} puntos y las que no, de {n(g[1][3])}: una diferencia de {n(iguales[7])} puntos.",
        f"Primero se mira la prueba de Levene: Sig. = {n(iguales[3], 3)}, mayor que 0.05, así que se puede suponer que las varianzas son iguales y se lee la primera fila. "
        "(Si Levene diera menos de 0.05, se leería la segunda fila, la de Welch.)",
        f"La prueba t da t({iguales[5]}) = {n(iguales[4])}, con Sig. {iguales[6] if isinstance(iguales[6], str) else n(iguales[6], 3)}: la diferencia es estadísticamente significativa. "
        f"El intervalo de confianza de la diferencia, {iguales[9]}, no incluye el cero, lo que dice lo mismo.",
        f"¿Es una diferencia grande? La d de Cohen es {n(ef[1])}, un efecto {ef[3].lower()}. Significativo no quiere decir importante: el tamaño del efecto responde esa segunda pregunta.",
    ]


def _apa_t(r):
    s = r["principal"]
    g = T(s, "Estadísticos de grupo").filas
    f0 = T(s, "Prueba de muestras independientes").filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    return (f"Las empresas que venden en línea obtuvieron una satisfacción de sus clientes mayor (M = {n(g[0][3])}, DE = {n(g[0][4])}) que las que no venden en línea "
            f"(M = {n(g[1][3])}, DE = {n(g[1][4])}), t({f0[5]}) = {n(f0[4])}, {p(f0[6])}, d = {a(ef[1])}, IC 95 % de la diferencia {f0[9].replace(';', ',')}.")


def _i_par(r):
    s, w = r["principal"], r["wilcoxon"]
    d = T(s, "Estadísticos de muestras relacionadas").filas
    pr = T(s, "Prueba de muestras relacionadas").filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    wt = [b for b in w.bloques if b.tipo == "tabla"]
    wtxt = ""
    for t in wt:
        if "Sig." in " ".join(t.columnas) or any("Sig" in c for c in t.columnas):
            fila_w = dict(zip(t.columnas, t.filas[0]))
            sig = next((v for k, v in fila_w.items() if k.startswith("Sig")), None)
            if sig is not None:
                wtxt = f" La prueba de Wilcoxon, que no supone normalidad, confirma el resultado ({p(sig)})."
    return [
        f"Antes de la capacitación, los operarios producían en promedio {n(d[0][3])} unidades por hora; después, {n(d[1][3])}. "
        "Como son las mismas personas medidas dos veces, se usa la prueba t para muestras relacionadas, no la de muestras independientes.",
        f"La diferencia media (antes − después) es {n(pr[2])}: el signo negativo indica que después producen más. t({pr[7]}) = {n(pr[6])}, Sig. {pr[8] if isinstance(pr[8], str) else n(pr[8], 3)}, "
        f"y el intervalo {pr[5]} no incluye el cero.{wtxt}",
        f"La d de Cohen es {n(abs(ef[2]))} en valor absoluto: un efecto {ef[4].lower()}. En términos prácticos, la capacitación se asocia con unas {n(abs(pr[2]), 1)} unidades más por hora. "
        "Ojo: sin grupo de control no se puede afirmar que la capacitación sea la causa; otras cosas pudieron cambiar entre las dos mediciones.",
    ]


def _apa_par(r):
    s = r["principal"]
    d = T(s, "Estadísticos de muestras relacionadas").filas
    pr = T(s, "Prueba de muestras relacionadas").filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    return (f"La productividad de los operarios fue mayor después de la capacitación (M = {n(d[1][3])}, DE = {n(d[1][4])}) que antes (M = {n(d[0][3])}, DE = {n(d[0][4])}), "
            f"t({pr[7]}) = {n(abs(pr[6]))}, {p(pr[8])}, d = {a(abs(ef[2]))}.")


def _i_anova(r):
    s = r["principal"]
    de = T(s, "Descriptivos").filas
    lev = T(s, "Prueba de homogeneidad").filas[0]
    an = T(s, "ANOVA").filas
    tk = T(s, "Comparaciones múltiples")
    sig = [f"{f[0][2:]} y {f[1][2:]}" for f in tk.filas if f[6] == "Sí"]
    eta = an[0][1] / an[2][1]
    return [
        "Medias de margen por sector: " + "; ".join(f"{f[0][2:]} {n(f[2])} %" for f in de[:-1]) + ". Servicios parece más rentable, pero hay que probar si las diferencias superan lo que daría el azar.",
        f"La prueba de Levene (Sig. = {n(lev[3], 3)}) indica que las varianzas son homogéneas, así que el ANOVA clásico es apropiado.",
        f"El ANOVA da F({an[0][2]}, {an[1][2]}) = {n(an[0][4])}, Sig. {an[0][5]}: al menos un sector difiere de los demás. El ANOVA no dice cuál; para eso están las comparaciones múltiples.",
        f"Tukey muestra diferencias significativas entre {', '.join(sig)}. Es decir, Servicios supera a los otros tres sectores, y entre Comercio, Industria y Agropecuario no hay diferencias. "
        f"El sector explica cerca del {n(100 * eta, 0)} % de la variación del margen (eta cuadrado = suma de cuadrados inter-grupos / total = {n(eta, 3)}).",
    ]


def _apa_anova(r):
    an = T(r["principal"], "ANOVA").filas
    eta = an[0][1] / an[2][1]
    return (f"El margen de utilidad difirió entre sectores, F({an[0][2]}, {an[1][2]}) = {n(an[0][4])}, {p(an[0][5])}, η² = {a(eta)}. "
            "Las comparaciones de Tukey mostraron que el sector de servicios tuvo un margen mayor que comercio, industria y agropecuario (p < .001), sin diferencias entre estos tres.")


def _i_chi(r):
    s = r["principal"]
    tc = T(s, "Tabla de contingencia").filas
    pct = {tc[i][0][2:]: tc[i + 1][2] for i in (0, 2, 4)}
    chi = T(s, "Pruebas de chi-cuadrado").filas[0]
    v = T(s, "Medidas simétricas").filas[0]
    return [
        f"Porcentaje de empresas que obtuvieron crédito: microempresas {n(pct['Micro'], 1)} %, pequeñas {n(pct['Pequeña'], 1)} % y medianas {n(pct['Mediana'], 1)} %. "
        "Se piden los porcentajes de fila porque la pregunta es cómo cambia el acceso al crédito según el tamaño (el tamaño va en las filas).",
        f"El chi-cuadrado de Pearson es χ²({chi[2]}) = {n(chi[1])}, Sig. {chi[3]}: el acceso al crédito y el tamaño están relacionados.",
        f"La V de Cramér es {n(v[1], 3)}, una relación moderada. En palabras: a mayor tamaño, más acceso al crédito; una mediana tiene unas tres veces más probabilidad de obtenerlo que una micro.",
        "Antes de confiar en el chi-cuadrado, revise que ninguna casilla tenga una frecuencia esperada menor que 5. Aquí todas las casillas tienen recuentos amplios.",
    ]


def _apa_chi(r):
    s = r["principal"]
    chi = T(s, "Pruebas de chi-cuadrado").filas[0]
    v = T(s, "Medidas simétricas").filas[0]
    tc = T(s, "Tabla de contingencia").filas
    return (f"El acceso al crédito bancario se asoció con el tamaño de la empresa, χ²({chi[2]}, N = 300) = {n(chi[1])}, {p(chi[3])}, V de Cramér = {a(v[1])}: "
            f"obtuvo crédito el {n(tc[1][2], 1)} % de las microempresas, el {n(tc[3][2], 1)} % de las pequeñas y el {n(tc[5][2], 1)} % de las medianas.")


def _i_reg(r):
    s = r["principal"]
    rm = T(s, "Resumen del modelo").filas[0]
    an = T(s, "ANOVA").filas[0]
    co = T(s, "Coeficientes")
    e, m, y = fila(co, "empleados"), fila(co, "madurez"), fila(co, "anios")
    dg = T(s, "Diagnóstico de los residuos").filas
    return [
        f"El modelo explica el {n(100 * rm[1], 1)} % de la variación de las ventas (R² = {n(rm[1], 3)}; corregido {n(rm[2], 3)}) y es significativo en conjunto: F({int(an[2])}, 116) = {n(an[4])}, Sig. {an[5]}.",
        f"Cada empleado adicional se asocia con {n(e['B'])} millones más de ventas al año, con la madurez digital constante (Sig. {e['Sig.']}). Cada punto de madurez digital, con {n(m['B'])} millones más (Sig. {m['Sig.']}). "
        f"Los años de funcionamiento no aportan (B = {n(y['B'])}, Sig. = {n(y['Sig.'], 3)}): su intervalo de confianza [{n(y['IC 95 % inferior'])}; {n(y['IC 95 % superior'])}] incluye el cero.",
        f"Los coeficientes Beta (estandarizados) permiten comparar variables en unidades distintas: empleados pesa más ({n(e['Beta'])}) que madurez digital ({n(m['Beta'])}).",
        f"Supuestos: los FIV están cerca de 1 (sin multicolinealidad); los residuos son normales (Shapiro-Wilk Sig. = {n(dg[0][3], 3)}) y homocedásticos (Breusch-Pagan Sig. = {n(dg[1][3], 3)}); "
        f"Durbin-Watson = {n(rm[4])}, cerca de 2, sin autocorrelación. En la app verá además el gráfico Q-Q de los residuos.",
    ]


def _apa_reg(r):
    s = r["principal"]
    rm = T(s, "Resumen del modelo").filas[0]
    an = T(s, "ANOVA").filas[0]
    co = T(s, "Coeficientes")
    e, m, y = fila(co, "empleados"), fila(co, "madurez"), fila(co, "anios")
    return (f"Se estimó una regresión lineal múltiple de las ventas anuales sobre el número de empleados, la madurez digital y los años de funcionamiento. El modelo fue significativo, "
            f"F(3, 116) = {n(an[4])}, {p(an[5])}, R² = {a(rm[1])}. El número de empleados (B = {n(e['B'])}, β = {a(e['Beta'])}, {p(e['Sig.'])}) y la madurez digital "
            f"(B = {n(m['B'])}, β = {a(m['Beta'])}, {p(m['Sig.'])}) predijeron las ventas; los años de funcionamiento no (B = {n(y['B'])}, {p(y['Sig.'])}).")


def _i_logit(r):
    s = r["principal"]
    om = T(s, "Pruebas ómnibus").filas[0]
    rm = T(s, "Resumen del modelo").filas[0]
    cl = T(s, "Tabla de clasificación").filas
    ve = T(s, "Variables en la ecuación")
    m, e, c = fila(ve, "madurez"), fila(ve, "empleados"), fila(ve, "certificacion")
    return [
        f"La prueba ómnibus (χ²({om[1]}) = {n(om[0])}, Sig. {om[2]}) indica que el modelo con las tres variables predice mejor que no tener ninguna. "
        f"El R² de Nagelkerke es {n(rm[2], 3)}: en regresión logística estos «R²» son orientativos y suelen ser más bajos que en la lineal.",
        f"El modelo clasifica bien el {n(cl[2][3], 1)} % de las empresas, pero acierta mucho más con las que no exportan ({n(cl[0][3], 1)} %) que con las que sí ({n(cl[1][3], 1)} %). "
        "Es habitual cuando un grupo es más pequeño: conviene mirar los dos porcentajes, no solo el global.",
        f"Para interpretar se usa Exp(B), la razón de probabilidades (odds ratio). Tener certificación de calidad multiplica por {n(c['Exp(B)'])} la razón de probabilidades de exportar "
        f"(IC 95 % {n(c['IC 95 % inferior de Exp(B)'])} a {n(c['IC 95 % superior de Exp(B)'])}). Cada punto de madurez digital la multiplica por {n(m['Exp(B)'], 3)}, es decir, la aumenta un "
        f"{n(100 * (m['Exp(B)'] - 1), 1)} %; diez puntos más la multiplican por {n(m['Exp(B)'] ** 10)}. Cada empleado adicional la aumenta un {n(100 * (e['Exp(B)'] - 1), 1)} %.",
        "Las tres variables son significativas (Sig. menor que 0.05 en la prueba de Wald). Un Exp(B) mayor que 1 aumenta la probabilidad; uno menor que 1 la reduce.",
    ]


def _apa_logit(r):
    s = r["principal"]
    om = T(s, "Pruebas ómnibus").filas[0]
    rm = T(s, "Resumen del modelo").filas[0]
    ve = T(s, "Variables en la ecuación")
    m, e, c = fila(ve, "madurez"), fila(ve, "empleados"), fila(ve, "certificacion")
    return (f"Una regresión logística binaria mostró que la madurez digital, el número de empleados y la certificación de calidad predicen la probabilidad de exportar, "
            f"χ²({om[1]}) = {n(om[0])}, {p(om[2])}, R² de Nagelkerke = {a(rm[2])}. La certificación de calidad (OR = {n(c['Exp(B)'])}, IC 95 % [{n(c['IC 95 % inferior de Exp(B)'])}, {n(c['IC 95 % superior de Exp(B)'])}]), "
            f"la madurez digital (OR = {n(m['Exp(B)'], 3)}, {p(m['Sig.'])}) y el número de empleados (OR = {n(e['Exp(B)'], 3)}, {p(e['Sig.'])}) aumentaron la probabilidad de exportar.")


def _i_afe(r):
    s = r["principal"]
    km = {f[0]: f[1] for f in T(s, "KMO y prueba de Bartlett").filas}
    vt = T(s, "Varianza total explicada").filas
    return [
        f"Primero se comprueba que tiene sentido hacer un análisis factorial: KMO = {n(km['Medida de adecuación muestral de Kaiser-Meyer-Olkin'], 3)} (aceptable desde 0.70) y Bartlett "
        f"χ²({km['gl']}) = {n(km['Prueba de esfericidad de Bartlett: chi-cuadrado'])}, Sig. {km['Sig.']}: las preguntas están lo bastante correlacionadas.",
        f"Tres componentes tienen autovalor mayor que 1 ({n(vt[0][1])}, {n(vt[1][1])} y {n(vt[2][1])}); el cuarto cae a {n(vt[3][1])}. Juntos explican el {n(vt[2][3], 1)} % de la varianza. "
        "El gráfico de sedimentación (en la app) muestra el «codo» después del tercer componente.",
        "En la matriz rotada (varimax), cada pregunta carga fuerte (más de 0.77) en un solo componente y débil (menos de 0.20) en los otros: "
        "el componente 1 reúne exi1-exi3 (exigencia), el 2 apo1-apo3 (apoyo) y el 3 com1-com3 (comunicación). Es la estructura que el cuestionario buscaba medir.",
        "Todas las comunalidades pasan de 0.60: el modelo de tres componentes representa bien cada pregunta. Si una pregunta cargara alto en dos componentes, o en ninguno por encima de 0.50, sería candidata a revisarse.",
    ]


def _apa_afe(r):
    s = r["principal"]
    km = {f[0]: f[1] for f in T(s, "KMO y prueba de Bartlett").filas}
    vt = T(s, "Varianza total explicada").filas
    return (f"Se realizó un análisis factorial exploratorio por componentes principales con rotación varimax sobre los nueve ítems (KMO = {a(km['Medida de adecuación muestral de Kaiser-Meyer-Olkin'])}; "
            f"prueba de Bartlett χ²({km['gl']}) = {n(km['Prueba de esfericidad de Bartlett: chi-cuadrado'])}, {p(km['Sig.'])}). Se retuvieron tres componentes con autovalor mayor que 1, que explicaron "
            f"el {n(vt[2][3], 1)} % de la varianza y correspondieron a las dimensiones de exigencia, apoyo y comunicación; todas las cargas principales superaron .77.")


def _i_sem(r):
    s = r["principal"]
    aj = {f[0]: f[1] for f in T(s, "Índices de ajuste global").filas}
    cal = T(s, "Confiabilidad y validez convergente").filas
    es = T(s, "Modelo estructural").filas
    r2 = {f[0]: f[1] for f in T(s, "R cuadrado").filas}
    ind = T(s, "Efectos indirectos").filas[0]
    return [
        f"Ajuste global: χ²({int(aj['gl'])}) = {n(aj['Chi-cuadrado'])}, Sig. = {n(aj['Sig. (chi-cuadrado)'], 3)}; CFI = {n(aj['CFI'], 3)}, TLI = {n(aj['TLI'], 3)}, RMSEA = {n(aj['RMSEA'], 3)}. "
        "Los criterios habituales piden CFI y TLI de 0.95 o más y RMSEA de 0.06 o menos: el modelo ajusta muy bien. El SRMR aparece en la misma tabla de la app.",
        "Modelo de medición: todas las cargas estandarizadas superan 0.67. La confiabilidad compuesta va de " + f"{n(min(f[3] for f in cal), 3)} a {n(max(f[3] for f in cal), 3)} y la AVE de "
        f"{n(min(f[4] for f in cal), 3)} a {n(max(f[4] for f in cal), 3)}: confiabilidad adecuada (CR ≥ 0.70) y validez convergente adecuada (AVE ≥ 0.50). "
        "En la tabla de Fornell-Larcker, la raíz de la AVE de cada constructo (diagonal) supera sus correlaciones con los demás: hay validez discriminante.",
        f"Modelo estructural: la facilidad de uso influye en la utilidad percibida (β = {n(es[0][4])}), y la utilidad (β = {n(es[1][4])}) y la facilidad (β = {n(es[2][4])}) influyen en la intención de uso; "
        f"las tres rutas son significativas (Sig. < 0.001). El modelo explica el {n(100 * r2['utilidad'], 1)} % de la utilidad y el {n(100 * r2['intencion'], 1)} % de la intención.",
        f"Mediación: la facilidad también actúa a través de la utilidad. El efecto indirecto estandarizado es {n(ind[2], 3)} (Sobel z = {n(ind[4])}, Sig. {ind[5]}) y el directo sigue siendo significativo ({n(ind[6], 3)}): "
        f"es una mediación parcial. El efecto total de la facilidad sobre la intención es {n(ind[7], 3)}.",
    ]


def _apa_sem(r):
    s = r["principal"]
    aj = {f[0]: f[1] for f in T(s, "Índices de ajuste global").filas}
    es = T(s, "Modelo estructural").filas
    ind = T(s, "Efectos indirectos").filas[0]
    return (f"El modelo de ecuaciones estructurales mostró un buen ajuste, χ²({int(aj['gl'])}) = {n(aj['Chi-cuadrado'])}, {p(aj['Sig. (chi-cuadrado)'])}, CFI = {a(aj['CFI'], 3)}, "
            f"TLI = {a(aj['TLI'], 3)}, RMSEA = {a(aj['RMSEA'], 3)}. La facilidad de uso percibida predijo la utilidad percibida (β = {a(es[0][4])}, p < .001), y la utilidad (β = {a(es[1][4])}, p < .001) "
            f"y la facilidad (β = {a(es[2][4])}, p < .001) predijeron la intención de uso. El efecto indirecto de la facilidad a través de la utilidad fue significativo (β = {a(ind[2])}, p < .001), "
            "lo que indica una mediación parcial.")


EJEMPLOS = [
    dict(carpeta="01_validez_contenido_lawshe", archivo="jueces_clima_laboral.sav", datos=D.validez_contenido, procedimiento="validez_contenido", tema="Escala",
         titulo="Validez de contenido con jueces expertos: Lawshe, CVR, CVI y V de Aiken",
         corta="Ocho jueces califican la relevancia de los 10 ítems de un cuestionario de clima laboral (1 a 4). ¿Qué ítems se conservan?",
         caso=["Una estudiante de maestría diseñó un cuestionario de clima organizacional con 10 ítems. Antes de aplicarlo, pidió a ocho jueces expertos que calificaran la relevancia de cada ítem "
               "en una escala de 1 (no relevante) a 4 (muy relevante). La pregunta es: ¿qué ítems tienen validez de contenido y cuáles hay que revisar o eliminar?",
               "En la base, cada caso (fila) es un juez y cada variable (it1 a it10) es un ítem, con la calificación que le dio ese juez."],
         pasos=["Archivo → Ejemplos resueltos → «Validez de contenido con jueces expertos» → Abrir la base y el análisis. (O abra jueces_clima_laboral.sav y vaya a Analizar → Escala → Validez de contenido por jueces expertos.)",
                "En «Cómo están los datos» deje «Cada caso es un juez; cada variable, un ítem».",
                "Pase it1 a it10 al recuadro «Ítems». No pase la variable juez.",
                "Deje vacío «Valores que cuentan como favorables»: la app toma 3 y 4 en una escala de 1 a 4. Deje la escala en automático (la toma de las etiquetas de valor) y α = 0.05.",
                "Pulse Aceptar."],
         corridas=[("principal", "validez_contenido", dict(variables=[f"it{i}" for i in range(1, 11)]))],
         interpretar=_i_validez, apa=_apa_validez,
         practica=["Corra el análisis solo con los índices de Polit y Beck. ¿Cuántos ítems alcanzan el I-CVI mínimo de 0.78?",
                   "Quite it4 e it9 (no los pase al recuadro) y vuelva a correrlo. ¿Cuánto sube el S-CVI/Ave?",
                   "Suponga que solo cuenta como favorable el 4 («muy relevante»). Escriba 4 en «Valores favorables». ¿Qué ítems se pierden?"]),
    dict(carpeta="02_fiabilidad_alfa_cronbach", archivo="satisfaccion_clientes.sav", datos=D.fiabilidad, procedimiento="fiabilidad", tema="Escala",
         titulo="Fiabilidad de una escala (alfa de Cronbach) y el ítem invertido",
         corta="200 clientes responden 6 ítems de satisfacción (1 a 5). El alfa sale bajo: ¿la escala es mala o hay un ítem redactado al revés?",
         caso=["Una tienda midió la satisfacción de 200 clientes con seis afirmaciones (1 = muy en desacuerdo, 5 = muy de acuerdo). Antes de sumar los ítems en un puntaje de satisfacción, "
               "hay que comprobar que la escala sea consistente: que los seis ítems midan lo mismo."],
         pasos=["Abra la base (Archivo → Ejemplos resueltos → «Fiabilidad de una escala» → Abrir la base y el análisis).",
                "Analizar → Escala → Análisis de fiabilidad. Pase sat1 a sat6 y pulse Aceptar. Lea el alfa y la tabla total-elemento.",
                "Invierta el ítem 4: Datos → Calcular variable. Nombre: sat4_inv. Fórmula: 6 - sat4. Etiqueta: «Tuve problemas que nadie me resolvió (invertido)». Aceptar.",
                "Vuelva a Analizar → Escala → Análisis de fiabilidad, ahora con sat1, sat2, sat3, sat4_inv, sat5 y sat6."],
         corridas=[("principal", "fiabilidad", dict(variables=[f"sat{i}" for i in range(1, 7)])),
                   ("transformar", "calcular_variable", dict(nombre="sat4_inv", formula="6 - sat4", etiqueta_variable="Tuve problemas que nadie me resolvió (invertido)")),
                   ("corregida", "fiabilidad", dict(variables=["sat1", "sat2", "sat3", "sat4_inv", "sat5", "sat6"]))],
         titulos_corridas={"principal": "Primera corrida: los seis ítems tal como están", "corregida": "Segunda corrida: con el ítem 4 invertido"},
         interpretar=_i_fiab, apa=_apa_fiab,
         practica=["Calcule el puntaje total de satisfacción con Datos → Calcular variable: media(sat1, sat2, sat3, sat4_inv, sat5, sat6). ¿Entre qué valores queda?",
                   "¿Qué pasa con el alfa si además elimina sat6? Mire la columna «Alfa si se elimina el ítem» de la segunda corrida antes de probarlo."]),
    dict(carpeta="03_explorar_normalidad", archivo="ventas_mipymes.sav", datos=D.explorar, procedimiento="explorar", tema="Estadísticos descriptivos",
         titulo="Explorar una variable: asimetría, atípicos y normalidad",
         corta="Ventas anuales de 120 mipymes por tamaño. ¿Se pueden comparar las medias o la variable está demasiado sesgada?",
         caso=["Antes de comparar las ventas de micro, pequeñas y medianas empresas, conviene mirar cómo se distribuyen. Las variables monetarias suelen tener muchas empresas que venden poco "
               "y unas pocas que venden mucho, y eso cambia qué prueba se debe usar."],
         pasos=["Abra la base (Ejemplos resueltos → «Explorar una variable» → Abrir la base y el análisis).",
                "Analizar → Estadísticos descriptivos → Explorar. Pase ventas a «Lista de dependientes» y tamano a «Lista de factores». Aceptar.",
                "Compare la media y la mediana de cada grupo y lea la prueba de Shapiro-Wilk.",
                "Cree el logaritmo: Datos → Calcular variable. Nombre: ln_ventas. Fórmula: ln(ventas). Aceptar.",
                "Repita Explorar con ln_ventas (sin factor) y compare. Si quiere verlo, Analizar → Estadísticos descriptivos → Gráficos con ventas y ln_ventas."],
         corridas=[("principal", "explorar", dict(variables=["ventas"], factor="tamano")),
                   ("transformar", "calcular_variable", dict(nombre="ln_ventas", formula="ln(ventas)", etiqueta_variable="Logaritmo natural de las ventas")),
                   ("log", "explorar", dict(variables=["ln_ventas"]))],
         titulos_corridas={"principal": "Explorar: ventas por tamaño de empresa", "log": "Explorar: logaritmo de las ventas"},
         interpretar=_i_explorar, apa=_apa_explorar,
         practica=["Compare las ventas de los tres tamaños con Kruskal-Wallis (Analizar → Pruebas no paramétricas). ¿Hay diferencias?",
                   "Haga el mismo contraste con un ANOVA de un factor sobre ln_ventas. ¿Llega a la misma conclusión?"]),
    dict(carpeta="04_prueba_t_independientes", archivo="satisfaccion_venta_en_linea.sav", datos=D.t_independientes, procedimiento="t_independientes", tema="Comparar medias",
         titulo="Prueba t para muestras independientes: ¿vender en línea se asocia con clientes más satisfechos?",
         corta="150 mipymes: índice de satisfacción de sus clientes según vendan o no en línea. Prueba t, Levene y tamaño del efecto.",
         caso=["Se quiere saber si las mipymes que venden en línea tienen clientes más satisfechos que las que no. Hay 150 empresas: 70 venden en línea (código 1) y 80 no (código 2). "
               "La satisfacción es un índice de 0 a 100."],
         pasos=["Abra la base (Ejemplos resueltos → «Prueba t para muestras independientes» → Abrir la base y el análisis).",
                "Analizar → Comparar medias → Prueba T para muestras independientes.",
                "Pase satisfaccion a «Variables de prueba» y vende_en_linea a «Variable de agrupación». Grupo 1 = 1 y Grupo 2 = 2. Aceptar."],
         corridas=[("principal", "t_independientes", dict(variables=["satisfaccion"], grupo="vende_en_linea", grupo1="1", grupo2="2"))],
         interpretar=_i_t, apa=_apa_t,
         practica=["Repita la comparación con la U de Mann-Whitney (Analizar → Pruebas no paramétricas). ¿Cambia la conclusión?",
                   "Explique con sus palabras por qué el intervalo de confianza de la diferencia y la Sig. dicen lo mismo."]),
    dict(carpeta="05_prueba_t_relacionadas", archivo="productividad_capacitacion.sav", datos=D.t_pareadas, procedimiento="t_pareadas", tema="Comparar medias",
         titulo="Prueba t para muestras relacionadas: productividad antes y después de una capacitación",
         corta="40 operarios medidos antes y después de una capacitación. Prueba t pareada, Wilcoxon y tamaño del efecto.",
         caso=["Una planta capacitó a 40 operarios y midió cuántas unidades produce cada uno por hora antes y después. ¿La productividad cambió?",
               "Cada fila es un operario, con sus dos mediciones en dos columnas (antes y despues)."],
         pasos=["Abra la base (Ejemplos resueltos → «Prueba t para muestras relacionadas» → Abrir la base y el análisis).",
                "Analizar → Comparar medias → Prueba T para muestras relacionadas. Marque antes y despues (Ctrl + clic) y páselas juntas: forman el par. Aceptar.",
                "Como comprobación, Analizar → Pruebas no paramétricas → Wilcoxon con el mismo par."],
         corridas=[("principal", "t_pareadas", dict(pares=[["antes", "despues"]])), ("wilcoxon", "wilcoxon", dict(pares=[["antes", "despues"]]))],
         titulos_corridas={"principal": "Prueba t para muestras relacionadas", "wilcoxon": "Comprobación no paramétrica: Wilcoxon"},
         interpretar=_i_par, apa=_apa_par,
         practica=["Cree la variable diferencia = despues - antes y explórela (Analizar → Estadísticos descriptivos → Explorar). ¿Es razonable suponer que es normal?",
                   "¿Qué diseño haría falta para afirmar que la capacitación causó el aumento?"]),
    dict(carpeta="06_anova_un_factor_tukey", archivo="margen_por_sector.sav", datos=D.anova, procedimiento="anova_un_factor", tema="Comparar medias",
         titulo="ANOVA de un factor con comparaciones de Tukey: margen de utilidad por sector",
         corta="160 empresas de cuatro sectores. ¿Difiere el margen de utilidad? ¿Entre cuáles sectores?",
         caso=["Se compara el margen de utilidad neta (%) de 160 empresas de cuatro sectores: comercio, industria, servicios y agropecuario (40 de cada uno). ¿Hay sectores más rentables?"],
         pasos=["Abra la base (Ejemplos resueltos → «ANOVA de un factor» → Abrir la base y el análisis).",
                "Analizar → Comparar medias → ANOVA de un factor. Pase margen a «Dependientes» y sector a «Factor». Deje marcadas las comparaciones de Tukey. Aceptar."],
         corridas=[("principal", "anova_un_factor", dict(dependientes=["margen"], factor="sector"))],
         interpretar=_i_anova, apa=_apa_anova,
         practica=["Corra el ANOVA con la corrección de Bonferroni en lugar de Tukey. ¿Cambian las parejas significativas?",
                   "Repita el contraste con Kruskal-Wallis y compare."]),
    dict(carpeta="07_chi_cuadrado_tablas_cruzadas", archivo="credito_por_tamano.sav", datos=D.tablas_cruzadas, procedimiento="tablas_cruzadas", tema="Estadísticos descriptivos",
         titulo="Tablas cruzadas y chi-cuadrado: acceso al crédito según el tamaño de la empresa",
         corta="300 mipymes: ¿obtuvieron crédito bancario? según su tamaño. Porcentajes de fila, chi-cuadrado y V de Cramér.",
         caso=["Se pregunta a 300 mipymes si obtuvieron crédito bancario el último año. ¿El acceso al crédito depende del tamaño de la empresa?"],
         pasos=["Abra la base (Ejemplos resueltos → «Tablas cruzadas y chi-cuadrado» → Abrir la base y el análisis).",
                "Analizar → Estadísticos descriptivos → Tablas cruzadas. Pase tamano a «Filas» y credito a «Columnas».",
                "En «Porcentajes» marque Fila. Deje marcado el chi-cuadrado. Aceptar."],
         corridas=[("principal", "tablas_cruzadas", dict(filas="tamano", columnas="credito", porcentajes=["fila"]))],
         interpretar=_i_chi, apa=_apa_chi,
         practica=["Pida los porcentajes de columna. ¿Qué pregunta responden?", "¿Qué tamaño concentra la mayor parte de las empresas sin crédito?"]),
    dict(carpeta="08_regresion_lineal_multiple", archivo="ventas_empleados_madurez.sav", datos=D.regresion_lineal, procedimiento="regresion_lineal", tema="Regresión",
         titulo="Regresión lineal múltiple: qué explica las ventas de las mipymes",
         corta="120 mipymes: ventas según empleados, madurez digital y años de funcionamiento. Coeficientes, Beta, FIV y supuestos.",
         caso=["Se quiere saber qué variables se asocian con las ventas anuales de 120 mipymes: el número de empleados, el índice de madurez digital (0 a 100) y los años de funcionamiento."],
         pasos=["Abra la base (Ejemplos resueltos → «Regresión lineal múltiple» → Abrir la base y el análisis).",
                "Analizar → Regresión → Regresión lineal. Pase ventas a «Dependiente» y empleados, madurez y anios a «Independientes». Aceptar."],
         corridas=[("principal", "regresion_lineal", dict(dependiente="ventas", independientes=["empleados", "madurez", "anios"]))],
         interpretar=_i_reg, apa=_apa_reg,
         practica=["Quite anios del modelo. ¿Cambia el R² corregido?",
                   "Use el campo «Predecir» con: empleados = 20, madurez = 70, anios = 10. ¿Qué ventas pronostica el modelo y con qué intervalo?"]),
    dict(carpeta="09_regresion_logistica", archivo="exportacion_mipymes.sav", datos=D.regresion_logistica, procedimiento="regresion_logistica", tema="Regresión",
         titulo="Regresión logística binaria: qué aumenta la probabilidad de exportar",
         corta="250 empresas: ¿exporta (sí/no)? según madurez digital, empleados y certificación de calidad. Exp(B) y tabla de clasificación.",
         caso=["De 250 empresas, 84 exportan. Se quiere saber si la madurez digital, el número de empleados y tener certificación de calidad se asocian con la probabilidad de exportar. "
               "La variable dependiente es binaria (0 = no exporta, 1 = exporta), por eso se usa la regresión logística y no la lineal."],
         pasos=["Abra la base (Ejemplos resueltos → «Regresión logística binaria» → Abrir la base y el análisis).",
                "Analizar → Regresión → Regresión logística binaria. Pase exporta a «Dependiente» y madurez, empleados y certificacion a «Covariables». Aceptar."],
         corridas=[("principal", "regresion_logistica", dict(dependiente="exporta", independientes=["madurez", "empleados", "certificacion"]))],
         interpretar=_i_logit, apa=_apa_logit,
         practica=["Calcule cuánto cambia la razón de probabilidades de exportar con 50 empleados más.",
                   "¿Por qué el porcentaje global de aciertos puede engañar cuando un grupo es mucho más pequeño que el otro?"]),
    dict(carpeta="10_analisis_factorial_exploratorio", archivo="liderazgo_jefe.sav", datos=D.factorial, procedimiento="factorial_exploratorio", tema="Reducción de dimensiones",
         titulo="Análisis factorial exploratorio: las dimensiones de un cuestionario de liderazgo",
         corta="300 empleados responden 9 preguntas sobre su jefe. ¿Cuántas dimensiones hay y qué preguntas van juntas? KMO, Bartlett y varimax.",
         caso=["Un cuestionario de nueve preguntas busca medir cómo perciben los empleados a su jefe. Se cree que hay tres dimensiones (comunicación, apoyo y exigencia), "
               "pero antes de usarlo hay que comprobar que los datos muestran esa estructura."],
         pasos=["Abra la base (Ejemplos resueltos → «Análisis factorial exploratorio» → Abrir la base y el análisis).",
                "Analizar → Reducción de dimensiones → Análisis factorial exploratorio. Pase las nueve preguntas (com1 a exi3). Deje el número de factores en 0 (criterio de Kaiser) y la rotación varimax. Aceptar."],
         corridas=[("principal", "factorial_exploratorio", dict(variables=["com1", "com2", "com3", "apo1", "apo2", "apo3", "exi1", "exi2", "exi3"]))],
         interpretar=_i_afe, apa=_apa_afe,
         practica=["Calcule el alfa de Cronbach de cada dimensión (Analizar → Escala → Análisis de fiabilidad).",
                   "Confirme la estructura con un análisis factorial confirmatorio en el menú SEM (solo la medición, sin regresiones)."]),
    dict(carpeta="11_sem_modelo_aceptacion_tecnologica", archivo="banca_movil_tam.sav", datos=D.sem, procedimiento="sem", tema="SEM", modelo=SEM_TAM,
         titulo="Modelo de ecuaciones estructurales: aceptación de una app de banca móvil",
         corta="350 usuarios: facilidad de uso → utilidad percibida → intención de uso. Ajuste, confiabilidad, AVE, Fornell-Larcker y mediación.",
         caso=["Según el modelo de aceptación tecnológica, cuanto más fácil de usar es una tecnología, más útil se percibe, y las dos cosas aumentan la intención de usarla. "
               "Se encuestó a 350 usuarios de una app de banca móvil con nueve preguntas (1 a 7): tres de facilidad de uso (fu1-fu3), tres de utilidad percibida (up1-up3) y tres de intención de uso (iu1-iu3)."],
         pasos=["Archivo → Ejemplos resueltos → «Modelo de ecuaciones estructurales» → Abrir la base y el modelo. El modelo queda dibujado en el lienzo.",
                "Si prefiere construirlo usted: SEM → Construir un modelo. Con el asistente, cree los tres conceptos con sus preguntas y las tres relaciones; o en «Modo avanzado» escriba la sintaxis de abajo.",
                "Estimador ML y solución estandarizada. Pulse Estimar."],
         sintaxis=SEM_TAM,
         corridas=[("principal", "sem", dict(sintaxis=SEM_TAM))],
         omitir=["Varianzas y covarianzas"],
         interpretar=_i_sem, apa=_apa_sem,
         practica=["Estime solo la medición (análisis factorial confirmatorio) con el botón «Estimar solo la medición». ¿Cambian las cargas?",
                   "Quite la ruta directa intencion ~ facilidad. ¿Empeora el ajuste? ¿Qué dice ahora la tabla de efectos indirectos?"]),
]


# ----------------------------------------------------------------------------- Word
def _sombrear(celda, color="DCE6F1"):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def _tabla(doc, b):
    doc.add_paragraph(b.titulo, style="Heading 4")
    t = doc.add_table(rows=1, cols=len(b.columnas))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, c in enumerate(b.columnas):
        cel = t.rows[0].cells[i]
        cel.text = str(c)
        _sombrear(cel)
        for par in cel.paragraphs:
            for run in par.runs:
                run.bold = True
    for f in b.filas:
        cells = t.add_row().cells
        for i, v in enumerate(f):
            cells[i].text = "" if v is None else (f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v))
    for row in t.rows:
        for cel in row.cells:
            for par in cel.paragraphs:
                for run in par.runs:
                    run.font.size = Pt(8.5)
    for nota in b.notas:
        q = doc.add_paragraph(nota)
        q.runs[0].italic = True
        q.runs[0].font.size = Pt(8.5)


def _salida(doc, s, omitir):
    for b in s.bloques:
        if b.tipo == "tabla" and not any(b.titulo.startswith(o) for o in omitir):
            _tabla(doc, b)
        elif b.tipo == "texto" and not b.texto.startswith("Referencias:"):
            q = doc.add_paragraph(b.texto)
            if b.nivel == "aviso":
                q.runs[0].font.color.rgb = RGBColor(0xB4, 0x53, 0x09)
        elif b.tipo == "figura":
            _figura(doc, b)
        elif b.tipo == "grafo":
            q = doc.add_paragraph(f"[En la app aparece aquí: {b.titulo}]")
            q.runs[0].italic = True


NAVEGADORES = ("C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def _png(svg: str) -> bytes:
    """SVG → PNG con Chrome o Edge sin ventana; si no hay navegador, con PyMuPDF (pierde los trazos punteados)."""
    import re
    import subprocess
    ancho, alto = (int(x) for x in re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    nav = next((x for x in NAVEGADORES if Path(x).exists()), None)
    if nav:
        with tempfile.TemporaryDirectory() as tmp:
            pagina, salida = Path(tmp) / "f.html", Path(tmp) / "f.png"
            pagina.write_text(f"<!doctype html><meta charset='utf-8'><body style='margin:0'>{svg}</body>", encoding="utf-8")
            subprocess.run([nav, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=3", f"--window-size={ancho},{alto}",
                            f"--user-data-dir={Path(tmp) / 'perfil'}", f"--screenshot={salida}", pagina.as_uri()], capture_output=True, timeout=120)
            if salida.exists():
                return salida.read_bytes()
    import fitz
    with fitz.open(stream=svg.encode("utf-8"), filetype="svg") as d:
        return d[0].get_pixmap(dpi=200).tobytes("png")


def _figura(doc, b):
    """La figura de la app (un SVG) pasa al Word como imagen, dibujada por el navegador para que quede igual que en pantalla."""
    import io

    doc.add_paragraph(b.titulo, style="Heading 4")
    doc.add_picture(io.BytesIO(_png(b.svg)), width=Cm(14))
    for nota in b.notas:
        q = doc.add_paragraph(nota)
        q.runs[0].italic = True
        q.runs[0].font.size = Pt(8.5)


def documento(ej, ds, resultados, ruta):
    doc = Document()
    base = f" · Base: {ej['archivo']}" if ej.get("archivo") else " · Calculadora (sin base de datos)"
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    doc.add_heading(ej["titulo"], level=1)
    q = doc.add_paragraph(f"Ejemplo resuelto · Estadística · SEM (sem.jarestrepo.com){base}")
    q.runs[0].font.size = Pt(9)
    q = doc.add_paragraph(AVISO if ej.get("archivo") else "Caso hipotético con fines didácticos.")
    q.runs[0].italic = True
    q.runs[0].font.size = Pt(9)

    doc.add_heading("1. El caso", level=2)
    for t in ej["caso"]:
        doc.add_paragraph(t)

    if ds is None:
        doc.add_heading("2. Los datos del caso", level=2)
        doc.add_paragraph("Este ejemplo no usa una base de datos: los valores se escriben en la calculadora.")
        t = doc.add_table(rows=1, cols=2)
        t.style = "Table Grid"
        for i, c in enumerate(["Campo de la calculadora", "Valor"]):
            t.rows[0].cells[i].text = c
            _sombrear(t.rows[0].cells[i])
        for campo, valor in ej["entradas"]:
            c = t.add_row().cells
            c[0].text, c[1].text = campo, valor
            if "\n" in valor:
                for run in c[1].paragraphs[0].runs:
                    run.font.name = "Consolas"
        return _resto(doc, ej, resultados, ruta)
    doc.add_heading("2. Las variables", level=2)
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for i, c in enumerate(["Variable", "Etiqueta", "Valores"]):
        t.rows[0].cells[i].text = c
        _sombrear(t.rows[0].cells[i])
    for v in ds.variables:
        c = t.add_row().cells
        c[0].text, c[1].text = v.nombre, v.etiqueta
        c[2].text = "; ".join(f"{k} = {lab}" for k, lab in v.etiquetas_valores.items())
    for row in t.rows:
        for cel in row.cells:
            for par in cel.paragraphs:
                for run in par.runs:
                    run.font.size = Pt(9)
    return _resto(doc, ej, resultados, ruta)


def _resto(doc, ej, resultados, ruta):
    doc.add_heading("3. Cómo hacerlo en Estadística · SEM", level=2)
    for i, paso in enumerate(ej["pasos"], 1):
        doc.add_paragraph(paso, style="List Number")
    if ej.get("sintaxis"):
        doc.add_paragraph("Sintaxis del modelo:")
        q = doc.add_paragraph(ej["sintaxis"])
        q.runs[0].font.name = "Consolas"
        q.runs[0].font.size = Pt(10)

    doc.add_heading("4. Resultados que da la app", level=2)
    titulos = ej.get("titulos_corridas", {})
    for clave, s in resultados.items():
        if clave == "transformar":
            continue
        if titulos.get(clave):
            doc.add_heading(titulos[clave], level=3)
        _salida(doc, s, ej.get("omitir", []))

    doc.add_heading("5. Cómo se interpreta", level=2)
    for t in ej["interpretar"](resultados):
        doc.add_paragraph(t)

    doc.add_heading("6. Cómo reportarlo (estilo APA)", level=2)
    q = doc.add_paragraph(ej["apa"](resultados))
    q.paragraph_format.left_indent = Pt(18)

    doc.add_heading("7. Para practicar", level=2)
    for t in ej["practica"]:
        doc.add_paragraph(t, style="List Bullet")

    q = doc.add_paragraph("Cite la aplicación: Restrepo-Morales, J. A. (2026). Estadística · SEM. https://doi.org/10.5281/zenodo.24600176")
    q.runs[0].font.size = Pt(9)
    doc.save(ruta)


def _parametros(ej):
    if "parametros" in ej:
        return ej["parametros"]
    if ej["procedimiento"] == "sem":
        return {}
    for _, proc, params in ej["corridas"]:
        if proc == ej["procedimiento"]:
            return params
    return {}


def main(salida: Path, solo: list[str] | None = None) -> None:
    from resueltos_ejemplos2 import EJEMPLOS2
    salida.mkdir(parents=True, exist_ok=True)
    manifiesto = []
    for ej in EJEMPLOS + EJEMPLOS2:
        carpeta = salida / ej["carpeta"]
        params_cuadro = _parametros(ej)
        entrada_manifiesto = {"carpeta": ej["carpeta"], "titulo": ej["titulo"], "tema": ej["tema"], "procedimiento": ej["procedimiento"],
                              "modelo": ej.get("modelo", ""), "parametros": params_cuadro, "datos": ej.get("archivo") or "",
                              "solucion": f"Solucion_{ej['carpeta']}.pdf",
                              "descripcion": ej["corta"] + " " + (AVISO if ej.get("archivo") else "Caso hipotético con fines didácticos.")}
        manifiesto.append(entrada_manifiesto)
        if solo and ej["carpeta"][:2] not in solo:
            continue
        carpeta.mkdir(exist_ok=True)
        ds = None
        if ej.get("datos"):
            ds = armar_ds(ej["datos"])
            ruta_sav = carpeta / ej["archivo"]
            escribir_sav(ds.df, ds.variables, ruta_sav)
            df, vs = leer_archivo(ruta_sav)          # se analiza la base RELEÍDA del .sav, igual que la abrirá el estudiante
            ds = Dataset("gen", ej["archivo"], df, vs)
        resultados = {}
        for clave, proc, params in ej["corridas"]:
            if proc == "calcular_variable":
                resultados[clave] = TR.calcular_variable(ds, **params)
            elif proc in CALCULADORAS:
                resultados[clave] = CALCULADORAS[proc](**params)
            else:
                resultados[clave] = PROCEDIMIENTOS[proc](ds, **params)
            errores = [b.texto for b in resultados[clave].bloques if b.tipo == "texto" and b.nivel == "error"]
            assert not errores, (ej["carpeta"], clave, errores)
        ds_vars = Dataset("gen", ej["archivo"], *leer_archivo(carpeta / ej["archivo"])) if ds is not None else None
        documento(ej, ds_vars, resultados, carpeta / f"Solucion_{ej['carpeta']}.docx")
        if ds is not None:
            (carpeta / Path(ej["archivo"]).with_suffix(".txt").name).write_text(ej["corta"] + " Incluye la solución paso a paso. " + AVISO, encoding="utf-8")
        print("listo", ej["carpeta"])
    (salida / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]), sys.argv[2:] or None)
