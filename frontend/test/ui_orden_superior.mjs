// Recorrido de los constructos de orden superior (G =~ F1 + F2): por covarianzas, por PLS-SEM en dos etapas y en el asistente.
// Uso: URL=http://127.0.0.1:8013 node test/ui_orden_superior.mjs [carpeta_capturas]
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
const rotulos = () => page.evaluate(() => document.querySelectorAll('.lienzo .rotulo-arista').length)
const MODELO = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\nactitud =~ clima + compromiso\ndesempeno ~ actitud'

// --- 1. el modelo de segundo orden se dibuja: cuatro constructos y nueve preguntas
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await escribirSintaxis(MODELO)
if ((await page.$$('.panel-sintaxis .error-dialogo')).length) fallo('la sintaxis de orden superior se marca como error')
const nodos = await page.evaluate(() => ({ lat: document.querySelectorAll('.lienzo .react-flow__node-latente').length, obs: document.querySelectorAll('.lienzo .react-flow__node-observada').length }))
if (nodos.lat !== 4 || nodos.obs !== 9) fallo('el lienzo no dibuja 4 constructos y 9 preguntas: ' + JSON.stringify(nodos))
if (!(await page.evaluate(() => [...document.querySelectorAll('.herramientas button')].some((b) => b.textContent.includes('Dimensión'))))) fallo('falta la herramienta «Dimensión» en el lienzo')

// --- 2. por covarianzas: las dimensiones salen como medición y el lienzo recibe las estimaciones
await estimar()
let t = await tablas()
const reg = tabla(t, 'Modelo estructural')
if (!reg || reg.filas.length !== 1 || reg.filas[0][0] !== 'desempeno' || reg.filas[0][2] !== 'actitud') fallo('las dimensiones siguen saliendo como regresiones: ' + JSON.stringify(reg?.filas))
const med = tabla(t, 'Modelo de medición')
const cargaClima = med?.filas.find((f) => f[0] === 'actitud' && f[2] === 'clima')
if (!cargaClima || Math.abs(Number(cargaClima[4]) - 0.683) > 0.002) fallo('carga estandarizada de clima en actitud (lavaan 0.683): ' + JSON.stringify(cargaClima))
const fiab = tabla(t, 'Confiabilidad')
if (!fiab?.filas.some((f) => f[0] === 'actitud' && f[1] === '2')) fallo('falta la confiabilidad del constructo de orden superior: ' + JSON.stringify(fiab?.filas))
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 12, { timeout: 10000 }).catch(() => {})
if (await rotulos() < 12) fallo(`el lienzo no muestra las 12 estimaciones del modelo por covarianzas (hay ${await rotulos()})`)
await foto('hoc1_covarianzas_en_el_lienzo')

// --- 3. PLS-SEM en dos etapas
await elegir('Estimador', 'PLS')
await espera(300)
await elegir('Remuestreos', '500')
await estimar()
t = await tablas()
const dims = tabla(t, 'Modelo de medición de las dimensiones')
if (!dims || dims.filas.length !== 6) fallo('falta la medición de las dimensiones (primera etapa): ' + Object.keys(t).join(' | '))
const sup = t['Modelo de medición (cargas y pesos)']
const pesoCompromiso = sup?.filas.find((f) => f[0] === 'actitud' && f[2] === 'compromiso')
if (!pesoCompromiso || Math.abs(Number(pesoCompromiso[4]) - 0.679) > 0.002) fallo('peso de compromiso en actitud (seminr 0.679): ' + JSON.stringify(pesoCompromiso))
const rutas = t['Modelo estructural (coeficientes de ruta)']
if (!rutas || rutas.filas.length !== 1 || rutas.filas[0][0] !== 'actitud → desempeno' || Math.abs(Number(rutas.filas[0][1]) - 0.396) > 0.002) fallo('ruta actitud → desempeno (seminr 0.396): ' + JSON.stringify(rutas?.filas))
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 12, { timeout: 10000 }).catch(() => {})
if (await rotulos() < 12) fallo(`el lienzo no muestra las 12 estimaciones del modelo PLS (hay ${await rotulos()})`)
await foto('hoc2_pls_dos_etapas_en_el_lienzo')

// --- 4. el asistente: tarjeta del concepto general y paso 2 sin las dimensiones
await clicTexto('.conmutador-modo button', 'Asistente paso a paso')
await page.waitForSelector('.guia-sem')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][0].click())
await espera(300)
const general = await page.evaluate(() => {
  const c = document.querySelector('.guia-tarjeta.general')
  return c && { cuenta: c.querySelector('.guia-cuenta').textContent, marcadas: [...c.querySelectorAll('.chip.marcada')].map((x) => x.textContent.trim()), chips: c.querySelectorAll('.chip').length }
})
if (!general || !general.cuenta.startsWith('2 dimensiones') || general.marcadas.join() !== 'clima,compromiso' || general.chips !== 3) fallo('tarjeta del concepto general: ' + JSON.stringify(general))
await foto('hoc3_asistente_concepto_general')
// desmarcar y volver a marcar una dimensión
const alternar = (nombre) => page.evaluate((nombre) => [...document.querySelectorAll('.guia-tarjeta.general .chip')].find((c) => c.textContent.trim() === nombre).querySelector('input').click(), nombre)
await alternar('compromiso'); await espera(300)
if (!(await page.$eval('.guia-tarjeta.general .guia-cuenta', (e) => e.textContent)).startsWith('1 dimensión')) fallo('al desmarcar una dimensión la cuenta no baja a 1')
if (!(await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][1].disabled))) fallo('con una sola dimensión se deja pasar al paso 2')
await alternar('compromiso'); await espera(300)
await clicTexto('.fila-asistente button', '+ Añadir un concepto general')
await espera(300)
if (await page.evaluate(() => document.querySelectorAll('.guia-tarjeta.general').length) !== 2) fallo('no se añadió el segundo concepto general')
await page.evaluate(() => [...document.querySelectorAll('.guia-tarjeta.general')].pop().querySelector('button.enlace').click())
await espera(300)
if (await page.evaluate(() => document.querySelectorAll('.guia-tarjeta.general').length) !== 1) fallo('no se quitó el concepto general recién añadido')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][1].click())
await espera(300)
const paso2 = await page.$eval('.guia-cuerpo', (e) => e.textContent)
if (paso2.includes('¿Qué influye en «clima»?')) fallo('el paso 2 ofrece relaciones para una dimensión')
if (!paso2.includes('¿Qué influye en «actitud»?') || !paso2.includes('una dimensión se relaciona con los demás a través de su concepto general')) fallo('el paso 2 no explica el lugar de las dimensiones')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][2].click())
await espera(300)
const paso3 = await page.$eval('.guia-cuerpo', (e) => e.textContent)
if (!paso3.includes('«actitud» es un concepto general con 2 dimensiones')) fallo('la revisión del paso 3 no reconoce el concepto general')
await foto('hoc4_asistente_revision')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_orden_superior: todo en orden')
