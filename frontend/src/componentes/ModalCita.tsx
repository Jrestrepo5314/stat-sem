import { useState } from 'react'
import { CITA_APA, CITA_BIBTEX, CITA_SEMOPY, URL_DOI, fraseMetodo } from '../cita'

/** «Cómo citar la aplicación»: la referencia lista para copiar al trabajo de grado o al artículo. */
export default function ModalCita({ onCerrar }: { onCerrar: () => void }) {
  const [copiado, setCopiado] = useState<string | null>(null)
  const copiar = async (clave: string, texto: string) => {
    try { await navigator.clipboard.writeText(texto) } catch {
      // sin permiso de portapapeles (por ejemplo, dentro de un marco): se selecciona para copiar a mano
      const t = document.createElement('textarea'); t.value = texto; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove()
    }
    setCopiado(clave); window.setTimeout(() => setCopiado((c) => (c === clave ? null : c)), 2500)
  }
  const bloque = (clave: string, titulo: string, texto: string, mono = false) => (
    <div className="cita-bloque">
      <div className="cita-cab"><b>{titulo}</b><button onClick={() => copiar(clave, texto)}>{copiado === clave ? 'Copiado ✓' : 'Copiar'}</button></div>
      <div className={mono ? 'cita-texto mono' : 'cita-texto'}>{texto}</div>
    </div>
  )
  return (
    <div className="modal-fondo" onClick={onCerrar}>
      <div className="modal modal-cita" onClick={(e) => e.stopPropagation()}>
        <h3>Cómo citar la aplicación</h3>
        <p>Si usó Estadística · SEM en un trabajo de grado, un artículo o una clase, cite el documento que la describe y valida:</p>
        {bloque('apa', 'Referencia (APA 7)', CITA_APA)}
        {bloque('metodo', 'Frase para el apartado de método', fraseMetodo())}
        <p className="tenue">El DOI lleva siempre a la versión más reciente del documento: <a href={URL_DOI} target="_blank" rel="noreferrer">{URL_DOI}</a>. Como la aplicación se actualiza, indique la fecha en que hizo el análisis.</p>
        <details>
          <summary>Si estimó un modelo de ecuaciones estructurales, cite también el motor de cálculo</summary>
          {bloque('semopy', 'semopy', CITA_SEMOPY)}
        </details>
        <details>
          <summary>BibTeX</summary>
          {bloque('bib', 'BibTeX', CITA_BIBTEX, true)}
        </details>
        <div className="fila-botones"><button className="primario" onClick={onCerrar}>Cerrar</button></div>
      </div>
    </div>
  )
}
