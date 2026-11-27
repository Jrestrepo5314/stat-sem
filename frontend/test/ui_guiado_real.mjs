// El asistente paso a paso con una base real grande (no la encuesta de ejemplo): que abra,
// que la lista de preguntas sea manejable y que la revisión del paso 3 diga cosas ciertas.
// Uso: node test/ui_guiado_real.mjs <archivo.sav> [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'

const URL = process.env.URL || 'http://127.0.0.1:5173'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const ARCHIVO = process.argv[2]
const OUT = process.argv[3] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,950'] })
const page = await browser.newPage()
await page.setViewport({ width: 1500, height: 950 })
const errores = []
page.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel}`)
}
await page.goto(URL, { waitUntil: 'networkidle0' })
const t0 = Date.now()
await (await page.$('input[type=file]')).uploadFile(ARCHIVO)
await page.waitForSelector('.pestanas', { timeout: 120000 })
const resumen = await page.$eval('.pestanas .tenue', (e) => e.textContent)
console.log('abierto:', resumen, `${((Date.now() - t0) / 1000).toFixed(1)} s`)
await clicTexto('.menu > button', 'SEM')
await clicTexto('.menu-item', 'Construir un modelo')
await page.waitForSelector('.guia-sem')
await espera(800)
const paso1 = await page.evaluate(() => ({
  propuesta: document.querySelector('.guia-propuesta')?.textContent.slice(0, 600) ?? null,
  grupos: document.querySelectorAll('.guia-propuesta li').length,
}))
console.log('propuesta:', JSON.stringify(paso1))
await page.screenshot({ path: `${OUT}/r1_real_paso1.png` })
if (paso1.grupos) {
  await clicTexto('.guia-propuesta button', 'Usar esta propuesta')
  await espera(1500)
  const t = await page.evaluate(() => ({ tarjetas: document.querySelectorAll('.guia-tarjeta').length, itemsPorTarjeta: document.querySelector('.guia-tarjeta')?.querySelectorAll('.guia-items li').length, siguiente: !document.querySelector('.guia-pie button.primario').disabled }))
  console.log('tras la propuesta:', JSON.stringify(t))
  await page.screenshot({ path: `${OUT}/r2_real_paso1_propuesta.png` })
  if (t.siguiente) {
    await clicTexto('.guia-pie button', 'Siguiente'); await espera(500)
    await clicTexto('.guia-pie button', 'Siguiente'); await espera(1500)
    const rev = await page.evaluate(() => [...document.querySelectorAll('.guia-revision li')].map((li) => li.className + ' | ' + li.textContent.slice(0, 260)))
    console.log('revisión:'); rev.forEach((r) => console.log('  ', r))
    await page.screenshot({ path: `${OUT}/r3_real_paso3.png` })
  }
}
if (!paso1.grupos) {
  // sin propuesta: concepto a mano, usando el buscador sobre las etiquetas de las preguntas
  await clicTexto('.guia-cuerpo button', '+ Añadir un concepto')
  await page.waitForSelector('.guia-buscar')
  const total = await page.evaluate(() => document.querySelectorAll('.guia-items li').length)
  await page.type('.guia-buscar', process.argv[4] ?? 'digital')
  await espera(400)
  const filtradas = await page.evaluate(() => [...document.querySelectorAll('.guia-items li')].map((li) => li.textContent.trim().slice(0, 90)))
  console.log(`buscador: ${total} variables → ${filtradas.length} coinciden`); filtradas.slice(0, 8).forEach((x) => console.log('  ', x))
  for (let i = 0; i < Math.min(3, filtradas.length); i++) await page.evaluate((i) => document.querySelectorAll('.guia-items li input')[i].click(), 0)
  await espera(500)
  await page.screenshot({ path: `${OUT}/r2_real_buscador.png` })
  if (await page.evaluate(() => !document.querySelector('.guia-pie button.primario').disabled)) {
    await clicTexto('.guia-pie button', 'Siguiente'); await espera(400)
    await clicTexto('.guia-pie button', 'Siguiente'); await espera(1500)
    const rev = await page.evaluate(() => [...document.querySelectorAll('.guia-revision li')].map((li) => li.className + ' | ' + li.textContent.slice(0, 240)))
    console.log('revisión:'); rev.forEach((r) => console.log('  ', r))
    await page.screenshot({ path: `${OUT}/r3_real_paso3.png` })
  }
}
if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) }
await browser.close()
