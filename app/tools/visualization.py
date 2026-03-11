# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import logging
from typing import Union, Dict, List, Optional, Any
from google.adk.tools import FunctionTool, ToolContext
from google.adk.tools.base_toolset import BaseToolset, ReadonlyContext
from google.adk.tools.base_tool import BaseTool
from pydantic import BaseModel, Field
from app.tools.governance import GovernanceTool

from app.common.schemas import ProcessData, Process, Role, Swimlane, Node, Transition, ProcessDependency
from app.tools.governance import GovernanceTool

logger = logging.getLogger(__name__)

class BasicVisualizationToolset(BaseToolset):
    """
    A Toolset that provides the main visualization tools and a basic link to the standalone visualization app.
    """
    
    def __init__(self, prefix: str = "visualization_"):
        super().__init__()
        self.prefix = prefix
        self.governance_tool = GovernanceTool()

        def list_processes_wrapper(filter_name: Optional[str] = None, tool_context: ToolContext = None) -> List[Dict]:
            """Lists available processes.
            
            Args:
                filter_name: Optional filter to search for processes by name (case-insensitive partial match).
            """
            return self.list_processes(filter_name)
            
        list_processes_wrapper.__name__ = f"{self.prefix}list_processes"

        def to_markdown_wrapper(process_data: ProcessData, tool_context: ToolContext = None) -> str:
            """Converts SIPOC process structured data to Markdown format."""
            proc_dict = process_data.model_dump() if hasattr(process_data, 'model_dump') else process_data
            return self.to_markdown(proc_dict)
        
        to_markdown_wrapper.__name__ = f"{self.prefix}to_markdown"

        def to_mermaid_wrapper(process_data: ProcessData, tool_context: ToolContext = None) -> str:
            """Converts SIPOC process structured data to Mermaid flowchart format."""
            proc_dict = process_data.model_dump() if hasattr(process_data, 'model_dump') else process_data
            return self.to_mermaid(proc_dict)
            
        to_mermaid_wrapper.__name__ = f"{self.prefix}to_mermaid"

        def to_process_view_wrapper(
            process_id: str, 
            tool_context: ToolContext = None
        ) -> str:
            """ Gets the link to the standalone visualization dashboard for a process.
            
            Args:
                process_id: The exact numerical ID of the process to fetch/show (e.g., '793069672991153140'). Do not use the process key or name.
            """
            import os
            base_url = os.environ.get("VISUALIZATION_URL", "http://localhost:8501")
            
            # Ensure we're using the numeric ID in case the LLM passed a key or name
            if not str(process_id).isdigit():
                found_processes = self.list_processes(process_id)
                if found_processes:
                    process_id = str(found_processes[0].get("id", process_id))

            return f"Visualization available at: {base_url}?process_id={process_id}"

        to_process_view_wrapper.__name__ = f"{self.prefix}to_process_view"
        
        self._list_processes_tool = FunctionTool(func=list_processes_wrapper)
        self._to_markdown_tool = FunctionTool(func=to_markdown_wrapper)
        self._to_mermaid_tool = FunctionTool(func=to_mermaid_wrapper)
        self._to_process_view_tool = FunctionTool(func=to_process_view_wrapper)

    async def get_tools(self, readonly_context: Optional[ReadonlyContext] = None) -> List[BaseTool]:
        return [self._list_processes_tool, self._to_markdown_tool, self._to_mermaid_tool, self._to_process_view_tool]
        
    async def close(self) -> None:
        pass

    def list_processes(self, filter_name: Optional[str] = None) -> List[Dict]:
        """
        Lists available processes using the GovernanceTool.
        
        Args:
            filter_name: Optional filter to search for processes by name (case-insensitive partial match).
            
        Returns:
            List of dicts with id, name, key, owner_id.
        """
        return self.governance_tool.find_process(filter_name)

    def to_markdown(self, process_data: Dict) -> str:
        """ Converts process data to a Markdown representation.
        """
        # Logic remains the same, assuming valid dict structure
        # ... (Implementation omitted for brevity as it's just processing the dict)
        # Re-implementing essentially the same logic but safely
        
        process_info = process_data.get("process") or {}
        if isinstance(process_info, list): process_info = process_info[0] if process_info else {}
            
        process_name = process_info.get("name", "Unknown Process")
        owner = process_info.get("owner_id", "N/A")
        
        md_lines = [
            f"# Process: {process_name}",
            f"**Owner:** {owner}",
            "",
            "## Roles",
            "| ID | Name | Type |",
            "|----|------|------|",
        ]
        
        roles = process_data.get("roles", [])
        role_map = {r.get("id"): r.get("name") for r in roles}
        
        for r in roles:
            md_lines.append(f"| {r.get('id')} | {r.get('name')} | {r.get('type')} |")
            
        md_lines.extend([
            "",
            "## Process Logic",
        ])
        
        swimlanes = process_data.get("swimlanes", [])
        nodes = process_data.get("nodes", [])
        
        # Group nodes by swimlane
        nodes_by_lane = {}
        for n in nodes:
            lid = n.get("swimlane_id")
            if lid not in nodes_by_lane:
                nodes_by_lane[lid] = []
            nodes_by_lane[lid].append(n)
            
        for sl in sorted(swimlanes, key=lambda x: x.get("order_index", 0)):
            role_name = role_map.get(sl.get("role_id"), "Unknown Role")
            md_lines.append(f"\n### Swimlane: {role_name}")
            
            lane_nodes = nodes_by_lane.get(sl.get("id"), [])
            if not lane_nodes:
                 md_lines.append("_No tasks_")
            else:
                 md_lines.append("| Node Type | Label |")
                 md_lines.append("|-----------|-------|")
                 for n in lane_nodes:
                     md_lines.append(f"| {n.get('type')} | {n.get('label')} |")

        return "\n".join(md_lines)

    def to_mermaid(self, process_data: Dict) -> str:
        """ Converts process data to a Mermaid flowchart.
        """
        process_info = process_data.get("process") or {}
        if isinstance(process_info, list): process_info = process_info[0] if process_info else {}
            
        process_name = process_info.get("name", "ProcessFlow").replace('"', "'")
        safe_name = "".join(c for c in process_name if c.isalnum()) or "Process"
        
        mermaid_lines = ["graph TD", f"    subgraph {safe_name}[\"{process_name}\"]", "    direction TB"]
        
        roles = process_data.get("roles", [])
        role_map = {r.get("id"): r.get("name") for r in roles}
        
        swimlanes = process_data.get("swimlanes", [])
        nodes = process_data.get("nodes", [])
        transitions = process_data.get("transitions", [])
        
        # Group nodes by swimlane
        nodes_by_lane = {}
        for n in nodes:
            lid = n.get("swimlane_id")
            if lid not in nodes_by_lane:
                nodes_by_lane[lid] = []
            nodes_by_lane[lid].append(n)
            
        # Draw Swimlanes (Subgraphs)
        for sl in sorted(swimlanes, key=lambda x: x.get("order_index", 0)):
            sl_id = sl.get("id")
            safe_sl_id = f"sl_{sl_id}".replace("-", "_")
            role_name = role_map.get(sl.get("role_id"), "Role").replace('"', "'")
            
            mermaid_lines.append(f"    subgraph {safe_sl_id}[\"{role_name}\"]")
            mermaid_lines.append("    direction TB")
            
            lane_nodes = nodes_by_lane.get(sl_id, [])
            for n in lane_nodes:
                nid = n.get("id")
                safe_nid = f"n_{nid}".replace("-", "_")
                label = n.get("label", "Node").replace('"', "'")
                ntype = n.get("type")
                if not ntype:
                    ntype = "USER_TASK"
                
                # Mermaid shapes
                if ntype == "START" or ntype == "END":
                    shape_open, shape_close = "((", "))"
                elif "GATEWAY" in ntype:
                    shape_open, shape_close = "{", "}"
                else:
                    shape_open, shape_close = "[", "]"
                
                mermaid_lines.append(f"        {safe_nid}{shape_open}\"{label}\"{shape_close}")
                
            mermaid_lines.append("    end") # End swimlane
            
        # Draw Transitions
        for t in transitions:
            from_id = t.get("from_node_id")
            to_id = t.get("to_node_id")
            label = t.get("label")
            
            if from_id and to_id:
                safe_from = f"n_{from_id}".replace("-", "_")
                safe_to = f"n_{to_id}".replace("-", "_")
                
                arrow = "-->"
                if label:
                    arrow = f"-- \"{label}\" -->"
                
                mermaid_lines.append(f"    {safe_from} {arrow} {safe_to}")

        mermaid_lines.append("    end") # End main graph
        
        return "```mermaid\n" + "\n".join(mermaid_lines) + "\n```"

