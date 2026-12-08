"""Deterministic project-health scoring from current project evidence.

The score uses stored milestone progress and deadlines, supported blockers, and
activity recency. Integration availability indicates how current the score is.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from math import floor, fsum
from typing import Protocol

from app.milestone_progress import DeliverableEvidence, calculate_progress
from app.models.enums import (
    HealthStatus,
    IntegrationProvider,
    IntegrationState,
    MilestoneStatus,
)

MILESTONE_WEIGHT = 0.50
BLOCKER_WEIGHT = 0.30
ACTIVITY_WEIGHT = 0.20


class MilestoneEvidence(Protocol):
    due_at: datetime
    status: MilestoneStatus

    @property
    def deliverables(self) -> Sequence[DeliverableEvidence]: ...


class IntegrationEvidence(Protocol):
    provider: IntegrationProvider
    status: IntegrationState
    last_successful_sync_at: datetime | None


class ActivityEvidence(Protocol):
    source: IntegrationProvider
    occurred_at: datetime


@dataclass(frozen=True)
class HealthAssessment:
    score: int | None
    status: HealthStatus
    milestone_score: int | None
    blocker_score: int | None
    activity_score: int | None
    uses_last_synced_activity: bool
    has_overdue_milestone: bool


def calculate_project_health(
    *,
    milestones: Sequence[MilestoneEvidence],
    blockers: Sequence[str] | None,
    activity: Sequence[ActivityEvidence],
    integrations: Sequence[IntegrationEvidence],
    blocker_analysis_available: bool = True,
    now: datetime | None = None,
) -> HealthAssessment:
    """Score the given evidence for a fixed time and report its limitations."""

    now = _as_utc(now or datetime.now(UTC))
    milestone_score = _score_milestones(milestones, now)

    current_sources = {
        IntegrationProvider(item.provider)
        for item in integrations
        if IntegrationState(item.status) == IntegrationState.HEALTHY
    }
    prior_sync_sources = {
        IntegrationProvider(item.provider)
        for item in integrations
        if item.last_successful_sync_at is not None
    } - current_sources
    # Keep a previously synced source in the average during an outage, while
    # requiring at least one healthy source to publish a numeric score.
    activity_score = (
        _score_activity(activity, current_sources | prior_sync_sources, now)
        if current_sources
        else None
    )
    has_overdue_milestone = any(
        MilestoneStatus(item.status) != MilestoneStatus.COMPLETED and _as_utc(item.due_at) < now
        for item in milestones
    )
    # An empty list means the available analysis found zero blockers.
    # None means no blocker evidence is available to score.
    blocker_score = max(0, 100 - 15 * len(blockers)) if blockers is not None else None
    score = None
    if milestone_score is not None and activity_score is not None:
        weighted_evidence = milestone_score * MILESTONE_WEIGHT + activity_score * ACTIVITY_WEIGHT
        # Rescale the milestone and activity weights to fill the score when blocker data is missing.
        baseline = weighted_evidence / (MILESTONE_WEIGHT + ACTIVITY_WEIGHT)
        if blockers is not None and not blocker_analysis_available:
            # A known blocker can only lower the provisional score when the
            # rest of the blocker evidence is unavailable.
            blocker_score = _round_score(max(0, baseline - 15 * len(blockers)))
        if blocker_score is None:
            score = _round_score(baseline)
        else:
            score = _round_score(weighted_evidence + blocker_score * BLOCKER_WEIGHT)

    # An overdue milestone forces Blocked even when the numeric score is unavailable.
    if has_overdue_milestone or (score is not None and score < 50):
        status = HealthStatus.BLOCKED
    elif score is None:
        status = HealthStatus.UNKNOWN
    elif score < 80:
        status = HealthStatus.AT_RISK
    else:
        status = HealthStatus.HEALTHY

    return HealthAssessment(
        score=score,
        status=status,
        milestone_score=milestone_score,
        blocker_score=blocker_score,
        activity_score=activity_score,
        uses_last_synced_activity=score is not None and bool(prior_sync_sources),
        has_overdue_milestone=has_overdue_milestone,
    )


def _score_milestones(milestones: Sequence[MilestoneEvidence], now: datetime) -> int | None:
    if not milestones:
        return None

    # Keep the scoring set fixed when a milestone completes. Deadline penalties
    # already make near-term and overdue work pull the average down.
    return _round_score(
        fsum(_score_one_milestone(item, now) for item in milestones) / len(milestones)
    )


def _score_one_milestone(milestone: MilestoneEvidence, now: datetime) -> float:
    status = MilestoneStatus(milestone.status)
    if status == MilestoneStatus.COMPLETED:
        return 100

    base = {
        MilestoneStatus.PLANNED: 80,
        MilestoneStatus.IN_PROGRESS: 90,
        MilestoneStatus.AT_RISK: 55,
    }[status]
    days = (_as_utc(milestone.due_at) - now).total_seconds() / 86_400
    if days < 0:
        penalty = 50
    elif days <= 3:
        penalty = 20
    elif days <= 7:
        penalty = 10
    elif days <= 14:
        penalty = 5
    else:
        penalty = 0
    completed, total, _ = calculate_progress(milestone.deliverables)
    scheduled_score = max(0, base - penalty)
    progress = completed / total if total else 0
    # Each completed deliverable closes a share of the gap between the scheduled score and 100.
    return scheduled_score + (100 - scheduled_score) * progress


def _score_activity(
    activity: Sequence[ActivityEvidence],
    sources: set[IntegrationProvider],
    now: datetime,
) -> int:
    """Average activity recency with equal weight for each provider."""
    source_scores: list[int] = []
    for source in sources:
        source_activity = [item for item in activity if item.source == source]
        if not source_activity:
            source_scores.append(0)
            continue
        latest = max(_as_utc(item.occurred_at) for item in source_activity)
        age_days = max(0.0, (now - latest).total_seconds() / 86_400)
        if age_days <= 3:
            source_scores.append(100)
        elif age_days <= 7:
            source_scores.append(80)
        elif age_days <= 14:
            source_scores.append(50)
        elif age_days <= 30:
            source_scores.append(25)
        else:
            source_scores.append(0)

    return _round_score(sum(source_scores) / len(source_scores))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _round_score(value: float) -> int:
    """Round non-negative scores conventionally so .5 is visible as progress."""

    return floor(value + 0.5)
