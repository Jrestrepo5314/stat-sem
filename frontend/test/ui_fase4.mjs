// Prueba de humo de la fase 4: ANCOVA, MANOVA, regresión multinomial, análisis discriminante, serie de tiempo,
// agregar y fundir archivos. Usa la encuesta de ejemplo.
// Uso: URL=http://127.0.0.1:8013 node test/ui_fase4.mjs [carpeta_capturas]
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
const abrir = async (menu, titulo) => { await clicTexto('.menu > button', menu); await clicTexto('.menu-item', titulo); await page.waitForSelector('.dialogo-analisis') }
const mover = async (variable, campo) => {
  await page.evaluate((variable) => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith(variable + ' ') || li.textContent.trim() === variable).click(), variable)
  await page.evaluate((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('button.flecha').click(), campo)
  await espera(100)
}
let nSalidas = 0
const aceptar = async () => {
  nSalidas += 1
  await clicTexto('.dialogo-analisis button', 'Aceptar')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length === n, { timeout: 40000 }, nSalidas)
  await espera(450)
}
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)
const figuras = () => page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('img.figura-salida')].filter((i) => i.complete && i.naturalWidth > 0).length)
const debe = (texto, piezas, que) => { for (const x of piezas) if (!texto.includes(x)) fallo(`${que} no muestra «${x}»`) }
const resumen = () => page.$eval('.pestanas .tenue', (e) => e.textContent)

await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la encuesta de ejemplo')
await page.waitForSelector('.pestanas')

await abrir('Analizar', 'ANCOVA')
await mover('salario', 'Variable dependiente'); await mover('area', 'Factor'); await mover('antiguedad', 'Covariables')
await aceptar()
debe(await ultima(), ['Homogeneidad de las pendientes', 'Medias marginales estimadas', 'Eta cuadrado parcial'], 'ANCOVA')

await abrir('Analizar', 'MANOVA')
await mover('cli1', 'Variables dependientes'); await mover('com1', 'Variables dependientes'); await mover('area', 'Factor')
await aceptar()
debe(await ultima(), ['Lambda de Wilks', 'Traza de Pillai', 'Pruebas univariadas'], 'MANOVA')

await abrir('Analizar', 'Regresión logística multinomial')
await mover('area', 'Dependiente'); await mover('salario', 'Independientes'); await mover('antiguedad', 'Independientes')
await aceptar()
debe(await ultima(), ['Categoría de referencia', 'Exp(B)', 'Porcentaje global'], 'Regresión multinomial')

await abrir('Analizar', 'Análisis discriminante')
await mover('area', 'Variable de agrupación'); await mover('salario', 'Independientes'); await mover('antiguedad', 'Independientes')
await aceptar()
debe(await ultima(), ['Autovalores', 'Lambda de Wilks', 'Coeficientes estandarizados', 'Resultados de la clasificación'], 'Análisis discriminante')

await abrir('Analizar', 'Serie de tiempo')
await mover('salario', 'Variable de la serie')
await page.screenshot({ path: `${OUT}/f4_dialogo_serie.png` })
await aceptar()
debe(await ultima(), ['Bondad del ajuste', 'Pronósticos', 'MAPE'], 'Serie de tiempo')
if (await figuras() !== 1) fallo('la serie de tiempo no dibujó su gráfico')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, document.querySelector('.contenido-salidas').scrollHeight))
await page.screenshot({ path: `${OUT}/f4_serie.png` })

// --- agregar: una fila por área, en una base nueva
await abrir('Datos', 'Agregar')
await mover('area', 'Variables de segmentación'); await mover('salario', 'Variables que se resumen')
await aceptar()
debe(await ultima(), ['Se abrió una base nueva', 'N_casos', 'salario_media'], 'Agregar')
const rs = await resumen()
const filasAgregadas = Number(/(\d+) casos/.exec(rs)?.[1])
if (!rs.includes('agregado') || !(filasAgregadas >= 2 && filasAgregadas <= 10)) fallo('debía abrirse la base agregada, con una fila por área: ' + rs)

// --- fundir: a la base agregada se le ponen debajo los casos de la encuesta
await abrir('Datos', 'Fundir archivos')
const opciones = await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis select')][0] ? [...[...document.querySelectorAll('.dialogo-analisis select')][0].options].map((o) => o.textContent) : [])
if (!opciones.some((o) => o.includes('encuesta_demo'))) fallo('el cuadro de fundir debía ofrecer la encuesta abierta: ' + opciones.join(' | '))
await page.evaluate(() => { const sel = [...document.querySelectorAll('.dialogo-analisis select')][0]; const op = [...sel.options].find((o) => o.textContent.includes('encuesta_demo')); const set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set; set.call(sel, op.value); sel.dispatchEvent(new Event('change', { bubbles: true })) })
await espera(150)
await page.screenshot({ path: `${OUT}/f4_dialogo_fundir.png` })
await aceptar()
debe(await ultima(), ['Fundir archivos: añadir casos', 'Base nueva'], 'Fundir archivos')
const rf = await resumen()
if (!rf.includes('fundido') || Number(/(\d+) casos/.exec(rf)?.[1]) !== filasAgregadas + 400) fallo(`la base fundida debía tener ${filasAgregadas + 400} casos: ` + rf)

console.log('salidas:', nSalidas)
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('fase 4: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
