"""Segunda tanda de bases de ejemplos resueltos (12 a 40). Todas SIMULADAS con fines didácticos, con semilla fija."""
from __future__ import annotations

import numpy as np
import pandas as pd

from resueltos_datos import RNG, _likert

ACUERDO5 = {"1": "Muy en desacuerdo", "2": "En desacuerdo", "3": "Neutral", "4": "De acuerdo", "5": "Muy de acuerdo"}
SINO01 = {"0": "No", "1": "Sí"}


def frecuencias():
    """400 clientes de un almacén: medio de pago, nivel educativo y frecuencia de compra."""
    r = RNG(1201)
    n = 400
    pago = r.choice([1, 2, 3, 4], n, p=[.38, .27, .25, .10])
    edu = r.choice([1, 2, 3, 4, 5], n, p=[.08, .30, .27, .25, .10])
    frec = r.choice([1, 2, 3, 4], n, p=[.15, .40, .30, .15])
    edu = np.where(r.random(n) < .03, 9, edu)          # 3 % no respondió: código 9, perdido
    df = pd.DataFrame({"cliente": np.arange(1, n + 1), "medio_pago": pago, "educacion": edu, "frecuencia": frec})
    meta = {"cliente": ("Número del cliente", {}), "medio_pago": ("Medio de pago más usado", {"1": "Efectivo", "2": "Tarjeta débito", "3": "Tarjeta crédito", "4": "Billetera digital"}),
            "educacion": ("Nivel educativo", {"1": "Primaria", "2": "Bachillerato", "3": "Técnico o tecnológico", "4": "Universitario", "5": "Posgrado", "9": "No responde"}),
            "frecuencia": ("Frecuencia de compra", {"1": "Semanal", "2": "Quincenal", "3": "Mensual", "4": "Ocasional"})}
    return df, meta, {"educacion": [9]}


def descriptivos():
    """250 empleados: edad, salario, horas extra al mes y antigüedad."""
    r = RNG(1301)
    n = 250
    edad = np.clip(r.normal(36, 9, n), 19, 64).round(0)
    antig = np.clip((edad - 19) * r.uniform(.1, .7, n), 0, None).round(1)
    salario = np.round(np.exp(r.normal(15.0, .35, n)) / 1e3, 0) * 1e3 / 1e6
    horas = r.poisson(6, n)
    df = pd.DataFrame({"empleado": np.arange(1, n + 1), "edad": edad, "antiguedad": antig, "salario": np.round(salario, 3), "horas_extra": horas})
    meta = {"empleado": ("Número del empleado", {}), "edad": ("Edad (años)", {}), "antiguedad": ("Antigüedad en la empresa (años)", {}),
            "salario": ("Salario mensual (millones de pesos)", {}), "horas_extra": ("Horas extra en el mes", {})}
    return df, meta, {}


def t_una_muestra():
    """60 pedidos: horas de entrega. La meta de la empresa es 48 horas."""
    r = RNG(1401)
    h = np.round(r.normal(51.5, 9, 60), 1)
    return pd.DataFrame({"pedido": np.arange(1, 61), "horas_entrega": h}), {"pedido": ("Número del pedido", {}), "horas_entrega": ("Horas desde la compra hasta la entrega", {})}, {}


def proporcion():
    """500 piezas inspeccionadas: ¿la tasa de defectos supera el 5 % que permite el contrato?"""
    r = RNG(1501)
    d = (r.random(500) < .072).astype(int)
    return pd.DataFrame({"pieza": np.arange(1, 501), "defectuosa": d}), {"pieza": ("Número de la pieza", {}), "defectuosa": ("¿La pieza es defectuosa?", SINO01)}, {}


def chi_bondad():
    """240 consumidores eligen su marca preferida entre cuatro. ¿Las cuatro son igual de preferidas?"""
    r = RNG(1601)
    m = r.choice([1, 2, 3, 4], 240, p=[.32, .27, .24, .17])
    return pd.DataFrame({"consumidor": np.arange(1, 241), "marca": m}), {"consumidor": ("Número del consumidor", {}), "marca": ("Marca preferida", {"1": "Marca A", "2": "Marca B", "3": "Marca C", "4": "Marca D"})}, {}


