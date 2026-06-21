CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    height_cm REAL NOT NULL,
    handedness TEXT NOT NULL,
    weight_kg REAL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL,
    video_filename TEXT NOT NULL,
    video_object_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    fidelity_tier TEXT,
    analysis_result TEXT,
    error_message TEXT,
    upload_metadata TEXT,
    uploaded_artifacts TEXT
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
