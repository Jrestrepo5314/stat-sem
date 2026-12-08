import { useMemo, useRef, useState } from 'react'
import type { Variable } from '../tipos'
import { causasDe, cierraCirculo, hipotesis, itemsDe, mediaciones, nombreValido, revisar, type Diagnostico, type Nivel } from '../sem/revision'
import { dimensionesDe, modeloVacio, nombreLatenteLibre, proponerCadena, renombrarLatente, sinHuerfanas, superiorDe, type ModeloSEM } from '../sem/sintaxis'

const NOMBRE = /^[A-Za-z_][A-Za-z0-9_.]*$/
const MEDIDA: Record<string, string> = { escala: 'escala (cantidad)', ordinal: 'ordinal (grados, como 1 a 5)', nominal: 'nominal (categorías)' }
const SIGNO: Record<Nivel, string> = { ok: '✓', aviso: '!', error: '✕' }

/** Cuántas veces se remuestrea en PLS-SEM para obtener errores típicos e intervalos. */
export const REMUESTREOS: { valor: number; nombre: string }[] = [
  { valor: 500, nombre: '500 (rápido, para explorar)' },
  { valor: 1000, nombre: '1,000 (lo habitual)' },
  { valor: 5000, nombre: '5,000 (para el informe final)' },
  { valor: 0, nombre: 'Sin remuestreo (sin pruebas de significación)' },
]

/** En el SEM por covarianzas el remuestreo es opcional: sirve para los intervalos de los efectos indirectos. */
export const REMUESTREOS_CB: { valor: number; nombre: string }[] = [
  { valor: 0, nombre: 'Sin remuestreo (lo habitual)' },
  { valor: 500, nombre: '500 (unos segundos)' },
  { valor: 1000, nombre: '1,000 (para el informe; puede tardar medio minuto)' },
  { valor: 2000, nombre: '2,000 (tarda cerca de un minuto)' },
]

/** El servidor avisa así cuando el modelo trae una moderación entre conceptos y el método no es PLS-SEM. */
export const pideCambiarAPLS = (error: string) => error.includes('cambie el método de estimación a «Mínimos cuadrados parciales (PLS-SEM)»')

export const ESTIMADORES: { clave: string; nombre: string; cuando: string }[] = [
  { clave: 'ML', nombre: 'Máxima verosimilitud (ML)', cuando: 'La opción habitual. Sirve cuando las respuestas tienen cinco o más opciones y la muestra es de 200 casos o más.' },
  { clave: 'MLM', nombre: 'Máxima verosimilitud robusta (MLM)', cuando: 'Lo mismo que ML, con errores típicos y ajuste corregidos (Satorra-Bentler) para cuando las respuestas no siguen la curva normal: muy cargadas a un lado o con colas largas. Necesita casos completos.' },
  { clave: 'PLS', nombre: 'Mínimos cuadrados parciales (PLS-SEM)', cuando: 'Para predecir y explorar, con muestras pequeñas, respuestas que no siguen la curva normal o constructos formativos. De los índices de ajuste solo da el SRMR (no CFI ni RMSEA); la significación sale del remuestreo.' },
  { clave: 'DWLS', nombre: 'Mínimos cuadrados ponderados diagonalmente (DWLS)', cuando: 'Para preguntas con pocas opciones de respuesta (de 2 a 4), donde ML se queda corta.' },
  { clave: 'FIML', nombre: 'ML con información completa (FIML)', cuando: 'Cuando hay respuestas en blanco y no quiere perder esos casos.' },
  { clave: 'GLS', nombre: 'Mínimos cuadrados generalizados (GLS)', cuando: 'Alternativa a ML; rara vez cambia las conclusiones.' },
  { clave: 'ULS', nombre: 'Mínimos cuadrados no ponderados (ULS)', cuando: 'No supone normalidad, pero sus errores típicos son menos fiables.' },
]

interface Props {
  variables: Variable[]
  modelo: ModeloSEM
  /** la medición que sale de los nombres de las variables (cli1, cli2, cli3 → CLI) */
  propuesta: ModeloSEM
  diagnostico: Diagnostico | null
  nCasos: number
  estimador: string
  onEstimador: (e: string) => void
  replicas: number
  onReplicas: (n: number) => void
  /** variable que forma los grupos a comparar ('' = no comparar) y las candidatas (pocas categorías, fuera del modelo) */
  grupo: string
  onGrupo: (g: string) => void
  paraGrupos: Variable[]
  /** solo PLS-SEM: añadir la capacidad de predicción (PLSpredict) y el mapa de importancia-rendimiento (IPMA) */
  prediccion: boolean
  onPrediccion: (v: boolean) => void
  onModelo: (m: ModeloSEM) => void
  onEstimar: (soloMedicion: boolean) => void
  ocupado: boolean
  estimado: boolean
  error: string | null
  onVerResultados: () => void
  onAvanzado: () => void
}

