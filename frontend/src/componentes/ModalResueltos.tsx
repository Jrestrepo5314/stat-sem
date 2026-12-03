import { useCallback, useEffect, useState } from 'react'
import { api, type EjemploResuelto } from '../api'
import { PROCEDIMIENTOS } from '../procedimientos'

interface Props {
  onCerrar: () => void
  /** Abre la base del ejemplo y, si el ejemplo lo indica, el cuadro del análisis o el modelo SEM. */
  onAbrir: (e: EjemploResuelto) => Promise<void>
  /** ¿El análisis del ejemplo está en la edición que corre? En la libre, algunos son de la institucional. */
  ofrecido?: (clave: string) => boolean
  urlInstitucional?: string
  /** Abre la guía explicada; con un título, salta a ese ejemplo. */
  onGuia?: (titulo: string | null) => void
}

const CLAVE_SESION = 'statsem_clave_admin'
const leerClave = () => { try { return sessionStorage.getItem(CLAVE_SESION) ?? '' } catch { return '' } }
const tituloProc = (clave: string) => clave === 'sem' ? 'Modelo de ecuaciones estructurales' : PROCEDIMIENTOS.find((p) => p.clave === clave)?.titulo ?? clave

/**
 * Biblioteca de ejemplos resueltos. Cualquier usuario la recorre, abre la base en la app con un clic y descarga la solución.
 * Al pie, «Administrar» pide la clave del autor y muestra el formulario para subir ejemplos y los botones para borrarlos.
 */
