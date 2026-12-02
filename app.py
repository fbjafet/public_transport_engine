"""Flask web application for the Multimodal Public Transit Disruption & Passenger Notification Engine.

All data is stored in SQLite via db.py (no in-memory lists or dictionaries).
Run migrations first with: python tools/migrate.py app.db
Then start the app with:   python app.py
"""

import os
import sqlite3

from flask import Flask, g, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash

import db

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

DISPATCHER_ONLY_ENDPOINTS = {
    "route_new",
    "route_edit",
    "route_delete",
    "stop_new",
    "stop_edit",
    "stop_delete",
    "trip_new",
    "trip_edit",
    "trip_delete",
    "disruption_new",
    "disruption_edit",
    "disruption_delete",
    "alert_new",
    "alert_edit",
    "alert_delete",
}


# ---------------------------------------------------------------------------
# Authentication & role checks (uses the users table via db.py)
# ---------------------------------------------------------------------------

LOGIN_FORM_HTML = """
<h1>Sign in</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post" action="{{ url_for('login') }}">
  <div class="form-row">
    <label for="username">Username</label>
    <input id="username" name="username" value="{{ username }}" autocomplete="username" required autofocus>
  </div>
  <div class="form-row">
    <label for="password">Password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required>
  </div>
  <div class="actions">
    <button type="submit">Sign in</button>
  </div>
</form>
"""


