// Prueba de humo de: ANOVA de medidas repetidas, regresión ordinal, predicciones de la regresión lineal y guardar el
// conglomerado como variable. Usa la encuesta de ejemplo.
// Uso: URL=http://127.0.0.1:8013 node test/ui_avanzados.mjs [carpeta_capturas]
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
const abrir = async (titulo) => { await clicTexto('.menu > button', 'Analizar'); await clicTexto('.menu-item', titulo); await page.waitForSelector('.dialogo-analisis') }
const mover = async (variable, campo) => {
  await page.evaluate((variable) => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith(variable + ' ') || li.textContent.trim() === variable).click(), variable)
  await page.evaluate((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('button.flecha').click(), campo)
  await espera(100)
}
const escribirEn = async (campo, valor) => {
  const h = await page.evaluateHandle((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('input[type=text], textarea'), campo)
  await h.click(); await h.type(valor)
}
let nSalidas = 0
const aceptar = async () => {
  nSalidas += 1
  await clicTexto('.dialogo-analisis button', 'Aceptar')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length === n, { timeout: 40000 }, nSalidas)
  await espera(400)
}
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)
const figuras = () => page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('img.figura-salida')].filter((i) => i.complete && i.naturalWidth > 0).length)
const debe = (texto, piezas, que) => { for (const x of piezas) if (!texto.includes(x)) fallo(`${que} no muestra «${x}»`) }
const resumen = () => page.$eval('.pestanas .tenue', (e) => e.textContent)

await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la encuesta de ejemplo')
await page.waitForSelector('.pestanas')
const antes = await resumen()

await abrir('ANOVA de medidas repetidas')
for (const v of ['cli1', 'cli2', 'cli3']) await mover(v, 'Mediciones')
await aceptar()
debe(await ultima(), ['Prueba de esfericidad de Mauchly', 'Greenhouse-Geisser', 'Pruebas de efectos intra-sujetos', 'Comparaciones por pares (Bonferroni)'], 'Medidas repetidas')
if (await figuras() !== 1) fallo('medidas repetidas no muestra el perfil de las medias')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, document.querySelector('.contenido-salidas').scrollHeight))
await page.screenshot({ path: `${OUT}/av1_medidas_repetidas.png` })

await abrir('Regresión ordinal')
await mover('cli1', 'Dependiente'); await mover('salario', 'Independientes'); await mover('antiguedad', 'Independientes')
await aceptar()
debe(await ultima(), ['Estimaciones de los parámetros', 'Exp(B)', 'Umbrales', 'Nagelkerke', 'momios proporcionales'], 'Regresión ordinal')

await abrir('Regresión lineal')
await mover('salario', 'Dependiente'); await mover('antiguedad', 'Independientes')
await escribirEn('Predecir para estos valores', 'antiguedad = 5\nantiguedad = 400')
await page.screenshot({ path: `${OUT}/av2_dialogo_prediccion.png` })
await aceptar()
const rg = await ultima()
debe(rg, ['Predicciones', 'Intervalo de predicción 95 %', 'antiguedad = 5', 'extrapolación'], 'Regresión con predicciones')

await abrir('Conglomerados de K-medias')
await mover('salario', 'Variables'); await mover('antiguedad', 'Variables')
await escribirEn('Guardar el conglomerado', 'segmento')
await aceptar()
debe(await ultima(), ['Se creó la variable segmento'], 'K-medias guardando la variable')
await espera(600)
const despues = await resumen()
const n = (t) => Number(/(\d+) variables/.exec(t)?.[1])
if (n(despues) !== n(antes) + 1) fallo(`la base debía ganar una variable: «${antes}» → «${despues}»`)
// la variable nueva ya se puede usar como factor
await abrir('ANOVA de un factor')
await mover('salario', 'Lista de dependientes'); await mover('segmento', 'Factor')
await aceptar()
debe(await ultima(), ['Conglomerado 1', 'Comparaciones múltiples (Tukey HSD)'], 'ANOVA con el conglomerado como factor')

console.log('salidas:', nSalidas)
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('análisis avanzados: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
