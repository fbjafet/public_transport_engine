import pytest

from tests.helpers import csrf_from

pytestmark = pytest.mark.db


# --- Public & Default-Deny Access Rules ---

def test_healthz_is_public_and_returns_ok(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/", "/routes", "/disruptions/new"])
def test_protected_pages_require_login(client, path):
    resp = client.get(path)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_events_stream_returns_401_json_when_signed_out(client):
    resp = client.get("/events/stream")
    assert resp.status_code == 401
    assert resp.is_json


# --- Role-Based Access Control (viewer vs dispatcher) ---

def test_viewer_can_read_dashboard_and_routes(login, world):
    c = login(role="viewer")
    assert c.get("/").status_code == 200
    assert c.get("/routes").status_code == 200
    assert c.get(f"/routes/{world['r1']}").status_code == 200


def test_viewer_is_forbidden_from_disruption_form_and_writes(login, world):
    c = login(role="viewer")
    assert c.get("/disruptions/new").status_code == 403

    token = csrf_from(c, "/")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "raw_driver_note": "Signal failure at Alpha",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 403


# --- Unknown IDs (404) ---

@pytest.mark.parametrize("bad_id", [0, 999999])
def test_unknown_route_returns_404(login, bad_id):
    c = login(role="dispatcher")
    assert c.get(f"/routes/{bad_id}").status_code == 404


@pytest.mark.parametrize("bad_id", [0, 999999])
def test_unknown_disruption_returns_404(login, bad_id):
    c = login(role="dispatcher")
    assert c.get(f"/disruptions/{bad_id}").status_code == 404


# --- Valid, Empty, and Invalid Inputs on POST /disruptions ---

def test_create_disruption_valid_redirects_to_detail(login, world, fake_llm):
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "affected_stop_id": world["s1"],
            "raw_driver_note": "Major roadworks delaying buses by 15 mins",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 302
    assert "/disruptions/" in resp.headers["Location"]


@pytest.mark.parametrize("note", ["", "   ", "\t\n"])
def test_create_disruption_rejects_empty_note(login, world, fake_llm, note):
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "raw_driver_note": note,
            "csrf_token": token,
        },
    )
    assert resp.status_code == 400


def test_create_disruption_rejects_stop_not_on_route(login, world, fake_llm):
    """Spec: affected_stop_id must be mapped to route_id in route_stops, else 400."""
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    # s3 belongs to r2, not r1
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "affected_stop_id": world["s3"],
            "raw_driver_note": "Blocked stop",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 400


def test_post_without_csrf_is_rejected(login, world, fake_llm):
    c = login(role="dispatcher")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "raw_driver_note": "Missing CSRF token",
        },
    )
    assert resp.status_code in (400, 403)