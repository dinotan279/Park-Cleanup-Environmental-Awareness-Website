CREATE TABLE IF NOT EXISTS user (
    user_id       INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS area (
    area_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS cleanup_record (
    record_id         INTEGER PRIMARY KEY,
    area_id           INTEGER NOT NULL REFERENCES area(area_id),
    cleanup_date      TEXT    NOT NULL,  -- YYYY-MM-DD
    volunteers        INTEGER NOT NULL CHECK (volunteers >= 1),
    total_items       INTEGER NOT NULL CHECK (total_items >= 0),
    plastic_weight    REAL    NOT NULL DEFAULT 0 CHECK (plastic_weight >= 0), -- kg
    paper_weight      REAL    NOT NULL DEFAULT 0 CHECK (paper_weight >= 0),
    metal_weight      REAL    NOT NULL DEFAULT 0 CHECK (metal_weight >= 0),
    other_weight      REAL    NOT NULL DEFAULT 0 CHECK (other_weight >= 0),
    cleanliness_score INTEGER NOT NULL CHECK (cleanliness_score BETWEEN 1 AND 10),
    weather           TEXT    CHECK (weather IN ('Sunny','Cloudy','Rainy')),
    ground_condition  TEXT    CHECK (ground_condition IN ('Dry','Wet')),
    notes             TEXT
);

CREATE TABLE IF NOT EXISTS record_photo (
    record_id INTEGER NOT NULL REFERENCES cleanup_record(record_id) ON DELETE CASCADE,
    kind      TEXT    NOT NULL CHECK (kind IN ('before','after')),
    filename  TEXT    NOT NULL,
    PRIMARY KEY (record_id, kind)
);
