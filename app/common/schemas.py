from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field

# --- Pydantic Models for Process Data (SIPOC) ---

class Process(BaseModel):
    id: Optional[str] = Field(None, description="Unique identifier for the process (DB ID)")
    name: str = Field(..., description="Name of the process")
    key: Optional[str] = Field(None, description="Business key of the process (e.g. EMPLOYEE_ONBOARDING)")
    owner_id: Optional[str] = Field(None, description="Owner of the process (e.g. email)")
    category: str = Field(default="Uncategorized", description="Category of the process (e.g., HR, Finance, IT)")
    description: Optional[str] = Field(None, description="Description of the process")
    current_status_code: Optional[str] = Field(None, description="Current status (e.g. BACKLOG, ANALYSIS, VALIDATED)")

class Role(BaseModel):
    id: str = Field(..., description="Unique identifier for the role")
    name: str = Field(..., description="Name of the role")
    type: str = Field(default="HUMAN", description="Type of role (e.g., HUMAN, SYSTEM, AUTOMATED)")

class Swimlane(BaseModel):
    id: str = Field(..., description="Unique identifier for the swimlane")
    role_id: str = Field(..., description="ID of the role associated with this swimlane")
    order_index: int = Field(default=0, description="Visual order of the swimlane")

class Node(BaseModel):
    id: str = Field(..., description="Unique identifier for the node")
    type: str = Field(..., description="Type of node (START, END, USER_TASK, SERVICE_TASK, GATEWAY, etc.)")
    label: str = Field(..., description="Label or name of the node")
    swimlane_id: Optional[str] = Field(None, description="ID of the swimlane this node belongs to")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata for the node")

class Transition(BaseModel):
    from_node_id: str = Field(..., description="ID of the source node")
    to_node_id: str = Field(..., description="ID of the target node")
    label: Optional[str] = Field(None, description="Label for the transition")
    condition_logic: Optional[str] = Field(None, description="Logic/Condition for the transition")

class ProcessDependency(BaseModel):
    upstream_process_id: str
    downstream_process_id: str

class ProcessData(BaseModel):
    process: Optional[Process] = Field(None, description="Metadata about the process")
    roles: List[Role] = Field(default_factory=list, description="List of roles involved")
    swimlanes: List[Swimlane] = Field(default_factory=list, description="List of swimlanes")
    nodes: List[Node] = Field(default_factory=list, description="List of nodes in the process")
    transitions: List[Transition] = Field(default_factory=list, description="List of transitions between nodes")
    dependencies: List[ProcessDependency] = Field(default_factory=list, description="List of dependencies with other processes")
    mermaid_diagram: Optional[str] = Field(None, description="Mermaid.js diagram string (optional)")
