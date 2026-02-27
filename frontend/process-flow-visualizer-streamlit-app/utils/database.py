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

import sqlite3
import os
import json
import logging
from typing import List, Dict, Optional, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_FILE = os.getenv("SQLITE_DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../process_agent.db")))
USE_LOCAL_DB = str(os.getenv("USE_LOCAL_DB", "true")).lower() == "true"

class Database:
    def __init__(self, db_path: str = None):
        self.use_local_db = USE_LOCAL_DB
        if self.use_local_db:
            self.db_path = db_path or DB_FILE
            logger.info(f"Using local SQLite database at: {self.db_path}")
        else:
            from google.cloud import spanner
            self.project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
            self.instance_id = os.getenv("SPANNER_INSTANCE", "process-agent-instance")
            self.database_id = os.getenv("SPANNER_DATABASE", "process-architecture")
            logger.info(f"Using Cloud Spanner: {self.project_id}/{self.instance_id}/{self.database_id}")
            self.spanner_client = spanner.Client(project=self.project_id)
            self.instance = self.spanner_client.instance(self.instance_id)
            self.database = self.instance.database(self.database_id)

    def _get_connection(self):
        try:
            conn = sqlite3.connect(self.db_path)
            
            def dict_factory(cursor, row):
                d = {}
                for idx, col in enumerate(cursor.description):
                    k = col[0]
                    v = row[idx]
                    if isinstance(v, int) and (k == "id" or k.endswith("_id")):
                        d[k] = str(v)
                    else:
                        d[k] = v
                return d
                
            conn.row_factory = dict_factory
            return conn
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database: {e}")
            return None

    def find_processes(self, filter_name: str = None) -> List[Dict]:
        if not self.use_local_db:
            return self._spanner_find_processes(filter_name)

        conn = self._get_connection()
        if not conn: return []
        
        try:
            cursor = conn.cursor()
            query = "SELECT id, name, process_key, owner_id FROM process"
            params = []
            
            if filter_name:
                query += " WHERE name LIKE ?"
                params.append(f"%{filter_name}%")
                
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Error finding processes: {e}")
            return []
        finally:
            conn.close()

    def get_process_map(self) -> Dict:
        if not self.use_local_db:
            return self._spanner_get_process_map()

        processes = self.find_processes()
        conn = self._get_connection()
        if not conn: return { "processes": processes, "dependencies": [] }
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM process_dependency")
            dependencies = [dict(d) for d in cursor.fetchall()]
            
            cursor.execute("SELECT * FROM process")
            full_processes = [dict(p) for p in cursor.fetchall()]
            return { "processes": full_processes, "dependencies": dependencies }
        except Exception as e:
            logger.error(f"Error fetching process map: {e}")
            return { "processes": [], "dependencies": [] }
        finally:
            conn.close()

    def load_process_details(self, p_id: str, v_id: str = None) -> Optional[Dict]:
        if not self.use_local_db:
            return self._spanner_load_process_details(p_id, v_id)

        process_details = self.get_process_details(p_id)
        if not process_details:
            return None

        final_v_id = v_id
        if not final_v_id and process_details["version"]:
            final_v_id = str(process_details["version"]["id"])

        conn = self._get_connection()
        graph_data = {}
        versions = []
        try:
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM process_version WHERE process_id = ? ORDER BY version_num DESC", (p_id,))
            versions = [dict(v) for v in cursor.fetchall()]

            if final_v_id:
                cursor.execute("""
                    SELECT s.*, r.name as role_name, r.type as role_type 
                    FROM swimlane s 
                    LEFT JOIN role r ON s.role_id = r.id 
                    WHERE s.version_id = ? ORDER BY s.lane_order
                """, (final_v_id,))
                v_swimlanes = [dict(s) for s in cursor.fetchall()]
                sl_ids = [str(s["id"]) for s in v_swimlanes]
                
                v_nodes = []
                v_transitions = []
                if sl_ids:
                    placeholders = ','.join(['?'] * len(sl_ids))
                    cursor.execute(f"SELECT * FROM process_node WHERE swimlane_id IN ({placeholders})", tuple(sl_ids))
                    v_nodes = [dict(n) for n in cursor.fetchall()]
                    n_ids = [str(n["id"]) for n in v_nodes]
                    
                    if n_ids:
                        n_placeholders = ','.join(['?'] * len(n_ids))
                        cursor.execute(f"SELECT * FROM process_transition WHERE from_node_id IN ({n_placeholders})", tuple(n_ids))
                        v_transitions = [dict(t) for t in cursor.fetchall()]
                
                graph_data = {
                    "nodes": v_nodes,
                    "transitions": v_transitions,
                    "swimlanes": v_swimlanes
                }
        finally:
            conn.close()

        return {
            "process": process_details["process"],
            "versions": versions,
            "selectedVersionId": final_v_id,
            "graphData": graph_data
        }

    def get_process_details(self, process_id: str) -> Optional[Dict]:
        if not self.use_local_db:
            return None # Replaced by load_process_details for Spanner
        
        process_id = int(process_id) if process_id else None
        conn = self._get_connection()
        if not conn: return None
        
        try:
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM process WHERE id = ?", (process_id,))
            p_row = cursor.fetchone()
            if not p_row: return None
            
            process_data = dict(p_row)
            
            cursor.execute("SELECT * FROM process_version WHERE process_id = ? ORDER BY version_num DESC LIMIT 1", (process_id,))
            v_row = cursor.fetchone()
            
            process_def = {
                "process": process_data,
                "version": dict(v_row) if v_row else None,
                "roles": [],
                "swimlanes": [],
                "nodes": [],
                "transitions": [],
                "dependencies": []
            }
            if not v_row: return process_def
            vid = v_row["id"]
            
            cursor.execute("SELECT * FROM role")
            process_def["roles"] = [dict(r) for r in cursor.fetchall()]
            
            cursor.execute("""
                SELECT s.*, r.name as role_name, r.type as role_type 
                FROM swimlane s 
                LEFT JOIN role r ON s.role_id = r.id 
                WHERE s.version_id = ? ORDER BY s.lane_order
            """, (vid,))
            swimlanes = [dict(s) for s in cursor.fetchall()]
            process_def["swimlanes"] = swimlanes
            
            swimlane_ids = [s["id"] for s in swimlanes]
            
            if swimlane_ids:
                placeholders = ','.join(['?'] * len(swimlane_ids))
                cursor.execute(f"SELECT * FROM process_node WHERE swimlane_id IN ({placeholders})", tuple(swimlane_ids))
                nodes = [dict(n) for n in cursor.fetchall()]
                
                for n in nodes:
                    if "metadata" in n and isinstance(n["metadata"], str) and n["metadata"]:
                         try:
                             n["metadata"] = json.loads(n["metadata"])
                         except:
                             pass
                process_def["nodes"] = nodes
                node_ids = [n["id"] for n in nodes]
                
                if node_ids:
                    node_placeholders = ','.join(['?'] * len(node_ids))
                    cursor.execute(f"SELECT * FROM process_transition WHERE from_node_id IN ({node_placeholders})", tuple(node_ids))
                    process_def["transitions"] = [dict(t) for t in cursor.fetchall()]

            cursor.execute("SELECT * FROM process_dependency WHERE upstream_process_id = ? OR downstream_process_id = ?", (process_id, process_id))
            process_def["dependencies"] = [dict(d) for d in cursor.fetchall()]

            return process_def
            
        except Exception as e:
            logger.error(f"Error getting process details: {e}")
            return None
        finally:
            conn.close()

    # --- Spanner Methods ---

    def _row_to_dict(self, row, fields):
        d = {}
        for i, field in enumerate(fields):
            k = field.name
            v = row[i]
            if isinstance(v, int) and (k == "id" or k.endswith("_id")):
                d[k] = str(v)
            else:
                d[k] = v
        return d

    def _spanner_find_processes(self, filter_name: str = None) -> List[Dict]:
        query = "SELECT id, name, process_key, owner_id FROM process"
        params = {}
        param_types = {}
        if filter_name:
            query += " WHERE name LIKE @filter_name"
            params["filter_name"] = f"%{filter_name}%"
            from google.cloud.spanner_v1 import param_types as spanner_param_types
            param_types["filter_name"] = spanner_param_types.STRING

        results = []
        with self.database.snapshot(multi_use=True) as snapshot:
            rows = snapshot.execute_sql(query, params=params, param_types=param_types)
            for row in list(rows):
                results.append(self._row_to_dict(row, rows.fields))
        return results

    def _spanner_get_process_map(self) -> Dict:
        with self.database.snapshot(multi_use=True) as snapshot:
            p_rows = snapshot.execute_sql("SELECT * FROM process")
            processes = [self._row_to_dict(p, p_rows.fields) for p in list(p_rows)]
            
            d_rows = snapshot.execute_sql("SELECT * FROM process_dependency")
            dependencies = [self._row_to_dict(d, d_rows.fields) for d in list(d_rows)]
            
            return { "processes": processes, "dependencies": dependencies }

    def _spanner_load_process_details(self, p_id: str, v_id: str = None) -> Optional[Dict]:
        process_id = int(p_id) if p_id else None
        if not process_id: return None
        
        from google.cloud.spanner_v1 import param_types as spanner_param_types
        
        graph_data = {}
        versions = []
        process_data = None
        
        with self.database.snapshot(multi_use=True) as snapshot:
            p_iter = snapshot.execute_sql(
                "SELECT * FROM process WHERE id = @pid",
                params={"pid": process_id},
                param_types={"pid": spanner_param_types.INT64}
            )
            p_rows = list(p_iter)
            if not p_rows: return None
            process_data = self._row_to_dict(p_rows[0], p_iter.fields)
            
            v_all_iter = snapshot.execute_sql(
                "SELECT * FROM process_version WHERE process_id = @pid ORDER BY version_num DESC",
                params={"pid": process_id},
                param_types={"pid": spanner_param_types.INT64}
            )
            versions = [self._row_to_dict(v, v_all_iter.fields) for v in list(v_all_iter)]
            
            final_v_id = v_id
            if not final_v_id and versions:
                final_v_id = versions[0]["id"]
            
            if final_v_id:
                vid_int = int(final_v_id)
                s_iter = snapshot.execute_sql(
                    "SELECT s.*, r.name as role_name, r.type as role_type FROM swimlane s LEFT JOIN role r ON s.role_id = r.id WHERE s.version_id = @vid ORDER BY s.lane_order",
                    params={"vid": vid_int},
                    param_types={"vid": spanner_param_types.INT64}
                )
                v_swimlanes = [self._row_to_dict(s, s_iter.fields) for s in list(s_iter)]
                sl_ids = [int(s["id"]) for s in v_swimlanes]
                
                v_nodes = []
                v_transitions = []
                if sl_ids:
                    n_iter = snapshot.execute_sql(
                        "SELECT * FROM process_node WHERE swimlane_id IN UNNEST(@sids)",
                        params={"sids": sl_ids},
                        param_types={"sids": spanner_param_types.Array(spanner_param_types.INT64)}
                    )
                    v_nodes = [self._row_to_dict(n, n_iter.fields) for n in list(n_iter)]
                    for n in v_nodes:
                        if "metadata" in n and n["metadata"]:
                            if hasattr(n["metadata"], "keys"):
                                n["metadata"] = dict(n["metadata"])
                    n_ids = [int(n["id"]) for n in v_nodes]
                    
                    if n_ids:
                        t_iter = snapshot.execute_sql(
                            "SELECT * FROM process_transition WHERE from_node_id IN UNNEST(@nids)",
                            params={"nids": n_ids},
                            param_types={"nids": spanner_param_types.Array(spanner_param_types.INT64)}
                        )
                        v_transitions = [self._row_to_dict(t, t_iter.fields) for t in list(t_iter)]
                
                graph_data = {
                    "nodes": v_nodes,
                    "transitions": v_transitions,
                    "swimlanes": v_swimlanes
                }

        return {
            "process": process_data,
            "versions": versions,
            "selectedVersionId": str(final_v_id) if final_v_id else None,
            "graphData": graph_data
        }
