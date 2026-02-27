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
import streamlit.components.v1 as components

# Create a _RELEASE constant. We'll set this to False while we're developing
# the component, and True when we're ready to package and distribute it.
_RELEASE = True

if not _RELEASE:
    # Using a fixed port for dev usually, assume 5173 (Vite default)
    _component_func = components.declare_component(
        "process_flow_visualizer",
        url="http://localhost:5173",
    )
else:
    # When we're ready to distribute a productionized version of the component, we'll
    # replace the `url` param with `path`, and point it to the component's
    # build directory:
    parent_dir = os.path.dirname(os.path.abspath(__file__))
    build_dir = os.path.join(parent_dir, "frontend/dist")
    _component_func = components.declare_component("process_flow_visualizer", path=build_dir)


def process_flow_visualizer(data, details=None, key=None):
    """Create a new instance of "process_flow_visualizer".

    Parameters
    ----------
    data: dict
        The process map data (processes, dependencies)
    details: dict or None
        Selected process details (version, graph, etc.)
    key: str or None
        An optional key that uniquely identifies this component.
    """
    component_value = _component_func(data=data, details=details, key=key, default=None)
    return component_value
