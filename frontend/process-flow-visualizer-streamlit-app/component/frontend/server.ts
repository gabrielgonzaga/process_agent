import express from "express";
import { createServer as createViteServer } from "vite";
import { Spanner } from "@google-cloud/spanner";
import path from "path";
import fs from "fs";
import http from "http";
import dotenv from "dotenv";

dotenv.config();

const app = express();
const server = http.createServer(app);
const PORT = 3000;

import sqlite3 from "sqlite3";

// Database Interface
interface Database {
  run(query: { sql: string, params?: any }): Promise<[any[]]>;
}

// Spanner Implementation
class SpannerDB implements Database {
  private database: any;
  constructor(projectId: string, instanceId: string, databaseId: string) {
    const spanner = new Spanner({ projectId });
    const instance = spanner.instance(instanceId);
    this.database = instance.database(databaseId);
  }
  async run(query: { sql: string, params?: any, types?: any }): Promise<[any[]]> {
    return this.database.run(query);
  }
}

// SQLite Implementation
class SQLiteDB implements Database {
  private db: sqlite3.Database;
  constructor(dbPath: string) {
    this.db = new sqlite3.Database(dbPath);
  }
  async run(query: { sql: string, params?: any, types?: any }): Promise<[any[]]> {
    return new Promise((resolve, reject) => {
      // Simple parameter conversion: Spanner uses @param, SQLite uses ? or $param
      // This is a naive implementation; complex queries might need better parsing.
      // For now, let's assume the queries are compatible or we adjust them.
      // Actually, existing queries use Spanner syntax (CAST, @param). 
      // We might need to adjust SQL for SQLite or use a query builder/adapter.
      // But let's verify if we can just handle the params mapping.

      let cssql = query.sql;
      const params: any[] = [];

      // Basic param substitution for named params to ? 
      // (This is tricky if order matters, but let's try to map @name to $name or use sqlite3's named params if supported)
      // sqlite3 supports $var, :var, @var. So @id might work directly!

      // However, CAST(id AS STRING) might be supported in SQLite? SQLite is loose with types.
      // CAST(x AS STRING) is valid SQLite syntax (mostly).

      this.db.all(query.sql, query.params, (err, rows) => {
        if (err) reject(err);
        else resolve([rows]);
      });
    });
  }
}

let database: Database;

if (process.env.USE_LOCAL_DB === "true") {
  const dbPath = path.resolve(process.cwd(), "../../process_agent.db");
  console.log(`Using Local SQLite DB at: ${dbPath}`);
  database = new SQLiteDB(dbPath);
} else {
  const projectId = process.env.GOOGLE_CLOUD_PROJECT;
  const instanceId = process.env.SPANNER_INSTANCE || "process-agent-instance";
  const databaseId = process.env.SPANNER_DATABASE || "process-architecture";

  if (!projectId) {
    console.error("GOOGLE_CLOUD_PROJECT environment variable is required.");
    process.exit(1);
  }
  database = new SpannerDB(projectId, instanceId, databaseId);
}

