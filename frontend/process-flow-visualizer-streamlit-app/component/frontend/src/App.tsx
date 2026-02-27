import { useState, useEffect } from "react"
import {
  Streamlit,
  StreamlitComponentBase,
  withStreamlitConnection,
  ComponentProps
} from "streamlit-component-lib"
import { ProcessOverviewGraph } from "./components/ProcessOverviewGraph"
import { ProcessDetailsSidebar } from "./components/ProcessDetailsSidebar"
import { ProcessTableSidebar } from "./components/ProcessTableSidebar"
import { Process, ProcessMapData, ProcessVersion } from "./types"

// We'll wrap the functional App in a class component or just use the HOC
// But with functional components + HOC, props are passed.

interface Props extends ComponentProps {
  args: {
    data: ProcessMapData | null;
    details?: {
      process: Process;
      versions: ProcessVersion[];
      selectedVersionId: number;
      graphData: any;
    } | null;
  }
}

function App(props: Props) {
  console.log("App component rendering", props);
  const { data, details } = props.args || {};

  const [selectedProcess, setSelectedProcess] = useState<Process | null>(null)
  const [processes, setProcesses] = useState<Process[]>([])

  useEffect(() => {
    Streamlit.setFrameHeight()
  })

  // Sync state from props
  useEffect(() => {
    if (data) {
      setProcesses(data.processes || [])
    }
    if (details) {
      setSelectedProcess(details.process)
    } else {
      setSelectedProcess(null)
    }
  }, [data, details])

  const handleProcessSelect = (process: Process) => {
    console.log("Process selected:", process);
    // Optimistic update
    setSelectedProcess(process)
    // Notify Python
    Streamlit.setComponentValue({ action: "select_process", processId: process.id })
  }

  const handleCloseDetails = () => setSelectedProcess(null);
  const handleVersionSelect = (versionId: number) => {
    Streamlit.setComponentValue({ action: "select_version", versionId });
  }; return (
    <div className="flex w-full bg-slate-50 overflow-hidden relative h-screen">
      <ProcessTableSidebar
        processes={processes}
        selectedProcessId={selectedProcess?.id || null}
        onSelectProcess={handleProcessSelect}
      />

      <ProcessOverviewGraph
        onProcessSelect={handleProcessSelect}
        selectedProcessId={selectedProcess?.id || null}
        processes={processes}
        dependencies={data?.dependencies || []}
      />

      {selectedProcess && details && (
        <ProcessDetailsSidebar
          process={selectedProcess}
          onClose={handleCloseDetails}
          versions={details.versions || []}
          selectedVersionId={details.selectedVersionId}
          onSelectVersion={handleVersionSelect}
          graphData={details.graphData}
        />
      )}
    </div>
  )
}

export default withStreamlitConnection(App)
