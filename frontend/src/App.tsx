import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ofrecido, type Edicion } from './api'
import { alternarPantallaCompleta, puedePantallaCompleta, usePantallaCompleta } from './pantallaCompleta'
import { PROCEDIMIENTOS } from './procedimientos'
import MenuAnalizar from './componentes/MenuAnalizar'

/** Bayes y Montecarlo no necesitan una base abierta. El SEM no está en la lista de cuadros: por eso la búsqueda no debe fallar. */
const esCalculadora = (clave: string) => Boolean(PROCEDIMIENTOS.find((p) => p.clave === clave)?.sinDatos)
const esTransformacion = (clave: string) => Boolean(PROCEDIMIENTOS.find((p) => p.clave === clave)?.transforma)
import type { ResumenDataset, Salida, Variable } from './tipos'
import DialogoAnalisis from './componentes/DialogoAnalisis'
import LienzoSEM from './componentes/LienzoSEM'
import ModalCita from './componentes/ModalCita'
import ModalDonacion from './componentes/ModalDonacion'
import ModalRegistro, { yaRegistrado } from './componentes/ModalRegistro'
import ModalResueltos from './componentes/ModalResueltos'
import VisorGuia from './componentes/VisorGuia'
import type { EjemploResuelto } from './api'
import type { Posiciones } from './sem/disposicion'
import { analizar } from './sem/sintaxis'
import type { BloqueGrafo } from './tipos'
import Resultados from './componentes/Resultados'
import VistaDatos from './componentes/VistaDatos'
import VistaVariables from './componentes/VistaVariables'
import './estilos.css'

/** Visita desde la demostración del Tutor de Estadística. Se lee al cargar, antes de que la app limpie la dirección. */
const VISITA_DEMO = new URLSearchParams(window.location.search).has('demo')

let contadorSalidas = 0

