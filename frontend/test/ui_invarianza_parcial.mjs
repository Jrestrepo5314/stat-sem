// Invarianza parcial: con una base donde dos preguntas se comportan distinto en un grupo (test/datos/encuesta_no_invariante.sav:
// en los hombres com2 pesa menos y des1 parte de más arriba), la app las encuentra, las libera y sigue evaluando.
// Uso: URL=http://127.0.0.1:8013 node test/ui_invarianza_parcial.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
const URL = process.env.URL || 'http://127.0.0.1:8013'
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1700,1000'] })
const p = await b.newPage(); await p.setViewport({ width: 1700, height: 1000 })
const errores = []; p.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clic = (sel, texto) => p.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el) return false; el.click(); return true }, sel, texto)
const MODELO = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ clima + compromiso'

await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await p.goto(URL, { waitUntil: 'networkidle0' })
await (await p.$('input[type=file]')).uploadFile(resolve('test/datos/encuesta_no_invariante.sav'))
await p.waitForSelector('.ag-row', { timeout: 20000 })
await clic('.menu > button', 'SEM'); await clic('.menu-item', 'Construir un modelo')
await p.waitForSelector('.lienzo-sem', { timeout: 20000 })
await clic('.conmutador-modo button', 'Modo avanzado')
await p.waitForSelector('.lienzo-sem textarea')
await p.evaluate((texto) => {
  const t = document.querySelector('.lienzo-sem textarea')
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(t, texto)
  t.dispatchEvent(new Event('input', { bubbles: true }))
}, MODELO)
await p.waitForFunction(() => [...document.querySelectorAll('.panel-sintaxis label')].some((x) => x.textContent.trim().startsWith('Comparar grupos')), { timeout: 15000 })
await espera(500)
await p.evaluate(() => {
  const s = [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith('Comparar grupos')).querySelector('select')
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, 'sexo')
  s.dispatchEvent(new Event('change', { bubbles: true }))
})
await clic('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await p.waitForFunction(() => document.querySelectorAll('.salida').length > 0, { timeout: 120000 })
await espera(500)
await clic('.lienzo-sem button, .modal button', 'Cerrar')
await espera(400)
const t = await p.evaluate(() => {
  const r = {}
  for (const bl of [...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')) {
    const tb = bl.querySelector('table.tabla-salida'); if (!tb) continue
    r[bl.querySelector('h4').textContent] = { filas: [...tb.querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((x) => x.textContent)), notas: bl.textContent }
  }
  return r
})
const inv = Object.entries(t).find(([k]) => k.startsWith('Invarianza de medida entre grupos'))?.[1]
if (!inv) errores.push('falta la tabla de invarianza')
else {
  const niveles = inv.filas.map((f) => f[0]).join(' | ')
  if (niveles !== 'Configural | Métrica | Métrica parcial | Escalar (con lo liberado antes) | Escalar parcial | Estricta (con lo liberado antes)') errores.push('niveles: ' + niveles)
  if (!inv.notas.includes('invarianza parcial en los niveles métrico y escalar')) errores.push('la conclusión no habla de la invarianza parcial')
}
const lib = t['Invarianza parcial: lo que se dejó libre entre grupos']
if (!lib || lib.filas.map((f) => f[2]).join(' | ') !== 'Carga de com2 en compromiso | Punto de partida (intercepto) de des1') errores.push('lo liberado: ' + JSON.stringify(lib?.filas))
const med = t['Medias latentes: diferencias entre grupos']
if (!med || med.filas.length !== 3) errores.push('medias latentes con invarianza parcial: ' + JSON.stringify(med?.filas))
else if (!med.notas.includes('escalar parcial')) errores.push('la nota de las medias no dice que la invarianza es parcial')
await p.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')].find((x) => x.querySelector('h4')?.textContent.startsWith('Invarianza parcial'))?.scrollIntoView({ block: 'start' }))
await espera(400)
await p.screenshot({ path: OUT + '/ip1_invarianza_parcial.png' })
await b.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_invarianza_parcial: todo en orden')
