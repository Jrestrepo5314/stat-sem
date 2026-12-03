import { useMemo, useState } from 'react'
import { MENUS_ANALIZAR, PROCEDIMIENTOS, type Procedimiento } from '../procedimientos'

interface Props {
  hayDatos: boolean
  onElegir: (clave: string) => void
  /** ¿El procedimiento está en la edición que corre? Los que no, se ven apagados con el sello «institucional». */
  ofrecido?: (clave: string) => boolean
  urlInstitucional?: string
}

/** Sin tildes ni mayúsculas, para que «analisis» encuentre «análisis». */
const plano = (t: string) => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

/** Palabras que usa quien no conoce el nombre de la prueba → palabras que sí están en los títulos y las guías. */
const SINONIMOS: Record<string, string> = {
  grafico: 'grafico histograma caja barras dispersion', graficos: 'grafico histograma caja barras dispersion', grafica: 'grafico histograma caja barras dispersion',
  normal: 'normalidad normal', relacion: 'relacion correlacion asociacion relacionadas', asociacion: 'relacion correlacion asociacion',
  predecir: 'explicar predecir regresion', pronosticar: 'pronostico pronosticar serie predecir regresion', segmentar: 'grupos conglomerados', segmentos: 'grupos conglomerados',
  cluster: 'conglomerados', clusters: 'conglomerados', confiabilidad: 'fiabilidad cronbach', consistencia: 'fiabilidad cronbach', cuestionario: 'escala factorial fiabilidad',
  riesgo: 'montecarlo incertidumbre', incertidumbre: 'montecarlo incertidumbre', probabilidad: 'bayes probabilidad proporcion', antes: 'relacionadas mediciones antes',
  despues: 'relacionadas mediciones despues', pronostico: 'pronostico pronosticar serie',
  tendencia: 'serie pronostico', covariable: 'ancova covariables', controlar: 'ancova parciales covariables', clasificar: 'discriminante conglomerados clasificar', porcentaje: 'proporcion porcentaje frecuencias', dimensiones: 'factorial dimensiones', atipicos: 'atipicos caja explorar',
  validez: 'validez lawshe aiken', jueces: 'jueces lawshe aiken', juicio: 'jueces lawshe aiken', expertos: 'jueces lawshe aiken', lawshe: 'lawshe', aiken: 'aiken',
  cvr: 'lawshe cvr', cvi: 'lawshe cvi', contenido: 'contenido lawshe', instrumento: 'escala jueces factorial fiabilidad',
}

function puntaje(p: Procedimiento, palabras: string[]): number {
  const titulo = plano(p.titulo), resto = plano([p.menu, p.guia?.para, p.guia?.ejemplo, p.guia?.como].filter(Boolean).join(' '))
  let total = 0
  for (const w of palabras) {
    const opciones = (SINONIMOS[w] ?? w).split(' ')
    const enTitulo = opciones.some((o) => titulo.includes(o)), enResto = opciones.some((o) => resto.includes(o))
    if (!enTitulo && !enResto) return 0          // todas las palabras deben aparecer en algún lado
    total += enTitulo ? 3 : 1
  }
  return total
}

/** El título con lo que va entre paréntesis en gris: así la lista se lee de un vistazo. */
function Titulo({ texto }: { texto: string }) {
  const m = /^(.*?)(\s*\(.*\))$/.exec(texto)
  return m ? <><span>{m[1]}</span><span className="aclaracion">{m[2]}</span>…</> : <>{texto}…</>
}

/**
 * Menú Analizar en un panel ancho: las familias de análisis van en columnas (se ven todas sin desplazarse) y arriba hay
 * un buscador que entiende lo que el usuario quiere hacer («comparar dos grupos», «normalidad», «riesgo»).
 */
export default function MenuAnalizar({ hayDatos, onElegir, ofrecido = () => true, urlInstitucional }: Props) {
  const [busca, setBusca] = useState('')
  const analisis = useMemo(() => PROCEDIMIENTOS.filter((p) => !p.transforma), [])
  const palabras = plano(busca).split(/[^a-z0-9ñ]+/).filter((w) => w.length > 2 && !['para', 'que', 'los', 'las', 'una', 'uno', 'con', 'por', 'como', 'quiero', 'hacer', 'entre', 'del'].includes(w))
  const hallados = palabras.length
    ? analisis.map((p) => ({ p, s: puntaje(p, palabras) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s).map((x) => x.p)
    : []
  const boton = (p: Procedimiento, conDescripcion = false) => {
    const enEdicion = ofrecido(p.clave)
    return (
    <button key={p.clave} className={`menu-item ${conDescripcion ? 'con-descripcion' : ''} ${enEdicion ? '' : 'institucional'}`}
      disabled={!enEdicion || (!hayDatos && !p.sinDatos)} title={enEdicion ? p.guia?.para : 'Disponible en la edición institucional'}
      onClick={() => onElegir(p.clave)}>
      <Titulo texto={p.titulo} />{!enEdicion && <span className="sello-inst">institucional</span>}
      {conDescripcion && p.guia && <span className="descripcion">{p.menu} · {p.guia.para}</span>}
    </button>
    )
  }
  return (
    <div className="menu-analizar">
      <div className="menu-buscador" onClick={(e) => e.stopPropagation()}>
        <input type="text" autoFocus value={busca} onChange={(e) => setBusca(e.target.value)}
          placeholder="¿Qué quiere hacer? Por ejemplo: comparar dos grupos, normalidad, relación entre variables, riesgo…"
          onKeyDown={(e) => { if (e.key === 'Enter' && hallados.length && ofrecido(hallados[0].clave) && (hayDatos || hallados[0].sinDatos)) onElegir(hallados[0].clave) }} />
        {busca && <button className="enlace" onClick={() => setBusca('')}>borrar</button>}
      </div>
      {!hayDatos && <div className="menu-aviso">Abra una base de datos para usar los análisis. Bayes y Montecarlo funcionan sin datos.</div>}
      {urlInstitucional && PROCEDIMIENTOS.some((p) => !ofrecido(p.clave)) && (
        <div className="menu-aviso">Los marcados «institucional» están en la <a href={urlInstitucional} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>edición institucional</a>; esta edición libre trae los del curso básico.</div>
      )}
      {palabras.length > 0 ? (
        <div className="menu-hallados">
          {hallados.length ? hallados.slice(0, 8).map((p) => boton(p, true))
            : <div className="tenue menu-vacio">No encontré un análisis con esas palabras. Pruebe con otras («comparar», «relación», «gráfico», «grupos») o borre la búsqueda para ver todos.</div>}
        </div>
      ) : (
        <div className="menu-columnas">
          {MENUS_ANALIZAR.map((grupo) => (
            <div key={grupo} className="menu-familia">
              <div className="menu-titulo">{grupo}</div>
              {analisis.filter((p) => p.menu === grupo).map((p) => boton(p))}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
