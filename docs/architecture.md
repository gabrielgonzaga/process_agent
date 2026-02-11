# Process Agent Architecture

## 1. Overview
The Process Architect Agent acts as a proactive consultant to structure, visualize, and govern business processes. This document defines the technical architecture, adhering to the requirements of using the Agent Development Kit (ADK), publishing to Agent Engine, and following Test Driven Development (TDD).

## 2. Code Architecture (ADK)
The project follows the standard ADK agent structure to ensure compatibility with Agent Engine.
One module per agent is used to allow future scalability.

### Key Components

*   **Process Architect Agent (`agent/process_architect/agent.py`)**: Root orchestrator. Manages governance and delegates to other agents.
*   **SIPOC Agent (`agent/sipoc/agent.py`)**: Sub-agent responsible for normalizing unstructured text into SIPOC JSON.
*   **Visualization Agent (`agent/visualization/agent.py`)**: Leaf-agent responsible for generating visualizations.
*   **Common Utilities (`agent/common/`)**: Shared components like `VertexGemini` wrapper
*   **Tools**:
    *   `GovernanceTool`: Handles Spanner operations (audit logging).
    *   `VisualizationToolset`: Handles visualization operations.

## 3. Agent Engine Publication
Agents developed with ADK are packaged and published to the Agent Engine using the ADK CLI and a deployment configuration.

*   **Configuration**: `config/deployment.yaml` will define the agent's metadata, required capabilities (permissions), and resource limits.
*   **Versioning**: Semantic versioning will be used for agent releases.
*   **CI/CD**: A pipeline (e.g., GitHub Actions) can be set up to run tests and, upon success, publish the agent using `adk publish`.

## 4. TDD Strategy
We will use `pytest` as the testing framework. Development will proceed by writing tests *before* implementation for each module.

### Module 1: Agent Core (`agent/process_architect/agent.py`)
*   **Goal**: Ensure root agent initializes, manages governance, and delegates correctly.
*   **Tests (`tests/unit/test_process_architect_agent.py`)**:
    1.  `test_initialization`: Verify agent loads with `gemini-2.5-flash`.
    2.  `test_delegation`: Verify it delegates to SIPOC Agent.
    3.  `test_governance_tool`: Ensure GovernanceTool is registered.

### Module 2: SIPOC Agent (`agent/sipoc/agent.py`)
*   **Goal**: Normalize unstructured text into structured SIPOC JSON.
*   **Tests (`tests/unit/test_sipoc_agent.py`)**:
    1.  `test_normalize_valid_input`: Inputting a clear process description returns a valid JSON matching the schema.
    2.  `test_delegation`: Verify it delegates to Mermaid Agent for visualization.

### Module 3: Visualization Agent (`agent/visualization/agent.py`)
*   **Goal**: Generate visualizations for the process.
*   **Tests (`tests/unit/test_visualization_agent.py`)**:
    1.  `test_generate_simple_flow`: Convert a linear 3-step process into correct Mermaid syntax.
    2.  `test_invalid_step_data`: Graceful failure when step data is malformed.

### Module 4: Governance & Storage (`agent/process_architect/tools/governance.py`)
*   **Goal**: Interact with database for storage and changelogs.
*   **Tests (`tests/unit/test_governance.py`)**:
    1.  `test_format_changelog_entry`: Verify that a change request is correctly formatted for the `process_changelog` table.
    2.  `test_expiry_check`: Given a list of processes with dates, correctly identify those `last_updated_at > 6 months`.
