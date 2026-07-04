-- =============================================================
-- schema.sql — Civic Planner AI
-- =============================================================
-- Single-file schema for the SQLite database.
-- Executed once during first startup by dao/db.py.
-- =============================================================

CREATE TABLE IF NOT EXISTS proposals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    latitude        REAL    NOT NULL,
    longitude       REAL    NOT NULL,
    address         TEXT    NOT NULL DEFAULT '',
    project_type    TEXT    NOT NULL,
    budget          REAL    NOT NULL,
    objective       TEXT,

    -- Scores (individual dimensions, 0–10)
    score_accessibility         REAL,
    score_community_benefit     REAL,
    score_environmental_impact  REAL,
    score_traffic_impact        REAL,
    score_economic_impact       REAL,
    score_cost_effectiveness    REAL,

    -- Aggregate
    suitability     REAL,
    confidence      REAL,

    -- Decision
    risk_level          TEXT,
    recommendation      TEXT,
    reason              TEXT,
    alternative_suggestion TEXT,
    ai_report           TEXT,
    evidence_used       TEXT    NOT NULL DEFAULT '[]',

    -- Nearby infrastructure snapshot (JSON array)
    nearby_facilities   TEXT    NOT NULL DEFAULT '[]',

    -- Full geographic context returned by Overpass (JSON object)
    geo_context         TEXT    NOT NULL DEFAULT '{}',

    -- Analysis status
    status              TEXT    NOT NULL DEFAULT 'pending'
);

-- Index for common listing queries
CREATE INDEX IF NOT EXISTS idx_proposals_project_type
    ON proposals (project_type);
CREATE INDEX IF NOT EXISTS idx_proposals_recommendation
    ON proposals (recommendation);
CREATE INDEX IF NOT EXISTS idx_proposals_created_at
    ON proposals (created_at DESC);
