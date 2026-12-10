# Project and summary services

| File | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `services` as a Python package. |
| [`project_activity.py`](project_activity.py) | Filters stored events to the project’s selected integrations and identifies activity from healthy sources. |
| [`project_analysis.py`](project_analysis.py) | Validates saved summary citations, determines freshness, resolves evidence for dashboard claims, and combines tracked and generated blockers. |
| [`summary_context.py`](summary_context.py) | Builds the LLM input from the project plan, integration status, recent activity, and preliminary health score. |
| [`summary_generation.py`](summary_generation.py) | Calls the summary generator and saves the validated report as display text and structured JSON. |
