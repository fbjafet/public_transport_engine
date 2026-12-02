-- Migration 002: Add users, route_stops mapping, disruption_events status/source columns,
-- and a partial unique index so only one alert per disruption and channel can be published at a time.

PRAGMA foreign_keys = ON;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE CHECK (length(username) <= 80),
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'viewer' CHECK (role IN ('dispatcher', 'viewer')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE route_stops (
    route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE RESTRICT,
    stop_id INTEGER NOT NULL REFERENCES stops(id) ON DELETE RESTRICT,
    stop_sequence INTEGER NOT NULL CHECK (stop_sequence >= 1),
    PRIMARY KEY (route_id, stop_id),
    UNIQUE (route_id, stop_sequence)
);

ALTER TABLE disruption_events
    ADD COLUMN route_status TEXT NOT NULL DEFAULT 'delayed'
    CHECK (route_status IN ('delayed', 'diverted', 'suspended'));

ALTER TABLE disruption_events
    ADD COLUMN summary_source TEXT NOT NULL DEFAULT 'template'
    CHECK (summary_source IN ('ai', 'template'));

CREATE UNIQUE INDEX uq_service_alerts_one_published_per_channel
    ON service_alerts (disruption_id, channel)
    WHERE status = 'published';