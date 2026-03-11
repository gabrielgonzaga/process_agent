    import os
import sys

# Ensure app is in path
sys.path.append(os.getcwd())

from app.tools.sqlite_governance import SQLiteGovernanceTool

# Ensure we are using the local DB
os.environ["USE_LOCAL_DB"] = "true"
os.environ["SQLITE_DB_PATH"] = "process_agent.db"

def seed():
    print("Seeding Employee Onboarding process...")
    # Initialize tool (creates tables if needed)
    tool = SQLiteGovernanceTool()
    
    process_data = {
        "process": {
            "name": "Employee Onboarding",
            "key": "employee-onboarding",
            "category": "HR",
            "owner_id": "hr-manager",
            "description": "Standard onboarding process for new employees"
        },
        "roles": [
            {"id": "r-hr", "name": "HR Manager", "type": "HUMAN"},
            {"id": "r-it", "name": "IT Support", "type": "HUMAN"},
            {"id": "r-emp", "name": "New Employee", "type": "HUMAN"}
        ],
        "swimlanes": [
            {"id": "sl-hr", "role_id": "r-hr", "order_index": 0},
            {"id": "sl-emp", "role_id": "r-emp", "order_index": 1},
            {"id": "sl-it", "role_id": "r-it", "order_index": 2}
        ],
        "nodes": [
            {"id": "start", "type": "START", "label": "Offer Accepted", "swimlane_id": "sl-hr"},
            {"id": "n1", "type": "USER_TASK", "label": "Prepare Offer Packet", "swimlane_id": "sl-hr"},
            {"id": "n2", "type": "USER_TASK", "label": "Sign Documents", "swimlane_id": "sl-emp"},
            {"id": "n3", "type": "USER_TASK", "label": "Setup IT Accounts", "swimlane_id": "sl-it"},
            {"id": "n4", "type": "USER_TASK", "label": "Welcome Orientation", "swimlane_id": "sl-hr"},
            {"id": "end", "type": "END", "label": "Onboarding Complete", "swimlane_id": "sl-emp"}
        ],
        "transitions": [
            {"from_node_id": "start", "to_node_id": "n1", "label": "Start"},
            {"from_node_id": "n1", "to_node_id": "n2", "label": "Sent to Candidate"},
            {"from_node_id": "n2", "to_node_id": "n3", "label": "Signed"},
            {"from_node_id": "n3", "to_node_id": "n4", "label": "Accounts Ready"},
            {"from_node_id": "n4", "to_node_id": "end", "label": "Done"}
        ]
    }
    
    try:
        success = tool.upsert_process(process_data, reason="Seeding for visualization test")
        if success:
            print("✅ Successfully seeded 'Employee Onboarding' process.")
        else:
            print("❌ Failed to seed process (upsert returned False).")
    except Exception as e:
        print(f"❌ Error seeding process: {e}")

if __name__ == "__main__":
    seed()
