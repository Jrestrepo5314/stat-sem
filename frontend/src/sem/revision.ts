// Lo que el asistente del SEM le dice al estudiante en palabras: el modelo leído como
// frases, las hipótesis que encierra y la lista de verificación antes de estimar.
// Todo es función pura del modelo y del diagnóstico de los datos, para poder probarlo.

import type { Variable } from '../tipos'
import { dimensionesDe, superiorDe, type ModeloSEM } from './sintaxis'

export interface DiagnosticoVariable {
  validos: number
  perdidos: number
  distintos: number
  minimo: number | null
  maximo: number | null
  desviacion: number | null
}
export interface Diagnostico { n: number; variables: Record<string, DiagnosticoVariable> }

export type Nivel = 'ok' | 'aviso' | 'error'
export interface Punto {
  nivel: Nivel
  titulo: string
  /** qué se encontró, con las variables o cifras concretas */
  detalle: string
  /** qué hacer; vacío cuando todo está bien */
  como: string
}

const lista = (xs: string[]): string =>
  xs.length <= 1 ? (xs[0] ?? '') : `${xs.slice(0, -1).join(', ')} y ${xs[xs.length - 1]}`

/** Ítems de un constructo: sus cargas sobre variables observadas. */
export const itemsDe = (m: ModeloSEM, latente: string): string[] =>
  m.cargas.filter(([l, i]) => l === latente && !m.latentes.includes(i)).map(([, i]) => i)

/** Qué influye en una variable: sus predictores en las regresiones. */
export const causasDe = (m: ModeloSEM, dependiente: string): string[] =>
  m.regresiones.filter(([d]) => d === dependiente).map(([, p]) => p)

/** ¿Se llega de `desde` a `hasta` siguiendo las flechas de las regresiones? */
export function alcanza(m: ModeloSEM, desde: string, hasta: string): boolean {
  const vistos = new Set<string>()
  const cola = [desde]
  while (cola.length) {
    const x = cola.pop()!
    if (x === hasta) return true
    if (vistos.has(x)) continue
    vistos.add(x)
    for (const [d, p] of m.regresiones) if (p === x) cola.push(d)
  }
  return false
}

/** Añadir «predictor → dependiente» cerraría un círculo si del dependiente ya se llega al predictor. */
export const cierraCirculo = (m: ModeloSEM, dependiente: string, predictor: string): boolean =>
  dependiente === predictor || alcanza(m, dependiente, predictor)

/** Las hipótesis del modelo, una por flecha estructural, en el orden en que se declararon. */
export function hipotesis(m: ModeloSEM): string[] {
  return m.regresiones.map(([d, p], i) => {
    if (!p.includes(':')) return `H${i + 1}: ${p} influye en ${d}.`
    const [x, mod] = p.split(':')
    return `H${i + 1}: el efecto de ${x} sobre ${d} depende de ${mod} (moderación).`
  })
}

/** Cadenas de tres eslabones (a → b → c): cada una es un efecto indirecto, una mediación. */
export function mediaciones(m: ModeloSEM): [string, string, string][] {
  const out: [string, string, string][] = []
  for (const [b, a] of m.regresiones) for (const [c, b2] of m.regresiones) if (b2 === b && a !== c && !a.includes(':')) out.push([a, b, c])
  return out
}

/** Cada línea de la sintaxis con su lectura en castellano. */
export function lecturaDeLaSintaxis(m: ModeloSEM): { linea: string; lectura: string }[] {
  const out: { linea: string; lectura: string }[] = []
  for (const l of m.latentes) {
    const inds = m.cargas.filter(([lat]) => lat === l).map(([, i]) => i)
    const dims = dimensionesDe(m, l)
    if (inds.length) out.push({ linea: `${l} =~ ${inds.join(' + ')}`, lectura: dims.length === inds.length
      ? `«${l}» es un concepto general que agrupa a ${lista(dims)}.` : `«${l}» se mide con ${lista(inds)}.` })
  }
  for (const d of [...new Set(m.regresiones.map(([dep]) => dep))]) {
    const preds = causasDe(m, d)
    const simples = preds.filter((x) => !x.includes(':'))
    const mods = preds.filter((x) => x.includes(':')).map((x) => x.split(':')).map(([x, mod]) => ` El efecto de ${x} cambia según ${mod}.`)
    out.push({ linea: `${d} ~ ${preds.join(' + ')}`, lectura: `«${d}» depende de ${lista(simples)}.${mods.join('')}` })
  }
  for (const [a, b] of m.covarianzas) out.push({ linea: `${a} ~~ ${b}`, lectura: `«${a}» y «${b}» se mueven juntas sin que una cause a la otra.` })
  return out
}

