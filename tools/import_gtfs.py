"""Offline, read-from-zip NTA GTFS importer (Option A: existing tables, no schema changes).

Loads a filtered, static snapshot of routes, stops, canonical stop sequences, and
single-day trip departures into the existing database tables without exposing a web
upload endpoint or modifying database constraints.

Scope:
  - Luas:        100% of routes (GTFS_LUAS.zip)
  - Irish Rail:  100% of routes (GTFS_Irish_Rail.zip)
  - Dublin Bus:  top 20% of routes by scheduled trip count (GTFS_Dublin_Bus.zip)
  - Bus Eireann: top 20% of routes by scheduled trip count (GTFS_Bus_Eireann.zip)

NOTE — STATIC VS. DAILY ROLLING UPDATES:
  This script currently runs in STATIC mode: it imports one representative day's
  timetable anchored to a single date so you can consult stops and departure times
  without scheduling a daily job. Pair this with STATIC_TIMETABLE=1 in your
  environment so routes/dashboard.py displays the stored trips every day.

  FUTURE OPTION (Daily 24–48h rolling updates):
  To switch back to live, rolling daily departures later:
    1. Remove STATIC_TIMETABLE=1 from your environment (or revert the check in
       routes/dashboard.py) so `scheduled_departure >= now - 15 min` is active again.
    2. Change the trip-loading loop below to iterate over `[today, today + 1 day]`
       (or 48 hours), calling `resolve_active_services(zf, day)` for each date and
       anchoring each trip to that `day`.
    3. Run `python tools/import_gtfs.py` once per day via a scheduled task / cron job.
       Existing Trip rows for the imported routes are replaced safely because
       DisruptionEvent.affected_trip_id uses ON DELETE SET NULL.

Usage (from repo root, with .venv active and SECRET_KEY / DATABASE_URL set):
  python tools/import_gtfs.py --data-dir data/gtfs --dry-run
  python tools/import_gtfs.py --data-dir data/gtfs
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select

# Allow running directly as `python tools/import_gtfs.py` from the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import create_app  # noqa: E402
from app.db import get_primary_session  # noqa: E402
from models.constants import MODES  # noqa: E402
from models.transit import Route, Stop, Trip, route_stops  # noqa: E402

DUBLIN_TZ = ZoneInfo("Europe/Dublin")
BATCH_SIZE = 2000
MAX_CODE_LEN = 20
MAX_NAME_LEN = 150
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]+")

# GTFS standard + common extended route_type values mapped to models.constants.MODES.
GTFS_ROUTE_TYPE_MAP = {
    "0": "luas",    # Tram / light rail
    "900": "luas",  # Extended tram
    "2": "rail",    # Rail
    "100": "rail",  # Extended rail
    "3": "bus",     # Bus
    "700": "bus",   # Extended bus
}

WEEKDAY_COLS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


@dataclass(frozen=True)
class OperatorSpec:
    prefix: str
    filename: str
    default_mode: str
    fraction: float  # 1.0 = all routes, 0.20 = top 20% by scheduled trip count


OPERATORS = (
    OperatorSpec("LUAS", "GTFS_LUAS.zip", "luas", 1.0),
    OperatorSpec("IR", "GTFS_Irish_Rail.zip", "rail", 1.0),
    OperatorSpec("DB", "GTFS_Dublin_Bus.zip", "bus", 0.20),
    OperatorSpec("BE", "GTFS_Bus_Eireann.zip", "bus", 0.20),
)


def clean_text(value: str | None, max_len: int) -> str:
    """Strip control characters and collapse whitespace to fit column length."""
    if not value:
        return ""
    cleaned = CONTROL_CHARS.sub(" ", value).strip()
    return cleaned[:max_len]


def bounded_code(raw: str, max_len: int = MAX_CODE_LEN) -> str:
    """Ensure a code fits String(20) while avoiding collisions on truncation."""
    cleaned = clean_text(raw, 200)
    if len(cleaned) <= max_len:
        return cleaned
    digest = hashlib.sha1(cleaned.encode("utf-8"), usedforsecurity=False).hexdigest()[:4]
    return f"{cleaned[: max_len - 5]}_{digest}"


def make_route_code(prefix: str, short_name: str, route_id: str) -> str:
    base = clean_text(short_name, 50) or clean_text(route_id, 50)
    return bounded_code(f"{prefix}-{base}")


def make_stop_code(stop_code: str, stop_id: str) -> str:
    # NTA/TFI stop_codes are nationally unique; fall back to stop_id when blank.
    base = clean_text(stop_code, 50) or clean_text(stop_id, 50)
    return bounded_code(base)


def open_csv(zf: zipfile.ZipFile, member: str):
    """Stream a CSV file directly inside a zip archive without extracting to disk."""
    raw = zf.open(member, "r")
    wrapper = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
    return wrapper, csv.DictReader(wrapper)


def parse_gtfs_date(raw: str) -> date | None:
    try:
        return datetime.strptime(raw.strip(), "%Y%m%d").date()
    except (ValueError, AttributeError):
        return None


def parse_gtfs_time_to_utc(base_date: date, time_str: str) -> datetime | None:
    """Convert GTFS HH:MM:SS (including >= 24:00:00 post-midnight) to UTC."""
    parts = time_str.strip().split(":")
    if len(parts) != 3:
        return None
    try:
        hours, minutes, seconds = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return None
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        return None
    midnight_local = datetime(base_date.year, base_date.month, base_date.day, tzinfo=DUBLIN_TZ)
    local_dt = midnight_local + timedelta(hours=hours, minutes=minutes, seconds=seconds)
    return local_dt.astimezone(timezone.utc)


def resolve_active_services(zf: zipfile.ZipFile, target_date: date) -> tuple[date, set[str]]:
    """Return (resolved_date, active_service_ids) from calendar.txt / calendar_dates.txt."""
    names = set(zf.namelist())
    active: set[str] = set()
    weekday_col = WEEKDAY_COLS[target_date.weekday()]
    all_calendar_services: set[str] = set()

    if "calendar.txt" in names:
        wrapper, reader = open_csv(zf, "calendar.txt")
        with wrapper:
            for row in reader:
                sid = (row.get("service_id") or "").strip()
                if not sid:
                    continue
                all_calendar_services.add(sid)
                start = parse_gtfs_date(row.get("start_date", ""))
                end = parse_gtfs_date(row.get("end_date", ""))
                if start and end and start <= target_date <= end and row.get(weekday_col) == "1":
                    active.add(sid)

    added_by_date: dict[date, set[str]] = defaultdict(set)
    if "calendar_dates.txt" in names:
        wrapper, reader = open_csv(zf, "calendar_dates.txt")
        with wrapper:
            for row in reader:
                sid = (row.get("service_id") or "").strip()
                dt = parse_gtfs_date(row.get("date", ""))
                exc = (row.get("exception_type") or "").strip()
                if not sid or not dt:
                    continue
                if exc == "1":
                    added_by_date[dt].add(sid)
                if dt == target_date:
                    if exc == "1":
                        active.add(sid)
                    elif exc == "2":
                        active.discard(sid)

    if active:
        return target_date, active

    # Fallback if the feed is outside target_date: pick the busiest date in calendar_dates.
    if added_by_date:
        best_date = max(added_by_date, key=lambda d: len(added_by_date[d]))
        print(f"    [info] No services active on {target_date}; using {best_date} instead.")
        return best_date, added_by_date[best_date]

    if all_calendar_services:
        print(f"    [info] No services active on {target_date}; using all calendar services.")
        return target_date, all_calendar_services

    return target_date, set()


def load_operator_snapshot(
    zip_path: Path, spec: OperatorSpec, target_date: date
) -> dict:
    """Parse one GTFS zip into memory-light structures for its selected routes."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        resolved_date, active_services = resolve_active_services(zf, target_date)

        # 1. Read all routes.
        all_routes: dict[str, dict] = {}
        wrapper, reader = open_csv(zf, "routes.txt")
        with wrapper:
            for row in reader:
                rid = (row.get("route_id") or "").strip()
                if not rid:
                    continue
                short_name = clean_text(row.get("route_short_name"), 50)
                long_name = clean_text(row.get("route_long_name"), MAX_NAME_LEN)
                mode = GTFS_ROUTE_TYPE_MAP.get(
                    (row.get("route_type") or "").strip(), spec.default_mode
                )
                if mode not in MODES:
                    mode = spec.default_mode
                all_routes[rid] = {
                    "route_code": make_route_code(spec.prefix, short_name, rid),
                    "name": long_name or short_name or rid,
                    "mode": mode,
                }

        # 2. Scan trips.txt to count trips per route (proxy for most used) and capture active trips.
        route_trip_counts: Counter[str] = Counter()
        active_trips_by_route: dict[str, list[tuple[str, str]]] = defaultdict(list)
        all_trips_by_route: dict[str, list[tuple[str, str]]] = defaultdict(list)

        wrapper, reader = open_csv(zf, "trips.txt")
        with wrapper:
            for row in reader:
                rid = (row.get("route_id") or "").strip()
                tid = (row.get("trip_id") or "").strip()
                sid = (row.get("service_id") or "").strip()
                if rid not in all_routes or not tid:
                    continue
                route_trip_counts[rid] += 1
                headsign = clean_text(row.get("trip_headsign"), MAX_NAME_LEN)
                all_trips_by_route[rid].append((tid, headsign))
                if not active_services or sid in active_services:
                    active_trips_by_route[rid].append((tid, headsign))

        # 3. Select 100% or top 20% of routes by scheduled trip frequency.
        if spec.fraction >= 1.0:
            selected_route_ids = set(all_routes.keys())
        else:
            keep_n = max(1, math.ceil(len(all_routes) * spec.fraction))
            ranked = sorted(all_routes.keys(), key=lambda r: route_trip_counts[r], reverse=True)
            selected_route_ids = set(ranked[:keep_n])

        # Build lookup of trips we care about (active day trips; fallback to all if a route has 0).
        selected_trips: dict[str, tuple[str, str]] = {}  # trip_id -> (route_id, headsign)
        for rid in selected_route_ids:
            chosen = active_trips_by_route.get(rid) or all_trips_by_route.get(rid, [])
            for tid, headsign in chosen:
                selected_trips[tid] = (rid, headsign or all_routes[rid]["name"])

        # 4. Pass 1 over stop_times.txt (fast csv.reader): stop count + earliest departure per trip.
        trip_stop_counts: Counter[str] = Counter()
        trip_first_dep: dict[str, tuple[int, str]] = {}  # trip_id -> (min_seq, dep_time)

        with zf.open("stop_times.txt", "r") as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            header = next(reader)
            idx_tid = header.index("trip_id")
            idx_dep = header.index("departure_time")
            idx_arr = header.index("arrival_time")
            idx_seq = header.index("stop_sequence")
            for row in reader:
                if len(row) <= idx_seq:
                    continue
                tid = row[idx_tid].strip()
                if tid not in selected_trips:
                    continue
                trip_stop_counts[tid] += 1
                try:
                    seq = int(row[idx_seq])
                except ValueError:
                    continue
                dep = row[idx_dep].strip() or row[idx_arr].strip()
                if not dep:
                    continue
                prev = trip_first_dep.get(tid)
                if prev is None or seq < prev[0]:
                    trip_first_dep[tid] = (seq, dep)

        # Pick one canonical trip (most stops) per route to satisfy uq_route_stops_route_sequence.
        canonical_trip_for_route: dict[str, str] = {}
        for tid, (rid, _) in selected_trips.items():
            best_tid = canonical_trip_for_route.get(rid)
            if best_tid is None or trip_stop_counts[tid] > trip_stop_counts[best_tid]:
                canonical_trip_for_route[rid] = tid
        canonical_trip_ids = set(canonical_trip_for_route.values())

        # 5. Pass 2 over stop_times.txt: collect ordered stops only for canonical trips.
        canonical_stops: dict[str, list[tuple[int, str]]] = defaultdict(list)
        needed_stop_ids: set[str] = set()

        if canonical_trip_ids:
            with zf.open("stop_times.txt", "r") as raw:
                reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
                header = next(reader)
                idx_tid = header.index("trip_id")
                idx_stop = header.index("stop_id")
                idx_seq = header.index("stop_sequence")
                for row in reader:
                    tid = row[idx_tid].strip()
                    if tid not in canonical_trip_ids:
                        continue
                    try:
                        seq = int(row[idx_seq])
                    except ValueError:
                        continue
                    stop_id = row[idx_stop].strip()
                    if stop_id:
                        rid = selected_trips[tid][0]
                        canonical_stops[rid].append((seq, stop_id))
                        needed_stop_ids.add(stop_id)

        # 6. Read stops.txt for needed stops only, validating lat/lon CHECK constraints.
        stops_data: dict[str, dict] = {}
        wrapper, reader = open_csv(zf, "stops.txt")
        with wrapper:
            for row in reader:
                sid = (row.get("stop_id") or "").strip()
                if sid not in needed_stop_ids:
                    continue
                try:
                    lat = float(row.get("stop_lat", ""))
                    lon = float(row.get("stop_lon", ""))
                except ValueError:
                    continue
                if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                    continue
                name = clean_text(row.get("stop_name"), MAX_NAME_LEN)
                if not name:
                    continue
                stops_data[sid] = {
                    "stop_code": make_stop_code(row.get("stop_code", ""), sid),
                    "name": name,
                    "latitude": lat,
                    "longitude": lon,
                }

        return {
            "total_routes": len(all_routes),
            "resolved_date": resolved_date,
            "routes": {rid: all_routes[rid] for rid in selected_route_ids},
            "stops": stops_data,
            "canonical_stops": canonical_stops,
            "selected_trips": selected_trips,
            "trip_first_dep": trip_first_dep,
        }


