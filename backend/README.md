# Backend

FastAPI application. The root [README](../README.md) covers setup, environment variables, and deployment. This file is the map of `backend/` and the exact way to add a test.

Run commands from this directory with the virtualenv active:

```bash
source .venv/bin/activate
fastapi dev app/main.py    # http://localhost:8000
pytest
ruff check . && ruff format .
alembic upgrade head
```

Interactive API docs: http://localhost:8000/docs

## Layout

| Path | Role |
| --- | --- |
| `app/main.py` | App, CORS, and router registration. `GET /api/health` and `/api/experiments/*` are public. Other routes require a Supabase access token. |
| `app/api/routes/` | HTTP handlers: projects, milestones, summaries, spec import, GitHub, Discord, health, experiments. |
| `app/models/` | SQLAlchemy tables. |
| `app/schemas/` | Request and response models. |
| `app/services/` | Summary context and stored summaries. |
| `app/integrations/` | GitHub, Discord, and OpenRouter. A sync stores activity. It does not regenerate a summary. |
| `app/spec_import/` | Turns an uploaded specification into a project plan. |
| `app/auth.py` | Verifies the Supabase access token. |
| `app/access.py` | Checks project membership. |
| `app/config.py` | Settings from the environment and `.env`. |
| `migrations/` | Alembic revisions. Startup does not apply them. |
| `tests/` | pytest. `tests/conftest.py` creates the database fixtures. |

To add an API area, create a module in `app/api/routes/` with an `APIRouter` and register it in `app/main.py`. To add a table, subclass `Base` from `app/db.py`, import the model before Alembic runs, then `alembic revision --autogenerate -m "describe the change"` and `alembic upgrade head`.

## Add a test

pytest collects `tests/test_*.py` only. It needs the local Docker Postgres from the repo root (`docker compose up -d db`) and a `DATABASE_URL` whose host is `localhost`, `127.0.0.1`, or `db`. On every run it drops and recreates the `public` schema. It refuses any other host, including Supabase.

1. Start Postgres and activate `.venv`, as above. `DATABASE_URL` in `.env` must be the local database from `.env.example`.
2. Create `tests/test_<feature>.py`.
3. Write functions named `test_<behavior>`.
   - `client` makes a signed-in request. Authentication is stubbed. The fixed user is in `tests/conftest.py`.
   - `anon_client` leaves authentication real, so a missing token is rejected.
   - `db_session` is the database session for that test. It rolls back when the test ends.
   These fixtures are applied by pytest. Do not import them.
4. Do not call Discord, GitHub, or OpenRouter. Patch settings or the HTTP client with the `monkeypatch` argument. `tests/test_discord_invite.py` is the pattern for a route that would otherwise call Discord.
5. Run the file, then one test:

   ```bash
   pytest tests/test_<feature>.py
   pytest tests/test_<feature>.py -k <name>
   ```

6. Format and lint the new file. Ruff's line length is 100.

   ```bash
   ruff check tests/test_<feature>.py
   ruff format tests/test_<feature>.py
   ```

A skipped test still has `@pytest.mark.skip(reason="...")`. Remove that decorator, write the setup and assertions, and run the file. The reason string says what the test was waiting for.

CI runs `ruff check`, `ruff format --check`, `alembic upgrade head`, and `pytest` on Python 3.12 against Postgres 16.
