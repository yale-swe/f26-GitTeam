"""Read the latest evidence-backed project analysis without calling the LLM."""

from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import ValidationError

from app.models.enums import AnalysisStatus, DeliverableStatus, IntegrationState
from app.models.project import Project
from app.schemas.dashboard import AnalysisClaimRead, AnalysisEvidenceRead
from app.schemas.summary import GeneratedProjectSummary, SummaryClaim
from app.services.project_activity import selected_project_activity


@dataclass(frozen=True)
class ProjectAnalysisResult:
    status: AnalysisStatus
    output: GeneratedProjectSummary | None = None


def read_latest_project_analysis(project: Project) -> ProjectAnalysisResult:
    """Return the last validated analysis and whether its source snapshot is current."""

    if not project.summaries:
        return ProjectAnalysisResult(status=AnalysisStatus.UNAVAILABLE)

    summary = project.summaries[0]
    if summary.structured_output is None:
        return ProjectAnalysisResult(status=AnalysisStatus.UNAVAILABLE)

    try:
        # Summaries saved before feature progress existed don't have this field.
        stored = {"featureProgress": [], **summary.structured_output}
        output = GeneratedProjectSummary.model_validate(stored)
    except (TypeError, ValidationError):
        return ProjectAnalysisResult(status=AnalysisStatus.UNAVAILABLE)

    # Check citations first so stale claims cannot point to evidence from a removed source.
    if not _claims_are_grounded(output, project):
        return ProjectAnalysisResult(status=AnalysisStatus.UNAVAILABLE)

    # Stale analysis keeps its valid claims so users can see the last known results.
    generated_at = _as_utc(summary.generated_at)
    if _as_utc(project.updated_at) > generated_at:
        return ProjectAnalysisResult(status=AnalysisStatus.STALE, output=output)

    if any(item.status != IntegrationState.HEALTHY for item in project.integrations):
        return ProjectAnalysisResult(status=AnalysisStatus.STALE, output=output)

    if any(
        item.last_successful_sync_at is not None
        and _as_utc(item.last_successful_sync_at) > generated_at
        for item in project.integrations
    ):
        return ProjectAnalysisResult(status=AnalysisStatus.STALE, output=output)

    return ProjectAnalysisResult(status=AnalysisStatus.CURRENT, output=output)


def resolve_analysis_claims(
    project: Project, claims: list[SummaryClaim]
) -> list[AnalysisClaimRead]:
    """Attach minimized project-owned evidence to already validated claims."""

    evidence = _evidence_index(project)
    return [
        AnalysisClaimRead(
            text=claim.text,
            evidence_ids=claim.evidence_ids,
            evidence=[evidence[evidence_id] for evidence_id in claim.evidence_ids],
        )
        for claim in claims
    ]


def resolve_project_blockers(
    project: Project, generated_claims: list[SummaryClaim]
) -> list[AnalysisClaimRead]:
    """Prefer tracked blocker state when an analysis cites a deliverable."""
    blocked_deliverables = [
        item for item in project.deliverables if item.status == DeliverableStatus.BLOCKED
    ]
    blocked_ids = {f"deliverable:{item.id}" for item in blocked_deliverables}
    completed_ids = {
        f"deliverable:{item.id}"
        for item in project.deliverables
        if item.status == DeliverableStatus.COMPLETED
    }
    tracked_claims = [
        SummaryClaim(
            text=f"{item.title} is marked blocked.", evidence_ids=[f"deliverable:{item.id}"]
        )
        for item in blocked_deliverables
    ]
    remaining_claims = []
    for claim in generated_claims:
        deliverable_ids = {item for item in claim.evidence_ids if item.startswith("deliverable:")}
        # The tracked deliverable already represents this blocker.
        if deliverable_ids & blocked_ids:
            continue
        # Drop the claim once all deliverables it cites are complete.
        if deliverable_ids and deliverable_ids <= completed_ids:
            continue
        remaining_claims.append(claim)
    return resolve_analysis_claims(project, tracked_claims + remaining_claims)


def _claims_are_grounded(output: GeneratedProjectSummary, project: Project) -> bool:
    """Check whether every citation resolves to evidence available for this project."""
    allowed = set(_evidence_index(project))
    cited = {evidence_id for claim in _claims(output) for evidence_id in claim.evidence_ids}
    return cited <= allowed


def _evidence_index(project: Project) -> dict[str, AnalysisEvidenceRead]:
    evidence = {
        f"project:{project.id}": AnalysisEvidenceRead(
            evidence_id=f"project:{project.id}",
            evidence_type="project",
            title=project.name,
        )
    }
    evidence.update(
        {
            f"milestone:{item.id}": AnalysisEvidenceRead(
                evidence_id=f"milestone:{item.id}",
                evidence_type="milestone",
                title=item.title,
                status=item.status.value,
                due_at=item.due_at,
            )
            for item in project.milestones
        }
    )
    evidence.update(
        {
            f"deliverable:{item.id}": AnalysisEvidenceRead(
                evidence_id=f"deliverable:{item.id}",
                evidence_type="deliverable",
                title=item.title,
                status=item.status.value,
            )
            for item in project.deliverables
        }
    )
    evidence.update(
        {
            f"integration:{item.id}": AnalysisEvidenceRead(
                evidence_id=f"integration:{item.id}",
                evidence_type="integration",
                title=f"{item.provider.value.title()} integration",
                status=item.status.value,
                source=item.provider,
            )
            for item in project.integrations
        }
    )
    evidence.update(
        {
            f"activity:{item.id}": AnalysisEvidenceRead(
                evidence_id=f"activity:{item.id}",
                evidence_type="activity",
                title=item.title,
                source=item.source,
                activity_kind=item.kind,
                occurred_at=item.occurred_at,
                url=item.url,
            )
            for item in selected_project_activity(project)
        }
    )
    return evidence


def _claims(output: GeneratedProjectSummary) -> list[SummaryClaim]:
    return [
        *output.recent_progress,
        *output.upcoming_milestones,
        *output.notable_activity,
        *output.blockers,
        *output.feature_progress,
        *output.next_steps,
    ]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
