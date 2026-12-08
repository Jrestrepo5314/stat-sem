// Recorrido del análisis multigrupo: invarianza de medida por covarianzas (configural, métrica, escalar, estricta)
// y MICOM con permutación en PLS-SEM, eligiendo la variable de grupo en el lienzo.
// Uso: URL=http://127.0.0.1:8013 node test/ui_multigrupo.mjs [carpeta_capturas]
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
const selector = (etiqueta) => page.evaluate((etiqueta) => {
  const l = [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith(etiqueta))
  return l ? [...l.querySelectorAll('option')].map((o) => o.value) : null
}, etiqueta)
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

// --- 1. el ejemplo guiado: el selector ofrece las variables de pocas categorías que no están en el modelo
await page.goto(URL, { waitUntil: 'networkidle0' })
await clicTexto('.fila-ejemplos button', 'Ver un SEM de ejemplo')
await page.waitForSelector('.lienzo-sem textarea', { timeout: 20000 })
await page.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 12, { timeout: 10000 })
await escribirSintaxis('clima =~ cli1 + cli2 + cli3\ncompromiso =~ com1 + com2 + com3\ndesempeno =~ des1 + des2 + des3\ncompromiso ~ clima\ndesempeno ~ clima + compromiso')
const opciones = await selector('Comparar grupos')
if (!opciones) fallo('el lienzo no ofrece «Comparar grupos»')
else {
  if (opciones[0] !== '' || !opciones.includes('sexo') || !opciones.includes('area')) fallo('opciones de grupo: ' + opciones.join(', '))
  if (opciones.includes('cli1') || opciones.includes('salario')) fallo('se ofrecen como grupo variables del modelo o continuas: ' + opciones.join(', '))
}

// --- 2. por covarianzas: invarianza configural, métrica, escalar y estricta
await elegir('Comparar grupos', 'sexo')
await espera(200)
await foto('mg1_elegir_grupo')
await estimar()
let t = await tablas()
const inv = Object.entries(t).find(([k]) => k.startsWith('Invarianza de medida entre grupos'))?.[1]
if (!inv) fallo('falta la tabla de invarianza: ' + Object.keys(t).join(' | '))
else {
  if (inv.filas.map((f) => f[0]).join('|') !== 'Configural|Métrica|Escalar|Estricta') fallo('niveles de invarianza: ' + inv.filas.map((f) => f[0]).join('|'))
  if (Math.abs(Number(inv.filas[0][1]) - 60.636) > 0.01 || inv.filas[0][2] !== '48') fallo('el configural no da chi-cuadrado 60.636 con 48 gl: ' + JSON.stringify(inv.filas[0]))
}
const medias = t['Medias latentes: diferencias entre grupos']
if (!medias || medias.filas.length !== 3 || medias.filas[0][1] !== 'Hombre − Mujer') fallo('medias latentes: ' + JSON.stringify(medias?.filas))
else if (Math.abs(Number(medias.filas[2][2]) + 0.158) > 0.002) fallo('diferencia de desempeno entre grupos: ' + medias.filas[2][2])
const cargas = t['Cargas estandarizadas por grupo (modelo configural)']
if (!cargas || cargas.columnas.join('|') !== 'Constructo|Indicador|Mujer|Hombre|Mayor diferencia') fallo('cargas por grupo: ' + JSON.stringify(cargas?.columnas))
if (!t['Relaciones por grupo y diferencias entre grupos']) fallo('falta la tabla de relaciones por grupo')
if (!t['Índices de ajuste global']) fallo('con grupos se perdieron los resultados de todos los casos')
if (await page.evaluate(() => document.querySelectorAll('.lienzo .rotulo-arista').length) < 12) fallo('el lienzo no muestra las estimaciones tras comparar grupos')

// --- 3. en PLS-SEM: MICOM y permutación, con tres grupos (tres parejas)
await elegir('Estimador', 'PLS')
await espera(200)
await elegir('Remuestreos', '500')
await elegir('Comparar grupos', 'area')
await estimar()
t = await tablas()
const micom = Object.keys(t).filter((k) => k.startsWith('Invarianza de medida (MICOM)'))
if (micom.length !== 3) fallo('con tres áreas deberían salir tres comparaciones MICOM: ' + micom.join(' | '))
else if (!t[micom[0]].columnas.includes('¿Compuesta invariante?')) fallo('MICOM sin la prueba de permutación: ' + t[micom[0]].columnas.join('|'))
const porGrupo = t['Coeficientes de ruta por grupo']
if (!porGrupo || porGrupo.columnas.join('|') !== 'Ruta|Operaciones|Comercial|Administración') fallo('rutas por grupo: ' + JSON.stringify(porGrupo?.columnas))
if (Object.keys(t).filter((k) => k.startsWith('Diferencias entre grupos en las rutas')).length !== 3) fallo('faltan las tablas de diferencias entre rutas')
await clicTexto('.lienzo-sem button', 'Cerrar')
await espera(400)
await page.evaluate(() => { const s = [...document.querySelectorAll('.salida')].pop(); s.scrollIntoView() })
await espera(300)
await foto('mg2_resultados_pls_por_grupos')

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_multigrupo: todo en orden')
