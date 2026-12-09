# External integrations

| File | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `integrations` as a Python package. |
| [`discord.py`](discord.py) | Builds bot invite URLs and handles Discord API calls for channel access, channel listings, and message history. |
| [`discord_sync.py`](discord_sync.py) | Connects a project to a selected channel, saves its messages as project activity, and records sync status. |
| [`github.py`](github.py) | Handles GitHub App authentication and GitHub API calls for repositories, commits, and pull requests. |
| [`github_sync.py`](github_sync.py) | Manages a project’s repository selection and stores synced commits and pull requests as project activity. |
| [`openrouter.py`](openrouter.py) | Builds the summary prompt and JSON schema request, calls OpenRouter, and validates the response and its evidence IDs. |
