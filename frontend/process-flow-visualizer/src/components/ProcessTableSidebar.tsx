import React, { useMemo, useState, useCallback, useEffect } from 'react';
import { Process } from '../types';
import { Search, Filter, MoreHorizontal, GripVertical } from 'lucide-react';

interface ProcessTableSidebarProps {
  processes: Process[];
  selectedProcessId: number | null;
  onSelectProcess: (process: Process) => void;
}

export function ProcessTableSidebar({ processes, selectedProcessId, onSelectProcess }: ProcessTableSidebarProps) {
  const [searchTerm, setSearchTerm] = React.useState('');
  const [width, setWidth] = useState(320);
  const [isResizing, setIsResizing] = useState(false);

  const startResizing = useCallback(() => {
    setIsResizing(true);
  }, []);

  const stopResizing = useCallback(() => {
    setIsResizing(false);
  }, []);

  const resize = useCallback(
    (mouseMoveEvent: MouseEvent) => {
      if (isResizing) {
        const newWidth = mouseMoveEvent.clientX;
        if (newWidth > 240 && newWidth < 600) {
          setWidth(newWidth);
        }
      }
    },
    [isResizing]
  );

  useEffect(() => {
    window.addEventListener("mousemove", resize);
    window.addEventListener("mouseup", stopResizing);
    return () => {
      window.removeEventListener("mousemove", resize);
      window.removeEventListener("mouseup", stopResizing);
    };
  }, [resize, stopResizing]);

  useEffect(() => {
    if (isResizing) {
      document.body.style.cursor = 'col-resize';
      document.body.style.userSelect = 'none';
    } else {
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    }
  }, [isResizing]);

  const filteredProcesses = useMemo(() => {
    return processes.filter(p => 
      p.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      p.process_key.toLowerCase().includes(searchTerm.toLowerCase()) ||
      p.category.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [processes, searchTerm]);

  return (
    <div 
      className="h-full bg-white border-r border-slate-200 flex flex-col shadow-sm z-10 relative flex-shrink-0"
      style={{ width }}
    >
      <div className="p-4 border-b border-slate-100">
        <h2 className="text-lg font-bold text-slate-800 mb-1">Process Directory</h2>
        <p className="text-xs text-slate-500">Overview of all registered macro processes</p>
      </div>

      <div className="p-3 border-b border-slate-100 bg-slate-50/50">
        <div className="relative">
          <Search className="absolute left-2.5 top-2.5 w-4 h-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search processes..."
            className="w-full pl-9 pr-3 py-2 bg-white border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <table className="w-full text-left border-collapse">
          <thead className="bg-slate-50 sticky top-0 z-10">
            <tr>
              <th className="px-4 py-2 text-xs font-semibold text-slate-500 uppercase tracking-wider border-b border-slate-200">Name</th>
              <th className="px-4 py-2 text-xs font-semibold text-slate-500 uppercase tracking-wider border-b border-slate-200">Category</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filteredProcesses.map((process) => (
              <tr 
                key={process.id}
                onClick={() => onSelectProcess(process)}
                className={`cursor-pointer transition-colors hover:bg-slate-50 ${
                  selectedProcessId === process.id ? 'bg-blue-50 hover:bg-blue-50' : ''
                }`}
              >
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-700 text-sm">{process.name}</div>
                  <div className="text-xs text-slate-400 font-mono mt-0.5">{process.process_key}</div>
                </td>
                <td className="px-4 py-3">
                  <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium border ${
                    selectedProcessId === process.id ? 'bg-blue-100 text-blue-700 border-blue-200' : 'bg-slate-100 text-slate-600 border-slate-200'
                  }`}>
                    {process.category}
                  </span>
                </td>
              </tr>
            ))}
            {filteredProcesses.length === 0 && (
              <tr>
                <td colSpan={2} className="px-4 py-8 text-center text-sm text-slate-400">
                  No processes found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="p-3 border-t border-slate-200 bg-slate-50 text-xs text-slate-500 flex justify-between items-center">
        <span>{filteredProcesses.length} Processes</span>
        <button className="p-1 hover:bg-slate-200 rounded">
          <MoreHorizontal className="w-4 h-4" />
        </button>
      </div>

      {/* Resizer Handle */}
      <div
        className="absolute top-0 right-0 w-1 h-full cursor-col-resize hover:bg-blue-400 transition-colors z-20 group flex items-center justify-center"
        onMouseDown={startResizing}
      >
        <div className="h-8 w-1 bg-slate-300 rounded-full opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>
    </div>
  );
}
