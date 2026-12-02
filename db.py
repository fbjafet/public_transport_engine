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
# Users (for auth.py)
# ---------------------------------------------------------------------------

def create_user(username, password_hash, role="viewer", is_active=1):
    """Insert a new user and return its new id."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO users (username, password_hash, role, is_active)
                VALUES (?, ?, ?, ?)
                """,
                (username, password_hash, role, is_active),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_user(user_id):
    """Return one user by id, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_username(username):
    """Return one user by username, or None if not found."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    finally:
        conn.close()


def list_users():
    """Return all users ordered by id."""
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    finally:
        conn.close()


def update_user(user_id, username, password_hash, role, is_active):
    """Update a user by id. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE users
                SET username = ?, password_hash = ?, role = ?, is_active = ?
                WHERE id = ?
                """,
                (username, password_hash, role, is_active, user_id),
            )
            if cursor.rowcount == 0:
                return None
        return conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def delete_user(user_id):
    """Delete a user by id. Return True if deleted, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM users WHERE id = ?",
                (user_id,),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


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


def list_routes_ordered():
    """Return all routes ordered by mode then route_code (for dashboard.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM routes ORDER BY mode, route_code"
        ).fetchall()
    finally:
        conn.close()


def list_routes_with_stop_counts():
    """Return all routes with their mapped stop count (for routes_list.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT r.*, COUNT(rs.stop_id) AS stop_count
            FROM routes r
            LEFT JOIN route_stops rs ON rs.route_id = r.id
            GROUP BY r.id
            ORDER BY r.mode, r.route_code
            """
        ).fetchall()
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


def update_route_status(route_id, status):
    """Update only a route's status. Return the updated row, or None if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE routes SET status = ? WHERE id = ?",
                (status, route_id),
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
# Stops & Route-Stop Mapping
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


def add_stop_to_route(route_id, stop_id, stop_sequence):
    """Link a stop to a route at a given sequence position."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO route_stops (route_id, stop_id, stop_sequence)
                VALUES (?, ?, ?)
                """,
                (route_id, stop_id, stop_sequence),
            )
    finally:
        conn.close()


def remove_stop_from_route(route_id, stop_id):
    """Remove a stop from a route. Return True if removed, or False if not found."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM route_stops WHERE route_id = ? AND stop_id = ?",
                (route_id, stop_id),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


def list_stops_for_route(route_id):
    """Return all stops on a route ordered by stop_sequence (for route_detail.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT s.*, rs.stop_sequence
            FROM stops s
            JOIN route_stops rs ON rs.stop_id = s.id
            WHERE rs.route_id = ?
            ORDER BY rs.stop_sequence
            """,
            (route_id,),
        ).fetchall()
    finally:
        conn.close()


def list_stops_with_route_ids():
    """Return all stops ordered by name with comma-separated route_ids (for disruption_new.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT s.*, COALESCE(GROUP_CONCAT(rs.route_id), '') AS route_ids
            FROM stops s
            LEFT JOIN route_stops rs ON rs.stop_id = s.id
            GROUP BY s.id
            ORDER BY s.name
            """
        ).fetchall()
    finally:
        conn.close()


def is_stop_on_route(route_id, stop_id):
    """Return True if the stop belongs to the route, else False."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT 1 FROM route_stops
            WHERE route_id = ? AND stop_id = ?
            LIMIT 1
            """,
            (route_id, stop_id),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def route_has_digital_signage(route_id):
    """Return True if at least one stop on the route has digital signage."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT 1
            FROM stops s
            JOIN route_stops rs ON rs.stop_id = s.id
            WHERE rs.route_id = ? AND s.has_digital_signage = 1
            LIMIT 1
            """,
            (route_id,),
        ).fetchone()
        return row is not None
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


def list_upcoming_trips_for_route(route_id, since_iso, limit=25):
    """Return upcoming trips for a route from since_iso onwards (for route_detail.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT * FROM trips
            WHERE route_id = ? AND scheduled_departure >= ?
            ORDER BY scheduled_departure ASC
            LIMIT ?
            """,
            (route_id, since_iso, limit),
        ).fetchall()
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
    route_status="delayed",
    summary_source="template",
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
                        resolved_at,
                        route_status,
                        summary_source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        route_status,
                        summary_source,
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
                        resolved_at,
                        route_status,
                        summary_source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        route_status,
                        summary_source,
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


def get_disruption_with_details(event_id):
    """Return one disruption event joined with route and optional stop info, or None."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT d.*,
                   r.route_code,
                   r.name AS route_name,
                   r.mode AS route_mode,
                   s.stop_code AS affected_stop_code,
                   s.name AS affected_stop_name,
                   s.has_digital_signage AS affected_stop_signage
            FROM disruption_events d
            JOIN routes r ON r.id = d.route_id
            LEFT JOIN stops s ON s.id = d.affected_stop_id
            WHERE d.id = ?
            """,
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


