-- schema.sql — SQLite schema (default engine). PostgreSQL twin: schema_pg.sql — keep both in sync.
-- Applied idempotently by engine.init_schema().
-- Tables per the plan: farm, observations, diagnoses, advisories, livestock.

CREATE TABLE IF NOT EXISTS farm (
    farm_id     TEXT PRIMARY KEY,
    phone       TEXT UNIQUE,
    pin         TEXT,            -- salted PBKDF2 hash (pin_hash.py); legacy rows upgraded on login
    farmer_name TEXT,
    location    TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS livestock (
    animal_id   TEXT PRIMARY KEY,
    farm_id     TEXT NOT NULL REFERENCES farm(farm_id),
    species     TEXT,
    tag_number  TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- One row per analysis run (crop photo, livestock photo, or voice-only check)
CREATE TABLE IF NOT EXISTS observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id         TEXT NOT NULL REFERENCES farm(farm_id),
    animal_id       TEXT REFERENCES livestock(animal_id),   -- NULL for crop observations
    domain          TEXT NOT NULL CHECK (domain IN ('crop','livestock')),
    image_prediction TEXT,
    visual_confidence REAL,
    farmer_text     TEXT,
    sensor_json     TEXT,           -- raw JSON of contract #4, if any
    route           TEXT CHECK (route IN ('local','cloud')),
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS diagnoses (
    diagnosis_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    observation_id  INTEGER NOT NULL REFERENCES observations(observation_id),
    condition       TEXT NOT NULL,
    certainty       TEXT,            -- 'possible' | 'confirmed' | 'insufficient_evidence'
    final_confidence REAL,
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS advisories (
    advisory_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    diagnosis_id    INTEGER NOT NULL REFERENCES diagnoses(diagnosis_id),
    source          TEXT CHECK (source IN ('local_offline','cloud_gemini')),
    summary         TEXT,
    actions_json    TEXT,            -- JSON list of action strings
    warning         TEXT,
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_observations_farm ON observations(farm_id);
CREATE INDEX IF NOT EXISTS idx_diagnoses_observation ON diagnoses(observation_id);

-- Region alerts published by the admin portal (shown on farmer dashboards / voice assistant briefing).
-- region NULL = all regions. message_hi is optional hand-written Hindi (no machine translation needed).
CREATE TABLE IF NOT EXISTS region_alerts (
    alert_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    region      TEXT,
    domain      TEXT CHECK (domain IN ('crop','livestock') OR domain IS NULL),
    severity    TEXT NOT NULL DEFAULT 'medium' CHECK (severity IN ('low','medium','high')),
    title       TEXT NOT NULL,
    message     TEXT NOT NULL,
    title_hi    TEXT,
    message_hi  TEXT,
    expires_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------------
-- Farm-cycle features (Plan -> Grow -> Sell, livestock care, Saathi chat)
-- ---------------------------------------------------------------------------

-- A crop the farmer is growing this season (Grow tracker).
CREATE TABLE IF NOT EXISTS crop_plans (
    plan_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id     TEXT NOT NULL REFERENCES farm(farm_id),
    crop        TEXT NOT NULL,
    area_acres  REAL,
    sowing_date TEXT NOT NULL,          -- YYYY-MM-DD
    status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','harvested','abandoned')),
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_crop_plans_farm ON crop_plans(farm_id);

-- Calendar tasks the farmer ticked off (task_key comes from the crop calendar JSON).
CREATE TABLE IF NOT EXISTS plan_task_done (
    plan_id     INTEGER NOT NULL REFERENCES crop_plans(plan_id) ON DELETE CASCADE,
    task_key    TEXT NOT NULL,
    done_at     TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (plan_id, task_key)
);

-- Vaccination / deworming events per animal (livestock reminders are computed from these).
CREATE TABLE IF NOT EXISTS animal_events (
    event_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id   TEXT NOT NULL REFERENCES livestock(animal_id) ON DELETE CASCADE,
    event_type  TEXT NOT NULL,          -- care-schedule key, e.g. fmd_vaccine, deworming
    event_date  TEXT NOT NULL,          -- YYYY-MM-DD
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_animal_events_animal ON animal_events(animal_id);

-- Kisan Saathi conversation turns (short memory for follow-up questions).
CREATE TABLE IF NOT EXISTS chat_messages (
    message_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id     TEXT NOT NULL REFERENCES farm(farm_id),
    session_id  TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('user','assistant')),
    content     TEXT NOT NULL,
    meta_json   TEXT,                   -- route, tools used, citations
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_messages(farm_id, session_id, message_id);

-- Farm details the farmer chooses to share; personalise Plan / Schemes / Sell / weather (all optional).
CREATE TABLE IF NOT EXISTS farm_profile (
    farm_id        TEXT PRIMARY KEY REFERENCES farm(farm_id),
    district       TEXT,                -- village / district, for weather and mandi distance
    acres          REAL,
    irrigation     TEXT CHECK (irrigation IN ('rainfed','limited','assured')),
    crops_json     TEXT,                -- crops the farmer usually grows, catalog keys
    animals_json   TEXT,                -- {"cattle": 2, "goat": 3}
    owns_land      INTEGER,             -- 1 / 0 / NULL (not answered)
    category       TEXT,                -- general / obc / sc / st (schemes)
    is_woman       INTEGER,
    language       TEXT CHECK (language IN ('en','hi')),
    updated_at     TEXT DEFAULT (datetime('now'))
);

-- Kisan Saathi dialogue state per conversation: pending question, last answer (for "repeat"), expected photo.
CREATE TABLE IF NOT EXISTS chat_state (
    farm_id     TEXT NOT NULL REFERENCES farm(farm_id),
    session_id  TEXT NOT NULL,
    state_json  TEXT NOT NULL,
    updated_at  TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (farm_id, session_id)
);

-- Safety events for the admin portal (self-harm cues, harmful requests, injections, notifiable disease).
CREATE TABLE IF NOT EXISTS safety_events (
    event_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id     TEXT,
    session_id  TEXT,
    source      TEXT NOT NULL,          -- saathi / diagnosis
    category    TEXT NOT NULL,
    severity    TEXT NOT NULL CHECK (severity IN ('low','medium','high')),
    excerpt     TEXT,                   -- PII-redacted, truncated
    action      TEXT,                   -- what the system did
    region      TEXT,
    reviewed    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_safety_created ON safety_events(created_at);
