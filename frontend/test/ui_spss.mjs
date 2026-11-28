// Prueba de humo de los módulos tipo SPSS, Bayes y Montecarlo.
// Bayes y Montecarlo se prueban SIN base de datos abierta; el resto, con la encuesta de ejemplo.
// Uso: URL=http://127.0.0.1:8013 node test/ui_spss.mjs [carpeta_capturas]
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
let nSalidas = 0
const aceptar = async () => {
  nSalidas += 1
  await clicTexto('.dialogo-analisis button', 'Aceptar')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length === n, { timeout: 40000 }, nSalidas)
  await espera(350)
}
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)
const figuras = () => page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('img.figura-salida')].filter((i) => i.complete && i.naturalWidth > 0).length)
const debe = (texto, piezas, que) => { for (const x of piezas) if (!texto.includes(x)) fallo(`${que} no muestra «${x}»`) }

await page.goto(URL, { waitUntil: 'networkidle0' })

// --- sin base de datos: el resto del menú está apagado, pero Bayes y Montecarlo se pueden usar
await clicTexto('.menu > button', 'Analizar')
const estado = await page.evaluate(() => [...document.querySelectorAll('.menu-item')].map((e) => [e.textContent.trim(), e.disabled]))
const activos = estado.filter(([, d]) => !d).map(([t]) => t)
if (activos.length !== 3 || !activos.every((t) => /Bayes|Montecarlo/.test(t))) fallo(`sin datos debían estar activos solo Bayes y Montecarlo: ${activos.join(' | ')}`)
if (estado.length !== 39) fallo(`el menú Analizar debía tener 39 análisis y tiene ${estado.length}`)
await clicTexto('.menu-item', 'Teorema de Bayes: una prueba')
await page.waitForSelector('.dialogo-analisis')
if (await page.$('.dialogo-analisis .lista-disponibles')) fallo('la calculadora de Bayes no debe mostrar la lista de variables')
await page.screenshot({ path: `${OUT}/sp1_dialogo_bayes.png` })
await aceptar()
debe(await ultima(), ['8.33 %', 'Frecuencias naturales', '1,080', 'paradoja de la tasa base'], 'Bayes (una prueba)')
if (await figuras() !== 1) fallo('Bayes no muestra su gráfico')

await abrir('Teorema de Bayes: varias hipótesis')
await aceptar()
debe(await ultima(), ['Proveedor C', 'Posterior (%)', '34.48'], 'Bayes (varias hipótesis)')

await abrir('Simulación de Montecarlo')
const modelo = await page.$eval('.dialogo-analisis textarea', (e) => e.value)
if (!modelo.includes('utilidad = ventas * (precio - costo_unitario) - costo_fijo')) fallo('Montecarlo no trae el modelo de ejemplo')
await page.screenshot({ path: `${OUT}/sp2_dialogo_montecarlo.png` })
await aceptar()
const mc = await ultima()
debe(mc, ['Resultado: utilidad', 'Percentil 5', 'Percentil 95', 'Análisis de sensibilidad', 'Probabilidad de un resultado negativo'], 'Montecarlo')
if (await figuras() !== 3) fallo('Montecarlo debe mostrar el histograma, el tornado y la araña')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, document.querySelector('.contenido-salidas').scrollHeight))
await page.screenshot({ path: `${OUT}/sp3_montecarlo.png` })
// un modelo mal escrito se explica en el propio cuadro o en la salida, sin romper la página
await abrir('Simulación de Montecarlo')
await page.$eval('.dialogo-analisis textarea', (e) => { const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set; set.call(e, 'x = normal(10)\ny = x'); e.dispatchEvent(new Event('input', { bubbles: true })) })
await aceptar()
debe(await ultima(), ['Línea 1', 'normal(media, desviación)'], 'Montecarlo con un error')

// --- con la encuesta de ejemplo
await clicTexto('.menu > button', 'Archivo')
const ejemplo = await page.evaluate(() => { const b = [...document.querySelectorAll('.menu-item')].find((e) => /ejemplo|demostración|encuesta/i.test(e.textContent)); if (b) b.click(); return b ? b.textContent.trim() : '' })
if (!ejemplo) { await page.keyboard.press('Escape'); await page.goto(`${URL}/?ejemplo=encuesta_demo`, { waitUntil: 'networkidle0' }); nSalidas = 0 }
await page.waitForSelector('.pestanas', { timeout: 20000 })
nSalidas = await page.evaluate(() => document.querySelectorAll('.salida').length)

