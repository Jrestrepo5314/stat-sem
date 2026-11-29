import { useState } from 'react'
import type { Edicion } from '../api'

/** «Apoya la app»: los medios para donar y por qué. Solo en la edición libre. */
export default function ModalDonacion({ donacion, onCerrar }: { donacion: NonNullable<Edicion['donacion']>; onCerrar: () => void }) {
  const [copiado, setCopiado] = useState(false)
  const copiar = async () => {
    try { await navigator.clipboard.writeText(donacion.breb) } catch { /* sin portapapeles: el número queda a la vista */ }
    setCopiado(true); window.setTimeout(() => setCopiado(false), 2500)
  }
  return (
    <div className="modal-fondo" onClick={onCerrar}>
      <div className="modal modal-donacion" onClick={(e) => e.stopPropagation()}>
        <h3>Apoya Estadística · SEM</h3>
        <p>La aplicación es gratuita y sin publicidad. El servidor, el dominio y el tiempo de desarrollo los paga su autor.
          Si te sirvió para tu trabajo de grado, tu clase o tu investigación, puedes ayudar a mantenerla con el aporte que quieras.</p>
        <div className="donacion-medio">
          <b>En Colombia: Bre-B o Nequi</b>
          <div className="donacion-llave"><span className="mono">{donacion.breb}</span>
            <button onClick={copiar}>{copiado ? 'Copiado ✓' : 'Copiar'}</button></div>
          <span className="tenue">A nombre de {donacion.titular}.</span>
        </div>
        {donacion.paypal && (
          <div className="donacion-medio">
            <b>Desde otros países: PayPal</b>
            <a className="primario boton-enlace" href={donacion.paypal} target="_blank" rel="noreferrer">Donar con PayPal</a>
          </div>
        )}
        <p className="tenue">Gracias. Citar la aplicación en tu trabajo también ayuda: es lo que permite seguir mejorándola.</p>
        <div className="fila-botones"><button className="primario" onClick={onCerrar}>Cerrar</button></div>
      </div>
    </div>
  )
}
