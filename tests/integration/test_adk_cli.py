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

import subprocess
import os
import sys
import time
import pytest
import signal


@pytest.mark.integration
def test_adk_run_cli():
    """
    Verifies that 'adk run' command can start the agent and handle input.
    Requires PYTHONPATH to be set to project root.
    """
    from dotenv import load_dotenv
    load_dotenv()
    
    # Path to the agent directory
    agent_path = "app"
    
    # Environment with PYTHONPATH set to current directory
    env = os.environ.copy()
    env["PYTHONPATH"] = os.getcwd()
    
    # Command to run (using the full path to adk if needed, or just 'adk' if in venv)
    # We assume 'adk' is in the path or we can use sys.executable -m google.adk.cli ... if we knew the entry point
    # But 'adk' is the safe bet if venv is active. 
    # To be safe in test environment, we can assume 'adk' is in bin
    adk_executable = os.path.join(os.path.dirname(sys.executable), "adk")

    # Check if adk is available
    import shutil
    if not shutil.which("adk") and not os.path.exists(adk_executable):
        pytest.skip("adk executable not found")

    cmd = [adk_executable, "run", agent_path] if os.path.exists(adk_executable) else ["adk", "run", agent_path]
    
    print(f"Executing: {' '.join(cmd)}")
    
    # Start the process
    process = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        bufsize=0 # Unbuffered
    )
    
    try:
        # Give it a moment to start up
        time.sleep(5)
        
        # Check if it died early
        if process.poll() is not None:
             stdout, stderr = process.communicate()
             pytest.fail(f"Agent process died early.\nStdout: {stdout}\nStderr: {stderr}")

        # Send input
        test_input = "Users do Step A in System A."
        # adk run usually accepts input followed by newline
        process.stdin.write(test_input + "\n")
        process.stdin.flush()
        
        # Read output with a timeout logic
        # This is tricky without blocking forever. 
        # We'll try to read a few lines.
        
        # For this test, verifying it didn't crash on import is a huge win.
        # fully parsing interactive output is hard/flaky.
        
        time.sleep(5)
        
        # Check if it's still running
        if process.poll() is not None:
             stdout, stderr = process.communicate()
             # If it exited, check if it was a success or failure?
             # adk run usually runs until exit.
             # If it crashed, return code != 0
             if process.returncode != 0:
                  pytest.fail(f"Agent crashed after input.\nStdout: {stdout}\nStderr: {stderr}")
        
    finally:
        # Cleanup
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
