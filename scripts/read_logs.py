import os
from google.cloud import logging
from google.oauth2 import service_account
import google.auth
from google.cloud import aiplatform

# Project ID and Resource ID
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION")


def get_latest_reasoning_engine_id():
    aiplatform.init(project=PROJECT_ID, location=LOCATION)
    # List reasoning engines
    # Note: reasoning_engines is at preview level in some SDK versions, check import.
    # But usually aiplatform.ReasoningEngine.list() works if available?
    # Or use GAPIC client.
    
    from google.cloud.aiplatform_v1beta1 import ReasoningEngineServiceClient, ListReasoningEnginesRequest
    
    client_options = {"api_endpoint": f"{LOCATION}-aiplatform.googleapis.com"}
    client = ReasoningEngineServiceClient(client_options=client_options)
    
    parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
    request = ListReasoningEnginesRequest(parent=parent)
    
    # List and sort manually if needed, or rely on order (usually newest first? No constraint).
    # We will fetch all and sort by create_time.
    
    response = client.list_reasoning_engines(request=request)
    engines = list(response)
    
    if not engines:
        print("No reasoning engines found.")
        return None
        
    # Sort by create_time descending
    engines.sort(key=lambda x: x.create_time, reverse=True)
    
    latest = engines[0]
    print(f"Latest Reasoning Engine: {latest.name} (Created: {latest.create_time})")
    # name format: projects/.../locations/.../reasoningEngines/ID
    return latest.name.split("/")[-1]

def read_logs():
    re_id = get_latest_reasoning_engine_id()
    if not re_id:
        return
        
    print(f"Reading logs for Reasoning Engine {re_id} in project {PROJECT_ID}")
    
    # helper for auth
    credentials, project = google.auth.default()
    
    # client = logging.Client(project=project, credentials=credentials)
    # The error was 'AttributeError: 'tuple' object has no attribute 'list_entries'' 
    # which implies 'client' was a tuple? No, wait. 
    # But let's be explicit and just use the project ID if needed.
    
    print(f"Authenticated with project: {project}")
    client = logging.Client(project=PROJECT_ID, credentials=credentials)
    
    # Filter for the specific resource
    # The resource type for Reasoning Engine is 'aiplatform.googleapis.com/ReasoningEngine'
    # We want logs associated with this specific engine ID.
    
    # Correct filter syntax for logging
    filter_str = (
        f'resource.type="aiplatform.googleapis.com/ReasoningEngine" '
        f'AND resource.labels.reasoning_engine_id="{re_id}"'
    )
    
    print(f"Filter: {filter_str}")
    
    try:
        entries = client.list_entries(filter_=filter_str, max_results=50, order_by=logging.DESCENDING)
        
        found_logs = False
        for entry in entries:
            found_logs = True
            timestamp = entry.timestamp.isoformat() if entry.timestamp else "N/A"
            payload = entry.payload
            
            # Payload can be text or JSON
            if isinstance(payload, str):
                print(f"[{timestamp}] {payload}")
            else:
                print(f"[{timestamp}] {payload}")
                
        if not found_logs:
            print("No logs found matching the filter.")
            
    except Exception as e:
        print(f"Error reading logs: {e}")

if __name__ == "__main__":
    read_logs()
