import { Process, ProcessVersion, GraphData, ProcessMapData } from '../types';

export async function fetchProcesses(): Promise<Process[]> {
  const res = await fetch('/api/processes');
  if (!res.ok) throw new Error('Failed to fetch processes');
  return res.json();
}

export async function fetchProcessMap(): Promise<ProcessMapData> {
  const res = await fetch('/api/process-map');
  if (!res.ok) throw new Error('Failed to fetch process map');
  return res.json();
}

export async function fetchVersions(processId: number): Promise<ProcessVersion[]> {
  const res = await fetch(`/api/process/${processId}/versions`);
  if (!res.ok) throw new Error('Failed to fetch versions');
  return res.json();
}

export async function fetchGraphData(versionId: number): Promise<GraphData> {
  const res = await fetch(`/api/version/${versionId}/graph`);
  if (!res.ok) throw new Error('Failed to fetch graph data');
  return res.json();
}
