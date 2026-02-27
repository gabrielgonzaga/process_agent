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
  Panel,
  ReactFlowInstance
} from 'reactflow';
import 'reactflow/dist/style.css';
import { fetchProcessMap } from '../services/api';
import { Process } from '../types';
import { Settings2, Filter, Layout, RefreshCw } from 'lucide-react';
import { clsx } from 'clsx';
import { applyLayout, LayoutType } from '../utils/layoutUtils';

const nodeWidth = 220;
const nodeHeight = 80;

// --- Component ---

interface ProcessOverviewGraphProps {
  onProcessSelect: (process: Process) => void;
  selectedProcessId: number | null;
  processes: Process[];
  dependencies: any[];
}

export function ProcessOverviewGraph({ onProcessSelect, selectedProcessId, processes, dependencies }: ProcessOverviewGraphProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  // const [processes, setProcesses] = useState<Process[]>([]); // Access from props
  // const [dependencies, setDependencies] = useState<any[]>([]); // Access from props

  // UI State
  const [layoutType, setLayoutType] = useState<LayoutType>('DAGRE');
  const [selectedCategories, setSelectedCategories] = useState<Set<string>>(new Set());
  const [isFilterOpen, setIsFilterOpen] = useState(false);
  const [rfInstance, setRfInstance] = useState<ReactFlowInstance | null>(null);
  const [layoutTrigger, setLayoutTrigger] = useState(0);

  // Initialize categories ONE-TIME when processes are first loaded to avoid overwriting user clicks
  const [isInitialized, setIsInitialized] = useState(false);
  useEffect(() => {
    if (processes.length > 0 && !isInitialized) {
      const categories = new Set(processes.map(p => p.category));
      setSelectedCategories(categories);
      setIsInitialized(true);
    }
  }, [processes, isInitialized]);

  // Signatures to prevent unnecessary layout recalculations on every Streamlit re-render
  const processesSignature = useMemo(() => JSON.stringify(processes.map(p => ({ id: p.id, cat: p.category }))), [processes]);
  const dependenciesSignature = useMemo(() => JSON.stringify(dependencies), [dependencies]);
  const categoriesSignature = useMemo(() => JSON.stringify(Array.from(selectedCategories).sort()), [selectedCategories]);

  // Compute Graph Elements based on filters
  const { rawNodes, rawEdges } = useMemo(() => {
    if (processes.length === 0) return { rawNodes: [], rawEdges: [] };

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
        position: { x: 0, y: 0 }, // Initial dummy position, overridden by layout
        style: {
          background: bg,
          border: `2px solid ${border}`,
          borderRadius: '12px',
          width: 220,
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

    return { rawNodes: flowNodes, rawEdges: flowEdges };
  }, [processesSignature, dependenciesSignature, categoriesSignature]);

  // Handle explicit layout triggers
  useEffect(() => {
    if (rawNodes.length === 0) return;
    const layoutedNodes = applyLayout(layoutType, rawNodes, rawEdges);
    setNodes(layoutedNodes);
    setEdges(rawEdges);
    setLayoutTrigger(prev => prev + 1);
    // When the layout triggers, optionally fit view
    if (rfInstance) {
      setTimeout(() => rfInstance.fitView({ duration: 800 }), 50);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rawNodes, rawEdges, layoutType, setNodes, setEdges]);

  // Update selection styling
  useEffect(() => {
    const hasSelection = selectedProcessId !== null;

    setNodes((nds) =>
      nds.map((node) => {
        const isSelected = node.id === selectedProcessId?.toString();

        if (isSelected && rfInstance) {
          rfInstance.setCenter(node.position.x + nodeWidth / 2, node.position.y + nodeHeight / 2, { zoom: 1, duration: 800 });
        }

        return {
          ...node,
          style: {
            ...node.style,
            opacity: hasSelection && !isSelected ? 0.3 : 1,
            boxShadow: isSelected ? '0 0 0 4px rgba(59, 130, 246, 0.5)' : '0 4px 6px -1px rgb(0 0 0 / 0.1)',
            transition: 'all 0.2s ease',
          },
        };
      })
    );

    setEdges((eds) =>
      eds.map((edge) => {
        const isConnected = edge.source === selectedProcessId?.toString() || edge.target === selectedProcessId?.toString();
        return {
          ...edge,
          style: {
            ...edge.style,
            opacity: hasSelection && !isConnected ? 0.15 : 1,
            transition: 'opacity 0.2s ease',
          }
        };
      })
    );
  }, [selectedProcessId, setNodes, setEdges, rfInstance, layoutTrigger]);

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
        onInit={setRfInstance}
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
