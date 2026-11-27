import { describe, expect, it } from 'vitest'
import { analizar, renombrarLatente, sinHuerfanas } from '../src/sem/sintaxis'
import { cierraCirculo, gradosDeLibertad, hipotesis, lecturaDeLaSintaxis, mediaciones, nombreValido, revisar, type Diagnostico } from '../src/sem/revision'
import { variableNueva } from '../src/tipos'

const M = analizar('clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ compromiso').modelo
const VARS = M.observadas.map((n) => variableNueva(n))
const diag = (extra: Partial<Diagnostico['variables'][string]> = {}, n = 400): Diagnostico => ({
  n, variables: Object.fromEntries(M.observadas.map((o) => [o, { validos: n, perdidos: 0, distintos: 5, minimo: 1, maximo: 5, desviacion: 1, ...extra }])),
})

describe('lectura del modelo', () => {
  it('cuenta los grados de libertad como el estimador (25 en el ejemplo)', () => {
    expect(gradosDeLibertad(M)).toEqual({ observadas: 9, parametros: 20, gl: 25 })
  })
  it('escribe una hipótesis por flecha y detecta la mediación', () => {
    expect(hipotesis(M)).toEqual(['H1: clima influye en compromiso.', 'H2: compromiso influye en desempeno.'])
    expect(mediaciones(M)).toEqual([['clima', 'compromiso', 'desempeno']])
  })
  it('lee cada línea de la sintaxis', () => {
    const l = lecturaDeLaSintaxis(M)
    expect(l[0]).toEqual({ linea: 'clima =~ cli1 + cli2 + cli3', lectura: '«clima» se mide con cli1, cli2 y cli3.' })
    expect(l[3].lectura).toBe('«compromiso» depende de clima.')
  })
  it('impide los círculos', () => {
    expect(cierraCirculo(M, 'clima', 'desempeno')).toBe(true)     // clima → compromiso → desempeno → clima
    expect(cierraCirculo(M, 'desempeno', 'clima')).toBe(false)
    expect(cierraCirculo(M, 'clima', 'clima')).toBe(true)
  })
})

describe('revisar', () => {
  const niveles = (ps: ReturnType<typeof revisar>) => ps.map((p) => p.nivel)
  it('el ejemplo pasa sin avisos', () => {
    const ps = revisar(M, VARS, diag(), 400)
    expect(niveles(ps).every((n) => n === 'ok')).toBe(true)
    expect(ps.map((p) => p.titulo)).toContain('La muestra es suficiente')
  })
  it('un concepto con una sola pregunta es un error', () => {
    const m = analizar('clima =~ cli1\ncompromiso =~ com1 + com2 + com3').modelo
    expect(revisar(m, VARS, null, 400)[0].nivel).toBe('error')
  })
  it('dos preguntas es un aviso', () => {
    const m = analizar('clima =~ cli1 + cli2\ncompromiso =~ com1 + com2 + com3\ncompromiso ~ clima').modelo
    expect(revisar(m, VARS, null, 400)[0]).toMatchObject({ nivel: 'aviso', titulo: 'Hay conceptos con solo dos preguntas' })
  })
  it('avisa de blancos, de ítems constantes y de escalas cortas', () => {
    expect(revisar(M, VARS, diag({ perdidos: 12 }), 400).find((p) => p.titulo === 'Hay respuestas en blanco')?.nivel).toBe('aviso')
    expect(revisar(M, VARS, diag({ perdidos: 120 }), 400).find((p) => p.titulo === 'Hay respuestas en blanco')?.nivel).toBe('error')
    expect(revisar(M, VARS, diag({ distintos: 1, desviacion: 0 }), 400).some((p) => p.nivel === 'error' && p.titulo.includes('todos respondieron lo mismo'))).toBe(true)
    expect(revisar(M, VARS, diag({ distintos: 4 }), 400).some((p) => p.titulo.includes('cuatro opciones'))).toBe(true)
  })
  it('gradúa el tamaño de la muestra', () => {
    expect(revisar(M, VARS, null, 80).some((p) => p.titulo === 'La muestra es pequeña para este modelo')).toBe(true)
    expect(revisar(M, VARS, null, 150).some((p) => p.titulo === 'La muestra es justa')).toBe(true)
  })
  it('sin relaciones avisa de que solo es medición; con un concepto suelto, lo nombra', () => {
    const cfa = analizar('clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3').modelo
    expect(revisar(cfa, VARS, null, 400).some((p) => p.titulo === 'No hay relaciones entre los conceptos')).toBe(true)
    const suelto = analizar('clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima').modelo
    expect(revisar(suelto, VARS, null, 400).find((p) => p.titulo.startsWith('Hay conceptos que no se relacionan'))?.detalle).toContain('«desempeno»')
  })
  it('una variable de texto o inexistente impide estimar', () => {
    const vars = VARS.map((v) => (v.nombre === 'cli1' ? { ...v, tipo: 'texto' as const } : v)).filter((v) => v.nombre !== 'des3')
    const ps = revisar(M, vars, null, 400)
    expect(ps.some((p) => p.nivel === 'error' && p.titulo.includes('no son numéricas'))).toBe(true)
    expect(ps.some((p) => p.nivel === 'error' && p.titulo.includes('no están en los datos'))).toBe(true)
  })
})

describe('nombres y edición', () => {
  it('convierte lo tecleado en un nombre válido', () => {
    expect(nombreValido('Clima laboral')).toBe('Clima_laboral')
    expect(nombreValido(' Desempeño  año ')).toBe('Desempeno_ano')
    expect(nombreValido('2do factor')).toBe('c_2do_factor')
  })
  it('renombra en todas las relaciones y limpia las huérfanas', () => {
    const r = renombrarLatente(M, 'clima', 'Clima_laboral')
    expect(r.latentes[0]).toBe('Clima_laboral')
    expect(r.regresiones).toContainEqual(['compromiso', 'Clima_laboral'])
    const sin = sinHuerfanas({ ...M, cargas: M.cargas.filter(([, i]) => i !== 'cli3') })
    expect(sin.observadas).not.toContain('cli3')
  })
})