def normalidad():
    """180 estudiantes: puntaje de una prueba de conocimientos (casi normal) y tiempo para terminarla (asimétrico)."""
    r = RNG(1701)
    p = np.clip(r.normal(65, 12, 180), 0, 100).round(0)
    t = np.round(20 + r.gamma(2, 9, 180), 1)
    return pd.DataFrame({"estudiante": np.arange(1, 181), "puntaje": p, "tiempo": t}), {"estudiante": ("Número del estudiante", {}), "puntaje": ("Puntaje de la prueba (0 a 100)", {}), "tiempo": ("Minutos para terminar la prueba", {})}, {}


def mann_whitney():
    """120 empleados: satisfacción con el trabajo (1 a 5) según trabajen en casa o en la oficina."""
    r = RNG(1801)
    mod = np.repeat([1, 2], [55, 65])
    lat = np.where(mod == 1, .45, 0) + r.normal(size=120)
    s = _likert(lat)
    return (pd.DataFrame({"empleado": np.arange(1, 121), "modalidad": mod, "satisfaccion": s}),
            {"empleado": ("Número del empleado", {}), "modalidad": ("Modalidad de trabajo", {"1": "En casa", "2": "En la oficina"}), "satisfaccion": ("Satisfacción con el trabajo", ACUERDO5)}, {})


def kruskal():
    """150 clientes de tres sucursales: minutos de espera para ser atendidos (muy asimétrico)."""
    r = RNG(1901)
    suc = np.repeat([1, 2, 3], 50)
    esc = {1: 6, 2: 9, 3: 6.5}
    t = np.round(np.array([r.gamma(1.6, esc[s] / 1.6) for s in suc]) + 1, 1)
    return (pd.DataFrame({"cliente": np.arange(1, 151), "sucursal": suc, "espera": t}),
            {"cliente": ("Número del cliente", {}), "sucursal": ("Sucursal", {"1": "Centro", "2": "Norte", "3": "Sur"}), "espera": ("Minutos de espera", {})}, {})


def friedman():
    """30 consumidores califican de 1 a 10 tres diseños de empaque (cada uno los califica todos)."""
    r = RNG(2001)
    base = r.normal(6, 1.2, 30)
    a = np.clip(np.round(base + r.normal(0, 1, 30)), 1, 10)
    b = np.clip(np.round(base + 1.1 + r.normal(0, 1, 30)), 1, 10)
    c = np.clip(np.round(base + .2 + r.normal(0, 1, 30)), 1, 10)
    df = pd.DataFrame({"consumidor": np.arange(1, 31), "diseno_a": a, "diseno_b": b, "diseno_c": c})
    return df, {"consumidor": ("Número del consumidor", {}), "diseno_a": ("Calificación del diseño A (1 a 10)", {}), "diseno_b": ("Calificación del diseño B (1 a 10)", {}), "diseno_c": ("Calificación del diseño C (1 a 10)", {})}, {}


def mcnemar():
    """200 personas: ¿compraría el producto? antes y después de ver un anuncio."""
    r = RNG(2101)
    antes = (r.random(200) < .35).astype(int)
    despues = np.where(antes == 1, (r.random(200) < .88).astype(int), (r.random(200) < .27).astype(int))
    df = pd.DataFrame({"persona": np.arange(1, 201), "compra_antes": antes, "compra_despues": despues})
    return df, {"persona": ("Número de la persona", {}), "compra_antes": ("¿Compraría? (antes del anuncio)", SINO01), "compra_despues": ("¿Compraría? (después del anuncio)", SINO01)}, {}


