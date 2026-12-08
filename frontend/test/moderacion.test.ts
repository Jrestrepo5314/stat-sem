import { describe, expect, it } from 'vitest'
import { analizar, generar } from '../src/sem/sintaxis'
import { hipotesis, lecturaDeLaSintaxis, mediaciones } from '../src/sem/revision'

describe('interacciones (moderación): x:m como predictor', () => {
  const texto = 'FU =~ fu1 + fu2\nUP =~ up1 + up2\nIA =~ ia1 + ia2\nUP ~ FU\nIA ~ FU + UP + FU:UP'
  it('la interacción es un nodo más del modelo y se vuelve a escribir igual', () => {
    const { modelo, errores } = analizar(texto)
    expect(errores).toEqual([])
    expect(modelo.observadas).toContain('FU:UP')
    expect(modelo.regresiones).toContainEqual(['IA', 'FU:UP'])
    expect(generar(modelo)).toBe(texto)
  })
  it('admite espacios alrededor de los dos puntos', () => {
    expect(analizar('y ~ x + m + x : m').modelo.regresiones).toContainEqual(['y', 'x:m'])
  })
  it('solo vale como predictor: no puede medir un constructo ni ser lo explicado', () => {
    expect(analizar('F =~ a + b:c').errores.length).toBe(1)
    expect(analizar('x:m ~ y').errores.length).toBe(1)
    expect(analizar('y ~ x:m:z').errores.length).toBe(1)
  })
  it('se lee como moderación y no cuenta como mediación', () => {
    const { modelo } = analizar(texto)
    expect(hipotesis(modelo)).toContain('H4: el efecto de FU sobre IA depende de UP (moderación).')
    expect(mediaciones(modelo)).toEqual([['FU', 'UP', 'IA']])
    expect(lecturaDeLaSintaxis(modelo).find((l) => l.linea.startsWith('IA ~'))?.lectura).toBe('«IA» depende de FU y UP. El efecto de FU cambia según UP.')
  })
})
