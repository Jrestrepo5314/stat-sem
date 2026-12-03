// Prueba de interfaz: biblioteca de ejemplos resueltos (entrar como administrador, publicar, abrir la base con su
// análisis) y el módulo de validez de contenido sobre esa base. Al final borra el ejemplo de prueba.
// Uso: URL=http://127.0.0.1:8013 CLAVE=... node test/ui_resueltos.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
import { existsSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const URL = process.env.URL || 'http://127.0.0.1:5173'
const CLAVE = process.env.CLAVE
if (!CLAVE) throw new Error('Falta la variable CLAVE (clave de administrador del servidor de prueba)')
const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync)
const OUT = process.argv[2] ?? 'test/capturas'
mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1500,950'] })
const page = await browser.newPage()
await page.setViewport({ width: 1500, height: 950 })
const errores = []
page.on('pageerror', (e) => errores.push('pageerror: ' + e.message))
page.on('dialog', (d) => d.accept())
const espera = (ms) => new Promise((r) => setTimeout(r, ms))
const fallo = (m) => errores.push('comprobación: ' + m)
const clicTexto = async (sel, texto) => {
  const ok = await page.evaluate((sel, texto) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().startsWith(texto)); if (!el || el.disabled) return false; el.click(); return true }, sel, texto)
  if (!ok) throw new Error(`no encontré "${texto}" en ${sel} (o está deshabilitado)`)
}
const escribir = async (rotulo, valor) => {
  const h = await page.evaluateHandle((rotulo) => [...document.querySelectorAll('.caja-admin label')].find((l) => l.textContent.trim().startsWith(rotulo)).querySelector('input, textarea, select'), rotulo)
  await h.asElement().type(valor)
}
const mover = async (variable, campo) => {
  await page.evaluate((variable) => [...document.querySelectorAll('.dialogo-analisis .lista-disponibles li')].find((li) => li.textContent.trim().startsWith(variable + ' ') || li.textContent.trim() === variable).click(), variable)
  await page.evaluate((campo) => [...document.querySelectorAll('.dialogo-analisis .campo')].find((x) => x.textContent.trim().startsWith(campo)).querySelector('button.flecha').click(), campo)
  await espera(100)
}