def medias_grupo():
    """200 vendedores de cuatro regiones: ventas del trimestre y número de clientes nuevos."""
    r = RNG(2201)
    reg = r.choice([1, 2, 3, 4], 200)
    mv = {1: 120, 2: 98, 3: 105, 4: 131}
    v = np.round(np.array([r.normal(mv[g], 22) for g in reg]), 1)
    cl = np.array([r.poisson(mv[g] / 12) for g in reg])
    df = pd.DataFrame({"vendedor": np.arange(1, 201), "region": reg, "ventas": v, "clientes_nuevos": cl})
    return df, {"vendedor": ("Número del vendedor", {}), "region": ("Región", {"1": "Andina", "2": "Caribe", "3": "Pacífica", "4": "Orinoquía"}),
                "ventas": ("Ventas del trimestre (millones de pesos)", {}), "clientes_nuevos": ("Clientes nuevos en el trimestre", {})}, {}


def anova2():
    """160 estudiantes: nota final según método de enseñanza (tradicional, invertido) y jornada (diurna, nocturna). Con interacción."""
    r = RNG(2301)
    met = np.repeat([1, 2], 80)
    jor = np.tile(np.repeat([1, 2], 40), 2)
    media = 3.4 + 0.1 * (met == 2) - 0.1 * (jor == 2) + 0.65 * ((met == 2) & (jor == 2))
    nota = np.round(np.clip(r.normal(media, .42), 0, 5), 2)
    df = pd.DataFrame({"estudiante": np.arange(1, 161), "metodo": met, "jornada": jor, "nota": nota})
    return df, {"estudiante": ("Número del estudiante", {}), "metodo": ("Método de enseñanza", {"1": "Tradicional", "2": "Aula invertida"}),
                "jornada": ("Jornada", {"1": "Diurna", "2": "Nocturna"}), "nota": ("Nota final (0 a 5)", {})}, {}


def medidas_repetidas():
    """45 empleados: nivel de estrés (0 a 40) al inicio, a la mitad y al final de un programa de bienestar."""
    r = RNG(2401)
    base = r.normal(26, 5, 45)
    t1 = base + r.normal(0, 2.5, 45)
    t2 = base - 2.2 + r.normal(0, 2.8, 45)
    t3 = base - 3.4 + r.normal(0, 3.3, 45)
    df = pd.DataFrame({"empleado": np.arange(1, 46), "estres_inicio": np.round(t1, 1), "estres_mitad": np.round(t2, 1), "estres_final": np.round(t3, 1)})
    return df, {"empleado": ("Número del empleado", {}), "estres_inicio": ("Estrés al inicio del programa", {}), "estres_mitad": ("Estrés a la mitad del programa", {}), "estres_final": ("Estrés al final del programa", {})}, {}


def ancova():
    """90 estudiantes de tres grupos con distinto método de enseñanza: nota del examen final controlando la nota del examen inicial."""
    r = RNG(2501)
    g = np.repeat([1, 2, 3], 30)
    pre = np.round(np.clip(r.normal(np.array([55, 61, 58])[g - 1], 10), 20, 100), 0)
    post = np.round(np.clip(10 + .8 * pre + np.array([0, 2, 6])[g - 1] + r.normal(0, 6, 90), 0, 100), 0)
    df = pd.DataFrame({"estudiante": np.arange(1, 91), "grupo": g, "pre": pre, "post": post})
    return df, {"estudiante": ("Número del estudiante", {}), "grupo": ("Método de enseñanza", {"1": "Clase magistral", "2": "Taller", "3": "Proyecto"}),
                "pre": ("Nota del examen inicial (0 a 100)", {}), "post": ("Nota del examen final (0 a 100)", {})}, {}


