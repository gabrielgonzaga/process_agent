**Important!** This project is a proof of concept of how to use AI agents to create and manage business processes, it is not intended for production use. As a demo, it has some public preview features and may not work as expected in all environments, besides some bugs and limitations, including security and performance.

# Enterprise Process Agents

The Enterprise Process Architect Agent is an AI-driven system designed to solve the chronic disconnect between documented procedures and operational reality. 

Unlike static documentation repositories (e.g., outdated wikis or PDFs), this Agent acts as a proactive "Consultant" that interviews business users, structures their workflows into a rigorous standard, and continuously monitors processes for decay.

Its primary goal is to democratize process mapping, allowing any business user to define a workflow naturally, while ensuring the organization maintains a structured, queryable, and governed database of all internal operations.

## Main Objectives

🎯 **Objective 1:** Standardization (The "Pattern" Enforcer)
Business users describe work in different ways. The Agent's first job is normalization.

Action: It intakes unstructured inputs (voice notes, text, interviews) and forces them into a strict schema (SIPOC-based: Suppliers, Inputs, Process, Outputs, Customers).

Outcome: A uniform process_definitions database where every process, from HR to Supply Chain, speaks the same data language.

🧠 **Objective 2:** Automated Visualization & Logic
Documentation that isn't visual is rarely read.

Action: The Agent automatically delegates to the Visualization Agent to generate the visualization of the process or an overview of all processes/governance information.

🛡️ **Objective 3:** Connection to Existing Processes
Once processes are normalized, the Agent understands the existing processes to connect them to the creation/edition of new ones.

Action: It identifies the existing processes and connects them to the creation/edition process.

Outcome: New processes are created with the correct connections to existing processes and existing processes are updated with better definitions.

🛡️ **Objective 4:** Governance & Lifecycle Management
Preventing "documentation rot."

Action: The Agent tracks last_updated_at dates. If a process expires (e.g., > 6 months), the Agent proactively messages the owner to re-validate. It maintains a granular change_log, acting as a "Pull Request" system for business processes. No change happens without an audit trail.

🤖 **Objective 5:** Automation Discovery
Moving from definition to execution.

Action: During the interview, the Agent identifies steps suitable for AI automation (e.g., "I see you copy data from PDF to Excel. An agent could do this.").

Outcome: It flags processes with has_agents = true and tracks the agents_qty, turning the documentation into a roadmap for digital AI transformation.


## Technical Architecture
The system is built on a "Hybrid Intelligence" model:

* Storage: Google Spanner (Structured relational data + JSON documents).
* Logic: LLM (Gemini 3 Flash) with a strict System Prompt to enforce JSON outputs.
* Visualization: Dynamic rendering using A2UI based on database records. (Experimental)

### Agent Hierarchy
The system uses a strict nested delegation pattern to ensure specialized handling of tasks:

1. **Process Architect Agent (Root)**: 
   - Orchestrates the entire lifecycle.
   - Manages Governance (Audit logs in Spanner).
   - Delegates process structuring to the SIPOC Agent.

2. **SIPOC Agent (Sub-agent)**:
   - Specializes in normalizing unstructured input into standard SIPOC format (Suppliers, Inputs, Process, Outputs, Customers).
   - Delegates visualization tasks to the Visualization Agent.

3. **Visualization Agent (Leaf-agent)**:
   - Ensures visual representation matches the defined logic.
   - Has access to different visualization tools (e.g., Mermaid.js, ReactFlow, etc.) to generate the visualization according to the user's needs.

### Schemas

* 01_process_tables.sql: New modular schema including tables for Process, Version, Role, Swimlane, ProcessNode, and ProcessTransition.
* 02_process_changelog.sql: Schema for the process change log (audit trail).


## Quickstart

### 1. Cloud Infrastructure
Ensure you have the necessary Google Cloud resources (Spanner Instance, Database) or use the setup script to create them:

```bash
# Set up Spanner Schema (and create DB if needed) based on artifacts/config.yaml or env vars
uv run python scripts/setup_schema.py
```

### 2. Run the Backend
Start the agent backend which serves the API for the frontend.
```bash
# Starts the ADK Fast API app on port 8000 using the local runner with patches
USE_LOCAL_DB=true uv run python run_local.py
```

> **Note:** We use `run_local.py` instead of `adk run` to apply critical monkeypatches for Pydantic V2 compatibility. See [Architecture Problems](architecture/problems.md) for details.

### 3. Deploy to Agent Engine
To deploy the agent to Vertex AI Agent Engine:

```bash
# Deploy to Agent Engine (uses GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION from .env)
make deploy
```

### 4. Run the Frontend (A2UI = True)
The frontend allows you to visualize and interact with the process maps.

```bash
cd frontend/chat
npm install
npm run dev
```

*(Runs on http://localhost:5173)*

### Features
- **Process Creation**: Create new processes using natural language.
- **Natural Language Query**: Ask "Show me the process map for X".
- **Dynamic Rendering**: The backend constructs an A2UI JSON payload (`type: "process-map"`) which the frontend renders using `ReactFlow`.
- **Interactive Graphs**: Visualizes Nodes (Start, Activities) and Edges (Dependencies) as a layout-aware graph.