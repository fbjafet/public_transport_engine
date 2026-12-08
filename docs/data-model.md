# Data model: Multimodal Public Transit Disruption & Passenger notification Engine

## The app in one sentence

Dispatchers (with admin access) use it to monitor transport operations across bus, rail, and Luas, log route disruptions, and send automated multi-channel alerts (web, SMS, digital signage), while commuters use it to check for route updates.

## Entities (the things the app stores)

| Entity            | One row means...                                                                                            |
| ----------------- | ----------------------------------------------------------------------------------------------------------- |
| routes            | One recurring transport route across bus, rail, or Luas (tram) that repeats its timetable daily.            |
| stops             | One specific physical stop with an unchangeable stop number that never changes.                             |
| trips             | One timetable slot journey belonging to a route (repeating daily, though some trips do not run every day).  |
| disruption_events | One punctual disruption event that affects a route (and optionally a specific stop and/or a specific trip). |
| service_alerts    | One punctual alert created or sent to commuters on a specific channel once a disruption event takes place.  |
| users             | One staff account (dispatcher or viewer) that can sign in to the dashboard.                                 |
| route_stops       | One ordered link placing a physical stop at a numbered position along a specific route.                     |

## Fields

### [users]

| Field         | Type    | Required? | Rules (constraints)                                                  | Example         |
| ------------- | ------- | --------- | -------------------------------------------------------------------- | --------------- |
| id            | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                            | 1               |
| username      | TEXT    | yes       | NOT NULL, UNIQUE, CHECK (length(username) <= 80)                     | dispatcher1     |
| password_hash | TEXT    | yes       | NOT NULL                                                             | scrypt:32768... |
| role          | TEXT    | yes       | NOT NULL, DEFAULT 'viewer', CHECK (role IN ('dispatcher', 'viewer')) | dispatcher      |
| is_active     | INTEGER | yes       | NOT NULL, DEFAULT 1, CHECK (is_active IN (0, 1))                     | 1               |

### [Routes]

| Field      | Type    | Required? | Rules (constraints)                                                                          | Example                      |
| ---------- | ------- | --------- | -------------------------------------------------------------------------------------------- | ---------------------------- |
| id         | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                                                    | 1                            |
| route_code | TEXT    | yes       | NOT NULL, UNIQUE, CHECK (length(route_code) <= 20)                                           | 46A                          |
| name       | TEXT    | yes       | NOT NULL, CHECK (length(name) <= 150)                                                        | Dun Laoghaire - Phoenix Park |
| mode       | TEXT    | yes       | NOT NULL, CHECK (mode IN ('bus', 'rail', 'luas'))                                            | bus                          |
| status     | TEXT    | yes       | NOT NULL, DEFAULT 'normal', CHECK (status IN ('normal', 'delayed', 'diverted', 'suspended')) | normal                       |

### [Stops]

| Field               | Type    | Required? | Rules (constraints)                                        | Example                |
| ------------------- | ------- | --------- | ---------------------------------------------------------- | ---------------------- |
| id                  | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                  | 1                      |
| stop_code           | TEXT    | yes       | NOT NULL, UNIQUE, CHECK (length(stop_code) <= 20)          | 7602                   |
| name                | TEXT    | yes       | NOT NULL, CHECK (length(name) <= 150)                      | O'Connell Street Upper |
| latitude            | REAL    | yes       | NOT NULL, CHECK (latitude BETWEEN -90.0 AND 90.0)          | 53.3514                |
| longitude           | REAL    | yes       | NOT NULL, CHECK (longitude BETWEEN -180.0 AND 180.0)       | -6.2603                |
| has_digital_signage | INTEGER | yes       | NOT NULL, DEFAULT 0, CHECK (has_digital_signage IN (0, 1)) | 1                      |

### [route_stops]

| Field         | Type    | Required? | Rules (constraints)                                        | Example |
| ------------- | ------- | --------- | ---------------------------------------------------------- | ------- |
| route_id      | INTEGER | yes       | NOT NULL, FOREIGN KEY to routes(id) ON DELETE RESTRICT, PK | 1       |
| stop_id       | INTEGER | yes       | NOT NULL, FOREIGN KEY to stops(id) ON DELETE RESTRICT, PK  | 2       |
| stop_sequence | INTEGER | yes       | NOT NULL, CHECK (stop_sequence >= 1), UNIQUE with route_id | 1       |

