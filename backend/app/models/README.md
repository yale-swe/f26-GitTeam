# Database models

These SQLAlchemy models define the tables and relationships stored in PostgreSQL.

| File | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Imports the models so their tables are registered for Alembic and tests. |
| [`activity.py`](activity.py) | Stores normalized GitHub and Discord events with their source, timestamp, and details. |
| [`deliverable.py`](deliverable.py) | Stores work items and their status under a milestone. |
| [`enums.py`](enums.py) | Defines shared statuses, integration providers, and project roles. |
| [`experiment_variant.py`](experiment_variant.py) | Stores views and clicks for each experiment variant. |
| [`integration.py`](integration.py) | Stores a project’s selected integration, sync status, and last successful sync time. |
| [`milestone.py`](milestone.py) | Stores each milestone’s title, due date, status, and deliverable relationship. |
| [`project.py`](project.py) | Stores the project plan and links it to members, milestones, activity, integrations, and summaries. |
| [`project_member.py`](project_member.py) | Links users to projects and records their roles. |
| [`summary.py`](summary.py) | Stores generated summaries as display text and structured JSON with a generation timestamp. |
