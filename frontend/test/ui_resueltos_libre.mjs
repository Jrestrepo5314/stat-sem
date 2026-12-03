// Edición libre: las tarjetas de ejemplos con análisis institucional lo avisan y no ofrecen la calculadora;
// las de análisis libres abren la base con el cuadro prellenado.
// Uso: URL=https://sem.jarestrepo.com node test/ui_resueltos_libre.mjs [carpeta_capturas]
import puppeteer from 'puppeteer-core'
const URL = process.env.URL || 'https://sem.jarestrepo.com'
const OUT = process.argv[2] ?? 'test/capturas'
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--window-size=1500,950'] })
const p = await b.newPage(); await p.setViewport({ width: 1500, height: 950 })
const errores = []; p.on('pageerror', (e) => errores.push(e.message))
await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => localStorage.setItem('statsem_registro', '{"correo":"prueba@ejemplo.org"}'))
await p.goto(URL, { waitUntil: 'networkidle0' })
await p.evaluate(() => [...document.querySelectorAll('.vacio button.enlace')].find((x) => x.textContent.includes('Vea los ejemplos')).click())
await p.waitForSelector('.tarjeta-resuelto')
const tarjeta = (t) => p.evaluate((t) => { const c = [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes(t)); return { aviso: !!c.querySelector('.aviso-inst'), botones: [...c.querySelectorAll('button, a')].map((x) => x.textContent.trim()) } }, t)
const mc = await tarjeta('Simulación de Montecarlo')
if (!mc.aviso || mc.botones.some((x) => x.includes('calculadora'))) errores.push('Montecarlo en la libre: ' + JSON.stringify(mc))
const a2 = await tarjeta('ANOVA de dos factores con interacción')
if (!a2.aviso || !a2.botones.includes('Abrir la base')) errores.push('ANOVA 2 factores en la libre: ' + JSON.stringify(a2))
const by = await tarjeta('Teorema de Bayes: ¿qué tan confiable')
if (by.aviso || !by.botones.some((x) => x.includes('calculadora'))) errores.push('Bayes de una prueba debía ser libre: ' + JSON.stringify(by))
const tt = await tarjeta('Prueba t para muestras independientes')
if (tt.aviso || !tt.botones.includes('Abrir la base y el análisis')) errores.push('t independientes debía ser libre: ' + JSON.stringify(tt))
await p.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes('Simulación de Montecarlo')).scrollIntoView())
await p.screenshot({ path: OUT + '/lb1_tarjetas_libre.png' })
// un ejemplo libre abre con el cuadro prellenado
await p.evaluate(() => [...document.querySelectorAll('.tarjeta-resuelto')].find((x) => x.textContent.includes('Prueba t para muestras independientes')).querySelector('button.primario').click())
await p.waitForSelector('.dialogo-analisis', { timeout: 15000 })
const txt = await p.$eval('.dialogo-analisis', (d) => d.innerText)
if (!txt.includes('satisfaccion') || !txt.includes('vende_en_linea')) errores.push('el cuadro de la t no vino prellenado')
await b.close()
console.log(errores.length ? 'FALLOS: ' + errores.join(' | ') : 'ui_resueltos_libre: todo bien')