def manova():
    """150 equipos de trabajo con tres estilos de liderazgo: productividad, satisfacción y ausentismo."""
    r = RNG(2601)
    est = np.repeat([1, 2, 3], 50)
    prod = r.normal(np.array([70, 76, 72])[est - 1], 8)
    sat = r.normal(np.array([3.4, 3.9, 3.1])[est - 1], .55)
    aus = r.normal(np.array([4.2, 3.5, 4.6])[est - 1], 1.1)
    df = pd.DataFrame({"equipo": np.arange(1, 151), "liderazgo": est, "productividad": np.round(prod, 1), "satisfaccion": np.round(sat, 2), "ausentismo": np.round(aus, 2)})
    return df, {"equipo": ("Número del equipo", {}), "liderazgo": ("Estilo de liderazgo", {"1": "Transaccional", "2": "Transformacional", "3": "Laissez-faire"}),
                "productividad": ("Productividad (0 a 100)", {}), "satisfaccion": ("Satisfacción media del equipo (1 a 5)", {}), "ausentismo": ("Ausentismo (% de días)", {})}, {}


def correlaciones():
    """100 estudiantes: horas de estudio a la semana, horas de sueño, uso de redes sociales y nota."""
    r = RNG(2701)
    n = 100
    est = np.clip(r.gamma(3, 3, n), 0, 40).round(1)
    redes = np.clip(r.normal(18, 6, n), 0, None).round(1)
    sueno = np.clip(r.normal(7, .9, n), 4, 10).round(1)
    nota = np.clip(2.2 + .08 * est - .03 * redes + .12 * sueno + r.normal(0, .4, n), 0, 5).round(2)
    df = pd.DataFrame({"estudiante": np.arange(1, n + 1), "horas_estudio": est, "horas_sueno": sueno, "horas_redes": redes, "nota": nota})
    return df, {"estudiante": ("Número del estudiante", {}), "horas_estudio": ("Horas de estudio a la semana", {}), "horas_sueno": ("Horas de sueño por noche", {}),
                "horas_redes": ("Horas en redes sociales a la semana", {}), "nota": ("Nota promedio (0 a 5)", {})}, {}


def parciales():
    """80 empresas: gasto en publicidad y ventas parecen muy relacionados, pero las dos dependen del tamaño de la empresa."""
    r = RNG(2801)
    n = 80
    emp = r.integers(5, 300, n)
    pub = np.round(2 + .09 * emp + r.normal(0, 4, n), 1)
    ventas = np.round(50 + 6 * emp + 1.5 * pub + r.normal(0, 160, n), 0)
    df = pd.DataFrame({"empresa": np.arange(1, n + 1), "publicidad": pub, "ventas": ventas, "empleados": emp})
    return df, {"empresa": ("Número de la empresa", {}), "publicidad": ("Gasto en publicidad (millones de pesos)", {}), "ventas": ("Ventas anuales (millones de pesos)", {}), "empleados": ("Número de empleados", {})}, {}


def ordinal():
    """300 clientes: satisfacción general (insatisfecho, neutral, satisfecho) según minutos de espera y amabilidad del personal."""
    r = RNG(2901)
    n = 300
    esp = np.round(r.gamma(2, 6, n), 1)
    ama = r.integers(1, 6, n)
    lat = -0.09 * esp + 0.7 * ama + r.logistic(size=n)
    sat = np.digitize(lat, [0.9, 2.4]) + 1
    df = pd.DataFrame({"cliente": np.arange(1, n + 1), "satisfaccion": sat, "espera": esp, "amabilidad": ama})
    return df, {"cliente": ("Número del cliente", {}), "satisfaccion": ("Satisfacción general", {"1": "Insatisfecho", "2": "Neutral", "3": "Satisfecho"}),
                "espera": ("Minutos de espera", {}), "amabilidad": ("Amabilidad del personal (1 a 5)", {})}, {}


def multinomial():
    """400 consumidores: medio de pago preferido (efectivo, tarjeta, billetera digital) según edad e ingreso."""
    r = RNG(3001)
    n = 400
    edad = r.integers(18, 70, n)
    ing = np.round(np.exp(r.normal(1.0, .5, n)), 2)
    u_tar = -1.0 + .55 * ing + .00 * edad
    u_bil = 2.2 + .35 * ing - .07 * edad
    u = np.column_stack([np.zeros(n), u_tar, u_bil]) + r.gumbel(size=(n, 3))
    pago = u.argmax(axis=1) + 1
    df = pd.DataFrame({"consumidor": np.arange(1, n + 1), "pago": pago, "edad": edad, "ingreso": ing})
    return df, {"consumidor": ("Número del consumidor", {}), "pago": ("Medio de pago preferido", {"1": "Efectivo", "2": "Tarjeta", "3": "Billetera digital"}),
                "edad": ("Edad (años)", {}), "ingreso": ("Ingreso mensual (millones de pesos)", {})}, {}


