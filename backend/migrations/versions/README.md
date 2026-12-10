# Alembic revisions

| File | What it changes |
| --- | --- |
| [`.gitkeep`](.gitkeep) | Keeps the directory in Git when it is empty. |
| [`d27040751aae_initial_schema.py`](d27040751aae_initial_schema.py) | Creates the initial project, milestone, integration, activity, and summary tables. |
| [`8c1e6b4a0f22_add_activity_item_details.py`](8c1e6b4a0f22_add_activity_item_details.py) | Adds a JSONB details column to stored activity records. |
| [`a1becad627d3_deliverables_table.py`](a1becad627d3_deliverables_table.py) | Moves deliverables into their own table and links them to milestones. |
| [`b7f3c2d91e45_project_members.py`](b7f3c2d91e45_project_members.py) | Adds the project membership and role table. |
| [`c4d8e1f20a63_lock_down_data_api.py`](c4d8e1f20a63_lock_down_data_api.py) | Restricts direct Supabase Data API access and enables row-level security. |
| [`fc6d790fb76c_experiment_variants.py`](fc6d790fb76c_experiment_variants.py) | Adds storage for each experiment variant’s views and clicks. |
| [`e3a1b7c9d2f4_add_structured_summary_output.py`](e3a1b7c9d2f4_add_structured_summary_output.py) | Adds a JSONB column for validated summary claims and their citations. |
| [`4f89b74c0fbb_add_completed_features_to_projects.py`](4f89b74c0fbb_add_completed_features_to_projects.py) | Adds the completed-features list to projects. |
