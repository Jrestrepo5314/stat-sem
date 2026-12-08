// Recorrido de la capacidad de predicción (PLSpredict) y del mapa de importancia-rendimiento (IPMA) en PLS-SEM.
// Uso: URL=http://127.0.0.1:8013 node test/ui_prediccion.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'

const URL = process.env.URL || 'http://127.0.0.1:8013'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })

const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,950'] })
const page = await browser.newPage()
await page.setViewport({ width: 1500, height: 950 })
const errores = []
page.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
page.on('console', (m) => { if (m.type() === 'error') errores.push('console: ' + m.text()) })
page.on('dialog', (d) => d.accept())
const foto = (n) => page.screenshot({ path: `${OUT}/${n}.png` })
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const fallo = (m) => errores.push('comprobación: ' + m)
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => {
    const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto))
    if (!el || el.disabled) return false
    el.click(); return true
  }, sel, texto)
  if (!ok) throw new Error(`no encontré (o está deshabilitado) "${texto}" en ${sel}`)
}
const tablas = () => page.evaluate(() => {
  const s = [...document.querySelectorAll('.salida')].pop()
  const r = {}
  for (const b of s.querySelectorAll('.bloque')) {
    const t = b.querySelector('table.tabla-salida')
    if (!t) continue
    r[b.querySelector('h4').textContent] = {
      columnas: [...t.querySelectorAll('thead th')].map((x) => x.textContent),
      filas: [...t.querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((x) => x.textContent)),
    }
  }
  return r
})
const tabla = (t, inicio) => Object.entries(t).find(([k]) => k.startsWith(inicio))?.[1]
const escribirSintaxis = async (texto) => {
  await page.evaluate((texto) => {
    const t = document.querySelector('.lienzo-sem textarea')
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(t, texto)
    t.dispatchEvent(new Event('input', { bubbles: true }))
  }, texto)
  await espera(700)
}
const elegir = (etiqueta, valor) => page.evaluate((etiqueta, valor) => {
  const l = [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith(etiqueta))
  const s = l.querySelector('select')
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, valor)
  s.dispatchEvent(new Event('change', { bubbles: true }))
}, etiqueta, valor)
const numSalidas = () => page.evaluate(() => document.querySelectorAll('.salida').length)
const estimar = async () => {
  const antes = await numSalidas()
  await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length > n, { timeout: 120000 }, antes)
  await espera(400)
}
const MODELO = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ clima + compromiso'
const casilla = () => page.evaluate(() => {
  const l = [...document.querySelectorAll('.panel-sintaxis label.check')].find((x) => x.textContent.includes('PLSpredict'))
  return l ? l.querySelector('input').checked : null
})
const titulos = async () => Object.keys(await tablas())

// --- 1. con máxima verosimilitud la casilla no se ofrece; con PLS sí, y empieza apagada
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await escribirSintaxis(MODELO)
if (await casilla() !== null) fallo('la casilla de predicción aparece con máxima verosimilitud')
await elegir('Estimador', 'PLS')
await espera(300)
if (await casilla() !== false) fallo('con PLS la casilla de predicción no aparece o no empieza apagada')
await elegir('Remuestreos', '500')

// --- 2. sin marcarla, la salida no trae ni predicción ni mapa
await estimar()
if ((await titulos()).some((t) => t.includes('PLSpredict') || t.includes('IPMA'))) fallo('sin pedirlo, la salida trae predicción o IPMA')

// --- 3. marcada: tabla de predicción, mapa con su gráfico y tabla por pregunta
await page.evaluate(() => [...document.querySelectorAll('.panel-sintaxis label.check')].find((x) => x.textContent.includes('PLSpredict')).querySelector('input').click())
await espera(200)
await estimar()
const t = await tablas()
const pred = t['Capacidad de predicción (PLSpredict)']
if (!pred || pred.filas.length !== 6) fallo('falta la tabla de PLSpredict: ' + Object.keys(t).join(' | '))
else {
  if (!pred.filas.every((f) => Number(f[2]) > 0 && Number(f[3]) > 0.5)) fallo('valores de PLSpredict: ' + JSON.stringify(pred.filas))
  if (!pred.filas.every((f) => /predice mejor/.test(f[7]))) fallo('lectura de PLSpredict: ' + JSON.stringify(pred.filas.map((f) => f[7])))
}
const mapa = t['Mapa de importancia-rendimiento (IPMA) para desempeno']
if (!mapa || mapa.filas.length !== 2) fallo('falta el mapa de importancia-rendimiento: ' + Object.keys(t).join(' | '))
else {
  const clima = mapa.filas.find((f) => f[0] === 'clima')
  if (!clima || Math.abs(Number(clima[1]) - 0.263) > 0.002 || Math.abs(Number(clima[2]) - 48.28) > 0.02) fallo('IPMA de clima (cSEM: importancia 0.263, rendimiento 48.28): ' + JSON.stringify(clima))
}
if (!t['Importancia y rendimiento de cada pregunta para desempeno']) fallo('falta la tabla de importancia por pregunta')
const figura = await page.evaluate(() => {
  const s = [...document.querySelectorAll('.salida')].pop()
  const img = [...s.querySelectorAll('img.figura-salida')].find((x) => x.alt.startsWith('Mapa de importancia'))
  if (!img) return null
  const svg = decodeURIComponent(img.src.split(',').slice(1).join(','))
  return { cargada: img.complete && img.naturalWidth > 0, circulos: (svg.match(/<circle/g) || []).length, texto: svg.includes('compromiso') ? 'compromiso' : '' }
})
if (!figura || !figura.cargada || figura.circulos !== 2 || !figura.texto.includes('compromiso')) fallo('el gráfico del mapa no se dibuja: ' + JSON.stringify(figura))
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 12, { timeout: 10000 }).catch(() => {})
await foto('pred1_lienzo')

// --- 4. el asistente ofrece la opción en palabras, solo con PLS
await clicTexto('.conmutador-modo button', 'Asistente paso a paso')
await page.waitForSelector('.guia-sem')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][2].click())
await espera(300)
const paso3 = await page.evaluate(() => {
  const l = document.querySelector('.guia-casilla')
  return l && { texto: l.textContent, marcada: l.querySelector('input').checked }
})
if (!paso3 || !paso3.texto.includes('mapa de prioridades') || !paso3.marcada) fallo('el paso 3 del asistente no ofrece (o no conserva marcada) la predicción: ' + JSON.stringify(paso3))
await foto('pred2_asistente_paso3')

// --- 5. la salida, con el gráfico a la vista
await clicTexto('.modal button, .lienzo-sem button', 'Cerrar').catch(() => {})
await espera(500)
await page.evaluate(() => {
  const s = [...document.querySelectorAll('.salida')].pop()
  const img = s && [...s.querySelectorAll('img.figura-salida')].find((x) => x.alt.startsWith('Mapa de importancia'))
  img?.scrollIntoView({ block: 'center' })
})
await espera(400)
await foto('pred3_salida_mapa')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_prediccion: todo en orden')
