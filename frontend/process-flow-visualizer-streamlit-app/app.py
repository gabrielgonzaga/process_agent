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

import streamlit as st
import pandas as pd
import datetime
from utils.database import Database
# from utils.visualization import Visualizer # Replaced by Custom Component
from component import process_flow_visualizer

def sanitize_for_json(obj):
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    elif isinstance(obj, datetime.datetime):
        return obj.isoformat()
    return obj

# Page Config
st.set_page_config(
    page_title="Process Flow Visualizer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded", # Need sidebar for login/logout button temporarily or we can just render the login button directly
)

# ==========================================
# No authentication logic handles here. 
# Cloud Run Identity-Aware Proxy (IAP) enforces access at the edge.
# ==========================================

# Custom CSS to remove padding and make it look native
st.markdown("""
<style>
    .block-container {
        padding-top: 0rem;
        padding-bottom: 0rem;
        padding-left: 0rem;
        padding-right: 0rem;
    }
    iframe {
        width: 100%;
        height: 100vh !important;
        border: none;
    }
    header[data-testid="stHeader"] {
        display: none;
    }
    [data-testid="collapsedControl"] {
        display: none;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Database
@st.cache_resource
def get_db():
    return Database()

db = get_db()

# Fetch All Processes for the Map
# In a real app, we might optimize this or paginate, but for now fetch all for the map.
# The React app filters by category internally.

# Prepare Initial Data
map_data = db.get_process_map()

# Manage Session State
if "details" not in st.session_state:
    st.session_state.details = None
if "last_value" not in st.session_state:
    st.session_state.last_value = None

# Check query parameters on load
if "process_id" in st.query_params:
    query_p_id = st.query_params["process_id"]
    # Provide a placeholder dict to match shape expected by component
    st.session_state.last_value = {"action": "select_process", "processId": query_p_id}
    st.session_state.details = db.load_process_details(query_p_id)


# CALL COMPONENT
current_value = process_flow_visualizer(
    data=sanitize_for_json(map_data), 
    details=sanitize_for_json(st.session_state.details), 
    key="viz"
)

# Handle value change
if current_value != st.session_state.last_value:
    st.session_state.last_value = current_value
    
    # Logic to update details
    new_details = None
    if current_value:
        action = current_value.get("action")
        st.write(f"Debug: Received action {action}") # Debug log

        if action == "clear_selection":
             new_details = None
             if "process_id" in st.query_params:
                 st.query_params.clear()
        elif action in ["select_process", "select_version"]:
            p_id = current_value.get("processId")
            v_id = current_value.get("versionId")
            
            if p_id:
                new_details = db.load_process_details(p_id, v_id)
                st.query_params["process_id"] = p_id

    st.session_state.details = new_details
    st.rerun()

