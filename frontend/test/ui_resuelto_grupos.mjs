// El ejemplo resuelto de comparación de grupos: abre la base con el modelo en el lienzo y «Comparar grupos» ya en pais;
// al estimar salen la invarianza parcial y las medias latentes con las cifras de la solución. Después se abre otra
// base y se comprueba que el lienzo no arrastra el modelo del ejemplo.
// Uso: URL=http://127.0.0.1:8013 node test/ui_resuelto_grupos.mjs [carpeta_capturas]   (con los ejemplos cargados)
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
const URL = process.env.URL || 'http://127.0.0.1:8013'
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1700,1000'] })
const p = await b.newPage(); await p.setViewport({ width: 1700, height: 1000 })
const errores = []; p.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const clic = (sel, texto) => p.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el) return false; el.click(); return true }, sel, texto)
const valorDe = (etiqueta) => p.evaluate((etiqueta) => [...document.querySelectorAll('.panel-sintaxis label')].find((x) => x.textContent.trim().startsWith(etiqueta))?.querySelector('select').value, etiqueta)
await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await p.goto(URL, { waitUntil: 'networkidle0' })

await clic('.menu > button', 'Archivo'); await clic('.menu-item', 'Ejemplos resueltos…')
await p.waitForSelector('.tarjeta-resuelto', { timeout: 20000 })
const abierto = await p.evaluate(() => {
  const t = [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes('Comparar grupos en un SEM'))
  const boton = t && [...t.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Abrir la base y el modelo')
  if (!boton) return false
  boton.click(); return true
})
if (!abierto) errores.push('la tarjeta «Comparar grupos en un SEM» no ofrece «Abrir la base y el modelo»')
else {
  await p.waitForSelector('.lienzo-sem textarea', { timeout: 30000 })
  await p.waitForFunction(() => document.querySelectorAll('.lienzo .react-flow__node').length === 12, { timeout: 10000 }).catch(() => errores.push('el lienzo no dibujó los 12 nodos del modelo'))
  await p.waitForFunction(() => [...document.querySelectorAll('.panel-sintaxis label')].some((x) => x.textContent.trim().startsWith('Comparar grupos')), { timeout: 15000 })
  await espera(500)
  if (await valorDe('Comparar grupos') !== 'pais') errores.push('el lienzo no abrió con «Comparar grupos» en pais: ' + await valorDe('Comparar grupos'))
  if (await valorDe('Estimador') !== 'ML') errores.push('el lienzo no abrió en máxima verosimilitud: ' + await valorDe('Estimador'))
  await clic('.panel-sintaxis .fila-botones button', 'Estimar el modelo completo')
  await p.waitForFunction(() => document.querySelectorAll('.salida').length > 0, { timeout: 120000 })
  await espera(500)
  await clic('.lienzo-sem button, .modal button', 'Cerrar')
  await espera(400)
  const t = await p.evaluate(() => {
    const r = {}
    for (const bl of [...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')) {
      const tb = bl.querySelector('table.tabla-salida'); if (!tb) continue
      r[bl.querySelector('h4').textContent] = [...tb.querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((x) => x.textContent))
    }
    return r
  })
  // las mismas cifras de la solución publicada
  const inv = t['Invarianza de medida entre grupos (Colombia, Perú)']
  if (!inv || inv.map((f) => f[0]).join(' | ') !== 'Configural | Métrica | Escalar | Escalar parcial | Estricta (con lo liberado antes)') errores.push('niveles de invarianza: ' + JSON.stringify(inv?.map((f) => f[0])))
  const lib = t['Invarianza parcial: lo que se dejó libre entre grupos']
  if (!lib || lib.length !== 1 || lib[0][2] !== 'Punto de partida (intercepto) de com2') errores.push('lo liberado: ' + JSON.stringify(lib))
  const med = t['Medias latentes: diferencias entre grupos']
  if (!med || med[0][1] !== 'Perú − Colombia' || Number(med[0][2]) !== 0.526) errores.push('medias latentes: ' + JSON.stringify(med?.[0]))
  await p.evaluate(() => [...[...document.querySelectorAll('.salida')].pop().querySelectorAll('.bloque')].find((x) => x.querySelector('h4')?.textContent.startsWith('Invarianza de medida'))?.scrollIntoView({ block: 'start' }))
  await espera(400)
  await p.screenshot({ path: OUT + '/rg1_grupos_del_ejemplo.png' })

  // otra base: el lienzo no debe traer el modelo (ni los coeficientes) del ejemplo
  await (await p.$('input[type=file]')).uploadFile(resolve('test/datos/encuesta_no_invariante.sav'))
  await p.waitForFunction(() => document.body.textContent.includes('encuesta_no_invariante.sav'), { timeout: 20000 })
  await espera(600)
  await clic('.menu > button', 'SEM'); await clic('.menu-item', 'Construir un modelo')
  await p.waitForSelector('.lienzo-sem', { timeout: 20000 })
  await espera(600)
  const estado = await p.evaluate(() => ({ nodos: document.querySelectorAll('.lienzo .react-flow__node').length, guia: !!document.querySelector('.guia-sem'), texto: document.querySelector('.lienzo-sem').textContent }))
  if (estado.nodos !== 0 || !estado.guia) errores.push(`al cambiar de base el lienzo arrastra el modelo anterior: ${estado.nodos} nodos, asistente ${estado.guia}`)
  if (estado.texto.includes('apoyo') || estado.texto.includes('permanencia')) errores.push('el lienzo de la base nueva menciona conceptos del ejemplo anterior')
  await p.screenshot({ path: OUT + '/rg2_otra_base_lienzo_limpio.png' })
}
await b.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_resuelto_grupos: todo en orden')
