
-- 1. Process Status Reference
CREATE TABLE process_status (
    code STRING(MAX) NOT NULL,
    label STRING(MAX) NOT NULL,
    description STRING(MAX),
) PRIMARY KEY (code);

-- 2. The Container
CREATE TABLE process (
    id INT64 NOT NULL,
    name STRING(MAX) NOT NULL,
    process_key STRING(MAX) NOT NULL,
    owner_id STRING(MAX),
    current_status_code STRING(MAX),
    description STRING(MAX),
    category STRING(MAX) DEFAULT ( 'Uncategorized' ),
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_ProcessStatus FOREIGN KEY (current_status_code) REFERENCES process_status(code)
) PRIMARY KEY (id);

-- 3. Version Control
CREATE TABLE process_version (
    id INT64 NOT NULL,
    process_id INT64 NOT NULL,
    version_num INT64 NOT NULL,
    status STRING(MAX) DEFAULT ( 'DRAFT' ),
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_VersionProcess FOREIGN KEY (process_id) REFERENCES process(id)
) PRIMARY KEY (id);

-- 4. Roles
CREATE TABLE role (
    id INT64 NOT NULL,
    name STRING(MAX) NOT NULL,
    type STRING(MAX) NOT NULL,
) PRIMARY KEY (id);

-- 5. Swimlanes
CREATE TABLE swimlane (
    id INT64 NOT NULL,
    version_id INT64,
    role_id INT64,
    lane_order INT64 DEFAULT (0),
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_SwimlaneVersion FOREIGN KEY (version_id) REFERENCES process_version(id),
    CONSTRAINT FK_SwimlaneRole FOREIGN KEY (role_id) REFERENCES role(id)
) PRIMARY KEY (id);

-- 6. Nodes (Tasks)
CREATE TABLE process_node (
    id INT64 NOT NULL,
    swimlane_id INT64,
    type STRING(MAX) NOT NULL,
    label STRING(MAX) NOT NULL,
    metadata JSON,
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_NodeSwimlane FOREIGN KEY (swimlane_id) REFERENCES swimlane(id)
) PRIMARY KEY (id);

-- 7. Transitions (Flows)
CREATE TABLE process_transition (
    id INT64 NOT NULL,
    from_node_id INT64,
    to_node_id INT64,
    label STRING(MAX),
    condition_logic STRING(MAX),
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_TransFromNode FOREIGN KEY (from_node_id) REFERENCES process_node(id),
    CONSTRAINT FK_TransToNode FOREIGN KEY (to_node_id) REFERENCES process_node(id)
) PRIMARY KEY (id);

-- 8. Dependencies (High Level)
CREATE TABLE process_dependency (
    id INT64 NOT NULL,
    upstream_process_id INT64,
    downstream_process_id INT64,
    type STRING(MAX) DEFAULT ( 'SEQUENCE' ),
    created_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    CONSTRAINT FK_DepUpstream FOREIGN KEY (upstream_process_id) REFERENCES process(id),
    CONSTRAINT FK_DepDownstream FOREIGN KEY (downstream_process_id) REFERENCES process(id)
) PRIMARY KEY (id);

-- 9. Process Changelog
CREATE TABLE process_changelog (
    id STRING(36) NOT NULL,
    process_version_id INT64,
    changed_at TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    changed_by STRING(MAX) NOT NULL,
    entity_table STRING(MAX) NOT NULL,
    entity_id INT64 NOT NULL,
    change_type STRING(MAX) NOT NULL,
    old_values JSON,
    new_values JSON,
) PRIMARY KEY (id);

-- 10. Process Communication Log
CREATE TABLE process_communication_log (
    id INT64 NOT NULL,
    process_id INT64 NOT NULL,
    communication_date TIMESTAMP DEFAULT (CURRENT_TIMESTAMP()),
    channel STRING(MAX),
    message STRING(MAX),
    acknowledgement BOOL DEFAULT (FALSE),
    sender STRING(MAX),
    recipient STRING(MAX),
    metadata JSON,
    CONSTRAINT FK_CommProcess FOREIGN KEY (process_id) REFERENCES process(id)
) PRIMARY KEY (id);
