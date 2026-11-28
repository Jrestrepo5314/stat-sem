// Prueba de humo: gráfico de araña en Montecarlo y ponderación de casos (activar, ver el aviso, analizar y quitar).
// Uso: URL=http://127.0.0.1:8013 node test/ui_ponderar.mjs [carpeta_capturas]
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
const figuras = () => page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('img.figura-salida')].filter((i) => i.complete && i.naturalWidth > 0).map((i) => i.alt))

await page.goto(URL, { waitUntil: 'networkidle0' })

// --- Montecarlo con el gráfico de araña (sin base abierta)
await abrir('Analizar', 'Simulación de Montecarlo')
await aceptar()
const mc = await ultima()
if (!mc.includes('Sensibilidad: el resultado al mover cada variable') || !mc.includes('+20 %') || !mc.includes('Amplitud')) fallo('Montecarlo no muestra la tabla de la araña')
const figs = await figuras()
if (figs.length !== 3 || figs[2] !== 'Gráfico de araña') fallo('Montecarlo debía mostrar histograma, tornado y araña: ' + figs.join(' | '))
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, document.querySelector('.contenido-salidas').scrollHeight))
await page.screenshot({ path: `${OUT}/pd1_arana.png` })

// --- ponderar casos
await clicTexto('.fila-ejemplos button', 'Abrir la base del taller GAR-03')
await page.waitForSelector('.pestanas')
if (await page.$('.chip-peso')) fallo('una base recién abierta no debe aparecer ponderada')
await abrir('Datos', 'Ponderar casos')
await mover('empleados', 'Variable de ponderación')
await aceptar()
if (!(await ultima()).includes('quedó ponderada por empleados')) fallo('ponderar no informó que quedó activa')
await page.waitForSelector('.chip-peso', { timeout: 5000 })
if (!(await page.$eval('.chip-peso', (e) => e.textContent)).includes('Ponderado por empleados')) fallo('falta el aviso visible de base ponderada')
const total = Number(/Casos ponderados \(suma de los pesos\)\s+([\d,]+)/.exec(await ultima())?.[1].replace(/,/g, ''))
await page.screenshot({ path: `${OUT}/pd2_ponderado.png` })

await abrir('Analizar', 'Descriptivos')
await mover('ventas', 'Variables')
await aceptar()
const ds = await ultima()
if (!ds.includes('Casos ponderados por empleados') || !ds.includes('120 filas representan')) fallo('la salida no avisa de la ponderación')
if (!(total > 120) || !ds.replace(/,/g, '').includes(String(total))) fallo(`el N de los descriptivos debía ser el ponderado (${total})`)

// el aviso es un botón: abre el cuadro para quitar la ponderación dejando el campo vacío
await page.click('.chip-peso')
await page.waitForSelector('.dialogo-analisis')
await aceptar()
if (!(await ultima()).includes('Se quitó la ponderación')) fallo('no se pudo quitar la ponderación')
await espera(400)
if (await page.$('.chip-peso')) fallo('el aviso debía desaparecer al quitar la ponderación')
await abrir('Analizar', 'Descriptivos')
await mover('ventas', 'Variables')
await aceptar()
if ((await ultima()).includes('Casos ponderados')) fallo('sin ponderación la salida no debe llevar el aviso')

console.log('salidas:', nSalidas, '| casos ponderados:', total)
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('araña y ponderación: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
