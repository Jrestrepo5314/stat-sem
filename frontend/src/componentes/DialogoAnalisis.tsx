import { useMemo, useState } from 'react'
import { procedimiento, type Campo } from '../procedimientos'
import type { ResumenDataset, Variable } from '../tipos'

interface Props {
  clave: string
  variables: Variable[]
  /** Las otras bases abiertas, para los cuadros que unen dos bases. */
  bases?: ResumenDataset[]
  onEjecutar: (parametros: Record<string, unknown>) => Promise<void>
  onCerrar: () => void
  /** Valores con que se abre el cuadro (los trae un ejemplo resuelto); solo se usan los de campos que existen. */
  iniciales?: Record<string, unknown> | null
}

type Valores = Record<string, unknown>

/** 10,000 es diez mil (coma de miles); 0,5 se entiende como 0.5 por si alguien escribe la coma decimal. */
function aNumero(v: unknown): number {
  const t = String(v ?? '').trim()
  return Number(/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(t) ? t.replace(/,/g, '') : t.replace(',', '.'))
}

function valoresIniciales(campos: Campo[]): Valores {
  const v: Valores = {}
  for (const c of campos) {
    if (c.tipo === 'variables' || c.tipo === 'pares' || c.tipo === 'checks') v[c.clave] = c.porDefecto ?? []
    else if (c.tipo === 'variable') v[c.clave] = null
    else v[c.clave] = c.porDefecto ?? (c.tipo === 'check' ? false : '')   // texto, textolargo, numero y select
  }
  return v
}

