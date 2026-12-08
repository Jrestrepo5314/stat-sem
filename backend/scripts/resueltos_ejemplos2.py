"""Segunda tanda de ejemplos resueltos (12 a 41). Las cifras de cada interpretación se leen de la salida de la app."""
from __future__ import annotations

import resueltos_datos as D1
import resueltos_datos2 as D
from generar_resueltos import T, a, fila, n, p


def _filas(t):
    return [dict(zip(t.columnas, f)) for f in t.filas]


def _sig(x):
    return x if isinstance(x, str) else n(x, 3)


# ----------------------------------------------------------------------------- 12 frecuencias
def _i_frec(r):
    s = r["principal"]
    est = {f[0].split(" — ")[0]: f for f in T(s, "Estadísticos").filas}
    mp = T(s, "medio_pago")
    ed = T(s, "educacion")
    fr = T(s, "frecuencia")
    ef, bil = fila(mp, "1 Efectivo"), fila(mp, "4 Billetera")
    univ = fila(ed, "4 Universitario")
    q = fila(fr, "2 Quincenal")
    return [
        f"El medio de pago más usado es el efectivo ({ef['Frecuencia']} clientes, {n(ef['Porcentaje'], 1)} %), y la billetera digital es el menos usado ({n(bil['Porcentaje'], 1)} %). "
        "En una variable nominal como esta, lo que se informa es la frecuencia y el porcentaje de cada categoría; la media no tiene sentido.",
        f"En nivel educativo hay {est['educacion'][2]} clientes sin dato (código 9 = «No responde», declarado como valor perdido). Por eso conviene leer el «Porcentaje válido», que los deja por fuera: "
        f"los universitarios son el {n(univ['Porcentaje'], 1)} % del total de encuestados, pero el {n(univ['Porcentaje válido'], 1)} % de quienes respondieron.",
        f"El porcentaje acumulado tiene sentido en variables ordinales: en educación, el {n(fila(ed, '3 Técnico')['Porcentaje acumulado'], 1)} % de quienes respondieron llegó como máximo a técnico o tecnológico. "
        f"En frecuencia de compra, la categoría más común es quincenal ({n(q['Porcentaje'], 1)} %).",
    ]


def _apa_frec(r):
    s = r["principal"]
    mp = T(s, "medio_pago")
    return (f"De los 400 clientes encuestados, el {n(fila(mp, '1 Efectivo')['Porcentaje'], 1)} % pagaba principalmente en efectivo, el {n(fila(mp, '2 Tarjeta débito')['Porcentaje'], 1)} % con tarjeta débito, "
            f"el {n(fila(mp, '3 Tarjeta crédito')['Porcentaje'], 1)} % con tarjeta de crédito y el {n(fila(mp, '4 Billetera')['Porcentaje'], 1)} % con billetera digital.")


# ----------------------------------------------------------------------------- 13 descriptivos
def _i_desc(r):
    f = {x["Variable"].split(" — ")[0]: x for x in _filas(T(r["principal"], "Estadísticos descriptivos"))}
    e, s, ant, h = f["edad"], f["salario"], f["antiguedad"], f["horas_extra"]
    return [
        f"La edad media es {n(e['Media'], 1)} años (desviación típica {n(e['Desv. típica'], 1)}), entre {n(e['Mínimo'], 0)} y {n(e['Máximo'], 0)}. Su asimetría ({n(e['Asimetría'])}) y curtosis ({n(e['Curtosis'])}) están cerca de cero: "
        "la forma se parece a la normal.",
        f"El salario tiene asimetría {n(s['Asimetría'])}: es positiva, hay pocos salarios altos que alargan la cola derecha. Una regla práctica: si la asimetría dividida por su error típico pasa de 2 "
        f"(aquí {n(s['Asimetría'] / s['Error típ. asimetría'], 1)}), la asimetría es clara. Lo mismo ocurre con la antigüedad ({n(ant['Asimetría'] / ant['Error típ. asimetría'], 1)}).",
        f"El error típico de la asimetría ({n(e['Error típ. asimetría'], 3)}) y el de la curtosis ({n(e['Error típ. curtosis'], 3)}) son iguales en las cuatro variables porque solo dependen del número de casos (250).",
        f"Para variables asimétricas como el salario, informe también la mediana (Analizar → Estadísticos descriptivos → Explorar). Las horas extra van de {n(h['Mínimo'], 0)} a {n(h['Máximo'], 0)} con una media de {n(h['Media'])}.",
    ]


def _apa_desc(r):
    f = {x["Variable"].split(" — ")[0]: x for x in _filas(T(r["principal"], "Estadísticos descriptivos"))}
    e, s = f["edad"], f["salario"]
    return (f"Los 250 empleados tenían en promedio {n(e['Media'], 1)} años (DE = {n(e['Desv. típica'], 1)}) y un salario mensual medio de {n(s['Media'])} millones de pesos (DE = {n(s['Desv. típica'])}); "
            f"la distribución del salario fue asimétrica positiva (asimetría = {n(s['Asimetría'])}).")


# ----------------------------------------------------------------------------- 14 t una muestra
def _i_t1(r):
    s = r["principal"]
    e = T(s, "Estadísticos para una muestra").filas[0]
    pr = T(s, "Prueba para una muestra").filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    return [
        f"El tiempo medio de entrega de la muestra es {n(e[2])} horas, {n(pr[4])} horas más que la meta de 48. La pregunta es si esa diferencia puede deberse al azar del muestreo.",
        f"La prueba t para una muestra da t({pr[2]}) = {n(pr[1])}, Sig. = {_sig(pr[3])}: la diferencia es significativa. El intervalo de confianza de la diferencia va de {n(pr[5])} a {n(pr[6])} horas; como no incluye el cero, "
        "la empresa no está cumpliendo su meta: en promedio tarda entre una hora y media y seis horas más de lo prometido.",
        f"La d de Cohen es {n(ef[1])}, un efecto {ef[3].lower()}. La prueba es bilateral: si la pregunta fuera solo «¿tarda más de 48 horas?», la Sig. unilateral sería la mitad.",
    ]


def _apa_t1(r):
    s = r["principal"]
    e = T(s, "Estadísticos para una muestra").filas[0]
    pr = T(s, "Prueba para una muestra").filas[0]
    ef = T(s, "Tamaño del efecto").filas[0]
    return (f"El tiempo de entrega (M = {n(e[2])} horas, DE = {n(e[3])}) superó la meta de 48 horas, t({pr[2]}) = {n(pr[1])}, {p(pr[3])}, d = {a(ef[1])}, IC 95 % de la diferencia [{n(pr[5])}, {n(pr[6])}].")


# ----------------------------------------------------------------------------- 15 proporción
def _i_prop(r):
    s = r["principal"]
    o = T(s, "Proporción observada").filas[0]
    c = _filas(T(s, "Contraste"))
    ic = _filas(T(s, "Intervalo de confianza"))
    return [
        f"De 500 piezas, {o[2]} salieron defectuosas: {n(o[5], 1)} %. Es más que el 5 % que permite el contrato, pero la pregunta estadística es si esa diferencia es más grande de lo que daría el azar con 500 piezas.",
        f"La prueba binomial exacta da Sig. = {_sig(c[1]['Sig. (bilateral)'])} (la aproximación normal, {_sig(c[0]['Sig. (bilateral)'])}). Como es mayor que 0.05, NO hay evidencia de que la tasa real de defectos supere el 5 %.",
        f"El intervalo de Wilson va de {n(100 * ic[1]['Inferior'], 1)} % a {n(100 * ic[1]['Superior'], 1)} % e incluye el 5 %. Esto no prueba que el proveedor cumpla: solo dice que con esta muestra no se puede afirmar que incumple. "
        "Un resultado no significativo es un resultado válido y se informa igual.",
    ]


def _apa_prop(r):
    s = r["principal"]
    o = T(s, "Proporción observada").filas[0]
    c = _filas(T(s, "Contraste"))
    ic = _filas(T(s, "Intervalo de confianza"))
    return (f"La proporción de piezas defectuosas ({o[2]} de 500; {n(o[5], 1)} %, IC 95 % de Wilson [{n(100 * ic[1]['Inferior'], 1)} %, {n(100 * ic[1]['Superior'], 1)} %]) no difirió significativamente "
            f"del 5 % pactado (prueba binomial exacta, {p(c[1]['Sig. (bilateral)'])}).")


# ----------------------------------------------------------------------------- 16 chi bondad
def _i_bondad(r):
    s = r["principal"]
    t = _filas(T(s, "marca"))
    c = T(s, "Estadísticos de contraste").filas[0]
    return [
        f"Si las cuatro marcas fueran igual de preferidas, cada una tendría 60 de los 240 consumidores (N esperado). La marca A tiene {t[0]['N observado']} y la D, {t[3]['N observado']}.",
        f"El chi-cuadrado de bondad de ajuste es χ²({c[1]}) = {n(c[0])}, Sig. {_sig(c[2])}: las preferencias no se reparten por igual.",
        f"Los residuales dicen dónde está la diferencia: la marca A tiene {n(t[0]['Residual'], 0)} consumidores más de lo esperado y la D, {n(abs(t[3]['Residual']), 0)} menos. B y C están cerca de lo esperado.",
    ]


def _apa_bondad(r):
    s = r["principal"]
    t = _filas(T(s, "marca"))
    c = T(s, "Estadísticos de contraste").filas[0]
    return (f"Las preferencias por las cuatro marcas no fueron uniformes, χ²({c[1]}, N = 240) = {n(c[0])}, {p(c[2])}; la marca A fue la más elegida ({t[0]['N observado']} consumidores) y la D la menos ({t[3]['N observado']}).")


# ----------------------------------------------------------------------------- 17 normalidad
def _i_ks(r):
    f = {x["Variable"].split(" — ")[0]: x for x in _filas(T(r["principal"], "Prueba de normalidad"))}
    pu, ti = f["puntaje"], f["tiempo"]
    return [
        f"Puntaje: D de Kolmogorov-Smirnov = {n(pu['D de Kolmogorov-Smirnov'], 3)}, Sig. (Lilliefors) = {_sig(pu['Sig. (Lilliefors)'])}, y Shapiro-Wilk Sig. = {_sig(pu['Sig. de Shapiro-Wilk'])}. "
        "Las dos son mayores que 0.05: no se rechaza la normalidad. Se pueden usar pruebas paramétricas (t, ANOVA) con esta variable.",
        f"Tiempo: Lilliefors Sig. = {_sig(ti['Sig. (Lilliefors)'])} y Shapiro-Wilk Sig. = {_sig(ti['Sig. de Shapiro-Wilk'])}. Se rechaza la normalidad: el tiempo tiene una cola larga a la derecha "
        "(pocos estudiantes tardan mucho más que los demás).",
        "¿Por qué Lilliefors? Porque la media y la desviación se calculan con la misma muestra; el Kolmogorov-Smirnov clásico supone que se conocen de antemano y es demasiado permisivo. "
        "Con muestras grandes, cualquier desviación pequeña sale significativa: mire también el histograma y el Q-Q (Analizar → Estadísticos descriptivos → Gráficos).",
    ]


def _apa_ks(r):
    f = {x["Variable"].split(" — ")[0]: x for x in _filas(T(r["principal"], "Prueba de normalidad"))}
    pu, ti = f["puntaje"], f["tiempo"]
    return (f"El puntaje de la prueba se ajustó a una distribución normal (Kolmogorov-Smirnov con corrección de Lilliefors, D = {a(pu['D de Kolmogorov-Smirnov'], 3)}, {p(pu['Sig. (Lilliefors)'])}), "
            f"pero el tiempo para terminarla no (D = {a(ti['D de Kolmogorov-Smirnov'], 3)}, {p(ti['Sig. (Lilliefors)'])}).")


# ----------------------------------------------------------------------------- 18 Mann-Whitney
def _i_mw(r):
    s = r["principal"]
    rg = T(s, "Rangos").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    return [
        "La satisfacción se midió con una escala de 1 a 5: es ordinal, no tiene sentido hablar de distancias iguales entre categorías. Por eso se usa la U de Mann-Whitney, que compara rangos, y no la t.",
        f"Quienes trabajan en casa tienen un rango promedio de {n(rg[0][3])} y quienes van a la oficina, {n(rg[1][3])}. Las dos medianas son {n(rg[0][5], 0)}.",
        f"U = {n(c[2], 0)}, Z = {n(c[3])}, Sig. = {_sig(c[4])}. Como es mayor que 0.05, no hay evidencia de que la satisfacción difiera según la modalidad. La correlación biserial de rangos ({n(c[5])}) indica un efecto pequeño.",
        "Ojo con la conclusión: «no significativo» no quiere decir «son iguales». Con 120 personas, una diferencia pequeña puede no detectarse; con una muestra mayor podría salir significativa.",
    ]


def _apa_mw(r):
    s = r["principal"]
    rg = T(s, "Rangos").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    return (f"La satisfacción con el trabajo no difirió significativamente entre quienes trabajan en casa (rango promedio = {n(rg[0][3])}) y quienes trabajan en la oficina (rango promedio = {n(rg[1][3])}), "
            f"U = {n(c[2], 0)}, Z = {n(c[3])}, {p(c[4])}, r biserial = {a(c[5])}.")


# ----------------------------------------------------------------------------- 19 Kruskal-Wallis
def _i_kw(r):
    s = r["principal"]
    rg = T(s, "Rangos").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    return [
        "Los tiempos de espera son muy asimétricos (muchos clientes esperan poco y unos pocos esperan mucho). Con tres grupos y esta forma, la prueba adecuada es Kruskal-Wallis, la alternativa no paramétrica al ANOVA.",
        "Medianas de espera: " + "; ".join(f"{f[0][2:]} {n(f[3], 1)} minutos (rango promedio {n(f[2], 1)})" for f in rg[:-1]) + ".",
        f"H = {n(c[0])} con {c[1]} grados de libertad, Sig. = {_sig(c[2])}: al menos una sucursal difiere. Épsilon cuadrado = {n(c[3], 3)}, un efecto pequeño a moderado.",
        "Kruskal-Wallis no dice cuál sucursal es distinta. Por las medianas, la del Norte parece la de más espera; para confirmarlo, compare las sucursales de a dos con Mann-Whitney y corrija la significación por Bonferroni (multiplique cada Sig. por 3).",
    ]


def _apa_kw(r):
    c = T(r["principal"], "Estadísticos de contraste").filas[0]
    rg = T(r["principal"], "Rangos").filas
    return (f"El tiempo de espera difirió entre sucursales, H({c[1]}) = {n(c[0])}, {p(c[2])}, ε² = {a(c[3], 3)}; la sucursal Norte tuvo la mediana más alta ({n(rg[1][3], 1)} minutos).")