/**
 * Parámetros libres y grados de libertad, con la convención del estimador: la primera carga
 * de cada constructo fija en 1, una varianza por variable y covarianzas entre los
 * constructos que nadie explica. Es un conteo para orientar, no el del estimador.
 */
export function gradosDeLibertad(m: ModeloSEM): { observadas: number; parametros: number; gl: number } {
  const p = m.observadas.length
  const cargas = m.latentes.reduce((s, l) => s + Math.max(0, m.cargas.filter(([lat]) => lat === l).length - 1), 0)
  const explicadas = new Set([...m.regresiones.map(([d]) => d), ...m.latentes.filter((l) => superiorDe(m, l))])   // a una dimensión la explica su constructo
  const exogenas = m.latentes.filter((l) => !explicadas.has(l))
  const covExogenas = (exogenas.length * (exogenas.length - 1)) / 2
  const declaradas = m.covarianzas.filter(([a, b]) => !(exogenas.includes(a) && exogenas.includes(b))).length
  const parametros = cargas + p + m.latentes.length + m.regresiones.length + covExogenas + declaradas
  return { observadas: p, parametros, gl: (p * (p + 1)) / 2 - parametros }
}

/** La lista de verificación del paso 3. Los errores impiden estimar; los avisos no. */
export function revisar(m: ModeloSEM, variables: Variable[], diag: Diagnostico | null, nCasos: number): Punto[] {
  const puntos: Punto[] = []
  const porNombre = new Map(variables.map((v) => [v.nombre, v]))
  const todos = m.latentes.map((l) => ({ l, items: itemsDe(m, l), dims: dimensionesDe(m, l) }))
  const generales = todos.filter((c) => c.dims.length)          // conceptos generales (orden superior): se miden con otros conceptos
  const conItems = todos.filter((c) => !c.dims.length)

  // 1. cada constructo con sus ítems
  const sinItems = conItems.filter((c) => c.items.length < 2)
  const conDos = conItems.filter((c) => c.items.length === 2)
  if (m.latentes.length === 0) {
    puntos.push({ nivel: 'error', titulo: 'Todavía no hay conceptos', detalle: 'El modelo necesita al menos un concepto medido con sus preguntas.', como: 'Vuelva al paso 1 y cree un concepto.' })
  } else if (sinItems.length) {
    puntos.push({ nivel: 'error', titulo: 'Hay conceptos con menos de dos preguntas',
      detalle: `${lista(sinItems.map((c) => `«${c.l}» (${c.items.length})`))}. Con una sola pregunta el programa no puede separar el concepto del error de medida.`,
      como: 'En el paso 1, marque más preguntas para ese concepto o quítelo.' })
  } else if (conDos.length) {
    puntos.push({ nivel: 'aviso', titulo: 'Hay conceptos con solo dos preguntas',
      detalle: `${lista(conDos.map((c) => `«${c.l}»`))}. Se puede estimar, pero lo recomendado son tres o más: con dos, la medición queda frágil.`,
      como: 'Si la encuesta tiene otra pregunta de ese concepto, añádala en el paso 1.' })
  } else {
    puntos.push({ nivel: 'ok', titulo: 'Cada concepto tiene tres o más preguntas', detalle: conItems.map((c) => `«${c.l}»: ${c.items.length}`).join(' · '), como: '' })
  }

  // 1b. conceptos generales: los que agrupan a otros conceptos
  for (const g of generales) {
    const conFlechas = g.dims.filter((d) => m.regresiones.some(([dep, p]) => dep === d || p === d || p.split(':').includes(d)))
    if (g.dims.length < 2) {
      puntos.push({ nivel: 'error', titulo: `El concepto general «${g.l}» tiene una sola dimensión`,
        detalle: `Solo agrupa a «${g.dims[0]}». Un concepto general resume lo que tienen en común dos o más conceptos.`,
        como: 'En el paso 1, marque otra dimensión o quite el concepto general.' })
    } else if (g.items.length) {
      puntos.push({ nivel: 'aviso', titulo: `«${g.l}» mezcla conceptos y preguntas`,
        detalle: `Agrupa a ${lista(g.dims.map((d) => `«${d}»`))} y además tiene preguntas propias (${lista(g.items)}). El método PLS-SEM no lo admite.`,
        como: 'Forme otra dimensión con esas preguntas o quítelas del concepto general.' })
    } else if (conFlechas.length) {
      puntos.push({ nivel: 'aviso', titulo: 'Hay dimensiones con relaciones propias',
        detalle: `${lista(conFlechas.map((d) => `«${d}»`))} ${conFlechas.length > 1 ? 'son dimensiones' : 'es una dimensión'} de «${g.l}» y además ${conFlechas.length > 1 ? 'tienen' : 'tiene'} flechas con otros conceptos. El método PLS-SEM no lo admite.`,
        como: `Relacione los demás conceptos con «${g.l}», no con sus dimensiones.` })
    } else {
      puntos.push({ nivel: 'ok', titulo: `«${g.l}» es un concepto general con ${g.dims.length} dimensiones`,
        detalle: `Agrupa a ${lista(g.dims.map((d) => `«${d}»`))}. En los libros se llama constructo de orden superior.`, como: '' })
    }
  }

  // 2. una pregunta, un solo concepto
  const veces = new Map<string, string[]>()
  for (const c of conItems) for (const i of c.items) veces.set(i, [...(veces.get(i) ?? []), c.l])
  const repetidas = [...veces].filter(([, ls]) => ls.length > 1)
  if (repetidas.length) {
    puntos.push({ nivel: 'aviso', titulo: 'Una misma pregunta mide dos conceptos',
      detalle: repetidas.map(([i, ls]) => `${i} está en ${lista(ls.map((l) => `«${l}»`))}`).join('; ') + '. Se llama carga cruzada y complica la lectura.',
      como: 'Lo habitual es que cada pregunta pertenezca a un solo concepto: déjela en el que más le corresponda.' })
  }

  // 3. variables que el estimador no puede usar
  const usadas = m.observadas.filter((n) => !n.includes(':'))   // una interacción (x:m) se calcula: no es una columna de los datos
  const noNumericas = usadas.filter((n) => porNombre.has(n) && porNombre.get(n)!.tipo !== 'numerica')
  const ausentes = usadas.filter((n) => !porNombre.has(n))
  if (ausentes.length) {
    puntos.push({ nivel: 'error', titulo: 'El modelo nombra variables que no están en los datos', detalle: lista(ausentes) + '.', como: 'Revise la escritura del nombre o quite esa variable del modelo.' })
  }
  if (noNumericas.length) {
    puntos.push({ nivel: 'error', titulo: 'Hay variables que no son numéricas', detalle: `${lista(noNumericas)}. Un SEM trabaja con números (por ejemplo, respuestas de 1 a 5).`, como: 'Cámbiela por una variable numérica, o recodifíquela en la Vista de variables.' })
  }

  if (diag) {
    const d = (n: string) => diag.variables[n]
    // 4. ítems sin variación
    const constantes = usadas.filter((n) => d(n) && (d(n).distintos <= 1 || d(n).desviacion === 0))
    if (constantes.length) {
      puntos.push({ nivel: 'error', titulo: 'Hay preguntas en las que todos respondieron lo mismo', detalle: `${lista(constantes)}. Sin variación no hay nada que explicar y el programa no puede estimar.`, como: 'Quite esas preguntas del modelo.' })
    }
    // 5. datos perdidos
    const conPerdidos = usadas.filter((n) => d(n) && d(n).perdidos > 0).sort((a, b) => d(b).perdidos - d(a).perdidos)
    if (conPerdidos.length) {
      const peor = conPerdidos[0], pct = (100 * d(peor).perdidos) / Math.max(1, diag.n)
      puntos.push({ nivel: pct > 20 ? 'error' : 'aviso', titulo: 'Hay respuestas en blanco',
        detalle: `${conPerdidos.length} de las ${usadas.length} variables del modelo tienen casos sin respuesta; la que más, ${peor} (${d(peor).perdidos} casos, ${pct.toFixed(1)} %).`,
        como: pct > 20 ? 'Más del 20 % en blanco es demasiado: quite esa pregunta o complete los datos.' : 'El programa descarta los casos incompletos. Si prefiere aprovecharlos todos, elija abajo el estimador «ML con información completa (FIML)».' })
    } else if (usadas.length) {
      puntos.push({ nivel: 'ok', titulo: 'No hay respuestas en blanco', detalle: `Las ${usadas.length} variables del modelo están completas.`, como: '' })
    }
    // 6. escalas cortas
    const cortas = usadas.filter((n) => d(n) && d(n).distintos >= 2 && d(n).distintos <= 4)
    if (cortas.length) {
      puntos.push({ nivel: 'aviso', titulo: 'Hay preguntas con cuatro opciones de respuesta o menos',
        detalle: `${lista(cortas.slice(0, 6))}${cortas.length > 6 ? '…' : ''}. La máxima verosimilitud supone respuestas casi continuas; con pocas opciones puede subestimar las cargas.`,
        como: 'Elija abajo el estimador «Mínimos cuadrados ponderados diagonalmente (DWLS)», pensado para escalas cortas.' })
    }
  }

  // 7. tamaño de la muestra frente a lo que se le pide al modelo
  if (m.latentes.length && nCasos > 0) {
    const { parametros } = gradosDeLibertad(m)
    const razon = nCasos / Math.max(1, parametros)
    const cifra = `${nCasos} casos para ${parametros} parámetros (${razon.toFixed(1)} casos por parámetro)`
    if (nCasos < 100 || razon < 5) {
      puntos.push({ nivel: 'aviso', titulo: 'La muestra es pequeña para este modelo', detalle: `${cifra}. Las reglas habituales piden al menos 200 casos y 10 por parámetro; por debajo de 5 los resultados son inestables.`, como: 'Simplifique el modelo (menos conceptos o menos relaciones) o reúna más casos. Si lo estima así, léalo con cautela.' })
    } else if (nCasos < 200 || razon < 10) {
      puntos.push({ nivel: 'aviso', titulo: 'La muestra es justa', detalle: `${cifra}. Lo recomendado son 200 casos y 10 por parámetro.`, como: 'Se puede estimar; declare esta limitación en su informe.' })
    } else {
      puntos.push({ nivel: 'ok', titulo: 'La muestra es suficiente', detalle: `${cifra}.`, como: '' })
    }
  }

  // 8. identificación: información disponible frente a parámetros
  if (m.latentes.length && !sinItems.length) {
    const { gl, observadas, parametros } = gradosDeLibertad(m)
    if (gl < 0) {
      puntos.push({ nivel: 'error', titulo: 'El modelo pide más de lo que los datos pueden dar', detalle: `${observadas} variables dan ${(observadas * (observadas + 1)) / 2} datos (varianzas y covarianzas) y el modelo quiere estimar ${parametros} parámetros.`, como: 'Quite relaciones o añada preguntas a los conceptos.' })
    } else if (gl === 0) {
      puntos.push({ nivel: 'aviso', titulo: 'El modelo no deja nada para comprobar', detalle: 'Usa exactamente toda la información disponible (cero grados de libertad): ajustará perfecto siempre, así que el ajuste no dirá nada.', como: 'Añada una pregunta a algún concepto o quite una relación.' })
    }
  }

  // 9. ¿hay estructura?
  if (m.latentes.length >= 2 && m.regresiones.length === 0) {
    puntos.push({ nivel: 'aviso', titulo: 'No hay relaciones entre los conceptos', detalle: 'Así el modelo solo comprueba la medición (análisis factorial confirmatorio). Es un buen primer paso, pero no pone a prueba ninguna hipótesis.', como: 'Si su teoría dice que un concepto influye en otro, indíquelo en el paso 2.' })
  }
  const sueltos = m.regresiones.length ? m.latentes.filter((l) => !superiorDe(m, l) && !m.regresiones.some(([d, p]) => d === l || p === l)) : []
  if (sueltos.length) {
    puntos.push({ nivel: 'aviso', titulo: 'Hay conceptos que no se relacionan con ningún otro', detalle: `${lista(sueltos.map((l) => `«${l}»`))} no influye en nada ni depende de nada.`, como: 'Conéctelo en el paso 2 o quítelo si no hace parte de la teoría.' })
  }
  return puntos
}

/** Convierte lo que el estudiante teclea («Clima laboral») en un nombre que el modelo acepta. */
export function nombreValido(texto: string): string {
  const s = texto.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ñ/g, 'n').replace(/Ñ/g, 'N')
    .trim().replace(/\s+/g, '_').replace(/[^A-Za-z0-9_.]/g, '')
  return /^[0-9.]/.test(s) ? `c_${s}` : s
}
