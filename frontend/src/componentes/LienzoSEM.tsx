import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Background, ConnectionMode, Controls, ReactFlow, applyNodeChanges,
  type Connection, type Edge, type Node, type NodeChange, type ReactFlowInstance,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { exportarPNG, exportarSVG } from '../exportar'
import { disponer, type Posiciones } from '../sem/disposicion'
import { aristasDeModelo, etiquetasDeGrafo, modeloDeGrafo, nodosDeModelo } from '../sem/grafo'
import { analizar, compatibles, generar, modeloVacio, nombreLatenteLibre, proponerCadena, proponerMedicion, soloMedicion, iguales, type ModeloSEM } from '../sem/sintaxis'
import type { BloqueGrafo, Variable } from '../tipos'
import { api } from '../api'
import { lecturaDeLaSintaxis, type Diagnostico } from '../sem/revision'
import AsistenteSEM, { ESTIMADORES, REMUESTREOS, REMUESTREOS_CB, pideCambiarAPLS } from './AsistenteSEM'
import { TIPOS_NODO } from './NodosSEM'
import { TIPOS_ARISTA } from './AristasSEM'
import { alternarPantallaCompleta, puedePantallaCompleta, usePantallaCompleta } from '../pantallaCompleta'

/** Al añadir o quitar una dimensión de un constructo de orden superior cambian las columnas del diagrama: se acomoda de
 *  nuevo entero, porque conservar los sitios anteriores dejaba el constructo general encima de otro. */
const dimensiones = (m: ModeloSEM) => m.cargas.filter(([, i]) => m.latentes.includes(i)).map((p) => p.join('>')).sort().join()
const acomodar = (m: ModeloSEM, previo: ModeloSEM, pos: Posiciones) => disponer(m, dimensiones(m) === dimensiones(previo) ? pos : {})

type Herramienta = 'mover' | 'flecha' | 'covarianza' | 'dimension'
const NOMBRE = /^[A-Za-z_][A-Za-z0-9_.]*$/

interface Props {
  datasetId: string
  nCasos: number
  variables: Variable[]
  sintaxis: string
  posiciones: Posiciones
  /** Método con que se abre el lienzo (un ejemplo resuelto de PLS-SEM lo trae); por defecto, máxima verosimilitud. */
  estimadorInicial?: string
  /** Variable de grupo con que se abre «Comparar grupos» (un ejemplo resuelto de comparación de grupos la trae). */
  grupoInicial?: string
  estimaciones: BloqueGrafo | null
  onCambio: (sintaxis: string, posiciones: Posiciones) => void
  onEjecutar: (parametros: Record<string, unknown>) => Promise<void>
  onCerrar: () => void
}

/**
 * Lienzo del modelo SEM. El modelo (ModeloSEM) es la única fuente de verdad: el lienzo y la
 * sintaxis se derivan de él, y cualquiera de los dos lo modifica.
 */
