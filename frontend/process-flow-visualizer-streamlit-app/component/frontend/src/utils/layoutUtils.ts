import { Node, Edge, Position } from 'reactflow';
import dagre from 'dagre';
import { forceSimulation, forceLink, forceManyBody, forceCenter, forceCollide } from 'd3-force';

export type LayoutType = 'DAGRE' | 'FORCE' | 'CIRCULAR';

const nodeWidth = 220;
const nodeHeight = 80;

export const getDagreLayout = (nodes: Node[], edges: Edge[]) => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  dagreGraph.setGraph({ rankdir: 'LR', ranksep: 100, nodesep: 50 });

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: nodeWidth, height: nodeHeight });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  return nodes.map((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    return {
      ...node,
      targetPosition: Position.Left,
      sourcePosition: Position.Right,
      position: {
        x: nodeWithPosition.x - nodeWidth / 2,
        y: nodeWithPosition.y - nodeHeight / 2,
      },
    };
  });
};

export const getForceLayout = (nodes: Node[], edges: Edge[]) => {
  // Give nodes a random initial position so they don't all start at (0,0) and collapse
  const simulationNodes = nodes.map((n, i) => ({ 
    ...n, 
    x: n.position.x || (Math.random() - 0.5) * 400, 
    y: n.position.y || (Math.random() - 0.5) * 400 
  }));
  const simulationLinks = edges.map(e => ({ source: e.source, target: e.target }));

  const simulation = forceSimulation(simulationNodes as any)
    .force("link", forceLink(simulationLinks).id((d: any) => d.id).distance(200))
    .force("charge", forceManyBody().strength(-1000))
    .force("center", forceCenter(0, 0))
    .force("collide", forceCollide(150));

  // Run simulation synchronously for a few ticks to get initial stable state
  simulation.tick(300);

  return nodes.map((node, i) => {
    const simNode = simulationNodes[i] as any;
    return {
      ...node,
      position: { x: simNode.x, y: simNode.y },
      targetPosition: Position.Top, 
      sourcePosition: Position.Bottom
    };
  });
};

export const getCircularLayout = (nodes: Node[]) => {
  const radius = nodes.length * 50 + 100;
  return nodes.map((node, i) => {
    const angle = (i / nodes.length) * 2 * Math.PI;
    return {
      ...node,
      position: {
        x: Math.cos(angle) * radius,
        y: Math.sin(angle) * radius,
      },
      targetPosition: Position.Left,
      sourcePosition: Position.Right
    };
  });
};

export const applyLayout = (type: LayoutType, nodes: Node[], edges: Edge[]) => {
  if (nodes.length === 0) return nodes;
  
  switch (type) {
    case 'DAGRE':
      return getDagreLayout(nodes, edges);
    case 'FORCE':
      return getForceLayout(nodes, edges);
    case 'CIRCULAR':
      return getCircularLayout(nodes);
    default:
      return nodes;
  }
};
