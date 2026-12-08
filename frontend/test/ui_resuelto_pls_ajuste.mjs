// El ejemplo resuelto de PLS-SEM con mediación y ajuste global: abre la base con el modelo en el lienzo y el
// estimador ya en PLS-SEM; al estimar sale la tabla «Ajuste global del modelo» con el SRMR de la solución publicada.
// Uso: URL=http://127.0.0.1:8013 node test/ui_resuelto_pls_ajuste.mjs [carpeta_capturas]   (con los ejemplos cargados)
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'node:fs'
const URL = process.env.URL || 'http://127.0.0.1:8013'
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1500,950'] })
const p = await b.newPage(); await p.setViewport({ width: 1500, height: 950 })
const errores = []; p.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clic = (sel, texto) => p.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el) return false; el.click(); return true }, sel, texto)
await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await p.goto(URL, { waitUntil: 'networkidle0' })

await clic('.menu > button', 'Archivo'); await clic('.menu-item', 'Ejemplos resueltos…') || errores.push('no encontré la entrada a los ejemplos resueltos')
await p.waitForSelector('.tarjeta-resuelto', { timeout: 20000 })
const abierto = await p.evaluate(() => {
  const t = [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes('PLS-SEM con mediación y ajuste global'))
  const boton = t && [...t.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Abrir la base y el modelo')
  if (!boton) return false
  boton.click(); return true
})
if (!abierto) errores.push('la tarjeta «PLS-SEM con mediación y ajuste global» no ofrece «Abrir la base y el modelo»')
else {
  await p.waitForSelector('.lienzo-sem textarea', { timeout: 30000 })
  await p.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 16, { timeout: 10000 }).catch(() => errores.push('el lienzo no dibujó los 16 nodos del modelo'))
  const estimador = await p.evaluate(() => [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith('Estimador')).querySelector('select').value)
  if (estimador !== 'PLS') errores.push('el lienzo no abrió en PLS-SEM: ' + estimador)
  await clic('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
  await p.waitForFunction(() => document.querySelectorAll('.salida').length > 0, { timeout: 120000 })
  await espera(500)
  await clic('.lienzo-sem button, .modal button', 'Cerrar')
  await espera(400)
  const filas = await p.evaluate(() => {
    const bloques = [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')]
    const aj = bloques.find((x) => x.querySelector('h4')?.textContent === 'Ajuste global del modelo')
    aj?.scrollIntoView({ block: 'center' })
    return aj ? [...aj.querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((c) => c.textContent.trim())) : null
  })
  if (!filas) errores.push('falta la tabla «Ajuste global del modelo»')
  else {
    // los mismos valores de la solución publicada
    if (filas.length !== 2 || !filas[0][0].startsWith('Saturado') || !filas[1][0].startsWith('Estimado')) errores.push('filas del ajuste: ' + JSON.stringify(filas))
    else if (filas[0][1] !== '0.027' || filas[1][1] !== '0.036' || filas[1][3] !== 'Buen ajuste') errores.push('SRMR distinto del de la solución: ' + JSON.stringify(filas))
  }
  await espera(400)
  await p.screenshot({ path: OUT + '/ra1_ajuste_del_ejemplo.png' })
}
await b.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_resuelto_pls_ajuste: todo en orden')
