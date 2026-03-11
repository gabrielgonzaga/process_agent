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

import unittest
import asyncio
from app.tools.visualization import A2UIVisualizationToolset as VisualizationToolset

class TestVisualizationToolset(unittest.TestCase):
    def setUp(self):
        self.toolset = VisualizationToolset()
        self.sample_data = {
            "process": {
                "name": "Test Process", 
                "key": "TEST", 
                "owner_id": "Owner N2"
            },
            "roles": [
                {"id": "r1", "name": "Employee", "type": "HUMAN"}
            ],
            "swimlanes": [
                {"id": "sl1", "role_id": "r1", "order_index": 0}
            ],
            "nodes": [
                {"id": "n1", "swimlane_id": "sl1", "type": "START", "label": "Start"},
                {"id": "n2", "swimlane_id": "sl1", "type": "USER_TASK", "label": "Work"}
            ],
            "transitions": [
                {"from_node_id": "n1", "to_node_id": "n2"}
            ]
        }

    def test_to_markdown(self):
        md = self.toolset.to_markdown(self.sample_data)
        self.assertIn("# Process: Test Process", md)
        self.assertIn("**Owner:** Owner N2", md)
        self.assertIn("| r1 | Employee | HUMAN |", md)
        self.assertIn("### Swimlane: Employee", md)
        self.assertIn("| START | Start |", md)
        self.assertIn("| USER_TASK | Work |", md)

    def test_to_mermaid(self):
        mermaid = self.toolset.to_mermaid(self.sample_data)
        self.assertIn("graph TD", mermaid)
        self.assertIn('subgraph TestProcess["Test Process"]', mermaid)
        self.assertIn('subgraph sl_sl1["Employee"]', mermaid)
        self.assertIn('n_n1(("Start"))', mermaid)
        self.assertIn('n_n2["Work"]', mermaid)
        self.assertIn('n_n1 --> n_n2', mermaid)
        
    def test_get_tools(self):
        async def run_test():
            tools = await self.toolset.get_tools()
            self.assertEqual(len(tools), 5)
            names = [t.name for t in tools]
            self.assertIn("visualization_to_markdown", names)
            self.assertIn("visualization_to_mermaid", names)
            self.assertIn("visualization_to_process_overview", names)
            self.assertIn("visualization_to_process_view", names)
            self.assertIn("visualization_list_processes", names)
        
        asyncio.run(run_test())


if __name__ == '__main__':
    unittest.main()