### [Trips]

| Field               | Type    | Required? | Rules (constraints)                                                                              | Example             |
| ------------------- | ------- | --------- | ------------------------------------------------------------------------------------------------ | ------------------- |
| id                  | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                                                        | 1                   |
| route_id            | INTEGER | yes       | NOT NULL, FOREIGN KEY to routes(id) ON DELETE RESTRICT](id)                                      | 1                   |
| headsign            | TEXT    | yes       | NOT NULL, CHECK (length(headsign) <= 150)                                                        | Phoenix Park        |
| scheduled_departure | TEXT    | yes       | NOT NULL (GUESS: please check — ISO-8601 date and time text)                                     | 2026-11-30 08:30:00 |
| delay_minutes       | INTEGER | yes       | NOT NULL, DEFAULT 0, CHECK (delay_minutes >= 0)                                                  | 0                   |
| status              | TEXT    | yes       | NOT NULL, DEFAULT 'scheduled', CHECK (status IN ('scheduled', 'active', 'delayed', 'cancelled')) | scheduled           |

### [disruption_events]

| Field             | Type    | Required? | Rules (constraints)                                                                       | Example                                           |
| ----------------- | ------- | --------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------- |
| id                | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                                                 | 1                                                 |
| route_id          | INTEGER | yes       | NOT NULL, FOREIGN KEY to routes(id) ON DELETE RESTRICT                                    | 1                                                 |
| affected_stop_id  | INTEGER | no        | FOREIGN KEY to stops(id) ON DELETE RESTRICT                                               | 1                                                 |
| affected_trip_id  | INTEGER | no        | FOREIGN KEY to trips(id) ON DELETE SET NULL                                               | 1                                                 |
| raw_driver_note   | TEXT    | yes       | NOT NULL                                                                                  | Roadworks blocking inbound lane near O'Connell St |
| severity          | TEXT    | yes       | NOT NULL, DEFAULT 'minor', CHECK (severity IN ('minor', 'major', 'critical'))             | major                                             |
| diversion_summary | TEXT    | no        | None                                                                                      | Diverting via Parnell Square until further notice |
| status            | TEXT    | yes       | NOT NULL, DEFAULT 'open', CHECK (status IN ('open', 'resolved'))                          | open                                              |
| created_at        | TEXT    | yes       | NOT NULL, DEFAULT CURRENT_TIMESTAMP (GUESS: please check — ISO-8601 timestamp text)       | 2026-11-30 08:35:00                               |
| resolved_at       | TEXT    | no        | None (GUESS: please check — ISO-8601 timestamp text)                                      | 2026-11-30 10:15:00                               |
| route_status      | TEXT    | yes       | NOT NULL, DEFAULT 'delayed', CHECK (route_status IN ('delayed', 'diverted', 'suspended')) | diverted                                          |
| summary_source    | TEXT    | yes       | NOT NULL, DEFAULT 'template', CHECK (summary_source IN ('ai', 'template'))                | template                                          |
### [service_alerts]

| Field         | Type    | Required? | Rules (constraints)                                                                            | Example                                                              |
| ------------- | ------- | --------- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| id            | INTEGER | yes       | PRIMARY KEY AUTOINCREMENT                                                                      | 1                                                                    |
| disruption_id | INTEGER | yes       | NOT NULL, FOREIGN KEY to disruption_events(id) ON DELETE RESTRICT                              | 1                                                                    |
| mode          | TEXT    | yes       | NOT NULL, CHECK (mode IN ('bus', 'rail', 'luas')) (GUESS: please check — lowercase formatting) | bus                                                                  |
| channel       | TEXT    | yes       | NOT NULL, CHECK (channel IN ('web', 'sms', 'signage'))                                         | sms                                                                  |
| tone          | TEXT    | yes       | NOT NULL, CHECK (tone IN ('urgent', 'informational'))                                          | urgent                                                               |
| message_body  | TEXT    | yes       | NOT NULL, CHECK (length(message_body) <= 500)                                                  | Bus Route 46A delayed by 15 mins due to roadworks near O'Connell St. |
| status        | TEXT    | yes       | NOT NULL, DEFAULT 'draft', CHECK (status IN ('draft', 'published', 'archived'))                | published                                                            |
| published_at  | TEXT    | no        | None                                                                                           | 2026-11-30 08:37:00                                                  |


