# Backend tests

| File | What it covers |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `tests` as a Python package. |
| [`conftest.py`](conftest.py) | Sets up the test database, request clients, and authentication fixtures. |
| [`test_auth.py`](test_auth.py) | Access-token validation, public access, and protected routes. |
| [`test_bandit.py`](test_bandit.py) | Landing-page variant selection and click-rate calculations. |
| [`test_config.py`](test_config.py) | Settings validation and defaults. |
| [`test_database_lockdown.py`](test_database_lockdown.py) | Supabase Data API permissions and row-level security after migrations. |
| [`test_discord.py`](test_discord.py) | Connecting a channel, importing its messages, and handling sync failures. |
| [`test_discord_channels.py`](test_discord_channels.py) | Listing readable Discord channels and handling rate limits. |
| [`test_discord_invite.py`](test_discord_invite.py) | Bot invite parameters and channel-access checks. |
| [`test_discord_reader.py`](test_discord_reader.py) | Reading and paginating messages and guarding the debug route. |
| [`test_experiments.py`](test_experiments.py) | Experiment API routes for assigning variants, recording conversions, and reading results. |
| [`test_github.py`](test_github.py) | GitHub connection, repository selection, and sync through the FastAPI routes. |
| [`test_github_client.py`](test_github_client.py) | GitHub App authentication, request formatting, pagination, and provider errors. |
| [`test_github_sync.py`](test_github_sync.py) | Repository selection and activity persistence in the GitHub sync service. |
| [`test_health.py`](test_health.py) | Project health calculation and the health endpoints. |
| [`test_llm_extract.py`](test_llm_extract.py) | Structured project-plan extraction and invalid OpenRouter responses. |
| [`test_milestones.py`](test_milestones.py) | Milestone and deliverable endpoints, progress, and status changes. |
| [`test_openrouter.py`](test_openrouter.py) | Summary prompts, structured output validation, citations, and provider errors. |
| [`test_project_access.py`](test_project_access.py) | Project access for owners, members, and other users. |
| [`test_project_import.py`](test_project_import.py) | Skipped test outlines for the broader project import and review workflow. |
| [`test_projects.py`](test_projects.py) | Project API and dashboard responses, including health, blocker evidence, and stale analysis. |
| [`test_spec_import.py`](test_spec_import.py) | Specification upload, extraction, and API errors. |
| [`test_spec_quality.py`](test_spec_quality.py) | Warnings for imported plan details that need review. |
| [`test_summaries.py`](test_summaries.py) | Summary context, storage, cooldowns, and preserving a previous summary after a failed generation. |
