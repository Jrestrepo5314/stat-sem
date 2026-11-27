// Prueba de humo del asistente paso a paso del SEM (modo guiado): un estudiante que nunca ha
// escrito un modelo abre la encuesta, contesta las tres preguntas y estima.
// Uso: node test/ui_guiado.mjs [carpeta_capturas]   (requiere backend en :8000 y vite en :5173)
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
const nodos = () => page.evaluate(() => document.querySelectorAll('.lienzo .react-flow__node').length)
const lectura = () => page.evaluate(() => [...document.querySelectorAll('.lectura-sintaxis tr')].map((tr) => tr.textContent))
const textoGuia = () => page.$eval('.guia-cuerpo', (e) => e.textContent)

// --- 1. datos abiertos, lienzo vacío: se entra por el asistente, no por la sintaxis
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Abrir la encuesta de ejemplo')
await page.waitForSelector('.pestanas')
await clicTexto('.menu > button', 'SEM')
await clicTexto('.menu-item', 'Construir un modelo')
await page.waitForSelector('.guia-sem')
if (await page.$('.lienzo-sem textarea')) fallo('con el lienzo vacío se abrió el modo avanzado')
if (!(await textoGuia()).includes('Sus datos ya traen una pista')) fallo('no se ofrece la propuesta sacada de los nombres de las variables')
await foto('g1_paso1_con_propuesta')

// --- 2. paso 1 a mano: un concepto, su nombre con espacios y tilde, y dos preguntas
await clicTexto('.guia-cuerpo button', '+ Añadir un concepto')
await page.waitForSelector('.guia-tarjeta input')
await page.focus('.guia-tarjeta-cab input')
await page.type('.guia-tarjeta-cab input', 'Clima laboral')
await page.keyboard.press('Enter')
await espera(200)
if (!(await textoGuia()).includes('El nombre quedó como «Clima_laboral»')) fallo('no explica que el nombre perdió el espacio')
for (const v of ['cli1', 'cli2']) await page.evaluate((v) => [...document.querySelectorAll('.guia-items label')].find((l) => l.querySelector('code').textContent === v).querySelector('input').click(), v)
await espera(300)
if (!(await page.$eval('.guia-cuenta', (e) => e.textContent)).includes('2 preguntas')) fallo('el contador de preguntas no dice 2')
if (!(await page.$eval('.guia-cuenta', (e) => e.className)).includes('aviso')) fallo('dos preguntas no salen en ámbar')
if ((await lectura())[0] !== 'Clima_laboral =~ cli1 + cli2«Clima_laboral» se mide con cli1 y cli2.') fallo('la lectura de la sintaxis no acompaña: ' + JSON.stringify(await lectura()))
if (await nodos() !== 3) fallo('el diagrama no muestra el concepto y sus dos preguntas')
await foto('g2_paso1_un_concepto_a_mano')

// --- 3. la propuesta automática y el paso 2
await clicTexto('.guia-cuerpo button', 'Volver a la propuesta automática')
await page.waitForFunction(() => document.querySelectorAll('.guia-tarjeta').length === 3)
if (await nodos() !== 12) fallo('la propuesta no dejó 3 conceptos con 9 preguntas en el diagrama')
const ajenas = await page.evaluate(() => document.querySelectorAll('.guia-tarjeta')[0].querySelectorAll('li.ajena').length)
if (ajenas !== 6) fallo(`en el primer concepto deberían verse 6 preguntas ya usadas por otros, hay ${ajenas}`)
await foto('g3_paso1_tres_conceptos')
await clicTexto('.guia-pie button', 'Siguiente')
await page.waitForFunction(() => document.querySelector('.guia-cuerpo h4')?.textContent.startsWith('Paso 2'))
const chip = (tarjeta, nombre) => page.evaluate((tarjeta, nombre) => {
  const t = [...document.querySelectorAll('.guia-tarjeta')].find((x) => x.querySelector('.guia-pregunta').textContent.includes(`«${tarjeta}»`))
  const c = [...t.querySelectorAll('.guia-chips .chip')].find((x) => x.textContent.trim() === nombre)
  if (c.querySelector('input').disabled) return 'bloqueada'
  c.querySelector('input').click(); return 'ok'
}, tarjeta, nombre)
await chip('COM', 'CLI'); await espera(150)
await chip('DES', 'COM'); await espera(250)
if (await chip('CLI', 'DES') !== 'bloqueada') fallo('se pudo cerrar el círculo DES → CLI')
const t2 = await textoGuia()
if (!t2.includes('H1: CLI influye en COM.') || !t2.includes('H2: COM influye en DES.')) fallo('las hipótesis no aparecen en palabras')
if (!t2.includes('efecto indirecto')) fallo('no señala la mediación CLI → COM → DES')
if (!(await lectura()).some((l) => l.startsWith('DES ~ COM'))) fallo('la relación no llegó a la sintaxis')
await foto('g4_paso2_relaciones_e_hipotesis')

