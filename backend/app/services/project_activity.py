"""Scope stored activity to each project's currently selected connections."""

from collections.abc import Sequence

from sqlalchemy import or_, select
from sqlalchemy.sql.elements import ColumnElement

from app.models.activity import ActivityItem
from app.models.enums import IntegrationProvider, IntegrationState
from app.models.integration import Integration
from app.models.project import Project


def selected_project_activity(project: Project) -> list[ActivityItem]:
    """Keep selected activity available for scoring, including cached rows during an outage."""
    integrations = {item.provider: item for item in project.integrations}
    selected = []
    for item in project.activity_items:
        integration = integrations.get(item.source)
        if integration is None:
            continue
        if item.source == IntegrationProvider.DISCORD:
            channel = integration.config.get("channel_id")
            if not channel or (item.details or {}).get("channel_id") != channel:
                continue
        selected.append(item)
    return selected


def healthy_activity(
    activity: Sequence[ActivityItem], integrations: Sequence[Integration]
) -> list[ActivityItem]:
    """Keep only current sources for the dashboard feed and summary prompt."""
    sources = {item.provider for item in integrations if item.status == IntegrationState.HEALTHY}
    return [item for item in activity if item.source in sources]


def has_healthy_selected_integration() -> ColumnElement[bool]:
    """Equivalent SQL filter for reads that limit rows before loading them."""
    return (
        select(Integration.id)
        .where(
            Integration.project_id == ActivityItem.project_id,
            Integration.provider == ActivityItem.source,
            Integration.status == IntegrationState.HEALTHY,
            or_(
                ActivityItem.source != IntegrationProvider.DISCORD,
                ActivityItem.details["channel_id"].astext
                == Integration.config["channel_id"].astext,
            ),
        )
        .exists()
    )
