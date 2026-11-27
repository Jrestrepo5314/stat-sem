import { useMemo, useRef } from 'react'
import { Background, Controls, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { exportarPNG, exportarSVG } from '../exportar'
import { disponer } from '../sem/disposicion'
import { aristasDeModelo, etiquetasDeGrafo, modeloDeGrafo, nodosDeModelo } from '../sem/grafo'
import type { BloqueGrafo } from '../tipos'
import { TIPOS_NODO } from './NodosSEM'
import { TIPOS_ARISTA } from './AristasSEM'

/** Diagrama de rutas de un resultado: solo lectura, con los coeficientes estimados. */
export default function DiagramaRutas({ grafo }: { grafo: BloqueGrafo }) {
  const ref = useRef<HTMLDivElement>(null)
  const { nodos, aristas } = useMemo(() => {
    const m = modeloDeGrafo(grafo)
    const pos = disponer(m)
    return { nodos: nodosDeModelo(m, pos), aristas: aristasDeModelo(m, pos, etiquetasDeGrafo(grafo)) }
  }, [grafo])
  const lienzo = () => ref.current?.querySelector('.react-flow') as HTMLElement

  return (
    <div className="diagrama" ref={ref}>
      <ReactFlow defaultNodes={nodos} defaultEdges={aristas} nodeTypes={TIPOS_NODO} edgeTypes={TIPOS_ARISTA} fitView nodesConnectable={false}
        proOptions={{ hideAttribution: true }} minZoom={0.3}>
        <Background gap={16} color="#e4e7eb" />
        <Controls showInteractive={false} />
      </ReactFlow>
      <div className="pie-diagrama">
        <span className="tenue">Óvalo: constructo. Rectángulo: pregunta o variable medida. Flecha gruesa: hipótesis (gris y punteada si no es significativa). * = p &lt; 0.05. Los nodos se pueden arrastrar.</span>
        <span className="espacio" />
        <button onClick={() => exportarPNG(lienzo(), 'diagrama_rutas.png')}>Exportar PNG</button>
        <button onClick={() => exportarSVG(lienzo(), 'diagrama_rutas.svg')}>Exportar SVG</button>
      </div>
    </div>
  )
}
