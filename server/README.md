# Autism Games — Analytics Server

A FastAPI + PostgreSQL backend that records player analytics for the Autism Games app
and ships with a built-in admin dashboard.

## What it does

- **Player auth (email + password, JWT).** Sign-up *is* login — a successful sign-up
  returns a token immediately, no separate login step required.
  - New email → account created and signed in.
  - Existing email **with the same password** → treated as a login (idempotent), so a
    user who is already registered and "signs up" again is simply logged back in.
  - Existing email **with a different password** → `409 Conflict`.
- **Mentors & students.** The logged-in account is a *mentor*. A mentor adds and edits
  *students* from the client (home page) and switches the active student during play. Each
  student belongs to the mentor who created them, and endpoints are scoped so a mentor only
  ever sees their own students.
- **Step-by-step analytics, only when logged in.** Every game step is stored as a
  `GameEvent` row (flexible `JSONB` payload). All event endpoints require a valid player
  token, so anonymous play records nothing. Sessions and events carry an optional
  `student_id` (nullable) so a run can be attributed to the selected student.
- **Admin dashboard.** A separate admin login powers a web dashboard at `/admin` to manage
  players (search / enable / disable / delete), browse students and their records, and view
  analytics (totals, activity over time, per-game breakdown).

## Quick start (Docker Compose)

```bash
cd server
cp .env.example .env          # then edit SECRET_KEY / ADMIN_PASSWORD
docker compose up --build
```

- API:        http://localhost:8000
- API docs:   http://localhost:8000/docs
- Dashboard:  http://localhost:8000/admin

On first start the database tables are created automatically and the seed admin from
`ADMIN_EMAIL` / `ADMIN_PASSWORD` is created.

## Run without Docker

You need a PostgreSQL database reachable via `DATABASE_URL`.

```bash
cd server
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/autism_games"
export SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')"
export ADMIN_EMAIL="admin@autism-games.com" ADMIN_PASSWORD="change-me"
python -m app.seed          # create tables + seed admin (also runs on startup)
uvicorn app.main:app --reload
```

## Configuration

All settings come from environment variables (or a `.env` file). See `.env.example`.

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy Postgres URL | `postgresql+psycopg2://postgres:postgres@localhost:5432/autism_games` |
| `SECRET_KEY` | JWT signing key — **set this in production** | insecure placeholder |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Player token lifetime | `86400` (60 days; renewed daily while the app is in use) |
| `ADMIN_TOKEN_EXPIRE_MINUTES` | Admin token lifetime | `480` (8 hours) |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Seed admin created on first start | `admin@autism-games.com` / `admin123` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | localhost dev ports |

## API overview

### Player auth — `/api/auth`
| Method | Path | Notes |
|---|---|---|
| `POST` | `/signup` | Email, password + address & education fields. Returns a token (signs in). Idempotent for same email+password. |
| `POST` | `/login` | Explicit email + password login. |
| `GET`  | `/me` | Current player (requires player token). |

Sign-up body fields: `email`, `password`, `full_name`, `address_line1`, `address_line2`,
`city`, `state`, `postal_code`, `country`, `education_level`, `institution`,
`field_of_study`.

### Students — `/api/students` (require a **player/mentor** token; scoped to the caller)
| Method | Path | Notes |
|---|---|---|
| `GET` | `/students` | List the mentor's students (`include_inactive`). Powers the switch-student picker. |
| `POST` | `/students` | Add a student. |
| `GET` | `/students/{id}` | Student detail (must be yours). |
| `PATCH` | `/students/{id}` | Edit a student. |
| `DELETE` | `/students/{id}` | Delete a student (past records are kept, detached). |

Student body: `full_name` (required), `date_of_birth?`, `notes?`, `avatar?`
(a small UI hint such as an emoji), plus `is_active?` on update.

### Analytics — `/api` (all require a **player** token)
| Method | Path | Notes |
|---|---|---|
| `POST` | `/sessions` | Start a play session (optional grouping; optional `student_id`). |
| `POST` | `/sessions/{id}/end` | End a session, set `final_score`. |
| `POST` | `/events` | Record one step. |
| `POST` | `/events/batch` | Record many steps at once. |

Event body: `game_key`, `event_type`, `step_index?`, `score?`, `student_id?`,
`session_id?`, `payload?` (free-form JSON), `client_timestamp?`. A supplied `student_id`
must belong to the calling mentor.

