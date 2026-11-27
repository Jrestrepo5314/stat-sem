// Prueba de humo del menú «Pruebas no paramétricas» y del Levene con la mediana, con la base
// del taller GAR-03 abierta desde la pantalla vacía.
// Uso: URL=http://127.0.0.1:8011 node test/ui_no_parametricas.mjs [carpeta_capturas]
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
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel}`)
}
const abrir = async (titulo) => { await clicTexto('.menu > button', 'Analizar'); await clicTexto('.menu-item', titulo); await page.waitForSelector('.dialogo-analisis') }
/** Pasa una variable de la lista al campo cuya etiqueta empieza por `campo`. */
const mover = async (variable, campo) => {
  await page.evaluate((variable) => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith(variable + ' ') || li.textContent.trim() === variable).click(), variable)
  await page.evaluate((campo) => {
    const c = [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo))
    c.querySelector('button.flecha').click()
  }, campo)
  await espera(120)
}
const escribir = async (campo, valor) => {
  const h = await page.evaluateHandle((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('input'), campo)
  await h.click(); await h.type(valor)
}
const salidas = () => page.evaluate(() => document.querySelectorAll('.salida').length)
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)

await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la base del taller GAR-03')
await page.waitForSelector('.pestanas')
if (!(await page.$eval('.pestanas .tenue', (e) => e.textContent)).includes('120 casos')) fallo('la base del taller no abrió con 120 casos')

// --- U de Mann-Whitney
await abrir('U de Mann-Whitney')
await mover('ventas', 'Variables para contrastar'); await mover('vende_en_linea', 'Variable de agrupación')
await escribir('Grupo 1', '1'); await escribir('Grupo 2', '2')
await page.screenshot({ path: `${OUT}/np1_dialogo_mann_whitney.png` })
await clicTexto('.dialogo-analisis button', 'Aceptar')
await page.waitForFunction(() => document.querySelectorAll('.salida').length === 1, { timeout: 20000 })
const mw = await ultima()
for (const x of ['2012', '1572', '0.12']) if (!mw.replace(/[.,](?=\d{3}\b)/g, '').includes(x) && !mw.includes(x.replace('.', ','))) fallo(`Mann-Whitney no muestra ${x}`)
if (!/0[.,]247/.test(mw) || !/Sig\. = 0\.248/.test(mw)) fallo('Mann-Whitney no muestra p = 0.247 (y 0.248 con corrección de continuidad)')

// --- Kruskal-Wallis
await abrir('H de Kruskal-Wallis')
await mover('ventas', 'Lista de dependientes'); await mover('sector', 'Factor')
await clicTexto('.dialogo-analisis button', 'Aceptar')
await page.waitForFunction(() => document.querySelectorAll('.salida').length === 2, { timeout: 20000 })
const kw = await ultima()
if (!/2[.,]25/.test(kw) || !/0[.,]522/.test(kw)) fallo('Kruskal-Wallis no muestra H = 2.25 y p = 0.522')
if (!kw.includes('Comercio') || !kw.includes('Rango promedio')) fallo('Kruskal-Wallis no muestra los rangos por sector')

// --- prueba T con Levene centrado en la mediana
await abrir('Prueba T para muestras independientes')
await mover('ventas', 'Variables para contrastar'); await mover('vende_en_linea', 'Variable de agrupación')
await escribir('Grupo 1', '1'); await escribir('Grupo 2', '2')
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis label')].find((l) => l.textContent.includes('Brown-Forsythe')).querySelector('input').click())
await clicTexto('.dialogo-analisis button', 'Aceptar')
await page.waitForFunction(() => document.querySelectorAll('.salida').length === 3, { timeout: 20000 })
const tt = await ultima()
if (!/0[.,]325/.test(tt) || !/0[.,]077/.test(tt) || !tt.includes('Brown-Forsythe')) fallo('la prueba T no muestra Levene con la media (0.077) y con la mediana (0.325)')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, 0))
await page.screenshot({ path: `${OUT}/np2_resultados.png` })
console.log('salidas:', await salidas())
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('no paramétricas: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