/**
 * El asistente paso a paso: el estudiante contesta tres preguntas en castellano y el
 * modelo (el mismo ModeloSEM del lienzo) se va armando solo. No sabe de sintaxis.
 */
export default function AsistenteSEM(p: Props) {
  const { modelo: m, variables } = p
  // conceptos generales recién creados, que todavía no tienen dimensiones marcadas (el modelo aún no los distingue)
  const [enObra, setEnObra] = useState<string[]>([])
  const esGeneral = (l: string) => dimensionesDe(m, l).length > 0 || enObra.includes(l)
  /** Un concepto está completo con dos preguntas o más; uno general, con dos dimensiones o más. */
  const completo = (l: string) => (esGeneral(l) ? dimensionesDe(m, l).length : itemsDe(m, l).length) >= 2
  const [paso, setPaso] = useState<1 | 2 | 3>(() => (m.latentes.length === 0 || m.latentes.some((l) => !completo(l)) ? 1 : m.regresiones.length ? 3 : 2))
  const [borrador, setBorrador] = useState<Record<string, string>>({})
  const [aviso, setAviso] = useState<string | null>(null)
  const [filtro, setFiltro] = useState<Record<string, string>>({})
  const sinTildes = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  const numericas = useMemo(() => variables.filter((v) => v.tipo === 'numerica'), [variables])
  // prefijos que agrupan tres o más variables (cli1, cli2, cli3 → cli; P13_7#0, P13_8#1 → P13): sirven de atajo para ver un bloque entero
  const bloques = useMemo(() => {
    const cuenta = new Map<string, number>()
    for (const v of numericas) {
      const pref = /^([A-Za-zÁÉÍÓÚÑáéíóúñ]+\d*)[_#.\-]/.exec(v.nombre)?.[1] ?? /^([A-Za-zÁÉÍÓÚÑáéíóúñ]{2,})\d+$/.exec(v.nombre)?.[1]
      if (pref) cuenta.set(pref, (cuenta.get(pref) ?? 0) + 1)
    }
    return [...cuenta.entries()].filter(([, n]) => n >= 3).slice(0, 40)
  }, [numericas])

  const duenio = new Map<string, string>()
  for (const l of m.latentes) for (const i of itemsDe(m, l)) if (!duenio.has(i)) duenio.set(i, l)

  // ---------- paso 1: conceptos y sus preguntas
  const anadirConcepto = () => {
    const nombre = nombreLatenteLibre(m, 'Concepto')
    p.onModelo({ ...structuredClone(m), latentes: [...m.latentes, nombre] })
  }
  const anadirGeneral = () => {
    const nombre = nombreLatenteLibre(m, 'General')
    setEnObra((g) => [...g, nombre])
    p.onModelo({ ...structuredClone(m), latentes: [...m.latentes, nombre] })
  }
  /** Marca o quita un concepto como dimensión de un concepto general. Una dimensión no conserva relaciones propias. */
  const alternarDimension = (general: string, d: string) => {
    const r = structuredClone(m)
    if (r.cargas.some(([a, b]) => a === general && b === d)) r.cargas = r.cargas.filter(([a, b]) => !(a === general && b === d))
    else {
      r.cargas.push([general, d])
      const antes = r.regresiones.length
      r.regresiones = r.regresiones.filter(([dep, c]) => dep !== d && c !== d && !c.split(':').includes(d))
      setAviso(antes !== r.regresiones.length ? `Se quitaron las relaciones de «${d}»: al ser una dimensión, se relaciona con los demás a través de «${general}».` : null)
    }
    p.onModelo(sinHuerfanas(r))
  }
  const quitarConcepto = (l: string) => {
    const r = structuredClone(m)
    r.latentes = r.latentes.filter((x) => x !== l)
    const sin = (par: [string, string]) => par[0] !== l && par[1] !== l && !(par[1].includes(':') && par[1].split(':').includes(l))
    r.cargas = r.cargas.filter(sin); r.regresiones = r.regresiones.filter(sin); r.covarianzas = r.covarianzas.filter(sin)
    p.onModelo(sinHuerfanas(r))
  }
  const alternarItem = (l: string, item: string) => {
    const r = structuredClone(m)
    if (r.cargas.some(([a, b]) => a === l && b === item)) r.cargas = r.cargas.filter(([a, b]) => !(a === l && b === item))
    else { r.cargas.push([l, item]); if (!r.observadas.includes(item)) r.observadas.push(item) }
    p.onModelo(sinHuerfanas(r))
  }
  /** Marca o quita varias preguntas de un concepto en un solo paso (las que ya miden otro concepto no se tocan). */
  const marcarVarias = (l: string, nombres: string[], marcar: boolean) => {
    const r = structuredClone(m)
    for (const item of nombres) {
      const esta = r.cargas.some(([a, b]) => a === l && b === item)
      if (marcar && !esta && !r.cargas.some(([a, b]) => a !== l && b === item)) { r.cargas.push([l, item]); if (!r.observadas.includes(item)) r.observadas.push(item) }
      if (!marcar && esta) r.cargas = r.cargas.filter(([a, b]) => !(a === l && b === item))
    }
    p.onModelo(sinHuerfanas(r))
  }
  // última casilla tocada en cada concepto: con Mayús+clic se marca todo el tramo hasta la siguiente
  const ultimaTocada = useRef<Record<string, string>>({})
  const tocar = (l: string, nombre: string, conMayus: boolean, visibles: string[], marcada: boolean) => {
    const desde = ultimaTocada.current[l]
    ultimaTocada.current[l] = nombre
    const i = desde ? visibles.indexOf(desde) : -1, j = visibles.indexOf(nombre)
    if (conMayus && i >= 0 && j >= 0 && i !== j) marcarVarias(l, visibles.slice(Math.min(i, j), Math.max(i, j) + 1), !marcada)
    else alternarItem(l, nombre)
  }
  const confirmarNombre = (l: string) => {
    const tecleado = borrador[l]
    setBorrador((b) => { const c = { ...b }; delete c[l]; return c })
    if (tecleado === undefined) return
    const nuevo = nombreValido(tecleado)
    if (!nuevo || nuevo === l) return
    if (!NOMBRE.test(nuevo) || m.latentes.includes(nuevo) || variables.some((v) => v.nombre === nuevo)) {
      setAviso(`«${nuevo}» no sirve como nombre: ya lo usa otro concepto o una variable de los datos.`); return
    }
    setAviso(nuevo !== tecleado.trim() ? `El nombre quedó como «${nuevo}»: el modelo no admite espacios ni tildes.` : null)
    setEnObra((g) => g.map((x) => (x === l ? nuevo : x)))
    p.onModelo(renombrarLatente(m, l, nuevo))
  }
  const usarPropuesta = () => { p.onModelo(structuredClone(p.propuesta)); setAviso(null) }

  // ---------- paso 2: qué influye en qué
  const alternarCausa = (dependiente: string, predictor: string) => {
    const r = structuredClone(m)
    // al quitar una causa se van también las interacciones en las que participaba
    if (r.regresiones.some(([d, c]) => d === dependiente && c === predictor)) r.regresiones = r.regresiones.filter(([d, c]) => !(d === dependiente && (c === predictor || (c.includes(':') && c.split(':').includes(predictor)))))
    else { r.regresiones.push([dependiente, predictor]); if (!r.latentes.includes(predictor) && !r.observadas.includes(predictor)) r.observadas.push(predictor) }
    p.onModelo(sinHuerfanas(r))
  }
  /** Moderación: el efecto de `a` sobre el dependiente cambia según `b`. Entre conceptos solo lo estima PLS-SEM. */
  const alternarInteraccion = (dependiente: string, a: string, b: string) => {
    const r = structuredClone(m)
    const id = `${a}:${b}`
    if (r.regresiones.some(([d, c]) => d === dependiente && c === id)) r.regresiones = r.regresiones.filter(([d, c]) => !(d === dependiente && c === id))
    else {
      r.regresiones.push([dependiente, id]); if (!r.observadas.includes(id)) r.observadas.push(id)
      if ((m.latentes.includes(a) || m.latentes.includes(b)) && p.estimador !== 'PLS') {
        p.onEstimador('PLS')
        setAviso('La moderación entre conceptos se estima con mínimos cuadrados parciales: el método quedó en PLS-SEM.')
      }
    }
    p.onModelo(sinHuerfanas(r))
  }
  const otras = numericas.filter((v) => !duenio.has(v.nombre) && !m.latentes.includes(v.nombre))

  // ---------- paso 3: revisión
  // una moderación entre conceptos solo la calcula PLS-SEM: se advierte aquí, antes de estimar
  const moderacionEntreConceptos = useMemo(() => m.regresiones.map(([, x]) => x)
    .find((x) => x.includes(':') && x.split(':').some((parte) => m.latentes.includes(parte))), [m])
  const metodoNoSirve = !!moderacionEntreConceptos && p.estimador !== 'PLS'
  const puntos = useMemo(() => {
    const lista = revisar(m, variables, p.diagnostico, p.nCasos)
    if (!metodoNoSirve) return lista
    return [{ nivel: 'error' as Nivel, titulo: 'El método elegido no calcula la moderación entre conceptos',
      detalle: `El modelo tiene una moderación entre conceptos (${moderacionEntreConceptos!.replace(':', ' × ')}) y el método «${ESTIMADORES.find((e) => e.clave === p.estimador)?.nombre ?? p.estimador}» no puede calcularla.`,
      como: 'cambie el método a «Mínimos cuadrados parciales (PLS-SEM)» con el botón de abajo, o en la lista «¿Con qué método se estima?».' }, ...lista]
  }, [m, variables, p.diagnostico, p.nCasos, metodoNoSirve, moderacionEntreConceptos, p.estimador])
  const errores = puntos.filter((x) => x.nivel === 'error').length
  const avisos = puntos.filter((x) => x.nivel === 'aviso').length
  const hs = hipotesis(m), meds = mediaciones(m)
  const paso1Listo = m.latentes.length > 0 && m.latentes.every(completo)
  const simples = m.latentes.filter((l) => !esGeneral(l))
  // en el paso 2 las dimensiones no se ofrecen: se relacionan con los demás a través de su concepto general
  const relacionables = m.latentes.filter((l) => !superiorDe(m, l))
  const dimensiones = m.latentes.filter((l) => superiorDe(m, l))
  const vacio = m.latentes.length === 0

  const irA = (n: 1 | 2 | 3) => { setAviso(null); setPaso(n) }

  return (
    <div className="guia-sem">
      <ol className="guia-pasos">
        {([[1, 'Conceptos', '¿Qué quiere medir?'], [2, 'Relaciones', '¿Qué influye en qué?'], [3, 'Revisar y estimar', '¿Está listo?']] as const).map(([n, t, s]) => (
          <li key={n} className={paso === n ? 'actual' : paso > n ? 'hecho' : ''}>
            <button onClick={() => irA(n)} disabled={n > 1 && !paso1Listo} title={n > 1 && !paso1Listo ? 'Primero complete el paso 1: cada concepto con dos preguntas o más' : ''}>
              <span className="num">{paso > n ? '✓' : n}</span>
              <span><b>{t}</b><br /><span className="tenue">{s}</span></span>
            </button>
          </li>
        ))}
      </ol>

      <div className="guia-cuerpo">
        {paso === 1 && (<>
          <h4>Paso 1 · ¿Qué conceptos quiere medir?</h4>
          <p className="guia-explica">
            Un <b>concepto</b> (o <i>constructo</i>) es una idea que no se observa directamente, como el clima laboral o la satisfacción.
            Se mide con varias <b>preguntas</b> de la encuesta que apuntan a lo mismo. Dele un nombre a cada concepto y marque sus preguntas:
            lo recomendado son <b>tres o más</b> por concepto.
          </p>
          {vacio && p.propuesta.latentes.length > 0 && (
            <div className="guia-propuesta">
              <b>Sus datos ya traen una pista.</b> Por los nombres de las variables encontré {p.propuesta.latentes.length === 1 ? 'un grupo' : `${p.propuesta.latentes.length} grupos`} de preguntas:
              <ul>{p.propuesta.latentes.map((l) => <li key={l}><code>{l}</code>: {itemsDe(p.propuesta, l).join(', ')}</li>)}</ul>
              <button className="primario" onClick={usarPropuesta}>Usar esta propuesta</button>
              <span className="tenue"> Después puede cambiar los nombres y las preguntas.</span>
            </div>
          )}
          {m.latentes.filter(esGeneral).map((l) => {
            const dims = dimensionesDe(m, l)
            return (
              <div key={l} className="guia-tarjeta general">
                <div className="guia-tarjeta-cab">
                  <label>Nombre del concepto general
                    <input value={borrador[l] ?? l} spellCheck={false} aria-label={`Nombre del concepto ${l}`}
                      onChange={(e) => setBorrador((b) => ({ ...b, [l]: e.target.value }))}
                      onFocus={(e) => e.target.select()} onBlur={() => confirmarNombre(l)} onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur() }} />
                  </label>
                  <span className={`guia-cuenta ${dims.length >= 2 ? 'ok' : 'error'}`}>
                    {dims.length} {dims.length === 1 ? 'dimensión' : 'dimensiones'}{dims.length >= 2 ? ' ✓' : ' · faltan'}
                  </span>
                  <button className="enlace" onClick={() => { setEnObra((g) => g.filter((x) => x !== l)); quitarConcepto(l) }} title="Quita el concepto general; sus dimensiones se conservan">Quitar</button>
                </div>
                <div className="tenue">Marque los conceptos que son <b>dimensiones</b> de «{l}» (dos o más). No lleva preguntas propias: se mide a través de las de sus dimensiones.</div>
                <div className="guia-chips">
                  {simples.map((x) => {
                    const de = superiorDe(m, x)
                    const ajena = de !== undefined && de !== l
                    return (
                      <label key={x} className={`chip ${dims.includes(x) ? 'marcada' : ''} ${ajena ? 'bloqueada' : ''}`} title={ajena ? `Ya es una dimensión de «${de}».` : `${x} es una dimensión de ${l}`}>
                        <input type="checkbox" checked={dims.includes(x)} disabled={ajena} onChange={() => alternarDimension(l, x)} />{x}
                      </label>
                    )
                  })}
                </div>
              </div>
            )
          })}
          {simples.map((l) => {
            const items = itemsDe(m, l)
            const estado: Nivel = items.length >= 3 ? 'ok' : items.length === 2 ? 'aviso' : 'error'
            const f = sinTildes(filtro[l] ?? '').trim()
            // las marcadas siempre a la vista y primero; el resto, las que coinciden con la búsqueda
            const visibles = numericas.filter((v) => items.includes(v.nombre) || !f || sinTildes(`${v.nombre} ${v.etiqueta}`).includes(f))
            const libres = visibles.filter((v) => !items.includes(v.nombre) && !duenio.has(v.nombre)).map((v) => v.nombre)
            const nombresVisibles = visibles.filter((v) => items.includes(v.nombre) || !duenio.has(v.nombre)).map((v) => v.nombre)
            return (
              <div key={l} className="guia-tarjeta">
                <div className="guia-tarjeta-cab">
                  <label>Nombre del concepto
                    <input value={borrador[l] ?? l} spellCheck={false} aria-label={`Nombre del concepto ${l}`}
                      onChange={(e) => setBorrador((b) => ({ ...b, [l]: e.target.value }))}
                      onFocus={(e) => e.target.select()} onBlur={() => confirmarNombre(l)} onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur() }} />
                  </label>
                  <span className={`guia-cuenta ${estado}`}>
                    {items.length} {items.length === 1 ? 'pregunta' : 'preguntas'}{estado === 'ok' ? ' ✓' : estado === 'aviso' ? ' · mejor tres' : ' · faltan'}
                  </span>
                  <button className="enlace" onClick={() => quitarConcepto(l)} title="Quita el concepto y sus relaciones">Quitar</button>
                </div>
                <div className="tenue">Marque las preguntas que miden «{l}». Para marcar varias seguidas, haga clic en la primera y <b>Mayús + clic</b> en la última. Pase el cursor sobre una para ver sus opciones de respuesta.</div>
                {numericas.length > 12 && (
                  <input className="guia-buscar" value={filtro[l] ?? ''} placeholder={`Buscar entre las ${numericas.length} variables por nombre o por texto de la pregunta…`}
                    onChange={(e) => setFiltro((x) => ({ ...x, [l]: e.target.value }))} />
                )}
                {bloques.length > 1 && (
                  <div className="guia-bloques">
                    <span className="tenue">Bloques de preguntas:</span>
                    {bloques.map(([pref, cuantas]) => (
                      <button key={pref} className={`guia-bloque ${sinTildes(filtro[l] ?? '') === sinTildes(pref) ? 'activo' : ''}`} title={`Ver solo las ${cuantas} variables que empiezan por ${pref}`}
                        onClick={() => setFiltro((x) => ({ ...x, [l]: sinTildes(x[l] ?? '') === sinTildes(pref) ? '' : pref }))}>{pref} <span className="tenue">{cuantas}</span></button>
                    ))}
                  </div>
                )}
                <div className="guia-acciones">
                  <button disabled={!libres.length || libres.length > 40} onClick={() => marcarVarias(l, libres, true)}
                    title={libres.length > 40 ? 'Hay demasiadas a la vista: busque o elija un bloque para acotar la lista' : ''}>
                    {f ? `Marcar las ${libres.length} que se ven` : `Marcar todas (${libres.length})`}
                  </button>
                  <button disabled={!items.length} onClick={() => marcarVarias(l, items, false)}>Quitar las {items.length} marcadas</button>
                  {libres.length > 40 && <span className="tenue">Busque o elija un bloque para marcar varias de una vez.</span>}
                </div>
                <ul className="guia-items">
                  {visibles.map((v) => {
                    const de = duenio.get(v.nombre)
                    const marcada = items.includes(v.nombre)
                    const ajena = !marcada && de !== undefined
                    const valores = Object.entries(v.etiquetas_valores).filter(([k]) => !v.perdidos.includes(Number(k))).map(([k, t]) => `${k} = ${t}`).join(' · ')
                    return (
                      <li key={v.nombre} className={ajena ? 'ajena' : ''}>
                        <label title={ajena ? `Ya mide «${de}». Lo habitual es que cada pregunta pertenezca a un solo concepto.` : `${MEDIDA[v.medida]}${valores ? `
Respuestas: ${valores}` : ''}`}>
                          <input type="checkbox" checked={marcada} disabled={ajena}
                            onChange={(e) => tocar(l, v.nombre, Boolean((e.nativeEvent as MouseEvent).shiftKey), nombresVisibles, marcada)} />
                          <span className={`icono-medida ${v.medida}`} />
                          <code>{v.nombre}</code>
                          {v.etiqueta && <span className="guia-etiqueta"> {v.etiqueta}</span>}
                          {ajena && <span className="tenue"> (en «{de}»)</span>}
                        </label>
                      </li>
                    )
                  })}
                  {visibles.length === 0 && <li className="tenue" style={{ padding: '4px 8px' }}>Ninguna variable coincide con «{filtro[l]}».</li>}
                </ul>
              </div>
            )
          })}
          {numericas.length === 0 && <div className="error-dialogo">Este conjunto de datos no tiene variables numéricas: un SEM las necesita.</div>}
          <div className="fila-asistente">
            <button onClick={anadirConcepto}>+ Añadir {m.latentes.length ? 'otro' : 'un'} concepto</button>
            {simples.length >= 2 && <button onClick={anadirGeneral} title="Un concepto que resume a otros: por ejemplo, «actitud» agrupa a «clima» y «compromiso». En los libros, constructo de orden superior">+ Añadir un concepto general (agrupa otros conceptos)</button>}
            {!vacio && p.propuesta.latentes.length > 0 && <button className="enlace" onClick={() => { if (confirm('Se reemplazan los conceptos actuales por los detectados en los nombres de las variables. ¿Continuar?')) usarPropuesta() }}>Volver a la propuesta automática</button>}
          </div>
          <div className="guia-leyenda tenue">
            <span className="icono-medida escala" />escala&nbsp;&nbsp;<span className="icono-medida ordinal" />ordinal&nbsp;&nbsp;<span className="icono-medida nominal" />nominal
            &nbsp;·&nbsp; el nivel de medida se cambia en la Vista de variables
          </div>
        </>)}

        {paso === 2 && (<>
          <h4>Paso 2 · ¿Qué influye en qué?</h4>
          <p className="guia-explica">
            Aquí va su <b>teoría</b>: qué concepto explica a cuál. Cada relación que marque es una <b>hipótesis</b> que el modelo pondrá a prueba
            y una flecha en el diagrama de la derecha. Si todavía no tiene hipótesis, déjelo en blanco: el programa comprobará solo la medición.
          </p>
          {relacionables.length < 2 && <div className="guia-nota">Con un solo concepto no hay relaciones que proponer. Puede seguir al paso 3 y comprobar su medición.</div>}
          {dimensiones.length > 0 && <div className="guia-nota">{dimensiones.map((d) => `«${d}»`).join(', ')} no {dimensiones.length > 1 ? 'aparecen' : 'aparece'} aquí: una dimensión se relaciona con los demás a través de su concepto general.</div>}
          {relacionables.length >= 2 && relacionables.map((l) => {
            const causas = causasDe(m, l)
            return (
              <div key={l} className="guia-tarjeta">
                <div className="guia-pregunta">¿Qué influye en <b>«{l}»</b>?</div>
                <div className="guia-chips">
                  {relacionables.filter((x) => x !== l).map((x) => {
                    const marcada = causas.includes(x)
                    const circulo = !marcada && cierraCirculo(m, l, x)
                    return (
                      <label key={x} className={`chip ${marcada ? 'marcada' : ''} ${circulo ? 'bloqueada' : ''}`}
                        title={circulo ? `«${l}» ya influye en «${x}» (directa o indirectamente). Marcar esto cerraría un círculo que este modelo no admite.` : `${x} → ${l}`}>
                        <input type="checkbox" checked={marcada} disabled={circulo} onChange={() => alternarCausa(l, x)} />{x}
                      </label>
                    )
                  })}
                  {causas.length === 0 && <span className="tenue">nada: «{l}» es un punto de partida</span>}
                </div>
                {causas.filter((c) => !c.includes(':')).length >= 2 && (
                  <details open={causas.some((c) => c.includes(':'))}>
                    <summary>¿El efecto de una causa cambia según otra? (moderación)</summary>
                    <div className="guia-chips">
                      {causas.filter((c) => !c.includes(':')).flatMap((a, i, simples) => simples.slice(i + 1).map((b) => {
                        const id = causas.includes(`${b}:${a}`) ? `${b}:${a}` : `${a}:${b}`
                        const [x, mod] = id.split(':')
                        return (
                          <label key={id} className={`chip ${causas.includes(id) ? 'marcada' : ''}`} title={`El efecto de ${x} sobre ${l} es distinto según el nivel de ${mod}`}>
                            <input type="checkbox" checked={causas.includes(id)} onChange={() => alternarInteraccion(l, x, mod)} />{x} × {mod}
                          </label>
                        )
                      }))}
                    </div>
                  </details>
                )}
                {otras.length > 0 && (
                  <details>
                    <summary>Añadir una variable de los datos como causa (edad, antigüedad, salario…)</summary>
                    <div className="guia-chips">
                      {otras.map((v) => (
                        <label key={v.nombre} className={`chip ${causas.includes(v.nombre) ? 'marcada' : ''}`} title={v.etiqueta || v.nombre}>
                          <input type="checkbox" checked={causas.includes(v.nombre)} onChange={() => alternarCausa(l, v.nombre)} />{v.nombre}
                        </label>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )
          })}
          {relacionables.length >= 2 && m.regresiones.length === 0 && (
            <div className="fila-asistente">
              <button onClick={() => p.onModelo(proponerCadena(m))} title="El primero influye en el segundo, el segundo en el tercero…">Proponer una cadena: {relacionables.join(' → ')}</button>
            </div>
          )}
          {hs.length > 0 && (
            <div className="guia-hipotesis">
              <b>Sus hipótesis, en palabras</b>
              <ul>{hs.map((h) => <li key={h}>{h}</li>)}</ul>
              {meds.map(([a, b, c]) => (
                <div key={`${a}${b}${c}`} className="tenue">«{a}» llega a «{c}» a través de «{b}»: es un <b>efecto indirecto</b> (mediación).</div>
              ))}
            </div>
          )}
        </>)}

        {paso === 3 && (<>
          <h4>Paso 3 · Revise antes de estimar</h4>
          <p className="guia-explica">
            El programa revisó su modelo y sus datos. Lo marcado con <span className="guia-signo error">✕</span> impide estimar;
            lo marcado con <span className="guia-signo aviso">!</span> se puede estimar, pero conviene leerlo.
          </p>
          <div className={`guia-veredicto ${errores ? 'error' : avisos ? 'aviso' : 'ok'}`}>
            {errores ? `Hay ${errores} ${errores === 1 ? 'problema' : 'problemas'} que corregir antes de estimar.`
              : avisos ? `Se puede estimar. Hay ${avisos} ${avisos === 1 ? 'punto' : 'puntos'} para tener en cuenta.`
                : 'Todo en orden: el modelo está listo para estimar.'}
          </div>
          <ul className="guia-revision">
            {puntos.map((x) => (
              <li key={x.titulo} className={x.nivel}>
                <span className={`guia-signo ${x.nivel}`}>{SIGNO[x.nivel]}</span>
                <div><b>{x.titulo}</b><div>{x.detalle}</div>{x.como && <div className="guia-como">Qué hacer: {x.como}</div>}</div>
              </li>
            ))}
          </ul>
          <label className="guia-estimador">¿Con qué método se estima?
            <select value={p.estimador} onChange={(e) => p.onEstimador(e.target.value)}>
              {ESTIMADORES.map((e) => <option key={e.clave} value={e.clave}>{e.nombre}</option>)}
            </select>
            <span className="tenue">{ESTIMADORES.find((e) => e.clave === p.estimador)?.cuando}</span>
          </label>
          {metodoNoSirve && (
            <div className="error-dialogo">Este método no calcula la moderación entre conceptos que tiene su modelo.{' '}
              <button className="primario" onClick={() => p.onEstimador('PLS')}>Cambiar el método a PLS-SEM</button>
            </div>
          )}
          {(p.estimador === 'PLS' || p.replicas > 0) && (
            <label className="guia-estimador">¿Cuántos remuestreos (bootstrapping)?
              <select value={p.replicas} onChange={(e) => p.onReplicas(Number(e.target.value))}>
                {(p.estimador === 'PLS' ? REMUESTREOS : REMUESTREOS_CB).map((r) => <option key={r.valor} value={r.valor}>{r.nombre}</option>)}
              </select>
              <span className="tenue">El programa repite la estimación con muestras sacadas de sus propios datos para saber qué tan firmes son los resultados.</span>
            </label>
          )}
          {p.paraGrupos.length > 0 && (
            <label className="guia-estimador">¿Quiere comparar grupos? (opcional)
              <select value={p.grupo} onChange={(e) => p.onGrupo(e.target.value)}>
                <option value="">No, estimar con todos los casos</option>
                {p.paraGrupos.map((v) => <option key={v.nombre} value={v.nombre}>{v.etiqueta ? `${v.nombre} — ${v.etiqueta}` : v.nombre}</option>)}
              </select>
              {p.grupo && <span className="tenue">El programa comprobará si el cuestionario mide lo mismo en cada grupo y, si es así, si las relaciones cambian de un grupo a otro.</span>}
            </label>
          )}
          {p.estimador === 'PLS' && m.regresiones.length > 0 && (
            <label className="guia-estimador guia-casilla">
              <span><input type="checkbox" checked={p.prediccion} onChange={(e) => p.onPrediccion(e.target.checked)} /> Añadir la capacidad de predicción y el mapa de prioridades</span>
              <span className="tenue">Dos preguntas prácticas: ¿el modelo acierta con casos que no usó para estimarse? (PLSpredict) y ¿en qué conviene trabajar primero para mejorar el resultado: qué pesa más y cómo está hoy? (mapa de importancia-rendimiento, IPMA).</span>
            </label>
          )}
          <div className="guia-orden">
            <b>El orden recomendado</b>
            <ol>
              <li><b>Primero la medición.</b> Comprueba que las preguntas miden bien cada concepto (cargas de 0.60 o más), sin las flechas entre conceptos.</li>
              <li><b>Después el modelo completo.</b> Con la medición en orden, se ponen a prueba las hipótesis.</li>
            </ol>
          </div>
          {p.error && !(pideCambiarAPLS(p.error) && (p.estimador === 'PLS' || metodoNoSirve)) && <div className="error-dialogo">{p.error}</div>}
          {p.error && pideCambiarAPLS(p.error) && p.estimador !== 'PLS' && !metodoNoSirve && (
            <button className="primario" onClick={() => p.onEstimador('PLS')}>Cambiar el método a PLS-SEM</button>
          )}
          {p.estimado && !p.ocupado && (
            <div className="guia-veredicto ok">
              Estimado. Los números sobre las flechas del diagrama son los coeficientes estandarizados (con * si son significativos).
              <button className="primario" onClick={p.onVerResultados}>Ver las tablas de resultados</button>
            </div>
          )}
          <div className="fila-asistente guia-estimar">
            <button onClick={() => p.onEstimar(true)} disabled={p.ocupado || errores > 0 || m.regresiones.length === 0}
              title={m.regresiones.length === 0 ? 'El modelo no tiene relaciones: el botón de la derecha ya estima solo la medición' : 'Análisis factorial confirmatorio: solo las cargas'}>
              1.º Estimar solo la medición
            </button>
            <button className="primario" onClick={() => p.onEstimar(false)} disabled={p.ocupado || errores > 0}>
              {p.ocupado ? 'Estimando…' : m.regresiones.length ? '2.º Estimar el modelo completo' : 'Estimar la medición'}
            </button>
          </div>
        </>)}
        {aviso && <div className="guia-nota">{aviso}</div>}
      </div>

      <div className="guia-pie">
        <button className="enlace" onClick={p.onAvanzado} title="El lienzo para dibujar y la sintaxis para escribir, como antes">Modo avanzado: dibujar o escribir el modelo</button>
        <span className="espacio" />
        {!vacio && paso === 1 && <button className="enlace" onClick={() => { if (confirm('¿Empezar de cero? Se borran los conceptos y las relaciones.')) p.onModelo(modeloVacio()) }}>Empezar de cero</button>}
        {paso > 1 && <button onClick={() => irA((paso - 1) as 1 | 2)}>← Atrás</button>}
        {paso < 3 && (
          <button className="primario" onClick={() => irA((paso + 1) as 2 | 3)} disabled={!paso1Listo}
            title={paso1Listo ? '' : 'Cada concepto necesita al menos dos preguntas marcadas'}>
            Siguiente →
          </button>
        )}
      </div>
    </div>
  )
}
