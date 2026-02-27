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
from typing import Dict, Any

class Visualizer:
    @staticmethod
    def generate_mermaid(process_data: Dict[str, Any]) -> str:
        """Converts process data to a Mermaid flowchart."""
        if not process_data:
            return ""
            
        process_info = process_data.get("process", {})
        process_name = process_info.get("name", "ProcessFlow").replace('"', "'")
        safe_name = "".join(c for c in process_name if c.isalnum()) or "Process"
        
        mermaid_lines = ["graph TD", f"    subgraph {safe_name}[\"{process_name}\"]", "    direction TB"]
        
        roles = process_data.get("roles", [])
        role_map = {r["id"]: r["name"] for r in roles}
        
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
            
        # Draw Swimlanes
        for sl in sorted(swimlanes, key=lambda x: x.get("lane_order", 0)):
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
                ntype = n.get("type", "USER_TASK")
                
                # Mermaid shapes
                if ntype in ["START", "END"]:
                    shape_open, shape_close = "((", "))"
                elif "GATEWAY" in ntype:
                    shape_open, shape_close = "{", "}"
                else:
                    shape_open, shape_close = "[", "]"
                
                mermaid_lines.append(f"        {safe_nid}{shape_open}\"{label}\"{shape_close}")
                
            mermaid_lines.append("    end")
            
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

        mermaid_lines.append("    end")
        
        return "\n".join(mermaid_lines)
