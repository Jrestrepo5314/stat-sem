// Prueba de humo de lo que completa el libro: guía en los cuadros de diálogo, gráficos, prueba para una proporción,
// ANOVA de dos factores, Wilcoxon, tamaño del efecto y diagnóstico de la regresión. Usa la base del taller GAR-03.
// Uso: URL=http://127.0.0.1:8011 node test/ui_ampliaciones.mjs [carpeta_capturas]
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
  await h.click({ clickCount: 3 }); await h.type(valor)
}
const aceptar = async (n) => {
  await clicTexto('.dialogo-analisis button', 'Aceptar')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length === n, { timeout: 30000 }, n)
}
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)
const figurasUltima = () => page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('img.figura-salida')].map((i) => ({ ok: i.complete && i.naturalWidth > 0, ancho: i.naturalWidth, alt: i.alt })))

await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la base del taller GAR-03')
await page.waitForSelector('.pestanas')

// --- todos los cuadros de diálogo traen su guía, y las casillas no repiten el rótulo
await clicTexto('.menu > button', 'Analizar')
const titulos = await page.evaluate(() => [...document.querySelectorAll('.menu-item')].map((e) => e.textContent.trim()))
await clicTexto('.menu-item', titulos[0]); await page.waitForSelector('.dialogo-analisis'); await clicTexto('.dialogo-analisis button', 'Cancelar'); await espera(100)   // cierra el menú
for (const esperado of ['Gráficos', 'ANOVA de dos factores', 'Prueba para una proporción', 'Wilcoxon']) if (!titulos.some((t) => t.startsWith(esperado))) fallo(`falta «${esperado}» en el menú Analizar`)
let sinGuia = []
for (const t of titulos) {
  await abrir(t)
  const g = await page.evaluate(() => document.querySelector('.dialogo-analisis .guia-analisis')?.innerText || '')
  if (!g.includes('Para qué sirve') || !g.includes('Qué poner')) sinGuia.push(t)
  const repetidos = await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .campo')].filter((c) => { const l = c.querySelector('label.check'); const t = c.querySelector('.titulo-lista'); return l && t && l.textContent.trim() === t.textContent.trim() }).length)
  if (repetidos) fallo(`«${t}» repite el rótulo de una casilla`)
  await clicTexto('.dialogo-analisis button', 'Cancelar'); await espera(80)
}
if (sinGuia.length) fallo('cuadros sin guía: ' + sinGuia.join(', '))
console.log('procedimientos en el menú:', titulos.length)

// --- gráficos
await abrir('Gráficos')
await mover('ventas', 'Variables'); await mover('tamano', 'Factor para comparar')
await page.screenshot({ path: `${OUT}/am1_dialogo_graficos.png` })
await aceptar(1)
await espera(600)
const figs = await figurasUltima()
if (figs.length !== 3 || figs.some((f) => !f.ok)) fallo(`los gráficos no cargaron: ${JSON.stringify(figs)}`)
const tg = await ultima()
if (!tg.includes('Cuartiles y valores atípicos') || !tg.includes('Shapiro-Wilk')) fallo('la salida de gráficos no trae la tabla de atípicos ni la nota de normalidad')
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, 0))
await page.screenshot({ path: `${OUT}/am2_graficos.png` })
const desborde = await page.evaluate(() => { const c = document.querySelector('.contenido-salidas'); return [...c.querySelectorAll('img.figura-salida')].some((i) => i.getBoundingClientRect().right > c.getBoundingClientRect().right + 1) })
if (desborde) fallo('una figura se sale del panel de resultados')

// --- prueba para una proporción
await abrir('Prueba para una proporción')
await mover('vende_en_linea', 'Variable'); await escribir('Categoría de interés', '1')   // la proporción de prueba queda en su valor por defecto, 0.5
await aceptar(2)
const pr = await ultima()
if (!pr.includes('Binomial exacta') || !pr.includes('Wilson') || !/0[.,](467|533)/.test(pr)) fallo('la prueba de proporción no muestra la proporción observada (56 o 64 de 120) con la binomial exacta y Wilson')

// --- ANOVA de dos factores
await abrir('ANOVA de dos factores')
await mover('madurez', 'Variable dependiente'); await mover('tamano', 'Primer factor'); await mover('vende_en_linea', 'Segundo factor')
await aceptar(3)
const an = await ultima()
for (const x of ['Suma de cuadrados tipo III', 'Eta cuadrado parcial', 'tamano × vende_en_linea', 'Medias marginales', 'interacción']) if (!an.includes(x)) fallo(`el ANOVA de dos factores no muestra «${x}»`)

// --- Wilcoxon
await abrir('Wilcoxon')
await page.evaluate(() => { const li = [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')]; li.find((x) => x.textContent.trim().startsWith('ventas ')).click() })
await page.evaluate(() => { const li = [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')]; li.find((x) => x.textContent.trim().startsWith('ln_ventas')).dispatchEvent(new MouseEvent('click', { bubbles: true, ctrlKey: true })) })
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith('Variables emparejadas')).querySelector('button.flecha').click())   // las dos marcadas forman el par de una vez
await espera(150)
await aceptar(4)
const wx = await ultima()
if (!wx.includes('Rangos positivos') || !wx.includes('Correlación biserial de rangos')) fallo('Wilcoxon no muestra los rangos ni el tamaño del efecto')

// --- prueba T con tamaño del efecto
await abrir('Prueba T para muestras independientes')
await mover('madurez', 'Variables para contrastar'); await mover('vende_en_linea', 'Variable de agrupación')
await escribir('Grupo 1', '1'); await escribir('Grupo 2', '2')
await page.screenshot({ path: `${OUT}/am3_dialogo_t_con_guia.png` })
await aceptar(5)
if (!(await ultima()).includes('d de Cohen')) fallo('la prueba T no muestra la d de Cohen')

// --- regresión con diagnóstico
await abrir('Regresión lineal')
await mover('ln_ventas', 'Dependiente'); await mover('madurez', 'Independientes'); await mover('empleados', 'Independientes')
await aceptar(6)
await espera(500)
const rg = await ultima()
if (!rg.includes('Breusch-Pagan') || !rg.includes('Shapiro-Wilk')) fallo('la regresión no muestra el diagnóstico de los residuos')
if ((await figurasUltima()).filter((f) => f.ok).length !== 1) fallo('la regresión no muestra el Q-Q de los residuos')
await page.screenshot({ path: `${OUT}/am4_regresion.png` })

// --- la exportación a HTML lleva las figuras
const html = await page.evaluate(async () => {
  let capturado = ''
  const original = URL.createObjectURL
  URL.createObjectURL = (b) => { b.text().then((t) => { window.__html = t }); return original(b) }
  HTMLAnchorElement.prototype.click = function () {}
  ;[...document.querySelectorAll('.barra-acciones button')].find((b) => b.textContent.includes('Exportar HTML')).click()
  await new Promise((r) => setTimeout(r, 400))
  capturado = window.__html || ''
  return { largo: capturado.length, figuras: (capturado.match(/<img /g) || []).length, tablas: (capturado.match(/<table/g) || []).length }
})
if (html.figuras !== 4 || html.tablas < 15) fallo(`la exportación no lleva todo: ${JSON.stringify(html)}`)
console.log('exportación HTML:', JSON.stringify(html))

if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('ampliaciones: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
