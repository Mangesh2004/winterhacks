import { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'
import type { GraphData } from './api'

const COLORS: Record<string, string> = { Circular: '#1f6feb', Event: '#d4a72c', Cohort: '#8b949e' }
const EDGE_COLORS: Record<string, string> = {
  SUPERSEDES: '#cf222e',
  UPDATES: '#cf222e',
  CITES: '#8250df',
  ANNOUNCES: '#57606a',
  APPLIES_TO: '#afb8c1',
}

export function GraphView({ data }: { data: GraphData }) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!ref.current) return
    const cy = cytoscape({
      container: ref.current,
      elements: [...data.nodes, ...data.edges],
      layout: { name: 'cose', animate: false, padding: 20 },
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'font-size': 9,
            'text-wrap': 'wrap',
            'text-max-width': '90px',
            'background-color': (n: cytoscape.NodeSingular) => COLORS[n.data('kind')] ?? '#999',
            width: 18,
            height: 18,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 1.5,
            'curve-style': 'bezier',
            'target-arrow-shape': 'triangle',
            'line-color': (e: cytoscape.EdgeSingular) => EDGE_COLORS[e.data('rel')] ?? '#999',
            'target-arrow-color': (e: cytoscape.EdgeSingular) => EDGE_COLORS[e.data('rel')] ?? '#999',
            label: 'data(rel)',
            'font-size': 7,
            color: '#57606a',
          },
        },
      ],
    })
    return () => cy.destroy()
  }, [data])

  return (
    <div>
      <div ref={ref} className="graph" aria-label="Graph of circulars, events and courses" />
      <p className="legend">
        <span style={{ color: COLORS.Circular }}>● circular</span>
        <span style={{ color: COLORS.Event }}>● event</span>
        <span style={{ color: COLORS.Cohort }}>● course group</span>
        <span style={{ color: EDGE_COLORS.UPDATES }}>→ updates / supersedes</span>
      </p>
    </div>
  )
}
