// Recorrido de la moderación (x:m) y del remuestreo de los efectos indirectos en el SEM por covarianzas.
// Uso: URL=http://127.0.0.1:8013 node test/ui_moderacion.mjs [carpeta_capturas]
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
const valorDe = (etiqueta) => page.evaluate((etiqueta) => [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith(etiqueta)).querySelector('select').value, etiqueta)
const numSalidas = () => page.evaluate(() => document.querySelectorAll('.salida').length)
const estimar = async () => {
  const antes = await numSalidas()
  await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length > n, { timeout: 120000 }, antes)
  await espera(400)
}
const MED = 'clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\n'

// --- 1. el ejemplo guiado; por defecto, máxima verosimilitud y sin remuestreo
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 12, { timeout: 10000 })
if (await valorDe('Remuestreos') !== '0') fallo('con máxima verosimilitud el remuestreo no empieza apagado')

// --- 2. mediación por covarianzas con remuestreo: el efecto indirecto trae su intervalo
await escribirSintaxis(MED + 'desempeno ~ clima + compromiso')
await elegir('Remuestreos', '500')
await estimar()
let t = await tablas()
const ind = t['Efectos indirectos (mediación)']
if (!ind || !ind.columnas.includes('IC 95 % (remuestreo)')) fallo('el efecto indirecto no trae el intervalo del remuestreo: ' + JSON.stringify(ind?.columnas))
else if (!/^\[0\.\d+; 0\.\d+\]$/.test(ind.filas[0][ind.columnas.indexOf('IC 95 % (remuestreo)')])) fallo('intervalo del indirecto: ' + JSON.stringify(ind.filas[0]))
await foto('mod1_indirecto_con_remuestreo')

// --- 3. moderación entre constructos: con covarianzas se explica que no se puede; con PLS se estima
await escribirSintaxis(MED + 'desempeno ~ clima + compromiso + compromiso:clima')
if ((await page.$$('.panel-sintaxis .error-dialogo')).length) fallo('la sintaxis con x:m se marca como error: ' + await page.$eval('.panel-sintaxis .error-dialogo', (e) => e.textContent))
if (await page.evaluate(() => document.querySelectorAll('.lienzo .react-flow__node').length) !== 13) fallo('el lienzo no dibuja la interacción como un nodo más')
if (!(await page.evaluate(() => [...document.querySelectorAll('.lienzo .react-flow__node')].some((n) => n.textContent.includes('compromiso × clima'))))) fallo('el nodo de la interacción no se rotula «compromiso × clima»')
await clicTexto('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
await page.waitForSelector('.panel-sintaxis .error-dialogo', { timeout: 20000 })
if (!(await page.$eval('.panel-sintaxis .error-dialogo', (e) => e.textContent)).includes('PLS-SEM')) fallo('la moderación entre constructos con covarianzas no orienta hacia PLS-SEM')
if (!(await page.$eval('.panel-sintaxis .error-dialogo', (e) => e.textContent)).includes('cambie el método de estimación')) fallo('el aviso no dice qué hacer')
await clicTexto('.panel-sintaxis button', 'Cambiar el método a PLS-SEM')
await espera(300)
if (await valorDe('Estimador') !== 'PLS') fallo('el botón del aviso no cambió el método a PLS-SEM')
if ((await page.$$('.panel-sintaxis .error-dialogo')).length) fallo('el aviso sigue a la vista después de cambiar de método')
if (await valorDe('Remuestreos') !== '1000') fallo('al pasar a PLS el remuestreo no queda en 1,000')
await elegir('Remuestreos', '500')
await estimar()
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 13, { timeout: 10000 })
await foto('mod2_moderacion_pls_en_el_lienzo')
t = await tablas()
const mod = t['Moderación (pendientes simples)']
if (!mod || mod.filas.length !== 3) fallo('falta la tabla de pendientes simples: ' + Object.keys(t).join(' | '))
else {
  const [bajo, media, alto] = mod.filas.map((f) => Number(f[2]))
  if (!(bajo > media && media > alto) || Math.abs(media - 0.328) > 0.002) fallo('pendientes simples: ' + JSON.stringify(mod.filas))
}
const figs = await page.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')]
  .filter((b) => b.querySelector('img.figura-salida')).map((b) => ({ titulo: b.querySelector('h4').textContent, ancho: b.querySelector('img.figura-salida').naturalWidth })))
const pend = figs.find((f) => f.titulo === 'Pendientes simples · compromiso → desempeno según clima')
if (!pend || !pend.ancho) fallo('falta el gráfico de pendientes simples (o no carga): ' + JSON.stringify(figs))
await page.evaluate(() => [...document.querySelectorAll('.salida')].pop().querySelector('img.figura-salida').scrollIntoView({ block: 'center' }))
await espera(300)
await foto('mod2b_pendientes_simples')
const rutas = t['Modelo estructural (coeficientes de ruta)']
if (!rutas.filas.some((f) => f[0] === 'compromiso × clima → desempeno')) fallo('la ruta de la interacción no aparece: ' + JSON.stringify(rutas.filas.map((f) => f[0])))

// --- 4. el asistente paso a paso ofrece la moderación en palabras
await clicTexto('.conmutador-modo button', 'Asistente paso a paso')
await page.waitForSelector('.guia-sem')
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][1].click())
await espera(300)
const guia = await page.$eval('.guia-cuerpo', (e) => e.textContent)
if (!guia.includes('¿El efecto de una causa cambia según otra? (moderación)')) fallo('el paso 2 no ofrece la moderación')
if (!guia.includes('el efecto de compromiso sobre desempeno depende de clima (moderación)')) fallo('la hipótesis de moderación no se lee en palabras')
const marcada = await page.evaluate(() => [...document.querySelectorAll('.guia-chips .chip.marcada')].some((c) => c.textContent.trim() === 'compromiso × clima'))
if (!marcada) fallo('la interacción del modelo no sale marcada en el asistente')
await foto('mod3_asistente_paso2_moderacion')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_moderacion: todo en orden')
