// Prueba de humo: en el asistente SEM se pueden marcar varias preguntas de un concepto de una vez
// (Mayús + clic, bloques por prefijo, «marcar las que se ven» y «quitar las marcadas»).
// Uso: URL=http://127.0.0.1:8013 node test/ui_multiseleccion.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'

const URL = process.env.URL || 'http://127.0.0.1:5173'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,950'] })
const page = await browser.newPage()
await page.setViewport({ width: 1500, height: 950 })
const errores = []
page.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const fallo = (m) => errores.push('comprobación: ' + m)
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel} (o está deshabilitado)`)
}
const marcadas = () => page.evaluate(() => [...document.querySelectorAll('.guia-tarjeta')].pop().querySelectorAll('.guia-items input:checked').length)
const orden = () => page.evaluate(() => [...[...document.querySelectorAll('.guia-tarjeta')].pop().querySelectorAll('.guia-items code')].map((c) => c.textContent))
/** Clic real del ratón sobre la casilla de una variable, con o sin Mayús. */
const clicCasilla = async (variable, mayus = false) => {
  const h = await page.evaluateHandle((v) => [...[...document.querySelectorAll('.guia-tarjeta')].pop().querySelectorAll('.guia-items label')].find((l) => l.querySelector('code').textContent === v).querySelector('input'), variable)
  await h.evaluate((e) => e.scrollIntoView({ block: 'center' }))
  if (mayus) await page.keyboard.down('Shift')
  await h.click()
  if (mayus) await page.keyboard.up('Shift')
  await espera(200)
}

await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la encuesta de ejemplo')
await page.waitForSelector('.pestanas')
await clicTexto('.menu > button', 'SEM')
await clicTexto('.menu-item', 'Construir un modelo')
await page.waitForSelector('.guia-sem')
await clicTexto('.guia-cuerpo button', '+ Añadir un concepto')
await page.waitForSelector('.guia-tarjeta .guia-items')
const antes = await orden()

// 1. Mayús + clic marca todo el tramo
await clicCasilla('cli1')
await clicCasilla('com1', true)
const tramo = antes.slice(antes.indexOf('cli1'), antes.indexOf('com1') + 1)
if (await marcadas() !== tramo.length) fallo(`Mayús + clic debía marcar ${tramo.length} (de cli1 a com1) y marcó ${await marcadas()}`)
if (JSON.stringify(await orden()) !== JSON.stringify(antes)) fallo('la lista cambió de orden al marcar: debe quedarse quieta')
await page.screenshot({ path: `${OUT}/ms1_mayus_clic.png` })

// 2. quitar todas las marcadas de una vez
await clicTexto('.guia-acciones button', 'Quitar las')
await espera(250)
if (await marcadas() !== 0) fallo('«Quitar las marcadas» no dejó la lista vacía')

// 3. un bloque por prefijo acota la lista, y «marcar las que se ven» las toma todas
const bloques = await page.evaluate(() => [...document.querySelectorAll('.guia-bloque')].map((b) => b.textContent.trim()))
console.log('bloques:', bloques.join(' | '))
if (!bloques.some((b) => b.startsWith('des'))) fallo('faltan los bloques por prefijo (cli, com, des)')
await clicTexto('.guia-bloque', 'des')
await espera(250)
const vistas = await orden()
if (vistas.length !== 3 || !vistas.every((v) => v.startsWith('des'))) fallo('el bloque «des» debía dejar a la vista des1, des2 y des3: ' + vistas.join(','))
await clicTexto('.guia-acciones button', 'Marcar las 3 que se ven')
await espera(300)
if (await marcadas() !== 3) fallo('«Marcar las que se ven» no marcó las tres')
if (!(await page.evaluate(() => [...document.querySelectorAll('.guia-cuenta')].pop().textContent)).includes('3 preguntas')) fallo('el contador no dice 3 preguntas')
await page.screenshot({ path: `${OUT}/ms2_bloque.png` })

// 4. lo que ya mide otro concepto no se toca al marcar en bloque
await clicTexto('.guia-cuerpo button', '+ Añadir otro concepto')
await espera(300)
await clicTexto('.guia-bloque', 'des')          // en la tarjeta nueva el filtro es propio: hay que buscar el último botón
await page.evaluate(() => { const t = [...document.querySelectorAll('.guia-tarjeta')].pop(); [...t.querySelectorAll('.guia-bloque')].find((b) => b.textContent.trim().startsWith('des')).click() })
await espera(250)
const boton = await page.evaluate(() => [...[...document.querySelectorAll('.guia-tarjeta')].pop().querySelectorAll('.guia-acciones button')][0].textContent.trim() + '|' + [...[...document.querySelectorAll('.guia-tarjeta')].pop().querySelectorAll('.guia-acciones button')][0].disabled)
if (!boton.includes('Marcar las 0') || !boton.endsWith('true')) fallo('las preguntas de otro concepto no deben poder marcarse en bloque: ' + boton)

if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('selección múltiple: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
