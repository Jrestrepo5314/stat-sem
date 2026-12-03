// Definición declarativa de cada cuadro de diálogo de análisis.
// El componente DialogoAnalisis dibuja los campos a partir de esto y arma los parámetros
// con las mismas claves que esperan las funciones de backend/app/analisis.

export type TipoCampo = 'variables' | 'variable' | 'numero' | 'texto' | 'textolargo' | 'select' | 'check' | 'checks' | 'pares' | 'base'

export interface Campo {
  clave: string
  etiqueta: string
  tipo: TipoCampo
  requerido?: boolean
  numerica?: boolean            // solo admite variables numéricas
  opciones?: { valor: string; etiqueta: string }[]
  porDefecto?: unknown
  ayuda?: string
  filas?: number                // alto de un campo de texto largo
}

/** Lo que el cuadro de diálogo le explica al usuario antes de que elija variables. */
export interface Guia {
  para: string
  como: string
  ejemplo?: string
  lectura?: string
}

export interface Procedimiento {
  clave: string
  titulo: string
  menu: string
  campos: Campo[]
  guia?: Guia
  sinDatos?: boolean            // calculadora: se puede usar sin una base de datos abierta
  transforma?: boolean          // cambia la base (menú Datos), no produce un análisis
}

export const PROCEDIMIENTOS: Procedimiento[] = [
  {
    clave: 'frecuencias', titulo: 'Frecuencias', menu: 'Estadísticos descriptivos',
    guia: { para: 'Contar cuántos casos hay en cada categoría, con sus porcentajes.', como: 'Variables categóricas u ordinales (sector, tamaño, sí/no). Puede pasar varias.', lectura: 'Mire el porcentaje válido: deja por fuera los casos sin dato.' },
    campos: [{ clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true }],
  },
  {
    clave: 'descriptivos', titulo: 'Descriptivos', menu: 'Estadísticos descriptivos',
    guia: { para: 'Resumir variables numéricas en una sola tabla: media, desviación, mínimo, máximo, asimetría y curtosis.', como: 'Variables numéricas (ventas, empleados, puntajes). En variables de códigos (sector, sí/no) la media no significa nada.', lectura: 'Asimetría y curtosis cerca de cero indican una forma parecida a la normal. Su error típico solo depende del número de casos: por eso es igual en todas las variables con el mismo N.' },
    campos: [{ clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true }],
  },
  {
    clave: 'explorar', titulo: 'Explorar', menu: 'Estadísticos descriptivos',
    guia: { para: 'Examinar a fondo una variable numérica antes de analizarla: intervalo de confianza de la media, percentiles, atípicos y prueba de normalidad.', como: 'En «dependientes», la variable numérica. En «factores» (opcional), una variable de grupos para repetir todo por cada grupo.', ejemplo: 'ventas en dependientes y tamaño de la empresa en factores.', lectura: 'Shapiro-Wilk con Sig. menor que 0.05: la variable no es normal; use una prueba no paramétrica o transforme la variable.' },
    campos: [
      { clave: 'variables', etiqueta: 'Lista de dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Lista de factores (opcional)', tipo: 'variable' },
    ],
  },
  {
    clave: 'graficos', titulo: 'Gráficos (histograma, caja y Q-Q)', menu: 'Estadísticos descriptivos',
    guia: { para: 'Ver la forma de una variable numérica: histograma con la curva normal, diagrama de caja con los valores atípicos y gráfico Q-Q.', como: 'Una o varias variables numéricas. Si pone un factor, el diagrama de caja compara los grupos.', ejemplo: 'ventas y ln_ventas juntas, para ver cómo el logaritmo corrige la asimetría.', lectura: 'En el Q-Q, los puntos sobre la recta indican normalidad. Los círculos de la caja son valores atípicos.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'tipos', etiqueta: 'Gráficos', tipo: 'checks', porDefecto: ['histograma', 'caja', 'qq'],
        opciones: [{ valor: 'histograma', etiqueta: 'Histograma con curva normal' }, { valor: 'caja', etiqueta: 'Diagrama de caja' }, { valor: 'qq', etiqueta: 'Q-Q normal' }] },
      { clave: 'factor', etiqueta: 'Factor para comparar cajas (opcional)', tipo: 'variable' },
    ],
  },
  {
    clave: 'barras', titulo: 'Gráfico de barras', menu: 'Estadísticos descriptivos',
    guia: { para: 'Ver cuántos casos hay en cada categoría.', como: 'Una variable categórica u ordinal (sector, tamaño, sí/no).', ejemplo: 'sector económico.', lectura: 'Cada barra lleva su número de casos y su porcentaje.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable', tipo: 'variable', requerido: true },
    ],
  },
  {
    clave: 'dispersion', titulo: 'Diagrama de dispersión', menu: 'Estadísticos descriptivos',
    guia: { para: 'Ver la relación entre dos variables numéricas antes de calcular una correlación o una regresión.', como: 'La variable que explica en el eje X y la explicada en el eje Y.', ejemplo: 'empleados en X y ventas en Y.', lectura: 'Si la nube sube o baja siguiendo la recta, hay relación lineal. Una curva o un punto muy apartado avisan de que la correlación puede engañar.' },
    campos: [
      { clave: 'x', etiqueta: 'Eje X (la que explica)', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'y', etiqueta: 'Eje Y (la explicada)', tipo: 'variable', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'tablas_cruzadas', titulo: 'Tablas cruzadas', menu: 'Estadísticos descriptivos',
    guia: { para: 'Saber si dos variables categóricas están relacionadas.', como: 'Una variable categórica en filas y otra en columnas. Marque los porcentajes que quiera ver.', ejemplo: 'sector en filas y ¿vende en línea? en columnas.', lectura: 'Chi-cuadrado con Sig. menor que 0.05: hay relación. La V de Cramér dice qué tan fuerte es (0.1 débil, 0.3 moderada, 0.5 fuerte).' },
    campos: [
      { clave: 'filas', etiqueta: 'Filas', tipo: 'variable', requerido: true },
      { clave: 'columnas', etiqueta: 'Columnas', tipo: 'variable', requerido: true },
      { clave: 'porcentajes', etiqueta: 'Porcentajes', tipo: 'checks', porDefecto: [],
        opciones: [{ valor: 'fila', etiqueta: 'Fila' }, { valor: 'columna', etiqueta: 'Columna' }, { valor: 'total', etiqueta: 'Total' }] },
      { clave: 'chi2', etiqueta: 'Chi-cuadrado y medidas de asociación', tipo: 'check', porDefecto: true },
    ],
  },
  {
    clave: 't_una_muestra', titulo: 'Prueba T para una muestra', menu: 'Comparar medias',
    guia: { para: 'Comparar el promedio de una variable con un valor de referencia (una meta, un estándar, un valor histórico).', como: 'La variable numérica y, en «valor de prueba», el número con el que la compara.', ejemplo: 'satisfacción frente a un estándar de 4.', lectura: 'Sig. menor que 0.05: el promedio difiere del valor de referencia. La d de Cohen dice si la diferencia es pequeña, mediana o grande.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables para contrastar', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'valor_prueba', etiqueta: 'Valor de prueba', tipo: 'numero', porDefecto: 0 },
    ],
  },
  {
    clave: 't_independientes', titulo: 'Prueba T para muestras independientes', menu: 'Comparar medias',
    guia: { para: 'Comparar el promedio de una variable numérica entre dos grupos de casos distintos.', como: 'La variable numérica, la variable que forma los grupos y los dos códigos que quiere comparar, tal como están en los datos.', ejemplo: 'madurez digital entre las empresas que venden en línea (1) y las que no (2).', lectura: 'Mire primero Levene: si su Sig. es mayor que 0.05 lea la fila «varianzas iguales»; si no, la otra. Luego la Sig. de la t y la d de Cohen.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables para contrastar', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'grupo', etiqueta: 'Variable de agrupación', tipo: 'variable', requerido: true },
      { clave: 'grupo1', etiqueta: 'Grupo 1 (valor)', tipo: 'texto', requerido: true, ayuda: 'Escriba el valor tal como está en los datos, p. ej. 1' },
      { clave: 'grupo2', etiqueta: 'Grupo 2 (valor)', tipo: 'texto', requerido: true },
      { clave: 'levene_mediana', etiqueta: 'Levene también centrado en la mediana (Brown-Forsythe)', tipo: 'check', porDefecto: false,
        ayuda: 'Más robusto si la variable es asimétrica; es el que calcula R' },
    ],
  },
  {
    clave: 't_pareadas', titulo: 'Prueba T para muestras relacionadas', menu: 'Comparar medias',
    guia: { para: 'Comparar dos mediciones de los mismos casos: antes y después, o dos condiciones.', como: 'Marque las dos variables y páselas como un par. Las dos deben estar en la misma escala.', ejemplo: 'puntaje antes y puntaje después de una capacitación.', lectura: 'Sig. menor que 0.05: el promedio cambió entre las dos mediciones.' },
    campos: [{ clave: 'pares', etiqueta: 'Variables emparejadas', tipo: 'pares', requerido: true, numerica: true }],
  },
  {
    clave: 'medias_por_grupo', titulo: 'Medias por grupos', menu: 'Comparar medias',
    guia: { para: 'Resumir una variable numérica dentro de cada grupo: media, mediana, desviación, mínimo y máximo.', como: 'La variable numérica en dependientes y la variable de grupos en factor.', ejemplo: 'ventas por sector económico.', lectura: 'Eta cuadrado dice cuánto de la variación se explica por el grupo. Para saber qué grupos difieren entre sí use el ANOVA de un factor.' },
    campos: [
      { clave: 'dependientes', etiqueta: 'Lista de dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Variable de agrupación', tipo: 'variable', requerido: true },
    ],
  },
  {
    clave: 'anova_un_factor', titulo: 'ANOVA de un factor', menu: 'Comparar medias',
    guia: { para: 'Comparar el promedio de una variable numérica entre tres o más grupos.', como: 'La variable numérica en dependientes y la variable de grupos en factor.', ejemplo: 'madurez digital por tamaño de la empresa (micro, pequeña, mediana).', lectura: 'Si la Sig. del ANOVA es menor que 0,05, al menos un grupo difiere: la tabla de Tukey dice cuáles. Eta cuadrado mide el tamaño del efecto.' },
    campos: [
      { clave: 'dependientes', etiqueta: 'Lista de dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Factor', tipo: 'variable', requerido: true },
      { clave: 'post_hoc', etiqueta: 'Comparaciones post hoc (Tukey HSD)', tipo: 'check', porDefecto: true },
      { clave: 'bonferroni', etiqueta: 'Comparaciones post hoc de Bonferroni', tipo: 'check', porDefecto: false },
      { clave: 'levene_mediana', etiqueta: 'Levene también centrado en la mediana (Brown-Forsythe)', tipo: 'check', porDefecto: false,
        ayuda: 'Más robusto si la variable es asimétrica; es el que calcula R' },
    ],
  },
  {
    clave: 'anova_dos_factores', titulo: 'ANOVA de dos factores (factorial o en bloques)', menu: 'Modelo lineal general',
    guia: { para: 'Estudiar dos factores a la vez sobre una variable numérica. Con interacción es el diseño factorial; sin ella, el diseño en bloques.', como: 'La variable numérica y los dos factores. Para un diseño en bloques ponga el bloque como segundo factor y desmarque la interacción.', ejemplo: 'ventas por empaque y por mercado (factorial); o rendimiento por programa, con la región como bloque.', lectura: 'Empiece por la interacción: si es significativa, el efecto de un factor depende del otro. Eta cuadrado parcial: 0.01 pequeño, 0.06 mediano, 0.14 grande.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Variable dependiente', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'factor_a', etiqueta: 'Primer factor (tratamiento)', tipo: 'variable', requerido: true },
      { clave: 'factor_b', etiqueta: 'Segundo factor (o bloque)', tipo: 'variable', requerido: true },
      { clave: 'interaccion', etiqueta: 'Incluir la interacción entre los dos factores', tipo: 'check', porDefecto: true,
        ayuda: 'Desmárquela en un diseño en bloques o si solo hay un caso por combinación' },
      { clave: 'post_hoc', etiqueta: 'Comparaciones post hoc (Tukey HSD)', tipo: 'check', porDefecto: true },
    ],
  },
  {
    clave: 'proporcion_una_muestra', titulo: 'Prueba para una proporción', menu: 'Comparar medias',
    guia: { para: 'Comparar un porcentaje observado con un valor de referencia.', como: 'La variable, el código de la categoría que le interesa y la proporción de referencia entre 0 y 1 (0.5 es 50 %).', ejemplo: '¿la proporción de empresas que venden en línea (código 1) difiere de 0.5?', lectura: 'Sig. menor que 0.05: la proporción difiere de la referencia. Con muestras pequeñas lea la binomial exacta y el intervalo de Wilson.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable', tipo: 'variable', requerido: true },
      { clave: 'valor_exito', etiqueta: 'Categoría de interés (valor)', tipo: 'texto', requerido: true, ayuda: 'Escriba el valor tal como está en los datos, p. ej. 1' },
      { clave: 'proporcion_prueba', etiqueta: 'Proporción de prueba (entre 0 y 1)', tipo: 'numero', porDefecto: 0.5 },
    ],
  },
  {
    clave: 'anova_medidas_repetidas', titulo: 'ANOVA de medidas repetidas', menu: 'Modelo lineal general',
    guia: { para: 'Comparar tres o más mediciones de los mismos casos (antes, durante y después), o dos o más condiciones aplicadas a las mismas personas.', como: 'Las variables de las mediciones, en orden. Todas en la misma escala.', ejemplo: 'satisfacción al inicio, a los tres meses y a los seis.', lectura: 'Mire primero Mauchly: si su Sig. es menor que 0.05, lea la fila de Greenhouse-Geisser. Las comparaciones por pares dicen entre qué mediciones hubo cambio.' },
    campos: [
      { clave: 'variables', etiqueta: 'Mediciones (en orden)', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'post_hoc', etiqueta: 'Comparaciones por pares (Bonferroni)', tipo: 'check', porDefecto: true },
    ],
  },
  {
    clave: 'ancova', titulo: 'ANCOVA (con covariables)', menu: 'Modelo lineal general',
    guia: { para: 'Comparar grupos descontando el efecto de una variable que no interesa pero influye (la edad, la experiencia, una medición previa).', como: 'La variable numérica que se compara, el factor que forma los grupos y una o más covariables numéricas.', ejemplo: 'ventas por sector, descontando el número de empleados.', lectura: 'Mire primero la homogeneidad de las pendientes (debe dar Sig. mayor que 0.05). Luego compare las medias AJUSTADAS, no las observadas.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Variable dependiente', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Factor (grupos)', tipo: 'variable', requerido: true },
      { clave: 'covariables', etiqueta: 'Covariables', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'manova', titulo: 'MANOVA (varias dependientes)', menu: 'Modelo lineal general',
    guia: { para: 'Comparar grupos en varias variables a la vez, en una sola prueba.', como: 'Dos o más variables dependientes numéricas y el factor que forma los grupos.', ejemplo: 'ventas, madurez digital y satisfacción por tamaño de la empresa.', lectura: 'Si el contraste multivariado es significativo (lea la traza de Pillai), las pruebas univariadas dicen en qué variables difieren los grupos.' },
    campos: [
      { clave: 'dependientes', etiqueta: 'Variables dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Factor (grupos)', tipo: 'variable', requerido: true },
    ],
  },
  {
    clave: 'mann_whitney', titulo: 'U de Mann-Whitney (dos grupos independientes)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Comparar dos grupos independientes cuando la variable no es normal o es ordinal. Es la alternativa a la prueba T.', como: 'Igual que en la prueba T: la variable, la variable de grupos y los dos códigos.', ejemplo: 'ventas (muy asimétrica) entre las empresas que venden en línea y las que no.', lectura: 'Sig. menor que 0.05: los dos grupos difieren. El rango promedio más alto señala el grupo con valores mayores.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables para contrastar', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'grupo', etiqueta: 'Variable de agrupación', tipo: 'variable', requerido: true },
      { clave: 'grupo1', etiqueta: 'Grupo 1 (valor)', tipo: 'texto', requerido: true, ayuda: 'Escriba el valor tal como está en los datos, p. ej. 1' },
      { clave: 'grupo2', etiqueta: 'Grupo 2 (valor)', tipo: 'texto', requerido: true },
    ],
  },
  {
    clave: 'kruskal_wallis', titulo: 'H de Kruskal-Wallis (tres o más grupos)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Comparar tres o más grupos cuando la variable no es normal o es ordinal. Es la alternativa al ANOVA de un factor.', como: 'La variable en dependientes y la variable de grupos en factor.', ejemplo: 'ventas por sector económico.', lectura: 'Sig. menor que 0.05: al menos un grupo difiere de los demás.' },
    campos: [
      { clave: 'dependientes', etiqueta: 'Lista de dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Factor', tipo: 'variable', requerido: true },
    ],
  },
  {
    clave: 'wilcoxon', titulo: 'Wilcoxon (dos mediciones relacionadas)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Comparar dos mediciones de los mismos casos cuando las diferencias no son normales. Es la alternativa a la prueba T para muestras relacionadas.', como: 'Marque las dos variables y páselas como un par.', ejemplo: 'satisfacción antes y después de un cambio en el servicio.', lectura: 'Sig. menor que 0.05: hubo cambio. Los rangos positivos son los casos en que la segunda medición es mayor.' },
    campos: [{ clave: 'pares', etiqueta: 'Variables emparejadas', tipo: 'pares', requerido: true, numerica: true }],
  },
  {
    clave: 'friedman', titulo: 'Friedman (tres o más mediciones relacionadas)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Comparar tres o más mediciones de los mismos casos cuando no se puede suponer normalidad.', como: 'Tres o más variables medidas en la misma escala (por ejemplo, tres momentos).', ejemplo: 'satisfacción al inicio, a los tres meses y a los seis.', lectura: 'Sig. menor que 0.05: al menos una medición difiere. El rango promedio más alto señala la medición con valores mayores.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables (mediciones)', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'mcnemar', titulo: 'McNemar (dos mediciones de sí o no)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Saber si cambió una proporción entre dos mediciones de los mismos casos.', como: 'Dos variables con los mismos dos valores (por ejemplo, 0 y 1), medidas antes y después.', ejemplo: '¿usa pagos digitales? antes y después de una capacitación.', lectura: 'Solo cuentan los casos que cambiaron. Sig. menor que 0.05: la proporción cambió.' },
    campos: [
      { clave: 'pares', etiqueta: 'Variables emparejadas', tipo: 'pares', requerido: true },
    ],
  },
  {
    clave: 'chi_bondad', titulo: 'Chi-cuadrado de bondad de ajuste', menu: 'Pruebas no paramétricas',
    guia: { para: 'Saber si las categorías de una variable son igual de frecuentes.', como: 'Una variable categórica.', ejemplo: '¿los clientes se reparten por igual entre los cuatro sectores?', lectura: 'Sig. menor que 0.05: las frecuencias no son iguales. El residual dice qué categoría sobra o falta.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable', tipo: 'variable', requerido: true },
    ],
  },
  {
    clave: 'ks_una_muestra', titulo: 'Kolmogorov-Smirnov (normalidad)', menu: 'Pruebas no paramétricas',
    guia: { para: 'Comprobar si una variable numérica sigue una distribución normal.', como: 'Una o varias variables numéricas.', ejemplo: 'ventas y su logaritmo.', lectura: 'Sig. menor que 0.05: la variable no es normal. Con menos de 50 casos lea Shapiro-Wilk.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'correlaciones', titulo: 'Correlaciones bivariadas', menu: 'Correlaciones',
    guia: { para: 'Medir qué tan relacionadas están dos o más variables numéricas.', como: 'Dos o más variables. Pearson para variables normales; Spearman o Kendall para ordinales o asimétricas.', ejemplo: 'empleados, ventas y madurez digital.', lectura: 'El coeficiente va de −1 a 1: cerca de 0 no hay relación lineal. Una correlación no prueba que una variable cause la otra.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'metodo', etiqueta: 'Coeficiente', tipo: 'select', porDefecto: 'pearson',
        opciones: [{ valor: 'pearson', etiqueta: 'Pearson' }, { valor: 'spearman', etiqueta: 'Spearman' }, { valor: 'kendall', etiqueta: 'Tau-b de Kendall' }] },
    ],
  },
  {
    clave: 'correlaciones_parciales', titulo: 'Correlaciones parciales', menu: 'Correlaciones',
    guia: { para: 'Medir la relación entre dos variables quitando el efecto de una tercera.', como: 'Las variables que quiere relacionar y, aparte, las que quiere controlar.', ejemplo: 'ventas y madurez digital, controlando por el número de empleados.', lectura: 'Compare la parcial con la de orden cero: si la relación cae al controlar, se debía a la variable de control.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'controles', etiqueta: 'Controlando por', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'regresion_lineal', titulo: 'Regresión lineal', menu: 'Regresión',
    guia: { para: 'Explicar o predecir una variable numérica a partir de una o varias variables.', como: 'La variable que quiere explicar en dependiente y las que la explican en independientes.', ejemplo: 'ln_ventas explicada por madurez digital y número de empleados.', lectura: 'R cuadrado: cuánto explica el modelo. Cada coeficiente con Sig. menor que 0.05 aporta. FIV mayor que 5 avisa de variables que se pisan; revise también el diagnóstico de los residuos.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Dependiente', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'independientes', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'predecir', etiqueta: 'Predecir para estos valores (opcional)', tipo: 'textolargo', filas: 2,
        ayuda: 'Un escenario por línea, con todas las independientes. Ejemplo: madurez = 50, empleados = 10' },
    ],
  },
  {
    clave: 'regresion_logistica', titulo: 'Regresión logística binaria', menu: 'Regresión',
    guia: { para: 'Explicar un resultado de sí o no (compra o no compra, obtuvo crédito o no) a partir de otras variables.', como: 'En dependiente, una variable con dos valores. En independientes, las variables numéricas que la explican.', ejemplo: '¿obtuvo crédito? explicada por madurez digital y años de operación.', lectura: 'Exp(B) mayor que 1: la variable aumenta la probabilidad del resultado; menor que 1, la reduce. La tabla de clasificación dice cuántos casos acierta el modelo.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Dependiente (dos valores)', tipo: 'variable', requerido: true },
      { clave: 'independientes', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'regresion_ordinal', titulo: 'Regresión ordinal', menu: 'Regresión',
    guia: { para: 'Explicar una respuesta con categorías ordenadas (bajo, medio, alto; una escala de 1 a 5) a partir de otras variables.', como: 'En dependiente, la variable ordinal con tres o más categorías. En independientes, las variables numéricas que la explican.', ejemplo: 'satisfacción (1 a 5) explicada por madurez digital y años de operación.', lectura: 'Exp(B) mayor que 1: al subir la variable aumentan los momios de estar en una categoría más alta. Con dos categorías use la logística binaria.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Dependiente (ordinal)', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'independientes', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'regresion_multinomial', titulo: 'Regresión logística multinomial', menu: 'Regresión',
    guia: { para: 'Explicar una respuesta con tres o más categorías SIN orden (qué marca elige, a qué sector pertenece).', como: 'En dependiente, la variable categórica. En independientes, las variables numéricas que la explican.', ejemplo: 'sector económico explicado por ventas y madurez digital.', lectura: 'Cada bloque compara una categoría con la primera (la de referencia). Exp(B) mayor que 1: la variable hace más probable esa categoría.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Dependiente (categorías)', tipo: 'variable', requerido: true },
      { clave: 'independientes', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'fiabilidad', titulo: 'Análisis de fiabilidad (alfa de Cronbach)', menu: 'Escala',
    guia: { para: 'Comprobar si las preguntas de una escala miden lo mismo de forma consistente.', como: 'Todos los ítems de UNA escala o dimensión (no mezcle escalas distintas).', ejemplo: 'las tres preguntas de clima laboral.', lectura: 'Alfa de 0.70 o más es aceptable. «Alfa si se elimina el ítem» muestra qué pregunta le resta consistencia a la escala.' },
    campos: [
      { clave: 'variables', etiqueta: 'Ítems de la escala', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'validez_contenido', titulo: 'Validez de contenido por jueces expertos (Lawshe, CVR, CVI, V de Aiken)', menu: 'Escala',
    guia: {
      para: 'Saber qué preguntas de su instrumento aprueban los jueces expertos antes de aplicarlo: CVR y CVI de Lawshe, CVR\' de Tristán-López, I-CVI y kappa de Polit y Beck, y V de Aiken.',
      como: 'Lo habitual: cada caso es un juez y cada variable un ítem, con la calificación de ese juez (por ejemplo 1 = no necesario, 2 = útil, 3 = esencial). Si su planilla tiene un ítem por fila y un juez por columna, cambie la disposición y pase las columnas de los jueces.',
      ejemplo: '7 jueces califican 20 preguntas de 1 a 4 en relevancia; cuentan como favorables el 3 y el 4.',
      lectura: 'Un ítem se conserva si su CVR alcanza el valor crítico exacto, si su I-CVI llega al mínimo (1.00 con 5 jueces o menos, 0.78 con 6 o más) y si la V de Aiken es 0.70 o más con el límite inferior por encima de 0.50. Si evaluaron claridad, coherencia y relevancia por separado, corra el análisis una vez por criterio.',
    },
    campos: [
      { clave: 'disposicion', etiqueta: 'Cómo están los datos', tipo: 'select', porDefecto: 'jueces_filas', opciones: [
        { valor: 'jueces_filas', etiqueta: 'Cada caso es un juez; cada variable, un ítem' },
        { valor: 'items_filas', etiqueta: 'Cada caso es un ítem; cada variable, un juez' }] },
      { clave: 'variables', etiqueta: 'Ítems (o, si cada caso es un ítem, las columnas de los jueces)', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'variable_item', etiqueta: 'Nombre del ítem (opcional, solo si cada caso es un ítem)', tipo: 'variable' },
      { clave: 'favorables', etiqueta: 'Valores que cuentan como favorables («esencial» o «relevante»)', tipo: 'texto', ayuda: 'Por ejemplo 3, o 3,4, o 4-5. Vacío: la categoría más alta en escalas de 3 puntos y las dos más altas en las demás.' },
      { clave: 'escala_min', etiqueta: 'Mínimo de la escala (0 o vacío = automático)', tipo: 'numero', porDefecto: 0 },
      { clave: 'escala_max', etiqueta: 'Máximo de la escala (0 o vacío = automático)', tipo: 'numero', porDefecto: 0 },
      { clave: 'alfa', etiqueta: 'Nivel de significación para Lawshe', tipo: 'select', porDefecto: '0.05', opciones: [{ valor: '0.05', etiqueta: '0.05 (lo habitual)' }, { valor: '0.01', etiqueta: '0.01' }] },
      { clave: 'indices', etiqueta: 'Índices que se muestran', tipo: 'select', porDefecto: 'todos', opciones: [
        { valor: 'todos', etiqueta: 'Todos' }, { valor: 'lawshe', etiqueta: 'Lawshe y Tristán-López (CVR, CVI)' },
        { valor: 'polit', etiqueta: 'Polit y Beck (I-CVI, kappa, S-CVI)' }, { valor: 'aiken', etiqueta: 'V de Aiken' }] },
    ],
  },
  {
    clave: 'factorial_exploratorio', titulo: 'Análisis factorial exploratorio', menu: 'Reducción de dimensiones',
    guia: { para: 'Descubrir qué preguntas van juntas y cuántas dimensiones hay detrás de un cuestionario.', como: 'Todas las preguntas del cuestionario (numéricas o de escala). Deje el número de factores en 0 para que lo decida el criterio de Kaiser.', ejemplo: 'las nueve preguntas de clima, compromiso y desempeño.', lectura: 'Mire primero KMO (0.70 o más) y Bartlett (Sig. menor que 0.05). En la matriz rotada, cada pregunta pertenece al componente donde carga 0.50 o más.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'n_factores', etiqueta: 'Número de factores (0 = autovalor mayor que 1)', tipo: 'numero', porDefecto: 0 },
      { clave: 'rotacion', etiqueta: 'Rotación', tipo: 'select', porDefecto: 'varimax', opciones: [{ valor: 'varimax', etiqueta: 'Varimax' }, { valor: 'ninguna', etiqueta: 'Sin rotación' }] },
    ],
  },
  {
    clave: 'conglomerados_k_medias', titulo: 'Conglomerados de K-medias', menu: 'Clasificar',
    guia: { para: 'Formar grupos de casos parecidos entre sí (segmentos de clientes, tipos de empresas).', como: 'Las variables numéricas con que quiere agrupar y cuántos grupos quiere.', ejemplo: 'empresas agrupadas por ventas, empleados y madurez digital, en 3 grupos.', lectura: 'Los centros describen cada grupo. El método del codo ayuda a decidir cuántos grupos conviene.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'k', etiqueta: 'Número de conglomerados (2 a 10)', tipo: 'numero', porDefecto: 3 },
      { clave: 'estandarizar', etiqueta: 'Tipificar las variables antes de agrupar', tipo: 'check', porDefecto: true, ayuda: 'Déjelo marcado si las variables están en escalas distintas (pesos y años, por ejemplo)' },
      { clave: 'guardar_como', etiqueta: 'Guardar el conglomerado de cada caso como variable (opcional)', tipo: 'texto', ayuda: 'Escriba un nombre sin espacios, por ejemplo: segmento' },
    ],
  },
  {
    clave: 'conglomerados_jerarquico', titulo: 'Conglomerados jerárquicos (dendrograma)', menu: 'Clasificar',
    guia: { para: 'Ver cómo se van uniendo los casos en grupos, sin decidir antes cuántos hay. Para bases de hasta 400 casos.', como: 'Las variables numéricas con que quiere agrupar.', ejemplo: 'municipios agrupados por sus indicadores sociales.', lectura: 'En el dendrograma, un tramo vertical largo antes de una unión indica grupos bien diferenciados. La app sugiere el corte del salto más grande.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'metodo', etiqueta: 'Método', tipo: 'select', porDefecto: 'ward', opciones: [{ valor: 'ward', etiqueta: 'Ward' }, { valor: 'average', etiqueta: 'Vinculación promedio' }, { valor: 'complete', etiqueta: 'Vecino más lejano' }, { valor: 'single', etiqueta: 'Vecino más próximo' }] },
      { clave: 'estandarizar', etiqueta: 'Tipificar las variables antes de agrupar', tipo: 'check', porDefecto: true },
      { clave: 'guardar_como', etiqueta: 'Guardar el conglomerado de cada caso como variable (opcional)', tipo: 'texto', ayuda: 'Escriba un nombre sin espacios, por ejemplo: segmento' },
    ],
  },
  {
    clave: 'bayes_prueba', titulo: 'Teorema de Bayes: una prueba o señal', menu: 'Bayes y simulación', sinDatos: true,
    guia: { para: 'Calcular cuánto cambia una probabilidad al conocer el resultado de una prueba, un filtro o una alarma.', como: 'Tres porcentajes: qué tan frecuente es la condición, cuántos casos reales detecta la prueba y cuántos sanos descarta bien.', ejemplo: 'una enfermedad que tiene el 1 % de la población y una prueba con 90 % de sensibilidad y 90 % de especificidad.', lectura: 'La probabilidad posterior suele ser mucho menor de lo que se intuye cuando la condición es poco frecuente. La tabla de frecuencias naturales lo muestra con personas, no con fórmulas.' },
    campos: [
      { clave: 'prevalencia', etiqueta: 'Probabilidad previa o prevalencia (%)', tipo: 'numero', porDefecto: 1 },
      { clave: 'sensibilidad', etiqueta: 'Sensibilidad: positivos entre quienes SÍ tienen la condición (%)', tipo: 'numero', porDefecto: 90 },
      { clave: 'especificidad', etiqueta: 'Especificidad: negativos entre quienes NO la tienen (%)', tipo: 'numero', porDefecto: 90 },
      { clave: 'poblacion', etiqueta: 'Población de referencia para el ejemplo', tipo: 'numero', porDefecto: 10000 },
    ],
  },
  {
    clave: 'bayes_hipotesis', titulo: 'Teorema de Bayes: varias hipótesis', menu: 'Bayes y simulación', sinDatos: true,
    guia: { para: 'Repartir la probabilidad entre varias explicaciones posibles después de observar una evidencia.', como: 'Una hipótesis por línea, con tres datos separados por punto y coma: nombre; probabilidad previa (%); probabilidad de la evidencia si esa hipótesis es cierta (%).', ejemplo: 'tres proveedores con 50 %, 30 % y 20 % de las piezas y 2 %, 3 % y 5 % de defectuosas: ¿de quién es la pieza defectuosa?', lectura: 'La posterior dice cuánto creer en cada hipótesis después de la evidencia. Las previas deben sumar 100 %.' },
    campos: [
      { clave: 'hipotesis', etiqueta: 'Hipótesis (nombre; previa %; probabilidad de la evidencia %)', tipo: 'textolargo', filas: 6, porDefecto: 'Proveedor A; 50; 2\nProveedor B; 30; 3\nProveedor C; 20; 5' },
    ],
  },
  {
    clave: 'montecarlo', titulo: 'Simulación de Montecarlo', menu: 'Bayes y simulación', sinDatos: true,
    guia: { para: 'Calcular un resultado cuando varios de sus datos son inciertos: en vez de un solo número, obtiene el rango de lo que puede pasar y su probabilidad.', como: 'Una línea por variable: nombre = distribución o fórmula. La última línea es el resultado. Distribuciones: normal(media, desviación), triangular(mínimo, más probable, máximo), uniforme(mínimo, máximo), pert(mínimo, más probable, máximo), lognormal(media, desviación), poisson(eventos esperados), bernoulli(probabilidad). También puede usar + − * / ^, min, max, abs, raiz y si(condición, a, b).', ejemplo: 'el que viene escrito: la utilidad de un negocio con ventas, precio y costo inciertos.', lectura: 'Los percentiles 5 y 95 dan el rango donde cae el 90 % de los escenarios. El tornado muestra qué variable mueve más el resultado.' },
    campos: [
      { clave: 'modelo', etiqueta: 'Modelo (una variable por línea; la última es el resultado)', tipo: 'textolargo', filas: 9, porDefecto: 'ventas = normal(1000, 150)\nprecio = triangular(8, 10, 13)\ncosto_unitario = uniforme(4, 6)\ncosto_fijo = 3000\nutilidad = ventas * (precio - costo_unitario) - costo_fijo' },
      { clave: 'iteraciones', etiqueta: 'Iteraciones', tipo: 'numero', porDefecto: 10000 },
      { clave: 'semilla', etiqueta: 'Semilla (para repetir exactamente la misma simulación)', tipo: 'numero', porDefecto: 2026 },
      { clave: 'umbral', etiqueta: 'Valor de referencia para calcular el riesgo (opcional)', tipo: 'texto', requerido: false, ayuda: 'Por ejemplo 0, o la meta de utilidad' },
    ],
  },
  {
    clave: 'calcular_variable', titulo: 'Calcular variable', menu: 'Transformar', transforma: true,
    guia: { para: 'Crear una variable nueva a partir de otras: un promedio de ítems, un logaritmo, una razón.', como: 'El nombre de la variable nueva (sin espacios) y la fórmula con los nombres de las variables tal como aparecen en la lista. Funciones: ln, raiz, abs, exp, redondear, min, max, media, suma y si(condición, a, b).', ejemplo: 'clima = media(cli1, cli2, cli3)   ·   ln_ventas = ln(ventas)   ·   productividad = ventas / empleados', lectura: 'La variable queda al final de la Vista de datos. Un caso queda sin dato si le falta alguna variable de la fórmula, salvo con media(...), que promedia las que haya.' },
    campos: [
      { clave: 'nombre', etiqueta: 'Nombre de la variable nueva', tipo: 'texto', requerido: true, ayuda: 'Sin espacios ni tildes, por ejemplo: clima' },
      { clave: 'formula', etiqueta: 'Fórmula', tipo: 'textolargo', filas: 3, requerido: true },
      { clave: 'etiqueta_variable', etiqueta: 'Etiqueta (opcional)', tipo: 'texto', ayuda: 'Texto que describe la variable' },
    ],
  },
  {
    clave: 'recodificar', titulo: 'Recodificar en distinta variable', menu: 'Transformar', transforma: true,
    guia: { para: 'Agrupar los valores de una variable en categorías nuevas, sin tocar la original.', como: 'La variable y una regla por línea: valores = valor nuevo y, si quiere, su etiqueta. A la izquierda puede ir un valor, varios separados por comas, un rango (1 a 3, min a 3, 4 a max) u «otros».', ejemplo: 'min a 10 = 1 Micro   ·   11 a 50 = 2 Pequeña   ·   51 a max = 3 Mediana', lectura: 'La salida dice cuántos casos cayeron en cada regla. Los valores que ninguna regla cubre quedan sin dato.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable que se recodifica', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'reglas', etiqueta: 'Reglas (una por línea)', tipo: 'textolargo', filas: 5, requerido: true, porDefecto: 'min a 3 = 1 Bajo\n4 a max = 2 Alto' },
      { clave: 'nombre_nuevo', etiqueta: 'Nombre de la variable nueva (opcional)', tipo: 'texto', ayuda: 'Si lo deja vacío se llama como la original más _r' },
    ],
  },
  {
    clave: 'ordenar_casos', titulo: 'Ordenar casos', menu: 'Transformar', transforma: true,
    guia: { para: 'Poner los casos en orden según una o varias variables.', como: 'Las variables por las que se ordena, en orden de importancia.', ejemplo: 'por sector y, dentro de cada sector, por ventas.', lectura: 'Cambia el orden de las filas en la Vista de datos; no cambia ningún resultado estadístico.' },
    campos: [
      { clave: 'variables', etiqueta: 'Ordenar por', tipo: 'variables', requerido: true },
      { clave: 'descendente', etiqueta: 'De mayor a menor', tipo: 'check', porDefecto: false },
    ],
  },
  {
    clave: 'seleccionar_casos', titulo: 'Seleccionar casos', menu: 'Transformar', transforma: true,
    guia: { para: 'Trabajar solo con una parte de los casos: un sector, un rango de edad, quienes cumplen una condición.', como: 'Una condición con los nombres de las variables. Para comparar use == (dos signos igual), !=, >, >=, < o <=. Para unir condiciones, y(a, b) u o(a, b).', ejemplo: 'sector == 2   ·   ventas > 50   ·   y(tamano == 1, vende_en_linea == 1)', lectura: 'Se abre una base NUEVA con los casos que cumplen; la original no se borra y sigue en la lista de conjuntos abiertos (arriba a la derecha).' },
    campos: [
      { clave: 'condicion', etiqueta: 'Condición', tipo: 'textolargo', filas: 2, requerido: true },
    ],
  },
  {
    clave: 'analisis_discriminante', titulo: 'Análisis discriminante', menu: 'Clasificar',
    guia: { para: 'Averiguar qué variables separan mejor a unos grupos que ya se conocen, y con qué acierto se podría clasificar un caso nuevo.', como: 'La variable que ya tiene los grupos y dos o más variables numéricas.', ejemplo: 'qué distingue a las empresas que obtuvieron crédito de las que no: ventas, años y madurez digital.', lectura: 'Lambda de Wilks con Sig. menor que 0.05: las variables separan los grupos. Los coeficientes estandarizados dicen cuáles pesan más; la tabla de clasificación, el acierto.' },
    campos: [
      { clave: 'grupo', etiqueta: 'Variable de agrupación', tipo: 'variable', requerido: true },
      { clave: 'variables', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
  {
    clave: 'serie_tiempo', titulo: 'Serie de tiempo: suavizado y pronóstico', menu: 'Pronósticos',
    guia: { para: 'Pronosticar los próximos periodos de una variable medida a lo largo del tiempo (ventas mensuales, casos por trimestre).', como: 'La variable de la serie, con los casos EN ORDEN de tiempo y sin huecos. Si hay estacionalidad, el largo del ciclo: 12 para datos mensuales, 4 para trimestrales; 0 si no hay.', ejemplo: 'ventas mensuales de cuatro años, periodo 12, pronóstico de 6 meses.', lectura: 'El MAPE dice cuánto se equivoca el modelo en promedio. Los límites del pronóstico se abren con el horizonte: no pronostique más lejos de lo que necesita.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable de la serie', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'periodo', etiqueta: 'Periodo estacional (0 = sin estacionalidad)', tipo: 'numero', porDefecto: 0 },
      { clave: 'pronosticos', etiqueta: 'Periodos que se pronostican', tipo: 'numero', porDefecto: 6 },
    ],
  },
  {
    clave: 'ponderar_casos', titulo: 'Ponderar casos', menu: 'Transformar', transforma: true,
    guia: { para: 'Hacer que cada fila cuente como varios casos: cuando la base viene resumida (una fila por combinación con su frecuencia) o trae un peso de frecuencia.', como: 'La variable numérica que dice cuántos casos representa cada fila. Para QUITAR la ponderación, deje el campo vacío y acepte.', ejemplo: 'una tabla con sexo, respuesta y «frecuencia»: pondere por frecuencia y haga la tabla cruzada.', lectura: 'Mientras esté activa, todos los análisis cuentan cada fila según su peso y lo avisan arriba de la salida. Los pesos con decimales se redondean; los factores de expansión de una encuesta grande hay que reescalarlos antes.' },
    campos: [
      { clave: 'variable', etiqueta: 'Variable de ponderación (vacío = quitar la ponderación)', tipo: 'variable', numerica: true },
    ],
  },
  {
    clave: 'agregar', titulo: 'Agregar (una fila por grupo)', menu: 'Transformar', transforma: true,
    guia: { para: 'Resumir la base por grupos: de una fila por caso a una fila por sector, por ciudad o por año.', como: 'Las variables que forman los grupos y, si quiere, las variables numéricas que se resumen y con qué función.', ejemplo: 'por sector: número de empresas y promedio de ventas.', lectura: 'Se abre una base NUEVA con una fila por grupo; la original no se toca.' },
    campos: [
      { clave: 'por', etiqueta: 'Variables de segmentación (forman los grupos)', tipo: 'variables', requerido: true },
      { clave: 'variables', etiqueta: 'Variables que se resumen (opcional)', tipo: 'variables', numerica: true },
      { clave: 'funcion', etiqueta: 'Función', tipo: 'select', porDefecto: 'media', opciones: [{ valor: 'media', etiqueta: 'Media' }, { valor: 'suma', etiqueta: 'Suma' }, { valor: 'mediana', etiqueta: 'Mediana' }, { valor: 'minimo', etiqueta: 'Mínimo' }, { valor: 'maximo', etiqueta: 'Máximo' }, { valor: 'desviacion', etiqueta: 'Desviación típica' }] },
    ],
  },
  {
    clave: 'fundir', titulo: 'Fundir archivos (unir dos bases)', menu: 'Transformar', transforma: true,
    guia: { para: 'Unir la base abierta con otra: ponerle debajo los casos de la otra, o traerle sus variables.', como: 'La otra base (debe estar abierta) y qué se añade. Para añadir variables escriba la clave: la variable que identifica cada caso y existe en las dos.', ejemplo: 'añadir a las empresas los datos de su municipio, por la clave codigo_municipio.', lectura: 'Se abre una base NUEVA con la unión; las dos originales no se tocan. La salida dice cuántos casos encontraron pareja.' },
    campos: [
      { clave: 'otra_base', etiqueta: 'La otra base', tipo: 'base', requerido: true },
      { clave: 'modo', etiqueta: 'Qué se añade', tipo: 'select', porDefecto: 'casos', opciones: [{ valor: 'casos', etiqueta: 'Casos (una base debajo de la otra)' }, { valor: 'variables', etiqueta: 'Variables (por una clave común)' }] },
      { clave: 'clave', etiqueta: 'Variable clave (solo para añadir variables)', tipo: 'texto', ayuda: 'Por ejemplo: id' },
    ],
  },
]

export const MENUS_ANALIZAR = ['Estadísticos descriptivos', 'Comparar medias', 'Modelo lineal general', 'Pruebas no paramétricas', 'Correlaciones', 'Regresión',
  'Escala', 'Reducción de dimensiones', 'Clasificar', 'Pronósticos', 'Bayes y simulación']

export function procedimiento(clave: string): Procedimiento {
  const p = PROCEDIMIENTOS.find((x) => x.clave === clave)
  if (!p) throw new Error(`procedimiento desconocido: ${clave}`)
  return p
}