# ----------------------------------------------------------------------------- 20 Friedman
def _i_fr(r):
    s = r["principal"]
    rg = T(s, "Rangos").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    return [
        "Cada consumidor calificó los tres diseños: son mediciones relacionadas. Con calificaciones de 1 a 10 (ordinales) y tres mediciones, la prueba es Friedman, que ordena los tres diseños dentro de cada consumidor.",
        "Rangos promedio: " + "; ".join(f"diseño {f[0].split(' — ')[0][-1].upper()} {n(f[1], 2)}" for f in rg) + ". Un rango de 3 sería «siempre el preferido» y uno de 1, «siempre el último».",
        f"χ²({c[2]}) = {n(c[1])}, Sig. = {_sig(c[3])}: los diseños no se prefieren por igual. La W de Kendall ({n(c[4])}) indica un acuerdo pequeño a moderado entre consumidores.",
        "El diseño B es el preferido. Para saber si B supera a C de forma significativa, compárelos de a dos con Wilcoxon (corrigiendo por Bonferroni).",
    ]


def _apa_fr(r):
    c = T(r["principal"], "Estadísticos de contraste").filas[0]
    rg = T(r["principal"], "Rangos").filas
    return (f"Las calificaciones de los tres diseños difirieron, χ²({c[2]}, N = 30) = {n(c[1])}, {p(c[3])}, W de Kendall = {a(c[4])}; el diseño B obtuvo el rango promedio más alto ({n(rg[1][1])}).")


# ----------------------------------------------------------------------------- 21 McNemar
def _i_mc(r):
    s = r["principal"]
    tb = T(s, "compra_antes").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    antes = tb[1][1] + tb[1][2]
    despues = tb[0][2] + tb[1][2]
    return [
        f"Antes del anuncio, {antes} de 200 personas ({n(100 * antes / 200, 1)} %) decían que comprarían; después, {despues} ({n(100 * despues / 200, 1)} %). Son las mismas personas, así que no sirve un chi-cuadrado de independencia: se usa McNemar.",
        f"McNemar solo mira a quienes cambiaron de opinión: {tb[0][2]} pasaron de No a Sí y {tb[1][1]} de Sí a No ({c[1]} en total). Si el anuncio no tuviera efecto, esos cambios se repartirían por igual.",
        f"χ² con corrección de continuidad = {n(c[2])}, Sig. {_sig(c[3])} (la exacta binomial, {_sig(c[4])}): el cambio hacia el Sí es significativo. Los {tb[0][1]} que siguieron en No y los {tb[1][2]} que siguieron en Sí no entran en el cálculo.",
    ]


def _apa_mc(r):
    s = r["principal"]
    tb = T(s, "compra_antes").filas
    c = T(s, "Estadísticos de contraste").filas[0]
    return (f"La intención de compra aumentó después de ver el anuncio: {tb[0][2]} personas pasaron de no comprar a comprar y {tb[1][1]} hicieron el cambio contrario, "
            f"prueba de McNemar χ²(1, N = 200) = {n(c[2])}, {p(c[3])}.")


# ----------------------------------------------------------------------------- 22 medias por grupo
def _i_med(r):
    s = r["principal"]
    v = T(s, "Informe · ventas").filas
    av = T(s, "Medidas de asociación · ventas").filas[0]
    ac = T(s, "Medidas de asociación · clientes").filas[0]
    mayor = max(v[:-1], key=lambda f: f[2])
    menor = min(v[:-1], key=lambda f: f[2])
    return [
        f"El procedimiento «Medias» resume varias variables por grupo en una tabla. La región con más ventas medias es {mayor[0][2:]} ({n(mayor[2], 1)} millones) y la de menos, {menor[0][2:]} ({n(menor[2], 1)}).",
        f"La tabla de medidas de asociación trae el ANOVA de un factor: para ventas, F = {n(av[0])}, Sig. {_sig(av[1])}, y eta cuadrado = {n(av[3], 3)}: la región explica cerca del {n(100 * av[3], 0)} % de la variación de las ventas.",
        f"Para clientes nuevos, F = {n(ac[0])}, Sig. {_sig(ac[1])}, eta cuadrado = {n(ac[3], 3)}. Para saber qué regiones difieren entre sí, use el ANOVA de un factor con Tukey.",
    ]


def _apa_med(r):
    av = T(r["principal"], "Medidas de asociación · ventas").filas[0]
    return f"Las ventas del trimestre difirieron entre regiones, F(3, 196) = {n(av[0])}, {p(av[1])}, η² = {a(av[3])}."


# ----------------------------------------------------------------------------- 23 ANOVA dos factores
def _i_a2(r):
    s = r["principal"]
    d = T(s, "Estadísticos descriptivos").filas
    ef = {f[0].split(" — ")[0]: f for f in T(s, "Pruebas de los efectos").filas}
    i = ef["metodo × jornada"]
    return [
        "Medias por combinación: " + "; ".join(f"{x[0][2:]} en jornada {x[1][2:].lower()} {n(x[3])}" for x in d) + ".",
        f"Lo primero es la interacción: F(1, 156) = {n(i[4])}, Sig. {_sig(i[5])}. Es significativa: el efecto del método depende de la jornada. Con el método tradicional las dos jornadas tienen casi la misma nota; "
        "con aula invertida, la jornada nocturna obtiene la nota más alta de todas.",
        f"Cuando la interacción es significativa, los efectos principales (método: F = {n(ef['metodo'][4])}; jornada: F = {n(ef['jornada'][4])}) no se interpretan solos: decir «el aula invertida mejora la nota» "
        "es cierto en promedio, pero esconde que la mejora se concentra en la jornada nocturna.",
        f"La eta cuadrado parcial de la interacción es {n(i[6], 3)}. Los supuestos se cumplen: Levene Sig. = {n(T(s, 'Prueba de homogeneidad').filas[0][3], 3)} y los residuos son normales (Shapiro-Wilk Sig. = {n(T(s, 'Normalidad de los residuos').filas[0][3], 3)}).",
    ]


def _apa_a2(r):
    s = r["principal"]
    ef = {f[0].split(" — ")[0]: f for f in T(s, "Pruebas de los efectos").filas}
    i, m = ef["metodo × jornada"], ef["metodo"]
    return (f"Un ANOVA factorial 2 × 2 mostró un efecto del método de enseñanza, F(1, 156) = {n(m[4])}, {p(m[5])}, η²p = {a(m[6])}, que dependió de la jornada (interacción método × jornada, "
            f"F(1, 156) = {n(i[4])}, {p(i[5])}, η²p = {a(i[6])}): la ventaja del aula invertida se concentró en la jornada nocturna.")


# ----------------------------------------------------------------------------- 24 medidas repetidas
def _i_mr(r):
    s = r["principal"]
    d = T(s, "Estadísticos descriptivos").filas
    mau = T(s, "Prueba de esfericidad").filas[0]
    ef = T(s, "Pruebas de efectos intra-sujetos").filas[0]
    bp = _filas(T(s, "Comparaciones por pares"))
    return [
        f"El estrés medio baja de {n(d[0][2])} al inicio a {n(d[1][2])} a la mitad y a {n(d[2][2])} al final. Son los mismos 45 empleados medidos tres veces: se usa el ANOVA de medidas repetidas.",
        f"La prueba de Mauchly (Sig. = {n(mau[3], 3)}) no rechaza la esfericidad, así que se lee la fila «Esfericidad asumida». Si Mauchly diera menos de 0.05, se leería la de Greenhouse-Geisser.",
        f"F(2, 88) = {n(ef[4])}, Sig. {_sig(ef[5])}, eta cuadrado parcial = {n(ef[6], 3)}: el estrés cambia a lo largo del programa.",
        f"Bonferroni: del inicio a la mitad baja {n(bp[0]['Diferencia de medias (I-J)'])} puntos (Sig. = {_sig(bp[0]['Sig.'])}); del inicio al final, {n(bp[1]['Diferencia de medias (I-J)'])} (Sig. {_sig(bp[1]['Sig.'])}); "
        f"de la mitad al final, {n(bp[2]['Diferencia de medias (I-J)'])}, que no es significativo (Sig. = {_sig(bp[2]['Sig.'])}). La mayor parte de la mejora ocurre en la primera mitad.",
    ]


def _apa_mr(r):
    ef = T(r["principal"], "Pruebas de efectos intra-sujetos").filas[0]
    return (f"El nivel de estrés cambió a lo largo del programa, F(2, 88) = {n(ef[4])}, {p(ef[5])}, η²p = {a(ef[6])}. Las comparaciones con corrección de Bonferroni mostraron una reducción del inicio a la mitad "
            "y del inicio al final, pero no de la mitad al final.")


# ----------------------------------------------------------------------------- 25 ANCOVA
def _i_ancova(r):
    s = r["principal"]
    d = T(s, "Estadísticos descriptivos").filas
    hp = T(s, "Homogeneidad de las pendientes").filas[0]
    ef = T(s, "Pruebas de los efectos").filas
    aj = T(s, "Medias marginales").filas
    return [
        f"Sin controlar nada, las medias del examen final son {n(d[0][2], 1)} (magistral), {n(d[1][2], 1)} (taller) y {n(d[2][2], 1)} (proyecto). Pero los grupos no empezaron igual: "
        "el examen inicial muestra que el grupo de taller ya llegaba con mejor nivel. El ANCOVA compara los grupos como si todos hubieran empezado con la misma nota inicial.",
        f"Supuesto clave: las pendientes deben ser paralelas (la nota inicial pesa igual en los tres grupos). La prueba de homogeneidad de pendientes da Sig. = {n(hp[3], 3)}: se cumple.",
        f"La nota inicial es una covariable muy fuerte (F = {n(ef[1][4])}, eta cuadrado parcial = {n(ef[1][6], 3)}). Con ella controlada, el método sigue siendo significativo: F(2, 86) = {n(ef[0][4])}, Sig. = {_sig(ef[0][5])}, "
        f"eta cuadrado parcial = {n(ef[0][6], 3)}.",
        f"Medias ajustadas: magistral {n(aj[0][1], 1)}, taller {n(aj[1][1], 1)} y proyecto {n(aj[2][1], 1)}. La ventaja del taller casi desaparece al ajustar (venía de su mejor punto de partida), "
        "mientras que la del aprendizaje por proyectos se mantiene.",
    ]


def _apa_ancova(r):
    s = r["principal"]
    ef = T(s, "Pruebas de los efectos").filas
    aj = T(s, "Medias marginales").filas
    return (f"Controlando la nota del examen inicial, el método de enseñanza afectó la nota final, F(2, 86) = {n(ef[0][4])}, {p(ef[0][5])}, η²p = {a(ef[0][6])}; "
            f"las medias ajustadas fueron {n(aj[0][1], 1)} (clase magistral), {n(aj[1][1], 1)} (taller) y {n(aj[2][1], 1)} (proyecto).")


# ----------------------------------------------------------------------------- 26 MANOVA
def _i_manova(r):
    s = r["principal"]
    mv = {f[0]: f for f in T(s, "Contrastes multivariados").filas}
    un = _filas(T(s, "Pruebas univariadas"))
    w, pi = mv["Lambda de Wilks"], mv["Traza de Pillai"]
    return [
        "Hay tres variables dependientes relacionadas entre sí (productividad, satisfacción y ausentismo). Hacer tres ANOVA por separado infla el error; el MANOVA las prueba juntas primero.",
        f"Contraste multivariado: lambda de Wilks = {n(w[1], 3)}, F({n(w[3], 0)}, {n(w[4], 0)}) = {n(w[2])}, Sig. {_sig(w[5])}; la traza de Pillai, más robusta, lleva a lo mismo (Sig. {_sig(pi[5])}). "
        "Los estilos de liderazgo difieren en el conjunto de los tres indicadores.",
        "Como el contraste multivariado es significativo, se leen las pruebas univariadas con Bonferroni: " + "; ".join(
            f"{u['Variable dependiente'].split(' — ')[0]} F = {n(u['F'])}, Sig. corregida {_sig(u['Sig. con Bonferroni'])}, eta² = {n(u['Eta cuadrado'], 3)}" for u in un) + ".",
        "El liderazgo transformacional tiene la productividad y la satisfacción más altas y el ausentismo más bajo. La diferencia más grande está en la satisfacción del equipo.",
    ]


def _apa_manova(r):
    w = {f[0]: f for f in T(r["principal"], "Contrastes multivariados").filas}["Lambda de Wilks"]
    return (f"Un MANOVA mostró diferencias entre los estilos de liderazgo en el conjunto de productividad, satisfacción y ausentismo, Λ de Wilks = {a(w[1], 3)}, F({n(w[3], 0)}, {n(w[4], 0)}) = {n(w[2])}, {p(w[5])}. "
            "Las pruebas univariadas con corrección de Bonferroni fueron significativas para las tres variables; el liderazgo transformacional obtuvo los mejores valores.")


# ----------------------------------------------------------------------------- 27 correlaciones
def _corr(t, a_, b_):
    filas = t.filas
    nombres = [c.split(" — ")[0] for c in t.columnas[2:]]
    i = next(k for k, f in enumerate(filas) if f[0].split(" — ")[0] == a_)
    j = nombres.index(b_)
    return filas[i][2 + j], filas[i + 1][2 + j]


def _i_corr(r):
    t = T(r["principal"], "Correlaciones")
    re_, ps = _corr(t, "horas_estudio", "nota")
    rr, pr = _corr(t, "horas_redes", "nota")
    rs, pss = _corr(t, "horas_sueno", "nota")
    re2, pe2 = _corr(t, "horas_estudio", "horas_redes")
    return [
        f"Horas de estudio y nota: r = {n(re_, 3)}, Sig. {_sig(ps)}. Es una correlación positiva y fuerte: quienes estudian más tienden a tener mejor nota.",
        f"Horas en redes sociales y nota: r = {n(rr, 3)}, Sig. = {_sig(pr)}, negativa y débil. Horas de sueño y nota: r = {n(rs, 3)}, Sig. = {_sig(pss)}, positiva y débil.",
        f"Estudio y redes no se relacionan (r = {n(re2, 3)}, Sig. = {_sig(pe2)}): el tiempo en redes no parece quitarle tiempo al estudio en esta muestra.",
        "Guía para la magnitud: 0.10 débil, 0.30 moderada, 0.50 fuerte. Recuerde que correlación no es causalidad, y que Pearson mide relaciones lineales: si sospecha una curva o datos ordinales, use Spearman (en el mismo cuadro).",
    ]