await abrir('Análisis de fiabilidad')
for (const v of ['cli1', 'cli2', 'cli3']) await mover(v, 'Ítems de la escala')
await aceptar()
debe(await ultima(), ['Alfa de Cronbach', 'Correlación ítem-total corregida', 'Alfa si se elimina el ítem'], 'Fiabilidad')

await abrir('Análisis factorial exploratorio')
for (const v of ['cli1', 'cli2', 'cli3', 'com1', 'com2', 'com3', 'des1', 'des2', 'des3']) await mover(v, 'Variables')
await aceptar()
const af = await ultima()
debe(af, ['Kaiser-Meyer-Olkin', 'Varianza total explicada', 'Matriz de componentes rotados', 'Comunalidades'], 'Análisis factorial')
if (await figuras() !== 1) fallo('el factorial no muestra el gráfico de sedimentación')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, document.querySelector('.contenido-salidas').scrollHeight))
await page.screenshot({ path: `${OUT}/sp4_factorial.png` })

await abrir('Conglomerados de K-medias')
await mover('salario', 'Variables'); await mover('antiguedad', 'Variables')
await aceptar()
debe(await ultima(), ['Centros de los conglomerados', 'Número de casos en cada conglomerado'], 'K-medias')
if (await figuras() !== 1) fallo('K-medias no muestra el método del codo')

await abrir('Conglomerados jerárquicos')
await mover('salario', 'Variables'); await mover('antiguedad', 'Variables')
await aceptar()
debe(await ultima(), ['Historial de conglomeración', 'Solución sugerida'], 'Conglomerados jerárquicos')

await abrir('Regresión logística binaria')
await mover('sexo', 'Dependiente'); await mover('salario', 'Independientes'); await mover('antiguedad', 'Independientes')
await aceptar()
debe(await ultima(), ['Variables en la ecuación', 'Exp(B)', 'Tabla de clasificación', 'Nagelkerke'], 'Regresión logística')

await abrir('Correlaciones parciales')
await mover('cli1', 'Variables'); await mover('com1', 'Variables'); await mover('antiguedad', 'Controlando por')
await aceptar()
debe(await ultima(), ['Correlación parcial', 'Correlación de orden cero'], 'Correlaciones parciales')

await abrir('Diagrama de dispersión')
await mover('antiguedad', 'Eje X'); await mover('salario', 'Eje Y')
await aceptar()
if (await figuras() !== 1) fallo('la dispersión no se dibujó')

await abrir('Gráfico de barras')
await mover('area', 'Variable')
await aceptar()
if (await figuras() !== 1) fallo('el gráfico de barras no se dibujó')

await abrir('Friedman')
for (const v of ['cli1', 'cli2', 'cli3']) await mover(v, 'Variables')
await aceptar()
debe(await ultima(), ['Rango promedio', 'W de Kendall'], 'Friedman')

await abrir('ANOVA de un factor')
await mover('salario', 'Lista de dependientes'); await mover('area', 'Factor')
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis label')].find((l) => l.textContent.includes('Bonferroni')).querySelector('input').click())
await aceptar()
debe(await ultima(), ['Comparaciones múltiples (Bonferroni)', 'Comparaciones múltiples (Tukey HSD)'], 'ANOVA con Bonferroni')

// todos los cuadros nuevos tienen guía
const sinGuia = []
for (const t of ['Medias por grupos', 'McNemar', 'Chi-cuadrado de bondad', 'Kolmogorov-Smirnov']) {
  await abrir(t)
  const g = await page.evaluate(() => document.querySelector('.dialogo-analisis .guia-analisis')?.innerText || '')
  if (!g.includes('Para qué sirve') || !g.includes('Cómo leerlo')) sinGuia.push(t)
  await clicTexto('.dialogo-analisis button', 'Cancelar'); await espera(80)
}
if (sinGuia.length) fallo('cuadros sin guía: ' + sinGuia.join(', '))

console.log('salidas:', nSalidas)
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('módulos SPSS, Bayes y Montecarlo: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
