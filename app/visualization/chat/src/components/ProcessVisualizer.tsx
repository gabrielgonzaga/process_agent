import React, { useEffect, useState, useCallback } from 'react';
import ReactFlow, {
  Node,
  Edge,
  useNodesState,
  useEdgesState,
  MarkerType,
  Background,
  Controls,
  MiniMap,
  Position
} from 'reactflow';
import dagre from 'dagre';
import 'reactflow/dist/style.css';
import { fetchGraphData } from '../services/api';
import { Swimlane } from '../types';

const nodeWidth = 180;
const nodeHeight = 60;

const getLayoutedElements = (nodes: Node[], edges: Edge[], direction = 'LR') => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  dagreGraph.setGraph({ rankdir: direction });

  nodes.forEach((node) => {
    // Adjust size based on type for better layout
    const width = node.type === 'input' || node.type === 'output' ? 60 : nodeWidth;
    const height = node.type === 'input' || node.type === 'output' ? 60 : nodeHeight;
    dagreGraph.setNode(node.id, { width, height });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  nodes.forEach((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    node.targetPosition = direction === 'LR' ? Position.Left : Position.Top;
    node.sourcePosition = direction === 'LR' ? Position.Right : Position.Bottom;

    // Shift to top-left anchor
    const width = node.type === 'input' || node.type === 'output' ? 60 : nodeWidth;
    const height = node.type === 'input' || node.type === 'output' ? 60 : nodeHeight;

    node.position = {
      x: nodeWithPosition.x - width / 2,
      y: nodeWithPosition.y - height / 2,
    };

    return node;
  });

  return { nodes, edges };
};

interface ProcessVisualizerProps {
  versionId: number | null;
}

export function ProcessVisualizer({ versionId }: ProcessVisualizerProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [swimlanes, setSwimlanes] = useState<Swimlane[]>([]);

  useEffect(() => {
    if (!versionId) return;

    fetchGraphData(versionId).then((data) => {
      const { nodes: apiNodes, transitions, swimlanes: apiSwimlanes } = data;
      setSwimlanes(apiSwimlanes);

      // Map roles to colors
      const roleColors: Record<number, string> = {};
      const borderColors: Record<number, string> = {};
      const colors = ['#eff6ff', '#f0fdf4', '#fefce8', '#fef2f2', '#f3e8ff']; // bg-blue-50, green-50, yellow-50, red-50, purple-50
      const borders = ['#3b82f6', '#22c55e', '#eab308', '#ef4444', '#a855f7']; // blue-500, green-500, yellow-500, red-500, purple-500
      
      apiSwimlanes.forEach((sl, index) => {
        roleColors[sl.id] = colors[index % colors.length];
        borderColors[sl.id] = borders[index % borders.length];
      });

      const flowNodes: Node[] = apiNodes.map((n) => {
        const sl = apiSwimlanes.find(s => s.id === n.swimlane_id);
        const bg = sl ? roleColors[sl.id] : '#fff';
        const border = sl ? borderColors[sl.id] : '#777';
        
        let type = 'default';
        let style: React.CSSProperties = { 
            background: bg, 
            border: `1px solid ${border}`, 
            width: 180, 
            borderRadius: '8px',
            padding: '10px',
            fontSize: '12px',
            fontWeight: 500
        };

        if (n.type === 'START') {
          type = 'input';
          style = { ...style, borderRadius: '50%', width: 50, height: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 0 };
        } else if (n.type === 'END') {
          type = 'output';
          style = { ...style, borderRadius: '50%', width: 50, height: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 0, borderWidth: '3px' };
        } else if (n.type === 'GATEWAY') {
           // Diamond shape using CSS clip-path or just a rotated square
           // For simplicity in standard nodes, we'll use a square rotated 45deg, but text needs to be unrotated. 
           // Easier: Just a distinct shape or color. Let's use a distinct border style.
           style = { ...style, borderRadius: '0px', borderStyle: 'dashed', borderWidth: '2px' };
        }

        return {
          id: n.id.toString(),
          type,
          data: { label: n.label },
          position: { x: 0, y: 0 },
          style,
        };
      });

      const flowEdges: Edge[] = transitions.map((t) => ({
        id: t.id.toString(),
        source: t.from_node_id.toString(),
        target: t.to_node_id.toString(),
        label: t.label,
        type: 'smoothstep',
        markerEnd: { type: MarkerType.ArrowClosed },
        animated: true,
        style: { stroke: '#64748b', strokeWidth: 2 },
        labelStyle: { fill: '#64748b', fontWeight: 700 },
      }));

      const { nodes: layoutedNodes, edges: layoutedEdges } = getLayoutedElements(
        flowNodes,
        flowEdges
      );

      setNodes(layoutedNodes);
      setEdges(layoutedEdges);
    });
  }, [versionId, setNodes, setEdges]);

  if (!versionId) {
    return (
      <div className="flex-1 flex items-center justify-center bg-slate-50 text-slate-400">
        <div className="text-center">
            <p className="text-lg font-medium">No Version Selected</p>
            <p className="text-sm">Select a process version from the sidebar to view the flow.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 h-full relative">
      <ReactFlow
        id="detail-graph"
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
        attributionPosition="bottom-right"
      >
        <Controls />
        <MiniMap />
        <Background gap={12} size={1} />
      </ReactFlow>

      {/* Legend */}
      <div className="absolute top-4 right-4 bg-white p-4 rounded-lg shadow-md border border-slate-200 max-w-xs">
        <h3 className="text-xs font-bold text-slate-500 uppercase mb-2">Swimlanes / Roles</h3>
        <div className="space-y-2">
            {swimlanes.map((sl, index) => {
                const colors = ['bg-blue-50 border-blue-500', 'bg-green-50 border-green-500', 'bg-yellow-50 border-yellow-500', 'bg-red-50 border-red-500', 'bg-purple-50 border-purple-500'];
                const colorClass = colors[index % colors.length];
                return (
                    <div key={sl.id} className="flex items-center gap-2">
                        <div className={`w-4 h-4 rounded ${colorClass} border`}></div>
                        <div className="text-xs text-slate-700">
                            <span className="font-semibold">{sl.role_name}</span> 
                            <span className="text-slate-400 ml-1">({sl.role_type})</span>
                        </div>
                    </div>
                )
            })}
        </div>
      </div>
    </div>
  );
}
