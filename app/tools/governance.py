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

"""
Governance Tool Module
Provides utilities for logging process changes to Spanner and tracking lifecycle events.
"""
import uuid
import os
import json
import logging
from datetime import datetime, timezone
from google.adk.tools import ToolContext

# Disable Spanner built-in metrics to avoid "missing instance_id" error
# metrics won't be used in SQLite mode either, so this is fine to keep global
os.environ["GOOGLE_CLOUD_SPANNER_DISABLE_BUILTIN_METRICS"] = "true"

from google.cloud import spanner
from google.cloud.spanner_v1 import param_types, JsonObject
from .sqlite_governance import SQLiteGovernanceTool

logger = logging.getLogger(__name__)

class SpannerGovernanceTool:
    """
    Tool for interacting with Spanner for process governance and lifecycle management.
    """
    def __init__(self, spanner_client=None):
        self.client = spanner_client or spanner.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT"))
        self.instance_id = os.getenv("SPANNER_INSTANCE", "process-agent-instance")
        self.database_id = os.getenv("SPANNER_DATABASE", "process-architecture")
        self.instance = self.client.instance(self.instance_id)
        self.database = self.instance.database(self.database_id)

    def upsert_process(self, process_data: dict, reason: str = "Process Upsert", tool_context: ToolContext = None) -> bool:
        """
        Upserts a process definition into Spanner tables transactionally.
        """
        try:
            def _transaction_def(transaction):
                # 1. Process
                process_info = process_data.get("process", {})
                process_id = self._upsert_process_table(transaction, process_info)

                # 2. Version
                version_id = self._create_new_version(transaction, process_id)

                # 3. Roles
                roles = process_data.get("roles", [])
                role_id_map = self._upsert_roles(transaction, roles)

                # 4. Swimlanes
                swimlanes = process_data.get("swimlanes", [])
                swimlane_id_map = self._create_swimlanes(transaction, version_id, swimlanes, role_id_map)

                # 5. Nodes
                nodes = process_data.get("nodes", [])
                node_id_map = self._create_nodes(transaction, version_id, nodes, swimlane_id_map)

                # 6. Transitions
                transitions = process_data.get("transitions", [])
                self._create_transitions(transaction, transitions, node_id_map)

                # 7. Dependencies (High Level)
                dependencies = process_data.get("dependencies", [])
                if dependencies:
                    self._create_dependencies(transaction, process_id, dependencies)

                # 8. Log Change (Part of the same transaction)
                self.log_change(
                    transaction=transaction,
                    process_id=str(process_id),
                    version_id=version_id,
                    new_value=json.dumps(process_data, default=str),
                    field="full_process_definition",
                    reason=reason,
                    tool_context=tool_context
                )
                return process_id

            self.database.run_in_transaction(_transaction_def)
            logger.info("Successfully upserted process.")
            return True

        except Exception as e:
            logger.error(f"Error during upsert: {e}")
            return False

    def _upsert_process_table(self, transaction, process_info: dict) -> int:
        """
        Upserts process details into the `process` table.
        
        Args:
            transaction: Spanner transaction object.
            process_info: Dictionary containing process attributes (key, name, owner, etc.).
            
        Returns:
            int: The process ID (new or existing).
        """
        key = process_info.get("key", "UNKNOWN")
        name = process_info.get("name", "Unnamed Process")
        owner_id = process_info.get("owner_id")
        current_status_code = process_info.get("current_status_code")
        category = process_info.get("category", "Uncategorized")
        
        # Check if exists by Key
        results = transaction.execute_sql(
            "SELECT id FROM process WHERE process_key = @key",
            params={"key": key},
            param_types={"key": param_types.STRING}
        )
        rows = list(results)
        
        if rows:
            # Update
            pid = rows[0][0]
            # Build update statement dynamically or just update all fields
            # Spanner UPDATE requires primary key.
            # Using insert_or_update (mutation) is easier for full upsert if we have ID.
            # Code below mimics original logic: update specific fields if provided.
            
            updates = []
            params = {"id": pid}
            ptypes = {"id": param_types.INT64}
            
            if current_status_code:
                updates.append("current_status_code = @status")
                params["status"] = current_status_code
                ptypes["status"] = param_types.STRING
                
            if category and category != "Uncategorized":
                updates.append("category = @category")
                params["category"] = category
                ptypes["category"] = param_types.STRING

            if updates:
                sql = f"UPDATE process SET {', '.join(updates)} WHERE id = @id"
                transaction.execute_update(sql, params=params, param_types=ptypes)
                
            return pid
        
        # Insert New
        new_id = uuid.uuid4().int & (1<<63)-1
        transaction.insert(
            "process",
            columns=["id", "name", "process_key", "owner_id", "current_status_code", "category"],
            values=[[new_id, name, key, owner_id, current_status_code, category]]
        )
        return new_id

    def _create_new_version(self, transaction, process_id: int) -> int:
        """
        Creates a new version for the given process ID.
        
        Args:
            transaction: Spanner transaction object.
            process_id: The ID of the process.
            
        Returns:
            int: The new version ID.
        """
        # Get max version
        results = transaction.execute_sql(
            "SELECT MAX(version_num) FROM process_version WHERE process_id = @pid",
            params={"pid": process_id},
            param_types={"pid": param_types.INT64}
        )
        rows = list(results)
        current_ver = rows[0][0] if rows and rows[0][0] is not None else 0
        new_ver = current_ver + 1
        
        new_id = uuid.uuid4().int & (1<<63)-1
        
        transaction.insert(
            "process_version",
            columns=["id", "process_id", "version_num", "status"],
            values=[[new_id, process_id, new_ver, "DRAFT"]]
        )
        return new_id

    def _upsert_roles(self, transaction, roles: list) -> dict:
        """
        Upserts roles into the `role` table.
        
        Args:
            transaction: Spanner transaction object.
            roles: List of role dictionaries.
            
        Returns:
            dict: Mapping of client-side role IDs to database role IDs.
        """
        id_map = {}
        for r in roles:
            client_id = r.get("id")
            name = r.get("name")
            rtype = r.get("type", "HUMAN")
            
            results = transaction.execute_sql(
                "SELECT id FROM role WHERE name = @name",
                params={"name": name},
                param_types={"name": param_types.STRING}
            )
            rows = list(results)
            
            if rows:
                db_id = rows[0][0]
            else:
                db_id = uuid.uuid4().int & (1<<63)-1
                transaction.insert(
                    "role",
                    columns=["id", "name", "type"],
                    values=[[db_id, name, rtype]]
                )
            id_map[client_id] = db_id
        return id_map

    def _create_swimlanes(self, transaction, version_id: int, swimlanes: list, role_map: dict) -> dict:
        """
        Creates swimlanes for a specific process version.
        
        Args:
            transaction: Spanner transaction object.
            version_id: The process version ID.
            swimlanes: List of swimlane dictionaries.
            role_map: Mapping of client role IDs to DB role IDs.
            
        Returns:
            dict: Mapping of client swimlane IDs to DB swimlane IDs.
        """
        id_map = {}
        for s in swimlanes:
            client_id = s.get("id")
            role_client_id = s.get("role_id")
            role_db_id = role_map.get(role_client_id)
            order = s.get("order_index", 0)
            
            db_id = uuid.uuid4().int & (1<<63)-1
            transaction.insert(
                "swimlane",
                columns=["id", "version_id", "role_id", "lane_order"],
                values=[[db_id, version_id, role_db_id, order]]
            )
            id_map[client_id] = db_id
        return id_map

    def _create_nodes(self, transaction, version_id: int, nodes: list, swimlane_map: dict) -> dict:
        """
        Creates nodes within the specified swimlanes.
        
        Args:
            transaction: Spanner transaction object.
            version_id: The process version ID.
            nodes: List of node dictionaries.
            swimlane_map: Mapping of client swimlane IDs to DB swimlane IDs.
            
        Returns:
            dict: Mapping of client node IDs to DB node IDs.
        """
        id_map = {}
        for n in nodes:
            client_id = n.get("id")
            sl_client_id = n.get("swimlane_id")
            sl_db_id = swimlane_map.get(sl_client_id)
            ntype = n.get("type", "USER_TASK")
            label = n.get("label", "")
            meta = json.dumps(n.get("metadata", {}))
            
            db_id = uuid.uuid4().int & (1<<63)-1
            transaction.insert(
                "process_node",
                columns=["id", "swimlane_id", "type", "label", "metadata"],
                values=[[db_id, sl_db_id, ntype, label, JsonObject(n.get("metadata", {}))]]
            )
            id_map[client_id] = db_id
        return id_map

    def _create_transitions(self, transaction, transitions: list, node_map: dict):
        """
        Creates transitions between nodes.
        
        Args:
            transaction: Spanner transaction object.
            transitions: List of transition dictionaries.
            node_map: Mapping of client node IDs to DB node IDs.
        """
        for t in transitions:
            from_cid = t.get("from_node_id")
            to_cid = t.get("to_node_id")
            
            from_id = node_map.get(from_cid)
            to_id = node_map.get(to_cid)
            
            if not from_id or not to_id:
                continue
                
            db_id = uuid.uuid4().int & (1<<63)-1
            transaction.insert(
                "process_transition",
                columns=["id", "from_node_id", "to_node_id", "label", "condition_logic"],
                values=[[db_id, from_id, to_id, t.get("label"), t.get("condition_logic")]]
            )

    def _create_dependencies(self, transaction, process_id: int, dependencies: list):
        """
        Creates high-level process dependencies.
        
        Args:
            transaction: Spanner transaction object.
            process_id: The process ID.
            dependencies: List of dependency dictionaries.
        """
        pass

    def log_change(self, process_id, version_id, new_value, field="process_definition", old_value=None, reason="Process update", tool_context: ToolContext = None, transaction=None):
        user = "unknown"
        if tool_context and hasattr(tool_context, 'user_id'):
            user = tool_context.user_id

        # id is STRING(36) UUID
        log_id = str(uuid.uuid4())
        
        def _insert_log(txn):
            txn.insert(
                "process_changelog",
                columns=[
                    "id", "process_version_id", "changed_at", "changed_by", 
                    "entity_table", "entity_id", "change_type", "old_values", "new_values"
                ],
                values=[[
                    log_id, int(version_id) if isinstance(version_id, int) else None, 
                    datetime.now(timezone.utc), user, 
                    "process_aggregate", int(process_id) if str(process_id).isdigit() else 0, 
                    "UPDATE", 
                    JsonObject(old_value) if old_value else None, 
                    JsonObject(new_value) if isinstance(new_value, dict) else JsonObject({"raw": new_value})
                ]]
            )
            return True

        if transaction:
            return _insert_log(transaction)
        else:
            try:
                self.database.run_in_transaction(_insert_log)
                return True
            except Exception as e:
                logger.error(f"Error logging change: {e}")
                return False

    def log_communication(self, process_key: str, message: str, channel: str = "EMAIL", sender: str = "SYSTEM", recipient: str = None, acknowledgement: bool = False, metadata: dict = None) -> bool:
        """
        Logs a communication event using a standalone transaction.
        """
        try:
            def _log_comm_tx(transaction):
                results = transaction.execute_sql(
                    "SELECT id FROM process WHERE process_key = @key",
                    params={"key": process_key},
                    param_types={"key": param_types.STRING}
                )
                rows = list(results)
                if not rows:
                    logger.warning(f"Process key '{process_key}' not found.")
                    return False
                
                process_id = rows[0][0]
                new_id = uuid.uuid4().int & (1<<63)-1
                
                transaction.insert(
                    "process_communication_log",
                    columns=[
                        "id", "process_id", "communication_date", "channel", 
                        "message", "acknowledgement", "sender", "recipient", "metadata"
                    ],
                    values=[[
                        new_id, process_id, datetime.now(timezone.utc), channel, 
                        message, acknowledgement, sender, recipient, 
                        metadata
                    ]]
                )
                return True

            self.database.run_in_transaction(_log_comm_tx)
            return True
            
        except Exception as e:
            logger.error(f"Error logging communication: {e}")
            return False

    def check_expiry(self, processes: list) -> list:
        """
        Checks for expired processes.
        
        Args:
            processes: List of processes to check.
            
        Returns:
            list: Expired processes.
        """
        return []

    def find_process(self, filter_name: str = None) -> list:
        """
        Finds processes by name.
        """
        query = "SELECT id, name, process_key, owner_id FROM process"
        params = {}
        param_types_dict = {}
        
        if filter_name:
            query += " WHERE name LIKE @name"
            params["name"] = f"%{filter_name}%"
            param_types_dict["name"] = param_types.STRING
            
        try:
            results = self.instance.database(self.database_id).execute_sql(
                query, params=params, param_types=param_types_dict
            )
            rows = list(results)
            
            result = []
            for row in rows:
                result.append({
                    "id": row[2],  # process_key
                    "db_id": row[0], # id
                    "name": row[1], # name
                    "owner_id": row[3] # owner_id
                })
            return result
        except Exception as e:
            logger.error(f"Error finding processes (Spanner): {e}")
            return []


    def get_process(self, process_id: str) -> dict:
        """
        Retrieves the full process definition by ID or Key.
        """
        # 1. Find Process (Case-insensitive)
        # Spanner doesn't have UPPER() easily in standard SQL without potential collation issues or legacy SQL.
        # But for GSQL: SELECT ... WHERE LOWER(process_key) = LOWER(@pid)
        query = "SELECT * FROM process WHERE LOWER(process_key) = LOWER(@pid) OR id = @pid_int"
        params = {"pid": process_id}
        param_types_dict = {"pid": param_types.STRING} if isinstance(process_id, str) else {}
        
        # Determine if process_id is int-like string for ID lookup
        pid_int = None
        if isinstance(process_id, str) and process_id.isdigit():
            pid_int = int(process_id)
        elif isinstance(process_id, int):
            pid_int = process_id
            
        params["pid_int"] = pid_int if pid_int is not None else 0
        param_types_dict["pid_int"] = param_types.INT64

        try:
            with self.instance.database(self.database_id).snapshot() as snapshot:
                results = snapshot.execute_sql(query, params=params, param_types=param_types_dict)
                p_row = None
                for row in results:
                    # Map row to dict - straightforward mapping if we knew columns, but fetching * is risky without mapping
                    # Better to select specific columns or map dynamically. 
                    # For simplicity in this tool, let's assuming mapping by index or use a helper if available.
                    # Spanner python client returns exact values.
                    # We need column names. results.fields matches?
                    columns = [f.name for f in results.fields]
                    p_row = dict(zip(columns, row))
                    break
                
                if not p_row:
                    return None
                    
                # Normalize Process Data
                process_data = dict(p_row)
                process_data["key"] = process_data.get("process_key")
                # In Spanner, IDs are usually already strings (UUIDs) but good to be safe if they were INTs
                process_data["id"] = str(process_data["id"]) 
                
                pid = p_row["id"]
                process_def = {
                    "process": process_data,
                    "roles": [],
                    "swimlanes": [],
                    "nodes": [],
                    "transitions": [],
                    "dependencies": []
                }

                # 2. Latest Version
                v_query = "SELECT * FROM process_version WHERE process_id = @pid ORDER BY version_num DESC LIMIT 1"
                v_results = snapshot.execute_sql(v_query, params={"pid": pid}, param_types={"pid": param_types.INT64})
                v_row = None
                for row in v_results:
                    columns = [f.name for f in v_results.fields]
                    v_row = dict(zip(columns, row))
                    break
                
                if not v_row:
                    return process_def
                
                vid = v_row["id"]

                # 3. Roles
                r_results = snapshot.execute_sql("SELECT * FROM role")
                for row in r_results:
                    columns = [f.name for f in r_results.fields]
                    r_dict = dict(zip(columns, row))
                    r_dict["id"] = str(r_dict["id"])
                    process_def["roles"].append(r_dict)

                # 4. Swimlanes
                s_results = snapshot.execute_sql(
                    "SELECT * FROM swimlane WHERE version_id = @vid ORDER BY lane_order",
                    params={"vid": vid}, param_types={"vid": param_types.INT64}
                )
                
                raw_sl_ids = []
                for row in s_results:
                    columns = [f.name for f in s_results.fields]
                    s_dict = dict(zip(columns, row))
                    
                    raw_id = s_dict["id"]
                    raw_sl_ids.append(raw_id)
                    
                    s_dict["order_index"] = s_dict.get("lane_order", 0)
                    s_dict["id"] = str(s_dict["id"])
                    s_dict["role_id"] = str(s_dict["role_id"])
                    process_def["swimlanes"].append(s_dict)

                # 5. Nodes
                if raw_sl_ids:
                    n_query = "SELECT * FROM process_node WHERE swimlane_id IN UNNEST(@sl_ids)"
                    n_results = snapshot.execute_sql(
                        n_query, 
                        params={"sl_ids": raw_sl_ids}, 
                        param_types={"sl_ids": param_types.Array(param_types.INT64)}
                    )
                    
                    raw_node_ids = []
                    for row in n_results:
                        columns = [f.name for f in n_results.fields]
                        n_dict = dict(zip(columns, row))
                        
                        raw_id = n_dict["id"]
                        raw_node_ids.append(raw_id)
                        
                        n_dict["id"] = str(n_dict["id"])
                        n_dict["swimlane_id"] = str(n_dict["swimlane_id"])
                        
                        if "metadata" in n_dict and isinstance(n_dict["metadata"], str):
                             try:
                                 n_dict["metadata"] = json.loads(n_dict["metadata"])
                             except:
                                 pass
                                 
                        process_def["nodes"].append(n_dict)

                    # 6. Transitions
                    if raw_node_ids:
                        t_query = "SELECT * FROM process_transition WHERE from_node_id IN UNNEST(@node_ids)"
                        t_results = snapshot.execute_sql(
                            t_query,
                            params={"node_ids": raw_node_ids},
                            param_types={"node_ids": param_types.Array(param_types.INT64)}
                        )
                        for row in t_results:
                            columns = [f.name for f in t_results.fields]
                            t_dict = dict(zip(columns, row))
                            t_dict["from_node_id"] = str(t_dict["from_node_id"])
                            t_dict["to_node_id"] = str(t_dict["to_node_id"])
                            process_def["transitions"].append(t_dict)

                return process_def


        except Exception as e:
            logger.error(f"Error getting process (Spanner): {e}")
            return None


