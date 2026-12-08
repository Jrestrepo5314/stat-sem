// Recorrido de los índices de modificación y de la máxima verosimilitud robusta (Satorra-Bentler) en el SEM por covarianzas.
// Uso: URL=http://127.0.0.1:8013 node test/ui_mi_robusto.mjs [carpeta_capturas]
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
const MODELO = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ compromiso'
const ajuste = (t) => Object.fromEntries(t['Índices de ajuste global'].filas.map((f) => [f[0], f[1]]))

// --- 1. máxima verosimilitud: la salida trae los índices de modificación, ordenados y en palabras
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await escribirSintaxis(MODELO)
await estimar()
let t = await tablas()
const mi = t['Índices de modificación']
if (!mi) fallo('falta la tabla de índices de modificación: ' + Object.keys(t).join(' | '))
else {
  if (mi.filas[0][0] !== 'com1 ~~ des2' || Math.abs(Number(mi.filas[0][2]) - 13.083) > 0.08) fallo('primer índice (lavaan: com1 ~~ des2, 13.083): ' + JSON.stringify(mi.filas[0]))
  if (!mi.filas.every((f) => Number(f[2]) >= 3.84)) fallo('hay índices por debajo de 3.84: ' + JSON.stringify(mi.filas.map((f) => f[2])))
  if (!mi.filas.some((f) => f[1] === 'Carga cruzada' && f[5].startsWith('La pregunta'))) fallo('no hay cargas cruzadas leídas en palabras')
}
const ml = ajuste(t)
if ('Chi-cuadrado robusto (Satorra-Bentler)' in ml) fallo('con ML sale el chi-cuadrado robusto')
const eeML = t['Modelo estructural (regresiones)'].filas.map((f) => f[5])

// --- 2. máxima verosimilitud robusta: mismo modelo, errores típicos y ajuste corregidos
const opciones = await page.evaluate(() => [...[...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith('Estimador')).querySelectorAll('option')].map((o) => o.value))
if (!opciones.includes('MLM')) fallo('el estimador robusto no está en la lista: ' + opciones.join())
await elegir('Estimador', 'MLM')
await espera(300)
const ayuda = await page.evaluate(() => [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith('Estimador')).parentElement.textContent)
if (!ayuda.includes('Satorra-Bentler')) fallo('la ayuda del estimador robusto no aparece')
await estimar()
t = await tablas()
const rob = ajuste(t)
if (rob['Chi-cuadrado'] !== ml['Chi-cuadrado']) fallo('el chi-cuadrado sin corregir cambió con el estimador robusto')
if (Math.abs(Number(rob['Chi-cuadrado robusto (Satorra-Bentler)']) - 37.26) > 0.01) fallo('chi-cuadrado robusto (lavaan 37.260): ' + rob['Chi-cuadrado robusto (Satorra-Bentler)'])
if (Math.abs(Number(rob['Factor de corrección']) - 1.008) > 0.001) fallo('factor de corrección (lavaan 1.008): ' + rob['Factor de corrección'])
if (Math.abs(Number(rob['CFI robusto']) - 0.988) > 0.001 || Math.abs(Number(rob['RMSEA robusto']) - 0.035) > 0.001) fallo('CFI y RMSEA robustos (lavaan 0.988 y 0.035): ' + JSON.stringify(rob))
const eeRob = t['Modelo estructural (regresiones)'].filas.map((f) => f[5])
if (eeRob.join() === eeML.join()) fallo('los errores típicos no cambiaron con el estimador robusto: ' + eeRob.join())
if (!t['Índices de modificación']) fallo('con el estimador robusto faltan los índices de modificación')
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 11, { timeout: 10000 }).catch(() => {})
if (await page.evaluate(() => document.querySelectorAll('.lienzo .rotulo-arista').length) < 11) fallo('el lienzo no muestra las estimaciones del modelo robusto')
await foto('rob1_lienzo')

// --- 3. el asistente también lo ofrece
await clicTexto('.conmutador-modo button', 'Asistente paso a paso')
await page.waitForSelector('.guia-sem')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][2].click())
await espera(300)
const paso3 = await page.$eval('.guia-cuerpo', (e) => e.textContent)
if (!paso3.includes('Máxima verosimilitud robusta (MLM)')) fallo('el paso 3 del asistente no ofrece el estimador robusto')
await foto('rob2_asistente')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_mi_robusto: todo en orden')
