// Recorrido del PLS-SEM: el ejemplo guiado se estima por mínimos cuadrados parciales con remuestreo,
// se revisan las tablas nuevas (rho_A, HTMT, f², efectos indirectos) y un constructo formativo (<~).
// Uso: URL=http://127.0.0.1:8013 node test/ui_pls.mjs [carpeta_capturas]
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
/** Las tablas de la última salida: título → { columnas, filas }. */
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
const remuestreos = () => page.evaluate(() => [...document.querySelectorAll('.panel-sintaxis label')].find((l) => l.textContent.startsWith('Remuestreos'))?.querySelector('select').value)
const numSalidas = () => page.evaluate(() => document.querySelectorAll('.salida').length)

// --- 1. el ejemplo guiado en el lienzo; sin PLS el remuestreo es opcional y empieza apagado
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 12, { timeout: 10000 })
if (await remuestreos() !== '0') fallo('con máxima verosimilitud el remuestreo no empieza apagado')
await elegir('Estimador', 'PLS')
await espera(300)
if (await remuestreos() !== '1000') fallo('al elegir PLS-SEM el remuestreo no queda en 1,000')
await elegir('Remuestreos', '500')
await foto('pls1_elegir_pls_y_remuestreos')

// --- 2. mediación con ruta directa, estimada por PLS
await escribirSintaxis('clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ clima + compromiso')
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForFunction(() => document.querySelectorAll('.salida').length >= 1, { timeout: 60000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 12, { timeout: 10000 })
await espera(400)
await foto('pls2_lienzo_con_estimaciones')
let t = await tablas()
const titulos = Object.keys(t)
for (const esperado of ['Modelo de medición (cargas y pesos)', 'Confiabilidad y validez convergente', 'Validez discriminante (HTMT)',
  'Validez discriminante (criterio de Fornell-Larcker)', 'Cargas cruzadas', 'Modelo estructural (coeficientes de ruta)',
  'R cuadrado de los constructos explicados', 'Efectos indirectos específicos (mediación)', 'Efectos totales']) {
  if (!titulos.includes(esperado)) fallo(`falta la tabla «${esperado}»: ${titulos.join(' | ')}`)
}
if (titulos.includes('Índices de ajuste global')) fallo('PLS-SEM no debe traer los índices del método de covarianzas')
const aj = t['Ajuste global del modelo']
if (!aj) fallo('falta la tabla del ajuste global (SRMR)')
else {
  if (aj.columnas.join('|') !== 'Modelo|SRMR|d_ULS|Lectura') fallo('columnas del ajuste: ' + aj.columnas.join('|'))
  const [sat, est] = aj.filas
  if (aj.filas.length !== 2 || !sat[0].startsWith('Saturado') || !est[0].startsWith('Estimado')) fallo('filas del ajuste: ' + JSON.stringify(aj.filas))
  else if (!(Number(est[1]) > 0 && Number(est[1]) < 0.08) || est[3] !== 'Buen ajuste') fallo('SRMR del modelo estimado: ' + JSON.stringify(est))
}
const rutas = t['Modelo estructural (coeficientes de ruta)']
if (rutas.columnas.join('|') !== 'Ruta|Coeficiente|Error típ.|t|Sig.|IC 95 %|f²|Tamaño del efecto|VIF') fallo('columnas de las rutas: ' + rutas.columnas.join('|'))
const cc = rutas.filas.find((f) => f[0] === 'clima → compromiso')
if (!cc || Math.abs(Number(cc[1]) - 0.468) > 0.002 || cc[4] !== '<0.001') fallo('clima → compromiso no da 0.468 significativo: ' + JSON.stringify(cc))
if (!t['Confiabilidad y validez convergente'].columnas.includes('rho_A')) fallo('la confiabilidad no trae rho_A')
if (!t['Validez discriminante (HTMT)'].columnas.includes('IC 95 %')) fallo('el HTMT no trae el intervalo del remuestreo')
const ind = t['Efectos indirectos específicos (mediación)'].filas
if (ind.length !== 1 || ind[0][0] !== 'clima → compromiso → desempeno' || !ind[0][ind[0].length - 1].startsWith('Mediación')) fallo('efecto indirecto: ' + JSON.stringify(ind))
await clicTexto('.lienzo-sem button', 'Cerrar')
await espera(400)
await foto('pls3_tablas_de_resultados')

// --- 3. un constructo formativo: el lienzo conserva el <~ y PLS lo estima; máxima verosimilitud explica que no puede
await clicTexto('.menu > button', 'SEM')
await clicTexto('.menu-item', 'Construir un modelo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 10000 })
const formativo = 'clima <~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ncompromiso ~ clima'
await escribirSintaxis(formativo)
if ((await page.$$('.panel-sintaxis .error-dialogo')).length) fallo('la sintaxis con <~ se marca como error: ' + await page.$eval('.panel-sintaxis .error-dialogo', (e) => e.textContent))
if (await page.evaluate(() => document.querySelectorAll('.lienzo .react-flow__node').length) !== 8) fallo('el lienzo no dibuja el constructo formativo con sus indicadores')
await elegir('Estimador', 'ML')
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForSelector('.panel-sintaxis .error-dialogo', { timeout: 20000 })
const aviso = await page.$eval('.panel-sintaxis .error-dialogo', (e) => e.textContent)
if (!aviso.includes('PLS-SEM')) fallo('con máxima verosimilitud y <~ no se orienta hacia PLS-SEM: ' + aviso)
await elegir('Estimador', 'PLS')
await espera(200)
await elegir('Remuestreos', '0')
const antes = await numSalidas()
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForFunction((n) => document.querySelectorAll('.salida').length > n, { timeout: 60000 }, antes)
await espera(400)
if (await page.$eval('.lienzo-sem textarea', (x) => x.value) !== formativo) fallo('al estimar se perdió el <~ de la sintaxis')
await foto('pls4_formativo_estimado')
t = await tablas()
const med = t['Modelo de medición (cargas y pesos)']
if (!med.filas.some((f) => f[0] === 'clima' && f[1] === 'Formativo')) fallo('clima no sale como formativo: ' + JSON.stringify(med.filas.slice(0, 3)))
if (med.columnas.includes('Sig.')) fallo('sin remuestreo no debe haber significación en la medición')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_pls: todo en orden')
