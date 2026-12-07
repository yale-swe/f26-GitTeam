from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.activity import ActivityItem
from app.models.enums import IntegrationProvider, IntegrationState
from app.models.integration import Integration
from app.models.project import Project
from app.models.summary import Summary
from app.services.summary_context import build_summary_context


def _future(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def _plan(**overrides) -> dict:
    base = {
        "name": "Campus Cart",
        "summary": "Marketplace for students to trade used textbooks.",
        "features": ["Listings and discovery", "Verified accounts"],
        "milestones": [
            {
                "title": "Plan approved",
                "dueAt": _future(5),
                "deliverables": [
                    {"title": "Campus email verification"},
                    {"title": "Listing image upload", "status": "in_progress"},
                ],
            },
            {
                "title": "Core marketplace",
                "dueAt": _future(30),
                "status": "in_progress",
                "deliverables": [{"title": "Reservation flow", "status": "completed"}],
            },
        ],
    }
    base.update(overrides)
    return base


def _structured_analysis(project_id: UUID, *, evidence_id: str | None = None) -> dict:
    evidence_id = evidence_id or f"project:{project_id}"
    return {
        "recentProgress": [],
        "upcomingMilestones": [],
        "notableActivity": [],
        "blockers": [
            {
                "text": "The deployment credentials are unavailable.",
                "evidenceIds": [evidence_id],
            }
        ],
        "nextSteps": [
            {
                "text": "Ask the deployment owner for the credentials.",
                "evidenceIds": [evidence_id],
            }
        ],
        "featureProgress": [],
        "limitations": [],
    }


def test_creates_project_with_features_milestones_and_deadlines(client: TestClient) -> None:
    """UC1-AC1: a valid project plan is persisted and returned."""
    res = client.post("/api/projects", json=_plan())
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "Campus Cart"
    assert body["features"] == ["Listings and discovery", "Verified accounts"]
    assert len(body["milestones"]) == 2
    assert {m["title"] for m in body["milestones"]} == {"Plan approved", "Core marketplace"}
    assert body["milestones"][0]["status"] in {"planned", "in_progress", "completed", "at_risk"}

    milestone_ids_by_title = {m["title"]: m["id"] for m in body["milestones"]}
    deliverables = body["deliverables"]
    assert {d["title"] for d in deliverables} == {
        "Campus email verification",
        "Listing image upload",
        "Reservation flow",
    }
    for d in deliverables:
        assert d["status"] in {"planned", "in_progress", "completed", "blocked"}
        assert d["milestoneId"] in milestone_ids_by_title.values()
    reservation = next(d for d in deliverables if d["title"] == "Reservation flow")
    assert reservation["status"] == "completed"
    assert reservation["milestoneId"] == milestone_ids_by_title["Core marketplace"]
    assert "id" in body


@pytest.mark.parametrize(
    "override",
    [
        {"name": ""},
        {"summary": ""},
        {"features": []},
        {"milestones": []},
        {"milestones": [{"title": "", "dueAt": _future(1)}]},
        {"milestones": [{"title": "Plan approved", "dueAt": _future(800)}]},
        {
            "milestones": [
                {
                    "title": "Plan approved",
                    "dueAt": _future(5),
                    "deliverables": [{"title": ""}],
                }
            ]
        },
    ],
)
def test_rejects_project_with_missing_or_invalid_required_fields(
    client: TestClient, override: dict
) -> None:
    """UC1-AC3: validation failures must not persist a partial project."""
    res = client.post("/api/projects", json=_plan(**override))
    assert res.status_code == 422
    assert "detail" in res.json()

    listing = client.get("/api/projects").json()
    assert listing == []


def test_accepts_a_milestone_just_under_two_years_out(client: TestClient) -> None:
    res = client.post(
        "/api/projects",
        json=_plan(milestones=[{"title": "Final release", "dueAt": _future(729)}]),
    )
    assert res.status_code == 201


def test_deliverables_link_to_their_milestone_and_default_to_planned(
    client: TestClient,
) -> None:
    """Each deliverable carries the id of the milestone it belongs to and
    defaults to `planned` so the progress bar can start counting from zero."""

    payload = {
        "name": "DevSync",
        "summary": "Project-health layer.",
        "features": ["Dashboard"],
        "milestones": [
            {
                "title": "M1",
                "dueAt": _future(5),
                "deliverables": [{"title": "D1"}, {"title": "D2"}],
            },
            {
                "title": "M2",
                "dueAt": _future(20),
                "deliverables": [{"title": "D3", "status": "completed"}],
            },
        ],
    }
    body = client.post("/api/projects", json=payload).json()

    milestone_ids = {m["title"]: m["id"] for m in body["milestones"]}
    by_title = {d["title"]: d for d in body["deliverables"]}
    assert by_title["D1"]["milestoneId"] == milestone_ids["M1"]
    assert by_title["D1"]["status"] == "planned"
    assert by_title["D2"]["milestoneId"] == milestone_ids["M1"]
    assert by_title["D3"]["milestoneId"] == milestone_ids["M2"]
    assert by_title["D3"]["status"] == "completed"


def test_patching_milestones_replaces_their_deliverables(client: TestClient) -> None:
    """Replacing the milestone list through PATCH also replaces its deliverables
    (delete-orphan cascade), so stale deliverables aren't left behind."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = created["id"]

    patch = client.patch(
        f"/api/projects/{project_id}",
        json={
            "milestones": [
                {
                    "title": "Only milestone",
                    "dueAt": _future(10),
                    "deliverables": [{"title": "Only deliverable"}],
                }
            ]
        },
    )
    assert patch.status_code == 200
    updated = patch.json()
    assert [m["title"] for m in updated["milestones"]] == ["Only milestone"]
    assert [d["title"] for d in updated["deliverables"]] == ["Only deliverable"]
    assert updated["deliverables"][0]["milestoneId"] == updated["milestones"][0]["id"]


def test_retrieves_and_updates_an_existing_project(client: TestClient) -> None:
    """UC1-AC2: PATCH persists only the requested changes."""
    created = client.post("/api/projects", json=_plan()).json()
    project_id = created["id"]

    patch = client.patch(
        f"/api/projects/{project_id}",
        json={"summary": "Updated summary", "features": ["Listings", "Reservations"]},
    )
    assert patch.status_code == 200
    updated = patch.json()
    assert updated["summary"] == "Updated summary"
    assert updated["features"] == ["Listings", "Reservations"]
    assert updated["name"] == created["name"]
    assert len(updated["milestones"]) == len(created["milestones"])

    fetched = client.get(f"/api/projects/{project_id}").json()
    assert fetched == updated


def test_update_rejects_unknown_project(client: TestClient) -> None:
    """UC1-AC4: editing a non-existent project returns 404 and leaves data untouched."""
    created = client.post("/api/projects", json=_plan()).json()
    unknown_id = "00000000-0000-0000-0000-000000000000"

    res = client.patch(f"/api/projects/{unknown_id}", json={"summary": "nope"})
    assert res.status_code == 404

    fetched = client.get(f"/api/projects/{created['id']}").json()
    assert fetched["summary"] == created["summary"]


def test_project_changes_do_not_affect_another_project(client: TestClient) -> None:
    """Updates stay scoped to the project being edited."""
    first = client.post("/api/projects", json=_plan(name="First")).json()
    second = client.post("/api/projects", json=_plan(name="Second")).json()

    client.patch(f"/api/projects/{first['id']}", json={"summary": "First only"})

    reloaded_second = client.get(f"/api/projects/{second['id']}").json()
    assert reloaded_second["summary"] == second["summary"]
    assert reloaded_second["name"] == "Second"


def test_dashboard_returns_stored_project_evidence_and_calculated_health(
    client: TestClient, db_session: Session
) -> None:
    """UC4-AC1/2: return one dashboard response derived from stored project data."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    occurred_at = datetime.now(UTC) - timedelta(hours=1)
    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.GITHUB,
                status=IntegrationState.HEALTHY,
                config={"repositoryOwner": "team", "repositoryName": "devsync"},
                last_successful_sync_at=occurred_at,
            ),
            ActivityItem(
                project_id=project_id,
                source=IntegrationProvider.GITHUB,
                source_id="commit-1",
                kind="commit",
                occurred_at=occurred_at,
                title="Implement dashboard endpoint",
            ),
            Summary(
                project_id=project_id,
                text="The project is progressing against its current milestones.",
            ),
        ]
    )
    db_session.commit()

    response = client.get(f"/api/projects/{project_id}/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["project"]["id"] == str(project_id)
    assert body["healthScore"] is not None
    assert 0 <= body["healthScore"] <= 100
    assert body["overallHealth"] in {"healthy", "at_risk", "blocked"}
    assert body["integrations"] == [
        {
            "provider": "github",
            "status": "healthy",
            "lastSuccessfulSyncAt": occurred_at.isoformat().replace("+00:00", "Z"),
        }
    ]
    assert [item["title"] for item in body["recentActivity"]] == ["Implement dashboard endpoint"]
    assert [item["title"] for item in body["upcomingDeadlines"]] == [
        "Plan approved",
        "Core marketplace",
    ]
    assert body["blockers"] == []
    assert body["nextSteps"] == []
    assert body["analysisStatus"] == "unavailable"
    assert body["latestSummary"]["text"].startswith("The project is progressing")


def test_dashboard_returns_current_structured_blockers_and_next_steps(
    client: TestClient, db_session: Session
) -> None:
    """UC4-AC1/2/4: expose grounded analysis without another provider request."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    now = datetime.now(UTC)
    project = db_session.get(Project, project_id)
    assert project is not None
    project.updated_at = now - timedelta(hours=2)
    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.DISCORD,
                status=IntegrationState.HEALTHY,
                config={"channel_id": "project-health"},
                last_successful_sync_at=now - timedelta(hours=2),
            ),
            Summary(
                project_id=project_id,
                text="Stored structured analysis",
                structured_output=_structured_analysis(project_id),
                generated_at=now - timedelta(hours=1),
            ),
        ]
    )
    db_session.commit()

    response = client.get(f"/api/projects/{project_id}/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["analysisStatus"] == "current"
    assert body["blockers"] == ["The deployment credentials are unavailable."]
    assert body["nextSteps"] == ["Ask the deployment owner for the credentials."]
    assert body["blockerDetails"] == [
        {
            "text": "The deployment credentials are unavailable.",
            "evidenceIds": [f"project:{project_id}"],
            "evidence": [
                {
                    "evidenceId": f"project:{project_id}",
                    "evidenceType": "project",
                    "title": "Campus Cart",
                    "status": None,
                    "source": None,
                    "activityKind": None,
                    "occurredAt": None,
                    "dueAt": None,
                    "url": None,
                }
            ],
        }
    ]
    assert body["nextStepDetails"] == [
        {
            "text": "Ask the deployment owner for the credentials.",
            "evidenceIds": [f"project:{project_id}"],
            "evidence": [
                {
                    "evidenceId": f"project:{project_id}",
                    "evidenceType": "project",
                    "title": "Campus Cart",
                    "status": None,
                    "source": None,
                    "activityKind": None,
                    "occurredAt": None,
                    "dueAt": None,
                    "url": None,
                }
            ],
        }
    ]
    assert body["latestSummary"]["text"] == "Stored structured analysis"


def test_dashboard_resolves_activity_evidence_without_private_details(
    client: TestClient, db_session: Session
) -> None:
    """UC4-AC4: return useful source evidence without leaking stored private metadata."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    now = datetime.now(UTC)
    project = db_session.get(Project, project_id)
    assert project is not None
    project.updated_at = now - timedelta(hours=2)
    activity = ActivityItem(
        project_id=project_id,
        source=IntegrationProvider.DISCORD,
        source_id="message-123",
        kind="message",
        occurred_at=now - timedelta(hours=2),
        title="Deployment is blocked while credentials are missing",
        url="https://discord.com/channels/guild/channel/message-123",
        details={
            "channel_id": "private-channel",
            "author_name": "Private teammate",
            "private_payload": "do-not-return",
        },
    )
    db_session.add(activity)
    db_session.flush()
    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.DISCORD,
                status=IntegrationState.HEALTHY,
                config={"channel_id": "private-channel", "access_token": "do-not-return"},
                last_successful_sync_at=now - timedelta(hours=2),
            ),
            Summary(
                project_id=project_id,
                text="Stored activity-backed analysis",
                structured_output=_structured_analysis(
                    project_id, evidence_id=f"activity:{activity.id}"
                ),
                generated_at=now - timedelta(hours=1),
            ),
        ]
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert body["analysisStatus"] == "current"
    assert body["blockerDetails"][0]["evidence"] == [
        {
            "evidenceId": f"activity:{activity.id}",
            "evidenceType": "activity",
            "title": "Deployment is blocked while credentials are missing",
            "status": None,
            "source": "discord",
            "activityKind": "message",
            "occurredAt": (now - timedelta(hours=2)).isoformat().replace("+00:00", "Z"),
            "dueAt": None,
            "url": "https://discord.com/channels/guild/channel/message-123",
        }
    ]
    serialized = str(body)
    assert "Private teammate" not in serialized
    assert "private_payload" not in serialized
    assert "private-channel" not in serialized
    assert "access_token" not in serialized
    assert "do-not-return" not in serialized