// --- 4. paso 3: revisión en verde y estimación en el orden recomendado
await clicTexto('.guia-pie button', 'Siguiente')
await page.waitForFunction(() => document.querySelector('.guia-cuerpo h4')?.textContent.startsWith('Paso 3'))
await page.waitForFunction(() => document.querySelector('.guia-revision')?.textContent.includes('No hay respuestas en blanco'), { timeout: 8000 })
const veredicto = await page.$eval('.guia-veredicto', (e) => e.textContent)
if (!veredicto.includes('Todo en orden')) fallo('el ejemplo no pasa la revisión en verde: ' + veredicto)
if (!(await textoGuia()).includes('400 casos para 20 parámetros')) fallo('no muestra la cuenta de casos por parámetro')
await foto('g5_paso3_revision')
await clicTexto('.guia-estimar button', '1.º Estimar solo la medición')
await page.waitForFunction(() => document.querySelectorAll('.salida').length >= 1, { timeout: 30000 })
await clicTexto('.guia-estimar button', '2.º Estimar el modelo completo')
await page.waitForFunction(() => document.querySelectorAll('.salida').length >= 2, { timeout: 30000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .rotulo-arista').length >= 9, { timeout: 10000 })
await page.waitForFunction(() => document.querySelector('.guia-cuerpo')?.textContent.includes('Ver las tablas de resultados'))
await espera(300)
await foto('g6_paso3_estimado')

// --- 5. un modelo con problemas: la revisión los nombra y no deja estimar
await page.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][0].click())
await page.waitForFunction(() => document.querySelector('.guia-cuerpo h4')?.textContent.startsWith('Paso 1'))
for (const v of ['des2', 'des3']) await page.evaluate((v) => [...document.querySelectorAll('.guia-tarjeta')[2].querySelectorAll('.guia-items label')].find((l) => l.querySelector('code').textContent === v).querySelector('input').click(), v)
await espera(300)
if (!(await page.evaluate(() => document.querySelector('.guia-pie button.primario').disabled))) fallo('con un concepto de una sola pregunta se puede pasar al paso 2')
await foto('g7_paso1_concepto_incompleto')

// --- 6. ida y vuelta con el modo avanzado sin perder el modelo
await clicTexto('.conmutador-modo button', 'Modo avanzado')
await page.waitForSelector('.lienzo-sem textarea')
const s = await page.$eval('.lienzo-sem textarea', (t) => t.value)
if (!s.includes('CLI =~ cli1 + cli2 + cli3') || !s.includes('COM ~ CLI')) fallo('el modelo del asistente no llegó a la sintaxis del modo avanzado: ' + s)
await clicTexto('.conmutador-modo button', 'Asistente paso a paso')
await page.waitForSelector('.guia-sem')
if ((await page.evaluate(() => document.querySelectorAll('.guia-tarjeta').length)) !== 3) fallo('al volver al asistente no se ven los tres conceptos en el paso 1 (uno quedó incompleto)')

if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('asistente paso a paso: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