@app.before_request
def require_login():
    """Load the signed-in user, redirect guests to /login, and block viewers from write routes."""
    user_id = session.get("user_id")
    g.user = db.get_user(user_id) if user_id is not None else None
    if g.user is not None and not g.user["is_active"]:
        session.clear()
        g.user = None

    if request.endpoint == "login":
        return None
    if g.user is None:
        return redirect(url_for("login"))
    if request.endpoint in DISPATCHER_ONLY_ENDPOINTS and g.user["role"] != "dispatcher":
        return forbidden_page()
    return None


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if g.user is not None:
            return redirect(url_for("index"))
        return render_page("Sign in", LOGIN_FORM_HTML, username="", error=None)

    username = (request.form.get("username") or "").strip().lower()
    password = request.form.get("password") or ""
    user = db.get_user_by_username(username)

    if user is not None and user["is_active"] and check_password_hash(user["password_hash"], password):
        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("index"))

    return render_page(
        "Sign in",
        LOGIN_FORM_HTML,
        status_code=401,
        username=username,
        error="Invalid username or password.",
    )


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def clean_text(value):
    """Strip whitespace and turn blank strings into None so NOT NULL rules apply."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def parse_int(value, field_name, required=True):
    """Convert a form value to int, or None if optional and blank."""
    text = clean_text(value)
    if text is None:
        if required:
            raise ValueError(f"{field_name} is required and must be a whole number.")
        return None
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a whole number.") from exc


def parse_float(value, field_name, required=True):
    """Convert a form value to float, or None if optional and blank."""
    text = clean_text(value)
    if text is None:
        if required:
            raise ValueError(f"{field_name} is required and must be a number.")
        return None
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc


def friendly_integrity_error(error, action="save"):
    """Turn a SQLite IntegrityError into a plain-English message."""
    message = str(error)
    if "UNIQUE constraint failed" in message:
        return "That code is already in use. Please enter a unique value."
    if "FOREIGN KEY constraint failed" in message:
        if action == "delete":
            return (
                "Cannot delete this item because other records still depend on it. "
                "Remove or update the linked records first."
            )
        return "The linked route, stop, trip, or disruption event does not exist."
    if "NOT NULL constraint failed" in message:
        return "A required field is missing. Please fill in all required fields."
    if "CHECK constraint failed" in message:
        return "One of the values is outside the allowed options or limits. Please check your entries."
    return "The database rejected this change because a rule was broken. Please check your entries."


def render_page(title, body_html, status_code=200, **context):
    """Render a page inside the shared layout."""
    full_html = BASE_HTML.replace("<!-- BODY -->", body_html)
    return render_template_string(full_html, title=title, **context), status_code


def not_found_page(entity_name):
    """Return a friendly 404 Not Found page."""
    body = """
    <h1>404 - {{ entity_name }} Not Found</h1>
    <p>The {{ entity_name.lower() }} you asked for does not exist.</p>
    <p><a href="{{ url_for('index') }}">Back to dashboard</a></p>
    """
    return render_page("Not Found", body, status_code=404, entity_name=entity_name)


def forbidden_page():
    """Return a friendly 403 Forbidden page for read-only accounts."""
    body = """
    <h1>403 - Access Denied</h1>
    <p>Your account has read-only (viewer) access. Only dispatchers can add, edit, or delete records.</p>
    <p><a href="{{ url_for('index') }}">Back to dashboard</a></p>
    """
    return render_page("Access Denied", body, status_code=403)


# ---------------------------------------------------------------------------
# Shared HTML layout
# ---------------------------------------------------------------------------

BASE_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ title }} - Transit Disruption Engine</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 960px; margin: 24px auto; padding: 0 16px; line-height: 1.5; }
    nav { background: #1f2937; padding: 12px 16px; border-radius: 6px; margin-bottom: 24px; }
    nav a { color: #ffffff; text-decoration: none; margin-right: 16px; font-weight: bold; }
    nav a:hover { text-decoration: underline; }
    table { width: 100%; border-collapse: collapse; margin: 16px 0; }
    th, td { border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; }
    th { background: #f3f4f6; }
    .error { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; padding: 10px 14px; border-radius: 6px; margin: 12px 0; }
    .form-row { margin-bottom: 12px; }
    label { display: block; font-weight: bold; margin-bottom: 4px; }
    input, select, textarea { width: 100%; max-width: 480px; padding: 6px 8px; box-sizing: border-box; }
    button { padding: 8px 14px; cursor: pointer; }
    .actions { display: flex; gap: 10px; align-items: center; margin-top: 16px; }
    .inline-form { display: inline; }
  </style>
</head>
<body>
  {% if g.user %}
  <nav>
    <a href="{{ url_for('index') }}">Dashboard</a>
    <a href="{{ url_for('routes_list') }}">Routes</a>
    <a href="{{ url_for('stops_list') }}">Stops</a>
    <a href="{{ url_for('trips_list') }}">Trips</a>
    <a href="{{ url_for('disruptions_list') }}">Disruptions</a>
    <a href="{{ url_for('alerts_list') }}">Service Alerts</a>
    <span style="color: #d1d5db; margin-right: 12px;">{{ g.user['username'] }} ({{ g.user['role'] }})</span>
    <form class="inline-form" method="post" action="{{ url_for('logout') }}">
      <button type="submit">Sign out</button>
    </form>
  </nav>
  {% endif %}
  <!-- BODY -->
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    body = """
    <h1>Multimodal Public Transit Disruption &amp; Passenger Notification Engine</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p>Choose a section below to view, add, edit, or delete records stored in SQLite.</p>
    {% else %}
      <p>Choose a section below to view records stored in SQLite (read-only access).</p>
    {% endif %}
    <ul>
      <li><a href="{{ url_for('routes_list') }}">Routes</a> ({{ counts.routes }})</li>
      <li><a href="{{ url_for('stops_list') }}">Stops</a> ({{ counts.stops }})</li>
      <li><a href="{{ url_for('trips_list') }}">Trips</a> ({{ counts.trips }})</li>
      <li><a href="{{ url_for('disruptions_list') }}">Disruption Events</a> ({{ counts.disruptions }})</li>
      <li><a href="{{ url_for('alerts_list') }}">Service Alerts</a> ({{ counts.alerts }})</li>
    </ul>
    """
    counts = {
        "routes": len(db.list_routes()),
        "stops": len(db.list_stops()),
        "trips": len(db.list_trips()),
        "disruptions": len(db.list_disruption_events()),
        "alerts": len(db.list_service_alerts()),
    }
    return render_page("Dashboard", body, counts=counts)


# ---------------------------------------------------------------------------
# Routes CRUD
# ---------------------------------------------------------------------------

ROUTE_FORM_HTML = """
<h1>{{ heading }}</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post">
  <div class="form-row">
    <label for="route_code">Route Code (max 20 chars, unique) *</label>
    <input id="route_code" name="route_code" value="{{ form.route_code }}" required>
  </div>
  <div class="form-row">
    <label for="name">Name (max 150 chars) *</label>
    <input id="name" name="name" value="{{ form.name }}" required>
  </div>
  <div class="form-row">
    <label for="mode">Mode *</label>
    <select id="mode" name="mode">
      {% for option in ['bus', 'rail', 'luas'] %}
        <option value="{{ option }}" {% if form.mode == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="status">Status *</label>
    <select id="status" name="status">
      {% for option in ['normal', 'delayed', 'diverted', 'suspended'] %}
        <option value="{{ option }}" {% if form.status == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="actions">
    <button type="submit">Save Route</button>
    <a href="{{ url_for('routes_list') }}">Cancel</a>
  </div>
</form>
"""


@app.route("/routes")
def routes_list():
    body = """
    <h1>Routes</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p><a href="{{ url_for('route_new') }}">+ Add Route</a></p>
    {% endif %}
    <table>
      <tr>
        <th>ID</th><th>Code</th><th>Name</th><th>Mode</th><th>Status</th>
        {% if g.user['role'] == 'dispatcher' %}<th>Actions</th>{% endif %}
      </tr>
      {% for r in routes %}
        <tr>
          <td>{{ r['id'] }}</td>
          <td><a href="{{ url_for('route_detail', route_id=r['id']) }}">{{ r['route_code'] }}</a></td>
          <td>{{ r['name'] }}</td>
          <td>{{ r['mode'] }}</td>
          <td>{{ r['status'] }}</td>
          {% if g.user['role'] == 'dispatcher' %}
            <td><a href="{{ url_for('route_edit', route_id=r['id']) }}">Edit</a></td>
          {% endif %}
        </tr>
      {% else %}
        <tr><td colspan="{{ 6 if g.user['role'] == 'dispatcher' else 5 }}">No routes found.</td></tr>
      {% endfor %}
    </table>
    """
    return render_page("Routes", body, routes=db.list_routes())


@app.route("/routes/new", methods=["GET", "POST"])
def route_new():
    form = {"route_code": "", "name": "", "mode": "bus", "status": "normal"}
    if request.method == "POST":
        form = {
            "route_code": request.form.get("route_code", ""),
            "name": request.form.get("name", ""),
            "mode": request.form.get("mode", "bus"),
            "status": request.form.get("status", "normal"),
        }
        try:
            route_id = db.create_route(
                clean_text(form["route_code"]),
                clean_text(form["name"]),
                clean_text(form["mode"]),
                clean_text(form["status"]),
            )
            return redirect(url_for("route_detail", route_id=route_id))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "New Route",
                ROUTE_FORM_HTML,
                status_code=400,
                heading="Add Route",
                form=form,
                error=friendly_integrity_error(exc),
            )
    return render_page("New Route", ROUTE_FORM_HTML, heading="Add Route", form=form, error=None)


@app.route("/routes/<int:route_id>")
def route_detail(route_id):
    route = db.get_route(route_id)
    if route is None:
        return not_found_page("Route")
    body = """
    <h1>Route {{ route['route_code'] }}</h1>
    {% if error %}<div class="error">{{ error }}</div>{% endif %}
    <p><strong>ID:</strong> {{ route['id'] }}</p>
    <p><strong>Name:</strong> {{ route['name'] }}</p>
    <p><strong>Mode:</strong> {{ route['mode'] }}</p>
    <p><strong>Status:</strong> {{ route['status'] }}</p>
    <div class="actions">
      {% if g.user['role'] == 'dispatcher' %}
        <a href="{{ url_for('route_edit', route_id=route['id']) }}">Edit</a>
        <form class="inline-form" method="post" action="{{ url_for('route_delete', route_id=route['id']) }}">
          <button type="submit">Delete</button>
        </form>
      {% endif %}
      <a href="{{ url_for('routes_list') }}">Back to Routes</a>
    </div>
    """
    return render_page(f"Route {route['route_code']}", body, route=route, error=None)


@app.route("/routes/<int:route_id>/edit", methods=["GET", "POST"])
def route_edit(route_id):
    route = db.get_route(route_id)
    if route is None:
        return not_found_page("Route")
    form = dict(route)
    if request.method == "POST":
        form = {
            "route_code": request.form.get("route_code", ""),
            "name": request.form.get("name", ""),
            "mode": request.form.get("mode", "bus"),
            "status": request.form.get("status", "normal"),
        }
        try:
            updated = db.update_route(
                route_id,
                clean_text(form["route_code"]),
                clean_text(form["name"]),
                clean_text(form["mode"]),
                clean_text(form["status"]),
            )
            if updated is None:
                return not_found_page("Route")
            return redirect(url_for("route_detail", route_id=route_id))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "Edit Route",
                ROUTE_FORM_HTML,
                status_code=400,
                heading=f"Edit Route {route['route_code']}",
                form=form,
                error=friendly_integrity_error(exc),
            )
    return render_page(
        "Edit Route",
        ROUTE_FORM_HTML,
        heading=f"Edit Route {route['route_code']}",
        form=form,
        error=None,
    )


@app.route("/routes/<int:route_id>/delete", methods=["POST"])
def route_delete(route_id):
    route = db.get_route(route_id)
    if route is None:
        return not_found_page("Route")
    try:
        db.delete_route(route_id)
        return redirect(url_for("routes_list"))
    except sqlite3.IntegrityError as exc:
        body = """
        <h1>Route {{ route['route_code'] }}</h1>
        <div class="error">{{ error }}</div>
        <p><strong>Name:</strong> {{ route['name'] }}</p>
        <p><a href="{{ url_for('route_detail', route_id=route['id']) }}">Back to Route</a></p>
        """
        return render_page(
            f"Route {route['route_code']}",
            body,
            status_code=400,
            route=route,
            error=friendly_integrity_error(exc, action="delete"),
        )


# ---------------------------------------------------------------------------
# Stops CRUD
# ---------------------------------------------------------------------------

STOP_FORM_HTML = """
<h1>{{ heading }}</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post">
  <div class="form-row">
    <label for="stop_code">Stop Code (max 20 chars, unique) *</label>
    <input id="stop_code" name="stop_code" value="{{ form.stop_code }}" required>
  </div>
  <div class="form-row">
    <label for="name">Name (max 150 chars) *</label>
    <input id="name" name="name" value="{{ form.name }}" required>
  </div>
  <div class="form-row">
    <label for="latitude">Latitude (-90.0 to 90.0) *</label>
    <input id="latitude" name="latitude" value="{{ form.latitude }}" required>
  </div>
  <div class="form-row">
    <label for="longitude">Longitude (-180.0 to 180.0) *</label>
    <input id="longitude" name="longitude" value="{{ form.longitude }}" required>
  </div>
  <div class="form-row">
    <label for="has_digital_signage">Digital Signage *</label>
    <select id="has_digital_signage" name="has_digital_signage">
      <option value="0" {% if form.has_digital_signage|string == '0' %}selected{% endif %}>No (0)</option>
      <option value="1" {% if form.has_digital_signage|string == '1' %}selected{% endif %}>Yes (1)</option>
    </select>
  </div>
  <div class="actions">
    <button type="submit">Save Stop</button>
    <a href="{{ url_for('stops_list') }}">Cancel</a>
  </div>
</form>
"""


@app.route("/stops")
def stops_list():
    body = """
    <h1>Stops</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p><a href="{{ url_for('stop_new') }}">+ Add Stop</a></p>
    {% endif %}
    <table>
      <tr>
        <th>ID</th><th>Stop Code</th><th>Name</th><th>Latitude</th><th>Longitude</th><th>Digital Signage</th>
        {% if g.user['role'] == 'dispatcher' %}<th>Actions</th>{% endif %}
      </tr>
      {% for s in stops %}
        <tr>
          <td>{{ s['id'] }}</td>
          <td><a href="{{ url_for('stop_detail', stop_id=s['id']) }}">{{ s['stop_code'] }}</a></td>
          <td>{{ s['name'] }}</td>
          <td>{{ s['latitude'] }}</td>
          <td>{{ s['longitude'] }}</td>
          <td>{{ 'Yes' if s['has_digital_signage'] else 'No' }}</td>
          {% if g.user['role'] == 'dispatcher' %}
            <td><a href="{{ url_for('stop_edit', stop_id=s['id']) }}">Edit</a></td>
          {% endif %}
        </tr>
      {% else %}
        <tr><td colspan="{{ 7 if g.user['role'] == 'dispatcher' else 6 }}">No stops found.</td></tr>
      {% endfor %}
    </table>
    """
    return render_page("Stops", body, stops=db.list_stops())


@app.route("/stops/new", methods=["GET", "POST"])
def stop_new():
    form = {"stop_code": "", "name": "", "latitude": "", "longitude": "", "has_digital_signage": "0"}
    if request.method == "POST":
        form = {
            "stop_code": request.form.get("stop_code", ""),
            "name": request.form.get("name", ""),
            "latitude": request.form.get("latitude", ""),
            "longitude": request.form.get("longitude", ""),
            "has_digital_signage": request.form.get("has_digital_signage", "0"),
        }
        try:
            stop_id = db.create_stop(
                clean_text(form["stop_code"]),
                clean_text(form["name"]),
                parse_float(form["latitude"], "Latitude"),
                parse_float(form["longitude"], "Longitude"),
                parse_int(form["has_digital_signage"], "Digital Signage"),
            )
            return redirect(url_for("stop_detail", stop_id=stop_id))
        except ValueError as exc:
            return render_page("New Stop", STOP_FORM_HTML, status_code=400, heading="Add Stop", form=form, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "New Stop",
                STOP_FORM_HTML,
                status_code=400,
                heading="Add Stop",
                form=form,
                error=friendly_integrity_error(exc),
            )
    return render_page("New Stop", STOP_FORM_HTML, heading="Add Stop", form=form, error=None)


@app.route("/stops/<int:stop_id>")
def stop_detail(stop_id):
    stop = db.get_stop(stop_id)
    if stop is None:
        return not_found_page("Stop")
    body = """
    <h1>Stop {{ stop['stop_code'] }}</h1>
    <p><strong>ID:</strong> {{ stop['id'] }}</p>
    <p><strong>Name:</strong> {{ stop['name'] }}</p>
    <p><strong>Coordinates:</strong> {{ stop['latitude'] }}, {{ stop['longitude'] }}</p>
    <p><strong>Digital Signage:</strong> {{ 'Yes' if stop['has_digital_signage'] else 'No' }}</p>
    <div class="actions">
      {% if g.user['role'] == 'dispatcher' %}
        <a href="{{ url_for('stop_edit', stop_id=stop['id']) }}">Edit</a>
        <form class="inline-form" method="post" action="{{ url_for('stop_delete', stop_id=stop['id']) }}">
          <button type="submit">Delete</button>
        </form>
      {% endif %}
      <a href="{{ url_for('stops_list') }}">Back to Stops</a>
    </div>
    """
    return render_page(f"Stop {stop['stop_code']}", body, stop=stop)


@app.route("/stops/<int:stop_id>/edit", methods=["GET", "POST"])
def stop_edit(stop_id):
    stop = db.get_stop(stop_id)
    if stop is None:
        return not_found_page("Stop")
    form = dict(stop)
    if request.method == "POST":
        form = {
            "stop_code": request.form.get("stop_code", ""),
            "name": request.form.get("name", ""),
            "latitude": request.form.get("latitude", ""),
            "longitude": request.form.get("longitude", ""),
            "has_digital_signage": request.form.get("has_digital_signage", "0"),
        }
        try:
            updated = db.update_stop(
                stop_id,
                clean_text(form["stop_code"]),
                clean_text(form["name"]),
                parse_float(form["latitude"], "Latitude"),
                parse_float(form["longitude"], "Longitude"),
                parse_int(form["has_digital_signage"], "Digital Signage"),
            )
            if updated is None:
                return not_found_page("Stop")
            return redirect(url_for("stop_detail", stop_id=stop_id))
        except ValueError as exc:
            return render_page("Edit Stop", STOP_FORM_HTML, status_code=400, heading=f"Edit Stop {stop['stop_code']}", form=form, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "Edit Stop",
                STOP_FORM_HTML,
                status_code=400,
                heading=f"Edit Stop {stop['stop_code']}",
                form=form,
                error=friendly_integrity_error(exc),
            )
    return render_page("Edit Stop", STOP_FORM_HTML, heading=f"Edit Stop {stop['stop_code']}", form=form, error=None)


@app.route("/stops/<int:stop_id>/delete", methods=["POST"])
def stop_delete(stop_id):
    stop = db.get_stop(stop_id)
    if stop is None:
        return not_found_page("Stop")
    try:
        db.delete_stop(stop_id)
        return redirect(url_for("stops_list"))
    except sqlite3.IntegrityError as exc:
        body = """
        <h1>Stop {{ stop['stop_code'] }}</h1>
        <div class="error">{{ error }}</div>
        <p><a href="{{ url_for('stop_detail', stop_id=stop['id']) }}">Back to Stop</a></p>
        """
        return render_page(
            f"Stop {stop['stop_code']}",
            body,
            status_code=400,
            stop=stop,
            error=friendly_integrity_error(exc, action="delete"),
        )


# ---------------------------------------------------------------------------
# Trips CRUD
# ---------------------------------------------------------------------------

TRIP_FORM_HTML = """
<h1>{{ heading }}</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post">
  <div class="form-row">
    <label for="route_id">Route *</label>
    <select id="route_id" name="route_id" required>
      <option value="">-- Select a route --</option>
      {% for r in routes %}
        <option value="{{ r['id'] }}" {% if form.route_id|string == r['id']|string %}selected{% endif %}>
          {{ r['route_code'] }} - {{ r['name'] }}
        </option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="headsign">Headsign (max 150 chars) *</label>
    <input id="headsign" name="headsign" value="{{ form.headsign }}" required>
  </div>
  <div class="form-row">
    <label for="scheduled_departure">Scheduled Departure (YYYY-MM-DD HH:MM:SS) *</label>
    <input id="scheduled_departure" name="scheduled_departure" value="{{ form.scheduled_departure }}" required>
  </div>
  <div class="form-row">
    <label for="delay_minutes">Delay Minutes (0 or more) *</label>
    <input id="delay_minutes" name="delay_minutes" value="{{ form.delay_minutes }}" required>
  </div>
  <div class="form-row">
    <label for="status">Status *</label>
    <select id="status" name="status">
      {% for option in ['scheduled', 'active', 'delayed', 'cancelled'] %}
        <option value="{{ option }}" {% if form.status == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="actions">
    <button type="submit">Save Trip</button>
    <a href="{{ url_for('trips_list') }}">Cancel</a>
  </div>
</form>
"""


@app.route("/trips")
def trips_list():
    body = """
    <h1>Trips</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p><a href="{{ url_for('trip_new') }}">+ Add Trip</a></p>
    {% endif %}
    <table>
      <tr>
        <th>ID</th><th>Route ID</th><th>Headsign</th><th>Scheduled Departure</th><th>Delay (min)</th><th>Status</th>
        {% if g.user['role'] == 'dispatcher' %}<th>Actions</th>{% endif %}
      </tr>
      {% for t in trips %}
        <tr>
          <td><a href="{{ url_for('trip_detail', trip_id=t['id']) }}">{{ t['id'] }}</a></td>
          <td>{{ t['route_id'] }}</td>
          <td>{{ t['headsign'] }}</td>
          <td>{{ t['scheduled_departure'] }}</td>
          <td>{{ t['delay_minutes'] }}</td>
          <td>{{ t['status'] }}</td>
          {% if g.user['role'] == 'dispatcher' %}
            <td><a href="{{ url_for('trip_edit', trip_id=t['id']) }}">Edit</a></td>
          {% endif %}
        </tr>
      {% else %}
        <tr><td colspan="{{ 7 if g.user['role'] == 'dispatcher' else 6 }}">No trips found.</td></tr>
      {% endfor %}
    </table>
    """
    return render_page("Trips", body, trips=db.list_trips())


@app.route("/trips/new", methods=["GET", "POST"])
def trip_new():
    routes = db.list_routes()
    form = {
        "route_id": "",
        "headsign": "",
        "scheduled_departure": "",
        "delay_minutes": "0",
        "status": "scheduled",
    }
    if request.method == "POST":
        form = {
            "route_id": request.form.get("route_id", ""),
            "headsign": request.form.get("headsign", ""),
            "scheduled_departure": request.form.get("scheduled_departure", ""),
            "delay_minutes": request.form.get("delay_minutes", "0"),
            "status": request.form.get("status", "scheduled"),
        }
        try:
            trip_id = db.create_trip(
                parse_int(form["route_id"], "Route"),
                clean_text(form["headsign"]),
                clean_text(form["scheduled_departure"]),
                parse_int(form["delay_minutes"], "Delay Minutes"),
                clean_text(form["status"]),
            )
            return redirect(url_for("trip_detail", trip_id=trip_id))
        except ValueError as exc:
            return render_page("New Trip", TRIP_FORM_HTML, status_code=400, heading="Add Trip", form=form, routes=routes, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "New Trip",
                TRIP_FORM_HTML,
                status_code=400,
                heading="Add Trip",
                form=form,
                routes=routes,
                error=friendly_integrity_error(exc),
            )
    return render_page("New Trip", TRIP_FORM_HTML, heading="Add Trip", form=form, routes=routes, error=None)


@app.route("/trips/<int:trip_id>")
def trip_detail(trip_id):
    trip = db.get_trip(trip_id)
    if trip is None:
        return not_found_page("Trip")
    body = """
    <h1>Trip #{{ trip['id'] }}</h1>
    <p><strong>Route ID:</strong> {{ trip['route_id'] }}</p>
    <p><strong>Headsign:</strong> {{ trip['headsign'] }}</p>
    <p><strong>Scheduled Departure:</strong> {{ trip['scheduled_departure'] }}</p>
    <p><strong>Delay Minutes:</strong> {{ trip['delay_minutes'] }}</p>
    <p><strong>Status:</strong> {{ trip['status'] }}</p>
    <div class="actions">
      {% if g.user['role'] == 'dispatcher' %}
        <a href="{{ url_for('trip_edit', trip_id=trip['id']) }}">Edit</a>
        <form class="inline-form" method="post" action="{{ url_for('trip_delete', trip_id=trip['id']) }}">
          <button type="submit">Delete</button>
        </form>
      {% endif %}
      <a href="{{ url_for('trips_list') }}">Back to Trips</a>
    </div>
    """
    return render_page(f"Trip #{trip['id']}", body, trip=trip)


@app.route("/trips/<int:trip_id>/edit", methods=["GET", "POST"])
def trip_edit(trip_id):
    trip = db.get_trip(trip_id)
    if trip is None:
        return not_found_page("Trip")
    routes = db.list_routes()
    form = dict(trip)
    if request.method == "POST":
        form = {
            "route_id": request.form.get("route_id", ""),
            "headsign": request.form.get("headsign", ""),
            "scheduled_departure": request.form.get("scheduled_departure", ""),
            "delay_minutes": request.form.get("delay_minutes", "0"),
            "status": request.form.get("status", "scheduled"),
        }
        try:
            updated = db.update_trip(
                trip_id,
                parse_int(form["route_id"], "Route"),
                clean_text(form["headsign"]),
                clean_text(form["scheduled_departure"]),
                parse_int(form["delay_minutes"], "Delay Minutes"),
                clean_text(form["status"]),
            )
            if updated is None:
                return not_found_page("Trip")
            return redirect(url_for("trip_detail", trip_id=trip_id))
        except ValueError as exc:
            return render_page("Edit Trip", TRIP_FORM_HTML, status_code=400, heading=f"Edit Trip #{trip_id}", form=form, routes=routes, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "Edit Trip",
                TRIP_FORM_HTML,
                status_code=400,
                heading=f"Edit Trip #{trip_id}",
                form=form,
                routes=routes,
                error=friendly_integrity_error(exc),
            )
    return render_page("Edit Trip", TRIP_FORM_HTML, heading=f"Edit Trip #{trip_id}", form=form, routes=routes, error=None)


@app.route("/trips/<int:trip_id>/delete", methods=["POST"])
def trip_delete(trip_id):
    if not db.delete_trip(trip_id):
        return not_found_page("Trip")
    return redirect(url_for("trips_list"))


# ---------------------------------------------------------------------------
# Disruption Events CRUD
# ---------------------------------------------------------------------------

DISRUPTION_FORM_HTML = """
<h1>{{ heading }}</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post">
  <div class="form-row">
    <label for="route_id">Route *</label>
    <select id="route_id" name="route_id" required>
      <option value="">-- Select a route --</option>
      {% for r in routes %}
        <option value="{{ r['id'] }}" {% if form.route_id|string == r['id']|string %}selected{% endif %}>
          {{ r['route_code'] }} - {{ r['name'] }}
        </option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="affected_stop_id">Affected Stop (optional)</label>
    <select id="affected_stop_id" name="affected_stop_id">
      <option value="">-- None --</option>
      {% for s in stops %}
        <option value="{{ s['id'] }}" {% if form.affected_stop_id|string == s['id']|string %}selected{% endif %}>
          {{ s['stop_code'] }} - {{ s['name'] }}
        </option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="affected_trip_id">Affected Trip (optional)</label>
    <select id="affected_trip_id" name="affected_trip_id">
      <option value="">-- None --</option>
      {% for t in trips %}
        <option value="{{ t['id'] }}" {% if form.affected_trip_id|string == t['id']|string %}selected{% endif %}>
          #{{ t['id'] }} - {{ t['headsign'] }} ({{ t['scheduled_departure'] }})
        </option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="raw_driver_note">Driver / Dispatcher Note *</label>
    <textarea id="raw_driver_note" name="raw_driver_note" rows="3" required>{{ form.raw_driver_note }}</textarea>
  </div>
  <div class="form-row">
    <label for="severity">Severity *</label>
    <select id="severity" name="severity">
      {% for option in ['minor', 'major', 'critical'] %}
        <option value="{{ option }}" {% if form.severity == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="diversion_summary">Diversion Summary (optional)</label>
    <textarea id="diversion_summary" name="diversion_summary" rows="2">{{ form.diversion_summary or '' }}</textarea>
  </div>
  <div class="form-row">
    <label for="status">Status *</label>
    <select id="status" name="status">
      {% for option in ['open', 'resolved'] %}
        <option value="{{ option }}" {% if form.status == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="resolved_at">Resolved At (optional, YYYY-MM-DD HH:MM:SS)</label>
    <input id="resolved_at" name="resolved_at" value="{{ form.resolved_at or '' }}">
  </div>
  <div class="actions">
    <button type="submit">Save Disruption Event</button>
    <a href="{{ url_for('disruptions_list') }}">Cancel</a>
  </div>
</form>
"""


@app.route("/disruptions")
def disruptions_list():
    body = """
    <h1>Disruption Events</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p><a href="{{ url_for('disruption_new') }}">+ Log Disruption Event</a></p>
    {% endif %}
    <table>
      <tr>
        <th>ID</th><th>Route ID</th><th>Severity</th><th>Status</th><th>Note</th><th>Created At</th>
        {% if g.user['role'] == 'dispatcher' %}<th>Actions</th>{% endif %}
      </tr>
      {% for e in events %}
        <tr>
          <td><a href="{{ url_for('disruption_detail', event_id=e['id']) }}">{{ e['id'] }}</a></td>
          <td>{{ e['route_id'] }}</td>
          <td>{{ e['severity'] }}</td>
          <td>{{ e['status'] }}</td>
          <td>{{ e['raw_driver_note'] }}</td>
          <td>{{ e['created_at'] }}</td>
          {% if g.user['role'] == 'dispatcher' %}
            <td><a href="{{ url_for('disruption_edit', event_id=e['id']) }}">Edit</a></td>
          {% endif %}
        </tr>
      {% else %}
        <tr><td colspan="{{ 7 if g.user['role'] == 'dispatcher' else 6 }}">No disruption events found.</td></tr>
      {% endfor %}
    </table>
    """
    return render_page("Disruption Events", body, events=db.list_disruption_events())


@app.route("/disruptions/new", methods=["GET", "POST"])
def disruption_new():
    routes = db.list_routes()
    stops = db.list_stops()
    trips = db.list_trips()
    form = {
        "route_id": "",
        "affected_stop_id": "",
        "affected_trip_id": "",
        "raw_driver_note": "",
        "severity": "minor",
        "diversion_summary": "",
        "status": "open",
        "resolved_at": "",
    }
    if request.method == "POST":
        form = {
            "route_id": request.form.get("route_id", ""),
            "affected_stop_id": request.form.get("affected_stop_id", ""),
            "affected_trip_id": request.form.get("affected_trip_id", ""),
            "raw_driver_note": request.form.get("raw_driver_note", ""),
            "severity": request.form.get("severity", "minor"),
            "diversion_summary": request.form.get("diversion_summary", ""),
            "status": request.form.get("status", "open"),
            "resolved_at": request.form.get("resolved_at", ""),
        }
        try:
            event_id = db.create_disruption_event(
                route_id=parse_int(form["route_id"], "Route"),
                raw_driver_note=clean_text(form["raw_driver_note"]),
                affected_stop_id=parse_int(form["affected_stop_id"], "Affected Stop", required=False),
                affected_trip_id=parse_int(form["affected_trip_id"], "Affected Trip", required=False),
                severity=clean_text(form["severity"]),
                diversion_summary=clean_text(form["diversion_summary"]),
                status=clean_text(form["status"]),
                resolved_at=clean_text(form["resolved_at"]),
            )
            return redirect(url_for("disruption_detail", event_id=event_id))
        except ValueError as exc:
            return render_page(
                "New Disruption Event",
                DISRUPTION_FORM_HTML,
                status_code=400,
                heading="Log Disruption Event",
                form=form,
                routes=routes,
                stops=stops,
                trips=trips,
                error=str(exc),
            )
        except sqlite3.IntegrityError as exc:
            return render_page(
                "New Disruption Event",
                DISRUPTION_FORM_HTML,
                status_code=400,
                heading="Log Disruption Event",
                form=form,
                routes=routes,
                stops=stops,
                trips=trips,
                error=friendly_integrity_error(exc),
            )
    return render_page(
        "New Disruption Event",
        DISRUPTION_FORM_HTML,
        heading="Log Disruption Event",
        form=form,
        routes=routes,
        stops=stops,
        trips=trips,
        error=None,
    )


@app.route("/disruptions/<int:event_id>")
def disruption_detail(event_id):
    event = db.get_disruption_event(event_id)
    if event is None:
        return not_found_page("Disruption Event")
    body = """
    <h1>Disruption Event #{{ event['id'] }}</h1>
    <p><strong>Route ID:</strong> {{ event['route_id'] }}</p>
    <p><strong>Affected Stop ID:</strong> {{ event['affected_stop_id'] or 'None' }}</p>
    <p><strong>Affected Trip ID:</strong> {{ event['affected_trip_id'] or 'None' }}</p>
    <p><strong>Driver Note:</strong> {{ event['raw_driver_note'] }}</p>
    <p><strong>Severity:</strong> {{ event['severity'] }}</p>
    <p><strong>Diversion Summary:</strong> {{ event['diversion_summary'] or 'None' }}</p>
    <p><strong>Status:</strong> {{ event['status'] }}</p>
    <p><strong>Created At:</strong> {{ event['created_at'] }}</p>
    <p><strong>Resolved At:</strong> {{ event['resolved_at'] or 'Not resolved' }}</p>
    <div class="actions">
      {% if g.user['role'] == 'dispatcher' %}
        <a href="{{ url_for('disruption_edit', event_id=event['id']) }}">Edit</a>
        <form class="inline-form" method="post" action="{{ url_for('disruption_delete', event_id=event['id']) }}">
          <button type="submit">Delete</button>
        </form>
      {% endif %}
      <a href="{{ url_for('disruptions_list') }}">Back to Disruptions</a>
    </div>
    """
    return render_page(f"Disruption Event #{event['id']}", body, event=event)


@app.route("/disruptions/<int:event_id>/edit", methods=["GET", "POST"])
def disruption_edit(event_id):
    event = db.get_disruption_event(event_id)
    if event is None:
        return not_found_page("Disruption Event")
    routes = db.list_routes()
    stops = db.list_stops()
    trips = db.list_trips()
    form = dict(event)
    if request.method == "POST":
        form = {
            "route_id": request.form.get("route_id", ""),
            "affected_stop_id": request.form.get("affected_stop_id", ""),
            "affected_trip_id": request.form.get("affected_trip_id", ""),
            "raw_driver_note": request.form.get("raw_driver_note", ""),
            "severity": request.form.get("severity", "minor"),
            "diversion_summary": request.form.get("diversion_summary", ""),
            "status": request.form.get("status", "open"),
            "resolved_at": request.form.get("resolved_at", ""),
        }
        try:
            updated = db.update_disruption_event(
                event_id=event_id,
                route_id=parse_int(form["route_id"], "Route"),
                raw_driver_note=clean_text(form["raw_driver_note"]),
                affected_stop_id=parse_int(form["affected_stop_id"], "Affected Stop", required=False),
                affected_trip_id=parse_int(form["affected_trip_id"], "Affected Trip", required=False),
                severity=clean_text(form["severity"]),
                diversion_summary=clean_text(form["diversion_summary"]),
                status=clean_text(form["status"]),
                resolved_at=clean_text(form["resolved_at"]),
            )
            if updated is None:
                return not_found_page("Disruption Event")
            return redirect(url_for("disruption_detail", event_id=event_id))
        except ValueError as exc:
            return render_page(
                "Edit Disruption Event",
                DISRUPTION_FORM_HTML,
                status_code=400,
                heading=f"Edit Disruption Event #{event_id}",
                form=form,
                routes=routes,
                stops=stops,
                trips=trips,
                error=str(exc),
            )
        except sqlite3.IntegrityError as exc:
            return render_page(
                "Edit Disruption Event",
                DISRUPTION_FORM_HTML,
                status_code=400,
                heading=f"Edit Disruption Event #{event_id}",
                form=form,
                routes=routes,
                stops=stops,
                trips=trips,
                error=friendly_integrity_error(exc),
            )
    return render_page(
        "Edit Disruption Event",
        DISRUPTION_FORM_HTML,
        heading=f"Edit Disruption Event #{event_id}",
        form=form,
        routes=routes,
        stops=stops,
        trips=trips,
        error=None,
    )


@app.route("/disruptions/<int:event_id>/delete", methods=["POST"])
def disruption_delete(event_id):
    event = db.get_disruption_event(event_id)
    if event is None:
        return not_found_page("Disruption Event")
    try:
        db.delete_disruption_event(event_id)
        return redirect(url_for("disruptions_list"))
    except sqlite3.IntegrityError as exc:
        body = """
        <h1>Disruption Event #{{ event['id'] }}</h1>
        <div class="error">{{ error }}</div>
        <p><a href="{{ url_for('disruption_detail', event_id=event['id']) }}">Back to Disruption Event</a></p>
        """
        return render_page(
            f"Disruption Event #{event['id']}",
            body,
            status_code=400,
            event=event,
            error=friendly_integrity_error(exc, action="delete"),
        )


# ---------------------------------------------------------------------------
# Service Alerts CRUD
# ---------------------------------------------------------------------------

ALERT_FORM_HTML = """
<h1>{{ heading }}</h1>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="post">
  <div class="form-row">
    <label for="disruption_id">Disruption Event *</label>
    <select id="disruption_id" name="disruption_id" required>
      <option value="">-- Select a disruption event --</option>
      {% for e in events %}
        <option value="{{ e['id'] }}" {% if form.disruption_id|string == e['id']|string %}selected{% endif %}>
          #{{ e['id'] }} ({{ e['severity'] }}) - {{ e['raw_driver_note'] }}
        </option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="mode">Mode *</label>
    <select id="mode" name="mode">
      {% for option in ['bus', 'rail', 'luas'] %}
        <option value="{{ option }}" {% if form.mode == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="channel">Channel *</label>
    <select id="channel" name="channel">
      {% for option in ['web', 'sms', 'signage'] %}
        <option value="{{ option }}" {% if form.channel == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="tone">Tone *</label>
    <select id="tone" name="tone">
      {% for option in ['urgent', 'informational'] %}
        <option value="{{ option }}" {% if form.tone == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="message_body">Message Body (max 500 chars) *</label>
    <textarea id="message_body" name="message_body" rows="3" required>{{ form.message_body }}</textarea>
  </div>
  <div class="form-row">
    <label for="status">Status *</label>
    <select id="status" name="status">
      {% for option in ['draft', 'published', 'archived'] %}
        <option value="{{ option }}" {% if form.status == option %}selected{% endif %}>{{ option }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="form-row">
    <label for="published_at">Published At (optional, YYYY-MM-DD HH:MM:SS)</label>
    <input id="published_at" name="published_at" value="{{ form.published_at or '' }}">
  </div>
  <div class="actions">
    <button type="submit">Save Service Alert</button>
    <a href="{{ url_for('alerts_list') }}">Cancel</a>
  </div>
</form>
"""


@app.route("/alerts")
def alerts_list():
    body = """
    <h1>Service Alerts</h1>
    {% if g.user['role'] == 'dispatcher' %}
      <p><a href="{{ url_for('alert_new') }}">+ Create Service Alert</a></p>
    {% endif %}
    <table>
      <tr>
        <th>ID</th><th>Disruption ID</th><th>Mode</th><th>Channel</th><th>Tone</th><th>Status</th><th>Message</th>
        {% if g.user['role'] == 'dispatcher' %}<th>Actions</th>{% endif %}
      </tr>
      {% for a in alerts %}
        <tr>
          <td><a href="{{ url_for('alert_detail', alert_id=a['id']) }}">{{ a['id'] }}</a></td>
          <td>{{ a['disruption_id'] }}</td>
          <td>{{ a['mode'] }}</td>
          <td>{{ a['channel'] }}</td>
          <td>{{ a['tone'] }}</td>
          <td>{{ a['status'] }}</td>
          <td>{{ a['message_body'] }}</td>
          {% if g.user['role'] == 'dispatcher' %}
            <td><a href="{{ url_for('alert_edit', alert_id=a['id']) }}">Edit</a></td>
          {% endif %}
        </tr>
      {% else %}
        <tr><td colspan="{{ 8 if g.user['role'] == 'dispatcher' else 7 }}">No service alerts found.</td></tr>
      {% endfor %}
    </table>
    """
    return render_page("Service Alerts", body, alerts=db.list_service_alerts())


@app.route("/alerts/new", methods=["GET", "POST"])
def alert_new():
    events = db.list_disruption_events()
    form = {
        "disruption_id": "",
        "mode": "bus",
        "channel": "web",
        "tone": "informational",
        "message_body": "",
        "status": "draft",
        "published_at": "",
    }
    if request.method == "POST":
        form = {
            "disruption_id": request.form.get("disruption_id", ""),
            "mode": request.form.get("mode", "bus"),
            "channel": request.form.get("channel", "web"),
            "tone": request.form.get("tone", "informational"),
            "message_body": request.form.get("message_body", ""),
            "status": request.form.get("status", "draft"),
            "published_at": request.form.get("published_at", ""),
        }
        try:
            alert_id = db.create_service_alert(
                disruption_id=parse_int(form["disruption_id"], "Disruption Event"),
                mode=clean_text(form["mode"]),
                channel=clean_text(form["channel"]),
                tone=clean_text(form["tone"]),
                message_body=clean_text(form["message_body"]),
                status=clean_text(form["status"]),
                published_at=clean_text(form["published_at"]),
            )
            return redirect(url_for("alert_detail", alert_id=alert_id))
        except ValueError as exc:
            return render_page("New Service Alert", ALERT_FORM_HTML, status_code=400, heading="Create Service Alert", form=form, events=events, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "New Service Alert",
                ALERT_FORM_HTML,
                status_code=400,
                heading="Create Service Alert",
                form=form,
                events=events,
                error=friendly_integrity_error(exc),
            )
    return render_page("New Service Alert", ALERT_FORM_HTML, heading="Create Service Alert", form=form, events=events, error=None)


@app.route("/alerts/<int:alert_id>")
def alert_detail(alert_id):
    alert = db.get_service_alert(alert_id)
    if alert is None:
        return not_found_page("Service Alert")
    body = """
    <h1>Service Alert #{{ alert['id'] }}</h1>
    <p><strong>Disruption Event ID:</strong> {{ alert['disruption_id'] }}</p>
    <p><strong>Mode:</strong> {{ alert['mode'] }}</p>
    <p><strong>Channel:</strong> {{ alert['channel'] }}</p>
    <p><strong>Tone:</strong> {{ alert['tone'] }}</p>
    <p><strong>Message:</strong> {{ alert['message_body'] }}</p>
    <p><strong>Status:</strong> {{ alert['status'] }}</p>
    <p><strong>Published At:</strong> {{ alert['published_at'] or 'Not published' }}</p>
    <div class="actions">
      {% if g.user['role'] == 'dispatcher' %}
        <a href="{{ url_for('alert_edit', alert_id=alert['id']) }}">Edit</a>
        <form class="inline-form" method="post" action="{{ url_for('alert_delete', alert_id=alert['id']) }}">
          <button type="submit">Delete</button>
        </form>
      {% endif %}
      <a href="{{ url_for('alerts_list') }}">Back to Service Alerts</a>
    </div>
    """
    return render_page(f"Service Alert #{alert['id']}", body, alert=alert)


@app.route("/alerts/<int:alert_id>/edit", methods=["GET", "POST"])
def alert_edit(alert_id):
    alert = db.get_service_alert(alert_id)
    if alert is None:
        return not_found_page("Service Alert")
    events = db.list_disruption_events()
    form = dict(alert)
    if request.method == "POST":
        form = {
            "disruption_id": request.form.get("disruption_id", ""),
            "mode": request.form.get("mode", "bus"),
            "channel": request.form.get("channel", "web"),
            "tone": request.form.get("tone", "informational"),
            "message_body": request.form.get("message_body", ""),
            "status": request.form.get("status", "draft"),
            "published_at": request.form.get("published_at", ""),
        }
        try:
            updated = db.update_service_alert(
                alert_id=alert_id,
                disruption_id=parse_int(form["disruption_id"], "Disruption Event"),
                mode=clean_text(form["mode"]),
                channel=clean_text(form["channel"]),
                tone=clean_text(form["tone"]),
                message_body=clean_text(form["message_body"]),
                status=clean_text(form["status"]),
                published_at=clean_text(form["published_at"]),
            )
            if updated is None:
                return not_found_page("Service Alert")
            return redirect(url_for("alert_detail", alert_id=alert_id))
        except ValueError as exc:
            return render_page("Edit Service Alert", ALERT_FORM_HTML, status_code=400, heading=f"Edit Service Alert #{alert_id}", form=form, events=events, error=str(exc))
        except sqlite3.IntegrityError as exc:
            return render_page(
                "Edit Service Alert",
                ALERT_FORM_HTML,
                status_code=400,
                heading=f"Edit Service Alert #{alert_id}",
                form=form,
                events=events,
                error=friendly_integrity_error(exc),
            )
    return render_page("Edit Service Alert", ALERT_FORM_HTML, heading=f"Edit Service Alert #{alert_id}", form=form, events=events, error=None)


@app.route("/alerts/<int:alert_id>/delete", methods=["POST"])
def alert_delete(alert_id):
    if not db.delete_service_alert(alert_id):
        return not_found_page("Service Alert")
    return redirect(url_for("alerts_list"))


if __name__ == "__main__":
    app.run(debug=True)