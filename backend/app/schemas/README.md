# API and summary schemas

These Pydantic models define API payloads and the structured data used for project summaries.

| File | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Re-exports commonly used API schemas. |
| [`activity.py`](activity.py) | Defines the activity fields returned to the frontend. |
| [`base.py`](base.py) | Defines `CamelModel`, which maps Python field names to camelCase JSON and supports ORM input. |
| [`dashboard.py`](dashboard.py) | Defines the combined dashboard response, score breakdown, evidence, feature suggestions, and contributor counts. |
| [`deliverable.py`](deliverable.py) | Defines deliverable create, update, and response payloads. |
| [`experiment.py`](experiment.py) | Defines variant assignment, conversion, and experiment results payloads. |
| [`integration.py`](integration.py) | Defines GitHub and Discord connection, repository selection, status, and sync payloads. |
| [`milestone.py`](milestone.py) | Defines milestone inputs, progress, and detail responses. |
| [`project.py`](project.py) | Defines project creation, edits, reads, and feature completion payloads. |
| [`project_health.py`](project_health.py) | Defines the evidence input and score response for `POST /api/health/score`. |
| [`summary.py`](summary.py) | Defines the LLM input context, generated claims, citation IDs, and summary API response. |
