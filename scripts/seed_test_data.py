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

import uuid
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app.tools.governance import GovernanceTool

def seed_data():
    print("🌱 Seeding Test Data via GovernanceTool...")
    
    # Initialize GovernanceTool (handles Spanner/SQLite based on env)
    gov_tool = GovernanceTool()
    
    # Define Process Data
    pid = str(uuid.uuid4())
    process_data = {
        "process": {
            "key": "FE_TEST_001",
            "name": "Frontend Activities Test",
            "owner_id": "tester@example.com",
            "category": "IT",
            "current_status_code": "ACTIVE"
        },
        "roles": [
            {"id": "role-1", "name": "Test User", "type": "HUMAN"}
        ],
        "swimlanes": [
            {"id": "lane-1", "role_id": "role-1", "order_index": 1}
        ],
        "nodes": [
            {
                "id": "node-1", "swimlane_id": "lane-1", 
                "type": "START", "label": "Start Test", 
                "metadata": {}
            },
            {
                "id": "node-2", "swimlane_id": "lane-1", 
                "type": "USER_TASK", "label": "Verify Details", 
                "metadata": {}
            }
        ],
        "transitions": [
            {
                "from_node_id": "node-1", 
                "to_node_id": "node-2", 
                "label": "Next"
            }
        ]
    }

    # Upsert Process
    success = gov_tool.upsert_process(process_data, reason="Seeding Test Data")
    
    if success:
        print(f"✅ Successfully seeded process: {process_data['process']['name']}")
    else:
        print("❌ Failed to seed process.")

if __name__ == "__main__":
    seed_data()

