// Definición declarativa de cada cuadro de diálogo de análisis.
// El componente DialogoAnalisis dibuja los campos a partir de esto y arma los parámetros
// con las mismas claves que esperan las funciones de backend/app/analisis.

export type TipoCampo = 'variables' | 'variable' | 'numero' | 'texto' | 'select' | 'check' | 'checks' | 'pares'

export interface Campo {
  clave: string
  etiqueta: string
  tipo: TipoCampo
  requerido?: boolean
  numerica?: boolean            // solo admite variables numéricas
  opciones?: { valor: string; etiqueta: string }[]
  porDefecto?: unknown
  ayuda?: string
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
    clave: 'anova_un_factor', titulo: 'ANOVA de un factor', menu: 'Comparar medias',
    guia: { para: 'Comparar el promedio de una variable numérica entre tres o más grupos.', como: 'La variable numérica en dependientes y la variable de grupos en factor.', ejemplo: 'madurez digital por tamaño de la empresa (micro, pequeña, mediana).', lectura: 'Si la Sig. del ANOVA es menor que 0,05, al menos un grupo difiere: la tabla de Tukey dice cuáles. Eta cuadrado mide el tamaño del efecto.' },
    campos: [
      { clave: 'dependientes', etiqueta: 'Lista de dependientes', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'factor', etiqueta: 'Factor', tipo: 'variable', requerido: true },
      { clave: 'post_hoc', etiqueta: 'Comparaciones post hoc (Tukey HSD)', tipo: 'check', porDefecto: true },
      { clave: 'levene_mediana', etiqueta: 'Levene también centrado en la mediana (Brown-Forsythe)', tipo: 'check', porDefecto: false,
        ayuda: 'Más robusto si la variable es asimétrica; es el que calcula R' },
    ],
  },
  {
    clave: 'anova_dos_factores', titulo: 'ANOVA de dos factores (factorial o en bloques)', menu: 'Comparar medias',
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
    clave: 'correlaciones', titulo: 'Correlaciones bivariadas', menu: 'Correlaciones',
    guia: { para: 'Medir qué tan relacionadas están dos o más variables numéricas.', como: 'Dos o más variables. Pearson para variables normales; Spearman o Kendall para ordinales o asimétricas.', ejemplo: 'empleados, ventas y madurez digital.', lectura: 'El coeficiente va de −1 a 1: cerca de 0 no hay relación lineal. Una correlación no prueba que una variable cause la otra.' },
    campos: [
      { clave: 'variables', etiqueta: 'Variables', tipo: 'variables', requerido: true, numerica: true },
      { clave: 'metodo', etiqueta: 'Coeficiente', tipo: 'select', porDefecto: 'pearson',
        opciones: [{ valor: 'pearson', etiqueta: 'Pearson' }, { valor: 'spearman', etiqueta: 'Spearman' }, { valor: 'kendall', etiqueta: 'Tau-b de Kendall' }] },
    ],
  },
  {
    clave: 'regresion_lineal', titulo: 'Regresión lineal', menu: 'Regresión',
    guia: { para: 'Explicar o predecir una variable numérica a partir de una o varias variables.', como: 'La variable que quiere explicar en dependiente y las que la explican en independientes.', ejemplo: 'ln_ventas explicada por madurez digital y número de empleados.', lectura: 'R cuadrado: cuánto explica el modelo. Cada coeficiente con Sig. menor que 0.05 aporta. FIV mayor que 5 avisa de variables que se pisan; revise también el diagnóstico de los residuos.' },
    campos: [
      { clave: 'dependiente', etiqueta: 'Dependiente', tipo: 'variable', requerido: true, numerica: true },
      { clave: 'independientes', etiqueta: 'Independientes', tipo: 'variables', requerido: true, numerica: true },
    ],
  },
]

export const MENUS_ANALIZAR = ['Estadísticos descriptivos', 'Comparar medias', 'Pruebas no paramétricas', 'Correlaciones', 'Regresión']

export function procedimiento(clave: string): Procedimiento {
  const p = PROCEDIMIENTOS.find((x) => x.clave === clave)
  if (!p) throw new Error(`procedimiento desconocido: ${clave}`)
  return p
}
