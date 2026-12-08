// Modelo SEM como estructura y su conversión bidireccional con la sintaxis tipo lavaan.
// El lienzo trabaja sobre ModeloSEM; el editor de texto trabaja sobre la sintaxis;
// `analizar` y `generar` son inversas salvo por el orden y los comentarios.

export interface ModeloSEM {
  latentes: string[]
  observadas: string[]
  cargas: [string, string][]        // [latente, indicador]
  regresiones: [string, string][]   // [dependiente, predictor]
  covarianzas: [string, string][]   // [a, b]
  formativos?: string[]             // constructos que se forman con sus indicadores (<~); solo los estima PLS-SEM
}

export const modeloVacio = (): ModeloSEM => ({ latentes: [], observadas: [], cargas: [], regresiones: [], covarianzas: [] })

const NOMBRE = /^[A-Za-z_][A-Za-z0-9_.]*$/
/** Una interacción (moderación) se escribe x:m y solo puede ser predictor en una regresión. */
const INTERACCION = /^[A-Za-z_][A-Za-z0-9_.]*:[A-Za-z_][A-Za-z0-9_.]*$/
export const esInteraccion = (nombre: string) => nombre.includes(':')

function terminos(der: string): string[] {
  return der.split('+').map((t) => {
    t = t.trim()
    if (t.includes('*')) t = t.split('*').pop()!.trim()   // "0.5*x" o "a*x" → x
    if (t.includes(':')) t = t.split(':').map((x) => x.trim()).join(':')
    return t
  }).filter(Boolean)
}

/** Lee la sintaxis. Devuelve el modelo y las líneas que no pudo entender. */
export function analizar(sintaxis: string): { modelo: ModeloSEM; errores: string[] } {
  const m = modeloVacio()
  const errores: string[] = []
  const lat = new Set<string>(), obs = new Set<string>(), form = new Set<string>()
  const agregar = (lista: [string, string][], par: [string, string]) => {
    if (!lista.some(([a, b]) => a === par[0] && b === par[1])) lista.push(par)
  }
  const lineas = sintaxis.split(/\r?\n/)
  // primera pasada: qué es latente (todo lo que aparece a la izquierda de =~ o de <~)
  for (const cruda of lineas) {
    const l = cruda.split('#')[0].trim()
    if (l.includes('=~')) lat.add(l.split('=~')[0].trim())
    else if (l.includes('<~')) { const f = l.split('<~')[0].trim(); lat.add(f); form.add(f) }
  }
  lineas.forEach((cruda, i) => {
    const l = cruda.split('#')[0].trim()
    if (!l) return
    const op = l.includes('=~') ? '=~' : l.includes('<~') ? '<~' : l.includes('~~') ? '~~' : l.includes('~') ? '~' : null
    if (!op) { errores.push(`Línea ${i + 1}: no reconozco "${l}"`); return }
    const [izq, der] = l.split(op, 2).map((s) => s.trim())
    const ders = terminos(der)
    if (!NOMBRE.test(izq) || !ders.length || ders.some((d) => !NOMBRE.test(d) && !(op === '~' && INTERACCION.test(d)))) {
      errores.push(`Línea ${i + 1}: nombre de variable no válido en "${l}"`); return
    }
    for (const d of ders) {
      if (op === '=~' || op === '<~') { agregar(m.cargas, [izq, d]); if (!lat.has(d)) obs.add(d) }
      else if (op === '~') { agregar(m.regresiones, [izq, d]); if (!lat.has(izq)) obs.add(izq); if (!lat.has(d)) obs.add(d) }
      else { if (izq === d) continue; agregar(m.covarianzas, [izq, d]); if (!lat.has(izq)) obs.add(izq); if (!lat.has(d)) obs.add(d) }
    }
  })
  m.latentes = [...lat]
  m.observadas = [...obs]
  if (form.size) m.formativos = [...form]
  return { modelo: m, errores }
}

