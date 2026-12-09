# Specification import

| File | What it contains |
| --- | --- |
| [`__init__.py`](__init__.py) | Marks `spec_import` as a Python package. |
| [`extract_text.py`](extract_text.py) | Reads text from uploaded PDF, DOCX, Markdown, and plain-text files. |
| [`llm_extract.py`](llm_extract.py) | Sends document text to OpenRouter and parses the response into a draft project plan. |
| [`quality.py`](quality.py) | Checks the draft against the source and flags unsupported entries or dates that need review. |
| [`schemas.py`](schemas.py) | Defines the extracted project plan and milestone data. |