def discriminante():
    """150 empresas clasificadas como sanas, en riesgo o en dificultades, con tres razones financieras."""
    r = RNG(3101)
    g = np.repeat([1, 2, 3], 50)
    liq = r.normal(np.array([1.9, 1.3, 0.9])[g - 1], .35)
    endeu = r.normal(np.array([.42, .58, .74])[g - 1], .09)
    rent = r.normal(np.array([.09, .04, -.02])[g - 1], .035)
    df = pd.DataFrame({"empresa": np.arange(1, 151), "estado": g, "liquidez": np.round(liq, 2), "endeudamiento": np.round(endeu, 3), "rentabilidad": np.round(rent, 3)})
    return df, {"empresa": ("Número de la empresa", {}), "estado": ("Estado financiero", {"1": "Sana", "2": "En riesgo", "3": "En dificultades"}),
                "liquidez": ("Razón corriente", {}), "endeudamiento": ("Nivel de endeudamiento (pasivo / activo)", {}), "rentabilidad": ("Rentabilidad del activo (ROA)", {})}, {}


def kmedias():
    """300 clientes de una tienda en línea: compras al año, gasto promedio por compra y meses desde la última compra. Tres segmentos."""
    r = RNG(3201)
    seg = r.choice([0, 1, 2], 300, p=[.45, .35, .20])
    frec = np.round(np.clip(r.normal(np.array([4, 12, 26])[seg], np.array([2, 3, 5])[seg]), 1, None), 0)
    gasto = np.round(np.clip(r.normal(np.array([60, 95, 180])[seg], 20), 10, None), 0)
    rec = np.round(np.clip(r.normal(np.array([9, 3, 1.5])[seg], 2), 0, None), 1)
    df = pd.DataFrame({"cliente": np.arange(1, 301), "compras": frec, "gasto": gasto, "meses": rec})
    return df, {"cliente": ("Número del cliente", {}), "compras": ("Compras al año", {}), "gasto": ("Gasto promedio por compra (miles de pesos)", {}), "meses": ("Meses desde la última compra", {})}, {}


def jerarquico():
    """30 municipios con cuatro indicadores sociales. ¿Qué municipios se parecen?"""
    r = RNG(3301)
    tipo = np.repeat([0, 1, 2], 10)
    pob = r.normal(np.array([14, 38, 64])[tipo], 3.5)
    cob = r.normal(np.array([97, 81, 62])[tipo], 2.5)
    inter = r.normal(np.array([86, 52, 20])[tipo], 5)
    desem = r.normal(np.array([8, 12.5, 17])[tipo], 1.2)
    nombres = [f"Municipio {i:02d}" for i in range(1, 31)]
    orden = r.permutation(30)
    df = pd.DataFrame({"municipio": np.array(nombres), "pobreza": np.round(pob, 1)[orden], "cobertura_salud": np.round(cob, 1)[orden],
                       "internet": np.round(inter, 1)[orden], "desempleo": np.round(desem, 1)[orden]})
    return df, {"municipio": ("Municipio", {}), "pobreza": ("Pobreza multidimensional (%)", {}), "cobertura_salud": ("Cobertura en salud (%)", {}),
                "internet": ("Hogares con internet (%)", {}), "desempleo": ("Tasa de desempleo (%)", {})}, {}


