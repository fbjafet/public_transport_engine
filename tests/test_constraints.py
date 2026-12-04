"""Database constraint and persistence tests for the SQLAlchemy models."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from app.db import get_write_session
from models.transit import DisruptionEvent, Route, ServiceAlert, Stop, Trip, route_stops

pytestmark = pytest.mark.db


def test_rejects_duplicate_unique_route_code(app):
    """Inserting two routes with the same route_code must be rejected."""
    with get_write_session() as db:
        db.add(Route(route_code="46A", name="Dun Laoghaire - Phoenix Park", mode="bus"))

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.add(Route(route_code="46A", name="Duplicate Route Name", mode="bus"))


def test_accepts_luas_and_rejects_invalid_modes(app):
    """Mode CHECK constraint allows bus/rail/luas and rejects tram or ferry."""
    with get_write_session() as db:
        route = Route(route_code="L-RED", name="Red Line Luas", mode="luas")
        db.add(route)
        db.flush()
        assert route.id is not None

    for bad_mode in ("tram", "ferry"):
        with pytest.raises(IntegrityError):
            with get_write_session() as db:
                db.add(Route(route_code=f"BAD-{bad_mode}", name="Invalid Mode", mode=bad_mode))


def test_rejects_missing_required_not_null_field(app):
    """Inserting a route with a NULL name must be rejected."""
    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.add(Route(route_code="39A", name=None, mode="bus"))


def test_rejects_foreign_key_pointing_to_missing_parent(app):
    """Inserting a trip for a route_id that does not exist must be rejected."""
    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.add(
                Trip(
                    route_id=9999,
                    headsign="Phoenix Park",
                    scheduled_departure=datetime(2026, 12, 2, 8, 30, tzinfo=timezone.utc),
                )
            )


def test_delete_rule_restrict_blocks_deleting_route_with_trips(app):
    """Deleting a route that still has trips must be blocked (ON DELETE RESTRICT)."""
    with get_write_session() as db:
        route = Route(route_code="46A", name="Dun Laoghaire - Phoenix Park", mode="bus")
        db.add(route)
        db.flush()
        db.add(
            Trip(
                route_id=route.id,
                headsign="Phoenix Park",
                scheduled_departure=datetime(2026, 12, 2, 8, 30, tzinfo=timezone.utc),
            )
        )
        route_id = route.id

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.execute(delete(Route).where(Route.id == route_id))


def test_delete_rule_restrict_blocks_deleting_stop_with_disruption(app):
    """Deleting a stop referenced by a disruption must be blocked (ON DELETE RESTRICT)."""
    with get_write_session() as db:
        route = Route(route_code="46A", name="Dun Laoghaire - Phoenix Park", mode="bus")
        stop = Stop(
            stop_code="7602",
            name="O'Connell Street Upper",
            latitude=53.3514,
            longitude=-6.2603,
            has_digital_signage=True,
        )
        db.add_all([route, stop])
        db.flush()
        db.add(
            DisruptionEvent(
                route_id=route.id,
                affected_stop_id=stop.id,
                raw_driver_note="Roadworks near O'Connell St",
            )
        )
        stop_id = stop.id

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.execute(delete(Stop).where(Stop.id == stop_id))


def test_delete_rule_restrict_blocks_deleting_disruption_with_alerts(app):
    """Deleting a disruption that still has alerts must be blocked (ON DELETE RESTRICT)."""
    with get_write_session() as db:
        route = Route(route_code="46A", name="Dun Laoghaire - Phoenix Park", mode="bus")
        db.add(route)
        db.flush()
        event = DisruptionEvent(
            route_id=route.id,
            raw_driver_note="Roadworks near O'Connell St",
        )
        db.add(event)
        db.flush()
        db.add(
            ServiceAlert(
                mode="bus",
                disruption_id=event.id,
                channel="web",
                tone="informational",
                message_body="Route 46A delayed due to roadworks.",
            )
        )
        event_id = event.id

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.execute(delete(DisruptionEvent).where(DisruptionEvent.id == event_id))


def test_delete_rule_set_null_clears_trip_link_on_disruption(app):
    """Deleting a trip linked to a disruption must set affected_trip_id to NULL."""
    with get_write_session() as db:
        route = Route(route_code="46A", name="Dun Laoghaire - Phoenix Park", mode="bus")
        db.add(route)
        db.flush()
        trip = Trip(
            route_id=route.id,
            headsign="Phoenix Park",
            scheduled_departure=datetime(2026, 12, 2, 8, 30, tzinfo=timezone.utc),
        )
        db.add(trip)
        db.flush()
        event = DisruptionEvent(
            route_id=route.id,
            affected_trip_id=trip.id,
            raw_driver_note="Roadworks blocking inbound lane near O'Connell St",
        )
        db.add(event)
        db.flush()
        trip_id, event_id = trip.id, event.id

    with get_write_session() as db:
        db.execute(delete(Trip).where(Trip.id == trip_id))

    with get_write_session() as db:
        updated_event = db.get(DisruptionEvent, event_id)
        assert updated_event is not None
        assert updated_event.affected_trip_id is None


def test_record_persists_across_sessions(app):
    """A committed route must still be readable in a new database session."""
    with get_write_session() as db:
        route = Route(route_code="15", name="Ballycullen - Clongriffin", mode="bus")
        db.add(route)
        db.flush()
        route_id = route.id

    with get_write_session() as db:
        saved = db.get(Route, route_id)
        assert saved is not None
        assert saved.route_code == "15"
        assert saved.name == "Ballycullen - Clongriffin"
        assert saved.mode == "bus"


def test_missing_id_returns_none(app):
    """Asking for an id that does not exist must return None, not raise an error."""
    with get_write_session() as db:
        assert db.get(Route, 9999) is None