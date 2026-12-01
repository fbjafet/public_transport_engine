-- Initial database schema for the Multimodal Public Transit Disruption & Passenger Notification Engine
-- SQLite syntax; dates and timestamps are stored as TEXT in ISO-8601 format (YYYY-MM-DD or YYYY-MM-DD HH:MM:SS).

PRAGMA foreign_keys = ON;

CREATE TABLE routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_code TEXT NOT NULL UNIQUE CHECK (length(route_code) <= 20), -- Required, unique, max 20 characters
    name TEXT NOT NULL CHECK (length(name) <= 150), -- Required, max 150 characters
    mode TEXT NOT NULL CHECK (mode IN ('bus', 'rail', 'luas')), -- Required, must be bus, rail, or luas
    status TEXT NOT NULL DEFAULT 'normal' CHECK (status IN ('normal', 'delayed', 'diverted', 'suspended')) -- Required, defaults to normal, restricted to valid route statuses
);

CREATE TABLE stops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stop_code TEXT NOT NULL UNIQUE CHECK (length(stop_code) <= 20), -- Required, unique, max 20 characters
    name TEXT NOT NULL CHECK (length(name) <= 150), -- Required, max 150 characters
    latitude REAL NOT NULL CHECK (latitude BETWEEN -90.0 AND 90.0), -- Required, valid latitude between -90.0 and 90.0
    longitude REAL NOT NULL CHECK (longitude BETWEEN -180.0 AND 180.0), -- Required, valid longitude between -180.0 and 180.0
    has_digital_signage INTEGER NOT NULL DEFAULT 0 CHECK (has_digital_signage IN (0, 1)) -- Required, defaults to 0, boolean flag (0 or 1)
);

CREATE TABLE trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE RESTRICT, -- Required, links to routes(id), blocks route deletion if trips exist
    headsign TEXT NOT NULL CHECK (length(headsign) <= 150), -- Required, max 150 characters
    scheduled_departure TEXT NOT NULL, -- Required, stored as ISO-8601 text (YYYY-MM-DD HH:MM:SS)
    delay_minutes INTEGER NOT NULL DEFAULT 0 CHECK (delay_minutes >= 0), -- Required, defaults to 0, cannot be negative
    status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'active', 'delayed', 'cancelled')) -- Required, defaults to scheduled, restricted to valid trip statuses
);

CREATE TABLE disruption_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE RESTRICT, -- Required, links to routes(id), blocks route deletion if events exist
    affected_stop_id INTEGER REFERENCES stops(id) ON DELETE RESTRICT, -- Optional, links to stops(id), blocks stop deletion if events exist
    affected_trip_id INTEGER REFERENCES trips(id) ON DELETE SET NULL, -- Optional, links to trips(id), clears link to NULL if trip is deleted
    raw_driver_note TEXT NOT NULL, -- Required, original note from driver or dispatcher
    severity TEXT NOT NULL DEFAULT 'minor' CHECK (severity IN ('minor', 'major', 'critical')), -- Required, defaults to minor, restricted to valid severities
    diversion_summary TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')), -- Required, defaults to open, restricted to open or resolved
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, -- Required, defaults to current timestamp in ISO-8601 text
    resolved_at TEXT
);

CREATE TABLE service_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disruption_id INTEGER NOT NULL REFERENCES disruption_events(id) ON DELETE RESTRICT, -- Required, links to disruption_events(id), blocks event deletion if alerts exist
    mode TEXT NOT NULL CHECK (mode IN ('bus', 'rail', 'luas')), -- Required, must be bus, rail, or luas
    channel TEXT NOT NULL CHECK (channel IN ('web', 'sms', 'signage')), -- Required, must be web, sms, or signage
    tone TEXT NOT NULL CHECK (tone IN ('urgent', 'informational')), -- Required, must be urgent or informational
    message_body TEXT NOT NULL CHECK (length(message_body) <= 500), -- Required, max 500 characters
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'archived')), -- Required, defaults to draft, restricted to valid alert statuses
    published_at TEXT
);