def list_open_disruptions():
    """Return open disruptions with route code/name, newest first (for dashboard.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT d.*, r.route_code, r.name AS route_name
            FROM disruption_events d
            JOIN routes r ON r.id = d.route_id
            WHERE d.status = 'open'
            ORDER BY d.created_at DESC
            """
        ).fetchall()
    finally:
        conn.close()


def list_open_disruptions_for_route(route_id):
    """Return open disruptions for one route, newest first (for route_detail.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT * FROM disruption_events
            WHERE route_id = ? AND status = 'open'
            ORDER BY created_at DESC
            """,
            (route_id,),
        ).fetchall()
    finally:
        conn.close()


def list_open_route_statuses(route_id):
    """Return the route_status values of all open disruptions on a route."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT route_status FROM disruption_events
            WHERE route_id = ? AND status = 'open'
            """,
            (route_id,),
        ).fetchall()
        return [row["route_status"] for row in rows]
    finally:
        conn.close()


def find_recent_duplicate_disruption(route_id, affected_stop_id, raw_driver_note, since_iso):
    """Return an identical open disruption logged since since_iso, or None."""
    conn = get_connection()
    try:
        if affected_stop_id is None:
            return conn.execute(
                """
                SELECT * FROM disruption_events
                WHERE route_id = ?
                  AND status = 'open'
                  AND raw_driver_note = ?
                  AND affected_stop_id IS NULL
                  AND created_at >= ?
                LIMIT 1
                """,
                (route_id, raw_driver_note, since_iso),
            ).fetchone()
        return conn.execute(
            """
            SELECT * FROM disruption_events
            WHERE route_id = ?
              AND status = 'open'
              AND raw_driver_note = ?
              AND affected_stop_id = ?
              AND created_at >= ?
            LIMIT 1
            """,
            (route_id, raw_driver_note, affected_stop_id, since_iso),
        ).fetchone()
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
    route_status="delayed",
    summary_source="template",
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
                    resolved_at = ?,
                    route_status = ?,
                    summary_source = ?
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
                    route_status,
                    summary_source,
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


def resolve_disruption_event(event_id, resolved_at):
    """Mark a disruption resolved and archive its draft alerts. Return updated row or None."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE disruption_events
                SET status = 'resolved', resolved_at = ?
                WHERE id = ?
                """,
                (resolved_at, event_id),
            )
            if cursor.rowcount == 0:
                return None
            conn.execute(
                """
                UPDATE service_alerts
                SET status = 'archived'
                WHERE disruption_id = ? AND status = 'draft'
                """,
                (event_id,),
            )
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


def list_alerts_for_disruption(disruption_id):
    """Return all alerts for one disruption event (for disruption_detail.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT * FROM service_alerts
            WHERE disruption_id = ?
            ORDER BY id
            """,
            (disruption_id,),
        ).fetchall()
    finally:
        conn.close()


def list_recent_published_alerts(limit=8):
    """Return recent published alerts for open disruptions (for dashboard.html)."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT a.*, r.route_code
            FROM service_alerts a
            JOIN disruption_events d ON d.id = a.disruption_id
            JOIN routes r ON r.id = d.route_id
            WHERE a.status = 'published' AND d.status = 'open'
            ORDER BY a.published_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()


def archive_draft_alerts(disruption_id):
    """Archive all draft alerts for a disruption event."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                UPDATE service_alerts
                SET status = 'archived'
                WHERE disruption_id = ? AND status = 'draft'
                """,
                (disruption_id,),
            )
    finally:
        conn.close()


def publish_service_alert(alert_id, published_at):
    """Supersede any live alert on the same disruption/channel and publish this alert.

    Returns the updated alert row, or None if alert_id does not exist.
    """
    conn = get_connection()
    try:
        with conn:
            alert = conn.execute(
                "SELECT * FROM service_alerts WHERE id = ?",
                (alert_id,),
            ).fetchone()
            if alert is None:
                return None

            conn.execute(
                """
                UPDATE service_alerts
                SET status = 'archived'
                WHERE disruption_id = ?
                  AND channel = ?
                  AND status = 'published'
                  AND id != ?
                """,
                (alert["disruption_id"], alert["channel"], alert_id),
            )
            conn.execute(
                """
                UPDATE service_alerts
                SET status = 'published', published_at = ?
                WHERE id = ?
                """,
                (published_at, alert_id),
            )
        return conn.execute(
            "SELECT * FROM service_alerts WHERE id = ?",
            (alert_id,),
        ).fetchone()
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