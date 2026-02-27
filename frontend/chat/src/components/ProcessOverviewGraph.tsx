import React, { useEffect, useState, useCallback, useMemo } from 'react';
import ReactFlow, {
  Node,
  Edge,
  useNodesState,
  useEdgesState,
  MarkerType,
  Background,
  Controls,
  MiniMap,
  Position,
  NodeMouseHandler,
  Panel
} from 'reactflow';
import dagre from 'dagre';
import { forceSimulation, forceLink, forceManyBody, forceCenter, forceCollide } from 'd3-force';
import 'reactflow/dist/style.css';
import { fetchProcessMap } from '../services/api';
import { Process } from '../types';
import { Settings2, Filter, Layout, RefreshCw } from 'lucide-react';
import { clsx } from 'clsx';

const nodeWidth = 220;
const nodeHeight = 80;

// --- Layout Algorithms ---

const getDagreLayout = (nodes: Node[], edges: Edge[]) => {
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

const getForceLayout = (nodes: Node[], edges: Edge[]) => {
  const simulationNodes = nodes.map(n => ({ ...n, x: n.position.x, y: n.position.y }));
  const simulationLinks = edges.map(e => ({ source: e.source, target: e.target }));

  const simulation = forceSimulation(simulationNodes as any)
    .force("link", forceLink(simulationLinks).id((d: any) => d.id).distance(200))
    .force("charge", forceManyBody().strength(-1000))
    .force("center", forceCenter(0, 0))
    .force("collide", forceCollide(150));

  // Run simulation synchronously for a few ticks to get initial stable state
  // In a real "live" scenario we might want to animate this, but for ReactFlow static view pre-calculation is often easier
  simulation.tick(300);

  return nodes.map((node, i) => {
    const simNode = simulationNodes[i] as any;
    return {
      ...node,
      position: { x: simNode.x, y: simNode.y },
      targetPosition: Position.Top, // Force layout doesn't imply direction, so Top/Bottom often works best or just defaults
      sourcePosition: Position.Bottom
    };
  });
};

const getCircularLayout = (nodes: Node[]) => {
  const radius = nodes.length * 50 + 100;
  return nodes.map((node, i) => {
    const angle = (i / nodes.length) * 2 * Math.PI;
    return {
      ...node,
      position: {
        x: Math.cos(angle) * radius,
        y: Math.sin(angle) * radius,
      },
      targetPosition: Position.Left, // Arbitrary for circular
      sourcePosition: Position.Right
    };
  });
};

// --- Component ---

interface ProcessOverviewGraphProps {
  onProcessSelect: (process: Process) => void;
  selectedProcessId: number | null;
  data?: { processes: Process[], dependencies: any[] };
}

type LayoutType = 'DAGRE' | 'FORCE' | 'CIRCULAR';

export function ProcessOverviewGraph({ onProcessSelect, selectedProcessId, data }: ProcessOverviewGraphProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [processes, setProcesses] = useState<Process[]>([]);
  const [dependencies, setDependencies] = useState<any[]>([]);

  // UI State
  const [layoutType, setLayoutType] = useState<LayoutType>('DAGRE');
  const [selectedCategories, setSelectedCategories] = useState<Set<string>>(new Set());
  const [isFilterOpen, setIsFilterOpen] = useState(false);

  // Load Data (Props or Fetch)
  useEffect(() => {
    if (data) {
      setProcesses(data.processes);
      setDependencies(data.dependencies);
      const categories = new Set(data.processes.map(p => p.category));
      setSelectedCategories(categories);
    } else {
      fetchProcessMap().then((fetchedData) => {
        setProcesses(fetchedData.processes);
        setDependencies(fetchedData.dependencies);
        const categories = new Set(fetchedData.processes.map(p => p.category));
        setSelectedCategories(categories);
      });
    }
  }, [data]);

  // Compute Graph Elements based on filters and layout
  useEffect(() => {
    if (processes.length === 0) return;

    // 1. Filter
    const filteredProcesses = processes.filter(p => selectedCategories.has(p.category));
    const filteredProcessIds = new Set(filteredProcesses.map(p => p.id));

    const filteredDependencies = dependencies.filter(d =>
      filteredProcessIds.has(d.upstream_process_id) && filteredProcessIds.has(d.downstream_process_id)
    );

    // 2. Map to ReactFlow Elements
    const categoryColors: Record<string, string> = {
      'HR': '#dcfce7', 'Finance': '#dbeafe', 'IT': '#f3e8ff', 'Operations': '#ffedd5', 'Uncategorized': '#f1f5f9',
    };
    const categoryBorders: Record<string, string> = {
      'HR': '#16a34a', 'Finance': '#2563eb', 'IT': '#9333ea', 'Operations': '#ea580c', 'Uncategorized': '#64748b',
    };

    let flowNodes: Node[] = filteredProcesses.map((p) => {
      const bg = categoryColors[p.category] || categoryColors['Uncategorized'];
      const border = categoryBorders[p.category] || categoryBorders['Uncategorized'];

      return {
        id: p.id.toString(),
        data: { label: p.name, category: p.category, process: p },
        position: { x: 0, y: 0 }, // Initial position
        style: {
          background: bg,
          border: `2px solid ${border}`,
          borderRadius: '12px',
          width: nodeWidth,
          padding: '12px',
          fontSize: '14px',
          fontWeight: 600,
          color: '#1e293b',
          boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
          cursor: 'pointer',
        },
      };
    });

    const flowEdges: Edge[] = filteredDependencies.map((d) => ({
      id: `e${d.upstream_process_id}-${d.downstream_process_id}`,
      source: d.upstream_process_id.toString(),
      target: d.downstream_process_id.toString(),
      type: 'smoothstep',
      markerEnd: { type: MarkerType.ArrowClosed },
      animated: true,
      style: { stroke: '#94a3b8', strokeWidth: 2 },
    }));

    // 3. Apply Layout
    let layoutedNodes = flowNodes;
    if (layoutType === 'DAGRE') {
      layoutedNodes = getDagreLayout(flowNodes, flowEdges);
    } else if (layoutType === 'FORCE') {
      layoutedNodes = getForceLayout(flowNodes, flowEdges);
    } else if (layoutType === 'CIRCULAR') {
      layoutedNodes = getCircularLayout(flowNodes);
    }

    setNodes(layoutedNodes);
    setEdges(flowEdges);
  }, [processes, dependencies, layoutType, selectedCategories, setNodes, setEdges]);

  // Update selection styling
  useEffect(() => {
    setNodes((nds) =>
      nds.map((node) => {
        const isSelected = node.id === selectedProcessId?.toString();
        return {
          ...node,
          style: {
            ...node.style,
            boxShadow: isSelected ? '0 0 0 4px rgba(59, 130, 246, 0.5)' : '0 4px 6px -1px rgb(0 0 0 / 0.1)',
            transform: isSelected ? 'scale(1.02)' : 'scale(1)',
            transition: 'all 0.2s ease',
          },
        };
      })
    );
  }, [selectedProcessId, setNodes]);

  const onNodeClick: NodeMouseHandler = useCallback((event, node) => {
    onProcessSelect(node.data.process);
  }, [onProcessSelect]);

  const toggleCategory = (cat: string) => {
    const next = new Set(selectedCategories);
    if (next.has(cat)) next.delete(cat);
    else next.add(cat);
    setSelectedCategories(next);
  };

  const allCategories = useMemo(() => Array.from(new Set(processes.map(p => p.category))), [processes]);

  return (
    <div className="flex-1 h-full bg-slate-50 relative">
      <div className="absolute top-4 left-4 z-10 bg-white/90 backdrop-blur p-3 rounded-lg shadow border border-slate-200">
        <h2 className="text-lg font-bold text-slate-800">Enterprise Process Map</h2>
        <p className="text-sm text-slate-500">High-level view of process dependencies</p>
      </div>

      <ReactFlow
        id="overview-graph"
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={onNodeClick}
        fitView
        attributionPosition="bottom-left"
        minZoom={0.1}
      >
        <Controls />
        <MiniMap />
        <Background gap={20} size={1} color="#cbd5e1" />

        <Panel position="top-right" className="flex flex-col gap-2">
          {/* Layout Controls */}
          <div className="bg-white p-2 rounded-lg shadow-md border border-slate-200 flex gap-1">
            <button
              onClick={() => setLayoutType('DAGRE')}
              className={clsx("p-2 rounded hover:bg-slate-100 transition-colors", layoutType === 'DAGRE' && "bg-blue-50 text-blue-600")}
              title="Hierarchical Layout"
            >
              <Layout className="w-5 h-5" />
            </button>
            <button
              onClick={() => setLayoutType('FORCE')}
              className={clsx("p-2 rounded hover:bg-slate-100 transition-colors", layoutType === 'FORCE' && "bg-blue-50 text-blue-600")}
              title="Force Directed Layout"
            >
              <RefreshCw className="w-5 h-5" />
            </button>
            <button
              onClick={() => setLayoutType('CIRCULAR')}
              className={clsx("p-2 rounded hover:bg-slate-100 transition-colors", layoutType === 'CIRCULAR' && "bg-blue-50 text-blue-600")}
              title="Circular Layout"
            >
              <div className="w-5 h-5 border-2 border-current rounded-full" />
            </button>
          </div>

          {/* Filter Menu */}
          <div className="bg-white rounded-lg shadow-md border border-slate-200 overflow-hidden">
            <button
              onClick={() => setIsFilterOpen(!isFilterOpen)}
              className="w-full p-3 flex items-center justify-between hover:bg-slate-50 transition-colors"
            >
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
                <Filter className="w-4 h-4" />
                Filters
              </div>
              <span className="text-xs bg-slate-100 px-2 py-0.5 rounded-full text-slate-600">
                {selectedCategories.size}
              </span>
            </button>

            {isFilterOpen && (
              <div className="p-3 border-t border-slate-100 space-y-2 max-h-60 overflow-y-auto">
                <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Categories</div>
                {allCategories.map(cat => (
                  <label key={cat} className="flex items-center gap-2 text-sm text-slate-600 cursor-pointer hover:text-slate-900">
                    <input
                      type="checkbox"
                      checked={selectedCategories.has(cat)}
                      onChange={() => toggleCategory(cat)}
                      className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                    />
                    {cat}
                  </label>
                ))}
              </div>
            )}
          </div>
        </Panel>
      </ReactFlow>
    </div>
  );
}
