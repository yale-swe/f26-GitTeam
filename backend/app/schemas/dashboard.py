from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.enums import AnalysisStatus, HealthStatus, IntegrationProvider
from app.schemas.activity import ActivityItemRead
from app.schemas.base import CamelModel
from app.schemas.integration import IntegrationStatusRead
from app.schemas.milestone import MilestoneRead
from app.schemas.project import ProjectRead
from app.schemas.summary import SummaryRead


class AnalysisEvidenceRead(CamelModel):
    """Minimized stored evidence supporting one generated dashboard claim."""

    evidence_id: str
    evidence_type: Literal["project", "milestone", "deliverable", "integration", "activity"]
    title: str
    status: str | None = None
    source: IntegrationProvider | None = None
    activity_kind: str | None = None
    occurred_at: datetime | None = None
    due_at: datetime | None = None
    url: str | None = None


# Include the original citations and their resolved records so the UI can show each source.
class AnalysisClaimRead(CamelModel):
    text: str
    evidence_ids: list[str]
    evidence: list[AnalysisEvidenceRead]


class FeatureSuggestionRead(AnalysisClaimRead):
    feature: str
    status: Literal["in_progress", "likely_done"]


class ContributorActivityRead(CamelModel):
    """How much one GitHub user committed and opened or updated PRs in the last 7 days."""

    login: str
    commits: int
    pull_requests: int


# Keep the component scores and freshness flags together so the UI can explain the result.
class HealthBreakdown(CamelModel):
    milestone_score: int | None = Field(ge=0, le=100)
    blocker_score: int | None = Field(ge=0, le=100)
    activity_score: int | None = Field(ge=0, le=100)
    uses_last_synced_activity: bool
    has_overdue_milestone: bool


class DashboardResponse(CamelModel):
    """Combined project-health data returned to the dashboard frontend."""

    project: ProjectRead
    health_score: int | None = Field(default=None, ge=0, le=100)
    overall_health: HealthStatus
    health_breakdown: HealthBreakdown
    integrations: list[IntegrationStatusRead]
    upcoming_deadlines: list[MilestoneRead]
    recent_activity: list[ActivityItemRead]
    blockers: list[str]
    next_steps: list[str]
    feature_suggestions: list[FeatureSuggestionRead]
    contributors: list[ContributorActivityRead]
    blocker_details: list[AnalysisClaimRead]
    next_step_details: list[AnalysisClaimRead]
    analysis_status: AnalysisStatus
    latest_summary: SummaryRead | None = None
