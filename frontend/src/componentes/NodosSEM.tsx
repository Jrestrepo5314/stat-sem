import { Handle, Position, type NodeProps } from '@xyflow/react'

// Cuatro lados por nodo, cada uno con conector de salida y de llegada: React Flow busca el conector de origen de una
// flecha solo entre los de salida, así que con uno por lado no se dibujaban las flechas hacia la izquierda o hacia arriba
// (por ejemplo, la de un constructo de orden superior hacia una dimensión situada a su izquierda).
const LADOS = [['t', Position.Top], ['b', Position.Bottom], ['l', Position.Left], ['r', Position.Right]] as const
function Conectores() {
  return (
    <>
      {LADOS.map(([id, lado]) => <Handle key={`${id}d`} id={id} type="target" position={lado} className="conector" />)}
      {LADOS.map(([id, lado]) => <Handle key={`${id}o`} id={id} type="source" position={lado} className="conector" />)}
    </>
  )
}

export function NodoLatente({ data, selected }: NodeProps) {
  return (
    <div className={`nodo-latente ${selected ? 'seleccionado' : ''}`} title="Doble clic para renombrar">
      {String(data.label)}
      <Conectores />
    </div>
  )
}

export function NodoObservada({ data, selected }: NodeProps) {
  return (
    <div className={`nodo-observada ${selected ? 'seleccionado' : ''}`}>
      {String(data.label)}
      <Conectores />
    </div>
  )
}

export const TIPOS_NODO = { latente: NodoLatente, observada: NodoObservada }