export default function App() {
  const [datasets, setDatasets] = useState<ResumenDataset[]>([])
  const [activo, setActivo] = useState<ResumenDataset | null>(null)
  const [variables, setVariables] = useState<Variable[]>([])
  const [peso, setPeso] = useState<string | null>(null)       // variable de ponderación de la base abierta
  const [version, setVersion] = useState(0)
  const [pestana, setPestana] = useState<'datos' | 'variables'>('datos')
  const [conEtiquetas, setConEtiquetas] = useState(false)
  const [salidas, setSalidas] = useState<Salida[]>([])
  const [dialogo, setDialogo] = useState<string | null>(null)
  // valores con que un ejemplo resuelto abre su cuadro; solo valen para ese cuadro
  const [iniciales, setIniciales] = useState<{ clave: string; valores: Record<string, unknown> } | null>(null)
  const [lienzoSEM, setLienzoSEM] = useState(false)
  const [verCita, setVerCita] = useState(false)
  const [verResueltos, setVerResueltos] = useState(false)
  const [guia, setGuia] = useState<{ titulo: string | null } | null>(null)    // guía de ejemplos abierta (y ejemplo al que salta)
  const [modeloSEM, setModeloSEM] = useState<{ sintaxis: string; posiciones: Posiciones; estimador?: string; grupo?: string }>({ sintaxis: '', posiciones: {} })
  const [ultimoGrafo, setUltimoGrafo] = useState<BloqueGrafo | null>(null)
  const onCambioSEM = useCallback((sintaxis: string, posiciones: Posiciones) => setModeloSEM((m) => ({ ...m, sintaxis, posiciones })), [])
  const [menuAbierto, setMenuAbierto] = useState<string | null>(null)
  const [mensaje, setMensaje] = useState<{ texto: string; tipo: 'error' | 'info' } | null>(null)
  const [filaActiva, setFilaActiva] = useState<number | null>(null)
  const [anchoResultados, setAnchoResultados] = useState(46)
  // edición libre o institucional: registro, procedimientos ofrecidos y donación
  const [edicion, setEdicion] = useState<Edicion | null>(null)
  // Quien llega desde la demostración del Tutor de Estadística (`?demo` en la dirección) entra sin registrarse:
  // decisión de Jorge del 8-dic-2026. No se guarda nada: en una visita normal el registro se sigue pidiendo.
  const [registrado, setRegistrado] = useState(() => yaRegistrado() || VISITA_DEMO)
  const [verDonacion, setVerDonacion] = useState(false)
  const [avisoDonacion, setAvisoDonacion] = useState(false)
  useEffect(() => { api.edicion().then(setEdicion).catch(() => setEdicion(null)) }, [])
  const inputArchivo = useRef<HTMLInputElement>(null)
  const arrastrando = useRef(false)

  const avisar = useCallback((texto: string, tipo: 'error' | 'info' = 'error') => {
    setMensaje({ texto, tipo })
    window.setTimeout(() => setMensaje((m) => (m?.texto === texto ? null : m)), 6000)
  }, [])

  const cargarLista = useCallback(async () => {
    try { setDatasets(await api.listarDatasets()) } catch (e) { avisar((e as Error).message) }
  }, [avisar])

  const baseAbierta = useRef<string | null>(null)
  const abrirDataset = useCallback(async (id: string) => {
    try {
      const d = await api.detalle(id)
      if (baseAbierta.current !== id) {
        // Al cambiar de base, el lienzo no arrastra lo de la anterior: las estimaciones se quitan siempre, y el modelo
        // solo se conserva si todas sus variables existen en la base nueva (el mismo cuestionario en otra muestra).
        const nombres = new Set(d.variables.map((v) => v.nombre))
        setUltimoGrafo(null)
        setModeloSEM((m) => {
          if (!m.sintaxis.trim()) return m
          const sirve = analizar(m.sintaxis).modelo.observadas.every((o) => o.split(':').every((x) => nombres.has(x) || analizar(m.sintaxis).modelo.latentes.includes(x)))
          return sirve ? { sintaxis: m.sintaxis, posiciones: m.posiciones, estimador: m.estimador } : { sintaxis: '', posiciones: {} }
        })
        baseAbierta.current = id
      }
      setActivo(d.resumen); setVariables(d.variables); setPeso(d.peso ?? null); setVersion((v) => v + 1)
    } catch (e) { avisar((e as Error).message) }
  }, [avisar])

  useEffect(() => { cargarLista() }, [cargarLista])

  /** Deja el modelo en el lienzo y lo abre: es lo que hace fácil «ver un SEM». */
  const sembrarSEM = useCallback((sintaxis: string, estimador?: string, grupo?: string) => {
    setModeloSEM({ sintaxis, posiciones: {}, estimador, grupo })
    setUltimoGrafo(null)
    setLienzoSEM(true)
  }, [])

  /** Abre un conjunto de ejemplo y, si se pide, su modelo SEM sugerido en el lienzo. */
  const abrirEjemplo = useCallback(async (clave: string, conModelo: boolean) => {
    try {
      const r = await api.abrirEjemplo(clave)
      await cargarLista(); await abrirDataset(r.id)
      avisar(`Abierto ${r.nombre}: ${r.n_filas} casos, ${r.n_variables} variables`, 'info')
      if (conModelo) {
        const e = (await api.listarEjemplos()).find((x) => x.clave === clave)
        if (e?.modelo) sembrarSEM(e.modelo)
      }
    } catch (e) { avisar((e as Error).message) }
  }, [cargarLista, abrirDataset, avisar, sembrarSEM])

  /** Ejemplo resuelto: abre su base y, si lo trae, el cuadro del análisis o el modelo SEM en el lienzo. */
  const abrirResuelto = useCallback(async (e: EjemploResuelto) => {
    const valores = e.parametros && Object.keys(e.parametros).length ? e.parametros : null
    if (!e.tiene_datos) {          // calculadora (Bayes, Montecarlo): se abre con los datos del caso
      if (e.procedimiento && esCalculadora(e.procedimiento) && ofrecido(edicion, e.procedimiento)) {
        setIniciales(valores ? { clave: e.procedimiento, valores } : null)
        setDialogo(e.procedimiento)
      }
      return
    }
    const r = await api.abrirResuelto(e.slug)
    await cargarLista(); await abrirDataset(r.id); setPestana('datos')
    avisar(`Abierto ${r.nombre}: ${r.n_filas} casos, ${r.n_variables} variables`, 'info')
    if (e.modelo) sembrarSEM(e.modelo, typeof e.parametros?.estimador === 'string' ? e.parametros.estimador : undefined, typeof e.parametros?.grupo === 'string' ? e.parametros.grupo : undefined)
    else if (e.procedimiento === 'sem') setLienzoSEM(true)
    else if (e.procedimiento && PROCEDIMIENTOS.some((p) => p.clave === e.procedimiento)) {
      if (ofrecido(edicion, e.procedimiento)) { setIniciales(valores ? { clave: e.procedimiento, valores } : null); setDialogo(e.procedimiento) }
      else avisar('El análisis de este ejemplo está en la edición institucional; la base sí quedó abierta.', 'info')
    }
  }, [cargarLista, abrirDataset, avisar, sembrarSEM, edicion])

  // La guía de ejemplos habla con la app: «Volver a la app» la cierra y «Abrir este ejemplo» carga el ejemplo.
  useEffect(() => {
    const oir = async (ev: MessageEvent) => {
      if (ev.origin !== location.origin || !ev.data || typeof ev.data !== 'object') return
      if (ev.data.tipo === 'statsem-cerrar-guia') setGuia(null)
      if (ev.data.tipo === 'statsem-abrir-resuelto') {
        setGuia(null)
        try {
          const e = (await api.listarResueltos()).find((x) => x.titulo === ev.data.titulo)
          if (e) await abrirResuelto(e)
        } catch (err) { avisar((err as Error).message) }
      }
    }
    window.addEventListener('message', oir)
    return () => window.removeEventListener('message', oir)
  }, [abrirResuelto, avisar])

  // Parámetros de la URL, con los que el tutor del libro llega aquí con todo preparado:
  //   ?abrir=<url>       descarga y abre ese conjunto de datos (sitios del autor o Zenodo)
  //   ?ejemplo=<clave>   abre uno de los conjuntos de ejemplo de la app
  //   ?modelo=<sintaxis> deja ese modelo en el lienzo SEM y lo abre
  //   ?sem=1             abre el lienzo aunque no venga modelo
  // Se leen todos ANTES de limpiar la barra de direcciones.
  useEffect(() => {
    const q = new URLSearchParams(location.search)
    const url = q.get('abrir'), ejemplo = q.get('ejemplo'), modelo = q.get('modelo'), sem = q.get('sem'), resuelto = q.get('resuelto')
    if (resuelto) {        // llega desde la guía abierta fuera de la app
      history.replaceState(null, '', location.pathname)
      api.listarResueltos().then((l) => { const e = l.find((x) => x.slug === resuelto); if (e) return abrirResuelto(e) }).catch((e) => avisar((e as Error).message))
      return
    }
    if (!url && !ejemplo && !modelo && !sem) return
    history.replaceState(null, '', location.pathname)
    const despues = () => { if (modelo) sembrarSEM(modelo); else if (sem) setLienzoSEM(true) }
    if (ejemplo) { abrirEjemplo(ejemplo, false).then(despues); return }
    if (!url) { despues(); return }
    api.importarURL(url)
      .then(async (r) => { await cargarLista(); await abrirDataset(r.id); avisar(`Abierto ${r.nombre}: ${r.n_filas} casos, ${r.n_variables} variables`, 'info'); despues() })
      .catch((e) => avisar((e as Error).message))
  }, [cargarLista, abrirDataset, avisar, abrirEjemplo, sembrarSEM, abrirResuelto])

  const subir = async (archivo: File) => {
    try {
      const r = await api.subirArchivo(archivo)
      await cargarLista(); await abrirDataset(r.id)
      avisar(`Abierto ${r.nombre}: ${r.n_filas} casos, ${r.n_variables} variables`, 'info')
    } catch (e) { avisar((e as Error).message) }
  }

  const nuevo = async () => {
    const r = await api.nuevoDataset()
    await cargarLista(); await abrirDataset(r.id); setPestana('variables')
  }

  const cerrar = async () => {
    if (!activo) return
    if (!confirm(`¿Cerrar ${activo.nombre}? Los datos se borran del servidor; guárdelos antes si los necesita.`)) return
    await api.borrarDataset(activo.id)
    setActivo(null); setVariables([]); await cargarLista()
  }

  const ejecutar = async (procedimiento: string, params: Record<string, unknown>) => {
    const sinDatos = esCalculadora(procedimiento)
    if (!activo && !sinDatos) return
    let s: Salida
    if (esTransformacion(procedimiento)) {
      // la base cambió (o hay una nueva con la selección): se vuelve a leer y se muestra
      const r = await api.transformar(activo!.id, procedimiento, params)
      s = r.salida
      await cargarLista(); await abrirDataset(r.dataset_id); setPestana('datos')
    } else {
      s = sinDatos ? await api.calcular(procedimiento, params) : await api.analizar(activo!.id, procedimiento, params)
      // el análisis guardó una variable nueva (el conglomerado de cada caso): se vuelve a leer la base
      if (activo && String(params.guardar_como ?? '').trim()) await abrirDataset(activo.id)
    }
    s.id = ++contadorSalidas
    s.hora = new Date().toLocaleTimeString('es-CO')
    setSalidas((prev) => [...prev, s])
    // edición libre: una invitación discreta a apoyar la app, al tercer análisis y luego cada quince
    if (edicion?.donacion && (contadorSalidas === 3 || contadorSalidas % 15 === 0)) setAvisoDonacion(true)
    if (procedimiento === 'sem') {
      const g = s.bloques.find((b) => b.tipo === 'grafo') as BloqueGrafo | undefined
      setUltimoGrafo(g ?? null)
      if (!g) throw new Error(s.bloques.map((b) => (b.tipo === 'texto' ? b.texto : '')).filter(Boolean).join(' ') || 'La estimación no devolvió resultados')
    }
  }

  const insertarFila = async () => {
    if (!activo) return
    await api.insertarFila(activo.id, filaActiva ?? activo.n_filas)
    await abrirDataset(activo.id)
  }

  const borrarFila = async () => {
    if (!activo || filaActiva === null) return
    await api.borrarFila(activo.id, filaActiva)
    await abrirDataset(activo.id)
  }

  const descargar = (formato: 'sav' | 'csv') => {
    if (!activo) return
    window.open(api.urlExportar(activo.id, formato), '_blank')
  }

  // separador arrastrable entre el editor y los resultados
  const onMoverSeparador = (e: React.MouseEvent) => {
    if (!arrastrando.current) return
    const pct = 100 - (e.clientX / window.innerWidth) * 100
    setAnchoResultados(Math.min(75, Math.max(20, pct)))
  }

  const menu = (nombre: string, contenido: React.ReactNode, clase = '') => (
    <div className="menu" onMouseLeave={() => setMenuAbierto(null)}>
      <button className={menuAbierto === nombre ? 'abierto' : ''} onClick={() => setMenuAbierto(menuAbierto === nombre ? null : nombre)}>{nombre}</button>
      {menuAbierto === nombre && <div className={`menu-lista ${clase}`} onClick={() => setMenuAbierto(null)}>{contenido}</div>}
    </div>
  )
  const item = (texto: string, fn: () => void, deshabilitado = false) => (
    <button key={texto} className="menu-item" onClick={fn} disabled={deshabilitado}>{texto}</button>
  )
  const hayDatos = activo !== null
  const enPantallaCompleta = usePantallaCompleta()

  return (
    <div className="app" onMouseMove={onMoverSeparador} onMouseUp={() => { arrastrando.current = false }}>
      <header className="cabecera">
        <div className="marca">Estadística <span>·</span> SEM</div>
        <nav className="menus">
          {menu('Archivo', <>
            {item('Abrir datos… (.sav, .csv, .xlsx)', () => inputArchivo.current?.click())}
            {item('Abrir la encuesta de ejemplo', () => abrirEjemplo('encuesta_demo', false))}
            {item('Abrir la base del taller GAR-03', () => abrirEjemplo('gar03', false))}
            {item('Ejemplos resueltos…', () => setVerResueltos(true))}
            {item('Guía de ejemplos resueltos (explicada)', () => setGuia({ titulo: null }))}
            {item('Nuevo conjunto de datos', nuevo)}
            {item('Guardar como .sav', () => descargar('sav'), !hayDatos)}
            {item('Exportar a CSV', () => descargar('csv'), !hayDatos)}
            {item('Cerrar conjunto de datos', cerrar, !hayDatos)}
          </>)}
          {menu('Datos', <>
            <div className="menu-grupo">
              <div className="menu-titulo">Transformar</div>
              {PROCEDIMIENTOS.filter((p) => p.transforma).map((p) => ofrecido(edicion, p.clave)
                ? item(p.titulo + '…', () => setDialogo(p.clave), !hayDatos)
                : <button key={p.clave} className="menu-item institucional" disabled title="Disponible en la edición institucional">{p.titulo}… <span className="sello-inst">institucional</span></button>)}
            </div>
            {item('Insertar caso', insertarFila, !hayDatos)}
            {item('Eliminar caso seleccionado', borrarFila, !hayDatos || filaActiva === null)}
            {item(conEtiquetas ? 'Mostrar valores' : 'Mostrar etiquetas de valor', () => setConEtiquetas(!conEtiquetas), !hayDatos)}
          </>)}
          {menu('Analizar', <MenuAnalizar hayDatos={hayDatos} ofrecido={(c) => ofrecido(edicion, c)} urlInstitucional={edicion?.url_institucional}
            onElegir={(c) => { setDialogo(c); setMenuAbierto(null) }} />, 'ancho')}
          {menu('SEM', <>
            {item('Construir un modelo (asistente paso a paso)…', () => setLienzoSEM(true), !hayDatos || !ofrecido(edicion, 'sem'))}
            {item('Ejemplo guiado: clima → compromiso → desempeño', () => abrirEjemplo('encuesta_demo', true), !ofrecido(edicion, 'sem'))}
          </>)}
        </nav>
        <button className="boton-cita" onClick={() => setVerCita(true)} title="La referencia para su trabajo de grado o su artículo">Cómo citar</button>
        {edicion?.donacion && <button className="boton-apoyo" onClick={() => setVerDonacion(true)} title="La app es gratuita: ayuda a mantenerla">♥ Apoya la app</button>}
        {edicion?.edicion === 'institucional' && <span className="sello-edicion" title="Edición institucional: todos los procedimientos">Edición institucional</span>}
        <div className="selector-datasets">
          <select value={activo?.id ?? ''} onChange={(e) => e.target.value && abrirDataset(e.target.value)}>
            <option value="">— conjuntos abiertos —</option>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.nombre} ({d.n_filas}×{d.n_variables})</option>)}
          </select>
        </div>
        {/* Con el lienzo abierto este botón queda bajo el fondo del modal y el clic no
            le llega: Jorge lo pulsaba y «no funcionaba». El lienzo tiene el suyo. */}
        {puedePantallaCompleta && !lienzoSEM && (
          <button className="pantalla-completa" onClick={alternarPantallaCompleta}
            title={enPantallaCompleta ? 'Volver al tamaño normal (Esc)' : 'La aplicación a pantalla completa; Esc para volver'}>
            {enPantallaCompleta ? '⤡ Salir' : '⛶ Pantalla completa'}
          </button>
        )}
        <input ref={inputArchivo} type="file" accept=".sav,.csv,.txt,.xlsx,.xls" hidden
          onChange={(e) => { const f = e.target.files?.[0]; if (f) subir(f); e.target.value = '' }} />
      </header>

      {mensaje && <div className={`mensaje ${mensaje.tipo}`}>{mensaje.texto}</div>}
      {avisoDonacion && edicion?.donacion && (
        <div className="aviso-donacion">
          <span>¿Te está sirviendo Estadística · SEM? Es gratuita y sin publicidad: puedes ayudar a mantenerla.</span>
          <button className="primario" onClick={() => { setVerDonacion(true); setAvisoDonacion(false) }}>Apoyar</button>
          <button onClick={() => setAvisoDonacion(false)}>Ahora no</button>
        </div>
      )}

      <main className="cuerpo" style={{ gridTemplateColumns: `1fr 6px ${anchoResultados}%` }}>
        <section className="editor">
          {activo ? (
            <>
              <div className="pestanas">
                <button className={pestana === 'datos' ? 'activa' : ''} onClick={() => setPestana('datos')}>Vista de datos</button>
                <button className={pestana === 'variables' ? 'activa' : ''} onClick={() => setPestana('variables')}>Vista de variables</button>
                <span className="espacio" />
                <span className="tenue">{activo.nombre} · {activo.n_filas} casos · {activo.n_variables} variables</span>
                {peso && <button className="chip-peso" title="Todos los análisis cuentan cada fila según este peso. Clic para cambiarlo o quitarlo." onClick={() => setDialogo('ponderar_casos')}>⚖ Ponderado por {peso}</button>}
              </div>
              {pestana === 'datos'
                ? <VistaDatos id={activo.id} variables={variables} version={version} conEtiquetas={conEtiquetas} onFilaActiva={setFilaActiva} onError={avisar} />
                : <VistaVariables id={activo.id} variables={variables} onGuardado={() => abrirDataset(activo.id)} onError={avisar} />}
            </>
          ) : (
            <div className="vacio" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files?.[0]; if (f) subir(f) }}>
              <h2>Abra un archivo de datos</h2>
              <p>Arrastre aquí un archivo <b>.sav</b> de SPSS, un <b>.csv</b> o un <b>.xlsx</b>, o use <em>Archivo → Abrir datos</em>.</p>
              <button className="primario" onClick={() => inputArchivo.current?.click()}>Abrir datos…</button>
              <button onClick={nuevo}>Nuevo conjunto vacío</button>
              <p className="o-bien">¿Sin datos a mano? Practique con los de la aplicación:</p>
              <div className="fila-ejemplos">
                <button onClick={() => abrirEjemplo('encuesta_demo', false)} title="400 empleados: clima, compromiso y desempeño con tres ítems cada uno, más sexo, área, antigüedad y salario">Abrir la encuesta de ejemplo</button>
                <button onClick={() => abrirEjemplo('encuesta_demo', true)} title="Abre la encuesta con su modelo ya escrito en el lienzo: solo queda pulsar Estimar">Ver un SEM de ejemplo, listo para estimar</button>
                <button onClick={() => abrirEjemplo('gar03', false)} title="120 mipymes: sector, tamaño, ventas en línea, ventas, madurez digital, satisfacción y crédito">Abrir la base del taller GAR-03</button>
              </div>
              <p className="o-bien">¿Quiere aprender con casos completos? <button className="enlace" onClick={() => setVerResueltos(true)}>Vea los ejemplos resueltos</button>: cada uno trae la base y la solución paso a paso. O lea la <button className="enlace" onClick={() => setGuia({ titulo: null })}>guía explicada</button>.</p>
              <p className="o-bien">¿Va a usar la aplicación en su trabajo? <button className="enlace" onClick={() => setVerCita(true)}>Vea cómo citarla</button></p>
            </div>
          )}
        </section>
        <div className="separador" onMouseDown={() => { arrastrando.current = true }} />
        <Resultados salidas={salidas} onLimpiar={() => setSalidas([])} />
      </main>

      {verCita && <ModalCita onCerrar={() => setVerCita(false)} />}
      {verResueltos && <ModalResueltos onCerrar={() => setVerResueltos(false)} onAbrir={abrirResuelto} ofrecido={(c) => ofrecido(edicion, c)} urlInstitucional={edicion?.url_institucional}
        onGuia={(titulo) => { setVerResueltos(false); setGuia({ titulo }) }} />}
      {guia && <VisorGuia titulo={guia.titulo} onCerrar={() => setGuia(null)} />}
      {verDonacion && edicion?.donacion && <ModalDonacion donacion={edicion.donacion} onCerrar={() => setVerDonacion(false)} />}
      {edicion?.registro && !registrado && <ModalRegistro urlInstitucional={edicion.url_institucional} onListo={() => setRegistrado(true)} />}
      {dialogo && (activo || esCalculadora(dialogo)) && (
        <DialogoAnalisis key={dialogo + (iniciales?.clave === dialogo ? ':ej' : '')} clave={dialogo} variables={variables} bases={datasets.filter((d) => d.id !== activo?.id)}
          iniciales={iniciales?.clave === dialogo ? iniciales.valores : null} onCerrar={() => { setDialogo(null); setIniciales(null) }}
          onEjecutar={(p) => ejecutar(dialogo, p)} />
      )}
      {lienzoSEM && activo && (
        <LienzoSEM datasetId={activo.id} nCasos={activo.n_filas} variables={variables} sintaxis={modeloSEM.sintaxis} posiciones={modeloSEM.posiciones} estimadorInicial={modeloSEM.estimador} grupoInicial={modeloSEM.grupo}
          estimaciones={ultimoGrafo} onCambio={onCambioSEM}
          onCerrar={() => setLienzoSEM(false)} onEjecutar={(p) => ejecutar('sem', p)} />
      )}
    </div>
  )
}
