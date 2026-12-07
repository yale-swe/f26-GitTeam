from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user
from app.main import app
from app.models.enums import (
    DeliverableStatus,
    HealthStatus,
    IntegrationProvider,
    IntegrationState,
    MilestoneStatus,
)
from app.project_health import calculate_project_health

client = TestClient(app)


@pytest.fixture(autouse=True)
def _authenticated() -> Iterator[None]:
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test-user"}
    yield
    app.dependency_overrides.pop(get_current_user, None)


NOW = datetime(2026, 10, 14, 12, 0, tzinfo=UTC)


def _milestone(
    status: MilestoneStatus, days_until_due: int, deliverables: tuple[DeliverableStatus, ...] = ()
):
    return SimpleNamespace(
        title="Beta release",
        due_at=NOW + timedelta(days=days_until_due),
        status=status,
        deliverables=[SimpleNamespace(status=item) for item in deliverables],
    )


def _integration(
    provider: IntegrationProvider, status: IntegrationState, *, previously_synced: bool = False
):
    return SimpleNamespace(
        provider=provider,
        status=status,
        last_successful_sync_at=NOW if previously_synced else None,
    )


def _activity(provider: IntegrationProvider, days_ago: int = 1):
    return SimpleNamespace(
        source=provider,
        occurred_at=NOW - timedelta(days=days_ago),
    )


def _assessment(
    *,
    milestones=None,
    blockers=None,
    activity=None,
    integrations=None,
):
    return calculate_project_health(
        milestones=milestones or [],
        blockers=blockers or [],
        activity=activity or [],
        integrations=integrations or [],
        now=NOW,
    )


def _current_integration_evidence():
    return {
        "activity": [
            _activity(IntegrationProvider.GITHUB),
            _activity(IntegrationProvider.DISCORD),
        ],
        "integrations": [
            _integration(IntegrationProvider.GITHUB, IntegrationState.HEALTHY),
            _integration(IntegrationProvider.DISCORD, IntegrationState.HEALTHY),
        ],
    }


def test_health_returns_ok():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] in {"ok", "unavailable"}


def test_partial_deliverable_completion_improves_milestone_score():
    initial = _milestone(
        MilestoneStatus.IN_PROGRESS, 3, (DeliverableStatus.PLANNED, DeliverableStatus.PLANNED)
    )
    progressed = _milestone(
        MilestoneStatus.IN_PROGRESS, 3, (DeliverableStatus.COMPLETED, DeliverableStatus.PLANNED)
    )
    before = _assessment(milestones=[initial], **_current_integration_evidence())
    after = _assessment(milestones=[progressed], **_current_integration_evidence())
    assert before.milestone_score == 70
    assert after.milestone_score == 85
    assert before.score == 85
    assert after.score == 93


def test_finishing_one_milestone_does_not_reshuffle_remaining_milestones():
    first = _milestone(MilestoneStatus.IN_PROGRESS, 30)
    others = [_milestone(MilestoneStatus.IN_PROGRESS, 35), _milestone(MilestoneStatus.AT_RISK, 40)]
    evidence = _current_integration_evidence()
    before = _assessment(milestones=[first, *others], **evidence)
    first.status = MilestoneStatus.COMPLETED
    after = _assessment(milestones=[first, *others], **evidence)
    assert (before.score, after.score) == (89, 91)


def test_equal_deadlines_produce_the_same_score_in_either_order():
    first = _milestone(MilestoneStatus.IN_PROGRESS, 30)
    second = _milestone(MilestoneStatus.AT_RISK, 30)
    evidence = _current_integration_evidence()
    assert _assessment(milestones=[first, second], **evidence) == _assessment(
        milestones=[second, first], **evidence
    )


def test_flags_overdue_milestones_and_unresolved_blockers():
    """Reflect meaningful schedule and blocker risk in project health."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.IN_PROGRESS, -2)],
        blockers=["Deployment is blocked"],
        **_current_integration_evidence(),
    )

    assert result.score is not None
    assert result.status == HealthStatus.BLOCKED


def test_status_is_on_track_when_work_is_on_schedule_without_blockers():
    """Report on track when progress supports the plan and no active risk is present."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        **_current_integration_evidence(),
    )

    assert result.score == 95
    assert result.status == HealthStatus.HEALTHY


def test_in_progress_milestone_scores_higher_than_planned():
    """Do not reward an unstarted milestone over one with active progress."""
    evidence = _current_integration_evidence()
    planned = _assessment(
        milestones=[_milestone(MilestoneStatus.PLANNED, 30)],
        **evidence,
    )
    in_progress = _assessment(
        milestones=[_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        **evidence,
    )

    assert planned.score is not None
    assert in_progress.score is not None
    assert in_progress.score > planned.score


def test_status_needs_attention_when_upcoming_milestone_is_behind_plan():
    """Warn when a near-term milestone lacks enough completed deliverables."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.AT_RISK, 5)],
        **_current_integration_evidence(),
    )

    assert result.score == 73
    assert result.status == HealthStatus.AT_RISK


def test_status_is_blocked_when_work_is_overdue():
    """Escalate health when an overdue item threatens the project plan."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.PLANNED, -1)],
        **_current_integration_evidence(),
    )

    assert result.status == HealthStatus.BLOCKED