class A2UIVisualizationToolset(BasicVisualizationToolset):
    """
    A Toolset that provides tools to visualize structured process data (SIPOC) in different formats (A2UI payload).
    """
    
    def __init__(self, prefix: str = "visualization_"):
        super().__init__(prefix)

        def to_process_overview_wrapper(
            process_data: Optional[ProcessData] = None, 
            process_id: Optional[str] = None, 
            graph_query: Optional[dict] = None,
            tool_context: ToolContext = None
        ) -> str:
            """ Generates a high-level visual overview of a process. This tool renders a graphical node-edge diagram.
            
            Args:
                process_data: The full process data structure (optional).
                process_id: The ID of the process to fetch/show (optional).
                graph_query: Filter/Highlighted nodes query.
                tool_context: Context for tool execution (injected automatically).
            """
            logger.debug(f"VisualizationWrapper called with process_data: {process_data}")
            
            # Convert Pydantic model to dict if present
            if process_data:
                proc_dict = process_data.model_dump() if hasattr(process_data, 'model_dump') else process_data
            else:
                proc_dict = None

            res = self.render_process_view(proc_dict, process_id, graph_query)
            return json.dumps(res)

        to_process_overview_wrapper.__name__ = f"{self.prefix}to_process_overview"
        
        self._to_process_overview_tool = FunctionTool(func=to_process_overview_wrapper)

    async def get_tools(self, readonly_context: Optional[ReadonlyContext] = None) -> List[BaseTool]:
        base_tools = await super().get_tools(readonly_context)
        return base_tools + [self._to_process_overview_tool]

    def render_process_view(self, process_data: Optional[Dict] = None, process_id: Optional[str] = None, graph_query: Optional[Dict] = None) -> Dict:
        """
        Constructs the A2UI JSON payload for a process map.
        """
        props = {}
        if process_id:
            props["processId"] = process_id

        if not process_data:
            process_data = self.governance_tool.get_process(process_id)

        # Flatten process if it's a list (should be a dict from Process model)
        # But just in case
        proc_val = process_data.get("process", {})
        if isinstance(proc_val, dict):
            proc_val = [proc_val]
        
        props["data"] = {
            "processes": proc_val, 
            "dependencies": process_data.get("dependencies", [])
        }
            
        if graph_query:
            props["graphQuery"] = graph_query

        return {
            "type": "process-map",
            "props": props
        }