def _apa_corr(r):
    t = T(r["principal"], "Correlaciones")
    re_, ps = _corr(t, "horas_estudio", "nota")
    rr, pr = _corr(t, "horas_redes", "nota")
    rs, pss = _corr(t, "horas_sueno", "nota")
    return (f"La nota se correlacionó positivamente con las horas de estudio, r(98) = {a(re_)}, {p(ps)}, y con las horas de sueño, r(98) = {a(rs)}, {p(pss)}, "
            f"y negativamente con las horas en redes sociales, r(98) = {a(rr)}, {p(pr)}.")


# ----------------------------------------------------------------------------- 28 parciales
def _i_parc(r):
    t0 = T(r["cero"], "Correlaciones")
    r_pv, _ = _corr(t0, "publicidad", "ventas")
    r_pe, _ = _corr(t0, "publicidad", "empleados")
    r_ve, _ = _corr(t0, "ventas", "empleados")
    tp = T(r["principal"], "Correlaciones parciales").filas
    return [
        f"A primera vista, la publicidad y las ventas están muy relacionadas (r = {n(r_pv, 3)}). Pero las dos crecen con el tamaño de la empresa: publicidad y empleados r = {n(r_pe, 3)}; ventas y empleados r = {n(r_ve, 3)}.",
        f"La correlación parcial quita el efecto del tamaño: controlando el número de empleados, la correlación entre publicidad y ventas cae a {n(tp[0][3], 3)} (Sig. = {_sig(tp[1][3])}). Prácticamente desaparece.",
        "Conclusión: la relación entre publicidad y ventas era en gran parte espuria; las empresas grandes gastan más en publicidad y también venden más. Antes de afirmar que una variable se asocia con otra, "
        "piense qué tercera variable puede estar moviendo a las dos.",
    ]


def _apa_parc(r):
    t0 = T(r["cero"], "Correlaciones")
    r_pv, p_pv = _corr(t0, "publicidad", "ventas")
    tp = T(r["principal"], "Correlaciones parciales").filas
    return (f"La correlación entre el gasto en publicidad y las ventas (r = {a(r_pv)}, {p(p_pv)}) desapareció al controlar el tamaño de la empresa, r parcial(77) = {a(tp[0][3])}, {p(tp[1][3])}.")


# ----------------------------------------------------------------------------- 29 ordinal
def _i_ord(r):
    s = r["principal"]
    aj = T(s, "Información sobre el ajuste").filas[1]
    ps = T(s, "Pseudo R cuadrado").filas[0]
    est = {f[0].split(" — ")[0]: f for f in T(s, "Estimaciones de los parámetros").filas}
    e, am = est["espera"], est["amabilidad"]
    return [
        "La satisfacción tiene tres categorías ordenadas (insatisfecho < neutral < satisfecho). No es una variable continua, y tampoco basta una logística binaria porque se perdería el orden: se usa la regresión ordinal.",
        f"El modelo mejora al que solo tiene los umbrales: χ²({aj[3]}) = {n(aj[2])}, Sig. {_sig(aj[4])}. Pseudo R² de Nagelkerke = {n(ps[1], 3)}.",
        f"Cada minuto adicional de espera multiplica por {n(e[6], 3)} la razón de probabilidades de estar en una categoría más alta de satisfacción, es decir, la reduce un {n(100 * (1 - e[6]), 1)} % por minuto. "
        f"Cada punto más de amabilidad la multiplica por {n(am[6])} (un {n(100 * (am[6] - 1), 0)} % más). Las dos son significativas (Sig. {_sig(e[5])}).",
        "Los umbrales son los puntos de corte entre categorías en la escala latente; no se interpretan solos. El supuesto del modelo es que el efecto de cada variable es el mismo en los dos cortes (odds proporcionales).",
    ]


def _apa_ord(r):
    s = r["principal"]
    aj = T(s, "Información sobre el ajuste").filas[1]
    est = {f[0].split(" — ")[0]: f for f in T(s, "Estimaciones de los parámetros").filas}
    e, am = est["espera"], est["amabilidad"]
    return (f"Una regresión logística ordinal mostró que la satisfacción disminuyó con el tiempo de espera (OR = {n(e[6], 3)}, IC 95 % [{n(e[7], 3)}, {n(e[8], 3)}], {p(e[5])}) y aumentó con la amabilidad del personal "
            f"(OR = {n(am[6])}, IC 95 % [{n(am[7])}, {n(am[8])}], {p(am[5])}); χ²({aj[3]}) = {n(aj[2])}, {p(aj[4])}.")


# ----------------------------------------------------------------------------- 30 multinomial
def _i_mn(r):
    s = r["principal"]
    aj = T(s, "Información sobre el ajuste").filas[0]
    est = _filas(T(s, "Estimaciones de los parámetros"))
    g = lambda cat, var: next(x for x in est if x["Categoría (frente a la de referencia)"].startswith(cat) and x["Variable"].startswith(var))  # noqa: E731
    te, ti = g("2", "edad"), g("2", "ingreso")
    be, bi = g("3", "edad"), g("3", "ingreso")
    cl = T(s, "Clasificación").filas
    return [
        "El medio de pago tiene tres categorías sin orden (efectivo, tarjeta, billetera digital): se usa la regresión multinomial. Cada categoría se compara con la de referencia, que es la primera: efectivo.",
        f"El modelo es significativo: χ²({aj[2]}) = {n(aj[1])}, Sig. {_sig(aj[3])}; R² de Nagelkerke = {n(aj[5], 3)}.",
        f"Tarjeta frente a efectivo: el ingreso pesa (Exp(B) = {n(ti['Exp(B)'], 3)}: cada millón más de ingreso multiplica por {n(ti['Exp(B)'])} la razón de preferir tarjeta) y la edad no (Sig. = {_sig(te['Sig.'])}).",
        f"Billetera digital frente a efectivo: la edad pesa mucho (Exp(B) = {n(be['Exp(B)'], 3)}: cada año más reduce la razón un {n(100 * (1 - be['Exp(B)']), 0)} %) y el ingreso también (Exp(B) = {n(bi['Exp(B)'], 3)}). "
        "En palabras: los jóvenes prefieren la billetera digital y los de mayor ingreso, la tarjeta.",
        f"El modelo acierta el {n(cl[3][4], 1)} % de los casos, pero casi no reconoce a quienes prefieren efectivo ({n(cl[0][4], 1)} %). Con categorías desiguales, mire el acierto de cada una.",
    ]


def _apa_mn(r):
    s = r["principal"]
    aj = T(s, "Información sobre el ajuste").filas[0]
    est = _filas(T(s, "Estimaciones de los parámetros"))
    g = lambda cat, var: next(x for x in est if x["Categoría (frente a la de referencia)"].startswith(cat) and x["Variable"].startswith(var))  # noqa: E731
    return (f"Una regresión logística multinomial (categoría de referencia: efectivo) fue significativa, χ²({aj[2]}) = {n(aj[1])}, {p(aj[3])}. El ingreso aumentó la preferencia por la tarjeta "
            f"(OR = {n(g('2', 'ingreso')['Exp(B)'])}, {p(g('2', 'ingreso')['Sig.'])}), y la edad redujo la preferencia por la billetera digital (OR = {n(g('3', 'edad')['Exp(B)'], 3)}, {p(g('3', 'edad')['Sig.'])}).")


# ----------------------------------------------------------------------------- 31 discriminante
def _i_disc(r):
    s = r["principal"]
    av = T(s, "Autovalores").filas
    wl = T(s, "Lambda de Wilks").filas
    co = {f[0].split(" — ")[0]: f for f in T(s, "Coeficientes estandarizados").filas}
    cl = T(s, "Resultados de la clasificación").filas
    return [
        f"Con tres grupos, el análisis discriminante calcula hasta dos funciones. La primera concentra el {n(av[0][2], 1)} % de la capacidad de separar los grupos (correlación canónica {n(av[0][4], 3)}); "
        f"la segunda aporta muy poco ({n(av[1][2], 1)} %).",
        f"Lambda de Wilks para las dos funciones juntas = {n(wl[0][1], 3)}, Sig. {_sig(wl[0][4])}: las razones financieras separan los grupos.",
        f"En la primera función, liquidez ({n(co['liquidez'][1])}) y rentabilidad ({n(co['rentabilidad'][1])}) pesan con signo positivo y endeudamiento ({n(co['endeudamiento'][1])}) con signo negativo. "
        "Los centroides muestran que las empresas sanas quedan en el extremo positivo y las que están en dificultades, en el negativo: la función es un «índice de salud financiera».",
        f"La función clasifica bien el {n(cl[3][4], 1)} % de las empresas: el 100 % de las sanas, el {n(cl[1][4], 1)} % de las que están en riesgo y el {n(cl[2][4], 1)} % de las que están en dificultades. "
        "Los errores se concentran entre grupos vecinos, como era de esperar.",
    ]


def _apa_disc(r):
    s = r["principal"]
    av = T(s, "Autovalores").filas
    wl = T(s, "Lambda de Wilks").filas
    cl = T(s, "Resultados de la clasificación").filas
    return (f"El análisis discriminante con la liquidez, el endeudamiento y la rentabilidad distinguió los tres estados financieros (Λ de Wilks = {a(wl[0][1], 3)}, χ²({wl[0][3]}) = {n(wl[0][2])}, {p(wl[0][4])}); "
            f"la primera función explicó el {n(av[0][2], 1)} % de la varianza discriminante y la clasificación fue correcta en el {n(cl[3][4], 1)} % de las empresas.")


# ----------------------------------------------------------------------------- 32 K-medias
def _i_km(r):
    s = r["principal"]
    nc = T(s, "Número de casos").filas
    ce = {f[0].split(" — ")[0]: f for f in T(s, "Centros").filas}
    an = _filas(T(s, "ANOVA"))
    return [
        f"La app formó tres conglomerados de {nc[0][1]}, {nc[1][1]} y {nc[2][1]} clientes. Como las tres variables están en escalas distintas, se tipificaron antes de agrupar (opción marcada por defecto).",
        f"Perfiles (centros): el conglomerado 1 compra {n(ce['compras'][1], 1)} veces al año, gasta {n(ce['gasto'][1], 0)} mil pesos por compra y lleva {n(ce['meses'][1], 1)} meses sin comprar: clientes ocasionales o en riesgo de perderse. "
        f"El 2 compra {n(ce['compras'][2], 1)} veces y gasta {n(ce['gasto'][2], 0)} mil: clientes regulares. El 3 compra {n(ce['compras'][3], 1)} veces, gasta {n(ce['gasto'][3], 0)} mil y compró hace {n(ce['meses'][3], 1)} meses: los clientes más valiosos.",
        "La tabla ANOVA muestra que las tres variables separan bien los grupos (eta cuadrado entre " + f"{n(min(x['Eta cuadrado'] for x in an), 2)} y {n(max(x['Eta cuadrado'] for x in an), 2)}). "
        "Esa F no es una prueba de hipótesis válida (los grupos se armaron para maximizarla); sirve para ver qué variable pesa más.",
        "Con «Guardar como» la app escribió el segmento de cada cliente en la variable segmento: ya puede cruzarlo con otras variables o usarlo para una campaña. El método del codo (gráfico en la app) ayuda a decidir el número de grupos.",
    ]


def _apa_km(r):
    nc = T(r["principal"], "Número de casos").filas
    return (f"Un análisis de conglomerados de K-medias con las variables tipificadas identificó tres segmentos: clientes ocasionales (n = {nc[0][1]}), regulares (n = {nc[1][1]}) y de alto valor (n = {nc[2][1]}), "
            "que difirieron en frecuencia de compra, gasto promedio y tiempo desde la última compra.")


# ----------------------------------------------------------------------------- 33 jerárquico
def _i_jer(r):
    s = r["principal"]
    h = T(s, "Historial").filas
    sol = T(s, "Solución sugerida")
    g = _filas(sol)
    return [
        "El método jerárquico (Ward) une primero los municipios más parecidos y sigue uniendo grupos hasta que queda uno solo. El dendrograma (en la app) muestra ese proceso como un árbol.",
        f"Para decidir cuántos grupos dejar se mira dónde hay un salto grande en la distancia de fusión. Pasar de 2 grupos a 1 cuesta {n(h[0][1])} y pasar de 3 a 2, {n(h[1][1])}; antes de eso ninguna fusión cuesta más de {n(h[2][1])}. "
        f"La app sugiere {sol.titulo.split(': ')[1]}, pero el salto de 3 a 2 también es grande: una solución de 3 grupos es defendible.",
        f"Con 2 grupos: un grupo de {g[0]['Casos']} municipios con pobreza de {n(g[0][sol.columnas[3]], 1)} %, cobertura en salud de {n(g[0][sol.columnas[4]], 1)} % e internet en el {n(g[0][sol.columnas[5]], 1)} % de los hogares; "
        f"y otro de {g[1]['Casos']} con pobreza de {n(g[1][sol.columnas[3]], 1)} % e internet en el {n(g[1][sol.columnas[5]], 1)} %. El primero reúne a los municipios más rezagados.",
        "Como el número de grupos es una decisión del investigador, conviene contrastarla: corra K-medias con k = 3 y vea si aparece un grupo intermedio.",
    ]


def _apa_jer(r):
    sol = T(r["principal"], "Solución sugerida")
    g = _filas(sol)
    return (f"Un análisis de conglomerados jerárquico (método de Ward, variables tipificadas) agrupó los 30 municipios; la solución de dos conglomerados separó {g[0]['Casos']} municipios rezagados "
            f"(pobreza media de {n(g[0][sol.columnas[3]], 1)} %) de {g[1]['Casos']} con mejores indicadores (pobreza media de {n(g[1][sol.columnas[3]], 1)} %).")


# ----------------------------------------------------------------------------- 34 serie
def _i_serie(r):
    s = r["principal"]
    mo = {f[0]: f[1] for f in T(s, "Modelo").filas}
    bo = {f[0]: f[1] for f in T(s, "Bondad del ajuste").filas}
    ie = T(s, "Índices estacionales").filas
    pr = T(s, "Pronósticos").filas
    dic = ie[11][1]
    ene = ie[0][1]
    return [
        "Las ventas tienen tendencia creciente y un patrón que se repite cada año (picos en diciembre). Por eso se usa Holt-Winters con periodo estacional 12: estima el nivel, la tendencia y el efecto de cada mes.",
        f"Ajuste: el error porcentual absoluto medio (MAPE) es {n(bo['Error porcentual absoluto medio (MAPE, %)'])} %: en promedio, el modelo se equivoca en menos del {n(bo['Error porcentual absoluto medio (MAPE, %)'] + 0.5, 0)} % de las ventas del mes. "
        f"Alfa = {n(mo['Alfa (nivel)'], 3)} indica cuánto pesa lo más reciente al actualizar el nivel.",
        f"Índices estacionales: diciembre está {n(dic, 1)} millones por encima de la tendencia y enero {n(abs(ene), 1)} millones por debajo. Es el efecto de la temporada navideña.",
        f"Pronóstico para enero de 2026 (periodo 61): {n(pr[0][1], 1)} millones, con un intervalo aproximado de {n(pr[0][2], 1)} a {n(pr[0][3], 1)}; para diciembre de 2026 (periodo 72): {n(pr[11][1], 1)} millones. "
        "Los límites son aproximados y se ensanchan poco: tome los pronósticos lejanos con cautela.",
    ]


