import React, { useEffect, useState, useCallback } from 'react';
import { Process, ProcessVersion } from '../types';
import { fetchVersions } from '../services/api';
import { ProcessVisualizer } from './ProcessVisualizer';
import { X, GitBranch, Calendar, User, Tag, ArrowLeft } from 'lucide-react';

interface ProcessDetailsSidebarProps {
  process: Process | null;
  onClose: () => void;
}

export function ProcessDetailsSidebar({ process, onClose }: ProcessDetailsSidebarProps) {
  const [versions, setVersions] = useState<ProcessVersion[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<number | null>(null);
  const [width, setWidth] = useState(600);
  const [isResizing, setIsResizing] = useState(false);

  useEffect(() => {
    if (process) {
      fetchVersions(process.id).then((v) => {
        setVersions(v);
        if (v.length > 0) {
          setSelectedVersionId(v[0].id); // Default to latest version
        } else {
          setSelectedVersionId(null);
        }
      }).catch(console.error);
    } else {
      setVersions([]);
      setSelectedVersionId(null);
    }
  }, [process]);

  const startResizing = useCallback(() => {
    setIsResizing(true);
  }, []);

  const stopResizing = useCallback(() => {
    setIsResizing(false);
  }, []);

  const resize = useCallback(
    (mouseMoveEvent: MouseEvent) => {
      if (isResizing) {
        const newWidth = window.innerWidth - mouseMoveEvent.clientX;
        if (newWidth > 400 && newWidth < window.innerWidth - 100) {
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

  if (!process) return null;

  return (
    <div 
      className="h-full bg-white border-l border-slate-200 shadow-xl flex flex-col absolute right-0 top-0 z-20 transition-transform duration-300 ease-in-out"
      style={{ width }}
    >
      {/* Resizer Handle */}
      <div
        className="absolute top-0 left-0 w-1 h-full cursor-col-resize hover:bg-blue-400 transition-colors z-30 group flex items-center justify-center -ml-0.5"
        onMouseDown={startResizing}
      >
        <div className="h-8 w-1 bg-slate-300 rounded-full opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>

      {/* Header */}
      <div className="p-6 border-b border-slate-100 bg-slate-50 relative">
        <button 
          onClick={onClose}
          className="absolute top-6 right-6 p-2 hover:bg-slate-200 rounded-full transition-colors text-slate-400 hover:text-slate-600"
        >
          <X className="w-5 h-5" />
        </button>

        <button 
          onClick={onClose}
          className="flex items-center gap-2 text-slate-500 hover:text-slate-800 mb-4 transition-colors group"
        >
          <ArrowLeft className="w-4 h-4 group-hover:-translate-x-1 transition-transform" />
          <span className="text-sm font-medium">Back to Map</span>
        </button>

        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-blue-100 text-blue-700 border border-blue-200">
              {process.category}
            </span>
            <span className="text-xs text-slate-400 font-mono">{process.process_key}</span>
          </div>
          <h2 className="text-2xl font-bold text-slate-900">{process.name}</h2>
          <p className="text-sm text-slate-500 mt-1">{process.description}</p>
        </div>
      </div>

      {/* Metadata Bar */}
      <div className="px-6 py-3 border-b border-slate-100 flex gap-6 text-xs text-slate-500">
        <div className="flex items-center gap-1.5">
          <User className="w-3.5 h-3.5" />
          <span>Owner: <span className="font-medium text-slate-700">{process.owner_id}</span></span>
        </div>
        <div className="flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5" />
          <span>Created: <span className="font-medium text-slate-700">{new Date(process.created_at).toLocaleDateString()}</span></span>
        </div>
        <div className="flex items-center gap-1.5">
          <Tag className="w-3.5 h-3.5" />
          <span>Status: <span className="font-medium text-green-600">{process.current_status_code}</span></span>
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 flex flex-col min-h-0">
        {/* Version Selector */}
        <div className="px-6 py-4 flex items-center gap-3">
          <label className="text-sm font-medium text-slate-700 flex items-center gap-2">
            <GitBranch className="w-4 h-4" />
            Version:
          </label>
          <select 
            className="flex-1 px-3 py-1.5 bg-white border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            value={selectedVersionId || ''}
            onChange={(e) => setSelectedVersionId(Number(e.target.value))}
            disabled={versions.length === 0}
          >
            {versions.length === 0 && <option>No versions available</option>}
            {versions.map(v => (
              <option key={v.id} value={v.id}>v{v.version_num} - {v.status}</option>
            ))}
          </select>
        </div>

        {/* Graph Container */}
        <div className="flex-1 bg-slate-50 border-t border-slate-200 relative">
          <ProcessVisualizer versionId={selectedVersionId} />
        </div>
      </div>
    </div>
  );
}
