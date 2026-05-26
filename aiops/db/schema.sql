-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- ── Incidents ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS incidents (
    id              SERIAL PRIMARY KEY,
    incident_id     VARCHAR(100) UNIQUE NOT NULL,
    service_name    TEXT NOT NULL,
    alert_type      TEXT NOT NULL,
    severity        TEXT NOT NULL DEFAULT 'medium',
    region          TEXT NOT NULL DEFAULT 'us-east-1',
    status          TEXT NOT NULL DEFAULT 'open',
    raw_alarm       JSONB,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ── Investigation steps ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS investigation_steps (
    id              SERIAL PRIMARY KEY,
    incident_id     VARCHAR(100) NOT NULL REFERENCES incidents(incident_id),
    agent_name      TEXT NOT NULL,
    action          TEXT NOT NULL,
    tool_called     TEXT,
    tool_input      JSONB,
    result          TEXT,
    confidence      FLOAT,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ── Findings ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS findings (
    id              SERIAL PRIMARY KEY,
    incident_id     VARCHAR(100) NOT NULL REFERENCES incidents(incident_id),
    finding_type    TEXT NOT NULL,
    component       TEXT,
    details         TEXT,
    severity        TEXT DEFAULT 'medium',
    confidence_score FLOAT DEFAULT 0.0,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ── RCA Reports ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rca_reports (
    id              SERIAL PRIMARY KEY,
    incident_id     VARCHAR(100) UNIQUE NOT NULL REFERENCES incidents(incident_id),
    root_cause      TEXT,
    timeline        JSONB,
    affected_components TEXT[],
    remediation_steps   TEXT[],
    confidence_score    FLOAT DEFAULT 0.0,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ── Incident embeddings (for pgvector similarity search) ─────────────────────
CREATE TABLE IF NOT EXISTS incident_embeddings (
    id              SERIAL PRIMARY KEY,
    incident_id     VARCHAR(100) NOT NULL REFERENCES incidents(incident_id),
    summary         TEXT,
    embedding       vector(1536),
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_incident_embeddings_vec
    ON incident_embeddings USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- ── Indexes ───────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_incidents_status      ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_service     ON incidents(service_name);
CREATE INDEX IF NOT EXISTS idx_steps_incident        ON investigation_steps(incident_id);
CREATE INDEX IF NOT EXISTS idx_findings_incident     ON findings(incident_id);
