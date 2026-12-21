CREATE TABLE IF NOT EXISTS user (
    user_id       INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    recovery_hash TEXT              -- hash of the one-time recovery code, used by Forgot password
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

-- Problems reported on the map. Anyone can report; pins with 3 flags are hidden.
CREATE TABLE IF NOT EXISTS issue (
    issue_id     INTEGER PRIMARY KEY,
    category     TEXT    NOT NULL CHECK (category IN ('litter','damage','bin','water')),
    status       TEXT    NOT NULL DEFAULT 'unsolved' CHECK (status IN ('unsolved','pending','solved')),
    description  TEXT    NOT NULL,
    lat          REAL    NOT NULL,
    lng          REAL    NOT NULL,
    reported_on  TEXT    NOT NULL,  -- YYYY-MM-DD
    created_at   TEXT    NOT NULL,  -- UTC date and time, for the hourly limit
    before_photo TEXT    NOT NULL,
    after_photo  TEXT,
    hidden       INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1)),
    reporter     TEXT    NOT NULL   -- salted hash of the network address, for rate limits only
);

CREATE TABLE IF NOT EXISTS issue_flag (
    issue_id INTEGER NOT NULL REFERENCES issue(issue_id) ON DELETE CASCADE,
    reason   TEXT    NOT NULL CHECK (reason IN ('image','spam','location','other')),
    reporter TEXT    NOT NULL,
    PRIMARY KEY (issue_id, reporter)
);
