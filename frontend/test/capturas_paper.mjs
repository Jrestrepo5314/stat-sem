// Capturas para el documento de trabajo, tomadas de la versión publicada.
// Uso: URL=https://sem.jarestrepo.com node test/capturas_paper.mjs <carpeta>
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'

const URL = process.env.URL || 'https://sem.jarestrepo.com'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const OUT = process.argv[2]
mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,900'] })
const page = await browser.newPage()
await page.setViewport({ width: 1500, height: 900, deviceScaleFactor: 2 })
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel}`)
}
const foto = (n, clip) => page.screenshot({ path: `${OUT}/${n}.png`, ...(clip ? { clip } : {}) })
const caja = (sel) => page.$eval(sel, (e) => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height } })

await page.goto(URL, { waitUntil: 'networkidle0' })
await page.waitForSelector('.vacio')
await foto('fig1_pantalla_inicial')
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 30000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 12, { timeout: 15000 })
await espera(800)
await foto('fig2_lienzo_modelo', await caja('.lienzo-sem'))
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForFunction(() => document.querySelectorAll('.salida').length >= 1, { timeout: 40000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 9, { timeout: 15000 })
await espera(800)
await foto('fig3_lienzo_estimado', await caja('.lienzo-sem'))
await clicTexto('.panel-sintaxis .fila-botones button', 'Cerrar')
await espera(500)
// el panel de resultados, ensanchado: se fotografía cada tabla por separado
await page.addStyleTag({ content: '.cuerpo { grid-template-columns: 1fr 6px 72% !important }' })
await espera(500)
const bloques = await page.$$('.salida .bloque')
let k = 0
for (const b of bloques) {
  const titulo = await b.evaluate((e) => e.querySelector('h4')?.textContent ?? '')
  await b.evaluate((e) => e.scrollIntoView({ block: 'start' }))
  await espera(250)
  const nombre = titulo.startsWith('Modelo de medición') ? 'fig4_cargas' : titulo.startsWith('Modelo estructural') ? 'fig5_regresiones'
    : titulo.startsWith('Índices de ajuste') ? 'fig6_ajuste' : titulo.startsWith('Diagrama') ? 'fig7_diagrama' : null
  if (nombre) { await b.screenshot({ path: `${OUT}/${nombre}.png` }); k++ }
}
console.log('capturas de resultados:', k)
await browser.close()