await page.goto(URL, { waitUntil: 'networkidle0' })
// la edición libre pide registro; en la prueba se marca como hecho
await page.evaluate(() => { try { localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}') } catch { /* nada */ } })
await page.goto(URL, { waitUntil: 'networkidle0' })

// --- la biblioteca se abre desde la pantalla vacía
await clicTexto('.vacio button.enlace', 'Vea los ejemplos resueltos')
await page.waitForSelector('.modal-resueltos')
await page.screenshot({ path: `${OUT}/rs1_biblioteca_vacia.png` })

// --- administrador: clave equivocada y luego la buena
await clicTexto('.modal-resueltos button', 'Administrar')
await page.type('.caja-admin input[type=password]', 'equivocada')
await clicTexto('.caja-admin button', 'Entrar')
await page.waitForSelector('.caja-admin .mensaje-modal.error', { timeout: 5000 }).catch(() => fallo('la clave equivocada no mostró error'))
await page.$eval('.caja-admin input[type=password]', (i) => { i.value = '' })
await page.click('.caja-admin input[type=password]', { clickCount: 3 })
await page.keyboard.press('Backspace')
for (let i = 0; i < 12; i++) await page.keyboard.press('Backspace')
await page.type('.caja-admin input[type=password]', CLAVE)
await clicTexto('.caja-admin button', 'Entrar')
await page.waitForFunction(() => [...document.querySelectorAll('.caja-admin b')].some((b) => b.textContent.includes('Subir un ejemplo resuelto')), { timeout: 5000 })

// --- publicar un ejemplo con base, solución y el análisis que se abre
await escribir('Título', 'Prueba UI: validez de contenido con 7 jueces')
await escribir('Descripción', 'Siete jueces califican seis ítems de 1 a 4 en relevancia.')
await page.evaluate(() => { const s = [...document.querySelectorAll('.caja-admin label')].find((l) => l.textContent.startsWith('Análisis que se abre')).querySelector('select'); const set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set; set.call(s, 'validez_contenido'); s.dispatchEvent(new Event('change', { bubbles: true })) })
const archivos = await page.$$('.caja-admin input[type=file]')
await archivos[0].uploadFile(resolve('test/datos/jueces_validez.csv'))
await archivos[1].uploadFile(resolve('test/datos/solucion_prueba.pdf'))
await clicTexto('.caja-admin button', 'Publicar el ejemplo')
await page.waitForFunction(() => [...document.querySelectorAll('.tarjeta-resuelto b')].some((b) => b.textContent.includes('Prueba UI: validez')), { timeout: 10000 })
await page.screenshot({ path: `${OUT}/rs2_publicado.png` })
const enlaceSol = await page.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((t) => t.textContent.includes('Prueba UI')).querySelector('a.boton')?.getAttribute('href'))
const sol = await page.evaluate(async (h) => { const r = await fetch(h); return { ok: r.ok, disp: r.headers.get('content-disposition'), texto: await r.text() } }, enlaceSol)
if (!sol.ok || !sol.disp?.includes('attachment') || !sol.texto.startsWith('%PDF')) fallo('la solución no se descarga como archivo PDF')

// --- abrir la base y el análisis
await page.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((t) => t.textContent.includes('Prueba UI')).querySelector('button.primario').click())
await page.waitForSelector('.dialogo-analisis', { timeout: 10000 })
const tituloDialogo = await page.$eval('.dialogo-analisis', (d) => d.textContent)
if (!tituloDialogo.includes('Validez de contenido')) fallo('no se abrió el cuadro de validez de contenido')
await page.screenshot({ path: `${OUT}/rs3_dialogo_validez.png` })
for (const v of ['it1', 'it2', 'it3', 'it4', 'it5', 'it6']) await mover(v, 'Ítems')
await clicTexto('.dialogo-analisis button', 'Aceptar')
await page.waitForFunction(() => document.querySelectorAll('.salida').length === 1, { timeout: 30000 })
await espera(500)
const salida = await page.evaluate(() => document.querySelector('.salida').innerText)
for (const t of ['Lawshe: razón de validez de contenido', 'CVR crítico exacto', 'Polit y Beck', 'V de Aiken', 'S-CVI/Ave', 'Ítems para revisar'])
  if (!salida.includes(t)) fallo('la salida no trae: ' + t)
if (!salida.includes('se conservaron 3 de 6 ítems')) fallo('Lawshe con 7 jueces debía conservar 3 de 6 ítems (it1, it2, it3)')
await page.screenshot({ path: `${OUT}/rs4_salida_validez.png` })
await page.evaluate(() => document.querySelector('.contenido-salidas').scrollTo(0, 900))
await espera(200)
await page.screenshot({ path: `${OUT}/rs5_salida_validez_abajo.png` })

// --- borrar el ejemplo de prueba (sigue el modo administrador en la pestaña)
await clicTexto('.menu > button', 'Archivo')
await clicTexto('.menu-item', 'Ejemplos resueltos')
await page.waitForFunction(() => [...document.querySelectorAll('.tarjeta-resuelto')].some((t) => t.textContent.includes('Prueba UI') && t.querySelector('button.peligro')), { timeout: 8000 })
await page.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((t) => t.textContent.includes('Prueba UI')).querySelector('button.peligro').click())
await page.waitForFunction(() => ![...document.querySelectorAll('.tarjeta-resuelto')].some((t) => t.textContent.includes('Prueba UI')), { timeout: 8000 })

await browser.close()
if (errores.length) { console.error('FALLOS:\n' + errores.join('\n')); process.exit(1) }
console.log('ui_resueltos: todo bien')