export default function LienzoSEM({ datasetId, nCasos, variables, sintaxis, posiciones, estimadorInicial, grupoInicial, estimaciones, onCambio, onEjecutar, onCerrar }: Props) {
  const [modelo, setModelo] = useState<ModeloSEM>(() => analizar(sintaxis).modelo)
  const [pos, setPos] = useState<Posiciones>(() => disponer(analizar(sintaxis).modelo, posiciones))
  const [texto, setTexto] = useState(sintaxis)
  const [erroresSintaxis, setErroresSintaxis] = useState<string[]>([])
  const [herramienta, setHerramienta] = useState<Herramienta>('flecha')
  // Quien llega con el lienzo vacío empieza por el asistente paso a paso; quien llega con un
  // modelo ya escrito (el ejemplo, el enlace del tutor) lo ve como siempre, listo para estimar.
  const [modo, setModo] = useState<'guiado' | 'avanzado'>(() => (sintaxis.trim() ? 'avanzado' : 'guiado'))
  const [diagnostico, setDiagnostico] = useState<Diagnostico | null>(null)
  useEffect(() => {
    let vivo = true
    api.diagnostico(datasetId).then((d) => { if (vivo) setDiagnostico(d) }).catch(() => { /* la revisión sigue sin él */ })
    return () => { vivo = false }
  }, [datasetId])
  const [estimador, setEstimador] = useState(estimadorInicial || 'ML')
  // PLS-SEM necesita el remuestreo para dar pruebas; en los demás métodos es un añadido para los efectos indirectos
  const [replicasPLS, setReplicasPLS] = useState(1000)
  const [replicasCB, setReplicasCB] = useState(0)
  const esPLS = estimador === 'PLS'
  // comparar grupos: una variable de pocas categorías (sexo, área…) que no esté en el modelo
  const [grupo, setGrupo] = useState(grupoInicial || '')
  // solo en PLS-SEM: capacidad de predicción (PLSpredict) y mapa de importancia-rendimiento (IPMA)
  const [prediccion, setPrediccion] = useState(false)
  const replicas = esPLS ? replicasPLS : replicasCB
  const setReplicas = esPLS ? setReplicasPLS : setReplicasCB
  const [estandarizado, setEstandarizado] = useState(true)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [nodos, setNodos] = useState<Node[]>([])
  const ref = useRef<HTMLDivElement>(null)
  const temporizador = useRef<number | null>(null)
  const flujo = useRef<ReactFlowInstance | null>(null)
  const enPantallaCompleta = usePantallaCompleta()

  // las estimaciones solo se muestran si corresponden al modelo que está en el lienzo
  const etiquetas = useMemo(() => (estimaciones && compatibles(modeloDeGrafo(estimaciones), modelo)) ? etiquetasDeGrafo(estimaciones) : undefined,
    [estimaciones, modelo])

  useEffect(() => { setNodos(nodosDeModelo(modelo, pos)) }, [modelo, pos])
  const aristas = useMemo<Edge[]>(() => aristasDeModelo(modelo, pos, etiquetas), [modelo, pos, etiquetas])
  useEffect(() => { onCambio(texto, pos) }, [texto, pos, onCambio])

  const modeloVigente = useRef(modelo)      // el modelo que hay en el lienzo, para los manejadores que no se recrean
  modeloVigente.current = modelo
  /** Cambios que nacen en el lienzo: se reescribe la sintaxis. */
  const cambiarModelo = useCallback((m: ModeloSEM, nuevasPos?: Posiciones) => {
    setModelo(m)
    setPos((p) => acomodar(m, modeloVigente.current, nuevasPos ?? p))
    setTexto(generar(m))
    setErroresSintaxis([])
  }, [])

  /** Cambios que nacen en la sintaxis: se reconstruye el lienzo sin tocar el texto. */
  const onTexto = (s: string) => {
    setTexto(s)
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => {
      const { modelo: m, errores } = analizar(s)
      setErroresSintaxis(errores)
      if (!iguales(m, modelo)) { setModelo(m); setPos((p) => acomodar(m, modeloVigente.current, p)) }
    }, 350)
  }

  const onNodesChange = useCallback((cambios: NodeChange[]) => {
    setNodos((ns) => applyNodeChanges(cambios, ns))
    const movidos = cambios.filter((c) => c.type === 'position' && !c.dragging && c.position)
    if (movidos.length) setPos((p) => {
      const q = { ...p }
      for (const c of movidos) if (c.type === 'position' && c.position) q[c.id] = c.position
      return q
    })
  }, [])

  const onConnect = useCallback((c: Connection) => {
    if (!c.source || !c.target || c.source === c.target) return
    const m = structuredClone(modelo)
    const esLat = (x: string) => m.latentes.includes(x)
    const existe = (lista: [string, string][], par: [string, string]) => lista.some(([a, b]) => a === par[0] && b === par[1])
    if (herramienta === 'covarianza') {
      if (!existe(m.covarianzas, [c.source, c.target]) && !existe(m.covarianzas, [c.target, c.source])) m.covarianzas.push([c.source, c.target])
    } else if (herramienta === 'dimension' && !(esLat(c.source) && esLat(c.target))) {
      setError('Una dimensión se dibuja entre dos constructos: arrastre desde el constructo general hasta el que lo compone.'); return
    } else if (esLat(c.source) && (!esLat(c.target) || herramienta === 'dimension')) {
      if (!existe(m.cargas, [c.source, c.target]) && !existe(m.cargas, [c.target, c.source])) m.cargas.push([c.source, c.target])
    } else if (!existe(m.regresiones, [c.target, c.source])) {
      m.regresiones.push([c.target, c.source])
    }
    cambiarModelo(m)
  }, [modelo, herramienta, cambiarModelo])

  const onNodesDelete = useCallback((borrados: Node[]) => {
    const ids = new Set(borrados.map((n) => n.id))
    // una interacción (x:m) no sobrevive a ninguna de sus dos variables
    for (const o of modelo.observadas) if (o.includes(':') && o.split(':').some((x) => ids.has(x))) ids.add(o)
    const m = structuredClone(modelo)
    m.latentes = m.latentes.filter((l) => !ids.has(l))
    m.observadas = m.observadas.filter((o) => !ids.has(o))
    const sin = (p: [string, string]) => !ids.has(p[0]) && !ids.has(p[1])
    m.cargas = m.cargas.filter(sin); m.regresiones = m.regresiones.filter(sin); m.covarianzas = m.covarianzas.filter(sin)
    cambiarModelo(m)
  }, [modelo, cambiarModelo])

  const onEdgesDelete = useCallback((borradas: Edge[]) => {
    const ids = new Set(borradas.map((e) => e.id))
    const m = structuredClone(modelo)
    m.cargas = m.cargas.filter(([a, b]) => !ids.has(`c:${a}>${b}`))
    m.regresiones = m.regresiones.filter(([d, p]) => !ids.has(`r:${d}<${p}`))
    m.covarianzas = m.covarianzas.filter(([a, b]) => !ids.has(`v:${[a, b].sort().join('~')}`))
    cambiarModelo(m)
  }, [modelo, cambiarModelo])

  const anadirLatente = () => {
    const m = structuredClone(modelo)
    const nombre = nombreLatenteLibre(m)
    m.latentes.push(nombre)
    cambiarModelo(m, { ...pos, [nombre]: { x: 40 + (m.latentes.length - 1) * 200, y: 160 } })
  }

  const anadirObservada = (nombre: string) => {
    if (modelo.observadas.includes(nombre) || modelo.latentes.includes(nombre)) return
    const m = structuredClone(modelo)
    m.observadas.push(nombre)
    cambiarModelo(m, { ...pos, [nombre]: { x: 40 + (m.observadas.length - 1) * 110, y: 20 } })
  }

  const renombrar = (id: string) => {
    if (!modelo.latentes.includes(id)) return
    const nuevo = window.prompt('Nombre del constructo', id)?.trim()
    if (!nuevo || nuevo === id) return
    if (!NOMBRE.test(nuevo) || modelo.latentes.includes(nuevo) || modelo.observadas.includes(nuevo)) { setError(`Nombre no válido o repetido: ${nuevo}`); return }
    const m = structuredClone(modelo)
    const r = (x: string) => (x === id ? nuevo : x)
    m.latentes = m.latentes.map(r)
    if (m.formativos) m.formativos = m.formativos.map(r)
    m.cargas = m.cargas.map(([a, b]) => [r(a), r(b)]); m.regresiones = m.regresiones.map(([a, b]) => [r(a), r(b)]); m.covarianzas = m.covarianzas.map(([a, b]) => [r(a), r(b)])
    const p = { ...pos }; p[nuevo] = p[id]; delete p[id]
    cambiarModelo(m, p)
  }

  const limpiar = () => { if (modelo.latentes.length + modelo.observadas.length === 0 || confirm('¿Vaciar el modelo?')) cambiarModelo(modeloVacio(), {}) }
  const reordenar = () => setPos(disponer(modelo))

  const paraGrupos = variables.filter((v) => v.medida !== 'escala' && !modelo.observadas.includes(v.nombre) && !modelo.latentes.includes(v.nombre))
  const grupoValido = paraGrupos.some((v) => v.nombre === grupo) ? grupo : ''

  const ejecutar = async (sintaxisAEstimar = texto) => {
    setOcupado(true); setError(null)
    try { await onEjecutar({ sintaxis: sintaxisAEstimar, estimador, estandarizado, replicas, ...(grupoValido ? { grupo: grupoValido } : {}), ...(esPLS && prediccion ? { prediccion: true } : {}) }) }
    catch (e) { setError((e as Error).message) }
    finally { setOcupado(false) }
  }

  // --- el asistente: la vía fácil para quien nunca ha escrito un modelo
  const numericas = variables.filter((v) => v.tipo === 'numerica').map((v) => v.nombre)
  const medicionPropuesta = useMemo(() => proponerMedicion(numericas), [variables]) // eslint-disable-line react-hooks/exhaustive-deps
  const hayModelo = modelo.latentes.length + modelo.observadas.length > 0
  /** Paso 1: el modelo de medición sale de los nombres de las variables (fu1, fu2, fu3 → FU). */
  const proponerPaso1 = () => {
    if (hayModelo && !confirm('Se reemplaza el modelo actual por la medición propuesta. ¿Continuar?')) return
    cambiarModelo(medicionPropuesta, {})
  }
  /** Paso 2: una cadena entre los constructos, en el orden en que aparecen. */
  const proponerPaso2 = () => cambiarModelo(proponerCadena(modelo), {})  // trazado nuevo: en capas, no apilados
  /** Estimar solo la medición (CFA) antes de creer en las flechas estructurales. */
  const estimarCFA = () => ejecutar(generar(soloMedicion(modelo)))
  const tieneRegresiones = modelo.regresiones.length > 0

  const lectura = useMemo(() => lecturaDeLaSintaxis(modelo), [modelo])
  // En el asistente el estudiante no toca el lienzo: el diagrama se reencuadra solo cada vez
  // que el modelo crece, para que siempre se vea entero.
  const forma = `${modo}|${modelo.latentes.length}|${modelo.observadas.length}|${modelo.regresiones.length}`
  useEffect(() => {
    if (modo !== 'guiado') return
    const t = window.setTimeout(() => flujo.current?.fitView({ padding: 0.12, duration: 250 }), 120)
    return () => window.clearTimeout(t)
  }, [forma, modo])
  const aGuiado = () => {
    // lo que se esté tecleando en la sintaxis entra al modelo antes de cambiar de vista
    if (temporizador.current) { window.clearTimeout(temporizador.current); temporizador.current = null }
    const { modelo: mm } = analizar(texto)
    if (texto.trim() && !iguales(mm, modelo)) { setModelo(mm); setPos((q) => acomodar(mm, modeloVigente.current, q)) }
    setModo('guiado')
  }
  const lienzo = () => ref.current?.querySelector('.react-flow') as HTMLElement
  const enModelo = new Set([...modelo.observadas, ...modelo.latentes])

  return (
    // El fondo NO cierra el lienzo. Es translúcido y deja ver la cabecera de la
    // app; Jorge quiso pulsar «Pantalla completa» allí, el clic cayó en el fondo
    // y el modelo del libro desapareció. Se cierra con «Cerrar» o con la ×.
    <div className="modal-fondo">
      <div className="modal lienzo-sem">
        <div className="lienzo-cabecera">
          <h3>Modelo de ecuaciones estructurales</h3>
          <div className="conmutador-modo" role="tablist">
            <button className={modo === 'guiado' ? 'activa' : ''} onClick={aGuiado} title="Tres preguntas en castellano; el modelo se arma solo">Asistente paso a paso</button>
            <button className={modo === 'avanzado' ? 'activa' : ''} onClick={() => setModo('avanzado')} title="Dibujar en el lienzo o escribir la sintaxis">Modo avanzado</button>
          </div>
          <div className="herramientas">
            {modo === 'avanzado' && <>
            <button className={herramienta === 'mover' ? 'activa' : ''} onClick={() => setHerramienta('mover')} title="Solo mover nodos">Mover</button>
            <button className={herramienta === 'flecha' ? 'activa' : ''} onClick={() => setHerramienta('flecha')} title="Arrastre de un nodo a otro: latente→indicador crea una carga; en otro caso una regresión">→ Carga / regresión</button>
            <button className={herramienta === 'covarianza' ? 'activa' : ''} onClick={() => setHerramienta('covarianza')} title="Arrastre de un nodo a otro">↔ Covarianza</button>
            <button className={herramienta === 'dimension' ? 'activa' : ''} onClick={() => setHerramienta('dimension')} title="Constructo de orden superior: arrastre desde el constructo general hasta cada constructo que lo compone">◇ Dimensión</button>
            <span className="sep" />
            <button onClick={anadirLatente}>+ Constructo latente</button>
            </>}
            <button onClick={reordenar} title="Vuelve a acomodar el diagrama">Reordenar</button>
            {modo === 'avanzado' && <button onClick={limpiar}>Vaciar</button>}
            <span className="sep" />
            <button onClick={() => exportarPNG(lienzo(), 'modelo_sem.png')}>PNG</button>
            <button onClick={() => exportarSVG(lienzo(), 'modelo_sem.svg')}>SVG</button>
          </div>
          {puedePantallaCompleta && (
            <button className="pantalla-completa" onClick={alternarPantallaCompleta}
              title={enPantallaCompleta ? 'Volver al tamaño normal (Esc)' : 'El lienzo a pantalla completa; Esc para volver'}>
              {enPantallaCompleta ? '⤡ Salir' : '⛶ Pantalla completa'}
            </button>
          )}
          <button className="cerrar" onClick={onCerrar} title="Cerrar">×</button>
        </div>
        <div className={`lienzo-cuerpo ${modo}`}>
          {modo === 'guiado' && (
            <AsistenteSEM variables={variables} modelo={modelo} propuesta={medicionPropuesta} diagnostico={diagnostico} nCasos={nCasos}
              estimador={estimador} onEstimador={setEstimador} replicas={replicas} onReplicas={setReplicas}
              grupo={grupoValido} onGrupo={setGrupo} paraGrupos={paraGrupos} prediccion={prediccion} onPrediccion={setPrediccion} onModelo={(mm) => cambiarModelo(mm, {})}
              onEstimar={(solo) => ejecutar(generar(solo ? soloMedicion(modelo) : modelo))}
              ocupado={ocupado} estimado={!!etiquetas} error={error} onVerResultados={onCerrar} onAvanzado={() => setModo('avanzado')} />
          )}
          {modo === 'avanzado' && <div className="lista-disponibles">
            <div className="titulo-lista">Variables observadas (clic para añadir)</div>
            <ul>
              {variables.filter((v) => v.tipo === 'numerica').map((v) => (
                <li key={v.nombre} className={enModelo.has(v.nombre) ? 'usada' : ''} title={v.etiqueta} onClick={() => anadirObservada(v.nombre)}>
                  <span className={`icono-medida ${v.medida}`} />{v.nombre}
                </li>
              ))}
            </ul>
            <div className="tenue">
              <span className="icono-medida escala" />escala <span className="icono-medida ordinal" />ordinal <span className="icono-medida nominal" />nominal · tachada = ya está en el modelo.
              Supr borra el nodo o la flecha seleccionada. Doble clic en un constructo para renombrarlo.
            </div>
          </div>}
          <div className="columna-lienzo">
          <div className="lienzo" ref={ref}>
            <ReactFlow
              nodes={nodos} edges={aristas} nodeTypes={TIPOS_NODO} edgeTypes={TIPOS_ARISTA}
              onNodesChange={onNodesChange} onConnect={onConnect}
              onNodesDelete={onNodesDelete} onEdgesDelete={onEdgesDelete}
              onNodeDoubleClick={(_, n) => renombrar(n.id)}
              onInit={(i) => { flujo.current = i }}
              connectionMode={ConnectionMode.Loose}
              nodesConnectable={herramienta !== 'mover'}
              deleteKeyCode={['Delete', 'Backspace']}
              fitView minZoom={0.3} proOptions={{ hideAttribution: true }}>
              <Background gap={16} color="#e4e7eb" />
              <Controls showInteractive={false} />
            </ReactFlow>
            {modo === 'guiado' && nodos.length === 0 && <div className="lienzo-vacio">Aquí aparecerá el diagrama de su modelo a medida que conteste las preguntas de la izquierda.</div>}
          </div>
          {modo === 'guiado' && (
            <div className="lectura-sintaxis">
              <div className="titulo-lista">Así queda escrito su modelo <span className="tenue">(óvalo = concepto · rectángulo = pregunta · flecha = «influye en»)</span></div>
              {lectura.length === 0 ? <div className="tenue">Todavía no hay nada escrito.</div> : (
                <table><tbody>{lectura.map((x) => <tr key={x.linea}><td><code>{x.linea}</code></td><td>{x.lectura}</td></tr>)}</tbody></table>
              )}
              {lectura.length > 0 && <div className="tenue"><code>=~</code> «se mide con» · <code>~</code> «depende de» · <code>~~</code> «covaría con». Es la sintaxis que usan lavaan y otros programas.</div>}
            </div>
          )}
          </div>
          {modo === 'avanzado' && <div className="panel-sintaxis">
            <div className="asistente-sem">
              <div className="titulo-lista">¿Por dónde empiezo? Un SEM en tres pasos · <button className="enlace" onClick={aGuiado}>abrir el asistente paso a paso</button></div>
              <ol>
                <li><b>Medición.</b> Cada constructo se mide con sus ítems. Si las variables se llaman <code>fu1, fu2, fu3</code>, el asistente las agrupa solo.</li>
                <li><b>Estructura.</b> Qué constructo explica a cuál: las flechas de la teoría.</li>
                <li><b>Estimar.</b> Primero solo la medición; si sus cargas y su ajuste son buenos, el modelo completo.</li>
              </ol>
              <div className="fila-asistente">
                <button onClick={proponerPaso1} disabled={medicionPropuesta.latentes.length === 0}
                  title={medicionPropuesta.latentes.length ? `Constructos detectados: ${medicionPropuesta.latentes.join(', ')}` : 'No hay grupos de ítems numerados (como fu1, fu2, fu3) entre las variables'}>
                  1 · Proponer la medición
                </button>
                <button onClick={proponerPaso2} disabled={modelo.latentes.length < 2}
                  title="Encadena los constructos en el orden en que aparecen: el primero explica al segundo, el segundo al tercero…">
                  2 · Proponer la estructura
                </button>
              </div>
              <details>
                <summary>¿Cómo se escribe un modelo?</summary>
                <table className="tabla-operadores">
                  <tbody>
                    <tr><td><code>=~</code></td><td>«se mide con»: <code>FU =~ fu1 + fu2 + fu3</code></td></tr>
                    <tr><td><code>=~</code></td><td>entre constructos, «agrupa a» (orden superior): <code>G =~ FU + UP</code></td></tr>
                    <tr><td><code>~</code></td><td>«es explicado por»: <code>IA ~ UP + FU</code></td></tr>
                    <tr><td><code>~~</code></td><td>«covaría con»: <code>fu1 ~~ fu2</code></td></tr>
                    <tr><td><code>:</code></td><td>«depende de» (moderación): <code>IA ~ FU + UP + FU:UP</code>. Entre constructos, solo con PLS-SEM</td></tr>
                    <tr><td><code>&lt;~</code></td><td>«se forma con» (constructo formativo, solo con PLS-SEM): <code>FU &lt;~ fu1 + fu2 + fu3</code></td></tr>
                  </tbody>
                </table>
                <div className="tenue">Los constructos van a la izquierda de <code>=~</code>; la primera carga de cada uno se fija en 1 para identificar el modelo. Lee el ajuste con CFI y TLI ≥ 0.90 y RMSEA y SRMR ≤ 0.08.</div>
              </details>
            </div>
            <div className="titulo-lista">Sintaxis (editable; el lienzo se actualiza al escribir)</div>
            <textarea value={texto} spellCheck={false} onChange={(e) => onTexto(e.target.value)}
              placeholder={'latente =~ item1 + item2 + item3\ndependiente ~ predictor\na ~~ b'} />
            {erroresSintaxis.map((e, i) => <div key={i} className="error-dialogo">{e}</div>)}
            <label>Estimador
              <select value={estimador} onChange={(e) => setEstimador(e.target.value)}>
                {ESTIMADORES.map((e) => <option key={e.clave} value={e.clave}>{e.nombre}</option>)}
              </select>
              <span className="tenue">{ESTIMADORES.find((e) => e.clave === estimador)?.cuando}</span>
            </label>
            <label>Remuestreos (bootstrapping)
              <select value={replicas} onChange={(e) => setReplicas(Number(e.target.value))}>
                {(esPLS ? REMUESTREOS : REMUESTREOS_CB).map((r) => <option key={r.valor} value={r.valor}>{r.nombre}</option>)}
              </select>
              {!esPLS && <span className="tenue">Con remuestreo, los efectos indirectos (mediación) salen con su intervalo de confianza. Tarda más: el modelo se estima muchas veces.</span>}
            </label>
            {paraGrupos.length > 0 && (
              <label>Comparar grupos (opcional)
                <select value={grupoValido} onChange={(e) => setGrupo(e.target.value)}>
                  <option value="">No comparar</option>
                  {paraGrupos.map((v) => <option key={v.nombre} value={v.nombre}>{v.etiqueta ? `${v.nombre} — ${v.etiqueta}` : v.nombre}</option>)}
                </select>
                {grupoValido && <span className="tenue">Se comprueba primero si el cuestionario mide lo mismo en cada grupo (invarianza de medida) y después se comparan las relaciones.{esPLS && replicas === 0 ? ' Sin remuestreos no habrá pruebas.' : ''}</span>}
              </label>
            )}
            {esPLS && <label className="check" title="PLSpredict: qué tan bien predice el modelo casos que no usó para estimarse. IPMA: qué constructos pesan más en el resultado y cómo están hoy, de 0 a 100">
              <input type="checkbox" checked={prediccion} onChange={(e) => setPrediccion(e.target.checked)} /> Capacidad de predicción y mapa de prioridades (PLSpredict e IPMA)</label>}
            <label className="check"><input type="checkbox" checked={estandarizado} onChange={(e) => setEstandarizado(e.target.checked)} /> Coeficientes estandarizados en el diagrama</label>
            {etiquetas && <div className="tenue">El lienzo muestra las estimaciones del último ajuste de este modelo.</div>}
            {error && <div className="error-dialogo">{error}</div>}
            {error && pideCambiarAPLS(error) && !esPLS && (
              <button className="primario" onClick={() => { setEstimador('PLS'); setError(null) }}>Cambiar el método a PLS-SEM</button>
            )}
            <div className="fila-botones">
              <button onClick={onCerrar}>Cerrar</button>
              {tieneRegresiones && (
                <button onClick={estimarCFA} disabled={ocupado} title="Estima solo las cargas (análisis factorial confirmatorio), sin las flechas estructurales">
                  Estimar solo la medición
                </button>
              )}
              <button className="primario" onClick={() => ejecutar()} disabled={ocupado || !texto.trim()}>{ocupado ? 'Estimando…' : tieneRegresiones ? 'Estimar el modelo completo' : 'Estimar'}</button>
            </div>
          </div>}
        </div>
      </div>
    </div>
  )
}