def test_overdue_milestone_is_flagged_when_no_numeric_score_is_available():
    result = _assessment(milestones=[_milestone(MilestoneStatus.PLANNED, -1)])

    assert result.score is None
    assert result.status == HealthStatus.BLOCKED
    assert result.has_overdue_milestone


def test_resolving_blocker_recalculates_health_and_status():
    """Improve derived health when the evidence no longer contains an active blocker."""
    evidence = {
        "milestones": [_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        **_current_integration_evidence(),
    }
    blocked = _assessment(blockers=["one", "two", "three", "four"], **evidence)
    resolved = _assessment(blockers=[], **evidence)

    assert blocked.status == HealthStatus.AT_RISK
    assert resolved.status == HealthStatus.HEALTHY
    assert blocked.score is not None
    assert resolved.score is not None
    assert resolved.score > blocked.score


def test_unavailable_blocker_analysis_does_not_receive_a_perfect_blocker_score():
    """Unknown blocker data must differ from a verified analysis with no blockers."""

    evidence = {
        "milestones": [_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        **_current_integration_evidence(),
    }
    unavailable = calculate_project_health(blockers=None, now=NOW, **evidence)
    known_empty = calculate_project_health(blockers=[], now=NOW, **evidence)

    assert unavailable.score == 93
    assert known_empty.score == 95


def test_missing_integration_data_is_reported_as_unknown():
    """Do not mark a project unhealthy only because an integration has no data."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.IN_PROGRESS, 10)],
    )

    assert result.score is None
    assert result.status == HealthStatus.UNKNOWN


def test_no_activity_from_healthy_integration_lowers_health_score():
    """Treat a successful sync with no activity as evidence of low activity."""
    result = _assessment(
        milestones=[_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        integrations=[
            _integration(IntegrationProvider.GITHUB, IntegrationState.HEALTHY),
        ],
    )

    assert result.score == 75
    assert result.status == HealthStatus.AT_RISK


@pytest.mark.parametrize("discord_days_ago", [None, 1])
def test_failed_sync_preserves_the_last_synced_activity_component(discord_days_ago):
    activity = [_activity(IntegrationProvider.GITHUB)]
    if discord_days_ago is not None:
        activity.append(_activity(IntegrationProvider.DISCORD, discord_days_ago))
    github = _integration(IntegrationProvider.GITHUB, IntegrationState.HEALTHY)
    discord = _integration(
        IntegrationProvider.DISCORD, IntegrationState.HEALTHY, previously_synced=True
    )
    evidence = {
        "milestones": [_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        "activity": activity,
        "integrations": [github, discord],
    }
    before = _assessment(**evidence)
    discord.status = IntegrationState.FAILED
    after = _assessment(**evidence)

    assert before.score == after.score == (85 if discord_days_ago is None else 95)
    assert not before.uses_last_synced_activity
    assert after.uses_last_synced_activity


def test_grounded_blockers_affect_health_without_a_discord_integration():
    """Use current validated blockers regardless of which source supports them."""

    evidence = {
        "milestones": [_milestone(MilestoneStatus.IN_PROGRESS, 30)],
        "activity": [_activity(IntegrationProvider.GITHUB)],
        "integrations": [_integration(IntegrationProvider.GITHUB, IntegrationState.HEALTHY)],
    }
    blocked = calculate_project_health(blockers=["one", "two", "three"], now=NOW, **evidence)
    clear = calculate_project_health(blockers=[], now=NOW, **evidence)

    assert blocked.score == 82
    assert clear.score == 95
    assert blocked.score < clear.score


@pytest.mark.skip(reason="Evidence links require structured blocker and summary schemas")
def test_health_summary_is_grounded_in_project_activity():
    """Link important progress, risk, and next-step claims to stored evidence."""
    pass


def test_unchanged_inputs_produce_the_same_health_result():
    """Keep health calculations stable until relevant source data changes."""
    evidence = {
        "milestones": [_milestone(MilestoneStatus.IN_PROGRESS, 10)],
        **_current_integration_evidence(),
    }

    assert _assessment(**evidence) == _assessment(**evidence)


@pytest.mark.skip(reason="Preserving snapshots requires health-score persistence")
def test_failed_refresh_preserves_the_last_valid_health_result():
    """Do not replace usable health data with a failed or invalid analysis."""
    pass


def test_health_score_endpoint_returns_a_bounded_score():
    request_now = datetime.now(UTC)
    response = client.post(
        "/api/health/score",
        json={
            "milestones": [
                {
                    "title": "Beta release",
                    "dueAt": (request_now + timedelta(days=30)).isoformat(),
                    "status": "in_progress",
                }
            ],
            "blockers": [],
            "activity": [
                {
                    "source": "github",
                    "occurredAt": (request_now - timedelta(days=1)).isoformat(),
                }
            ],
            "integrations": [{"provider": "github", "status": "healthy"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert 0 <= response.json()["score"] <= 100