def _apa_serie(r):
    s = r["principal"]
    bo = {f[0]: f[1] for f in T(s, "Bondad del ajuste").filas}
    pr = T(s, "Pronósticos").filas
    return (f"Se ajustó un modelo de Holt-Winters aditivo con estacionalidad de 12 meses a las ventas mensuales de 2021 a 2025 (MAPE = {n(bo['Error porcentual absoluto medio (MAPE, %)'])} %). "
            f"El pronóstico para diciembre de 2026 fue de {n(pr[11][1], 1)} millones de pesos.")


# ----------------------------------------------------------------------------- 35-37 calculadoras
def _i_bayes(r):
    s = r["principal"]
    pr = {f[0]: f[1] for f in T(s, "Probabilidades").filas}
    fq = T(s, "Frecuencias naturales").filas
    return [
        f"La prueba parece excelente: detecta el 95 % de los fraudes y marca como sospechosas solo el 3 % de las transacciones legítimas. Aun así, cuando marca una transacción, la probabilidad de que sea fraude es apenas {pr['Probabilidad posterior si sale POSITIVO']}.",
        f"La razón está en las frecuencias naturales: de 10,000 transacciones, {n(fq[2][1], 0)} son fraudes y la prueba detecta {n(fq[0][1], 0)}. Pero de las {n(fq[2][2], 0)} legítimas marca {n(fq[0][2], 0)} por error. "
        f"De los {n(fq[0][3], 0)} positivos, solo {n(fq[0][1], 0)} son fraudes de verdad.",
        "Es el teorema de Bayes: cuando la condición es rara (2 %), incluso una buena prueba produce más falsos positivos que verdaderos. La probabilidad previa importa tanto como la calidad de la prueba.",
        f"Si la prueba da negativo, el riesgo que queda es {pr['Probabilidad posterior si sale NEGATIVO']}: un negativo es muy confiable. En la práctica, un positivo no se trata como fraude seguro sino como señal para revisar a mano.",
    ]


def _apa_bayes(r):
    pr = {f[0]: f[1] for f in T(r["principal"], "Probabilidades").filas}
    return (f"Con una prevalencia de fraude del 2 %, una sensibilidad del 95 % y una especificidad del 97 %, el valor predictivo positivo de la prueba fue de {pr['Probabilidad posterior si sale POSITIVO']} "
            f"y el riesgo residual tras un resultado negativo, de {pr['Probabilidad posterior si sale NEGATIVO']}.")


def _i_bh(r):
    t = _filas(T(r["principal"], "Actualización bayesiana"))
    a_, b_, c_ = t[0], t[1], t[2]
    return [
        f"Antes de mirar el lote, lo más probable es que venga del proveedor A, porque entrega la mitad de las piezas (previa 50 %). Pero A es el que menos defectos produce ({n(a_['Verosimilitud: P(evidencia | hipótesis) (%)'], 0)} %).",
        f"La columna «Conjunta» multiplica la previa por la probabilidad del defecto: A {n(a_['Conjunta (%)'], 1)} %, B {n(b_['Conjunta (%)'], 1)} % y C {n(c_['Conjunta (%)'], 1)} %. Su suma ({n(t[3]['Conjunta (%)'], 1)} %) es la probabilidad total de encontrar una pieza defectuosa.",
        f"Al dividir cada conjunta por esa suma salen las posteriores: C {n(c_['Posterior (%)'], 1)} %, A {n(a_['Posterior (%)'], 1)} % y B {n(b_['Posterior (%)'], 1)} %. Después de ver el defecto, el sospechoso más probable es C, "
        f"aunque solo entrega el 20 %: su probabilidad casi se duplica (factor de cambio {n(c_['Factor de cambio'])}).",
        "La evidencia no da certeza: C es el más probable, pero hay un {n(100 - c_['Posterior (%)'], 1)} % de probabilidad de que el defecto venga de A o de B. Antes de reclamarle a C, convendría revisar más piezas.",
    ]


def _apa_bh(r):
    t = _filas(T(r["principal"], "Actualización bayesiana"))
    return (f"Tras observar una pieza defectuosa, la probabilidad posterior de que proviniera del proveedor C fue de {n(t[2]['Posterior (%)'], 1)} %, frente a {n(t[0]['Posterior (%)'], 1)} % del proveedor A "
            f"y {n(t[1]['Posterior (%)'], 1)} % del B (probabilidades previas de 20 %, 50 % y 30 %).")


MC_MODELO = ("inversion = 500\nflujo = triangular(95, 140, 175)\ntasa = 0.12\ncrecimiento = normal(0.03, 0.02)\n"
             "vpn = -inversion + flujo/(1+tasa) + flujo*(1+crecimiento)/(1+tasa)**2 + flujo*(1+crecimiento)**2/(1+tasa)**3 + flujo*(1+crecimiento)**3/(1+tasa)**4 + flujo*(1+crecimiento)**4/(1+tasa)**5")


def _i_mc_sim(r):
    s = r["principal"]
    res = {f[0]: f[1] for f in T(s, "Resultado: vpn").filas}
    rg = {f[0]: f[1] for f in T(s, "Riesgo").filas}
    se = _filas(T(s, "Análisis de sensibilidad"))
    neg = next(v for k, v in rg.items() if k.startswith("Probabilidad de un resultado negativo"))
    return [
        "El VPN de un proyecto depende de flujos que no se conocen con certeza. En vez de calcular un solo VPN con valores «probables», la simulación lo calcula 10,000 veces con flujos y crecimientos sacados al azar de sus distribuciones.",
        f"El VPN medio es {n(res['Media'], 1)} millones (IC 95 % de la media: {n(res['IC 95 % de la media: inferior'], 1)} a {n(res['IC 95 % de la media: superior'], 1)}), pero varía mucho: desviación típica {n(res['Desv. típica'], 1)}, "
        f"y el 90 % de los resultados queda entre {n(res['Percentil 5'], 1)} y {n(res['Percentil 95'], 1)} millones.",
        f"La probabilidad de que el VPN sea negativo es {n(neg, 1)} %. Un VPN medio positivo no quiere decir que el proyecto sea seguro: en {n(neg, 0)} de cada 100 escenarios simulados se pierde dinero.",
        f"La sensibilidad muestra qué incertidumbre importa: el flujo anual explica el {n(se[0]['Contribución a la variación (%)'], 1)} % de la variación del VPN y el crecimiento, el {n(se[1]['Contribución a la variación (%)'], 1)} %. "
        "Si quiere reducir el riesgo, el trabajo está en asegurar el flujo (contratos, preventas), no en afinar el pronóstico de crecimiento.",
    ]


def _apa_mc_sim(r):
    s = r["principal"]
    res = {f[0]: f[1] for f in T(s, "Resultado: vpn").filas}
    rg = {f[0]: f[1] for f in T(s, "Riesgo").filas}
    neg = next(v for k, v in rg.items() if k.startswith("Probabilidad de un resultado negativo"))
    return (f"Una simulación de Montecarlo con 10,000 iteraciones arrojó un VPN medio de {n(res['Media'], 1)} millones de pesos (DE = {n(res['Desv. típica'], 1)}; percentiles 5 y 95: {n(res['Percentil 5'], 1)} y {n(res['Percentil 95'], 1)}), "
            f"con una probabilidad de VPN negativo del {n(neg, 1)} %.")


# ----------------------------------------------------------------------------- 38 validez planilla (Aiken)
def _i_aiken(r):
    s = r["principal"]
    ak = _filas(T(s, "V de Aiken"))
    malos = [x for x in ak if x["Decisión"] != "Válido"]
    mejor = max(ak, key=lambda x: x["V de Aiken"])
    return [
        "Esta vez los datos vienen como suelen llegar en Excel: cada fila es un ítem y cada columna un juez. Por eso se elige «Cada caso es un ítem; cada variable, un juez» y se pasa la variable item como nombre.",
        "Los jueces calificaron la CLARIDAD de 1 a 5. Para escalas de más de tres puntos, la V de Aiken aprovecha toda la escala (no solo cuenta «favorables») y trae un intervalo de confianza, que es lo que piden muchos jurados.",
        f"La V va de {n(min(x['V de Aiken'] for x in ak), 3)} a {n(mejor['V de Aiken'], 3)}. El criterio: V de 0.70 o más con el límite inferior del intervalo por encima de 0.50. No lo cumplen "
        + " y ".join(f"{x['Ítem'][:3]} (V = {n(x['V de Aiken'], 3)}, límite inferior {n(x['Límite inferior'], 3)})" for x in malos) + ".",
        "Los dos tienen problemas de redacción típicos: I04 pregunta dos cosas a la vez («interesante y bien pagado») e I11 usa jerga («sinergia», «empoderamiento»). La solución es reescribirlos y volver a consultar a los jueces.",
    ]


def _apa_aiken(r):
    ak = _filas(T(r["principal"], "V de Aiken"))
    ok = [x for x in ak if x["Decisión"] == "Válido"]
    return (f"Diez jueces calificaron la claridad de los 12 ítems (1 a 5). La V de Aiken osciló entre {a(min(x['V de Aiken'] for x in ak))} y {a(max(x['V de Aiken'] for x in ak))}; "
            f"{len(ok)} ítems alcanzaron V ≥ .70 con el límite inferior del IC 95 % (Penfield y Giacobbi, 2004) por encima de .50, y los ítems 4 y 11 se reescribieron.")


# ----------------------------------------------------------------------------- 39 AFC
CFA = "comunicacion =~ com1 + com2 + com3\napoyo =~ apo1 + apo2 + apo3\nexigencia =~ exi1 + exi2 + exi3"


def _i_cfa(r):
    s = r["principal"]
    aj = {f[0]: f[1] for f in T(s, "Índices de ajuste global").filas}
    cal = T(s, "Confiabilidad y validez convergente").filas
    car = T(s, "Modelo de medición").filas
    return [
        "El análisis factorial exploratorio (ejemplo 10) sugirió tres dimensiones. El confirmatorio pone a prueba esa estructura: cada pregunta solo puede cargar en su dimensión, y se mide qué tan bien reproduce el modelo los datos.",
        f"Ajuste: χ²({int(aj['gl'])}) = {n(aj['Chi-cuadrado'])}, Sig. = {n(aj['Sig. (chi-cuadrado)'], 3)}. El chi-cuadrado sale significativo, pero es muy sensible al tamaño de muestra (300). "
        f"Por eso se miran los índices: χ²/gl = {n(aj['Chi-cuadrado / gl'])} (menos de 3 es bueno), CFI = {n(aj['CFI'], 3)} y TLI = {n(aj['TLI'], 3)} (0.95 o más). El modelo ajusta bien; el RMSEA y el SRMR están en la misma tabla de la app.",
        f"Las cargas estandarizadas van de {n(min(f[4] for f in car), 3)} a {n(max(f[4] for f in car), 3)}, todas significativas. La confiabilidad compuesta va de {n(min(f[3] for f in cal), 3)} a {n(max(f[3] for f in cal), 3)} "
        f"y la AVE de {n(min(f[4] for f in cal), 3)} a {n(max(f[4] for f in cal), 3)}: cumplen los mínimos (0.70 y 0.50), aunque la AVE de comunicación queda justa.",
        "Fornell-Larcker: la raíz de la AVE de cada dimensión supera sus correlaciones con las otras (que están entre 0.27 y 0.30): las tres dimensiones son distintas entre sí.",
    ]


def _apa_cfa(r):
    aj = {f[0]: f[1] for f in T(r["principal"], "Índices de ajuste global").filas}
    return (f"Un análisis factorial confirmatorio con tres factores correlacionados mostró un ajuste adecuado, χ²({int(aj['gl'])}) = {n(aj['Chi-cuadrado'])}, {p(aj['Sig. (chi-cuadrado)'])}, χ²/gl = {n(aj['Chi-cuadrado / gl'])}, "
            f"CFI = {a(aj['CFI'], 3)}, TLI = {a(aj['TLI'], 3)}; todas las cargas fueron significativas y la confiabilidad compuesta superó .70 en los tres factores.")


# ----------------------------------------------------------------------------- 40 PLS-SEM con moderación
MODERACION = ("capacitacion =~ cap1 + cap2 + cap3\nautonomia =~ aut1 + aut2 + aut3\ndesempeno =~ des1 + des2 + des3\n"
              "desempeno ~ capacitacion + autonomia + capacitacion:autonomia")


def _i_mod(r):
    s = r["principal"]
    car = T(s, "Modelo de medición").filas
    cal = T(s, "Confiabilidad y validez convergente").filas
    ht = T(s, "Validez discriminante (HTMT)").filas
    es = {f[0]: f for f in T(s, "Modelo estructural").filas}
    cap, aut, inter = es["capacitacion → desempeno"], es["autonomia → desempeno"], es["capacitacion × autonomia → desempeno"]
    bajo, media, alto = T(s, "Moderación").filas
    r2 = T(s, "R cuadrado").filas[0]
    return [
        "Por qué PLS-SEM: la interacción entre dos constructos (capacitación × autonomía) no se puede estimar con el método de covarianzas de la app; con PLS-SEM se estima en dos etapas. "
        "PLS-SEM no da CFI ni RMSEA; su índice de ajuste es el SRMR, que la app no calcula cuando el modelo tiene moderación (lo avisa en los resultados). La significación de cada coeficiente sale del remuestreo (bootstrapping).",
        f"Medición: las nueve cargas van de {n(min(f[3] for f in car), 3)} a {n(max(f[3] for f in car), 3)} (se pide 0.708 o más). La confiabilidad compuesta va de {n(min(f[4] for f in cal), 3)} a {n(max(f[4] for f in cal), 3)} "
        f"y la AVE de {n(min(f[5] for f in cal), 3)} a {n(max(f[5] for f in cal), 3)}: confiabilidad y validez convergente adecuadas. El HTMT más alto es {n(max(f[1] for f in ht), 3)}, lejos de 0.85: los tres constructos se distinguen.",
        f"Efectos principales: con la autonomía en su media, la capacitación mejora el desempeño (β = {n(cap[1], 3)}, IC 95 % {cap[5]}); la autonomía también (β = {n(aut[1], 3)}, IC 95 % {aut[5]}).",
        f"Moderación: la interacción es positiva y su intervalo no incluye el cero (β = {n(inter[1], 3)}, t = {n(inter[3])}, Sig. = {inter[4]}, IC 95 % {inter[5]}). "
        f"Es decir, por cada desviación típica que sube la autonomía, el efecto de la capacitación sube {n(inter[1], 3)}. El f² de la interacción es {n(inter[6], 3)}; para una interacción, 0.025 ya se considera grande.",
        f"Pendientes simples: el efecto de la capacitación es {n(bajo[2], 3)} cuando la autonomía es baja, {n(media[2], 3)} en la media y {n(alto[2], 3)} cuando es alta. "
        "En el gráfico son las tres rectas: todas suben, pero la de autonomía alta sube más empinada. Si fueran paralelas, no habría moderación.",
        f"El modelo explica el {n(100 * r2[1], 1)} % de la varianza del desempeño (R cuadrado = {n(r2[1], 3)}). "
        "Para la empresa: capacitar rinde más donde el empleado tiene margen para aplicar lo aprendido; capacitar sin dar autonomía desperdicia parte del esfuerzo.",
    ]