def serie():
    """Ventas mensuales de una cadena de tiendas, enero de 2021 a diciembre de 2025: tendencia creciente y picos en diciembre."""
    r = RNG(3401)
    t = np.arange(60)
    est = np.array([-8, -10, -4, -3, 0, 2, 1, 0, -2, 3, 8, 22])
    v = 300 + 2.6 * t + est[t % 12] * 2 + np.cumsum(r.normal(0, 4, 60)) + r.normal(0, 6, 60)
    meses = pd.period_range("2021-01", periods=60, freq="M").strftime("%Y-%m")
    df = pd.DataFrame({"mes": meses, "ventas": np.round(v, 1)})
    return df, {"mes": ("Mes", {}), "ventas": ("Ventas del mes (millones de pesos)", {})}, {}


def validez_planilla():
    """Planilla de Excel: 12 ítems (uno por fila) y 10 jueces (uno por columna) que califican la claridad de 1 a 5."""
    r = RNG(3501)
    medias = [4.6, 4.4, 4.7, 3.1, 4.5, 4.2, 4.8, 3.6, 4.5, 4.3, 2.8, 4.6]
    filas = []
    enun = ["Mi trabajo me permite aprender cosas nuevas", "Recibo capacitación suficiente", "Tengo claras mis funciones", "Mi trabajo es interesante y bien pagado",
            "Mi jefe me da retroalimentación", "Las metas de mi área son alcanzables", "Sé a quién acudir cuando tengo un problema", "Existe equidad en las cargas",
            "Puedo organizar mi tiempo", "Me informan de los cambios a tiempo", "La sinergia organizacional potencia mi empoderamiento", "Me siento orgulloso de trabajar aquí"]
    for i, m in enumerate(medias):
        fila = {"item": f"I{i + 1:02d} {enun[i]}"}
        for j in range(1, 11):
            fila[f"juez{j:02d}"] = int(np.clip(np.round(r.normal(m, .7)), 1, 5))
        filas.append(fila)
    df = pd.DataFrame(filas)
    clar = {"1": "Nada claro", "2": "Poco claro", "3": "Medianamente claro", "4": "Claro", "5": "Muy claro"}
    meta = {"item": ("Ítem (número y enunciado)", {})}
    meta.update({f"juez{j:02d}": (f"Calificación de claridad del juez {j}", clar) for j in range(1, 11)})
    return df, meta, {}


def sem_moderacion():
    """320 empleados de una cadena de tiendas: la capacitación mejora el desempeño, y lo mejora más cuando el empleado
    tiene autonomía para aplicar lo aprendido (la autonomía modera el efecto)."""
    r = RNG(4001)
    n = 320
    cap = r.normal(size=n)
    aut = 0.30 * cap + np.sqrt(1 - .30 ** 2) * r.normal(size=n)
    des = 0.35 * cap + 0.25 * aut + 0.22 * cap * aut + 0.80 * r.normal(size=n)
    des = (des - des.mean()) / des.std()
    df = pd.DataFrame({"empleado": np.arange(1, n + 1)})
    textos = {"cap1": "La capacitación que recibí fue suficiente", "cap2": "Lo que me enseñaron sirve para mi trabajo", "cap3": "La capacitación fue de buena calidad",
              "aut1": "Decido cómo organizar mis tareas", "aut2": "Puedo resolver problemas sin pedir permiso", "aut3": "Mi jefe confía en mis decisiones",
              "des1": "Cumplo mis metas de ventas", "des2": "Atiendo bien a los clientes", "des3": "Cometo pocos errores en mi trabajo"}
    for pref, lat in (("cap", cap), ("aut", aut), ("des", des)):
        for i, c in enumerate([.85, .8, .78], 1):
            df[f"{pref}{i}"] = _likert(c * lat + np.sqrt(1 - c * c) * r.normal(size=n), 7)
    escala7 = {"1": "Totalmente en desacuerdo", "4": "Ni de acuerdo ni en desacuerdo", "7": "Totalmente de acuerdo"}
    meta = {"empleado": ("Número del empleado", {})}
    meta.update({k: (t, escala7) for k, t in textos.items()})
    return df, meta


