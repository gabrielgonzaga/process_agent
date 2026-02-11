from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

import logging

logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/agent/query")
@app.post("/agent/query")
async def agent_query(request: dict):
    logger.info(f"Received query: {request}")
    query_text = request.get("query", "").lower()
    
    # Return A2UI Response
    return {
        "text": "Here is the process map you requested:",
        "tool_calls": [
            {
                "name": "render_process_view",
                "args": {
                    "processId": "process-123",
                    "data": {
                        "processes": [
                            {"id": "node-1", "name": "Start", "category": "Operations", "status": "ACTIVE"},
                            {"id": "node-2", "name": "Develop Feature", "category": "IT", "status": "ACTIVE"},
                            {"id": "node-3", "name": "Review Code", "category": "IT", "status": "ACTIVE"},
                            {"id": "node-4", "name": "Deploy", "category": "IT", "status": "ACTIVE"}
                        ],
                        "dependencies": [
                            {"upstream_process_id": "node-1", "downstream_process_id": "node-2"},
                            {"upstream_process_id": "node-2", "downstream_process_id": "node-3"},
                            {"upstream_process_id": "node-3", "downstream_process_id": "node-4"}
                        ]
                    },
                    "graphQuery": {"highlight": "active"}
                }
            }
        ]
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
