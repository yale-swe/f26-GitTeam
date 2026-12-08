# DevSync

DevSync is a project-health and coordination platform for small software teams. A team defines what it plans to build (summary, features, milestones, deliverables, deadlines). DevSync then pulls in GitHub activity and Discord discussion and compares it against that plan. The result is a dashboard showing current progress, upcoming deadlines, recent work, blockers, and likely next steps.

DevSync does not replace GitHub or Discord. It gives a higher-level view of the project that neither tool provides on its own.

## Live site

The deployed app is [https://f26-git-team.vercel.app](https://f26-git-team.vercel.app). Sign in with Google. The API is [https://devsync-backend-x9xj.onrender.com](https://devsync-backend-x9xj.onrender.com). `GET /api/health` returns `{"status":"ok","database":"ok"}`. The free API sleeps after about 15 minutes, so the first request can take about 30 seconds.

## MVP

A user can:

- create a project with a description, features, milestones, and deadlines;
- connect a GitHub repository and import commits and pull-request activity;
- connect at least one Discord channel and import relevant messages;
- view a dashboard that combines the project plan with GitHub and Discord activity;
- receive an automatically generated summary of recent progress, upcoming milestones, notable activity, and next steps.

Pipeline: **project specification → external activity → structured project data → automated analysis → project-health dashboard**

## Tech stack

| Layer    | Technology                                                 |
| -------- | ---------------------------------------------------------- |
| Frontend | TypeScript, React, Next.js (App Router), Tailwind CSS      |
| Backend  | Python, FastAPI, SQLAlchemy 2, Alembic                     |
| Database | PostgreSQL 16                                              |
| DevOps   | Docker / Docker Compose, GitHub Actions                    |
| External | GitHub API, Discord API, LLM API                           |

## Repository layout

```
.
├── frontend/              Next.js app (port 3000). See frontend/README.md
│   ├── src/app/           Routes. Each page renders one component
│   ├── src/components/    Screens and shared UI, one folder per component
│   ├── src/lib/           API client, types, onboarding draft, Supabase
│   └── tests/             Vitest tests
├── backend/               FastAPI app (port 8000). See backend/README.md
│   ├── app/               Application code (routes, models, integrations)
│   ├── migrations/        Alembic database migrations
│   └── tests/             pytest suite
├── docs/                  Supabase, GitHub App, and deployment guides
├── docker-compose.yml     Postgres + backend + frontend, for local use
├── render.yaml            Render blueprint for the deployed backend
└── .github/workflows/     CI: lint, type-check, test, and build
```

## Code structure

A page in `frontend/src/app/` does not talk to Postgres. It renders a component. That component calls `frontend/src/lib/api.ts`, which sends the signed-in user's Supabase token to FastAPI. FastAPI checks the token, reads and writes Postgres, and calls GitHub, Discord, or OpenRouter when a route needs them.

### Backend

| Path | Role |
| --- | --- |
| `backend/app/main.py` | Creates the app, CORS, and the `/api` routers. `GET /api/health` and `/api/experiments/*` are public. Every other route requires a Supabase access token. |
| `backend/app/api/routes/` | HTTP handlers, one module per area: projects, milestones, summaries, spec import, GitHub, Discord, health, experiments. |
| `backend/app/models/` | SQLAlchemy tables: projects, members, milestones, deliverables, integrations, activity, summaries, experiment counts. |
| `backend/app/schemas/` | Request and response models. |
| `backend/app/services/` | Builds the summary context and stores the generated summary. |
| `backend/app/integrations/` | GitHub, Discord, and OpenRouter clients. Sync writes activity rows. It does not regenerate the summary. |
| `backend/app/spec_import/` | Reads an uploaded spec and turns it into a project plan. |
| `backend/app/auth.py` | Verifies the Supabase token. |
| `backend/app/access.py` | Checks that the caller is a member of the project. |
| `backend/app/config.py` | Settings loaded from the environment and `backend/.env`. |
| `backend/migrations/` | Alembic revisions. The app does not migrate on startup. |
| `backend/tests/` | pytest. See [backend/README.md](backend/README.md). |

### Frontend

| Path | Role |
| --- | --- |
| `frontend/src/app/` | Routes listed below. A `page.tsx` renders one component. |
| `frontend/src/components/<Name>/` | That screen, plus a CSS module next to it. Shared pieces (`Button`, `Card`, `AppShell`) live here too. |
| `frontend/src/components/DiscordChannelPicker/` | Shared Discord channel list and bot invite. Onboarding and the health page both use it. |
| `frontend/src/lib/api.ts` | Backend calls. |
| `frontend/src/lib/github.ts` | GitHub install, repository choice, and sync. |
| `frontend/src/lib/projectDraft.ts` | The plan being created, kept in the browser until the project exists. |
| `frontend/src/lib/supabase/` | Browser and server Supabase clients used for Google sign-in. |
| `frontend/tests/` | Vitest. See [frontend/README.md](frontend/README.md). |

| Route | Screen |
| --- | --- |
| `/` | Landing page and sign-in experiment |
| `/login` | Google sign-in |
| `/auth/callback` | Supabase returns the signed-in user here |
| `/projects` | Project list |
| `/projects/new` | Project plan |
| `/projects/new/import` | Upload a specification |
| `/projects/new/integrations` | Choose GitHub and one Discord channel |
| `/projects/new/review` | Create the project and connect the selected sources |
| `/health` | Health dashboard for the selected project |
| `/milestones` | Milestones for the selected project |
| `/milestones/[milestoneId]` | One milestone |
| `/integrations/github/callback` | GitHub returns here after the app is installed |

## Documentation

| Document | What it answers |
| --- | --- |
| [README.md](README.md) | How to run, test, deploy, and where the code lives |
| [backend/README.md](backend/README.md) | Backend layout, and the steps to add a pytest |
| [frontend/README.md](frontend/README.md) | Frontend layout, and the steps to add a Vitest test |
| [docs/supabase.md](docs/supabase.md) | Google sign-in, the Supabase Postgres URL, and the Data API lockdown |
| [docs/github-app.md](docs/github-app.md) | Create the dev and production GitHub Apps |
| [docs/deployment.md](docs/deployment.md) | The deployment checklist, including the live smoke tests |
| `backend/.env.example`, `frontend/.env.example` | Every setting, with no secrets |
| http://localhost:8000/docs | Interactive API reference while the backend is running |

## Getting started

### Prerequisites

- Node.js 22 and npm (the version CI uses)
- Python 3.12+
- Docker (for Postgres, or to run the whole stack)

### Option A: run everything with Docker

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000 (interactive docs at http://localhost:8000/docs)
- Postgres: `localhost:5432` (user/password/db: `devsync`)

### Option B: run the servers locally (recommended for development)

Start only the database in Docker:

```bash
docker compose up -d db
```

**Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head          # apply migrations
fastapi dev app/main.py       # http://localhost:8000, auto-reload
```

**Frontend** (in a second terminal)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev                   # http://localhost:3000
```

Check the backend with `GET http://localhost:8000/api/health` (reports whether the API and database are reachable). Then open http://localhost:3000, sign in with Google, and create a project. See [`docs/supabase.md`](docs/supabase.md) for sign-in setup.

## Environment variables

Defaults live in [`backend/app/config.py`](backend/app/config.py); copy `backend/.env.example` and `frontend/.env.example` to get started.

**Backend (`backend/.env`)**

| Variable | Purpose / default |
| --- | --- |
| `DATABASE_URL` | Postgres URL. Default `postgresql+psycopg://devsync:devsync@localhost:5432/devsync` |
| `CORS_ORIGINS` | JSON list of allowed frontend origins. Default `["http://localhost:3000"]` |
| `SUPABASE_URL` | Supabase project URL; used to verify login tokens |
| `SUPABASE_JWT_SECRET` | Optional; only for legacy HS256-signed projects |
| `OPENROUTER_API_KEY` | Required to generate project summaries and import specs |
| `OPENROUTER_MODEL` | OpenRouter model slug with structured-output support |
| `OPENROUTER_BASE_URL` | Default `https://openrouter.ai/api/v1` |
| `OPENROUTER_TIMEOUT_SECONDS` | Default `30` |
| `OPENROUTER_MAX_COMPLETION_TOKENS` | Default `2000` |
| `SUMMARY_MIN_INTERVAL_SECONDS` | Cooldown per project between summaries. Default `60` |
| `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_SLUG` | GitHub App credentials; see [`docs/github-app.md`](docs/github-app.md) |
| `GITHUB_BACKFILL_DAYS`, `GITHUB_SYNC_OVERLAP_HOURS`, `GITHUB_MAX_PAGES` | GitHub sync tuning. Defaults `90`, `72`, `10` |
| `DISCORD_BOT_TOKEN`, `DISCORD_CLIENT_ID` | Discord bot used to list channels and import messages |
| `DISCORD_CHANNEL_ID` | Optional default channel for local debugging |
| `DISCORD_IMPORT_LIMIT` | Recent messages stored per sync. Default `100` |
| `DISCORD_DEBUG_MESSAGES_ENABLED` | Keep `false` outside local debugging |

**Frontend (`frontend/.env.local`)**

| Variable | Purpose / default |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Backend URL. Default `http://localhost:8000` |
| `NEXT_PUBLIC_SUPABASE_URL` | `https://<project-ref>.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase publishable (anon) key |

Never commit real `.env` files. API keys for GitHub, Discord, and the LLM provider go in `backend/.env`, and new variables should also be added to `.env.example`, this table, and `render.yaml` if the deployed backend needs them.

## Database (local Postgres + Supabase)

DevSync uses **Supabase for managed Postgres and for sign-in (Auth)** — all
API logic stays in FastAPI and Alembic owns the schema. Day-to-day you develop against the local
Docker Postgres above; the Supabase project is for shared integration and
deployment. See [`docs/supabase.md`](docs/supabase.md) for connection details,
sign-in setup, project access, and the Data API lockdown.

## Deploying

The deployed app has four pieces. `docker-compose.yml` is only for local development.

- **Frontend** on Vercel, from the `frontend` directory.
- **Backend** on Render, built from `backend/Dockerfile` using [`render.yaml`](render.yaml).
- **Postgres and Auth** on the same Supabase project.
- **Google sign-in** through Supabase Auth.

[`docs/deployment.md`](docs/deployment.md) is the same checklist with the smoke-test commands. The steps below are enough to bring a deployment up.

1. Apply migrations to Supabase once: put the Session pooler URL in `backend/.env` as `DATABASE_URL` (prefix `postgresql+psycopg://`, port 5432) and run `alembic upgrade head` from `backend/` with the virtualenv active. See [`docs/supabase.md`](docs/supabase.md). Point `.env` back at local Postgres before you run tests.
2. In Render, choose **New → Blueprint** and select this repo. When it asks for the `sync: false` variables in `render.yaml`, set `DATABASE_URL`, `SUPABASE_URL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `DISCORD_BOT_TOKEN`, `DISCORD_CLIENT_ID`, and the four `GITHUB_APP_*` values. Set `CORS_ORIGINS` to `["http://localhost:3000"]` until the Vercel URL exists. Leave `SUPABASE_JWT_SECRET` empty unless the project still uses the legacy HS256 secret. Apply the blueprint. `GET https://<render-host>/api/health` should return `{"status":"ok","database":"ok"}`.
3. In Vercel, import this repo, set **Root Directory** to `frontend`, and add `NEXT_PUBLIC_API_URL` (the Render URL, no trailing slash), `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_ANON_KEY` before the first deploy. These are inlined at build time.
4. Set Render's `CORS_ORIGINS` to `["https://<your-vercel-domain>.vercel.app"]`. Render redeploys. Without this, the browser blocks every API call.
5. In Supabase → Authentication → URL Configuration, set **Site URL** to the Vercel URL and add `https://<vercel-domain>/auth/callback` to **Redirect URLs**. Keep `http://localhost:3000/auth/callback`.
6. Create the production GitHub App in [`docs/github-app.md`](docs/github-app.md). Its redirect URI is `https://<vercel-domain>/integrations/github/callback`. Put that app's credentials in the Render `GITHUB_APP_*` variables.
7. In Google Cloud, the OAuth client's redirect URI stays `https://<project-ref>.supabase.co/auth/v1/callback`. Move the consent screen from **Testing** to **In production**, or only listed test users can sign in.

The backend does not run migrations on startup. After a migration is merged, run `alembic upgrade head` against the Supabase `DATABASE_URL` before the new backend code is used.

Render's free instance sleeps after about 15 minutes. The next request can take about 30 seconds.

## Testing

The backend test suite uses pytest and needs the local Docker Postgres running (`docker compose up -d db`). pytest drops and recreates the `public` schema, and it refuses to run against a non-local database. After installing the development dependencies shown above:

```bash
cd backend
source .venv/bin/activate
pytest
```

To run one test file or tests matching a name:

```bash
pytest tests/test_github.py
pytest -k health
```

A few tests are still marked as skipped because the behaviour they describe is not built yet (each skip reason says why). When you build that feature, replace the skeleton with real setup and assertions and remove the skip marker.

The frontend test suite uses Vitest and Testing Library. It does not need Postgres or a running backend. Run it with:

```bash
cd frontend
npm test
```

Use `npm run test:watch` while implementing frontend features. One file:

```bash
npm test -- tests/projects.test.tsx
```

Scenarios for features that are not built yet are marked with `test.todo`. Replace each TODO with rendering, user interactions, and assertions when you build it.

CI (`.github/workflows/ci.yml`) runs on every pull request. The backend job uses Python 3.12 and Postgres 16, then `ruff check`, `ruff format --check`, `alembic upgrade head`, and `pytest`. The frontend job uses Node.js 22, then `npm test`, `npm run lint`, `npx tsc --noEmit`, and `npm run build`.

### Test coverage

Statement coverage was measured on November 19, 2026 across the backend `app/` package and all frontend TypeScript/TSX files under `src/`.

| Codebase | Statement coverage | Test result |
| -------- | -----------------: | ----------- |
| Backend  | **93%** (2,190 of 2,349 statements) | 262 passed, 16 skipped |
| Frontend | **88.66%** | 251 passed, 11 TODO |

The reports were generated with:

```bash
# Backend
cd backend
coverage run --source=app -m pytest
coverage report -m

# Frontend
cd frontend
npx vitest run --coverage --coverage.include='src/**/*.{ts,tsx}'
```

### Add a backend test

Do this from `backend/` with the virtualenv active and the local Docker Postgres running. The same steps are in [backend/README.md](backend/README.md).

1. Confirm `DATABASE_URL` in `backend/.env` uses host `localhost`, `127.0.0.1`, or `db`. pytest drops and recreates the `public` schema on that database. Any other host is refused. Do not point it at Supabase.
2. Add `backend/tests/test_<feature>.py`. pytest only collects files in `backend/tests/` whose names start with `test_`.
3. Name each test function `test_<behavior>`. Use the `client` fixture for a signed-in request, `anon_client` when the request must be rejected, and `db_session` when the test checks stored rows. All three are defined in `backend/tests/conftest.py` and do not need to be imported.
4. Do not call Discord, GitHub, or OpenRouter. Set settings or the HTTP client with `monkeypatch`, as `backend/tests/test_discord_invite.py` does.
5. Run `pytest tests/test_<feature>.py`. For one test, `pytest tests/test_<feature>.py -k <name>`.
6. Run `ruff check tests/test_<feature>.py` and `ruff format tests/test_<feature>.py`. Ruff's line length is 100.

To finish a test that is already skipped, delete the `@pytest.mark.skip(...)` line, write the setup and assertions in that function, and run the file.

### Add a frontend test

Do this from `frontend/` after `npm install`. The same steps are in [frontend/README.md](frontend/README.md).

1. Add `frontend/tests/<feature>.test.tsx`, or `<feature>.test.ts` when the test does not render a component. Vitest loads `frontend/tests/setup.ts` and treats `@/` as `frontend/src`.
2. Import the component from `@/components/...` or `@/lib/...`. Render it with `render` from `@testing-library/react`. Query with `screen.getByRole` or `await screen.findByRole`. Click with `fireEvent` or `@testing-library/user-event`.
3. Do not call the backend. Mock the functions the component imports. For a screen that uses `@/lib/api`, follow the `vi.mock("@/lib/api", ...)` setup in `frontend/tests/integrations.test.tsx`. Call `mockReset()` in `beforeEach` and `cleanup()` in `afterEach`.
4. Run `npm test -- tests/<feature>.test.tsx`.
5. Run `npx eslint tests/<feature>.test.tsx`.

To finish a `test.todo`, delete that line and write a `test("...", () => { ... })` with the same description. Render the component, perform the action, and assert what the user should see.

## Common tasks

| Task                    | Command                                                      |
| ----------------------- | ------------------------------------------------------------ |
| Backend tests           | `cd backend && pytest`                                       |
| Backend lint / format   | `ruff check . && ruff format .`                              |
| New migration           | `alembic revision --autogenerate -m "add projects table"`    |
| Apply migrations        | `alembic upgrade head`                                       |
| Frontend tests          | `cd frontend && npm test`                                    |
| Frontend lint           | `cd frontend && npm run lint`                                |
| Frontend type-check     | `npx tsc --noEmit`                                           |
| Frontend production build | `npm run build`                                            |

To add an API area, create a module in `backend/app/api/routes/` with an `APIRouter` and register it in `app/main.py`. To add a model, subclass `Base` from `app/db.py`, make sure it is imported before Alembic runs, and generate a migration.

## Roadmap

**Done:** project creation and spec import, sign-in and per-project access, GitHub and Discord integrations, LLM project-health summaries with blockers and next steps, milestones and deliverable tracking, deployment (Vercel + Render + Supabase).

**Next:** richer health analysis (per-feature activity, date ranges, supporting evidence), milestone owners and recommended actions, and optionally meeting-transcript processing, a client-facing dashboard, and advanced repository-health metrics.

## Metrics: landing-page button experiment

The landing page's main **"Sign in with Google"** button comes in three colors: **blue**, **green**, **dark grey**. A click counts as a conversion. An **epsilon-greedy multi-armed bandit** picks the color for each new visitor:

- **90%:** the color with the best click rate so far, `(clicks + 1) / (views + 1)`
- **10%:** a random color, so every color keeps getting tested

**Flow:** the page calls `POST /api/experiments/landing-signin-color/assign` (+1 view) and shows that color for the session. On click it calls `POST /api/experiments/landing-signin-color/convert` (+1 click). Results: `GET /api/experiments/landing-signin-color`.

| Part | File |
|---|---|
| Bandit | [`backend/app/experiments/bandit.py`](backend/app/experiments/bandit.py) |
| API endpoints | [`backend/app/api/routes/experiments.py`](backend/app/api/routes/experiments.py) |
| Stored counts | [`backend/app/models/experiment_variant.py`](backend/app/models/experiment_variant.py) |
| Landing button | [`frontend/src/components/SignInExperiment/SignInExperiment.tsx`](frontend/src/components/SignInExperiment/SignInExperiment.tsx) |
| Tests | [`test_bandit.py`](backend/tests/test_bandit.py), [`test_experiments.py`](backend/tests/test_experiments.py), [`sign-in-experiment.test.tsx`](frontend/tests/sign-in-experiment.test.tsx) |

**Limitations:** the endpoints are public (visitors aren't signed in), so counts could be inflated.


## Team

| Name             | Contact                                  |
| ---------------- | ----------------------------------------- |
| Andrew Savoie    | andrew.savoie@yale.edu (primary contact) |
| Miguel Cuevas    | miguel.cuevas@yale.edu                   |
| Eric Wang        | eric.wang.ejw68@yale.edu                 |
| Sid Kancharapu   | sid.kancharapu@yale.edu                  |
| Daniel Lee       | daniel.lee.dyl27@yale.edu                |
| Shaunak Pandey   | shaunak.pandey@yale.edu                  |
| Lena Olszewska   | lena.olszewska@yale.edu                  |
