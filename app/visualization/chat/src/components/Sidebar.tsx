import React, { useEffect, useState } from 'react';
import { Process, ProcessVersion } from '../types';
import { fetchProcesses, fetchVersions } from '../services/api';
import { ChevronRight, Layers, GitBranch, Activity } from 'lucide-react';

interface SidebarProps {
  onSelectVersion: (versionId: number) => void;
}

export function Sidebar({ onSelectVersion }: SidebarProps) {
  const [processes, setProcesses] = useState<Process[]>([]);
  const [selectedProcessId, setSelectedProcessId] = useState<number | null>(null);
  const [versions, setVersions] = useState<ProcessVersion[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<number | null>(null);

  useEffect(() => {
    fetchProcesses().then(setProcesses).catch(console.error);
  }, []);

  useEffect(() => {
    if (selectedProcessId) {
      fetchVersions(selectedProcessId).then(setVersions).catch(console.error);
    } else {
      setVersions([]);
    }
  }, [selectedProcessId]);

  const handleProcessClick = (id: number) => {
    setSelectedProcessId(id);
    setSelectedVersionId(null);
  };

  const handleVersionClick = (v: ProcessVersion) => {
    setSelectedVersionId(v.id);
    onSelectVersion(v.id);
  };

  return (
    <div className="w-64 bg-slate-50 border-r border-slate-200 h-screen flex flex-col">
      <div className="p-4 border-b border-slate-200">
        <h1 className="text-xl font-bold text-slate-800 flex items-center gap-2">
          <Activity className="w-6 h-6 text-blue-600" />
          ProcessViz
        </h1>
      </div>
      
      <div className="flex-1 overflow-y-auto p-4">
        <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Processes</h2>
        <div className="space-y-2">
          {processes.map((p) => (
            <div key={p.id} className="space-y-1">
              <button
                onClick={() => handleProcessClick(p.id)}
                className={`w-full text-left px-3 py-2 rounded-md text-sm font-medium transition-colors flex items-center justify-between ${
                  selectedProcessId === p.id
                    ? 'bg-blue-100 text-blue-700'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <span className="truncate">{p.name}</span>
                {selectedProcessId === p.id && <ChevronRight className="w-4 h-4" />}
              </button>

              {selectedProcessId === p.id && (
                <div className="ml-4 pl-2 border-l-2 border-slate-200 space-y-1 mt-1">
                  {versions.map((v) => (
                    <button
                      key={v.id}
                      onClick={() => handleVersionClick(v)}
                      className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center gap-2 ${
                        selectedVersionId === v.id
                          ? 'bg-slate-200 text-slate-900 font-semibold'
                          : 'text-slate-500 hover:text-slate-900'
                      }`}
                    >
                      <GitBranch className="w-3 h-3" />
                      v{v.version_num} <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-slate-100 border border-slate-300">{v.status}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
      
      <div className="p-4 border-t border-slate-200 text-xs text-slate-400">
        Data source: SQLite (Simulated BQ)
      </div>
    </div>
  );
}