### Trainer remote — `/api/remote` (require a **player/mentor** token)
Pairs a headset with a trainer's phone so the session can be driven without taking the
headset off the child (see `docs/trainer-remote.md` in the repo root). Rooms live **in
memory**, scoped to the mentor account that created them, and expire after 6 hours idle.

| Method | Path | Notes |
|---|---|---|
| `POST` | `/rooms` | Headset: register a pairing, returns the code to display. |
| `POST` | `/rooms/{code}/join` | Console: attach to that code. |
| `DELETE` | `/rooms/{code}` | Either end: drop the pairing. |
| `POST` | `/rooms/{code}/commands` | Console: queue one `{type, payload}` instruction. |
| `GET` | `/rooms/{code}/commands?after=&wait=` | Headset: pull new commands (long-poll, `wait` ≤ 25s). |
| `POST` | `/rooms/{code}/state` | Headset: publish state + an optional mirror frame. |
| `GET` | `/rooms/{code}/state?after=&wait=&frame=` | Console: read state (long-poll). |

A code belonging to another mentor returns `404`, so knowing one is not enough to reach
somebody else's headset. Command types are opaque to the server — the protocol lives in
the frontend (`src/remote/protocol.ts`).

> **Run one worker.** Pairings are per-process; with two workers a console can join a room
> the headset never sees. The default `uvicorn app.main:app` is correct.

### Admin — `/api/admin` (require an **admin** token; player tokens are rejected)
| Method | Path | Notes |
|---|---|---|
| `POST` | `/login` | Admin email + password. |
| `GET` | `/me` | Current admin. |
| `GET` | `/users` | List/search players (`q`, `limit`, `offset`). |
| `GET` | `/users/{id}` | Player detail. |
| `PATCH` | `/users/{id}` | Update (e.g. `is_active`). |
| `DELETE` | `/users/{id}` | Delete player + their analytics. |
| `GET` | `/users/{id}/events` | A player's events. |
| `GET` | `/students` | List/search students (`q`, `mentor_id`, `limit`, `offset`). |
| `GET` | `/students/{id}` | Student detail. |
| `GET` | `/students/{id}/events` | A student's events. |
| `GET` | `/events` | Events feed (filter by `game_key`, `event_type`, `student_id`). |
| `GET` | `/analytics/summary` | Totals. |
| `GET` | `/analytics/games` | Per-game event/player/avg-score breakdown. |
| `GET` | `/analytics/timeseries?days=30` | Daily events + active players. |

## Wiring up the game frontend

The game is the React/Vite app in the repo root. Analytics are recorded **only for
logged-in players**. A ready-to-use TypeScript client lives at
[`docs/frontend-analytics-client.ts`](./docs/frontend-analytics-client.ts) — copy it into
`src/services/` and use it like:

```ts
import { analytics } from "./services/analytics";

// Optional sign-up (also logs in) on a form submit:
await analytics.signup({ email, password, full_name, city, education_level /* … */ });

// Manage students from the home page:
const student = await analytics.createStudent({ full_name: "Sam", avatar: "🦊" });

// Switch the active student (e.g. from the in-game switch-student control):
analytics.setActiveStudent(student.id);

// Later, anywhere a step happens — no-ops silently if the player isn't logged in.
// The active student is attached automatically:
analytics.recordStep("balldrop", "drop", { lane: 2, hit: true });
```

Point it at the server with `VITE_ANALYTICS_API` (e.g. `http://localhost:8000`).

## Tests

```bash
cd server
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
export TEST_DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/autism_games_test"
pytest
```

The suite covers sign-up/login idempotency, auth enforcement, the full event flow, admin
analytics and user management, the per-session experience record, and participant-code
uniqueness. It **skips automatically** if no database is reachable — so a run that reports
everything skipped is not a passing run. Check the count.

Use `TEST_DATABASE_URL`, not `DATABASE_URL`: the fixtures drop every table at setup and
teardown, and the suite refuses to run against a database whose name does not say `test`.

### Test order

`pytest-randomly` shuffles the order on every run, which is how several tests that quietly
depended on a sibling having run first were found. A failure prints the seed; reproduce it
with `pytest -p randomly --randomly-seed=<seed>`, or pin the order with `-p no:randomly`.
CI runs the fixed order so a red build always reproduces; shuffle locally before you push.