def test_dashboard_rejects_analysis_evidence_from_another_project(
    client: TestClient, db_session: Session
) -> None:
    """Evidence remains isolated even when the same user can access both projects."""

    created = client.post("/api/projects", json=_plan(name="Current project")).json()
    other = client.post("/api/projects", json=_plan(name="Other project")).json()
    project_id = UUID(created["id"])
    other_project_id = UUID(other["id"])
    now = datetime.now(UTC)
    project = db_session.get(Project, project_id)
    assert project is not None
    project.updated_at = now - timedelta(hours=2)
    other_activity = ActivityItem(
        project_id=other_project_id,
        source=IntegrationProvider.DISCORD,
        source_id="other-message",
        kind="message",
        occurred_at=now - timedelta(hours=2),
        title="Another project's private blocker",
    )
    db_session.add(other_activity)
    db_session.flush()
    db_session.add(
        Summary(
            project_id=project_id,
            text="Cross-project analysis must be rejected",
            structured_output=_structured_analysis(
                project_id, evidence_id=f"activity:{other_activity.id}"
            ),
            generated_at=now - timedelta(hours=1),
        )
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert body["analysisStatus"] == "unavailable"
    assert body["blockerDetails"] == []
    assert body["nextStepDetails"] == []
    assert "Another project's private blocker" not in str(body)


def test_dashboard_marks_analysis_stale_after_a_newer_sync(
    client: TestClient, db_session: Session
) -> None:
    """A sync marks analysis stale without dropping its last-known blocker penalty."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    now = datetime.now(UTC)
    project = db_session.get(Project, project_id)
    assert project is not None
    project.updated_at = now - timedelta(hours=2)
    integration = Integration(
        project_id=project_id,
        provider=IntegrationProvider.DISCORD,
        status=IntegrationState.HEALTHY,
        config={"channel_id": "project-health"},
        last_successful_sync_at=now - timedelta(hours=2),
    )
    db_session.add_all(
        [
            integration,
            Summary(
                project_id=project_id,
                text="Analysis generated before the latest sync",
                structured_output=_structured_analysis(project_id),
                generated_at=now - timedelta(hours=1),
            ),
        ]
    )
    db_session.commit()

    before = client.get(f"/api/projects/{project_id}/dashboard").json()
    assert before["analysisStatus"] == "current"

    integration.last_successful_sync_at = now - timedelta(minutes=5)
    db_session.commit()
    after = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert after["analysisStatus"] == "stale"
    assert (
        after["blockers"] == before["blockers"] == ["The deployment credentials are unavailable."]
    )
    assert (
        after["nextSteps"]
        == before["nextSteps"]
        == ["Ask the deployment owner for the credentials."]
    )
    assert after["blockerDetails"] == before["blockerDetails"]
    assert after["nextStepDetails"] == before["nextStepDetails"]
    assert after["latestSummary"]["text"] == "Analysis generated before the latest sync"
    assert after["healthScore"] == before["healthScore"]


def test_dashboard_uses_only_the_selected_discord_channel(
    client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    now = datetime.now(UTC)
    old_message = ActivityItem(
        project_id=project_id,
        source=IntegrationProvider.DISCORD,
        source_id="old-message",
        kind="message",
        occurred_at=now - timedelta(days=1),
        title="Old channel message",
        details={"channel_id": "old-channel"},
    )
    new_message = ActivityItem(
        project_id=project_id,
        source=IntegrationProvider.DISCORD,
        source_id="new-message",
        kind="message",
        occurred_at=now - timedelta(days=10),
        title="New channel message",
        details={"channel_id": "new-channel"},
    )
    db_session.add_all(
        [
            old_message,
            new_message,
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.DISCORD,
                status=IntegrationState.HEALTHY,
                config={"channel_id": "new-channel"},
                last_successful_sync_at=now,
            ),
        ]
    )
    db_session.flush()
    db_session.add(
        Summary(
            project_id=project_id,
            text="Analysis from the old channel",
            structured_output=_structured_analysis(
                project_id, evidence_id=f"activity:{old_message.id}"
            ),
            generated_at=now - timedelta(hours=1),
        )
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()
    detail = client.get(
        f"/api/projects/{project_id}/milestones/{created['milestones'][0]['id']}"
    ).json()
    context = build_summary_context(db_session, project_id)

    assert [item["title"] for item in body["recentActivity"]] == ["New channel message"]
    assert [item["title"] for item in detail["recentActivity"]] == ["New channel message"]
    assert [item.title for item in context.activity] == ["New channel message"]
    assert body["healthBreakdown"]["activityScore"] == 50
    assert body["analysisStatus"] == "unavailable"
    assert body["blockerDetails"] == []


def test_tracked_blockers_affect_health_and_clear_on_completion(
    client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    deliverable = next(
        item for item in created["deliverables"] if item["title"] == "Campus email verification"
    )
    dashboard_url = f"/api/projects/{project_id}/dashboard"
    deliverable_url = f"/api/projects/{project_id}/deliverables/{deliverable['id']}"
    now = datetime.now(UTC)
    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.GITHUB,
                status=IntegrationState.HEALTHY,
                last_successful_sync_at=now,
            ),
            ActivityItem(
                project_id=project_id,
                source=IntegrationProvider.GITHUB,
                source_id="commit-1",
                kind="commit",
                occurred_at=now - timedelta(days=1),
                title="Update login flow",
            ),
        ]
    )
    db_session.commit()
    initial = client.get(dashboard_url).json()

    assert client.patch(deliverable_url, json={"status": "blocked"}).status_code == 200
    tracked = client.get(dashboard_url).json()
    assert tracked["analysisStatus"] == "unavailable"
    assert tracked["healthScore"] < initial["healthScore"]
    evidence_id = f"deliverable:{deliverable['id']}"
    assert tracked["blockerDetails"][0]["evidenceIds"] == [evidence_id]

    db_session.add(
        Summary(
            project_id=project_id,
            text="Analysis with the already tracked blocker",
            structured_output=_structured_analysis(project_id, evidence_id=evidence_id),
            generated_at=datetime.now(UTC),
        )
    )
    db_session.commit()
    with_analysis = client.get(dashboard_url).json()
    assert with_analysis["analysisStatus"] == "current"
    assert len(with_analysis["blockerDetails"]) == 1
    assert with_analysis["healthBreakdown"]["blockerScore"] == 85

    assert client.patch(deliverable_url, json={"status": "completed"}).status_code == 200
    resolved = client.get(dashboard_url).json()
    assert resolved["analysisStatus"] == "stale"
    assert resolved["blockerDetails"] == []
    assert resolved["healthScore"] > with_analysis["healthScore"]


@pytest.mark.parametrize("action", ["edit_milestone", "add_deliverable"])
def test_milestone_detail_edits_mark_saved_analysis_stale(
    action: str, client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    milestone_url = f"/api/projects/{project_id}/milestones/{created['milestones'][0]['id']}"
    dashboard_url = f"/api/projects/{project_id}/dashboard"
    db_session.add(
        Summary(
            project_id=project_id,
            text="Analysis before editing milestones",
            structured_output=_structured_analysis(project_id),
            generated_at=datetime.now(UTC),
        )
    )
    db_session.commit()
    assert client.get(dashboard_url).json()["analysisStatus"] == "current"

    if action == "edit_milestone":
        assert client.patch(milestone_url, json={"dueAt": _future(10)}).status_code == 200
    else:
        response = client.post(f"{milestone_url}/deliverables", json={"title": "Check deployment"})
        assert response.status_code == 201
    assert client.get(dashboard_url).json()["analysisStatus"] == "stale"


@pytest.mark.parametrize(
    "update",
    [
        {"summary": "Updated project description"},
        {"features": ["Listings", "Reservations", "Moderation"]},
        {
            "milestones": [
                {
                    "title": "Revised launch",
                    "dueAt": _future(45),
                    "status": "in_progress",
                    "deliverables": [
                        {
                            "title": "Resolve deployment blocker",
                            "status": "completed",
                        }
                    ],
                }
            ]
        },
    ],
)
def test_dashboard_marks_analysis_stale_after_project_plan_changes(
    client: TestClient,
    db_session: Session,
    update: dict,
) -> None:
    """Project details, deadlines, and completion changes invalidate old analysis."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    project = db_session.get(Project, project_id)
    assert project is not None
    now = datetime.now(UTC)
    project.updated_at = now - timedelta(hours=2)
    db_session.add(
        Summary(
            project_id=project_id,
            text="Analysis generated from the previous project plan",
            structured_output=_structured_analysis(project_id),
            generated_at=now - timedelta(hours=1),
        )
    )
    db_session.commit()

    before = client.get(f"/api/projects/{project_id}/dashboard").json()
    assert before["analysisStatus"] == "current"

    response = client.patch(f"/api/projects/{project_id}", json=update)
    assert response.status_code == 200
    after = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert after["analysisStatus"] == "stale"
    assert after["blockers"] == ["The deployment credentials are unavailable."]
    assert after["blockerDetails"]
    assert after["nextSteps"] == ["Ask the deployment owner for the credentials."]
    assert after["nextStepDetails"]
    assert after["latestSummary"]["text"] == "Analysis generated from the previous project plan"


@pytest.mark.parametrize(
    "structured_output",
    [
        {"blockers": []},
        _structured_analysis(
            UUID("00000000-0000-0000-0000-000000000001"),
            evidence_id="activity:not-in-this-project",
        ),
    ],
)
def test_dashboard_treats_invalid_structured_analysis_as_unavailable(
    client: TestClient,
    db_session: Session,
    structured_output: dict,
) -> None:
    """Malformed or ungrounded stored output must not reach the dashboard."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    db_session.add(
        Summary(
            project_id=project_id,
            text="Invalid structured analysis",
            structured_output=structured_output,
        )
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert body["analysisStatus"] == "unavailable"
    assert body["blockers"] == []
    assert body["nextSteps"] == []
    assert body["blockerDetails"] == []
    assert body["nextStepDetails"] == []
    assert body["latestSummary"] is None


def test_dashboard_does_not_present_stale_integration_data_as_current(
    client: TestClient, db_session: Session
) -> None:
    """UC4-AC5: expose stale status without presenting its activity or summary as current."""

    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.GITHUB,
                status=IntegrationState.STALE,
                config={"repositoryOwner": "team", "repositoryName": "devsync"},
            ),
            ActivityItem(
                project_id=project_id,
                source=IntegrationProvider.GITHUB,
                source_id="old-commit",
                kind="commit",
                occurred_at=datetime.now(UTC) - timedelta(days=10),
                title="Outdated activity",
            ),
            Summary(project_id=project_id, text="This summary depends on stale activity."),
        ]
    )
    db_session.commit()

    response = client.get(f"/api/projects/{project_id}/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["integrations"][0]["status"] == "stale"
    assert body["recentActivity"] == []
    assert body["latestSummary"] is None
    assert body["analysisStatus"] == "unavailable"
    assert body["healthScore"] is None
    assert body["overallHealth"] == "unknown"


def test_dashboard_returns_not_found_for_unknown_project(client: TestClient) -> None:
    response = client.get("/api/projects/00000000-0000-0000-0000-000000000000/dashboard")

    assert response.status_code == 404


@pytest.mark.skip(reason="Project drafts require the auth model (Miguel's area)")
def test_saves_and_resumes_a_project_draft():
    """Preserve incomplete setup data until the user finishes initialization."""
    pass


def test_marks_a_feature_done_and_not_done(client: TestClient) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    feature = created["features"][0]
    url = f"/api/projects/{created['id']}/features"

    done = client.patch(url, json={"feature": feature, "completed": True})
    assert done.status_code == 200
    assert done.json()["completedFeatures"] == [feature]

    undone = client.patch(url, json={"feature": feature, "completed": False})
    assert undone.json()["completedFeatures"] == []


def test_rejects_completing_a_feature_not_in_the_plan(client: TestClient) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    res = client.patch(
        f"/api/projects/{created['id']}/features",
        json={"feature": "Not a feature", "completed": True},
    )
    assert res.status_code == 422


def test_removing_a_feature_drops_its_done_mark(client: TestClient) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    first, *rest = created["features"]
    client.patch(
        f"/api/projects/{created['id']}/features",
        json={"feature": first, "completed": True},
    )
    client.patch(f"/api/projects/{created['id']}", json={"features": rest})
    project = client.get(f"/api/projects/{created['id']}").json()
    assert project["completedFeatures"] == []


def test_dashboard_returns_feature_suggestions_for_planned_features(
    client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    feature = created["features"][0]
    analysis = _structured_analysis(project_id)
    analysis["featureProgress"] = [
        {
            "feature": feature,
            "status": "likely_done",
            "text": "The work for this feature was completed.",
            "evidenceIds": [f"project:{project_id}"],
        },
        {
            "feature": "A feature that is not in the plan",
            "status": "in_progress",
            "text": "Should be dropped.",
            "evidenceIds": [f"project:{project_id}"],
        },
    ]
    db_session.add(Summary(project_id=project_id, text="Analysis", structured_output=analysis))
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert [s["feature"] for s in body["featureSuggestions"]] == [feature]
    assert body["featureSuggestions"][0]["status"] == "likely_done"
    assert body["featureSuggestions"][0]["evidence"][0]["evidenceType"] == "project"


def test_dashboard_still_reads_summaries_saved_before_feature_progress(
    client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    old_analysis = _structured_analysis(project_id)
    del old_analysis["featureProgress"]
    db_session.add(
        Summary(project_id=project_id, text="Old analysis", structured_output=old_analysis)
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert body["analysisStatus"] != "unavailable"
    assert body["blockers"] == ["The deployment credentials are unavailable."]
    assert body["featureSuggestions"] == []


def test_dashboard_counts_each_contributors_recent_github_work(
    client: TestClient, db_session: Session
) -> None:
    created = client.post("/api/projects", json=_plan()).json()
    project_id = UUID(created["id"])
    now = datetime.now(UTC)

    def github(source_id: str, kind: str, login: str, days_ago: int) -> ActivityItem:
        return ActivityItem(
            project_id=project_id,
            source=IntegrationProvider.GITHUB,
            source_id=source_id,
            kind=kind,
            occurred_at=now - timedelta(days=days_ago),
            title=source_id,
            details={"author_login": login},
        )

    db_session.add_all(
        [
            Integration(
                project_id=project_id,
                provider=IntegrationProvider.GITHUB,
                status=IntegrationState.HEALTHY,
                config={"repositoryOwner": "team", "repositoryName": "devsync"},
                last_successful_sync_at=now,
            ),
            github("c1", "commit", "lena", 1),
            github("c2", "commit", "lena", 2),
            github("p1", "pull_request", "lena", 1),
            github("c3", "commit", "eric", 3),
            github("old", "commit", "eric", 10),
            ActivityItem(
                project_id=project_id,
                source=IntegrationProvider.DISCORD,
                source_id="m1",
                kind="message",
                occurred_at=now,
                title="A Discord message",
                details={"author_name": "Private teammate"},
            ),
        ]
    )
    db_session.commit()

    body = client.get(f"/api/projects/{project_id}/dashboard").json()

    assert body["contributors"] == [
        {"login": "lena", "commits": 2, "pullRequests": 1},
        {"login": "eric", "commits": 1, "pullRequests": 0},
    ]