/** Cuadro de diálogo al estilo SPSS: lista de variables a la izquierda y campos destino a la derecha. */
export default function DialogoAnalisis({ clave, variables, bases = [], onEjecutar, onCerrar, iniciales }: Props) {
  const proc = useMemo(() => procedimiento(clave), [clave])
  const [valores, setValores] = useState<Valores>(() => {
    const base = valoresIniciales(proc.campos)
    for (const c of proc.campos) if (iniciales && c.clave in iniciales) base[c.clave] = iniciales[c.clave]
    return base
  })
  const [marcadas, setMarcadas] = useState<string[]>([])
  const [parA, setParA] = useState<string | null>(null)
  const [parB, setParB] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const usadas = useMemo(() => {
    const s = new Set<string>()
    for (const c of proc.campos) {
      const v = valores[c.clave]
      if (c.tipo === 'variables') (v as string[]).forEach((x) => s.add(x))
      if (c.tipo === 'variable' && v) s.add(v as string)
    }
    return s
  }, [valores, proc])

  const disponibles = variables.filter((v) => !usadas.has(v.nombre))
  // las calculadoras (Bayes, Montecarlo) no eligen variables: el cuadro ocupa todo el ancho
  const usaVariables = Boolean(proc.transforma) || proc.campos.some((c) => c.tipo === 'variables' || c.tipo === 'variable' || c.tipo === 'pares')
  // en una fórmula, un clic en la variable escribe su nombre al final del texto
  const campoFormula = proc.campos.find((c) => c.tipo === 'textolargo' && (c.clave === 'formula' || c.clave === 'condicion'))

  const pasar = (c: Campo) => {
    let candidatas = marcadas.filter((m) => !usadas.has(m))
    if (c.numerica) {
      const noNum = candidatas.filter((m) => variables.find((v) => v.nombre === m)?.tipo !== 'numerica')
      if (noNum.length) { setError(`Solo admite variables numéricas: ${noNum.join(', ')}`); return }
    }
    if (!candidatas.length) return
    setError(null)
    if (c.tipo === 'variables') {
      setValores({ ...valores, [c.clave]: [...(valores[c.clave] as string[]), ...candidatas] })
    } else if (c.tipo === 'variable') {
      setValores({ ...valores, [c.clave]: candidatas[0] })
    } else if (c.tipo === 'pares') {
      // dos variables marcadas a la vez forman el par de un solo paso; una sola, se va llenando Variable 1 y Variable 2
      if (!parA && !parB && candidatas.length >= 2) setValores({ ...valores, [c.clave]: [...(valores[c.clave] as string[][]), [candidatas[0], candidatas[1]]] })
      else if (!parA) setParA(candidatas[0])
      else if (!parB) setParB(candidatas[0])
      candidatas = candidatas.slice(1)
    }
    setMarcadas([])
  }

  const quitar = (c: Campo, nombre: string) => {
    if (c.tipo === 'variables') setValores({ ...valores, [c.clave]: (valores[c.clave] as string[]).filter((x) => x !== nombre) })
    else setValores({ ...valores, [c.clave]: null })
  }

  const anadirPar = (c: Campo) => {
    if (!parA || !parB) return
    setValores({ ...valores, [c.clave]: [...(valores[c.clave] as string[][]), [parA, parB]] })
    setParA(null); setParB(null)
  }

  const validar = (): string | null => {
    for (const c of proc.campos) {
      const v = valores[c.clave]
      if (!c.requerido) continue
      if ((c.tipo === 'variables' || c.tipo === 'pares') && !(v as unknown[]).length) return `Falta: ${c.etiqueta}`
      if ((c.tipo === 'variable' || c.tipo === 'base') && !v) return `Falta: ${c.etiqueta}`
      if ((c.tipo === 'texto' || c.tipo === 'numero' || c.tipo === 'textolargo') && (v === '' || v === null)) return `Falta: ${c.etiqueta}`
    }
    return null
  }

  const ejecutar = async () => {
    const e = validar()
    if (e) { setError(e); return }
    const params: Valores = {}
    for (const c of proc.campos) {
      const v = valores[c.clave]
      if (c.tipo === 'numero') params[c.clave] = aNumero(v)
      else if (c.tipo === 'variable' && !v) { if (proc.clave === 'ponderar_casos') params[c.clave] = ''; continue }
      else params[c.clave] = v
    }
    setOcupado(true)
    try { await onEjecutar(params); onCerrar() }
    catch (err) { setError((err as Error).message) }
    finally { setOcupado(false) }
  }

  return (
    <div className="modal-fondo" onClick={onCerrar}>
      <div className="modal dialogo-analisis" onClick={(e) => e.stopPropagation()}>
        <h3>{proc.titulo}</h3>
        {proc.guia && (
          <div className="guia-analisis">
            <p><b>Para qué sirve.</b> {proc.guia.para}</p>
            <p><b>Qué poner.</b> {proc.guia.como}</p>
            {proc.guia.ejemplo && <p><b>Ejemplo.</b> {proc.guia.ejemplo}</p>}
            {proc.guia.lectura && <p><b>Cómo leerlo.</b> {proc.guia.lectura}</p>}
          </div>
        )}
        <div className={`dialogo-cuerpo ${usaVariables ? '' : 'sin-variables'}`}>
          {usaVariables && <div className="lista-disponibles">
            <div className="titulo-lista">Variables</div>
            <ul>
              {disponibles.map((v) => (
                <li key={v.nombre} className={marcadas.includes(v.nombre) ? 'marcada' : ''}
                  title={v.etiqueta}
                  onClick={(e) => {
                    if (campoFormula) { const t = String(valores[campoFormula.clave] ?? ''); setValores({ ...valores, [campoFormula.clave]: t + (t && !/[\s(,]$/.test(t) ? ' ' : '') + v.nombre }); return }
                    if (e.ctrlKey || e.metaKey) setMarcadas((m) => (m.includes(v.nombre) ? m.filter((x) => x !== v.nombre) : [...m, v.nombre]))
                    else setMarcadas([v.nombre])
                  }}>
                  <span className={`icono-medida ${v.medida}`} />{v.nombre}{v.etiqueta ? ` — ${v.etiqueta}` : ''}
                </li>
              ))}
            </ul>
            <div className="tenue">{campoFormula ? 'Clic en una variable para escribir su nombre en la fórmula' : 'Ctrl+clic para marcar varias'}</div>
          </div>}
          <div className="campos-destino">
            {proc.campos.map((c) => (
              <div key={c.clave} className="campo">
                {c.tipo !== 'check' && <div className="titulo-lista">{c.etiqueta}{c.requerido ? ' *' : ''}</div>}
                {(c.tipo === 'variables' || c.tipo === 'variable') && (
                  <div className="destino">
                    <button className="flecha" onClick={() => pasar(c)} title="Pasar">→</button>
                    <ul className="caja-destino">
                      {c.tipo === 'variables'
                        ? (valores[c.clave] as string[]).map((n) => <li key={n} onClick={() => quitar(c, n)} title="Clic para quitar">{n}</li>)
                        : valores[c.clave] ? <li onClick={() => quitar(c, valores[c.clave] as string)} title="Clic para quitar">{valores[c.clave] as string}</li> : null}
                    </ul>
                  </div>
                )}
                {c.tipo === 'pares' && <div className="tenue">Marque las dos variables con Ctrl+clic y pulse la flecha. También puede pasarlas una por una y pulsar «Añadir par».</div>}
                {c.tipo === 'pares' && (
                  <div className="destino pares">
                    <button className="flecha" onClick={() => pasar(c)} title="Pasar">→</button>
                    <div>
                      <div className="par-actual">
                        <span>Variable 1: <b>{parA ?? '—'}</b></span>
                        <span>Variable 2: <b>{parB ?? '—'}</b></span>
                        <button onClick={() => anadirPar(c)} disabled={!parA || !parB}>Añadir par</button>
                        <button className="enlace" onClick={() => { setParA(null); setParB(null) }}>limpiar</button>
                      </div>
                      <ul className="caja-destino">
                        {(valores[c.clave] as string[][]).map((p, i) => (
                          <li key={i} onClick={() => setValores({ ...valores, [c.clave]: (valores[c.clave] as string[][]).filter((_, j) => j !== i) })}>
                            Par {i + 1}: {p[0]} – {p[1]}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
                {c.tipo === 'numero' && (
                  <input type="text" value={String(valores[c.clave] ?? '')} onChange={(e) => setValores({ ...valores, [c.clave]: e.target.value })} style={{ width: 120 }} />
                )}
                {c.tipo === 'texto' && (
                  <input type="text" value={String(valores[c.clave] ?? '')} onChange={(e) => setValores({ ...valores, [c.clave]: e.target.value })} style={{ width: 160 }} title={c.ayuda} />
                )}
                {c.tipo === 'textolargo' && (
                  <textarea className="texto-largo" rows={c.filas ?? 8} spellCheck={false} value={String(valores[c.clave] ?? '')}
                    onChange={(e) => setValores({ ...valores, [c.clave]: e.target.value })} />
                )}
                {c.tipo === 'base' && (bases.length ? (
                  <select value={String(valores[c.clave] ?? '')} onChange={(e) => setValores({ ...valores, [c.clave]: e.target.value })}>
                    <option value="">— elija una base abierta —</option>
                    {bases.map((b) => <option key={b.id} value={b.id}>{b.nombre} ({b.n_filas} casos, {b.n_variables} variables)</option>)}
                  </select>
                ) : <div className="salida-texto aviso">No hay otra base abierta. Abra primero el segundo archivo con Archivo → Abrir datos; las dos quedan en la lista de conjuntos abiertos.</div>)}
                {c.tipo === 'select' && (
                  <select value={String(valores[c.clave])} onChange={(e) => setValores({ ...valores, [c.clave]: e.target.value })}>
                    {c.opciones!.map((o) => <option key={o.valor} value={o.valor}>{o.etiqueta}</option>)}
                  </select>
                )}
                {c.tipo === 'check' && (
                  <label className="check"><input type="checkbox" checked={Boolean(valores[c.clave])} onChange={(e) => setValores({ ...valores, [c.clave]: e.target.checked })} /> {c.etiqueta}</label>
                )}
                {c.tipo === 'checks' && (
                  <div className="checks">
                    {c.opciones!.map((o) => {
                      const sel = valores[c.clave] as string[]
                      return (
                        <label key={o.valor} className="check">
                          <input type="checkbox" checked={sel.includes(o.valor)}
                            onChange={(e) => setValores({ ...valores, [c.clave]: e.target.checked ? [...sel, o.valor] : sel.filter((x) => x !== o.valor) })} /> {o.etiqueta}
                        </label>
                      )
                    })}
                  </div>
                )}
                {c.ayuda && c.tipo !== 'texto' && <div className="tenue">{c.ayuda}</div>}
              </div>
            ))}
          </div>
        </div>
        {error && <div className="error-dialogo">{error}</div>}
        <div className="fila-botones">
          <button onClick={() => setValores(valoresIniciales(proc.campos))}>Restablecer</button>
          <button onClick={onCerrar}>Cancelar</button>
          <button className="primario" onClick={ejecutar} disabled={ocupado}>{ocupado ? 'Calculando…' : 'Aceptar'}</button>
        </div>
      </div>
    </div>
  )
}