def _apa_mod(r):
    s = r["principal"]
    es = {f[0]: f for f in T(s, "Modelo estructural").filas}
    cap, inter = es["capacitacion → desempeno"], es["capacitacion × autonomia → desempeno"]
    bajo, _, alto = T(s, "Moderación").filas
    r2 = T(s, "R cuadrado").filas[0]
    return (f"Se estimó un modelo PLS-SEM con la interacción en dos etapas y 1,000 remuestreos. La capacitación predijo el desempeño (β = {a(cap[1])}, IC 95 % {cap[5]}) "
            f"y la autonomía moderó esa relación (β = {a(inter[1])}, t = {n(inter[3])}, {p(inter[4])}, IC 95 % {inter[5]}, f² = {a(inter[6], 3)}). "
            f"El efecto de la capacitación fue mayor con autonomía alta (β = {a(alto[2])}, IC 95 % {alto[6]}) que con autonomía baja (β = {a(bajo[2])}, IC 95 % {bajo[6]}). "
            f"El modelo explicó el {n(100 * r2[1], 1)} % de la varianza del desempeño.")


# ----------------------------------------------------------------------------- 41 comparación de grupos
MULTIGRUPO = ("apoyo =~ apo1 + apo2 + apo3\ncompromiso =~ com1 + com2 + com3\npermanencia =~ per1 + per2 + per3\n"
              "compromiso ~ apoyo\npermanencia ~ apoyo + compromiso")


def _s(x):
    """Significación dentro de una frase: «Sig. < 0.001» o «Sig. = 0.029»."""
    return "Sig. < 0.001" if x == "<0.001" else f"Sig. = {x}"


def _i_mg(r):
    s = r["principal"]
    inv = {f[0]: f for f in T(s, "Invarianza de medida entre grupos").filas}
    lib = T(s, "Invarianza parcial").filas[0]
    med = {f[0]: f for f in T(s, "Medias latentes").filas}
    rel = T(s, "Relaciones por grupo").filas
    conf, met, esc, par = inv["Configural"], inv["Métrica"], inv["Escalar"], inv["Escalar parcial"]
    sig = [f for f in rel if f[6] is not None and f[6] != "<0.001" and float(f[6]) < 0.05 or f[6] == "<0.001"]
    return [
        "Antes de comparar dos grupos hay que comprobar que el cuestionario mide lo mismo en ambos. Si no, una diferencia entre países podría venir de cómo se entienden las preguntas y no de lo que piensan los empleados. "
        "La app lo comprueba por niveles, cada uno más exigente que el anterior.",
        f"Configural (misma estructura): χ²({int(conf[2])}) = {n(conf[1])}, CFI = {n(conf[4], 3)}, RMSEA = {n(conf[5], 3)}: buen punto de partida. "
        f"Métrica (mismas cargas): el ajuste no empeora (Δχ² = {n(met[6])}, Δgl = {int(met[7])}, {_s(met[8])}): las preguntas pesan igual en los dos países, así que se pueden comparar las relaciones.",
        f"Escalar (mismos puntos de partida): aquí el ajuste sí empeora (Δχ² = {n(esc[6])}, {_s(esc[8])}; el CFI baja {n(abs(esc[9]), 3)}). Alguna pregunta se responde más arriba en un país aunque el concepto sea el mismo. "
        f"La app la busca: es com2 («Estoy orgulloso de trabajar aquí»), cuyo punto de partida es {n(lib[3], 3)} en Colombia y {n(lib[4], 3)} en Perú. "
        f"Al dejar de exigirle igualdad, el nivel se sostiene (Δχ² = {n(par[6])}, Δgl = {int(par[7])}, {_s(par[8])}): hay invarianza escalar parcial.",
        "Qué significa: en Perú se declara más orgullo con el mismo nivel de compromiso (una diferencia de expresión, no de compromiso). Como el compromiso conserva dos preguntas que se comportan igual (com1 y com3), "
        "sus promedios se pueden comparar entre países. Comparar los promedios simples de las tres preguntas habría inflado el compromiso de Perú.",
        f"Medias latentes (Perú − Colombia): el apoyo del jefe es más alto en Perú ({n(med['apoyo'][2], 3)}, {_s(med['apoyo'][5])}, d = {n(med['apoyo'][7])}); "
        f"en compromiso la diferencia es {n(med['compromiso'][2], 3)} ({_s(med['compromiso'][5])}, d = {n(med['compromiso'][7])}) y en permanencia {n(med['permanencia'][2], 3)} "
        f"({_s(med['permanencia'][5])}, d = {n(med['permanencia'][7])}). La diferencia clara es la del apoyo; las otras dos son pequeñas y quedan cerca del límite de 0.05.",
        "Relaciones por país: " + ("; ".join(f"{f[0]} vale {n(f[1], 3)} en Colombia y {n(f[3], 3)} en Perú ({_s(f[6])} para la diferencia)" for f in rel) + ". ")
        + (f"Solo difiere {sig[0][0]}, y por poco: con tres comparaciones y una significación tan cerca de 0.05, tómelo como un indicio, no como un hallazgo firme."
           if len(sig) == 1 else "Ninguna relación difiere entre países." if not sig else "Lea con cautela las diferencias cercanas a 0.05."),
    ]


def _apa_mg(r):
    s = r["principal"]
    inv = {f[0]: f for f in T(s, "Invarianza de medida entre grupos").filas}
    med = {f[0]: f for f in T(s, "Medias latentes").filas}
    conf, met, esc, par = inv["Configural"], inv["Métrica"], inv["Escalar"], inv["Escalar parcial"]
    return (f"Se evaluó la invarianza de medida entre Colombia (n = 220) y Perú (n = 200) con un análisis factorial confirmatorio multigrupo. El modelo configural ajustó bien, "
            f"χ²({int(conf[2])}) = {n(conf[1])}, CFI = {a(conf[4], 3)}, RMSEA = {a(conf[5], 3)}. La invarianza métrica se sostuvo, Δχ²({int(met[7])}) = {n(met[6])}, {p(met[8])}; "
            f"la escalar no, Δχ²({int(esc[7])}) = {n(esc[6])}, {p(esc[8])}, ΔCFI = {a(esc[9], 3)}. Al liberar el intercepto de un ítem de compromiso (com2) se alcanzó la invarianza escalar parcial, "
            f"Δχ²({int(par[7])}) = {n(par[6])}, {p(par[8])}. Con ese modelo, la media latente del apoyo del jefe fue mayor en Perú (diferencia = {n(med['apoyo'][2])}, "
            f"EE = {n(med['apoyo'][3])}, {p(med['apoyo'][5])}, d = {n(med['apoyo'][7])}).")


# ----------------------------------------------------------------------------- 42 PLS-SEM con mediación y ajuste global
MEDIACION_PLS = ("calidad =~ cal1 + cal2 + cal3\nprecio =~ pre1 + pre2 + pre3\nsatisfaccion =~ sat1 + sat2 + sat3\nlealtad =~ lea1 + lea2 + lea3\n"
                 "satisfaccion ~ calidad + precio\nlealtad ~ satisfaccion")


def _i_medpls(r):
    s = r["principal"]
    car = T(s, "Modelo de medición").filas
    cal = T(s, "Confiabilidad y validez convergente").filas
    ht = T(s, "Validez discriminante (HTMT)").filas
    es = {f[0]: f for f in T(s, "Modelo estructural").filas}
    cs, ps, sl = es["calidad → satisfaccion"], es["precio → satisfaccion"], es["satisfaccion → lealtad"]
    r2 = {f[0]: f for f in T(s, "R cuadrado").filas}
    ind = {f[0]: f for f in T(s, "Efectos indirectos").filas}
    ic, ip = ind["calidad → satisfaccion → lealtad"], ind["precio → satisfaccion → lealtad"]
    sat, est = T(s, "Ajuste global del modelo").filas
    return [
        "Por qué PLS-SEM: el interés es explicar y predecir la lealtad, y saber por qué camino llegan a ella la calidad y el precio. "
        "La significación de cada coeficiente sale del remuestreo (bootstrapping).",
        f"Medición: las doce cargas van de {n(min(f[3] for f in car), 3)} a {n(max(f[3] for f in car), 3)} (se pide 0.708 o más). La confiabilidad compuesta va de {n(min(f[4] for f in cal), 3)} a {n(max(f[4] for f in cal), 3)} "
        f"y la AVE de {n(min(f[5] for f in cal), 3)} a {n(max(f[5] for f in cal), 3)}: confiabilidad y validez convergente adecuadas. El HTMT más alto es {n(max(f[1] for f in ht), 3)}, por debajo de 0.85: los cuatro constructos se distinguen.",
        f"Rutas: la calidad del servicio aumenta la satisfacción (β = {n(cs[1], 3)}, IC 95 % {cs[5]}) y el precio justo también (β = {n(ps[1], 3)}, IC 95 % {ps[5]}). "
        f"La satisfacción aumenta la lealtad (β = {n(sl[1], 3)}, IC 95 % {sl[5]}). Las tres rutas se sostienen: ningún intervalo incluye el cero.",
        f"R cuadrado: el modelo explica el {n(100 * r2['satisfaccion'][1], 1)} % de la varianza de la satisfacción y el {n(100 * r2['lealtad'][1], 1)} % de la lealtad.",
        f"Mediación: la calidad llega a la lealtad a través de la satisfacción (efecto indirecto = {n(ic[1], 3)}, IC 95 % {ic[5]}) y el precio también (efecto indirecto = {n(ip[1], 3)}, IC 95 % {ip[5]}). "
        "Los dos intervalos dejan fuera el cero: los efectos indirectos existen. Como el modelo no tiene flechas directas hacia la lealtad, la app no puede decir si la mediación es total o parcial: para saberlo se añade la flecha directa y se mira si es significativa (primer ejercicio de práctica).",
        f"Ajuste global: el SRMR del modelo saturado es {n(sat[1], 3)} y el del modelo estimado {n(est[1], 3)}; los dos están por debajo de 0.08 ({est[3].lower()}). "
        "El saturado deja que todos los constructos se relacionen entre sí; el estimado solo permite las tres flechas dibujadas. Los dos valores son cercanos y los dos son buenos: el modelo reproduce bien los datos sin flechas directas de la calidad y el precio a la lealtad, "
        "lo que es compatible con una mediación total. Se informa el SRMR del modelo estimado.",
        "Para la ferretería: mejorar el servicio o ajustar los precios solo trae clientes fieles si antes los deja satisfechos; conviene medir la satisfacción como señal temprana.",
    ]


def _apa_medpls(r):
    s = r["principal"]
    es = {f[0]: f for f in T(s, "Modelo estructural").filas}
    cs, ps, sl = es["calidad → satisfaccion"], es["precio → satisfaccion"], es["satisfaccion → lealtad"]
    r2 = {f[0]: f for f in T(s, "R cuadrado").filas}
    ind = {f[0]: f for f in T(s, "Efectos indirectos").filas}
    ic, ip = ind["calidad → satisfaccion → lealtad"], ind["precio → satisfaccion → lealtad"]
    est = T(s, "Ajuste global del modelo").filas[1]
    return (f"Se estimó un modelo PLS-SEM con 1,000 remuestreos. El ajuste del modelo estimado fue adecuado (SRMR = {a(est[1], 3)}). "
            f"La calidad del servicio (β = {a(cs[1])}, IC 95 % {cs[5]}) y el precio justo (β = {a(ps[1])}, IC 95 % {ps[5]}) predijeron la satisfacción (R² = {a(r2['satisfaccion'][1])}), "
            f"y la satisfacción predijo la lealtad (β = {a(sl[1])}, IC 95 % {sl[5]}; R² = {a(r2['lealtad'][1])}). "
            f"Los efectos indirectos sobre la lealtad fueron significativos para la calidad ({a(ic[1])}, IC 95 % {ic[5]}) y para el precio ({a(ip[1])}, IC 95 % {ip[5]}).")


ABRIR = "Archivo → Ejemplos resueltos → «{t}» → Abrir la base y el análisis (el cuadro se abre con las variables ya puestas)."

