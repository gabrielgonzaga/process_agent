import asyncio
import os
from app.agent_engine import agent_engine
from google.adk.runners import Runner

# Force A2UI disabled and visualization URL
os.environ["A2UI_ENABLED"] = "false"
os.environ["VISUALIZATION_URL"] = "http://localhost:8501"

async def main():
    print("Starting session...")
    session = await agent_engine.async_create_session(user_id="test_user")
    runner = Runner(app=agent_engine)
    
    print("Sending prompt...")
    response = await runner.run_async(
        session=session,
        input="Create a minimal process for making coffee. Then give me the visualization link."
    )
    
    print("-------")
    for event in response.events:
        print(event.text)

if __name__ == "__main__":
    asyncio.run(main())
