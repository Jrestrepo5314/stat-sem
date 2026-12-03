import type { PaginaFilas, ResumenDataset, Salida, Variable } from './tipos'
import type { Diagnostico } from './sem/revision'

const BASE = '/api'

// Identificador de este navegador: el servidor solo le muestra sus propios conjuntos de datos.
function clienteId(): string {
  try {
    let id = localStorage.getItem('statsem_cliente')
    if (!id) { id = crypto.randomUUID(); localStorage.setItem('statsem_cliente', id) }
    return id
  } catch { return 'anon' }
}
export const CLIENTE = clienteId()

async function pedir<T>(ruta: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(BASE + ruta, { ...init, headers: { ...(init.headers as Record<string, string> | undefined), 'X-Cliente': CLIENTE } })
  if (!r.ok) {
    let detalle = r.statusText
    try { detalle = (await r.json()).detail ?? detalle } catch { /* sin cuerpo JSON */ }
    throw new Error(detalle)
  }
  return r.json() as Promise<T>
}

const json = (cuerpo: unknown, method = 'POST'): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo),
})

export const api = {
  listarDatasets: () => pedir<ResumenDataset[]>('/datasets'),

  subirArchivo(archivo: File) {
    const fd = new FormData()
    fd.append('archivo', archivo)
    return pedir<ResumenDataset>('/datasets', { method: 'POST', body: fd })
  },

  importarURL: (url: string) => pedir<ResumenDataset>('/datasets/importar', json({ url })),

  listarEjemplos: () => pedir<{ clave: string; titulo: string; descripcion: string; modelo: string }[]>('/ejemplos'),

  abrirEjemplo: (clave: string) => pedir<ResumenDataset>(`/datasets/ejemplo/${encodeURIComponent(clave)}`, { method: 'POST' }),

  nuevoDataset: (nombre = 'Sin título') =>
    pedir<ResumenDataset>(`/datasets/nuevo?nombre=${encodeURIComponent(nombre)}`, { method: 'POST' }),

  detalle: (id: string) => pedir<{ resumen: ResumenDataset; variables: Variable[]; peso?: string | null }>(`/datasets/${id}`),

  diagnostico: (id: string) => pedir<Diagnostico>(`/datasets/${id}/diagnostico`),

  borrarDataset: (id: string) => pedir<{ ok: boolean }>(`/datasets/${id}`, { method: 'DELETE' }),

  filas: (id: string, inicio: number, n: number) =>
    pedir<PaginaFilas>(`/datasets/${id}/filas?inicio=${inicio}&n=${n}`),

  editarCelda: (id: string, fila: number, variable: string, valor: unknown) =>
    pedir<{ ok: boolean; n_filas: number }>(`/datasets/${id}/celda`, json({ fila, variable, valor }, 'PUT')),

  guardarVariables: (id: string, variables: Variable[]) =>
    pedir<{ ok: boolean }>(`/datasets/${id}/variables`, json(variables, 'PUT')),

  insertarFila: (id: string, posicion: number) =>
    pedir<{ ok: boolean; n_filas: number }>(`/datasets/${id}/filas/insertar?posicion=${posicion}`, { method: 'POST' }),

  borrarFila: (id: string, posicion: number) =>
    pedir<{ ok: boolean; n_filas: number }>(`/datasets/${id}/filas/${posicion}`, { method: 'DELETE' }),

  analizar: (id: string, procedimiento: string, parametros: Record<string, unknown>) =>
    pedir<Salida>(`/datasets/${id}/analisis/${procedimiento}`, json(parametros)),

  /** Calcular, recodificar, ordenar o seleccionar casos: devuelve la salida y la base que hay que mostrar. */
  transformar: (id: string, accion: string, parametros: Record<string, unknown>) =>
    pedir<{ salida: Salida; dataset_id: string }>(`/datasets/${id}/transformar/${accion}`, json(parametros)),

  /** Bayes y Montecarlo: no usan una base de datos abierta. */
  calcular: (procedimiento: string, parametros: Record<string, unknown>) =>
    pedir<Salida>(`/calculadoras/${procedimiento}`, json(parametros)),

  urlExportar: (id: string, formato: 'sav' | 'csv') =>
    `${BASE}/datasets/${id}/exportar?formato=${formato}&cliente=${encodeURIComponent(CLIENTE)}`,

  /** Biblioteca de ejemplos resueltos: cualquiera la lee; solo el administrador sube y borra. */
  listarResueltos: () => pedir<EjemploResuelto[]>('/resueltos'),
  abrirResuelto: (slug: string) => pedir<ResumenDataset>(`/resueltos/${encodeURIComponent(slug)}/abrir`, { method: 'POST' }),
  urlSolucion: (slug: string) => `${BASE}/resueltos/${encodeURIComponent(slug)}/solucion`,
  urlDatosResuelto: (slug: string) => `${BASE}/resueltos/${encodeURIComponent(slug)}/datos`,
  comprobarClave: (clave: string) => pedir<{ ok: boolean }>('/resueltos/admin', { headers: { 'X-Clave-Admin': clave } }),
  subirResuelto: (clave: string, campos: Record<string, string>, datos: File | null, solucion: File | null) => {
    const fd = new FormData()
    for (const [k, v] of Object.entries(campos)) fd.append(k, v)
    if (datos) fd.append('datos', datos)
    if (solucion) fd.append('solucion', solucion)
    return pedir<EjemploResuelto>('/resueltos', { method: 'POST', body: fd, headers: { 'X-Clave-Admin': clave } })
  },
  borrarResuelto: (clave: string, slug: string) =>
    pedir<{ ok: boolean }>(`/resueltos/${encodeURIComponent(slug)}`, { method: 'DELETE', headers: { 'X-Clave-Admin': clave } }),

  /** Edición que corre (libre o institucional): registro, procedimientos ofrecidos y datos para donar. */
  edicion: () => pedir<Edicion>('/edicion'),
  autorizacion: () => pedir<{ version: string; texto: string }>('/autorizacion'),
  registrar: (correo: string, nombre: string, acepta: boolean) =>
    pedir<{ ok: boolean; baja?: string }>('/registro', json({ correo, nombre, acepta })),
}

export interface EjemploResuelto {
  slug: string
  titulo: string
  descripcion: string
  tema: string
  procedimiento: string          // análisis cuyo cuadro se abre después de cargar la base (opcional)
  modelo: string                 // sintaxis SEM que se deja en el lienzo (opcional)
  parametros: Record<string, unknown>   // valores con que se abre el cuadro del análisis (opcional)
  fecha: string
  tiene_datos: boolean
  tiene_solucion: boolean
  nombre_datos: string
  nombre_solucion: string
}

export interface Edicion {
  edicion: 'libre' | 'institucional'
  registro: boolean
  donacion: { breb: string; titular: string; paypal: string } | null
  permitidos: string[] | null          // null = todos los procedimientos
  url_institucional: string
}

/** ¿Este procedimiento está en la edición que corre? Sin datos de edición todavía, se deja pasar (el servidor decide). */
export const ofrecido = (e: Edicion | null, clave: string) => !e?.permitidos || e.permitidos.includes(clave)
