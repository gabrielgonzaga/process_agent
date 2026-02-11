export interface Process {
  id: string;
  name: string;
  process_key: string;
  owner_id: string;
  current_status_code: string;
  description: string;
  category: string;
  created_at: string;
}

export interface ProcessDependency {
  id: string;
  upstream_process_id: string;
  downstream_process_id: string;
  type: string;
  created_at: string;
}

export interface ProcessMapData {
  processes: Process[];
  dependencies: ProcessDependency[];
}

export interface ProcessVersion {
  id: string;
  process_id: string;
  version_num: number;
  status: string;
  created_at: string;
}

export interface Role {
  id: string;
  name: string;
  type: string;
}

export interface Swimlane {
  id: string;
  version_id: string;
  role_id: string;
  lane_order: number;
  created_at: string;
  role_name: string;
  role_type: string;
}

export interface ProcessNode {
  id: string;
  swimlane_id: string;
  type: 'START' | 'END' | 'USER_TASK' | 'GATEWAY' | 'SERVICE_TASK';
  label: string;
  metadata: any;
  created_at: string;
}

export interface ProcessTransition {
  id: string;
  from_node_id: string;
  to_node_id: string;
  label: string | null;
  condition_logic: string | null;
  created_at: string;
}

export interface GraphData {
  swimlanes: Swimlane[];
  nodes: ProcessNode[];
  transitions: ProcessTransition[];
}
