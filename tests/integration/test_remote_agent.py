import vertexai
import os

AGENT_ENGINE_ID = os.getenv("AGENT_ENGINE_ID")


def test_remote_agent():
    print("Initializing vertexai...")
    vertexai.init()

    client = vertexai.Client()
    print("Getting agent engine instance...")
    agent_engine = client.agent_engines.get(name=AGENT_ENGINE_ID)

    print("Sending query to agent...")
    # The reasoning engine exposes a .query method for ADK agents
    try:
        response = agent_engine.query(input="Can you create a process called 'Buy Groceries'? First, I make a list. Then I go to the store and buy them.")
        print("\n--- AGENT RESPONSE ---")
        print(response)
        print("----------------------\n")
    except Exception as e:
        print(f"Error calling agent: {e}")
