import { describe, expect, it } from 'vitest'
import { analizar, dimensionesDe, generar, proponerCadena, superiorDe } from '../src/sem/sintaxis'
import { gradosDeLibertad, itemsDe, lecturaDeLaSintaxis, revisar } from '../src/sem/revision'
import { disponer } from '../src/sem/disposicion'
import { modeloDeGrafo } from '../src/sem/grafo'
import { compatibles } from '../src/sem/sintaxis'

const texto = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\nactitud =~ clima + compromiso\ndesempeno ~ actitud'

describe('constructos de orden superior: G =~ F1 + F2', () => {
  const { modelo, errores } = analizar(texto)
  it('las dimensiones son constructos, no variables de los datos', () => {
    expect(errores).toEqual([])
    expect(modelo.observadas).not.toContain('clima')
    expect(dimensionesDe(modelo, 'actitud')).toEqual(['clima', 'compromiso'])
    expect(itemsDe(modelo, 'actitud')).toEqual([])
    expect(superiorDe(modelo, 'clima')).toBe('actitud')
    expect(superiorDe(modelo, 'desempeno')).toBeUndefined()
    expect(generar(modelo)).toBe(texto)
  })
  it('la revisión lo reconoce y no lo cuenta como concepto sin preguntas ni como suelto', () => {
    const vars = modelo.observadas.map((nombre) => ({ nombre, tipo: 'numerica' })) as never
    const puntos = revisar(modelo, vars, null, 400)
    expect(puntos.filter((p) => p.nivel === 'error')).toEqual([])
    expect(puntos.some((p) => p.titulo === '«actitud» es un concepto general con 2 dimensiones')).toBe(true)
    expect(puntos.some((p) => p.titulo.startsWith('Hay conceptos que no se relacionan'))).toBe(false)
    expect(lecturaDeLaSintaxis(modelo).find((l) => l.linea.startsWith('actitud'))?.lectura).toBe('«actitud» es un concepto general que agrupa a clima y compromiso.')
  })
  it('los grados de libertad coinciden con los del estimador (24 en lavaan)', () => {
    expect(gradosDeLibertad(modelo).gl).toBe(24)
  })
  it('avisa si una dimensión tiene flechas propias o si solo hay una dimensión', () => {
    const propias = analizar(texto + '\ndesempeno ~ clima').modelo
    expect(revisar(propias, [], null, 400).some((p) => p.titulo === 'Hay dimensiones con relaciones propias')).toBe(true)
    const una = analizar(texto.replace('actitud =~ clima + compromiso', 'actitud =~ clima')).modelo
    expect(revisar(una, [], null, 400).some((p) => p.nivel === 'error' && p.titulo.includes('una sola dimensión'))).toBe(true)
  })
  it('la cadena propuesta salta las dimensiones', () => {
    expect(proponerCadena(modelo).regresiones).toEqual([['actitud', 'desempeno']])
  })
  it('en el diagrama las dimensiones quedan a la izquierda del constructo general, cada una con sus ítems debajo', () => {
    const pos = disponer(modelo)
    expect(pos.clima.x).toBeLessThan(pos.actitud.x)
    expect(pos.compromiso.x).toBeLessThan(pos.actitud.x)
    expect(pos.actitud.x).toBeLessThan(pos.desempeno.x)
    expect(pos.clima.y).not.toBe(pos.compromiso.y)
    expect(pos.cli1.y).toBeGreaterThan(pos.clima.y)
  })
  it('las estimaciones del servidor casan con el modelo del lienzo', () => {
    const nodos = [...modelo.latentes.map((id) => ({ id, tipo: 'latente' as const })), ...modelo.observadas.map((id) => ({ id, tipo: 'observada' as const }))]
    const aristas = [...modelo.cargas.map(([a, b], i) => ({ id: `c${i}`, origen: a, destino: b, tipo: 'carga' as const, valor: 0.8, p: 0.001 })),
      { id: 'r0', origen: 'actitud', destino: 'desempeno', tipo: 'regresion' as const, valor: 0.4, p: 0.001 }]
    expect(compatibles(modeloDeGrafo({ tipo: 'grafo', titulo: '', nodos, aristas } as never), modelo)).toBe(true)
  })
})
