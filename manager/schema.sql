CREATE TABLE IF NOT EXISTS releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_name TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    image_tag TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('queued', 'building', 'scanning', 'deploying', 'healthy',
                   'monitoring', 'degraded', 'failed', 'rolling_back', 'rolled_back')
    ),
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT,
    error_rate REAL,
    p95_latency_ms REAL,
    observation_seconds INTEGER,
    rollback_reason TEXT
);

CREATE INDEX IF NOT EXISTS idx_releases_created_at
    ON releases(created_at DESC);