EJEMPLOS2 = [
    dict(carpeta="12_frecuencias_valores_perdidos", archivo="clientes_almacen.sav", datos=D.frecuencias, procedimiento="frecuencias", tema="Estadísticos descriptivos",
         titulo="Frecuencias, porcentaje válido y valores perdidos",
         corta="400 clientes de un almacén: medio de pago, nivel educativo y frecuencia de compra. Cómo leer el porcentaje válido cuando hay datos perdidos.",
         caso=["Un almacén encuestó a 400 clientes. Quiere saber cómo pagan, qué nivel educativo tienen y con qué frecuencia compran. En nivel educativo, algunos no respondieron y quedaron con el código 9, que en la base está declarado como valor perdido."],
         pasos=[ABRIR.format(t="Frecuencias"), "O: Analizar → Estadísticos descriptivos → Frecuencias. Pase medio_pago, educacion y frecuencia. Aceptar.",
                "Para ver el gráfico: Analizar → Estadísticos descriptivos → Gráfico de barras con medio_pago."],
         corridas=[("principal", "frecuencias", dict(variables=["medio_pago", "educacion", "frecuencia"]))],
         interpretar=_i_frec, apa=_apa_frec,
         practica=["Abra la Vista de variables y mire la columna «Perdidos» de educacion. ¿Qué pasa con las frecuencias si borra el 9 de esa columna?",
                   "Cruce el medio de pago con la frecuencia de compra (Tablas cruzadas). ¿Quiénes compran semanalmente pagan distinto?"]),
    dict(carpeta="13_descriptivos_asimetria_curtosis", archivo="empleados_salarios.sav", datos=D.descriptivos, procedimiento="descriptivos", tema="Estadísticos descriptivos",
         titulo="Estadísticos descriptivos: media, desviación, asimetría y curtosis",
         corta="250 empleados: edad, antigüedad, salario y horas extra. Cómo leer la asimetría y la curtosis con su error típico.",
         caso=["Recursos humanos quiere describir a sus 250 empleados antes de un estudio de clima: edad, antigüedad, salario mensual y horas extra del último mes."],
         pasos=[ABRIR.format(t="Estadísticos descriptivos"), "O: Analizar → Estadísticos descriptivos → Descriptivos. Pase edad, antiguedad, salario y horas_extra. Aceptar."],
         corridas=[("principal", "descriptivos", dict(variables=["edad", "antiguedad", "salario", "horas_extra"]))],
         interpretar=_i_desc, apa=_apa_desc,
         practica=["Haga el histograma del salario y el de la edad (Analizar → Estadísticos descriptivos → Gráficos) y compare su forma.",
                   "Calcule el logaritmo del salario y vea cómo cambia su asimetría."]),
    dict(carpeta="14_prueba_t_una_muestra", archivo="tiempos_entrega.sav", datos=D.t_una_muestra, procedimiento="t_una_muestra", tema="Comparar medias",
         titulo="Prueba t para una muestra: ¿se cumple la meta de entrega en 48 horas?",
         corta="60 pedidos: horas de entrega frente a una meta de 48 horas. Prueba t para una muestra, intervalo y tamaño del efecto.",
         caso=["Una tienda en línea promete entregar en 48 horas. Tomó una muestra de 60 pedidos y registró las horas que tardó cada uno. ¿Cumple la promesa en promedio?"],
         pasos=[ABRIR.format(t="Prueba t para una muestra"), "O: Analizar → Comparar medias → Prueba T para una muestra. Pase horas_entrega y escriba 48 en «Valor de prueba». Aceptar."],
         corridas=[("principal", "t_una_muestra", dict(variables=["horas_entrega"], valor_prueba=48))],
         interpretar=_i_t1, apa=_apa_t1,
         practica=["¿Qué pasa si la meta fuera 50 horas? Cambie el valor de prueba.", "Revise la normalidad de horas_entrega con Explorar. ¿Es razonable usar la prueba t?"]),
    dict(carpeta="15_proporcion_una_muestra", archivo="control_calidad_piezas.sav", datos=D.proporcion, procedimiento="proporcion_una_muestra", tema="Comparar medias",
         titulo="Prueba para una proporción: ¿la tasa de defectos supera el 5 %?",
         corta="500 piezas inspeccionadas: ¿la proporción de defectuosas supera el 5 % del contrato? Binomial exacta e intervalo de Wilson. Un resultado no significativo.",
         caso=["El contrato con un proveedor permite hasta un 5 % de piezas defectuosas. Se inspeccionaron 500 piezas de un lote. ¿Hay evidencia de que el proveedor incumple?"],
         pasos=[ABRIR.format(t="Prueba para una proporción"), "O: Analizar → Comparar medias → Prueba para una proporción. Variable: defectuosa; categoría de interés: 1; proporción de prueba: 0.05. Aceptar."],
         corridas=[("principal", "proporcion_una_muestra", dict(variable="defectuosa", valor_exito="1", proporcion_prueba=0.05))],
         interpretar=_i_prop, apa=_apa_prop,
         practica=["¿Cuántas piezas defectuosas de 500 harían falta para que la diferencia fuera significativa? Pruebe cambiando la proporción de prueba.",
                   "Compare el intervalo de Wald y el de Wilson. ¿Por qué se recomienda el de Wilson?"]),
    dict(carpeta="16_chi_cuadrado_bondad_ajuste", archivo="preferencia_marcas.sav", datos=D.chi_bondad, procedimiento="chi_bondad", tema="Pruebas no paramétricas",
         titulo="Chi-cuadrado de bondad de ajuste: ¿las cuatro marcas son igual de preferidas?",
         corta="240 consumidores eligen su marca preferida entre cuatro. ¿Se reparten por igual? Frecuencias esperadas y residuales.",
         caso=["En una prueba de mercado, 240 consumidores eligieron su marca preferida entre cuatro. Si no hubiera preferencias, cada marca tendría la cuarta parte de las elecciones."],
         pasos=[ABRIR.format(t="Chi-cuadrado de bondad de ajuste"), "O: Analizar → Pruebas no paramétricas → Chi-cuadrado de bondad de ajuste. Variable: marca. Aceptar."],
         corridas=[("principal", "chi_bondad", dict(variable="marca"))],
         interpretar=_i_bondad, apa=_apa_bondad,
         practica=["Haga el gráfico de barras de marca.", "Seleccione solo las marcas B, C y D (Datos → Seleccionar casos: marca >= 2) y repita la prueba. ¿Esas tres son igual de preferidas?"]),
    dict(carpeta="17_normalidad_kolmogorov_shapiro", archivo="prueba_conocimientos.sav", datos=D.normalidad, procedimiento="ks_una_muestra", tema="Pruebas no paramétricas",
         titulo="Pruebas de normalidad: Kolmogorov-Smirnov (Lilliefors) y Shapiro-Wilk",
         corta="180 estudiantes: puntaje (normal) y tiempo para terminar la prueba (asimétrico). Cuándo se rechaza la normalidad y por qué se usa Lilliefors.",
         caso=["Antes de elegir entre pruebas paramétricas y no paramétricas, un docente quiere saber si el puntaje de una prueba y el tiempo que tardaron sus 180 estudiantes siguen una distribución normal."],
         pasos=[ABRIR.format(t="Pruebas de normalidad"), "O: Analizar → Pruebas no paramétricas → Kolmogorov-Smirnov (normalidad). Pase puntaje y tiempo. Aceptar."],
         corridas=[("principal", "ks_una_muestra", dict(variables=["puntaje", "tiempo"]))],
         interpretar=_i_ks, apa=_apa_ks,
         practica=["Mire el Q-Q de las dos variables (Analizar → Estadísticos descriptivos → Gráficos). ¿Dónde se separan los puntos de la recta en el tiempo?",
                   "Calcule ln(tiempo) y repita la prueba."]),
    dict(carpeta="18_mann_whitney", archivo="satisfaccion_teletrabajo.sav", datos=D.mann_whitney, procedimiento="mann_whitney", tema="Pruebas no paramétricas",
         titulo="U de Mann-Whitney: satisfacción laboral en casa y en la oficina",
         corta="120 empleados: satisfacción (1 a 5) según trabajen en casa o en la oficina. Mann-Whitney para datos ordinales. Un resultado no significativo.",
         caso=["Una empresa quiere saber si quienes trabajan en casa están más satisfechos que quienes van a la oficina. La satisfacción se midió con una escala de 1 a 5."],
         pasos=[ABRIR.format(t="U de Mann-Whitney"), "O: Analizar → Pruebas no paramétricas → U de Mann-Whitney. Contrastar: satisfaccion; agrupación: modalidad; grupos 1 y 2. Aceptar."],
         corridas=[("principal", "mann_whitney", dict(variables=["satisfaccion"], grupo="modalidad", grupo1="1", grupo2="2"))],
         interpretar=_i_mw, apa=_apa_mw,
         practica=["Haga una tabla cruzada de modalidad por satisfaccion con porcentajes de fila. ¿Se ve alguna diferencia?",
                   "Corra la prueba t con los mismos datos. ¿Por qué no es la prueba más adecuada aquí?"]),
    dict(carpeta="19_kruskal_wallis", archivo="espera_sucursales.sav", datos=D.kruskal, procedimiento="kruskal_wallis", tema="Pruebas no paramétricas",
         titulo="H de Kruskal-Wallis: tiempos de espera en tres sucursales",
         corta="150 clientes de tres sucursales: minutos de espera, muy asimétricos. Kruskal-Wallis, medianas y épsilon cuadrado.",
         caso=["Un banco midió los minutos de espera de 50 clientes en cada una de sus tres sucursales. Los tiempos de espera tienen muchos valores bajos y algunos muy altos."],
         pasos=[ABRIR.format(t="H de Kruskal-Wallis"), "O: Analizar → Pruebas no paramétricas → H de Kruskal-Wallis. Dependiente: espera; factor: sucursal. Aceptar."],
         corridas=[("principal", "kruskal_wallis", dict(dependientes=["espera"], factor="sucursal"))],
         interpretar=_i_kw, apa=_apa_kw,
         practica=["Compare Norte con Centro y Norte con Sur con Mann-Whitney. Multiplique cada Sig. por 3 (Bonferroni). ¿Cuáles diferencias se sostienen?",
                   "Mire el diagrama de caja de espera por sucursal."]),
    dict(carpeta="20_friedman", archivo="evaluacion_empaques.sav", datos=D.friedman, procedimiento="friedman", tema="Pruebas no paramétricas",
         titulo="Prueba de Friedman: tres diseños de empaque calificados por los mismos consumidores",
         corta="30 consumidores califican tres empaques (1 a 10). Friedman para tres mediciones relacionadas y W de Kendall.",
         caso=["Un panel de 30 consumidores calificó de 1 a 10 tres diseños de empaque. Cada consumidor calificó los tres. ¿Hay un diseño preferido?"],
         pasos=[ABRIR.format(t="Prueba de Friedman"), "O: Analizar → Pruebas no paramétricas → Friedman. Pase diseno_a, diseno_b y diseno_c. Aceptar."],
         corridas=[("principal", "friedman", dict(variables=["diseno_a", "diseno_b", "diseno_c"]))],
         interpretar=_i_fr, apa=_apa_fr,
         practica=["Compare B con C con Wilcoxon. ¿La diferencia es significativa después de corregir por Bonferroni?", "Corra el ANOVA de medidas repetidas con los mismos datos y compare."]),
    dict(carpeta="21_mcnemar", archivo="intencion_compra_anuncio.sav", datos=D.mcnemar, procedimiento="mcnemar", tema="Pruebas no paramétricas",
         titulo="Prueba de McNemar: intención de compra antes y después de un anuncio",
         corta="200 personas responden si comprarían, antes y después de ver un anuncio. McNemar para dos mediciones sí/no de las mismas personas.",
         caso=["Se preguntó a 200 personas si comprarían un producto; luego vieron un anuncio y se les volvió a preguntar. ¿El anuncio cambió la intención de compra?"],
         pasos=[ABRIR.format(t="Prueba de McNemar"), "O: Analizar → Pruebas no paramétricas → McNemar. Marque compra_antes y compra_despues (forman el par). Aceptar."],
         corridas=[("principal", "mcnemar", dict(pares=[["compra_antes", "compra_despues"]]))],
         interpretar=_i_mc, apa=_apa_mc,
         practica=["¿Por qué los que no cambiaron de opinión no entran en la prueba?", "Calcule el porcentaje de quienes decían No antes y pasaron a Sí."]),
    dict(carpeta="22_medias_por_grupo", archivo="ventas_regiones.sav", datos=D.medias_grupo, procedimiento="medias_por_grupo", tema="Comparar medias",
         titulo="Medias por grupo y eta cuadrado: ventas por región",
         corta="200 vendedores de cuatro regiones: ventas y clientes nuevos. El procedimiento Medias, con ANOVA y eta cuadrado.",
         caso=["La gerencia comercial quiere un resumen de las ventas del trimestre y de los clientes nuevos de sus 200 vendedores, por región."],
         pasos=[ABRIR.format(t="Medias por grupo"), "O: Analizar → Comparar medias → Medias por grupos. Dependientes: ventas y clientes_nuevos; factor: region. Aceptar."],
         corridas=[("principal", "medias_por_grupo", dict(dependientes=["ventas", "clientes_nuevos"], factor="region"))],
         interpretar=_i_med, apa=_apa_med,
         practica=["Corra el ANOVA de un factor con Tukey sobre ventas. ¿Qué regiones difieren?", "Compare la media y la mediana de cada región. ¿Hay alguna región asimétrica?"]),
    dict(carpeta="23_anova_dos_factores_interaccion", archivo="notas_metodo_jornada.sav", datos=D.anova2, procedimiento="anova_dos_factores", tema="Modelo lineal general",
         titulo="ANOVA de dos factores con interacción: método de enseñanza y jornada",
         corta="160 estudiantes: nota final según método (tradicional o aula invertida) y jornada (diurna o nocturna). Cómo leer una interacción significativa.",
         caso=["Una universidad probó el aula invertida en las jornadas diurna y nocturna. Hay 40 estudiantes en cada combinación de método y jornada. ¿El método mejora la nota? ¿Igual en las dos jornadas?"],
         pasos=[ABRIR.format(t="ANOVA de dos factores"), "O: Analizar → Modelo lineal general → ANOVA de dos factores. Dependiente: nota; factor A: metodo; factor B: jornada. Deje marcada la interacción. Aceptar."],
         corridas=[("principal", "anova_dos_factores", dict(dependiente="nota", factor_a="metodo", factor_b="jornada"))],
         interpretar=_i_a2, apa=_apa_a2,
         practica=["Seleccione solo la jornada diurna (Datos → Seleccionar casos: jornada = 1) y compare los métodos con una prueba t. Repita con la nocturna.",
                   "Dibuje a mano el gráfico de las cuatro medias (método en el eje X, una línea por jornada). ¿Por qué las líneas no son paralelas?"]),
    dict(carpeta="24_anova_medidas_repetidas", archivo="estres_programa_bienestar.sav", datos=D.medidas_repetidas, procedimiento="anova_medidas_repetidas", tema="Modelo lineal general",
         titulo="ANOVA de medidas repetidas: estrés en tres momentos de un programa",
         corta="45 empleados medidos tres veces. Esfericidad de Mauchly, Greenhouse-Geisser y comparaciones por pares con Bonferroni.",
         caso=["Una empresa midió el estrés (0 a 40) de 45 empleados al inicio, a la mitad y al final de un programa de bienestar. ¿Cambió el estrés? ¿Cuándo?"],
         pasos=[ABRIR.format(t="ANOVA de medidas repetidas"), "O: Analizar → Modelo lineal general → ANOVA de medidas repetidas. Pase estres_inicio, estres_mitad y estres_final en ese orden. Aceptar."],
         corridas=[("principal", "anova_medidas_repetidas", dict(variables=["estres_inicio", "estres_mitad", "estres_final"]))],
         interpretar=_i_mr, apa=_apa_mr,
         practica=["Repita el análisis con Friedman. ¿Llega a la misma conclusión?", "¿Qué haría falta para atribuir la reducción del estrés al programa?"]),
    dict(carpeta="25_ancova", archivo="examen_metodos_ancova.sav", datos=D.ancova, procedimiento="ancova", tema="Modelo lineal general",
         titulo="ANCOVA: comparar métodos de enseñanza controlando la nota inicial",
         corta="90 estudiantes en tres métodos: nota final controlando la nota inicial. Homogeneidad de pendientes y medias ajustadas.",
         caso=["Tres grupos de estudiantes recibieron un curso con métodos distintos. Los grupos no se formaron al azar y no empezaron con el mismo nivel. ¿Qué método funciona mejor, una vez descontado el punto de partida?"],
         pasos=[ABRIR.format(t="ANCOVA"), "O: Analizar → Modelo lineal general → ANCOVA. Dependiente: post; factor: grupo; covariable: pre. Aceptar."],
         corridas=[("principal", "ancova", dict(dependiente="post", factor="grupo", covariables=["pre"]))],
         interpretar=_i_ancova, apa=_apa_ancova,
         practica=["Corra un ANOVA de un factor de post por grupo, sin la covariable. ¿Qué conclusión sacaría y por qué sería engañosa?", "Compare pre entre los grupos con un ANOVA."]),
    dict(carpeta="26_manova", archivo="liderazgo_equipos_manova.sav", datos=D.manova, procedimiento="manova", tema="Modelo lineal general",
         titulo="MANOVA: estilos de liderazgo y tres indicadores de desempeño",
         corta="150 equipos con tres estilos de liderazgo: productividad, satisfacción y ausentismo a la vez. Lambda de Wilks, Pillai y pruebas univariadas con Bonferroni.",
         caso=["Se compararon 150 equipos de trabajo según el estilo de liderazgo de su jefe (transaccional, transformacional o laissez-faire) en tres indicadores: productividad, satisfacción y ausentismo."],
         pasos=[ABRIR.format(t="MANOVA"), "O: Analizar → Modelo lineal general → MANOVA. Dependientes: productividad, satisfaccion y ausentismo; factor: liderazgo. Aceptar."],
         corridas=[("principal", "manova", dict(dependientes=["productividad", "satisfaccion", "ausentismo"], factor="liderazgo"))],
         interpretar=_i_manova, apa=_apa_manova,
         practica=["Corra el ANOVA de un factor con Tukey para la satisfacción. ¿Qué estilos difieren?", "¿Por qué no basta con hacer tres ANOVA desde el principio?"]),
    dict(carpeta="27_correlaciones_pearson", archivo="habitos_estudio.sav", datos=D.correlaciones, procedimiento="correlaciones", tema="Correlaciones",
         titulo="Correlaciones de Pearson: hábitos de estudio y nota",
         corta="100 estudiantes: horas de estudio, sueño y redes sociales frente a la nota. Matriz de correlaciones y cómo leer la magnitud.",
         caso=["Un docente quiere saber qué hábitos se relacionan con la nota de sus 100 estudiantes: horas de estudio a la semana, horas de sueño por noche y horas en redes sociales."],
         pasos=[ABRIR.format(t="Correlaciones de Pearson"), "O: Analizar → Correlaciones → Correlaciones bivariadas. Pase horas_estudio, horas_sueno, horas_redes y nota. Método: Pearson. Aceptar."],
         corridas=[("principal", "correlaciones", dict(variables=["horas_estudio", "horas_sueno", "horas_redes", "nota"]))],
         interpretar=_i_corr, apa=_apa_corr,
         practica=["Cambie el método a Spearman. ¿Cambian mucho los coeficientes?", "Haga el diagrama de dispersión de horas_estudio y nota (Analizar → Estadísticos descriptivos → Diagrama de dispersión)."]),
    dict(carpeta="28_correlacion_parcial", archivo="publicidad_ventas_tamano.sav", datos=D.parciales, procedimiento="correlaciones_parciales", tema="Correlaciones",
         titulo="Correlación parcial: ¿la publicidad se relaciona con las ventas o es el tamaño de la empresa?",
         corta="80 empresas: publicidad y ventas muy correlacionadas, hasta que se controla el tamaño. Correlación espuria y correlación parcial.",
         caso=["Un estudio encontró que las empresas que más gastan en publicidad son las que más venden. Pero las empresas grandes gastan más en todo. ¿La relación se mantiene al comparar empresas del mismo tamaño?"],
         pasos=["Abra la base desde Ejemplos resueltos.", "Primero, Analizar → Correlaciones → Correlaciones bivariadas con publicidad, ventas y empleados.",
                "Luego, Analizar → Correlaciones → Correlaciones parciales. Variables: publicidad y ventas; control: empleados. Aceptar."],
         corridas=[("cero", "correlaciones", dict(variables=["publicidad", "ventas", "empleados"])),
                   ("principal", "correlaciones_parciales", dict(variables=["publicidad", "ventas"], controles=["empleados"]))],
         titulos_corridas={"cero": "Primero: correlaciones sin controlar nada", "principal": "Después: correlación parcial controlando el tamaño"},
         interpretar=_i_parc, apa=_apa_parc,
         practica=["Corra una regresión de ventas sobre publicidad y empleados. ¿Qué pasa con el coeficiente de publicidad?", "Piense otro ejemplo de correlación espuria en su campo."]),
    dict(carpeta="29_regresion_ordinal", archivo="satisfaccion_ordinal.sav", datos=D.ordinal, procedimiento="regresion_ordinal", tema="Regresión",
         titulo="Regresión ordinal: qué explica la satisfacción de los clientes",
         corta="300 clientes: satisfacción en tres niveles ordenados según la espera y la amabilidad. Exp(B), umbrales y odds proporcionales.",
         caso=["Un centro de servicio clasificó la satisfacción de 300 clientes en tres niveles: insatisfecho, neutral y satisfecho. Se quiere saber cómo influyen los minutos de espera y la amabilidad del personal (1 a 5)."],
         pasos=[ABRIR.format(t="Regresión ordinal"), "O: Analizar → Regresión → Regresión ordinal. Dependiente: satisfaccion; independientes: espera y amabilidad. Aceptar."],
         corridas=[("principal", "regresion_ordinal", dict(dependiente="satisfaccion", independientes=["espera", "amabilidad"]))],
         interpretar=_i_ord, apa=_apa_ord,
         practica=["¿Cuánto cambia la razón de probabilidades con 10 minutos más de espera? (Eleve Exp(B) a la 10.)", "Recodifique satisfaccion en dos categorías y corra una logística binaria. ¿Qué información se pierde?"]),
    dict(carpeta="30_regresion_multinomial", archivo="medio_pago_multinomial.sav", datos=D.multinomial, procedimiento="regresion_multinomial", tema="Regresión",
         titulo="Regresión logística multinomial: preferencia por efectivo, tarjeta o billetera digital",
         corta="400 consumidores: medio de pago preferido según edad e ingreso. Categoría de referencia y Exp(B) por categoría.",
         caso=["Un banco quiere entender qué perfil prefiere cada medio de pago: efectivo, tarjeta o billetera digital. Tiene la edad y el ingreso mensual de 400 consumidores."],
         pasos=[ABRIR.format(t="Regresión logística multinomial"), "O: Analizar → Regresión → Regresión logística multinomial. Dependiente: pago; independientes: edad e ingreso. Aceptar."],
         corridas=[("principal", "regresion_multinomial", dict(dependiente="pago", independientes=["edad", "ingreso"]))],
         interpretar=_i_mn, apa=_apa_mn,
         practica=["¿Cómo compararía tarjeta con billetera digital? (Recodifique para que la primera categoría sea tarjeta.)", "Explore la edad por medio de pago con Explorar."]),
    dict(carpeta="31_analisis_discriminante", archivo="salud_financiera_empresas.sav", datos=D.discriminante, procedimiento="analisis_discriminante", tema="Clasificar",
         titulo="Análisis discriminante: clasificar empresas por su salud financiera",
         corta="150 empresas sanas, en riesgo o en dificultades, con tres razones financieras. Funciones discriminantes, centroides y tabla de clasificación.",
         caso=["Un analista de crédito tiene 150 empresas ya clasificadas como sanas, en riesgo o en dificultades, y sus razones de liquidez, endeudamiento y rentabilidad. ¿Esas razones permiten clasificar empresas nuevas?"],
         pasos=[ABRIR.format(t="Análisis discriminante"), "O: Analizar → Clasificar → Análisis discriminante. Variable de grupo: estado; variables: liquidez, endeudamiento y rentabilidad. Aceptar."],
         corridas=[("principal", "analisis_discriminante", dict(grupo="estado", variables=["liquidez", "endeudamiento", "rentabilidad"]))],
         interpretar=_i_disc, apa=_apa_disc,
         practica=["Corra el análisis sin la rentabilidad. ¿Cuánto baja el porcentaje bien clasificado?", "Compare con una regresión multinomial con las mismas variables."]),
    dict(carpeta="32_conglomerados_k_medias", archivo="clientes_tienda_en_linea.sav", datos=D.kmedias, procedimiento="conglomerados_k_medias", tema="Clasificar",
         titulo="Conglomerados de K-medias: segmentar clientes de una tienda en línea",
         corta="300 clientes: compras al año, gasto por compra y meses desde la última compra. Tres segmentos, sus perfiles y cómo guardarlos como variable.",
         caso=["Una tienda en línea quiere segmentar a sus clientes para diseñar campañas distintas. Tiene, de cada cliente, cuántas compras hizo en el año, cuánto gasta en promedio por compra y hace cuántos meses compró por última vez."],
         pasos=[ABRIR.format(t="Conglomerados de K-medias"), "O: Analizar → Clasificar → Conglomerados de K-medias. Variables: compras, gasto y meses; número de conglomerados: 3; tipificar: sí; guardar como: segmento. Aceptar."],
         corridas=[("principal", "conglomerados_k_medias", dict(variables=["compras", "gasto", "meses"], k=3, guardar_como="segmento"))],
         interpretar=_i_km, apa=_apa_km,
         practica=["Ponga etiquetas de valor a segmento (Vista de variables): 1 = Ocasional, 2 = Regular, 3 = Alto valor.", "Pruebe con 4 conglomerados. ¿Aparece un segmento nuevo con sentido?"]),
    dict(carpeta="33_conglomerados_jerarquico", archivo="indicadores_municipios.sav", datos=D.jerarquico, procedimiento="conglomerados_jerarquico", tema="Clasificar",
         titulo="Conglomerados jerárquicos: municipios con indicadores sociales parecidos",
         corta="30 municipios con cuatro indicadores sociales. Método de Ward, historial de fusiones, dendrograma y cuántos grupos dejar.",
         caso=["Una gobernación quiere agrupar 30 municipios según su pobreza, cobertura en salud, acceso a internet y desempleo, para diseñar programas distintos para cada grupo."],
         pasos=[ABRIR.format(t="Conglomerados jerárquicos"), "O: Analizar → Clasificar → Conglomerados jerárquicos. Variables: pobreza, cobertura_salud, internet y desempleo; método: Ward; tipificar: sí. Aceptar."],
         corridas=[("principal", "conglomerados_jerarquico", dict(variables=["pobreza", "cobertura_salud", "internet", "desempleo"]))],
         interpretar=_i_jer, apa=_apa_jer,
         practica=["Corra K-medias con k = 3 y compare los grupos.", "Mire en el dendrograma de la app qué municipios se unen primero."]),
    dict(carpeta="34_serie_tiempo_holt_winters", archivo="ventas_mensuales.sav", datos=D.serie, procedimiento="serie_tiempo", tema="Pronósticos",
         titulo="Serie de tiempo: pronóstico de ventas mensuales con Holt-Winters",
         corta="Ventas mensuales de 2021 a 2025 con tendencia y picos en diciembre. Holt-Winters con estacionalidad de 12 meses, MAPE y pronóstico de 2026.",
         caso=["Una cadena de tiendas tiene sus ventas mensuales de enero de 2021 a diciembre de 2025 y necesita pronosticar 2026 para planear compras e inventario."],
         pasos=[ABRIR.format(t="Serie de tiempo"), "O: Analizar → Pronósticos → Serie de tiempo. Variable: ventas; periodo estacional: 12; periodos que se pronostican: 12. Aceptar. (Las filas deben estar en orden cronológico.)"],
         corridas=[("principal", "serie_tiempo", dict(variable="ventas", periodo=12, pronosticos=12))],
         interpretar=_i_serie, apa=_apa_serie,
         practica=["Corra el modelo sin estacionalidad (periodo 0). ¿Cuánto empeora el MAPE?", "Quite los últimos 12 meses (Seleccionar casos), pronostique 2025 y compare con lo observado."]),
    dict(carpeta="35_bayes_prueba_fraude", archivo=None, datos=None, procedimiento="bayes_prueba", tema="Bayes y simulación",
         titulo="Teorema de Bayes: ¿qué tan confiable es una alerta de fraude?",
         corta="Una prueba detecta el 95 % de los fraudes y se equivoca en el 3 % de las transacciones legítimas. Si marca una, ¿qué probabilidad hay de que sea fraude? Calculadora de Bayes.",
         caso=["Un banco usa un sistema que detecta el 95 % de las transacciones fraudulentas (sensibilidad) y marca por error el 3 % de las legítimas (especificidad del 97 %). El 2 % de las transacciones son fraude. "
               "Si el sistema marca una transacción, ¿qué tan probable es que de verdad sea fraude?"],
         entradas=[("Probabilidad previa o prevalencia (%)", "2"), ("Sensibilidad (%)", "95"), ("Especificidad (%)", "97"), ("Población de referencia", "10000")],
         pasos=["Archivo → Ejemplos resueltos → «Teorema de Bayes» → Abrir la calculadora con los datos del caso. (No necesita abrir una base.)",
                "O: Analizar → Bayes y simulación → Teorema de Bayes: una prueba. Escriba los valores de la tabla y pulse Aceptar."],
         corridas=[("principal", "bayes_prueba", dict(prevalencia=2, sensibilidad=95, especificidad=97, poblacion=10000))],
         interpretar=_i_bayes, apa=_apa_bayes,
         practica=["¿Qué pasa con el valor predictivo positivo si el fraude fuera del 10 %?", "¿Qué sube más el valor predictivo positivo: mejorar la sensibilidad al 99 % o la especificidad al 99 %?"]),
    dict(carpeta="36_bayes_varias_hipotesis", archivo=None, datos=None, procedimiento="bayes_hipotesis", tema="Bayes y simulación",
         titulo="Bayes con varias hipótesis: ¿de qué proveedor viene la pieza defectuosa?",
         corta="Tres proveedores con distinta participación y tasa de defectos. Aparece una pieza defectuosa: actualización bayesiana de la probabilidad de cada uno.",
         caso=["Una fábrica compra la misma pieza a tres proveedores: A entrega el 50 %, B el 30 % y C el 20 %. Sus tasas de defectos son 2 %, 3 % y 6 %. Aparece una pieza defectuosa sin marca de origen. ¿De qué proveedor viene, con mayor probabilidad?"],
         entradas=[("Hipótesis (nombre; previa %; probabilidad de la evidencia %)", "Proveedor A; 50; 2\nProveedor B; 30; 3\nProveedor C; 20; 6")],
         pasos=["Archivo → Ejemplos resueltos → «Bayes con varias hipótesis» → Abrir la calculadora con los datos del caso.",
                "O: Analizar → Bayes y simulación → Teorema de Bayes: varias hipótesis. Escriba una línea por proveedor como en la tabla y pulse Aceptar."],
         corridas=[("principal", "bayes_hipotesis", dict(hipotesis="Proveedor A; 50; 2\nProveedor B; 30; 3\nProveedor C; 20; 6"))],
         interpretar=_i_bh, apa=_apa_bh,
         practica=["Aparece una segunda pieza defectuosa del mismo lote: use las posteriores como nuevas previas y repita. ¿Cómo cambia la probabilidad de C?",
                   "¿Con qué tasa de defectos de A sería A el más probable?"]),
    dict(carpeta="37_montecarlo_vpn_proyecto", archivo=None, datos=None, procedimiento="montecarlo", tema="Bayes y simulación",
         titulo="Simulación de Montecarlo: el riesgo de un proyecto de inversión (VPN)",
         corta="Proyecto de 500 millones a cinco años con flujo incierto. 10,000 simulaciones del VPN, probabilidad de pérdida y análisis de sensibilidad.",
         caso=["Una empresa evalúa una inversión de 500 millones de pesos que dará flujos durante cinco años. El flujo del primer año es incierto: lo más probable son 140 millones, pero puede ir de 95 a 175. "
               "Los flujos crecen cada año un 3 % en promedio (con una desviación de 2 puntos), y la tasa de descuento es 12 %. ¿Qué tan probable es perder dinero?"],
         entradas=[("Modelo", MC_MODELO), ("Iteraciones", "10000"), ("Semilla", "2026"), ("Umbral", "0")],
         pasos=["Archivo → Ejemplos resueltos → «Simulación de Montecarlo» → Abrir la calculadora con los datos del caso.",
                "O: Analizar → Bayes y simulación → Simulación de Montecarlo. Copie el modelo de la tabla (una variable por línea; la última es el resultado), deje 10,000 iteraciones y semilla 2026, umbral 0. Aceptar."],
         corridas=[("principal", "montecarlo", dict(modelo=MC_MODELO, iteraciones=10000, semilla=2026, umbral="0"))],
         interpretar=_i_mc_sim, apa=_apa_mc_sim,
         practica=["Cambie la tasa de descuento a 10 %. ¿Cuánto baja la probabilidad de pérdida?", "Cambie la semilla. ¿Cambian mucho los resultados? ¿Por qué no?"]),
    dict(carpeta="38_validez_v_aiken_planilla", archivo="jueces_claridad_planilla.sav", datos=D.validez_planilla, procedimiento="validez_contenido", tema="Escala",
         titulo="Validez de contenido con la V de Aiken: planilla de jueces (un ítem por fila)",
         corta="10 jueces califican la claridad de 12 ítems de 1 a 5, en formato de planilla (un ítem por fila, un juez por columna). V de Aiken con intervalo de confianza.",
         caso=["Un investigador envió su cuestionario a 10 jueces, que calificaron la claridad de cada ítem de 1 (nada claro) a 5 (muy claro). Las respuestas llegaron en una planilla de Excel: una fila por ítem y una columna por juez."],
         pasos=[ABRIR.format(t="Validez de contenido con la V de Aiken"),
                "O: Analizar → Escala → Validez de contenido. Cómo están los datos: «Cada caso es un ítem; cada variable, un juez». Pase juez01 a juez10; nombre del ítem: item; índices: V de Aiken. Aceptar."],
         corridas=[("principal", "validez_contenido", dict(variables=[f"juez{j:02d}" for j in range(1, 11)], disposicion="items_filas", variable_item="item", indices="aiken"))],
         interpretar=_i_aiken, apa=_apa_aiken,
         practica=["Cambie los índices a «Todos». Con 10 jueces, ¿qué ítems conserva Lawshe?", "Si su escala fuera de 1 a 4, ¿qué escribiría en mínimo y máximo de la escala?"]),
    dict(carpeta="39_analisis_factorial_confirmatorio", archivo="liderazgo_jefe_afc.sav", datos=D1.factorial, procedimiento="sem", tema="SEM", modelo=CFA,
         titulo="Análisis factorial confirmatorio: validar las tres dimensiones de un cuestionario",
         corta="300 empleados, 9 preguntas sobre su jefe: se confirma la estructura de tres factores. Ajuste, cargas, confiabilidad compuesta, AVE y Fornell-Larcker.",
         caso=["El análisis factorial exploratorio del ejemplo 10 sugirió que el cuestionario de liderazgo mide tres dimensiones: comunicación, apoyo y exigencia. Ahora se pone a prueba esa estructura con un análisis factorial confirmatorio."],
         pasos=["Archivo → Ejemplos resueltos → «Análisis factorial confirmatorio» → Abrir la base y el modelo. El modelo queda dibujado en el lienzo.",
                "O: SEM → Construir un modelo → Modo avanzado, y escriba la sintaxis de abajo (solo medición, sin regresiones). Pulse Estimar."],
         sintaxis=CFA,
         corridas=[("principal", "sem", dict(sintaxis=CFA))],
         omitir=["Varianzas y covarianzas"],
         interpretar=_i_cfa, apa=_apa_cfa,
         practica=["Estime un modelo de un solo factor con las nueve preguntas. ¿Cuánto empeora el ajuste?", "Calcule el alfa de Cronbach de cada dimensión y compárelo con la confiabilidad compuesta."]),
    dict(carpeta="40_pls_sem_moderacion_pendientes_simples", archivo="capacitacion_autonomia.sav", datos=D.sem_moderacion, procedimiento="sem", tema="SEM", modelo=MODERACION,
         parametros=dict(estimador="PLS"),
         titulo="PLS-SEM con moderación: ¿la capacitación rinde más cuando hay autonomía?",
         corta="320 empleados: la capacitación mejora el desempeño y la autonomía cambia ese efecto. PLS-SEM con remuestreo, HTMT, interacción y gráfico de pendientes simples.",
         caso=["Una cadena de tiendas invierte en capacitar a sus empleados y quiere saber si esa inversión mejora el desempeño. La gerencia sospecha algo más: "
               "que la capacitación solo rinde de verdad cuando el empleado tiene autonomía para aplicar lo aprendido. Eso es una moderación: el efecto de una causa cambia según el nivel de otra variable.",
               "Se encuestó a 320 empleados con nueve preguntas (1 a 7): tres de capacitación (cap1-cap3), tres de autonomía (aut1-aut3) y tres de desempeño (des1-des3)."],
         pasos=["Archivo → Ejemplos resueltos → «PLS-SEM con moderación» → Abrir la base y el modelo. El modelo queda dibujado en el lienzo y el estimador en PLS-SEM.",
                "Si prefiere construirlo usted: SEM → Construir un modelo. En el asistente, cree los tres conceptos, las dos relaciones hacia el desempeño y marque la moderación «capacitacion × autonomia»; "
                "o en «Modo avanzado» escriba la sintaxis de abajo. La interacción se escribe con dos puntos: capacitacion:autonomia.",
                "Estimador: Mínimos cuadrados parciales (PLS-SEM). Remuestreos: 1,000. Pulse «Estimar el modelo completo».",
                "Cierre la ventana del modelo y baje en los resultados hasta «Moderación (pendientes simples)»: debajo de la tabla está el gráfico."],
         sintaxis=MODERACION,
         corridas=[("principal", "sem", dict(sintaxis=MODERACION, estimador="PLS", replicas=1000))],
         omitir=["Cargas cruzadas", "Validez discriminante (criterio de Fornell-Larcker)"],
         interpretar=_i_mod, apa=_apa_mod,
         practica=["Quite la interacción (deje desempeno ~ capacitacion + autonomia) y estime de nuevo. ¿Cuánto baja el R cuadrado?",
                   "Cambie el estimador a máxima verosimilitud con la interacción puesta. ¿Qué le dice la app y por qué?",
                   "Suba los remuestreos a 5,000. ¿Cambian los coeficientes? ¿Y los intervalos?"]),
    dict(carpeta="41_sem_comparacion_grupos_invarianza_medias", archivo="compromiso_dos_paises.sav", datos=D.sem_multigrupo, procedimiento="sem", tema="SEM", modelo=MULTIGRUPO,
         parametros=dict(estimador="ML", grupo="pais"),
         titulo="Comparar grupos en un SEM: invarianza de medida, invarianza parcial y medias latentes",
         corta="420 empleados de Colombia y Perú: ¿el cuestionario mide lo mismo en los dos países? Invarianza por niveles, una pregunta que se comporta distinto (invarianza parcial) "
               "y comparación de los promedios de los conceptos.",
         caso=["Una empresa con sedes en Colombia (220 empleados) y Perú (200) aplicó el mismo cuestionario en los dos países: tres preguntas sobre el apoyo del jefe (apo1-apo3), "
               "tres sobre el compromiso (com1-com3) y tres sobre la intención de permanecer (per1-per3), de 1 a 7.",
               "Recursos Humanos quiere saber dos cosas: si el apoyo, el compromiso y la permanencia son más altos en un país que en el otro, y si las relaciones entre ellos son iguales. "
               "Antes de responder hay que comprobar que el cuestionario mide lo mismo en los dos países: eso es la invarianza de medida."],
         pasos=["Archivo → Ejemplos resueltos → «Comparar grupos en un SEM» → Abrir la base y el modelo. El modelo queda dibujado en el lienzo y «Comparar grupos» en la variable pais.",
                "Si prefiere construirlo usted: SEM → Construir un modelo, cree los tres conceptos y las tres relaciones (o escriba la sintaxis de abajo en «Modo avanzado») "
                "y en «Comparar grupos (opcional)» elija pais.",
                "Estimador: máxima verosimilitud (ML). Pulse «Estimar el modelo completo».",
                "Cierre la ventana del modelo. Los resultados empiezan por la comparación entre grupos: invarianza de medida, lo que se dejó libre, medias latentes, cargas por grupo y relaciones por grupo. "
                "Después siguen los resultados con todos los casos juntos."],
         sintaxis=MULTIGRUPO,
         corridas=[("principal", "sem", dict(sintaxis=MULTIGRUPO, estimador="ML", grupo="pais"))],
         omitir=["Varianzas y covarianzas", "Modelo de medición (cargas)", "Índices de modificación", "Confiabilidad y validez convergente", "Validez discriminante", "R cuadrado", "Efectos indirectos"],
         interpretar=_i_mg, apa=_apa_mg,
         practica=["Calcule el promedio simple de com1, com2 y com3 (con «Calcular variable») y compárelo entre países con una prueba t. ¿Por qué da una diferencia mayor que la media latente?",
                   "Quite com2 del modelo y estime de nuevo con los grupos. ¿Se sostiene ahora la invarianza escalar completa?",
                   "Cambie el estimador a PLS-SEM con los mismos grupos. ¿Qué dice el procedimiento MICOM sobre la igualdad de medias del compromiso?"]),
    dict(carpeta="42_pls_sem_mediacion_ajuste_srmr", archivo="lealtad_ferreterias.sav", datos=D.sem_mediacion_pls, procedimiento="sem", tema="SEM", modelo=MEDIACION_PLS,
         parametros=dict(estimador="PLS"),
         titulo="PLS-SEM con mediación y ajuste global: ¿la satisfacción lleva a la lealtad?",
         corta="300 clientes de ferreterías: la calidad del servicio y el precio justo aumentan la satisfacción, y esta la lealtad. PLS-SEM con remuestreo, efectos indirectos y SRMR del modelo saturado y del estimado.",
         caso=["Una cadena de ferreterías quiere clientes que vuelvan. Cree que la calidad del servicio y unos precios justos consiguen clientes fieles, pero no de forma directa: "
               "primero dejan al cliente satisfecho, y es la satisfacción la que lo hace volver. Eso es una mediación: una causa actúa a través de otra variable.",
               "Se encuestó a 300 clientes con doce preguntas (1 a 7): tres de calidad del servicio (cal1-cal3), tres de precio justo (pre1-pre3), tres de satisfacción (sat1-sat3) y tres de lealtad (lea1-lea3).",
               "Además de las rutas, interesa saber si el modelo dibujado reproduce bien los datos. Para eso PLS-SEM tiene un índice de ajuste global, el SRMR."],
         pasos=["Archivo → Ejemplos resueltos → «PLS-SEM con mediación y ajuste global» → Abrir la base y el modelo. El modelo queda dibujado en el lienzo y el estimador en PLS-SEM.",
                "Si prefiere construirlo usted: SEM → Construir un modelo. En el asistente, cree los cuatro conceptos y las tres relaciones (calidad y precio hacia satisfacción; satisfacción hacia lealtad); "
                "o en «Modo avanzado» escriba la sintaxis de abajo.",
                "Estimador: Mínimos cuadrados parciales (PLS-SEM). Remuestreos: 1,000. Pulse «Estimar el modelo completo».",
                "Cierre la ventana del modelo y lea los resultados en orden: medición, rutas, R cuadrado, efectos indirectos y, al final, «Ajuste global del modelo»."],
         sintaxis=MEDIACION_PLS,
         corridas=[("principal", "sem", dict(sintaxis=MEDIACION_PLS, estimador="PLS", replicas=1000))],
         omitir=["Cargas cruzadas", "Validez discriminante (criterio de Fornell-Larcker)"],
         interpretar=_i_medpls, apa=_apa_medpls,
         practica=["Añada la flecha directa de la calidad a la lealtad (lealtad ~ satisfaccion + calidad) y estime de nuevo. ¿Es significativa? ¿Cambia el SRMR del modelo estimado?",
                   "Quite la flecha del precio a la satisfacción y estime de nuevo. ¿Qué pasa con el SRMR del modelo estimado frente al saturado, y qué le dice la nota de la tabla?",
                   "Estime el mismo modelo por máxima verosimilitud. Compare el SRMR con el de PLS-SEM y mire qué otros índices aparecen."]),
]
