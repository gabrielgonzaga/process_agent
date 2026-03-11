import google.auth
from google.auth.transport.requests import Request
import requests
import json
import sys

def main():
    try:
        credentials, project_id = google.auth.default()
        credentials.refresh(Request())
    except Exception as e:
        print(f"Error getting credentials: {e}")
        sys.exit(1)

    project_id = "angular-amp-463817-s7"
    app_id = "gemini-enterprise-17623697_1762369781698"
    endpoint = f"https://global-discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/global/collections/default_collection/engines/{app_id}/assistants/default_assistant/agents"

    reasoning_engine_id = "projects/112658285270/locations/us-central1/reasoningEngines/3110380956024832000"

    payload = {
        "displayName": "process-architect-agent",
        "description": "Process Architect Agent",
        "adk_agent_definition": {
            "provisioned_reasoning_engine": {
                "reasoning_engine": reasoning_engine_id
            }
        }
    }

    headers = {
        "Authorization": f"Bearer {credentials.token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }

    print(f"Sending POST request to {endpoint}...")
    response = requests.post(endpoint, headers=headers, json=payload)
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {json.dumps(response.json(), indent=2) if response.text else ''}")

if __name__ == "__main__":
    main()
