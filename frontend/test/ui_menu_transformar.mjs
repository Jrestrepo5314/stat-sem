// Prueba de humo del menú Analizar en panel (columnas y buscador) y de las transformaciones del menú Datos.
// Uso: URL=http://127.0.0.1:8013 node test/ui_menu_transformar.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'

const URL = process.env.URL || 'http://127.0.0.1:5173'
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,950'] })
const page = await browser.newPage()
const errores = []
page.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const fallo = (m) => errores.push('comprobación: ' + m)
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel} (o está deshabilitado)`)
}
const escribirEn = async (campo, valor) => {
  const h = await page.evaluateHandle((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('input, textarea'), campo)
  await h.click({ clickCount: 3 }); await page.keyboard.press('Backspace'); await h.type(valor)
}
let nSalidas = 0
const aceptar = async () => {
  nSalidas += 1
  await clicTexto('.dialogo-analisis button', 'Aceptar')
  await page.waitForFunction((n) => document.querySelectorAll('.salida').length === n, { timeout: 30000 }, nSalidas)
  await espera(500)
}
const ultima = () => page.evaluate(() => [...document.querySelectorAll('.salida')].pop().innerText)
const columnas = () => page.evaluate(() => [...document.querySelectorAll('.ag-header-cell-text')].map((e) => e.textContent.trim()))
/** Limpia el buscador con su propio botón «borrar» y escribe la consulta. */
const buscar = async (t) => { const b = await page.$('.menu-buscador .enlace'); if (b) await b.click(); await page.type('.menu-buscador input', t) }
const resumen = () => page.$eval('.pestanas .tenue', (e) => e.textContent)

for (const [nombre, ancho, alto] of [['escritorio', 1500, 950], ['portatil', 1280, 720]]) {
  await page.setViewport({ width: ancho, height: alto })
  await page.goto(URL, { waitUntil: 'networkidle0' })
  await clicTexto('.fila-ejemplos button', 'Abrir la base del taller GAR-03')
  await page.waitForSelector('.pestanas')
  await clicTexto('.menu > button', 'Analizar')
  await page.waitForSelector('.menu-analizar')
  const m = await page.evaluate(() => {
    const panel = document.querySelector('.menu-lista.ancho').getBoundingClientRect()
    const items = [...document.querySelectorAll('.menu-analizar .menu-item')]
    const fuera = items.filter((e) => { const r = e.getBoundingClientRect(); return r.bottom > innerHeight || r.right > innerWidth }).length
    return { items: items.length, familias: document.querySelectorAll('.menu-familia').length, fuera, alto: Math.round(panel.height), ancho: Math.round(panel.width),
      cabe: panel.bottom <= innerHeight && panel.right <= innerWidth, desplaza: document.querySelector('.menu-lista.ancho').scrollHeight > document.querySelector('.menu-lista.ancho').clientHeight + 2 }
  })
  console.log(nombre, JSON.stringify(m))
  if (m.items !== 39 || m.familias !== 11) fallo(`${nombre}: el panel debía mostrar 39 análisis en 11 familias`)
  if (!m.cabe || m.fuera || m.desplaza) fallo(`${nombre}: el menú no cabe entero en la pantalla sin desplazarse (${JSON.stringify(m)})`)
  await page.screenshot({ path: `${OUT}/mn1_menu_${nombre}.png` })
  if (nombre === 'escritorio') {
    // el buscador entiende lo que el usuario quiere hacer
    for (const [texto, esperado] of [['comparar dos grupos', 'Prueba T para muestras independientes'], ['normalidad', 'Kolmogorov-Smirnov'], ['riesgo', 'Simulación de Montecarlo'],
      ['relación entre variables', 'Correlaciones bivariadas'], ['confiabilidad', 'Análisis de fiabilidad'], ['segmentar clientes', 'Conglomerados']]) {
      await buscar(texto); await espera(120)
      const hallados = await page.evaluate(() => [...document.querySelectorAll('.menu-hallados .menu-item')].map((e) => e.textContent))
      if (!hallados.slice(0, 4).some((h) => h.startsWith(esperado))) fallo(`buscar «${texto}» debía proponer «${esperado}»; propuso: ${hallados.slice(0, 3).map((h) => h.slice(0, 40)).join(' | ')}`)
    }
    await page.screenshot({ path: `${OUT}/mn2_buscador.png` })
    await buscar('zzzz'); await espera(100)
    if (!(await page.$('.menu-vacio'))) fallo('una búsqueda sin resultados debe decirlo')
    await buscar('normalidad'); await espera(100)
    await page.keyboard.press('Enter'); await page.waitForSelector('.dialogo-analisis')            // Enter abre el primero
    await clicTexto('.dialogo-analisis button', 'Cancelar')
  } else {
    await clicTexto('.menu > button', 'Analizar')
  }
}

// --- transformaciones (menú Datos), con la base del taller ya abierta
await page.setViewport({ width: 1500, height: 950 })
const abrirDatos = async (titulo) => { await clicTexto('.menu > button', 'Datos'); await clicTexto('.menu-item', titulo); await page.waitForSelector('.dialogo-analisis') }
await abrirDatos('Calcular variable')
await escribirEn('Nombre de la variable nueva', 'productividad')
// un clic en una variable de la lista escribe su nombre en la fórmula
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith('ventas ')).click())
await page.type('.dialogo-analisis textarea', ' / ')
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith('empleados ')).click())
const formula = await page.$eval('.dialogo-analisis textarea', (e) => e.value)
if (formula.replace(/\s+/g, ' ').trim() !== 'ventas / empleados') fallo(`la fórmula armada con clics quedó «${formula}»`)
await page.screenshot({ path: `${OUT}/mn3_calcular.png` })
await aceptar()
if (!(await ultima()).includes('Se creó la variable productividad')) fallo('calcular variable no informó la creación')
if (!(await resumen()).includes('12 variables')) fallo('la base debía quedar con 12 variables: ' + await resumen())

await abrirDatos('Recodificar')
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith('empleados ')).click())
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith('Variable que se recodifica')).querySelector('button.flecha').click())
await escribirEn('Reglas', 'min a 10 = 1 Micro\n11 a 50 = 2 Pequeña\n51 a max = 3 Mediana')
await escribirEn('Nombre de la variable nueva', 'tam_empleo')
await aceptar()
const rc = await ultima()
if (!rc.includes('Se creó la variable tam_empleo') || !rc.includes('Micro')) fallo('recodificar no informó las reglas aplicadas')

await abrirDatos('Seleccionar casos')
await escribirEn('Condición', 'vende_en_linea == 1')
await aceptar()
const sc = await ultima()
if (!/56 de 120 casos/.test(sc)) fallo('seleccionar casos debía quedarse con 56 de 120: ' + sc.slice(0, 120))
const rs = await resumen()
if (!rs.includes('56 casos') || !rs.includes('filtrado')) fallo('debía abrirse la base filtrada con 56 casos: ' + rs)
const abiertas = await page.evaluate(() => [...document.querySelectorAll('.cabecera select option')].map((o) => o.textContent))
if (!abiertas.some((t) => t.includes('GAR03') && !t.includes('filtrado'))) fallo('la base original debía seguir en la lista de conjuntos abiertos')

await abrirDatos('Ordenar casos')
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith('ventas ')).click())
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith('Ordenar por')).querySelector('button.flecha').click())
await page.evaluate(() => [...document.querySelectorAll('.dialogo-analisis label')].find((l) => l.textContent.includes('De mayor a menor')).querySelector('input').click())
await aceptar()
if (!(await ultima()).includes('de mayor a menor')) fallo('ordenar casos no informó el orden')

// un error de fórmula se explica en el propio cuadro y no cambia la base
await abrirDatos('Calcular variable')
await escribirEn('Nombre de la variable nueva', 'x')
await escribirEn('Fórmula', 'ventas + noexiste')
await clicTexto('.dialogo-analisis button', 'Aceptar'); await espera(900)
const err = await page.evaluate(() => document.querySelector('.dialogo-analisis')?.innerText || '')
if (!err.includes('no existe la variable')) fallo('el error de la fórmula debía mostrarse en el cuadro')
await clicTexto('.dialogo-analisis button', 'Cancelar')
await page.screenshot({ path: `${OUT}/mn4_despues_de_transformar.png` })

if (errores.length) { console.log('ERRORES:'); errores.forEach((e) => console.log(' ', e)) } else console.log('menú y transformaciones: todo bien')
await browser.close()
process.exit(errores.length ? 1 : 0)