export default function ModalResueltos({ onCerrar, onAbrir, ofrecido = () => true, urlInstitucional, onGuia }: Props) {
  const [ejemplos, setEjemplos] = useState<EjemploResuelto[] | null>(null)
  const [error, setError] = useState('')
  const [busca, setBusca] = useState('')
  const [abriendo, setAbriendo] = useState<string | null>(null)
  const [clave, setClave] = useState(leerClave())
  const [admin, setAdmin] = useState(false)
  const [pidiendoClave, setPidiendoClave] = useState(false)

  const cargar = useCallback(() => {
    api.listarResueltos().then(setEjemplos).catch((e) => setError((e as Error).message))
  }, [])
  useEffect(() => { cargar() }, [cargar])
  // si en esta pestaña ya se dio la clave, se comprueba en silencio y se entra al modo administrador
  useEffect(() => { if (clave) api.comprobarClave(clave).then(() => setAdmin(true)).catch(() => { setClave(''); try { sessionStorage.removeItem(CLAVE_SESION) } catch { /* nada */ } }) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const plano = (t: string) => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
  const visibles = (ejemplos ?? []).filter((e) => !busca || plano([e.titulo, e.descripcion, e.tema, tituloProc(e.procedimiento)].join(' ')).includes(plano(busca)))

  const abrir = async (e: EjemploResuelto) => {
    setAbriendo(e.slug); setError('')
    try { await onAbrir(e); onCerrar() } catch (err) { setError((err as Error).message) } finally { setAbriendo(null) }
  }

  const borrar = async (e: EjemploResuelto) => {
    if (!confirm(`¿Borrar el ejemplo «${e.titulo}»? Se eliminan del servidor su base y su solución, y no se puede deshacer.`)) return
    try { await api.borrarResuelto(clave, e.slug); cargar() } catch (err) { setError((err as Error).message) }
  }

  return (
    <div className="modal-fondo" onClick={onCerrar}>
      <div className="modal modal-resueltos" onClick={(e) => e.stopPropagation()}>
        <h3>Ejemplos resueltos</h3>
        <p className="tenue">Cada ejemplo trae la base de datos y la solución paso a paso. Abra la base en la aplicación, repita el análisis y compare su resultado con la solución.
          {onGuia && <> <button className="enlace" onClick={() => onGuia(null)}>Ver la guía completa, con la explicación de cada ejemplo</button></>}</p>
        {(ejemplos?.length ?? 0) > 4 && (
          <input className="buscador-resueltos" type="text" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar por tema o análisis: Lawshe, regresión, SEM…" />
        )}
        {error && <div className="mensaje-modal error">{error}</div>}
        {ejemplos === null ? <p>Cargando…</p> : visibles.length === 0 ? (
          <p className="tenue">{ejemplos.length ? 'Ningún ejemplo coincide con la búsqueda.' : 'Todavía no hay ejemplos resueltos publicados.'}</p>
        ) : (
          <div className="lista-resueltos">
            {visibles.map((e) => {
              const enEdicion = !e.procedimiento || ofrecido(e.procedimiento)
              const esCalc = PROCEDIMIENTOS.some((p) => p.clave === e.procedimiento && p.sinDatos)
              return (
              <div key={e.slug} className="tarjeta-resuelto">
                <div className="tarjeta-cab">
                  <b>{e.titulo}</b>
                  {(e.tema || e.procedimiento) && <span className="etiqueta-tema">{e.tema || tituloProc(e.procedimiento)}</span>}
                </div>
                {!enEdicion && <p className="aviso-inst">El análisis de este ejemplo está en la {urlInstitucional ? <a href={urlInstitucional} target="_blank" rel="noreferrer">edición institucional</a> : 'edición institucional'}.
                  {e.tiene_datos ? ' Aquí puede abrir la base y descargar la solución.' : ' Aquí puede descargar la solución.'}</p>}
                {e.descripcion && <p>{e.descripcion}</p>}
                <div className="tarjeta-botones">
                  {e.tiene_datos && <button className="primario" disabled={abriendo !== null} onClick={() => abrir(e)}>
                    {abriendo === e.slug ? 'Abriendo…' : !enEdicion ? 'Abrir la base' : e.modelo ? 'Abrir la base y el modelo' : e.procedimiento ? 'Abrir la base y el análisis' : 'Abrir la base en la app'}</button>}
                  {!e.tiene_datos && esCalc && enEdicion && <button className="primario" onClick={() => abrir(e)}>Abrir la calculadora con los datos del caso</button>}
                  {e.tiene_solucion && <a className="boton" href={api.urlSolucion(e.slug)} download>Descargar la solución{e.nombre_solucion ? ` (${e.nombre_solucion.split('.').pop()?.toUpperCase()})` : ''}</a>}
                  {onGuia && <button className="enlace" onClick={() => onGuia(e.titulo)}>Ver la explicación</button>}
                  {e.tiene_datos && <a className="enlace" href={api.urlDatosResuelto(e.slug)} download title="Para trabajarla en SPSS o en Excel">bajar la base</a>}
                  {admin && <button className="peligro" onClick={() => borrar(e)}>Borrar</button>}
                </div>
              </div>
              )
            })}
          </div>
        )}

        {admin ? <FormularioSubida clave={clave} onSubido={cargar} onSalir={() => { setAdmin(false); setClave(''); try { sessionStorage.removeItem(CLAVE_SESION) } catch { /* nada */ } }} />
          : pidiendoClave ? <PedirClave onListo={(c) => { setClave(c); setAdmin(true); setPidiendoClave(false); try { sessionStorage.setItem(CLAVE_SESION, c) } catch { /* nada */ } }} onCancelar={() => setPidiendoClave(false)} />
          : null}
        <div className="fila-botones">
          {!admin && !pidiendoClave && <button className="enlace administrar" onClick={() => setPidiendoClave(true)}>Administrar</button>}
          <span className="espacio" />
          <button className="primario" onClick={onCerrar}>Cerrar</button>
        </div>
      </div>
    </div>
  )
}

function PedirClave({ onListo, onCancelar }: { onListo: (clave: string) => void; onCancelar: () => void }) {
  const [clave, setClave] = useState('')
  const [error, setError] = useState('')
  const entrar = async () => {
    try { await api.comprobarClave(clave); onListo(clave) } catch (e) { setError((e as Error).message) }
  }
  return (
    <div className="caja-admin">
      <label>Clave de administrador
        <input type="password" autoFocus value={clave} onChange={(e) => setClave(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && clave) entrar() }} />
      </label>
      {error && <div className="mensaje-modal error">{error}</div>}
      <div className="fila-botones"><button onClick={onCancelar}>Cancelar</button><button className="primario" disabled={!clave} onClick={entrar}>Entrar</button></div>
    </div>
  )
}

function FormularioSubida({ clave, onSubido, onSalir }: { clave: string; onSubido: () => void; onSalir: () => void }) {
  const [titulo, setTitulo] = useState('')
  const [descripcion, setDescripcion] = useState('')
  const [tema, setTema] = useState('')
  const [procedimiento, setProcedimiento] = useState('')
  const [modelo, setModelo] = useState('')
  const [parametros, setParametros] = useState('')
  const [datos, setDatos] = useState<File | null>(null)
  const [solucion, setSolucion] = useState<File | null>(null)
  const [estado, setEstado] = useState<{ texto: string; tipo: 'error' | 'info' } | null>(null)
  const [subiendo, setSubiendo] = useState(false)
  const [version, setVersion] = useState(0)        // para vaciar los campos de archivo después de subir

  const subir = async () => {
    setSubiendo(true); setEstado(null)
    try {
      const r = await api.subirResuelto(clave, { titulo, descripcion, tema, procedimiento, modelo, parametros }, datos, solucion)
      setEstado({ texto: `Publicado: «${r.titulo}». Ya lo ven todos los usuarios.`, tipo: 'info' })
      setTitulo(''); setDescripcion(''); setTema(''); setProcedimiento(''); setModelo(''); setParametros(''); setDatos(null); setSolucion(null); setVersion((v) => v + 1)
      onSubido()
    } catch (e) { setEstado({ texto: (e as Error).message, tipo: 'error' }) } finally { setSubiendo(false) }
  }
  const analisis = PROCEDIMIENTOS.filter((p) => !p.transforma)
  return (
    <div className="caja-admin">
      <div className="caja-admin-cab"><b>Subir un ejemplo resuelto</b><button className="enlace" onClick={onSalir}>salir del modo administrador</button></div>
      <label>Título *<input type="text" value={titulo} onChange={(e) => setTitulo(e.target.value)} placeholder="Validez de contenido de un cuestionario con 7 jueces" /></label>
      <label>Descripción<textarea rows={3} value={descripcion} onChange={(e) => setDescripcion(e.target.value)} placeholder="Qué se pregunta, qué datos trae y qué va a aprender el estudiante" /></label>
      <div className="dos-columnas">
        <label>Tema (opcional)<input type="text" value={tema} onChange={(e) => setTema(e.target.value)} placeholder="Escala, Comparar medias, SEM…" /></label>
        <label>Análisis que se abre al cargar la base (opcional)
          <select value={procedimiento} onChange={(e) => setProcedimiento(e.target.value)}>
            <option value="">— ninguno —</option>
            {analisis.map((p) => <option key={p.clave} value={p.clave}>{p.titulo}</option>)}
          </select>
        </label>
      </div>
      <label>Modelo SEM para dejar en el lienzo (opcional)<textarea rows={2} className="mono" value={modelo} onChange={(e) => setModelo(e.target.value)} placeholder={'clima =~ cli1 + cli2 + cli3\ncompromiso ~ clima'} /></label>
      <details>
        <summary className="tenue">Valores con que se abre el cuadro del análisis (opcional, avanzado)</summary>
        <textarea rows={2} className="mono" value={parametros} onChange={(e) => setParametros(e.target.value)} placeholder={'{"variables": ["it1", "it2", "it3"]}'} />
      </details>
      <div className="dos-columnas" key={version}>
        <label>Base de datos (.sav, .csv, .xlsx)<input type="file" accept=".sav,.csv,.txt,.xlsx,.xls" onChange={(e) => setDatos(e.target.files?.[0] ?? null)} /></label>
        <label>Solución (.pdf, .docx, .xlsx, .pptx, .zip)<input type="file" accept=".pdf,.docx,.xlsx,.pptx,.spv,.zip" onChange={(e) => setSolucion(e.target.files?.[0] ?? null)} /></label>
      </div>
      <p className="tenue">Hace falta el título y al menos uno de los dos archivos (para Bayes o Montecarlo basta la solución). La base se prueba antes de publicarla: si la app no la puede abrir, no se sube.</p>
      {estado && <div className={`mensaje-modal ${estado.tipo}`}>{estado.texto}</div>}
      <div className="fila-botones"><button className="primario" disabled={subiendo || !titulo.trim() || (!datos && !solucion)} onClick={subir}>{subiendo ? 'Subiendo…' : 'Publicar el ejemplo'}</button></div>
    </div>
  )
}