def sem_mediacion_pls():
    """300 clientes de una cadena de ferreterías: la calidad del servicio y el precio justo aumentan la satisfacción, y
    la satisfacción aumenta la lealtad. La calidad y el precio no llegan a la lealtad por otro camino (mediación total)."""
    r = RNG(4201)
    n = 300
    cal = r.normal(size=n)
    pre = 0.35 * cal + np.sqrt(1 - .35 ** 2) * r.normal(size=n)
    sat = 0.45 * cal + 0.30 * pre + 0.74 * r.normal(size=n)
    sat = (sat - sat.mean()) / sat.std()
    lea = 0.55 * sat + np.sqrt(1 - .55 ** 2) * r.normal(size=n)
    df = pd.DataFrame({"cliente": np.arange(1, n + 1)})
    textos = {"cal1": "Me atienden con rapidez", "cal2": "El personal sabe asesorarme", "cal3": "Encuentro lo que busco",
              "pre1": "Los precios son justos", "pre2": "Lo que pago corresponde a lo que recibo", "pre3": "Los precios se comparan bien con otras ferreterías",
              "sat1": "Estoy satisfecho con esta ferretería", "sat2": "Comprar aquí fue una buena decisión", "sat3": "La ferretería cumple lo que espero",
              "lea1": "Volveré a comprar aquí", "lea2": "Recomendaría esta ferretería", "lea3": "Es mi primera opción cuando necesito materiales"}
    for pref, lat in (("cal", cal), ("pre", pre), ("sat", sat), ("lea", lea)):
        for i, c in enumerate([.85, .8, .78], 1):
            df[f"{pref}{i}"] = _likert(c * lat + np.sqrt(1 - c * c) * r.normal(size=n), 7)
    escala7 = {"1": "Totalmente en desacuerdo", "4": "Ni de acuerdo ni en desacuerdo", "7": "Totalmente de acuerdo"}
    meta = {"cliente": ("Número del cliente", {})}
    meta.update({k: (t, escala7) for k, t in textos.items()})
    return df, meta


def sem_multigrupo():
    """420 empleados de una empresa con sedes en Colombia y Perú: el apoyo del jefe aumenta el compromiso y los dos la
    intención de permanecer. En Perú el apoyo percibido es más alto, y la pregunta com2 se responde más arriba que en
    Colombia aunque el compromiso sea el mismo (no es invariante: da lugar a la invarianza escalar parcial)."""
    r = RNG(4101)
    n1, n2 = 220, 200
    n = n1 + n2
    pais = np.repeat([1, 2], [n1, n2])
    peru = pais == 2
    apo = r.normal(size=n) + 0.45 * peru
    com = 0.50 * apo + np.sqrt(1 - .50 ** 2) * r.normal(size=n)
    per = 0.40 * com + 0.25 * apo + 0.78 * r.normal(size=n)
    df = pd.DataFrame({"empleado": np.arange(1, n + 1), "pais": pais})
    textos = {"apo1": "Mi jefe me escucha", "apo2": "Mi jefe me ayuda cuando tengo un problema", "apo3": "Mi jefe reconoce mi trabajo",
              "com1": "Me siento parte de esta empresa", "com2": "Estoy orgulloso de trabajar aquí", "com3": "Me importa el futuro de la empresa",
              "per1": "Pienso seguir en la empresa el próximo año", "per2": "No estoy buscando otro trabajo", "per3": "Me veo aquí dentro de tres años"}
    for pref, lat in (("apo", apo), ("com", com), ("per", per)):
        for i, c in enumerate([.85, .8, .78], 1):
            x = c * lat + np.sqrt(1 - c * c) * r.normal(size=n)
            if f"{pref}{i}" == "com2":
                x = x + 0.75 * peru
            df[f"{pref}{i}"] = _likert(x, 7)
    escala7 = {"1": "Totalmente en desacuerdo", "4": "Ni de acuerdo ni en desacuerdo", "7": "Totalmente de acuerdo"}
    meta = {"empleado": ("Número del empleado", {}), "pais": ("País de la sede", {"1": "Colombia", "2": "Perú"})}
    meta.update({k: (t, escala7) for k, t in textos.items()})
    return df, meta
