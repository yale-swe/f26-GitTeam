# Shaunak's class walkthrough notes

Personal cheat sheet for the final code walkthrough. Not part of the shipped app.

I own: **backend foundation**, **projects CRUD**, **deliverables refactor**, **Render deployment**, and a couple of hardening fixes.

**Live:** [f26-git-team.vercel.app](https://f26-git-team.vercel.app) · backend at `devsync-backend-x9xj.onrender.com`

**My PRs:** [#6](https://github.com/yale-swe/f26-GitTeam/pull/6) · [#19](https://github.com/yale-swe/f26-GitTeam/pull/19) · [#29](https://github.com/yale-swe/f26-GitTeam/pull/29)

---

## 1 · Backend data model (PR #6)

**File:** [`backend/app/models/project.py`](backend/app/models/project.py)

> Built the SQLAlchemy 2 data model from scratch — Project, Milestone, Deliverable, Activity, Integration, Summary. Everything hangs off `Project` with `cascade="all, delete-orphan"` so deleting a project atomically drops its children. Shipped with the matching Alembic initial migration (`d27040751aae_initial_schema.py`) so a fresh checkout gets a working DB in one command.

```python
class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(String, nullable=False)
    features: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    milestones:     Mapped[list["Milestone"]]    = relationship(cascade="all, delete-orphan")
    deliverables:   Mapped[list["Deliverable"]]  = relationship(cascade="all, delete-orphan")
    integrations:   Mapped[list["Integration"]]  = relationship(cascade="all, delete-orphan")
    activity_items: Mapped[list["ActivityItem"]] = relationship(cascade="all, delete-orphan")
    summaries:      Mapped[list["Summary"]]      = relationship(cascade="all, delete-orphan")
```

**Points to hit**

- SQLAlchemy 2's `Mapped[]` typed columns → schema mismatches caught at edit time.
- Postgres enums (`DeliverableStatus`, `MilestoneStatus`, etc.) — type lives in the DB, not just in Python.
- UUIDs as PKs → safe in URLs, no collision risk.
- Cascade means deleting a project drops everything in one transaction. No orphans.

> **If asked "why not JSON for everything?"** — structured tables give SQL-level invariants (FKs, cascade, uniqueness). JSON blobs don't.

---

## 2 · Deliverables as first-class rows (PR #19)

**File:** [`backend/app/models/deliverable.py`](backend/app/models/deliverable.py)

> Originally deliverables were a bare `TEXT[]` column on `projects`. Couldn't carry a status or belong to a milestone. I promoted them to their own table with a foreign key to milestones and a `DeliverableStatus` enum. This unblocked the milestone progress bar and the feature checklist on the health page — the health score literally counts `completed / total`.

```python
class Deliverable(Base):
    """A concrete piece of work owned by exactly one milestone.

    Deliverables are the unit the health score and the frontend progress bar
    count against (`completed / total`). They used to live on `projects` as a
    bare TEXT[] which couldn't carry status or an ownership link to a
    milestone; this model replaces that.
    """
    __tablename__ = "deliverables"

    id:           Mapped[uuid.UUID]          = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    project_id:   Mapped[uuid.UUID]          = mapped_column(ForeignKey("projects.id",   ondelete="CASCADE"), index=True)
    milestone_id: Mapped[uuid.UUID]          = mapped_column(ForeignKey("milestones.id", ondelete="CASCADE"), index=True)
    title:        Mapped[str]                = mapped_column(String(255), nullable=False)
    status:       Mapped[DeliverableStatus]  = mapped_column(deliverable_status_type, default=DeliverableStatus.PLANNED)

    project:   Mapped["Project"]   = relationship(back_populates="deliverables")
    milestone: Mapped["Milestone"] = relationship(back_populates="deliverables")
```

**Points to hit**

- Read the docstring out loud — it tells the whole story.
- The old `TEXT[]` couldn't carry status, couldn't FK to a milestone, couldn't be indexed per-value.
- `ON DELETE CASCADE` on both FKs → deleting a milestone drops its deliverables atomically.
- The feature checklist (#54) and milestone progress bar both query this table directly.

> **If asked "why not keep the array?"** — Lena needed per-deliverable completion on the health page. Can't FK into an array element. Once she needed that, the array had to go.

---

## 3 · Projects CRUD API (PR #6)

**File:** [`backend/app/api/routes/projects.py`](backend/app/api/routes/projects.py)

> Thin FastAPI routes on top of the model. Creating a project takes nested milestones + deliverables in one payload — SQLAlchemy backfills the FK ids when the object graph is committed. Reads use `selectinload` to avoid N+1 queries. Access control is a reusable `accessible_to(user_id)` clause: row-level authorization in the SQL query, not in Python.

```python
def _get_project_or_404(db: DbSession, project_id: uuid.UUID, user_id: uuid.UUID) -> Project:
    stmt = (
        select(Project)
        .where(Project.id == project_id, accessible_to(user_id))   # authz in the query
        .options(
            selectinload(Project.milestones),
            selectinload(Project.deliverables),
        )
    )
    project = db.scalars(stmt).first()
    if project is None:
        raise project_not_found()
    return project


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(payload: ProjectCreate, db: DbSession, user_id: CurrentUserId) -> Project:
    project = Project(
        name=payload.name,
        summary=payload.summary,
        features=payload.features,
        milestones=[_build_milestone(m) for m in payload.milestones],
    )
    # SQLAlchemy fills milestone_id and project_id on each nested deliverable
    # automatically when the graph is committed.
    ...
```

**Points to hit**

- Authz is in the `WHERE` clause via `accessible_to()`. A stranger's GET returns 404, not 403 — doesn't leak that the project exists.
- `selectinload` → one SQL query per relationship, not N+1 per row.
- Nested milestones + deliverables persist in one commit because of the relationship graph.

---

## 4 · Deployment (PR #29)

**Files:** [`render.yaml`](render.yaml) · [`backend/Dockerfile`](backend/Dockerfile) · [`docs/deployment.md`](docs/deployment.md)

> Chose Vercel (frontend) + Render (backend) + Supabase (DB + Auth). `render.yaml` is Blueprint-as-code — anyone can import the repo and get the same service. Secrets declared `sync: false` so Render prompts for them in the dashboard; nothing committed. Fixed the Dockerfile to honor Render's injected `$PORT`.

```yaml
# render.yaml
services:
  - type: web
    name: devsync-backend
    runtime: docker
    rootDir: backend
    dockerfilePath: ./Dockerfile
    healthCheckPath: /api/health
    autoDeploy: true
    envVars:
      - key: DATABASE_URL         # Supabase Session pooler URI
        sync: false
      - key: CORS_ORIGINS         # JSON list, e.g. ["https://...vercel.app"]
        sync: false
      - key: SUPABASE_URL
        sync: false
      - key: OPENROUTER_API_KEY
        sync: false
      # ...
```

```dockerfile
# backend/Dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
# Render (and most PaaS hosts) inject $PORT; fall back to 8000 for local
# docker-compose. `exec` so SIGTERM reaches uvicorn and shutdown is clean.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

**Points to hit**

- Supabase alone can't host FastAPI or Next.js, so we needed real compute for the backend.
- `sync: false` secrets → Render prompts once, nothing in git.
- `${PORT:-8000}` → uses Render's injected port in prod, falls back to 8000 for local Docker.
- **`exec`** is critical — replaces the shell with uvicorn so SIGTERM reaches it directly. Without it the container takes 30s to shut down because Render has to force-kill it.
- `docs/deployment.md` is a 7-section walkthrough someone can follow start to finish.

> **If asked about CORS:** backend reads `CORS_ORIGINS` as a JSON list. Format is `["https://..."]`, not a bare string.

> **If asked "why Vercel AND Render, why not just Render?"**
> - Vercel is purpose-built for Next.js (zero-config, image optimization, App Router routing).
> - Render's free tier spins down after 15 min of idle → 30s cold start. Fine for the backend, awful for the landing page. Vercel keeps static content hot on the CDN.
> - Vercel auto-deploys a preview URL per PR. Teammates review on the real thing before merging.
> - Separation of concerns — frontend changes don't redeploy the backend.

---

## 5 · Alembic `DATABASE_URL` fix

**File:** [`backend/migrations/env.py`](backend/migrations/env.py)

> Supabase pooler passwords contain `%` characters. The default Alembic `env.py` stores the URL in Python's `ConfigParser`, which treats `%` as the start of an interpolation token — every migration crashed with `InterpolationSyntaxError`. Fix: bypass `config.set_main_option()` and inject the URL directly into the section dict.

```python
# backend/migrations/env.py
# Note: don't use config.set_main_option() for the URL — it stores the value in
# ConfigParser, which does `%` interpolation and breaks on percent-encoded
# passwords (e.g. Supabase pooler URLs). We inject the URL into the section
# dict in each run_migrations_* function instead.

def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = settings.database_url   # verbatim, no interpolation
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
```

**Points to hit**

- Real debugging: every migration crashed and the stack trace pointed at ConfigParser, not SQLAlchemy.
- I left the comment at the top so no one "cleans it up" and re-breaks it.
- Good answer to **"what was the hardest bug?"**

> **If asked "why not URL-encode the `%`?"** — you'd have to encode differently for ConfigParser vs. psycopg, and getting that wrong is subtle. Bypassing ConfigParser is one line and can't go wrong.

---

## 6 · Test safety rail

**File:** [`backend/tests/conftest.py`](backend/tests/conftest.py)

> The test harness does `DROP SCHEMA public CASCADE` on every pytest run. Fast and reliable locally, catastrophic if it ever ran against Supabase. My guard runs at import time and refuses to start unless the DB host is local.

```python
# backend/tests/conftest.py
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}


def _assert_test_database_is_local() -> None:
    if os.environ.get("DEVSYNC_ALLOW_DESTRUCTIVE_TESTS") == "1":
        return
    host = engine.url.host or ""
    if host.lower() in _LOCAL_HOSTS:
        return
    raise RuntimeError(
        "Refusing to run pytest against a non-local database.\n"
        f"  DATABASE_URL host: {host!r}\n"
        f"  Allowed hosts:     {sorted(_LOCAL_HOSTS)}\n"
        "The test harness drops and recreates the `public` schema on every run."
    )


_assert_test_database_is_local()   # runs at import, before any fixture
```

**Points to hit**

- Runs at import — before any fixture or test body — so there's no way to accidentally skip it.
- Escape hatch: `DEVSYNC_ALLOW_DESTRUCTIVE_TESTS=1` for anyone who really knows what they're doing.
- Small change, high leverage: a stray `DATABASE_URL` in someone's shell can never nuke shared data.

---

## 7 · Ongoing operational work (not a PR)

- **Manual prod migrations.** Backend doesn't `alembic upgrade head` on boot (deliberate — a bad migration shouldn't take the API down). When PRs land schema changes, I apply them to Supabase via the Management API's SQL endpoint, wrapped in `BEGIN/COMMIT`. Done it twice when prod drifted.
- **Coordinating with Prof. Timos.** `yale-swe` is an org only he can admin, so I handled the emails for Render GitHub approval, Vercel org approval (he made the repo public), and the GitHub App install.

---

## Suggested walkthrough order (3–4 min)

1. **`backend/app/models/project.py`** — "the foundation everyone builds on"
2. **`backend/app/models/deliverable.py`** — "an example of evolving the model when needs changed" *(read the docstring out loud)*
3. **`render.yaml`** — "deployment as code, no secrets in git"
4. **`backend/Dockerfile`** — "the `$PORT` + `exec` subtlety"

Skip §5/§6 unless asked about hardening or the hardest bug.

**Pre-open all four tabs on GitHub** before starting. Click line numbers to highlight specific lines — the URL updates with `#L24` so the audience knows exactly where to look.
