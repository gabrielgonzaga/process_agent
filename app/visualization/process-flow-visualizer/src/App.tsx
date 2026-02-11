import { useState, useEffect } from 'react';
import { ProcessOverviewGraph } from './components/ProcessOverviewGraph';
import { ProcessDetailsSidebar } from './components/ProcessDetailsSidebar';
import { ProcessTableSidebar } from './components/ProcessTableSidebar';
import { Process } from './types';
import { fetchProcesses } from './services/api';

export default function App() {
  const [selectedProcess, setSelectedProcess] = useState<Process | null>(null);
  const [processes, setProcesses] = useState<Process[]>([]);

  useEffect(() => {
    fetchProcesses().then(setProcesses).catch(console.error);
  }, []);

  return (
    <div className="flex h-screen w-screen bg-slate-50 overflow-hidden relative">
      <ProcessTableSidebar 
        processes={processes}
        selectedProcessId={selectedProcess?.id || null}
        onSelectProcess={setSelectedProcess}
      />

      <ProcessOverviewGraph 
        onProcessSelect={setSelectedProcess} 
        selectedProcessId={selectedProcess?.id || null}
      />
      
      {selectedProcess && (
        <ProcessDetailsSidebar 
          process={selectedProcess} 
          onClose={() => setSelectedProcess(null)} 
        />
      )}
    </div>
  );
}
