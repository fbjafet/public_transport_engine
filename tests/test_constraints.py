"""Database constraint and persistence tests.

Each test creates a fresh temporary SQLite database by running every .sql file
in schema/ in number order. The real app.db file is never touched.
"""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

import db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = PROJECT_ROOT / "schema"


class TestDatabaseConstraints(unittest.TestCase):
    def setUp(self):
        """Create a fresh temporary database and apply all schema migrations."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = Path(self.temp_dir.name) / "test.db"

        # Save any existing DATABASE_PATH so we can restore it after the test
        self.previous_db_path = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = str(self.test_db_path)

        # Apply all .sql files in schema/ in number order (001, 002, ...)
        sql_files = sorted(SCHEMA_DIR.glob("*.sql"), key=lambda path: path.name)
        if not sql_files:
            raise FileNotFoundError(f"No .sql files found in {SCHEMA_DIR}")

        conn = db.get_connection()
        try:
            for sql_file in sql_files:
                conn.executescript(sql_file.read_text(encoding="utf-8"))
        finally:
            conn.close()

    def tearDown(self):
        """Restore DATABASE_PATH and delete the temporary database."""
        if self.previous_db_path is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self.previous_db_path

        self.temp_dir.cleanup()

    def test_rejects_duplicate_unique_value(self):
        """Inserting two routes with the same route_code must be rejected."""
        db.create_route("46A", "Dun Laoghaire - Phoenix Park", "bus")

        with self.assertRaises(sqlite3.IntegrityError):
            db.create_route("46A", "Duplicate Route Name", "bus")

    def test_rejects_value_breaking_check_rule(self):
        """Inserting a route with an invalid mode must be rejected."""
        with self.assertRaises(sqlite3.IntegrityError):
            db.create_route("F1", "Dublin Bay Crossing", "ferry")

    def test_rejects_missing_required_not_null_field(self):
        """Inserting a route with a NULL name must be rejected."""
        with self.assertRaises(sqlite3.IntegrityError):
            db.create_route("39A", None, "bus")

    def test_rejects_foreign_key_pointing_to_missing_parent(self):
        """Inserting a trip for a route_id that does not exist must be rejected."""
        conn = db.get_connection()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                with conn:
                    conn.execute(
                        """
                        INSERT INTO trips (route_id, headsign, scheduled_departure)
                        VALUES (?, ?, ?)
                        """,
                        (9999, "Phoenix Park", "2026-12-02 08:30:00"),
                    )
        finally:
            conn.close()

    def test_delete_rule_restrict_blocks_deleting_route_with_trips(self):
        """Deleting a route that still has trips must be blocked (ON DELETE RESTRICT)."""
        route_id = db.create_route("46A", "Dun Laoghaire - Phoenix Park", "bus")
        db.create_trip(route_id, "Phoenix Park", "2026-12-02 08:30:00")

        with self.assertRaises(sqlite3.IntegrityError):
            db.delete_route(route_id)

    def test_delete_rule_set_null_clears_trip_link_on_disruption(self):
        """Deleting a trip linked to a disruption event must set affected_trip_id to NULL."""
        route_id = db.create_route("46A", "Dun Laoghaire - Phoenix Park", "bus")
        trip_id = db.create_trip(route_id, "Phoenix Park", "2026-12-02 08:30:00")
        event_id = db.create_disruption_event(
            route_id=route_id,
            raw_driver_note="Roadworks blocking inbound lane near O'Connell St",
            affected_trip_id=trip_id,
        )

        deleted = db.delete_trip(trip_id)
        self.assertTrue(deleted)

        updated_event = db.get_disruption_event(event_id)
        self.assertIsNotNone(updated_event)
        self.assertIsNone(updated_event["affected_trip_id"])

    def test_record_survives_closing_and_reopening_database(self):
        """A saved record must still be there after closing and reopening the file."""
        conn1 = db.get_connection()
        try:
            with conn1:
                cursor = conn1.execute(
                    """
                    INSERT INTO routes (route_code, name, mode)
                    VALUES (?, ?, ?)
                    """,
                    ("15", "Ballycullen - Clongriffin", "bus"),
                )
                route_id = cursor.lastrowid
        finally:
            conn1.close()

        conn2 = db.get_connection()
        try:
            row = conn2.execute(
                "SELECT * FROM routes WHERE id = ?",
                (route_id,),
            ).fetchone()
        finally:
            conn2.close()

        self.assertIsNotNone(row)
        self.assertEqual(row["route_code"], "15")
        self.assertEqual(row["name"], "Ballycullen - Clongriffin")
        self.assertEqual(row["mode"], "bus")

    def test_missing_id_returns_none(self):
        """Asking for an id that does not exist must return None, not raise an error."""
        result = db.get_route(9999)
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()