## Relationships

- One **route** (`routes`) has many **trips** (`trips`). Each trip belongs to exactly one route (`trips.route_id` -> `routes.id`). - 
- One **route** (`routes`) has many **disruption events** (`disruption_events`). Each disruption event belongs to exactly one route (`disruption_events.route_id` -> `routes.id`). - 
- One **stop** (`stops`) can be linked to many **disruption events** (`disruption_events`). Each disruption event optionally references at most one affected stop (`disruption_events.affected_stop_id` -> `stops.id`). - 
- One **trip** (`trips`) can be linked to many **disruption events** (`disruption_events`). Each disruption event optionally references at most one affected trip (`disruption_events.affected_trip_id` -> `trips.id`). - 
- One **disruption event** (`disruption_events`) has many **service alerts** (`service_alerts`). Each service alert belongs to exactly one disruption event (`service_alerts.disruption_id` -> `disruption_events.id`).
- Many **routes** (`routes`) link to many **stops** (`stops`) in order through `route_stops` (`route_stops.route_id` -> `routes.id`, `route_stops.stop_id` -> `stops.id`).

## The delete rule (my decision, with my reason)

1. If someone deletes a [route] that still has [trips] or [disruptions events]

- [x] **RESTRICT**: block the delete. The [route] stays until its [trips] and [disruptions events] are dealt with.
- [ ] **CASCADE**: delete the [trips] or [disruptions events] too, silently.
- [ ] **SET NULL**: keep the [trips] or [disruptions events] but empty their link (the link column must then allow NULL).

**I chose:** [RESTRICT]

**Because:** [A trip cannot exist without a route attached, so connected trips and disruption events must be handled first rather than deleting the route out from under them.]

2. If someone deletes a [disruption_event] that still has [service_alerts]

- [x] **RESTRICT**: block the delete. The [disruption_event] stays until its [service_alerts] are dealt with.
- [ ] **CASCADE**: delete the [service_alerts] too, silently.
- [ ] **SET NULL**: keep the [service_alerts] but empty their link (the link column must then allow NULL).

**I chose:** [RESTRICT]

**Because:** [While a service alert is live, it has to be attached to a disruption event.]

3. If someone deletes a [stop] that still has [disruptions events]

- [x] **RESTRICT**: block the delete. The [stop] stays until its [disruptions events] are dealt with.
- [ ] **CASCADE**: delete the [disruptions events] too, silently.
- [ ] **SET NULL**: keep the [disruptions events] but empty their link (the link column must then allow NULL).

**I chose:** [RESTRICT]

**Because:** [A stop is an unchangeable number that will always be active and cannot be deleted.]

4. If someone deletes a [trip] that still has [trips] or [disruptions events]

- [ ] **RESTRICT**: block the delete. The [trip] stays until its [disruption_events] are dealt with.
- [ ] **CASCADE**: delete the [disruption_events] too, silently.
- [x] **SET NULL**: keep the [disruption_events] but empty their [affected_trip_id] link (the link column allows NULL).

**I chose:** [SET NULL]

**Because:** [A trip can be cleared from a disruption event without losing the disruption event itself.]

5. If someone deletes a [route] or [stop] that is still mapped in [route_stops]
- [x] **RESTRICT**: block the delete until the [route-stop] links are removed first 

**I chose:** [RESTRICT]

**Because:** [Follow suit with the existing restrict rules on routes and stops]
## Diagram


