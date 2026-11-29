// Capturas nuevas para la versión 2 del documento de trabajo: tablas de calidad del SEM, tomadas de la versión publicada.
// Uso: URL=https://sem.jarestrepo.com node test/capturas_paper_v2.mjs <carpeta>
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'
const URL = process.env.URL || 'https://sem.jarestrepo.com'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(existsSync)
const OUT = process.argv[2]; mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=2200,1000'] })
const page = await browser.newPage()
await page.setViewport({ width: 2200, height: 1000, deviceScaleFactor: 2 })
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel}`)
}
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 30000 })
await espera(1500)
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForFunction(() => document.querySelectorAll('.salida').length >= 1, { timeout: 60000 })
await espera(1000)
await clicTexto('.panel-sintaxis .fila-botones button', 'Cerrar')
await espera(500)
await page.addStyleTag({ content: '.cuerpo { grid-template-columns: 1fr 6px 92% !important } .salida .bloque { width: max-content; max-width: none }' })
await espera(500)
const nombres = { 'Confiabilidad y validez': 'fig11_confiabilidad', 'Validez discriminante': 'fig12_fornell', 'Efectos indirectos': 'fig13_indirectos' }
let k = 0
for (const b of await page.$$('.salida .bloque')) {
  const t = await b.evaluate((e) => e.querySelector('h4')?.textContent ?? '')
  const n = Object.entries(nombres).find(([p]) => t.startsWith(p))
  if (!n) continue
  // la lectura de la mediación es larga: solo en esa tabla se parte en varias líneas
  if (n[1] === 'fig13_indirectos') await b.evaluate((e) => e.querySelectorAll('td:last-child, th:last-child').forEach((c) => { c.style.whiteSpace = 'normal'; c.style.minWidth = '320px'; c.style.maxWidth = '360px' }))
  await b.evaluate((e) => e.scrollIntoView({ block: 'start' })); await espera(250)
  await b.screenshot({ path: `${OUT}/${n[1]}.png` }); k++
}
console.log('capturas:', k)
await browser.close()
