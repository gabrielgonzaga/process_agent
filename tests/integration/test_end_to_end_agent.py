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

import os
import uuid
import pytest
import asyncio
import logging
from dotenv import load_dotenv

logging.basicConfig(level=logging.DEBUG)

# Disable metrics to avoid errors
os.environ["GOOGLE_CLOUD_SPANNER_DISABLE_BUILTIN_METRICS"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["USE_LOCAL_DB"] = "false"

from google.cloud import spanner
from app.process_architect.agent import process_architect_agent
from app.common.vertex_gemini import VertexGemini
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types

load_dotenv()


@pytest.mark.integration
def test_end_to_end_agent_flow():
    """
    Full integration test:
    1. Initialize ProcessArchitectAgent with real model.
    2. Send a user request to create a process.
    3. Verify that the agent calls 'upsert_process' and persists data to Spanner.
    """
    asyncio.run(run_async_test())


async def run_async_test():
    
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    instance_id = os.getenv("SPANNER_INSTANCE", "process-agent-instance")
    database_id = os.getenv("SPANNER_DATABASE", "process-architecture")
    
    if not project_id:
        pytest.skip("GOOGLE_CLOUD_PROJECT not set")
    
    # Check for ADC or key
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS") and not os.getenv("adc_setup"):
        # We might have implicit credentials, but it's hard to verify without trying.
        # For now, we assume if project is set we might try, but let's be safe for automated runs.
        # Actually, let's wrap the whole test in a try/except for specific auth errors if we want to be nice.
        pass

    # 1. Setup Unique Test Key
    unique_key = f"E2E_{uuid.uuid4().hex[:8].upper()}"
    process_name = f"End-to-End Test Process {unique_key}"
    
    # 2. Initialize Agent
    model = VertexGemini(
        model="gemini-2.5-flash",
        project=project_id,
        location=location
    )
    # Inject model into the singleton agent (patching it for this test run)
    agent = process_architect_agent
    agent.model = model
    
    # 3. Define the prompt
    prompt_text = (
        f"Create a defined process named '{process_name}' with key '{unique_key}'. "
        "The owner is 'integration.test@codebase.com'. "
        "The process is: "
        "1. Employee submits expense report. "
        "2. Manager approves it. "
        "3. Finance processes payment. "
        "Please structure this for me."
    )
    
    # 4. Initialize Runner
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="test_app",
        agent=agent,
        session_service=session_service
    )
    
    # Create the session first
    await session_service.create_session(
        app_name="test_app",
        user_id="integration_user",
        session_id="integration_session"
    )

    # 5. Run the Agent via Runner (Turn 1: Request)
    print(f"\nSending Prompt: {prompt_text}")
    new_message = types.Content(role="user", parts=[types.Part(text=prompt_text)])
    
    response_text = ""
    async for event in runner.run_async(
        user_id="integration_user",
        session_id="integration_session",
        new_message=new_message
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    response_text += part.text
        await asyncio.sleep(2) # Throttle event loop to avoid rate limits

    
    print(f"\nAgent Final Response (Turn 1): {response_text}")

    # Turn 2: Confirm save
    confirm_text = "Yes, the visualization looks good. Please save it to the database now using the `governance_tool.upsert_process` tool."
    print(f"\nSending Confirmation: {confirm_text}")
    confirm_message = types.Content(role="user", parts=[types.Part(text=confirm_text)])

    confirm_response_text = ""
    async for event in runner.run_async(
        user_id="integration_user",
        session_id="integration_session",
        new_message=confirm_message
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    confirm_response_text += part.text
        await asyncio.sleep(2) # Throttle event loop to avoid rate limits

    print(f"\nAgent Final Response (Turn 2): {confirm_response_text}")
    
    # 6. Verify Spanner Persistence
    spanner_client = spanner.Client(project=project_id)
    instance = spanner_client.instance(instance_id)
    database = instance.database(database_id)
    
    # A. Check Process Table
    # Retry a few times in case of eventual consistency or lag
    rows = []
    
    print(f"Checking Spanner for process_key: {unique_key}")
    
    for _ in range(15):
        with database.snapshot() as snapshot:
            results = snapshot.execute_sql(
                "SELECT id, name, process_key, owner_id FROM process WHERE process_key = @key",
                params={"key": unique_key},
                param_types={"key": spanner.param_types.STRING}
            )
            rows = list(results)
        
        if rows:
            break
        print("Process not found yet, waiting 5 seconds...")
        await asyncio.sleep(5)
        
    assert len(rows) > 0, f"Process with key {unique_key} not found in Spanner"
    row = rows[0]
    # Spanner rows are index-accessible or name-accessible if using dict mappings?
    # Python client returns list/tuple by default unless mapped.
    # index 0=id, 1=name, 2=process_key, 3=owner_id
    
    assert row[1] == process_name
    assert row[3] == "integration.test@codebase.com"
    process_id = row[0]
    
    print(f"Found Process ID: {process_id}")

    # B. Check Swimlanes (implied by roles)
    with database.snapshot() as snapshot:
        results = snapshot.execute_sql(
            """
            SELECT s.id FROM swimlane s
            JOIN process_version pv ON s.version_id = pv.id
            WHERE pv.process_id = @pid
            """,
            params={"pid": process_id},
            param_types={"pid": spanner.param_types.INT64}
        )
        rows_sl = list(results)
    
    assert len(rows_sl) >= 3, f"Expected at least 3 swimlanes (Employee, Manager, Finance), found {len(rows_sl)}"
    
    print("✅ Integration Test Passed: Process persisted correctly in Spanner.")

if __name__ == "__main__":
    test_end_to_end_agent_flow()
