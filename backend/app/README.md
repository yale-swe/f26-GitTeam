# Backend application

| Path | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `app` as a Python package. |
| [`main.py`](main.py) | Creates the FastAPI app, configures CORS, and registers API routers. |
| [`access.py`](access.py) | Checks whether a signed-in user belongs to a project. |
| [`auth.py`](auth.py) | Verifies Supabase access tokens and reads the signed-in user’s ID. |
| [`config.py`](config.py) | Loads database, auth, and integration settings from the environment or `.env`. |
| [`db.py`](db.py) | Defines the SQLAlchemy engine, model base, and database session dependency. |
| [`milestone_progress.py`](milestone_progress.py) | Calculates deliverable completion and determines when a milestone is completed or reopened. |
| [`project_health.py`](project_health.py) | Calculates the health score, status, and component breakdown from milestone, blocker, and activity data. |
| [`api/`](api/README.md) | FastAPI route handlers grouped by feature. |
| [`models/`](models/README.md) | SQLAlchemy tables and relationships. |
| [`schemas/`](schemas/README.md) | Pydantic shapes for API requests, responses, and summary generation. |
| [`services/`](services/README.md) | Filters project activity and handles summary context, generation, and saved analysis. |
| [`integrations/`](integrations/README.md) | GitHub, Discord, and OpenRouter clients and project sync logic. |
| [`spec_import/`](spec_import/README.md) | Extracts a structured project draft from an uploaded document. |
| [`experiments/bandit.py`](experiments/bandit.py) | Chooses a landing-page variant using observed click rates and occasional exploration. |
| [`experiments/registry.py`](experiments/registry.py) | Lists the supported experiments and their variants. |
