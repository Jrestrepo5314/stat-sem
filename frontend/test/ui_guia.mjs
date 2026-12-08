// La guía de ejemplos dentro de la app: se abre encima, «Volver a la app» la cierra sin perder la base ni los resultados,
// «Ver la explicación» salta al ejemplo, y «Abrir este ejemplo en la app» carga la base con el cuadro prellenado.
// En la edición libre, donde el análisis del ejemplo no se ofrece, comprueba que la base se abre y sale el aviso.
// Uso: URL=http://127.0.0.1:8013 node test/ui_guia.mjs [carpeta_capturas]   (cualquier edición, con ejemplos cargados)
import puppeteer from 'puppeteer-core'
const URL = process.env.URL || 'http://127.0.0.1:8013'
const OUT = process.argv[2] ?? 'test/capturas'
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1500,950'] })
const p = await b.newPage(); await p.setViewport({ width: 1500, height: 950 })
const errores = []; p.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clic = (sel, texto) => p.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el) return false; el.click(); return true }, sel, texto)
// si la red falla al cargar, se reintenta una vez
const ir = (u) => p.goto(u, { waitUntil: 'networkidle0' }).catch(() => p.goto(u, { waitUntil: 'networkidle0' }))
await ir(URL)
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await ir(URL)
// la edición libre no ofrece todos los análisis: el paso 3 comprueba lo que corresponde a cada edición
const ofrecido = await p.evaluate(async () => { const e = await (await fetch('/api/edicion')).json(); return !e.permitidos || e.permitidos.includes('regresion_logistica') })

// 1) una base abierta y un análisis hecho, para comprobar que no se pierden al ir y volver de la guía
await clic('.fila-ejemplos button', 'Abrir la encuesta de ejemplo'); await p.waitForSelector('.pestanas')
await clic('.menu > button', 'Archivo'); await clic('.menu-item', 'Guía de ejemplos resueltos')
await p.waitForSelector('.visor-guia iframe')
const marco = await (await p.$('.visor-guia iframe')).contentFrame()
await marco.waitForSelector('.ejemplo')
// los enlaces se resuelven cuando la guía recibe la lista de la biblioteca
await marco.waitForFunction(() => [...document.querySelectorAll('.enl-solucion')].some((x) => x.getAttribute('href') !== '#'), { timeout: 15000 }).catch(() => {})
await espera(300)
const n = await marco.$$eval('.ejemplo', (s) => s.length)
if (n !== 42) errores.push('la guía no tiene 42 ejemplos: ' + n)
const conEnlace = await marco.$$eval('.enl-solucion', (a) => a.filter((x) => x.getAttribute('href') !== '#' && !x.classList.contains('oculto')).length)
if (conEnlace !== 42) errores.push('enlaces de solución resueltos: ' + conEnlace)
await p.screenshot({ path: OUT + '/gu1_guia_en_app.png' })
await marco.click('.barra-app .volver')
await p.waitForFunction(() => !document.querySelector('.visor-guia'), { timeout: 5000 }).catch(() => errores.push('«Volver a la app» no cerró la guía'))
if (!(await p.$('.pestanas'))) errores.push('al volver se perdió la base abierta')

// 2) desde la ventana de ejemplos: «Ver la explicación» salta a ese ejemplo
await clic('.menu > button', 'Archivo'); await clic('.menu-item', 'Ejemplos resueltos…')
await p.waitForSelector('.tarjeta-resuelto')
await p.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((t) => t.textContent.includes('Regresión logística binaria')).querySelectorAll('button.enlace')[0].click())
await p.waitForSelector('.visor-guia iframe')
const marco2 = await (await p.$('.visor-guia iframe')).contentFrame()
await marco2.waitForSelector('.ejemplo')
const visible = await marco2.waitForFunction(() => { const s = document.getElementById('09_regresion_logistica')?.getBoundingClientRect(); return !!s && s.top > -50 && s.top < 300 }, { timeout: 10000 }).then(() => true, () => false)
await espera(300)
if (!visible) errores.push('«Ver la explicación» no saltó al ejemplo de regresión logística')
await p.screenshot({ path: OUT + '/gu2_salto_al_ejemplo.png' })

// 3) «Abrir este ejemplo en la app»: cierra la guía, abre la base y el cuadro prellenado
await marco2.evaluate(() => document.getElementById('09_regresion_logistica').querySelector('.abrir-app').click())
if (ofrecido) {
  await p.waitForSelector('.dialogo-analisis', { timeout: 15000 }).catch(() => errores.push('no se abrió el cuadro del ejemplo'))
  if (await p.$('.visor-guia')) errores.push('la guía siguió abierta')
  const txt = await p.$eval('.dialogo-analisis', (d) => d.innerText).catch(() => '')
  if (!txt.includes('exporta') || !txt.includes('certificacion')) errores.push('el cuadro no vino prellenado')
} else {
  // edición libre: la regresión logística no se ofrece; la base se abre y un aviso dice dónde está el análisis
  await p.waitForFunction(() => document.body.innerText.includes('El análisis de este ejemplo está en la edición institucional'), { timeout: 15000 })
    .catch(() => errores.push('no salió el aviso de que el análisis está en la edición institucional'))
  if (await p.$('.visor-guia')) errores.push('la guía siguió abierta')
  if (await p.$('.dialogo-analisis')) errores.push('se abrió el cuadro de un análisis que esta edición no ofrece')
  if (!(await p.evaluate(() => document.body.innerText.includes('exportacion_mipymes.sav')))) errores.push('no se abrió la base del ejemplo')
}
await p.screenshot({ path: OUT + '/gu3_ejemplo_abierto.png' })

// 4) la guía sola (fuera de la app) ofrece ir a la app
await ir(URL + '/guia-ejemplos.html')
const boton = await p.$eval('.barra-app .volver', (a) => [a.textContent, a.getAttribute('href')])
if (boton[0] !== '← Ir a la app' || boton[1] !== '/') errores.push('fuera de la app, el botón debía decir «Ir a la app»: ' + boton)
await b.close()
console.log(errores.length ? 'FALLOS:\n' + errores.join('\n') : 'ui_guia: todo bien')