/** Escribe la sintaxis a partir del modelo, agrupando por latente y por dependiente. */
export function generar(m: ModeloSEM): string {
  const lineas: string[] = []
  for (const l of m.latentes) {
    const inds = m.cargas.filter(([lat]) => lat === l).map(([, i]) => i)
    if (inds.length) lineas.push(`${l} ${m.formativos?.includes(l) ? '<~' : '=~'} ${inds.join(' + ')}`)
  }
  const deps = [...new Set(m.regresiones.map(([d]) => d))]
  for (const d of deps) {
    const preds = m.regresiones.filter(([dep]) => dep === d).map(([, p]) => p)
    lineas.push(`${d} ~ ${preds.join(' + ')}`)
  }
  for (const [a, b] of m.covarianzas) lineas.push(`${a} ~~ ${b}`)
  return lineas.join('\n')
}

/** Igualdad estructural, sin importar el orden. */
export function iguales(a: ModeloSEM, b: ModeloSEM): boolean {
  const clave = (m: ModeloSEM) => JSON.stringify({
    l: [...m.latentes].sort(), o: [...m.observadas].sort(),
    f: (m.formativos ?? []).filter((x) => m.latentes.includes(x)).sort(),
    c: m.cargas.map((p) => p.join('>')).sort(),
    r: m.regresiones.map((p) => p.join('>')).sort(),
    v: m.covarianzas.map((p) => [...p].sort().join('<>')).sort(),
  })
  return clave(a) === clave(b)
}

/** Dimensiones de un constructo de orden superior: los constructos con los que se mide (G =~ F1 + F2). */
export const dimensionesDe = (m: ModeloSEM, latente: string): string[] =>
  m.cargas.filter(([l, i]) => l === latente && i !== latente && m.latentes.includes(i)).map(([, i]) => i)

/** ¿Este constructo es una dimensión de otro? Devuelve el constructo de orden superior, si lo hay. */
export const superiorDe = (m: ModeloSEM, latente: string): string | undefined =>
  m.cargas.find(([l, i]) => i === latente && l !== latente && m.latentes.includes(l))?.[0]

export function nombreLatenteLibre(m: ModeloSEM, base = 'F'): string {
  let k = 1
  while (m.latentes.includes(`${base}${k}`) || m.observadas.includes(`${base}${k}`)) k++
  return `${base}${k}`
}

// ---------------------------------------------------------------------------
// Propuestas automáticas: la vía fácil para quien nunca ha escrito un modelo.
// ---------------------------------------------------------------------------

/**
 * Propone el modelo de medición a partir de los nombres de las variables.
 *
 * Una encuesta bien nombrada ya lleva el modelo escrito: «fu1, fu2, fu3» son los
 * tres ítems del constructo FU, «cli1..cli3» los de CLI. Se agrupan las
 * variables por su prefijo alfabético; cada grupo con dos o más ítems se
 * convierte en un constructo latente, nombrado con el prefijo en mayúsculas
 * como hace el libro (FU =~ fu1 + fu2 + fu3). Lo que no encaje en el patrón
 * (id, sexo, salario) se deja fuera: el estudiante lo añade si lo necesita.
 *
 * El número del ítem tiene una o dos cifras. Los códigos de cuestionario largos (P00101, P003,
 * P00901 de las encuestas FAEDPYME) numeran preguntas distintas, no ítems de un constructo:
 * agruparlos daría un concepto «P» sin sentido, así que no se proponen.
 */
