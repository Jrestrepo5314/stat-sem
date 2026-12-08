// El ejemplo resuelto de PLS-SEM con moderación: abre la base con el modelo en el lienzo y el estimador ya en PLS-SEM;
// al estimar salen la tabla de pendientes simples y su gráfico.
// Uso: URL=http://127.0.0.1:8013 node test/ui_resuelto_moderacion.mjs [carpeta_capturas]   (con los ejemplos cargados)
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'node:fs'
const URL = process.env.URL || 'http://127.0.0.1:8013'
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1500,950'] })
const p = await b.newPage(); await p.setViewport({ width: 1500, height: 950 })
const errores = []; p.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clic = (sel, texto) => p.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el) return false; el.click(); return true }, sel, texto)
await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await p.goto(URL, { waitUntil: 'networkidle0' })

await clic('.menu > button', 'Archivo'); await clic('.menu-item', 'Ejemplos resueltos…') || errores.push('no encontré la entrada a los ejemplos resueltos')
await p.waitForSelector('.tarjeta-resuelto', { timeout: 20000 })
const abierto = await p.evaluate(() => {
  const t = [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes('PLS-SEM con moderación'))
  const boton = t && [...t.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Abrir la base y el modelo')
  if (!boton) return false
  boton.click(); return true
})
if (!abierto) errores.push('la tarjeta «PLS-SEM con moderación» no ofrece «Abrir la base y el modelo»')
else {
  await p.waitForSelector('.lienzo-sem textarea', { timeout: 30000 })
  await p.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 13, { timeout: 10000 }).catch(() => errores.push('el lienzo no dibujó los 13 nodos del modelo'))
  const estimador = await p.evaluate(() => [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith('Estimador')).querySelector('select').value)
  if (estimador !== 'PLS') errores.push('el lienzo no abrió en PLS-SEM: ' + estimador)
  // en el asistente, con el método equivocado, el aviso dice qué hacer y trae el botón para cambiarlo
  await clic('.conmutador-modo button', 'Asistente paso a paso')
  await p.waitForSelector('.guia-sem')
  await p.evaluate(() => [...document.querySelectorAll('.guia-pasos button')][2].click())
  await espera(300)
  const metodo = (v) => p.evaluate((v) => {
    const s = [...document.querySelectorAll('label.guia-estimador')].find((x) => x.textContent.trim().startsWith('¿Con qué método')).querySelector('select')
    if (v === undefined) return s.value
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, v)
    s.dispatchEvent(new Event('change', { bubbles: true }))
  }, v)
  await metodo('ML')
  await espera(200)
  const revision = await p.$eval('.guia-cuerpo', (e) => e.textContent)
  if (!revision.includes('El método elegido no calcula la moderación entre conceptos')) errores.push('la revisión no advierte del método antes de estimar')
  if (!revision.includes('Hay 1 problema que corregir antes de estimar')) errores.push('el veredicto no cuenta el problema del método')
  if (!revision.includes('Qué hacer: cambie el método a «Mínimos cuadrados parciales (PLS-SEM)»')) errores.push('la revisión no dice qué hacer')
  const apagado = await p.evaluate(() => [...document.querySelectorAll('.guia-sem button')].find((x) => x.textContent.trim().startsWith('2.º Estimar el modelo completo')).disabled)
  if (!apagado) errores.push('con el método equivocado se puede pulsar estimar')
  await p.screenshot({ path: OUT + '/rm0_aviso_cambiar_metodo.png' })
  if (!(await clic('.guia-sem button', 'Cambiar el método a PLS-SEM'))) errores.push('falta el botón «Cambiar el método a PLS-SEM»')
  await espera(300)
  if (await metodo() !== 'PLS') errores.push('el botón no cambió el método')
  if (await p.$('.guia-sem .error-dialogo')) errores.push('el aviso sigue a la vista después de cambiar de método')
  if (!(await p.$eval('.guia-cuerpo', (e) => e.textContent)).includes('Todo en orden: el modelo está listo para estimar')) errores.push('tras cambiar de método la revisión no queda en orden')
  await clic('.conmutador-modo button', 'Modo avanzado')
  await p.waitForSelector('.panel-sintaxis .fila-botones button')
  await clic('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
  await p.waitForFunction(() => document.querySelectorAll('.salida').length > 0, { timeout: 120000 })
  await espera(500)
  await clic('.lienzo-sem button, .modal button', 'Cerrar')
  await espera(400)
  const r = await p.evaluate(() => {
    const bloques = [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')]
    const mod = bloques.find((x) => x.querySelector('h4')?.textContent === 'Moderación (pendientes simples)')
    const fig = bloques.find((x) => x.querySelector('h4')?.textContent === 'Pendientes simples · capacitacion → desempeno según autonomia')
    fig?.scrollIntoView({ block: 'center' })
    return { pendientes: mod ? [...mod.querySelectorAll('tbody tr')].map((tr) => Number(tr.children[2].textContent)) : null, ancho: fig?.querySelector('img.figura-salida')?.naturalWidth ?? 0 }
  })
  // los mismos valores de la solución publicada
  if (JSON.stringify(r.pendientes) !== JSON.stringify([0.189, 0.335, 0.482])) errores.push('pendientes simples distintas de las de la solución: ' + JSON.stringify(r.pendientes))
  if (!r.ancho) errores.push('falta el gráfico de pendientes simples')
  await espera(400)
  await p.screenshot({ path: OUT + '/rm1_pendientes_del_ejemplo.png' })
}
await b.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_resuelto_moderacion: todo en orden')
