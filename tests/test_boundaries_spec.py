import pytest
from sqlalchemy.exc import IntegrityError

from tests.helpers import csrf_from

# --- 1. Driver note length boundaries (HTTP layer) ---

@pytest.mark.db
@pytest.mark.parametrize("note", ["A", "x" * 2000])
def test_accepts_boundary_driver_notes(login, world, fake_llm, note):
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
    assert resp.status_code == 302


@pytest.mark.db
@pytest.mark.parametrize("note", ["", "   ", "x" * 2001])
def test_rejects_out_of_range_driver_notes(login, world, fake_llm, note):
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


# --- 2. Stop coordinate boundaries (DB constraint layer) ---

@pytest.mark.db
@pytest.mark.parametrize("lat,lon", [(-90.0, -180.0), (90.0, 180.0), (0.0, 0.0)])
def test_stop_accepts_boundary_coordinates(app, lat, lon):
    from app.db import get_write_session
    from models.transit import Stop

    with get_write_session() as db:
        db.add(Stop(stop_code=f"S{lat}{lon}"[:20], name="Edge", latitude=lat, longitude=lon))


@pytest.mark.db
@pytest.mark.parametrize("lat,lon", [(-90.1, 0.0), (90.1, 0.0), (0.0, -180.1), (0.0, 180.1)])
def test_stop_rejects_out_of_range_coordinates(app, lat, lon):
    from app.db import get_write_session
    from models.transit import Stop

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.add(Stop(stop_code="BAD", name="Bad", latitude=lat, longitude=lon))


# --- 3. LLM channel length boundaries (AI fallback layer) ---

@pytest.mark.db
@pytest.mark.parametrize(
    "channel,limit",
    [("web", 450), ("sms", 160), ("signage", 120)],
)
def test_llm_overflow_falls_back_to_template_within_limit(login, world, fake_llm, channel, limit):
    """Spec: channel alerts exceeding caps (web<=450, sms<=160, signage<=120) must fall back."""
    fake_llm.responder = lambda system, user: {
        "severity": "major",
        "route_status": "delayed",
        "diversion_summary": "Valid summary",
        "alerts": {
            "web": "w" * (451 if channel == "web" else 50),
            "sms": "s" * (161 if channel == "sms" else 50),
            "signage": "d" * (121 if channel == "signage" else 50),
        },
    }
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "affected_stop_id": world["s1"],  # has_digital_signage=True
            "raw_driver_note": "Heavy congestion",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 302

    from app.db import get_write_session
    from models.transit import ServiceAlert

    with get_write_session() as db:
        alert = db.query(ServiceAlert).filter_by(channel=channel).one()
        assert len(alert.message_body) <= limit

# --- 4. Malformed affected_stop_id ---

@pytest.mark.db
@pytest.mark.parametrize(
    "bad_stop_id",
    [
        pytest.param(
            "0",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Bug: routes/disruptions.py drops '0' to None (docs/week07-bugs.md)",
            ),
        ),
        "-1",
        pytest.param(
            "abc",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Bug: routes/disruptions.py drops non-int to None (docs/week07-bugs.md)",
            ),
        ),
        "999999",
    ],
)

def test_create_disruption_rejects_invalid_stop_id_values(login, world, fake_llm, bad_stop_id):
    """Spec: non-empty affected_stop_id must exist and belong to route_id, else 400."""
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "affected_stop_id": bad_stop_id,
            "raw_driver_note": "Signal issue at stop",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 400

# --- 5. Invalid tone on POST /disruptions/<id>/alerts ---

@pytest.mark.db
@pytest.mark.xfail(
    strict=True,
    reason="Spec gap: regenerate_alerts falls back to informational (docs/week07-bugs.md)",
)
@pytest.mark.parametrize("bad_tone", ["", "   ", "casual", "CRITICAL"])
def test_regenerate_alerts_rejects_invalid_tone(login, world, fake_llm, bad_tone):
    c = login(role="dispatcher")
    token = csrf_from(c, "/disruptions/new")
    create_resp = c.post(
        "/disruptions",
        data={
            "route_id": world["r1"],
            "raw_driver_note": "Minor delay on Bus One",
            "csrf_token": token,
        },
    )
    assert create_resp.status_code == 302
    disruption_path = create_resp.headers["Location"]

    token = csrf_from(c, disruption_path)
    resp = c.post(
        f"{disruption_path}/alerts",
        data={"tone": bad_tone, "csrf_token": token},
    )
    assert resp.status_code == 400

# --- 6. DB Numeric Boundaries ---

@pytest.mark.db
@pytest.mark.parametrize("bad_seq", [0, -1])
def test_route_stop_rejects_non_positive_sequence(app, world, bad_seq):
    from app.db import get_write_session
    from models.transit import route_stops

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.execute(
                route_stops.insert(),
                {"route_id": world["r2"], "stop_id": world["s1"], "stop_sequence": bad_seq},
            )


@pytest.mark.db
def test_trip_accepts_zero_delay_and_rejects_negative_delay(app, world):
    from datetime import datetime, timezone

    from app.db import get_write_session
    from models.transit import Trip

    now = datetime.now(timezone.utc)
    with get_write_session() as db:
        db.add(
            Trip(
                route_id=world["r1"],
                headsign="City Centre",
                scheduled_departure=now,
                delay_minutes=0,
                status="scheduled",
            )
        )

    with pytest.raises(IntegrityError):
        with get_write_session() as db:
            db.add(
                Trip(
                    route_id=world["r1"],
                    headsign="City Centre",
                    scheduled_departure=now,
                    delay_minutes=-1,
                    status="scheduled",
                )
            )

# --- 7. CLI Account Provisioning Boundaries ---

@pytest.mark.db
@pytest.mark.parametrize("username", ["abc", "a" * 80, "ops.user_1-a"])
def test_cli_accepts_boundary_usernames_and_min_password(app, username):
    runner = app.test_cli_runner()
    pw = "a" * 12
    result = runner.invoke(
        args=["create-user", username, "--role", "viewer"],
        input=f"{pw}\n{pw}\n",
    )
    assert result.exit_code == 0, result.output


@pytest.mark.db
@pytest.mark.parametrize(
    "bad_username",
    [
        "ab",
        "a" * 81,
        pytest.param(
            "Admin",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Spec gap: cli.py lowercases username before regex (docs/week07-bugs.md)",
            ),
        ),
        "bad user",
        "",
    ],
)
def test_cli_rejects_invalid_usernames(app, bad_username):
    runner = app.test_cli_runner()
    pw = "a" * 12
    result = runner.invoke(
        args=["create-user", bad_username, "--role", "viewer"],
        input=f"{pw}\n{pw}\n",
    )
    assert result.exit_code != 0


@pytest.mark.db
@pytest.mark.parametrize("short_pw", ["", "a" * 11])
def test_cli_rejects_passwords_under_12_chars(app, short_pw):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-user", "valid_user", "--role", "viewer"],
        input=f"{short_pw}\n{short_pw}\n",
    )
    assert result.exit_code != 0

