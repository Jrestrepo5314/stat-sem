import { useEffect } from 'react'

interface Props {
  /** Título del ejemplo al que se salta al abrir (opcional). */
  titulo?: string | null
  onCerrar: () => void
}

/**
 * La guía de ejemplos resueltos a pantalla completa, ENCIMA de la app: al volver, la base abierta y los resultados
 * siguen como estaban. La guía es una página aparte (public/guia-ejemplos.html) que habla con la app por postMessage
 * para cerrarse o para abrir un ejemplo.
 */
export default function VisorGuia({ titulo, onCerrar }: Props) {
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => { if (e.key === 'Escape') onCerrar() }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [onCerrar])
  const src = '/guia-ejemplos.html' + (titulo ? `?titulo=${encodeURIComponent(titulo)}` : '')
  return (
    <div className="visor-guia" role="dialog" aria-label="Guía de ejemplos resueltos">
      <iframe src={src} title="Guía de ejemplos resueltos" />
    </div>
  )
}
