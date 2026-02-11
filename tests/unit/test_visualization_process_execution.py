import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import json
from app.visualization.agent import VisualizationAgent
from app.tools.visualization import VisualizationToolset, ProcessData


class TestVisualizationProcessMap:
    @pytest.fixture
    def agent(self):
        # Mock the model to avoid actual LLM calls
        with patch("app.visualization.agent.VertexGemini") as MockModel:
            mock_instance = MockModel.return_value
            # Ensure the mock behaves like a Pydantic model if needed, 
            # or just rely on the fact that we are patching the class used in default init if we pass None
            # But here we want to pass a specific mock.
            # The error says: Input should be a valid dictionary or instance of BaseLlm
            # So we should probably use a real subclass of BaseLlm but mock its methods, 
            # or rely on the agent's default init by mocking the import.
            
            # Let's try mocking the import in app.visualization.agent
            pass

        # Simpler approach: Create a dummy class inheriting from Model (BaseLlm)
        from google.adk.models import BaseLlm
        from typing import Any, AsyncGenerator

        class MockLlm(BaseLlm):
            model: str = "mock-model"
            
            async def generate_content_async(self, prompt: str, **kwargs) -> str:
                return "Mock response"

            async def generate_content_stream_async(self, prompt: str, **kwargs) -> AsyncGenerator[str, None]:
                yield "Mock response"

            def count_tokens(self, prompt: str) -> int:
                return 10
                
        agent = VisualizationAgent(model=MockLlm())
        return agent

    @pytest.fixture
    def toolset(self):
        return VisualizationToolset()

    def test_render_process_view_schema_validation(self, toolset):
        """Test that the tool wrapper correctly validates Pydantic models."""
        # Create valid process data
        valid_data = {
            "process": {
                "id": "proc-1",
                "name": "Test Process",
                "category": "Test"
            },
            "roles": [{"id": "role-1", "name": "Tester", "type": "Person"}],
            "swimlanes": [{"id": "lane-1", "role_id": "role-1"}],
            "nodes": [
                {"id": "start", "type": "START", "label": "Start", "swimlane_id": "lane-1"},
                {"id": "end", "type": "END", "label": "End", "swimlane_id": "lane-1"}
            ],
            "transitions": [
                {"from_node_id": "start", "to_node_id": "end"}
            ],
            "dependencies": []
        }
        
        # Test the wrapper function directly
        # The toolset exposes tools, we need to find the right one or access the wrapper if possible
        # Since standard ADK tools don't easily expose the raw function, we might need to access the private method
        # But wait, we can just instantiate the Pydantic model to verify schema
        
        process_data_model = ProcessData(**valid_data)
        assert process_data_model.process.id == "proc-1"
        assert process_data_model.nodes[0].id == "start"

        # Test the tool's execution logic (mocking the wrapper call)
        # We need to see if `render_process_view` returns the correct A2UI structure
        result = toolset.render_process_view(valid_data)
        
        assert result["type"] == "process-map"
        assert "props" in result
        assert "data" in result["props"]
        assert result["props"]["data"]["processes"][0]["name"] == "Test Process"

    @pytest.mark.asyncio
    async def test_agent_tool_definition(self, agent):
        """Verify the agent has the visualization tools with correct names."""
        # agent.tools contains the Toolset object
        # We need to get the actual tools from the toolset
        
        all_tool_names = []
        for item in agent.tools:
            if isinstance(item, VisualizationToolset):
                tools = await item.get_tools()
                all_tool_names.extend([t.name for t in tools])
            elif hasattr(item, 'name'):
                all_tool_names.append(item.name)
                
        assert "visualization_to_process_overview" in all_tool_names
        assert "visualization_to_markdown" in all_tool_names
        assert "visualization_to_mermaid" in all_tool_names

    @pytest.mark.asyncio
    async def test_agent_execution_with_runner(self):
        """Test the full agent execution flow using Runner and verifying tool output."""
        from google.adk.runners import Runner
        from google.adk.sessions.in_memory_session_service import InMemorySessionService
        from google.genai import types

        from google.adk.models import LlmResponse
        
        from google.adk.models import LlmResponse, BaseLlm
        from typing import AsyncGenerator
        
        # 1. Setup Mock LLM that returns a tool call
        # We need a proper Pydantic model for the agent
        
        # Define the tool call payload
        process_data = {
            "process": {"id": "proc-runner", "name": "Runner Process", "category": "Test"},
            "roles": [],
            "swimlanes": [],
            "nodes": [],
            "transitions": [],
            "dependencies": []
        }
        
        # Simulate LLM response with tool call
        tool_call = types.Part(
            function_call=types.FunctionCall(
                name="visualization_to_process_overview",
                args={"process_data": process_data, "process_id": "proc-runner"}
            )
        )
        
        async def tool_call_generator():
            yield LlmResponse(
                content=types.Content(role="model", parts=[tool_call])
            )
            
        async def final_response_generator():
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text="Done")])
            )

        # Create a stateful mock LLM
        class MockRunnerLlm(BaseLlm):
            model: str = "mock-runner-model"
            _call_count: int = 0
            
            async def generate_content_async(self, prompt: str, **kwargs) -> AsyncGenerator[LlmResponse, None]:
                if self._call_count == 0:
                    self._call_count += 1
                    async for r in tool_call_generator():
                        yield r
                else:
                    async for r in final_response_generator():
                        yield r

            async def generate_content_stream_async(self, prompt: str, **kwargs) -> AsyncGenerator[str, None]:
                yield "Mock stream response"
                
            def count_tokens(self, prompt: str) -> int:
                return 10

        mock_llm = MockRunnerLlm()
        
        # 2. Initialize Agent and Runner
        # Let's mock the toolset creation in the agent
        with patch("app.visualization.agent.VisualizationToolset") as MockToolsetClass:
            # We want a real toolset but we want to capture the instance or spy on it
            real_toolset = VisualizationToolset()
            
            # Spy on the method we want to verify
            with patch.object(real_toolset, 'render_process_view', wraps=real_toolset.render_process_view) as mock_render:
                MockToolsetClass.return_value = real_toolset
                
                agent = VisualizationAgent(model=mock_llm)
                
                # Verify our mock toolset is used
                assert agent.tools[0] == real_toolset
                
                # 3. Initialize Runner
                session_service = InMemorySessionService()
                runner = Runner(app_name="test_app", agent=agent, session_service=session_service)
                
                # 4. Create Session
                await session_service.create_session(
                    app_name="test_app",
                    user_id="user-1",
                    session_id="session-1"
                )
                
                # 5. Run Agent
                new_message = types.Content(role="user", parts=[types.Part(text="Visualize runner process")])
                
                events = []
                async for event in runner.run_async(
                    user_id="user-1", 
                    session_id="session-1", 
                    new_message=new_message
                ):
                    events.append(event)
                    
                # 6. Verify Tool Execution
                # Verify the tool method was called with our data
                mock_render.assert_called_once()
                
                # Verify the arguments
                call_args = mock_render.call_args
                assert call_args
                args, _ = call_args
                # The first arg should be the dict
                assert args[0]["process"]["id"] == "proc-runner"

    def test_full_tool_execution(self, toolset):
        """Test the actual tool execution with the Pydantic model conversion simulation."""
        # Simulate what the ADK does: parse JSON to Dict -> Validate against Pydantic -> Call function
        
        valid_payload = {
            "process": {
                "id": "p1",
                "name": "Onboarding", 
                "category": "HR"
            },
            "nodes": [],
            "swimlanes": [],
            "transitions": [],
            "dependencies": []
        }
        
        # 1. Validate
        model_instance = ProcessData(**valid_payload)
        
        # 2. Call the wrapper (conceptually)
        # We can't easily call the wrapper closure from outside without digging into the tool object
        # But we can verify `render_process_view` handles valid dicts (returned by model_dump)
        
        output = toolset.render_process_view(model_instance.model_dump())
        
        assert output["type"] == "process-map"
        assert output["props"]["data"]["processes"][0]["id"] == "p1"
