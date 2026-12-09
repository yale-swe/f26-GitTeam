# Backend API

This folder contains DevSync’s FastAPI route handlers. [`app/main.py`](../main.py)
registers their routers under `/api`. Most endpoints require a Supabase access
token, and project-specific handlers also check project membership. The liveness
endpoint and landing-page experiment endpoints are public.

## Files

| File | What it handles |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `api` as a Python package. |
| [`routes/__init__.py`](routes/__init__.py) | Marks `routes` as a Python package. |
| [`routes/projects.py`](routes/projects.py) | Creates, lists, retrieves, and updates projects. It also saves feature completion and serves the project health dashboard at `GET /api/projects/{project_id}/dashboard`. |
| [`routes/milestones.py`](routes/milestones.py) | Reads and updates a single milestone under a project. It also adds and updates deliverables, recalculates the parent milestone’s status, and marks saved analysis stale after plan edits. |
| [`routes/summaries.py`](routes/summaries.py) | Handles `POST /api/projects/{project_id}/summaries`. It checks access and the per-project cooldown, then calls the service that generates and saves the AI summary. |
| [`routes/health.py`](routes/health.py) | Serves the public liveness and database check at `GET /api/health`. Its authenticated `POST /api/health/score` also runs the scorer on evidence supplied in the request and returns the score and status. |
| [`routes/github.py`](routes/github.py) | Handles GitHub App installation links and project-level GitHub connections. Its routes manage repository selection, integration status, sync, and disconnect. |
| [`routes/discord.py`](routes/discord.py) | Provides the bot invite and channel list, attaches a selected channel to a project, and syncs its messages. It also defines a message-reading endpoint for debugging that is disabled by default. |
| [`routes/spec_import.py`](routes/spec_import.py) | Handles `POST /api/spec-import`. It reads an uploaded PDF, DOCX, Markdown, or text file and returns a draft project plan with warnings for review. |
| [`routes/experiments.py`](routes/experiments.py) | Assigns a landing-page button variant, records conversions, and returns experiment results under `/api/experiments`. |