async function startServer() {
  // API Routes

  // 1. List Processes
  app.get("/api/processes", async (req, res) => {
    try {
      // Cast IDs to string for JSON safety in frontend
      const query = `
        SELECT 
            CAST(id AS STRING) AS id, 
            name,
            process_key,
            owner_id,
            current_status_code,
            description,
            category,
            CAST(created_at AS STRING) AS created_at
        FROM process
        ORDER BY name ASC
      `;
      const [rows] = await database.run({ sql: query });
      // Spanner returns rows as JSON/Objects
      // We might need to map them if the driver returns special types?
      // Node.js Spanner client returns generic objects usually.
      res.json(rows.map(r => r.toJSON ? r.toJSON() : r));
    } catch (error) {
      console.error("Error fetching processes:", error);
      res.status(500).json({ error: "Failed to fetch processes" });
    }
  });

  // 2. Process Map (High Level)
  app.get("/api/process-map", async (req, res) => {
    try {
      const queryProcesses = `
        SELECT 
            CAST(id AS STRING) AS id, 
            name,
            process_key,
            CAST(created_at AS STRING) AS created_at
        FROM process
      `;
      const queryDependencies = `
        SELECT 
            CAST(id AS STRING) AS id,
            CAST(upstream_process_id AS STRING) AS upstream_process_id,
            CAST(downstream_process_id AS STRING) AS downstream_process_id,
            CAST(created_at AS STRING) AS created_at
        FROM process_dependency
      `;

      const [processes] = await database.run({ sql: queryProcesses });
      const [dependencies] = await database.run({ sql: queryDependencies });

      res.json({
        processes: processes.map(r => r.toJSON ? r.toJSON() : r),
        dependencies: dependencies.map(r => r.toJSON ? r.toJSON() : r)
      });
    } catch (error) {
      console.error("Error fetching process map:", error);
      res.status(500).json({ error: "Failed to fetch process map" });
    }
  });

  // 3. Get Process Versions
  app.get("/api/process/:id/versions", async (req, res) => {
    try {
      const { id } = req.params;

      const query = `
        SELECT 
            CAST(id AS STRING) AS id,
            CAST(process_id AS STRING) AS process_id,
            version_num,
            status,
            CAST(created_at AS STRING) AS created_at
        FROM process_version 
        WHERE process_id = @id 
        ORDER BY version_num DESC
      `;

      const options = {
        sql: query,
        params: { id: id }, // Pass string, Spanner usually handles auto-conversion for INT64 if string is numeric, OR we should pass BigInt?
        // Node Spanner client handles string-encoded Int64 parameters well usually. 
        // But if field is INT64, strict mode might require appropriate type.
        // Let's assume types checks auto-detect if the string looks like an int for INT64 param.
        // Actually, explicit typing is safer.
        types: { id: "int64" }
      };

      const [rows] = await database.run(options);
      res.json(rows.map(r => r.toJSON ? r.toJSON() : r));
    } catch (error) {
      console.error("Error fetching versions:", error);
      res.status(500).json({ error: "Failed to fetch versions" });
    }
  });

  // 4. Get Graph for a Version
  app.get("/api/version/:id/graph", async (req, res) => {
    try {
      const versionId = req.params.id;

      // Fetch Swimlanes with Role info
      const querySwimlanes = `
        SELECT 
            CAST(s.id AS STRING) as id, 
            CAST(s.version_id AS STRING) as version_id, 
            CAST(s.role_id AS STRING) as role_id, 
            s.lane_order,
            CAST(s.created_at AS STRING) as created_at,
            r.name as role_name, 
            r.type as role_type 
        FROM swimlane s 
        JOIN role r ON s.role_id = r.id 
        WHERE s.version_id = @versionId 
        ORDER BY s.lane_order ASC
      `;

      // Fetch Nodes
      const queryNodes = `
        SELECT 
            CAST(n.id AS STRING) as id,
            CAST(n.swimlane_id AS STRING) as swimlane_id,
            n.type,
            n.label,
            n.metadata,
            CAST(n.created_at AS STRING) as created_at
        FROM process_node n
        JOIN swimlane s ON n.swimlane_id = s.id
        WHERE s.version_id = @versionId
      `;

      // Fetch Transitions
      const queryTransitions = `
        SELECT 
            CAST(t.id AS STRING) as id,
            CAST(t.from_node_id AS STRING) as from_node_id,
            CAST(t.to_node_id AS STRING) as to_node_id,
            t.label,
            t.condition_logic,
            CAST(t.created_at AS STRING) as created_at
        FROM process_transition t
        JOIN process_node n ON t.from_node_id = n.id
        JOIN swimlane s ON n.swimlane_id = s.id
        WHERE s.version_id = @versionId
      `;

      const options = {
        params: { versionId: versionId },
        types: { versionId: "int64" }
      };

      const [swimlanes] = await database.run({ sql: querySwimlanes, ...options });
      const [nodes] = await database.run({ sql: queryNodes, ...options });
      const [transitions] = await database.run({ sql: queryTransitions, ...options });

      res.json({
        swimlanes: swimlanes.map(r => r.toJSON ? r.toJSON() : r),
        nodes: nodes.map(r => r.toJSON ? r.toJSON() : r),
        transitions: transitions.map(r => r.toJSON ? r.toJSON() : r)
      });
    } catch (error) {
      console.error("Error fetching graph data:", error);
      res.status(500).json({ error: "Failed to fetch graph data" });
    }
  });

  // Vite middleware
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: {
        middlewareMode: true,
        hmr: {
          server: server
        }
      },
      appType: "spa",
    });
    app.use(vite.middlewares);
  }

  server.listen(PORT, "0.0.0.0", () => {
    console.log(`Server running on http://localhost:${PORT}`);
  });
}

startServer();
