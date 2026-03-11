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


# ==============================================================================
# Installation & Setup
# ==============================================================================

# Install dependencies using uv package manager
install:
	@command -v uv >/dev/null 2>&1 || { echo "uv is not installed. Installing uv..."; curl -LsSf https://astral.sh/uv/0.8.13/install.sh | sh; source $HOME/.local/bin/env; }
	uv sync

# ==============================================================================
# Playground Targets
# ==============================================================================

# Launch local dev playground
playground:
	@echo "==============================================================================="
	@echo "| 🚀 Starting your agent playground...                                        |"
	@echo "|                                                                             |"
	@echo "| 💡 Try asking: What's the weather in San Francisco?                         |"
	@echo "|                                                                             |"
	@echo "| 🔍 IMPORTANT: Select the 'app' folder to interact with your agent.          |"
	@echo "==============================================================================="
	uv run adk web . --port 8501 --reload_agents

# ==============================================================================
# Backend Deployment Targets
# ==============================================================================

# Deploy the agent remotely (Standalone - No A2UI)
deploy:
	# Export dependencies to requirements file using pip freeze from .venv
	uv pip freeze | grep -v '^-e' | grep -v 'graphviz' > app/app_utils/.requirements.txt
	@if [ ! -f frontend_url.cfg ]; then echo "Error: frontend_url.cfg not found. Please run 'make deploy-process-frontend' first."; exit 1; fi
	PYTHONPATH=. .venv/bin/python -m app.app_utils.deploy \
		--source-packages=app \
		--entrypoint-module=app.agent_engine \
		--entrypoint-object=agent_engine \
		--requirements-file=app/app_utils/.requirements.txt \
		--display-name="process-architect-agent" \
		--set-env-vars="A2UI_ENABLED=false,USE_LOCAL_DB=false,VISUALIZATION_URL=$$(cat frontend_url.cfg)"


# Deploy the agent remotely (With A2UI)
deploy-a2ui:
	# Export dependencies to requirements file using pip freeze from .venv
	uv pip freeze | grep -v '^-e' | grep -v 'graphviz' > app/app_utils/.requirements.txt
	PYTHONPATH=. .venv/bin/python -m app.app_utils.deploy \
		--source-packages=app \
		--entrypoint-module=app.agent_engine \
		--entrypoint-object=agent_engine \
		--requirements-file=app/app_utils/.requirements.txt \
		--display-name="process-architect-agent-a2ui" \
		--set-env-vars="A2UI_ENABLED=true,USE_LOCAL_DB=false"

# Alias for 'make deploy' for backward compatibility
backend: deploy

# Run unit and integration tests
test:
	uv sync --dev
	uv run pytest tests/unit && uv run pytest tests/integration

# Run code quality checks (codespell, ruff, ty)
lint:
	uv sync --dev --extra lint
	uv run codespell
	uv run ruff check . --diff
	uv run ruff format . --check --diff
	uv run ty check .

# ==============================================================================
# Spanner Infrastructure Management
# ==============================================================================

# Create default (prod) Spanner instance
spanner-create:
	uv run python scripts/manage_spanner.py create

# Cleanup default (prod) Spanner instance
spanner-cleanup:
	uv run python scripts/manage_spanner.py delete

# Create TEST Spanner instance
test-env-create:
	uv run python scripts/manage_spanner.py create --env test

# Cleanup TEST Spanner instance
test-env-cleanup:
	uv run python scripts/manage_spanner.py delete --env test

# ==============================================================================
# Frontend Management
# ==============================================================================

# Run the chat frontend locally
frontend:
	cd frontend/chat && npm install && npm run dev

# Build the chat frontend
frontend-build:
	cd frontend/chat && npm install && npm run build

# Run the process flow visualizer locally
visualizer:
	cd frontend/process-flow-visualizer && npm install && npm run dev

# Build the process flow visualizer
visualizer-build:
	cd frontend/process-flow-visualizer && npm install && npm run build

# Run the process flow visualizer locally via Streamlit
streamlit-visualizer:
	cd frontend/process-flow-visualizer-streamlit-app && uv run streamlit run app.py

# Deploy the Streamlit process flow visualizer to Cloud Run
deploy-process-frontend:
	gcloud run deploy process-flow-visualizer \
		--source frontend/process-flow-visualizer-streamlit-app \
		--region us-central1 \
		--project angular-amp-463817-s7 \
		--format="value(status.url)" > frontend_url.cfg
	@echo "Frontend deployed successfully. URL saved to frontend_url.cfg: $$(cat frontend_url.cfg)"