class GovernanceTool:
    """
    Proxy class that delegates to either SpannerGovernanceTool or SQLiteGovernanceTool
    based on environment configuration.
    """
    def __init__(self, spanner_client=None):
        self.use_local = os.getenv("USE_LOCAL_DB", "false").lower() == "true"
        if self.use_local:
            logger.info("GovernanceTool: Using Local SQLite Database")
            self._impl = SQLiteGovernanceTool()
        else:
            logger.info("GovernanceTool: Using Cloud Spanner")
            self._impl = SpannerGovernanceTool(spanner_client)

    def upsert_process(self, process_data: dict, reason: str = "Process Upsert", tool_context: ToolContext = None) -> bool:
        """
        Upserts a process definition into the underlying database (Spanner or SQLite).

        Args:
            process_data (dict): The process definition including process details, roles, swimlanes, nodes, etc.
            reason (str, optional): Reason for the update. Defaults to "Process Upsert".
            tool_context (ToolContext, optional): Context containing user information. Defaults to None.

        Returns:
            bool: True if the operation was successful, False otherwise.
        """
        return self._impl.upsert_process(process_data, reason, tool_context)

    def log_change(self, process_id, version_id, new_value, field="process_definition", old_value=None, reason="Process update", tool_context: ToolContext = None, transaction=None):
        """
        Logs a change to a process or its components.

        Args:
            process_id (str/int): ID of the process.
            version_id (str/int): ID of the process version.
            new_value (dict/str): New value of the field.
            field (str, optional): Field being changed. Defaults to "process_definition".
            old_value (dict/str, optional): Old value of the field. Defaults to None.
            reason (str, optional): Reason for the change. Defaults to "Process update".
            tool_context (ToolContext, optional): Context containing user information. Defaults to None.
            transaction (optional): Existing transaction object to use. Defaults to None.

        Returns:
            bool: True if logged successfully, False otherwise.
        """
        return self._impl.log_change(process_id, version_id, new_value, field, old_value, reason, tool_context, transaction)

    def log_communication(self, process_key: str, message: str, channel: str = "EMAIL", sender: str = "SYSTEM", recipient: str = None, acknowledgement: bool = False, metadata: dict = None) -> bool:
        """
        Logs a communication event related to a process.

        Args:
            process_key (str): Key of the process.
            message (str): Content of the message.
            channel (str, optional): Communication channel (e.g., EMAIL, SLACK). Defaults to "EMAIL".
            sender (str, optional): Sender of the message. Defaults to "SYSTEM".
            recipient (str, optional): Recipient of the message. Defaults to None.
            acknowledgement (bool, optional): Whether acknowledgement is required/received. Defaults to False.
            metadata (dict, optional): Additional metadata. Defaults to None.

        Returns:
            bool: True if logged successfully, False otherwise.
        """
        return self._impl.log_communication(process_key, message, channel, sender, recipient, acknowledgement, metadata)

    def check_expiry(self, processes: list) -> list:
        """
        Checks for expired processes.

        Args:
            processes (list): List of processes to check.

        Returns:
            list: List of expired processes.
        """
        return self._impl.check_expiry(processes)

    def find_process(self, filter_name: str = None) -> list:
        """
        Finds available processes by name. Use this to find the process ID or Key when a user asks for a process by name.

        Args:
            filter_name (str, optional): Partial name of the process to search for.

        Returns:
            list: List of matching processes.
        """
        return self._impl.find_process(filter_name)

    def get_process(self, process_id: str) -> dict:
        """
        Retrieves the full process definition by ID or Key.

        Args:
            process_id (str): ID or Key of the process.

        Returns:
            dict: Full process definition including roles, swimlanes, nodes, and transitions.
        """
        return self._impl.get_process(process_id)