def import_all(data_dir: Path, target_date: date, dry_run: bool) -> None:
    app = create_app()
    with app.app_context(), get_primary_session() as db:
        existing_routes = {r.route_code: r for r in db.scalars(select(Route)).all()}
        existing_stops = {s.stop_code: s for s in db.scalars(select(Stop)).all()}

        for spec in OPERATORS:
            zip_path = data_dir / spec.filename
            if not zip_path.exists():
                print(f"[skip] {zip_path} not found.")
                continue

            print(
                f"[{spec.prefix}] Reading {spec.filename} "
                f"({int(spec.fraction * 100)}% routes)..."
            )
            snap = load_operator_snapshot(zip_path, spec, target_date)
            print(
                f"    Selected {len(snap['routes'])}/{snap['total_routes']} routes, "
                f"{len(snap['stops'])} stops, {len(snap['selected_trips'])} trips "
                f"(service date: {snap['resolved_date']})."
            )
            if dry_run:
                continue

            # Upsert routes (never overwrite derived Route.status).
            gtfs_rid_to_db_id: dict[str, int] = {}
            seen_codes_in_op: set[str] = set()
            for rid, info in snap["routes"].items():
                code = info["route_code"]
                if code in seen_codes_in_op:
                    # Disambiguate rare duplicate short_names within the same operator.
                    code = bounded_code(f"{code}_{rid}")
                seen_codes_in_op.add(code)

                route_obj = existing_routes.get(code)
                if route_obj is None:
                    route_obj = Route(
                        route_code=code,
                        name=info["name"],
                        mode=info["mode"],
                        status="normal",
                    )
                    db.add(route_obj)
                    existing_routes[code] = route_obj
                else:
                    route_obj.name = info["name"]
                    route_obj.mode = info["mode"]
                gtfs_rid_to_db_id[rid] = -1  # filled after flush

            # Upsert stops (never overwrite Stop.has_digital_signage).
            gtfs_sid_to_code: dict[str, str] = {}
            for sid, info in snap["stops"].items():
                code = info["stop_code"]
                stop_obj = existing_stops.get(code)
                if stop_obj is None:
                    stop_obj = Stop(
                        stop_code=code,
                        name=info["name"],
                        latitude=info["latitude"],
                        longitude=info["longitude"],
                        has_digital_signage=False,
                    )
                    db.add(stop_obj)
                    existing_stops[code] = stop_obj
                else:
                    stop_obj.name = info["name"]
                    stop_obj.latitude = info["latitude"]
                    stop_obj.longitude = info["longitude"]
                gtfs_sid_to_code[sid] = code

            db.flush()

            # Map GTFS route_id -> DB route.id.
            seen_codes_in_op.clear()
            for rid, info in snap["routes"].items():
                code = info["route_code"]
                if code in seen_codes_in_op:
                    code = bounded_code(f"{code}_{rid}")
                seen_codes_in_op.add(code)
                gtfs_rid_to_db_id[rid] = existing_routes[code].id

            db_route_ids = list(set(gtfs_rid_to_db_id.values()))
            if not db_route_ids:
                continue

            # Refresh canonical route_stops for these routes (contiguous 1..N sequence).
            db.execute(delete(route_stops).where(route_stops.c.route_id.in_(db_route_ids)))
            rs_rows: list[dict] = []
            for rid, seq_stops in snap["canonical_stops"].items():
                db_rid = gtfs_rid_to_db_id[rid]
                seen_stop_ids: set[int] = set()
                seq_num = 1
                for _, gtfs_sid in sorted(seq_stops, key=lambda x: x[0]):
                    code = gtfs_sid_to_code.get(gtfs_sid)
                    if not code:
                        continue
                    db_sid = existing_stops[code].id
                    if db_sid in seen_stop_ids:
                        continue
                    seen_stop_ids.add(db_sid)
                    rs_rows.append(
                        {"route_id": db_rid, "stop_id": db_sid, "stop_sequence": seq_num}
                    )
                    seq_num += 1
            for i in range(0, len(rs_rows), BATCH_SIZE):
                db.execute(insert(route_stops), rs_rows[i : i + BATCH_SIZE])

            # Replace static Trip rows for these routes (affected_trip_id is ON DELETE SET NULL).
            db.execute(delete(Trip).where(Trip.route_id.in_(db_route_ids)))
            trip_rows: list[dict] = []
            base_date = snap["resolved_date"]
            for tid, (rid, headsign) in snap["selected_trips"].items():
                first_dep = snap["trip_first_dep"].get(tid)
                if not first_dep:
                    continue
                dep_utc = parse_gtfs_time_to_utc(base_date, first_dep[1])
                if dep_utc is None:
                    continue
                trip_rows.append(
                    {
                        "route_id": gtfs_rid_to_db_id[rid],
                        "headsign": headsign[:MAX_NAME_LEN],
                        "scheduled_departure": dep_utc,
                        "delay_minutes": 0,
                        "status": "scheduled",
                    }
                )
            for i in range(0, len(trip_rows), BATCH_SIZE):
                db.execute(insert(Trip), trip_rows[i : i + BATCH_SIZE])

            db.commit()
            print(
                f"    Saved {len(db_route_ids)} routes, {len(rs_rows)} route-stop links, "
                f"{len(trip_rows)} trips."
            )

    print("Dry run complete (no database changes made)." if dry_run else "GTFS import complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Import static NTA GTFS snapshot into the DB.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=REPO_ROOT / "data" / "gtfs",
        help="Folder containing GTFS_*.zip files (default: data/gtfs).",
    )
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=date.today(),
        help="Representative service date YYYY-MM-DD (default: today).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and print counts without writing to the database.",
    )
    args = parser.parse_args()
    import_all(args.data_dir, args.date, args.dry_run)


if __name__ == "__main__":
    main()