export function proponerMedicion(nombres: string[]): ModeloSEM {
  const grupos = new Map<string, string[]>()
  for (const n of nombres) {
    const m = /^([A-Za-z].*?[A-Za-z_.]|[A-Za-z])(\d+)$/.exec(n)
    if (!m) continue
    // una o dos cifras (cli1, inn_10); tres solo en subpreguntas de un código (P013_SQ001)
    if (m[2].length > (/\d/.test(m[1]) ? 3 : 2)) continue
    const prefijo = m[1].replace(/[_.]$/, '')
    if (!NOMBRE.test(prefijo)) continue
    if (!grupos.has(prefijo)) grupos.set(prefijo, [])
    grupos.get(prefijo)!.push(n)
  }
  const modelo = modeloVacio()
  for (const [prefijo, items] of grupos) {
    if (items.length < 2) continue
    let latente = prefijo.toUpperCase()
    // si el nombre en mayúsculas choca con una variable observada, se marca
    if (nombres.includes(latente) || modelo.latentes.includes(latente)) latente = `${latente}_lat`
    modelo.latentes.push(latente)
    for (const it of items) { modelo.cargas.push([latente, it]); modelo.observadas.push(it) }
  }
  return modelo
}

/**
 * Propone un modelo estructural en cadena sobre los constructos existentes:
 * el primero explica al segundo, el segundo al tercero… (clima → compromiso →
 * desempeño). Es la hipótesis más sencilla de leer y de corregir: el estudiante
 * arrastra o reescribe las flechas que su teoría diga distinto.
 */
export function proponerCadena(m: ModeloSEM): ModeloSEM {
  const r = structuredClone(m)
  r.regresiones = []
  // una dimensión se relaciona con los demás a través de su constructo de orden superior
  const eslabones = r.latentes.filter((l) => !superiorDe(r, l))
  for (let i = 1; i < eslabones.length; i++) r.regresiones.push([eslabones[i], eslabones[i - 1]])
  return r
}

/** Solo el modelo de medición (CFA): las cargas y las covarianzas, sin regresiones. */
export function soloMedicion(m: ModeloSEM): ModeloSEM {
  const r = structuredClone(m)
  r.regresiones = []
  // las observadas que solo participaban como predictores o dependientes salen
  const enCargas = new Set(r.cargas.map(([, o]) => o))
  const enCov = new Set(r.covarianzas.flat())
  r.observadas = r.observadas.filter((o) => enCargas.has(o) || enCov.has(o))
  return r
}

/**
 * ¿Las estimaciones corresponden al modelo del lienzo? Igual que `iguales`,
 * salvo por las covarianzas: el estimador añade por su cuenta las de los
 * constructos exógenos (en el TAM del libro, FU ~~ CO), y con `iguales` el
 * lienzo se quedaba mudo después de estimar. Basta con que las covarianzas
 * declaradas en el lienzo estén en el resultado.
 */
export function compatibles(estimado: ModeloSEM, lienzo: ModeloSEM): boolean {
  const cov = new Set(estimado.covarianzas.map((p) => [...p].sort().join('<>')))
  const declaradas = lienzo.covarianzas.every((p) => cov.has([...p].sort().join('<>')))
  // el diagrama estimado no dice si un constructo es formativo: eso no cambia qué flechas hay
  return declaradas && iguales({ ...estimado, covarianzas: [], formativos: [] }, { ...lienzo, covarianzas: [], formativos: [] })
}

/** Cambia el nombre de un constructo en todo el modelo. No valida: quien llama comprueba el nombre. */
export function renombrarLatente(m: ModeloSEM, id: string, nuevo: string): ModeloSEM {
  const r = (x: string) => (x === id ? nuevo : x)
  const par = ([a, b]: [string, string]): [string, string] => [r(a), r(b)]
  return { latentes: m.latentes.map(r), observadas: [...m.observadas], cargas: m.cargas.map(par), regresiones: m.regresiones.map(par), covarianzas: m.covarianzas.map(par),
    ...(m.formativos ? { formativos: m.formativos.map(r) } : {}) }
}

/** Quita del modelo las observadas que ya no participan en ninguna relación. */
export function sinHuerfanas(m: ModeloSEM): ModeloSEM {
  const enUso = new Set([...m.cargas.map(([, i]) => i), ...m.regresiones.flat(), ...m.covarianzas.flat()])
  return { ...m, observadas: m.observadas.filter((o) => enUso.has(o)) }
}
