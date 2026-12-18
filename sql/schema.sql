-- Schema of the air-quality API (SQLite).
-- One row per station, one row per measurement; (station_id, sensor, measured_at)
-- is unique so that sending the same measurement twice never creates a duplicate.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stations (
    station_id  INTEGER PRIMARY KEY,
    code        TEXT    NOT NULL UNIQUE,          -- e.g. 'LNK-01'
    city        TEXT    NOT NULL,
    latitude    REAL    NOT NULL CHECK (latitude  BETWEEN -90  AND 90),
    longitude   REAL    NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS readings (
    reading_id  INTEGER PRIMARY KEY,
    station_id  INTEGER NOT NULL REFERENCES stations(station_id) ON DELETE CASCADE,
    sensor      TEXT    NOT NULL CHECK (sensor IN ('pm25', 'temperature', 'humidity')),
    value       REAL    NOT NULL,
    measured_at TEXT    NOT NULL,                 -- ISO 8601, UTC, e.g. '2026-12-01T13:00:00Z'
    UNIQUE (station_id, sensor, measured_at)
);

-- The list endpoint filters by station, sensor and time; this index serves all three.
CREATE INDEX IF NOT EXISTS ix_readings_station_sensor_time
    ON readings (station_id, sensor, measured_at);
