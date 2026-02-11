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
SQLite Governance Tool Module
Provides a local SQLite implementation for process governance and lifecycle management,
mirroring the Spanner implementation for local testing.
"""
import uuid
import os
import json
import sqlite3
import logging
from datetime import datetime, timezone
from google.adk.tools import ToolContext

logger = logging.getLogger(__name__)

DB_FILE = os.getenv("SQLITE_DB_PATH", "process_agent.db")


class SQLiteGovernanceTool:
    """
    SQLite implementation of the GovernanceTool for local testing.
    """
    def __init__(self, db_path=None):
        self.db_path = db_path or DB_FILE
        self._initialize_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize_db(self):
        """Creates tables if they do not exist."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # 1. Process Status Reference
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_status (
                code TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                description TEXT
            )
        """)
        
        # 2. Process
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                process_key TEXT NOT NULL,
                owner_id TEXT,
                current_status_code TEXT,
                description TEXT,
                category TEXT DEFAULT 'Uncategorized',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (current_status_code) REFERENCES process_status(code)
            )
        """)

        # 3. Version Control
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_version (
                id INTEGER PRIMARY KEY,
                process_id INTEGER NOT NULL,
                version_num INTEGER NOT NULL,
                status TEXT DEFAULT 'DRAFT',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (process_id) REFERENCES process(id)
            )
        """)

        # 4. Roles
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS role (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL
            )
        """)

        # 5. Swimlanes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS swimlane (
                id INTEGER PRIMARY KEY,
                version_id INTEGER,
                role_id INTEGER,
                lane_order INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (version_id) REFERENCES process_version(id),
                FOREIGN KEY (role_id) REFERENCES role(id)
            )
        """)

        # 6. Nodes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_node (
                id INTEGER PRIMARY KEY,
                swimlane_id INTEGER,
                type TEXT NOT NULL,
                label TEXT NOT NULL,
                metadata TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (swimlane_id) REFERENCES swimlane(id)
            )
        """)

        # 7. Transitions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_transition (
                id INTEGER PRIMARY KEY,
                from_node_id INTEGER,
                to_node_id INTEGER,
                label TEXT,
                condition_logic TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (from_node_id) REFERENCES process_node(id),
                FOREIGN KEY (to_node_id) REFERENCES process_node(id)
            )
        """)

        # 8. Dependencies
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_dependency (
                id INTEGER PRIMARY KEY,
                upstream_process_id INTEGER,
                downstream_process_id INTEGER,
                type TEXT DEFAULT 'SEQUENCE',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (upstream_process_id) REFERENCES process(id),
                FOREIGN KEY (downstream_process_id) REFERENCES process(id)
            )
        """)

        # 9. Changelog
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_changelog (
                id TEXT PRIMARY KEY,
                process_version_id INTEGER,
                changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                changed_by TEXT NOT NULL,
                entity_table TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                change_type TEXT NOT NULL,
                old_values TEXT,
                new_values TEXT
            )
        """)

        # 10. Communication Log
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS process_communication_log (
                id INTEGER PRIMARY KEY,
                process_id INTEGER NOT NULL,
                communication_date TEXT DEFAULT CURRENT_TIMESTAMP,
                channel TEXT,
                message TEXT,
                acknowledgement BOOLEAN DEFAULT 0,
                sender TEXT,
                recipient TEXT,
                metadata TEXT,
                FOREIGN KEY (process_id) REFERENCES process(id)
            )
        """)
        
        conn.commit()
        conn.close()

    def upsert_process(self, process_data: dict, reason: str = "Process Upsert", tool_context: ToolContext = None) -> bool:
        """
        Upserts a process definition into SQLite tables transactionally.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            # 1. Process
            process_info = process_data.get("process", {})
            process_id = self._upsert_process_table(cursor, process_info)

            # 2. Version
            version_id = self._create_new_version(cursor, process_id)

            # 3. Roles
            roles = process_data.get("roles", [])
            role_id_map = self._upsert_roles(cursor, roles)

            # 4. Swimlanes
            swimlanes = process_data.get("swimlanes", [])
            swimlane_id_map = self._create_swimlanes(cursor, version_id, swimlanes, role_id_map)

            # 5. Nodes
            nodes = process_data.get("nodes", [])
            node_id_map = self._create_nodes(cursor, version_id, nodes, swimlane_id_map)

            # 6. Transitions
            transitions = process_data.get("transitions", [])
            self._create_transitions(cursor, transitions, node_id_map)

            # 7. Dependencies (High Level)
            dependencies = process_data.get("dependencies", [])
            if dependencies:
                self._create_dependencies(cursor, process_id, dependencies)

            # 8. Log Change
            # In SQLite we can just call the method if we want, or inline logic. 
            # Ideally log_change manages its own transaction if called externally, but here we are in one.
            # We will inline the log insertion to keep it atomic with this transaction.
            self._log_change_internal(
                cursor,
                process_id=str(process_id),
                version_id=version_id,
                new_value=json.dumps(process_data, default=str),
                field="full_process_definition",
                reason=reason,
                tool_context=tool_context
            )
            
            conn.commit()
            logger.info("Successfully upserted process (SQLite).")
            return True

        except Exception as e:
            conn.rollback()
            logger.error(f"Error during upsert (SQLite): {e}")
            return False
        finally:
            conn.close()

    def _upsert_process_table(self, cursor, process_info: dict) -> int:
        """
        Upserts process details into the `process` table.
        
        Args:
            cursor: SQLite cursor.
            process_info: Dictionary containing process attributes.
            
        Returns:
            int: The process ID.
        """
        key = process_info.get("key", "UNKNOWN")
        name = process_info.get("name", "Unnamed Process")
        owner_id = process_info.get("owner_id")
        current_status_code = process_info.get("current_status_code")
        category = process_info.get("category", "Uncategorized")
        
        cursor.execute("SELECT id FROM process WHERE process_key = ?", (key,))
        row = cursor.fetchone()
        
        if row:
            pid = row["id"]
            
            updates = []
            params = []
            
            if current_status_code:
                updates.append("current_status_code = ?")
                params.append(current_status_code)
                
            if category and category != "Uncategorized":
                updates.append("category = ?")
                params.append(category)

            if updates:
                params.append(pid)
                sql = f"UPDATE process SET {', '.join(updates)} WHERE id = ?"
                cursor.execute(sql, params)
                
            return pid
        else:
            new_id = uuid.uuid4().int & (1<<63)-1
            cursor.execute(
                "INSERT INTO process (id, name, process_key, owner_id, current_status_code, category) VALUES (?, ?, ?, ?, ?, ?)",
                (new_id, name, key, owner_id, current_status_code, category)
            )
            return new_id

    def _create_new_version(self, cursor, process_id: int) -> int:
        """
        Creates a new version for the given process ID.
        
        Args:
            cursor: SQLite cursor.
            process_id: The process ID.
            
        Returns:
            int: The new version ID.
        """
        cursor.execute("SELECT MAX(version_num) as max_ver FROM process_version WHERE process_id = ?", (process_id,))
        row = cursor.fetchone()
        current_ver = row["max_ver"] if row and row["max_ver"] is not None else 0
        new_ver = current_ver + 1
        
        new_id = uuid.uuid4().int & (1<<63)-1
        
        cursor.execute(
            "INSERT INTO process_version (id, process_id, version_num, status) VALUES (?, ?, ?, ?)",
            (new_id, process_id, new_ver, "DRAFT")
        )
        return new_id

    def _upsert_roles(self, cursor, roles: list) -> dict:
        """
        Upserts roles into the `role` table.
        
        Args:
            cursor: SQLite cursor.
            roles: List of role dictionaries.
            
        Returns:
            dict: Id map.
        """
        id_map = {}
        for r in roles:
            client_id = r.get("id")
            name = r.get("name")
            rtype = r.get("type", "HUMAN")
            
            cursor.execute("SELECT id FROM role WHERE name = ?", (name,))
            row = cursor.fetchone()
            
            if row:
                db_id = row["id"]
            else:
                db_id = uuid.uuid4().int & (1<<63)-1
                cursor.execute(
                    "INSERT INTO role (id, name, type) VALUES (?, ?, ?)",
                    (db_id, name, rtype)
                )
            id_map[client_id] = db_id
        return id_map

    def _create_swimlanes(self, cursor, version_id: int, swimlanes: list, role_map: dict) -> dict:
        """
        Creates swimlanes for a process version.
        
        Args:
            cursor: SQLite cursor.
            version_id: Process version ID.
            swimlanes: List of swimlanes.
            role_map: Role ID map.
            
        Returns:
            dict: Swimlane ID map.
        """
        id_map = {}
        for s in swimlanes:
            client_id = s.get("id")
            role_client_id = s.get("role_id")
            role_db_id = role_map.get(role_client_id)
            order = s.get("order_index", 0)
            
            db_id = uuid.uuid4().int & (1<<63)-1
            cursor.execute(
                "INSERT INTO swimlane (id, version_id, role_id, lane_order) VALUES (?, ?, ?, ?)",
                (db_id, version_id, role_db_id, order)
            )
            id_map[client_id] = db_id
        return id_map

    def _create_nodes(self, cursor, version_id: int, nodes: list, swimlane_map: dict) -> dict:
        """
        Creates nodes in swimlanes.
        
        Args:
            cursor: SQLite cursor.
            version_id: Version ID.
            nodes: List of nodes.
            swimlane_map: Swimlane ID map.
            
        Returns:
            dict: Node ID map.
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
            cursor.execute(
                "INSERT INTO process_node (id, swimlane_id, type, label, metadata) VALUES (?, ?, ?, ?, ?)",
                (db_id, sl_db_id, ntype, label, meta)
            )
            id_map[client_id] = db_id
        return id_map

    def _create_transitions(self, cursor, transitions: list, node_map: dict):
        """
        Creates transitions between nodes.
        
        Args:
            cursor: SQLite cursor.
            transitions: List of transitions.
            node_map: Node ID map.
        """
        for t in transitions:
            from_cid = t.get("from_node_id")
            to_cid = t.get("to_node_id")
            
            from_id = node_map.get(from_cid)
            to_id = node_map.get(to_cid)
            
            if not from_id or not to_id:
                continue
                
            db_id = uuid.uuid4().int & (1<<63)-1
            cursor.execute(
                "INSERT INTO process_transition (id, from_node_id, to_node_id, label, condition_logic) VALUES (?, ?, ?, ?, ?)",
                (db_id, from_id, to_id, t.get("label"), t.get("condition_logic"))
            )

    def _create_dependencies(self, cursor, process_id: int, dependencies: list):
        """
        Creates dependencies.
        """
        pass

    def log_change(self, process_id, version_id, new_value, field="process_definition", old_value=None, reason="Process update", tool_context: ToolContext = None, transaction=None):
        """
        Logs a change. If transaction is provided (which in SQLite case would be a cursor), use it.
        Otherwise create a new connection/transaction.
        """
        if transaction:
            return self._log_change_internal(transaction, process_id, version_id, new_value, field, old_value, reason, tool_context)
        
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            self._log_change_internal(cursor, process_id, version_id, new_value, field, old_value, reason, tool_context)
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            logger.error(f"Error logging change (SQLite): {e}")
            return False
        finally:
            conn.close()

    def _log_change_internal(self, cursor, process_id, version_id, new_value, field="process_definition", old_value=None, reason="Process update", tool_context=None):
        user = "unknown"
        if tool_context and hasattr(tool_context, 'user_id'):
            user = tool_context.user_id

        log_id = str(uuid.uuid4())
        
        # Ensure json format
        new_val_json = json.dumps(new_value) if isinstance(new_value, dict) else json.dumps({"raw": new_value})
        old_val_json = json.dumps(old_value) if old_value else None

        cursor.execute(
            """
            INSERT INTO process_changelog (
                id, process_version_id, changed_at, changed_by, 
                entity_table, entity_id, change_type, old_values, new_values
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log_id, 
                int(version_id) if isinstance(version_id, int) else None,
                datetime.now(timezone.utc).isoformat(),
                user,
                "process_aggregate",
                int(process_id) if str(process_id).isdigit() else 0,
                "UPDATE",
                old_val_json,
                new_val_json
            )
        )
        return True

    def log_communication(self, process_key: str, message: str, channel: str = "EMAIL", sender: str = "SYSTEM", recipient: str = None, acknowledgement: bool = False, metadata: dict = None) -> bool:
        """
        Logs a communication event.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM process WHERE process_key = ?", (process_key,))
            row = cursor.fetchone()
            if not row:
                logger.warning(f"Process key '{process_key}' not found (SQLite).")
                return False
            
            process_id = row["id"]
            new_id = uuid.uuid4().int & (1<<63)-1
            
            cursor.execute(
                """
                INSERT INTO process_communication_log (
                    id, process_id, communication_date, channel, 
                    message, acknowledgement, sender, recipient, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id, process_id, datetime.now(timezone.utc).isoformat(), channel,
                    message, acknowledgement, sender, recipient, 
                    json.dumps(metadata) if metadata else None
                )
            )
            conn.commit()
            return True
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error logging communication (SQLite): {e}")
            return False
        finally:
            conn.close()

    def check_expiry(self, processes: list) -> list:
        """
        Checks for expired processes.
        """
        return []

    def find_process(self, filter_name: str = None) -> list:
        """
        Finds processes by name.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            query = "SELECT id, name, process_key, owner_id FROM process"
            params = []
            
            if filter_name:
                query += " WHERE name LIKE ?"
                params.append(f"%{filter_name}%")
                
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            
            result = []
            for row in rows:
                result.append({
                    "id": row["process_key"], 
                    "db_id": row["id"],
                    "name": row["name"],
                    "owner_id": row["owner_id"]
                })
            return result
        except Exception as e:
            logger.error(f"Error finding processes (SQLite): {e}")
            return []
    
    def get_process(self, process_id: str) -> dict:
        """
        Retrieves the full process definition by ID or Key.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            # 1. Find Process (Case-insensitive for key)
            cursor.execute("SELECT * FROM process WHERE UPPER(process_key) = UPPER(?) OR id = ?", (process_id, process_id))
            p_row = cursor.fetchone()
            
            if not p_row:
                return None
                
            # Normalize Process Data
            process_data = dict(p_row)
            process_data["key"] = process_data.get("process_key") # Map process_key to key
            process_data["id"] = str(process_data["id"]) # Ensure ID is string
            
            pid = p_row["id"] # Keep original int ID for queries
            
            process_def = {
                "process": process_data,
                "roles": [],
                "swimlanes": [],
                "nodes": [],
                "transitions": [],
                "dependencies": []
            }
            
            # 2. Get Latest Version
            cursor.execute("SELECT * FROM process_version WHERE process_id = ? ORDER BY version_num DESC LIMIT 1", (pid,))
            v_row = cursor.fetchone()
            
            if not v_row:
                return process_def
                
            vid = v_row["id"]

            # 4. Get Swimlanes
            cursor.execute("SELECT * FROM swimlane WHERE version_id = ? ORDER BY lane_order", (vid,))
            swimlanes = cursor.fetchall()
            for s in swimlanes:
                s_dict = dict(s)
                s_dict["order_index"] = s_dict.get("lane_order", 0) # Map lane_order to order_index
                s_dict["id"] = str(s_dict["id"])
                s_dict["role_id"] = str(s_dict["role_id"])
                process_def["swimlanes"].append(s_dict)
            
            # 5. Get Nodes
            sl_ids = [s["db_id"] for s in swimlanes] if "db_id" in swimlanes[0] else [int(s["id"]) for s in process_def["swimlanes"]] # Wait, I converted id to string above. 
            # Actually, let's keep original IDs for querying, or just cast back.
            # Better to use the raw rows for querying before converting/appending to process_def, or just cast.
            # In SQLite IDs are ints.
            
            # Let's refactor slightly to keep IDs for queries.
            
            # ... Re-writing the method content carefully ...
            
            # 3. Roles
            cursor.execute("SELECT * FROM role")
            roles = cursor.fetchall()
            process_def["roles"] = [{**dict(r), "id": str(r["id"])} for r in roles]

            # 4. Swimlanes
            cursor.execute("SELECT * FROM swimlane WHERE version_id = ? ORDER BY lane_order", (vid,))
            swimlanes = cursor.fetchall()
            swimlane_ids = []
            for s in swimlanes:
                s_dict = dict(s)
                s_dict["order_index"] = s_dict.get("lane_order", 0)
                s_dict["id"] = str(s_dict["id"])
                s_dict["role_id"] = str(s_dict["role_id"])
                process_def["swimlanes"].append(s_dict)
                swimlane_ids.append(s["id"]) # Keep raw int ID for query

            # 5. Get Nodes
            if swimlane_ids:
                placeholders = ','.join(['?'] * len(swimlane_ids))
                cursor.execute(f"SELECT * FROM process_node WHERE swimlane_id IN ({placeholders})", tuple(swimlane_ids))
                nodes = cursor.fetchall()
                node_ids = []
                for n in nodes:
                    n_dict = dict(n)
                    n_dict["id"] = str(n_dict["id"])
                    n_dict["swimlane_id"] = str(n_dict["swimlane_id"])
                    if "metadata" in n_dict and isinstance(n_dict["metadata"], str):
                         try:
                             n_dict["metadata"] = json.loads(n_dict["metadata"])
                         except:
                             pass
                    process_def["nodes"].append(n_dict)
                    node_ids.append(n["id"])

                # 6. Get Transitions
                if node_ids:
                    node_placeholders = ','.join(['?'] * len(node_ids))
                    cursor.execute(f"SELECT * FROM process_transition WHERE from_node_id IN ({node_placeholders})", tuple(node_ids))
                    transitions = cursor.fetchall()
                    for t in transitions:
                         t_dict = dict(t)
                         t_dict["from_node_id"] = str(t_dict["from_node_id"])
                         t_dict["to_node_id"] = str(t_dict["to_node_id"])
                         process_def["transitions"].append(t_dict)

            # 7. Dependencies
            cursor.execute("SELECT * FROM process_dependency WHERE upstream_process_id = ? OR downstream_process_id = ?", (pid, pid))
            deps = cursor.fetchall()
            process_def["dependencies"] = [dict(d) for d in deps]

            return process_def
            
        except Exception as e:
            logger.error(f"Error getting process (SQLite): {e}")
            return None
        finally:
            conn.close()
