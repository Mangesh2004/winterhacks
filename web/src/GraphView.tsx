import { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'
import type { GraphData } from './api'

// Colours match the register's inks (see index.css).
const INK = '#1d1b16'
const NODE: Record<string, { color: string; shape: cytoscape.Css.NodeShape; size: number }> = {
  Circular: { color: INK, shape: 'round-rectangle', size: 22 },
  Event: { color: '#9a5b06', shape: 'ellipse', size: 14 },
  Cohort: { color: '#23417a', shape: 'diamond', size: 16 },
}
const EDGE: Record<string, string> = {
  SUPERSEDES: '#b42318',
  UPDATES: '#b42318',
  CITES: '#23417a',
  ANNOUNCES: '#8a816c',
  APPLIES_TO: '#c9b99a',
}

export function GraphView({ data }: { data: GraphData }) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!ref.current) return
    const cy = cytoscape({
      container: ref.current,
      elements: [...data.nodes, ...data.edges],
      layout: { name: 'cose', animate: false, padding: 24, nodeRepulsion: () => 9000 },
      wheelSensitivity: 0.2,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'font-family': 'Courier Prime, monospace',
            'font-size': 10,
            color: INK,
            'text-wrap': 'wrap',
            'text-max-width': '110px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            'background-color': (n: cytoscape.NodeSingular) => NODE[n.data('kind')]?.color ?? INK,
            shape: (n: cytoscape.NodeSingular) => NODE[n.data('kind')]?.shape ?? 'ellipse',
            width: (n: cytoscape.NodeSingular) => NODE[n.data('kind')]?.size ?? 14,
            height: (n: cytoscape.NodeSingular) => NODE[n.data('kind')]?.size ?? 14,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 1.4,
            'curve-style': 'bezier',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 0.8,
            'line-color': (e: cytoscape.EdgeSingular) => EDGE[e.data('rel')] ?? '#999',
            'target-arrow-color': (e: cytoscape.EdgeSingular) => EDGE[e.data('rel')] ?? '#999',
            'line-style': (e: cytoscape.EdgeSingular) => (e.data('rel') === 'APPLIES_TO' ? 'dashed' : 'solid'),
          },
        },
      ],
    })
    return () => cy.destroy()
  }, [data])

  return (
    <figure className="graph-figure">
      <div ref={ref} className="graph" aria-label="Graph of circulars, the changes they announce, and who they apply to" />
      <figcaption className="legend">
        <span><i className="key sq" /> circular</span>
        <span><i className="key dot" /> change it announces</span>
        <span><i className="key dia" /> course group</span>
        <span><i className="key line red" /> replaces / updates</span>
        <span><i className="key line blue" /> cites</span>
      </figcaption>
    </figure>
  )
}
