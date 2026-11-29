import { useEffect, useState } from 'react'
import { api } from '../api'

const CLAVE = 'statsem_registro'

/** ¿Este navegador ya se registró (edición libre)? */
export function yaRegistrado(): boolean {
  try { return Boolean(localStorage.getItem(CLAVE)) } catch { return false }
}

/**
 * Registro de la edición libre: correo y autorización de tratamiento de datos (Ley 1581 de 2012), que incluye el boletín.
 * No se puede cerrar sin registrarse; la edición institucional no lo muestra.
 */
export default function ModalRegistro({ onListo, urlInstitucional }: { onListo: () => void; urlInstitucional: string }) {
  const [correo, setCorreo] = useState('')
  const [nombre, setNombre] = useState('')
  const [acepta, setAcepta] = useState(false)
  const [texto, setTexto] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  useEffect(() => { api.autorizacion().then((a) => setTexto(a.texto)).catch(() => setTexto('')) }, [])

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!acepta) { setError('Para usar la aplicación debe aceptar la autorización.'); return }
    setEnviando(true)
    try {
      await api.registrar(correo, nombre, acepta)
      try { localStorage.setItem(CLAVE, JSON.stringify({ correo: correo.trim().toLowerCase(), fecha: new Date().toISOString() })) } catch { /* sin almacenamiento */ }
      onListo()
    } catch (err) { setError((err as Error).message) } finally { setEnviando(false) }
  }

  return (
    <div className="modal-fondo">
      <form className="modal modal-registro" onSubmit={enviar}>
        <h3>Bienvenido a Estadística · SEM</h3>
        <p>La aplicación es gratuita. Para usarla, regístrese con su correo: le enviaremos el <b>boletín del Grupo de
          Investigación RED</b> y las novedades de la aplicación (manuales, nuevas funciones, talleres).</p>
        <label>Correo electrónico *
          <input type="email" required autoFocus value={correo} onChange={(e) => setCorreo(e.target.value)} placeholder="nombre@universidad.edu.co" />
        </label>
        <label>Nombre (opcional)
          <input type="text" value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={120} />
        </label>
        <label className="casilla">
          <input type="checkbox" checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />
          <span>{texto || 'Autorizo el tratamiento de mis datos para recibir el boletín y novedades de la aplicación.'}{' '}
            <a href="/privacidad.html" target="_blank" rel="noreferrer">Política de tratamiento de datos</a>.</span>
        </label>
        {error && <div className="mensaje error">{error}</div>}
        <div className="fila-botones">
          <button type="submit" className="primario" disabled={enviando}>{enviando ? 'Registrando…' : 'Registrarme y entrar'}</button>
        </div>
        <p className="tenue">¿Su universidad o empresa necesita la aplicación sin registro y con todos los procedimientos? Existe la
          {' '}<a href={urlInstitucional} target="_blank" rel="noreferrer">edición institucional</a>.</p>
      </form>
    </div>
  )
}
