"""SQLite database access layer for the Multimodal Public Transit Disruption & Passenger Notification Engine.

All database connections go through get_connection(), which enforces foreign keys
and returns rows that can be accessed by column name (sqlite3.Row).
Schema creation and changes are managed by tools/migrate.py, never here.
"""

import os
import sqlite3


def get_connection():
    """Open a SQLite connection using DATABASE_PATH (default: app.db)."""
    db_path = os.environ.get("DATABASE_PATH", "app.db")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

def create_route(route_code, name, mode, status="normal"):
    """Insert a new route and return its new id."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO routes (route_code, name, mode, status)
                VALUES (?, ?, ?, ?)
                """,
                (route_code, name, mode, status),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_route(route_id):
    """Return one route by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM routes WHERE id = ?",
            (route_id,),
        ).fetchone()
    finally:
        conn.close()


def list_routes():
    """Return all routes ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM routes ORDER BY id").fetchall()
    finally:
        conn.close()


def update_route(route_id, route_code, name, mode, status):
    """Update a route by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE routes
                SET route_code = ?, name = ?, mode = ?, status = ?
                WHERE id = ?
                """,
                (route_code, name, mode, status, route_id),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM routes WHERE id = ?",
            (route_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_route(route_id):
    """Delete a route by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM routes WHERE id = ?",
                (route_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Stops
# ---------------------------------------------------------------------------

def create_stop(stop_code, name, latitude, longitude, has_digital_signage=0):
    """Insert a new stop and return its new id."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO stops (stop_code, name, latitude, longitude, has_digital_signage)
                VALUES (?, ?, ?, ?, ?)
                """,
                (stop_code, name, latitude, longitude, has_digital_signage),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_stop(stop_id):
    """Return one stop by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM stops WHERE id = ?",
            (stop_id,),
        ).fetchone()
    finally:
        conn.close()


def list_stops():
    """Return all stops ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM stops ORDER BY id").fetchall()
    finally:
        conn.close()


def update_stop(stop_id, stop_code, name, latitude, longitude, has_digital_signage):
    """Update a stop by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE stops
                SET stop_code = ?, name = ?, latitude = ?, longitude = ?, has_digital_signage = ?
                WHERE id = ?
                """,
                (stop_code, name, latitude, longitude, has_digital_signage, stop_id),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM stops WHERE id = ?",
            (stop_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_stop(stop_id):
    """Delete a stop by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM stops WHERE id = ?",
                (stop_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Trips
# ---------------------------------------------------------------------------

def create_trip(
    route_id,
    headsign,
    scheduled_departure,
    delay_minutes=0,
    status="scheduled",
):
    """Insert a new trip and return its new id."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO trips (route_id, headsign, scheduled_departure, delay_minutes, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (route_id, headsign, scheduled_departure, delay_minutes, status),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_trip(trip_id):
    """Return one trip by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone()
    finally:
        conn.close()


def list_trips():
    """Return all trips ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM trips ORDER BY id").fetchall()
    finally:
        conn.close()


def update_trip(
    trip_id,
    route_id,
    headsign,
    scheduled_departure,
    delay_minutes,
    status,
):
    """Update a trip by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE trips
                SET route_id = ?, headsign = ?, scheduled_departure = ?, delay_minutes = ?, status = ?
                WHERE id = ?
                """,
                (route_id, headsign, scheduled_departure, delay_minutes, status, trip_id),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_trip(trip_id):
    """Delete a trip by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM trips WHERE id = ?",
                (trip_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Disruption Events
# ---------------------------------------------------------------------------

def create_disruption_event(
    route_id,
    raw_driver_note,
    affected_stop_id=None,
    affected_trip_id=None,
    severity="minor",
    diversion_summary=None,
    status="open",
    created_at=None,
    resolved_at=None,
):
    """Insert a new disruption event and return its new id."""
    conn = get_connection()
    try:
        with conn:
            if created_at is None:
                cursor = conn.execute(
                    """
                    INSERT INTO disruption_events (
                        route_id,
                        affected_stop_id,
                        affected_trip_id,
                        raw_driver_note,
                        severity,
                        diversion_summary,
                        status,
                        resolved_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        route_id,
                        affected_stop_id,
                        affected_trip_id,
                        raw_driver_note,
                        severity,
                        diversion_summary,
                        status,
                        resolved_at,
                    ),
                )
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO disruption_events (
                        route_id,
                        affected_stop_id,
                        affected_trip_id,
                        raw_driver_note,
                        severity,
                        diversion_summary,
                        status,
                        created_at,
                        resolved_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        route_id,
                        affected_stop_id,
                        affected_trip_id,
                        raw_driver_note,
                        severity,
                        diversion_summary,
                        status,
                        created_at,
                        resolved_at,
                    ),
                )
            return cursor.lastrowid
    finally:
        conn.close()


def get_disruption_event(event_id):
    """Return one disruption event by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM disruption_events WHERE id = ?",
            (event_id,),
        ).fetchone()
    finally:
        conn.close()


def list_disruption_events():
    """Return all disruption events ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM disruption_events ORDER BY id").fetchall()
    finally:
        conn.close()


def update_disruption_event(
    event_id,
    route_id,
    raw_driver_note,
    affected_stop_id=None,
    affected_trip_id=None,
    severity="minor",
    diversion_summary=None,
    status="open",
    resolved_at=None,
):
    """Update a disruption event by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE disruption_events
                SET route_id = ?,
                    affected_stop_id = ?,
                    affected_trip_id = ?,
                    raw_driver_note = ?,
                    severity = ?,
                    diversion_summary = ?,
                    status = ?,
                    resolved_at = ?
                WHERE id = ?
                """,
                (
                    route_id,
                    affected_stop_id,
                    affected_trip_id,
                    raw_driver_note,
                    severity,
                    diversion_summary,
                    status,
                    resolved_at,
                    event_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM disruption_events WHERE id = ?",
            (event_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_disruption_event(event_id):
    """Delete a disruption event by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM disruption_events WHERE id = ?",
                (event_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Service Alerts
# ---------------------------------------------------------------------------

def create_service_alert(
    disruption_id,
    mode,
    channel,
    tone,
    message_body,
    status="draft",
    published_at=None,
):
    """Insert a new service alert and return its new id."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO service_alerts (
                    disruption_id,
                    mode,
                    channel,
                    tone,
                    message_body,
                    status,
                    published_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    disruption_id,
                    mode,
                    channel,
                    tone,
                    message_body,
                    status,
                    published_at,
                ),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_service_alert(alert_id):
    """Return one service alert by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM service_alerts WHERE id = ?",
            (alert_id,),
        ).fetchone()
    finally:
        conn.close()


def list_service_alerts():
    """Return all service alerts ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM service_alerts ORDER BY id").fetchall()
    finally:
        conn.close()


def update_service_alert(
    alert_id,
    disruption_id,
    mode,
    channel,
    tone,
    message_body,
    status,
    published_at=None,
):
    """Update a service alert by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE service_alerts
                SET disruption_id = ?,
                    mode = ?,
                    channel = ?,
                    tone = ?,
                    message_body = ?,
                    status = ?,
                    published_at = ?
                WHERE id = ?
                """,
                (
                    disruption_id,
                    mode,
                    channel,
                    tone,
                    message_body,
                    status,
                    published_at,
                    alert_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM service_alerts WHERE id = ?",
            (alert_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_service_alert(alert_id):
    """Delete a service alert by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM service_alerts WHERE id = ?",
                (alert_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()