```mermaid
erDiagram
	ROUTES ||--o{ ROUTE_STOPS : "includes (ON DELETE RESTRICT)"
	STOPS ||--o{ ROUTE_STOPS : "listed_in (ON DELETE RESTRICT)" 
	ROUTES ||--o{ TRIPS : "has (ON DELETE RESTRICT)"
	ROUTES ||--o{ DISRUPTION_EVENTS : "experiences (ON DELETE RESTRICT)"
	STOPS |o--o{ DISRUPTION_EVENTS : "affected_in (ON DELETE RESTRICT)"
	TRIPS |o--o{ DISRUPTION_EVENTS : "affected_in (ON DELETE SET NULL)" 
	DISRUPTION_EVENTS ||--o{ SERVICE_ALERTS : "triggers (ON DELETE RESTRICT)"
	
	USERS { 
		int id PK 
		text username UK 
		text password_hash 
		text role 
		int is_active
	}
    
    ROUTES { 
	    int id PK 
	    text route_code UK 
	    text name 
	    text mode 
	    text status
    }
    STOPS { 
	    int id PK 
	    text stop_code UK 
	    text name 
	    real latitude 
	    real longitude 
	    int has_digital_signage
    }
    ROUTE_STOPS { 
	    int route_id PK,FK 
	    int stop_id PK,FK 
	    int stop_sequence UK "unique per route_id"
	}
    TRIPS { 
	    int id PK 
	    int route_id FK 
	    text headsign 
	    text scheduled_departure 
	    int delay_minutes 
	    text status
	}
	DISRUPTION_EVENTS {
		int id PK 
		int route_id FK 
		int affected_stop_id FK 
		int affected_trip_id FK 
		text raw_driver_note 
		text severity 
		text route_status 
		text diversion_summary
		text summary_source
		text status 
		text created_at 
		text resolved_at
	}
	SERVICE_ALERTS {
		int id PK 
		int disruption_id FK 
		text mode 
		text channel 
		text tone 
		text message_body 
		text status 
		text published_at 
	}
```

## What I changed after testing

| Date         | What I changed                                                                                                                                                               | Why (what testing showed me)                                                                                                                                     |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [2026_12_01] | Enforced the Database to "remember" rule number 3 described on AGENTS.md                                                                                                     | [SQLite "forgets" the rule every time it runs, so the rule has to be enforced every time].                                                                       |
| [2026_12_02] | After running the database health check, I kept the alerts for TABLE: disruption_events, TABLE: trips                                                                        | Both alerts were: "No UNIQUE rule. Is there anything here that must never be duplicated (email, code, tag)?". There wasn't any unique values in both tables.<br> |
| [2026_12_02] | Keep alert: "services\ai_service.py line 330: a list called '__all__' at the top of the file. If it holds your app's data, that data disappears when the app restarts." <br> | After run tests with the specific code, alert is a false positive.                                                                                               |
| [2026_12_02] | Generate another schema 002_template_support.sql                                                                                                                             | First schema didn't have the scope for a login page. Changed and added new tables to DB. Also changed templates.                                                 |
| [2026_12_07] | After class week 07 change structure on GitHub repository                                                                                                                    | Clean out duplicated, and not in use files and folders from app old version.                                                                                     |
| [2026_12_07] | Blocked DEBUG=True in production inside app/config.py                                                                                                                        | To match the fail-closed style already in app/config.py                                                                                                          |
| [2026_12_07] | Added a test confirming production blocks DEBUG=True                                                                                                                         | To match watch is done in productions as well                                                                                                                    |
| [2026_12_07] | Added if set(ALERT_TRANSITIONS) != set(ALERT_STATUSES): raise RuntimeError("ALERT_TRANSITIONS and ALERT_STATUSES are out of sync") on services/state.py                      | Create a explicit test to avoid Phyton to strips out assert statements when run with -O                                                                          |
| [2026_12_07] | Added `[lint.per-file-ignores]` on ruff.toml                                                                                                                                 | Test for false positives                                                                                                                                         |
| [2026_12_07] | Adjusted the lines lenght on ruff.toml, app/security.py, tests/test_disruption_flow.py, and seeds/seed_data.py                                                               | To pass ruff test                                                                                                                                                |
