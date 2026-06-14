"""
Workflow integration tests.
Flowable REST calls are mocked — only FastAPI business logic and DB state are tested.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

from app.models import Case, CaseStage, Notification, UserRole
from tests.conftest import dev_user

FLOWABLE_MOCKS = {
    "app.routers.cases.start_process": AsyncMock(return_value="proc-001"),
    "app.routers.tasks.get_task": AsyncMock(return_value={
        "id": "task-001", "processInstanceId": "proc-001", "name": "First Approval",
        "taskDefinitionKey": "task_first_approval", "assignee": None, "createTime": "2024-01-01",
    }),
    "app.routers.tasks.get_process_variables": AsyncMock(return_value={"case_id": "1"}),
    "app.routers.tasks.set_process_variables": AsyncMock(),
    "app.routers.tasks.complete_task": AsyncMock(),
    "app.routers.tasks.change_state": AsyncMock(),
    "app.routers.tasks.claim_task": AsyncMock(),
    "app.routers.tasks.unclaim_task": AsyncMock(),
    "app.routers.tasks.get_tasks": AsyncMock(return_value=[]),
    "app.audit._send_email": AsyncMock(),
}


def _patch_flowable():
    """Context manager that patches all Flowable REST calls."""
    from contextlib import ExitStack
    stack = ExitStack()
    mocks = {}
    for target, mock in FLOWABLE_MOCKS.items():
        mocks[target] = stack.enter_context(patch(target, mock))
    return stack, mocks


# ── Helper ─────────────────────────────────────────────────────

def create_case(client, seeded_db, user="alice", role="entity_user") -> dict:
    u = seeded_db["users"][user]
    headers = dev_user(user, role, entity_id=u.entity_id)
    with _patch_flowable()[0]:
        r = client.post("/api/cases", json={"request_name": "Test Case", "description": "Desc"}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ── Test 1: Happy path create ─────────────────────────────────

def test_create_case_entity_user(client, seeded_db, db):
    case = create_case(client, seeded_db)
    assert case["current_stage"] == CaseStage.FIRST_APPROVAL.value
    assert case["reference_no"].startswith("IACS-")


# ── Test 2: First-approver self-skip ──────────────────────────

def test_first_approver_self_skip(client, seeded_db, db):
    u = seeded_db["users"]["bob_first"]
    headers = dev_user("bob_first", "first_approver", entity_id=u.entity_id)
    with _patch_flowable()[0]:
        r = client.post("/api/cases", json={"request_name": "Bob's Case", "description": "X"}, headers=headers)
    assert r.status_code == 201
    # With intermediate_approver_enabled=True for DMT, skip goes to INTERMEDIATE_APPROVAL
    assert r.json()["current_stage"] == CaseStage.INTERMEDIATE_APPROVAL.value


# ── Test 3: Intermediate skip (ADNOC) ────────────────────────

def test_intermediate_skip_adnoc(client, seeded_db, db):
    # ADNOC has intermediate_approver_enabled=False
    adnoc = seeded_db["adnoc"]
    # Create an entity_user for ADNOC (reuse alice but override entity_id)
    u = seeded_db["users"]["alice"]
    headers = dev_user("alice", "entity_user", entity_id=adnoc.id)
    # Patch start_process to use proc-002
    with patch("app.routers.cases.start_process", AsyncMock(return_value="proc-002")):
        with patch("app.audit._send_email", AsyncMock()):
            r = client.post("/api/cases", json={"request_name": "ADNOC Case", "description": "X"}, headers=headers)
    assert r.status_code == 201
    # No intermediate for ADNOC → first approval remains (entity_user submits)
    assert r.json()["current_stage"] == CaseStage.FIRST_APPROVAL.value


# ── Test 4: Entity Head rejection ─────────────────────────────

def test_entity_head_rejection(client, seeded_db, db):
    case = create_case(client, seeded_db)
    case_id = case["id"]

    # Override get_process_variables to return this case_id
    with patch("app.routers.tasks.get_task", AsyncMock(return_value={
        "id": "task-rej", "processInstanceId": "proc-001", "name": "Entity Head Approval",
        "taskDefinitionKey": "task_entity_head_approval", "assignee": "sub-dave",
    })):
        with patch("app.routers.tasks.get_process_variables", AsyncMock(return_value={"case_id": str(case_id)})):
            with patch("app.routers.tasks.set_process_variables", AsyncMock()):
                with patch("app.routers.tasks.complete_task", AsyncMock()):
                    with patch("app.audit._send_email", AsyncMock()):
                        u = seeded_db["users"]["dave_head"]
                        headers = dev_user("dave_head", "entity_head", entity_id=u.entity_id)
                        r = client.post(f"/api/tasks/task-rej/action", json={"action": "reject", "comment": "Not acceptable"}, headers=headers)
    assert r.status_code == 204

    updated = db.query(Case).filter_by(id=case_id).first()
    assert updated.current_stage == CaseStage.REJECTED


# ── Test 5: ADEO return to entity head ────────────────────────

def test_adeo_return_to_entity_head(client, seeded_db, db):
    case = create_case(client, seeded_db)
    case_id = case["id"]

    # Manually advance case to ADEO_TRIAGE
    case_obj = db.query(Case).filter_by(id=case_id).first()
    case_obj.current_stage = CaseStage.ADEO_TRIAGE
    case_obj.flowable_process_instance_id = "proc-001"
    db.commit()

    with patch("app.routers.tasks.get_task", AsyncMock(return_value={
        "id": "task-triage", "processInstanceId": "proc-001", "name": "ADEO Triage",
        "taskDefinitionKey": "task_adeo_triage", "assignee": "sub-dina",
    })):
        with patch("app.routers.tasks.get_process_variables", AsyncMock(return_value={"case_id": str(case_id)})):
            with patch("app.routers.tasks.complete_task", AsyncMock()):
                with patch("app.routers.tasks.change_state", AsyncMock()) as mock_cs:
                    with patch("app.audit._send_email", AsyncMock()):
                        u = seeded_db["users"]["dina_dept"]
                        headers = dev_user("dina_dept", "department_head", department_id=u.department_id)
                        r = client.post(f"/api/tasks/task-triage/action", json={
                            "action": "return",
                            "target_stage": "ENTITY_HEAD_APPROVAL",
                        }, headers=headers)
    assert r.status_code == 204
    mock_cs.assert_called_once_with("proc-001", "task_entity_head_approval")

    updated = db.query(Case).filter_by(id=case_id).first()
    assert updated.current_stage == CaseStage.ENTITY_HEAD_APPROVAL


# ── Test 6: Claim/release ─────────────────────────────────────

def test_claim_release(client, seeded_db):
    alice_headers = dev_user("alice", "entity_user", entity_id=seeded_db["users"]["alice"].entity_id)

    with patch("app.routers.tasks.claim_task", AsyncMock()) as mock_claim:
        r = client.post("/api/tasks/task-xyz/claim", headers=alice_headers)
    assert r.status_code == 204
    mock_claim.assert_called_once_with("task-xyz", "sub-alice")

    with patch("app.routers.tasks.unclaim_task", AsyncMock()) as mock_unclaim:
        r = client.post("/api/tasks/task-xyz/release", headers=alice_headers)
    assert r.status_code == 204
    mock_unclaim.assert_called_once_with("task-xyz")


# ── Test 7: Notifications on resolve ─────────────────────────

def test_notifications_on_resolve(client, seeded_db, db):
    case = create_case(client, seeded_db)
    case_id = case["id"]

    # Advance to SECTOR_HEAD_FINAL
    case_obj = db.query(Case).filter_by(id=case_id).first()
    case_obj.current_stage = CaseStage.SECTOR_HEAD_FINAL
    case_obj.flowable_process_instance_id = "proc-001"
    db.commit()

    with patch("app.routers.tasks.get_task", AsyncMock(return_value={
        "id": "task-sector", "processInstanceId": "proc-001", "name": "Sector Head Final",
        "taskDefinitionKey": "task_sector_head_final", "assignee": "sub-sven",
    })):
        with patch("app.routers.tasks.get_process_variables", AsyncMock(return_value={"case_id": str(case_id)})):
            with patch("app.routers.tasks.complete_task", AsyncMock()):
                with patch("app.audit._send_email", AsyncMock()):
                    u = seeded_db["users"]["sven_sector"]
                    headers = dev_user("sven_sector", "sector_head", sector_id=u.sector_id)
                    r = client.post(f"/api/tasks/task-sector/action", json={"action": "approve"}, headers=headers)
    assert r.status_code == 204

    updated = db.query(Case).filter_by(id=case_id).first()
    assert updated.current_stage == CaseStage.RESOLVED

    # Entity users should have notifications
    dmt_entity_id = seeded_db["dmt"].id
    dmt_user_ids = [seeded_db["users"]["alice"].id, seeded_db["users"]["bob_first"].id,
                    seeded_db["users"]["carol_mid"].id, seeded_db["users"]["dave_head"].id]
    for uid in dmt_user_ids:
        notif = db.query(Notification).filter_by(user_id=uid, case_id=case_id).first()
        assert notif is not None, f"Missing notification for user_id={uid}"


# ── Test 8: Case list scoping ─────────────────────────────────

def test_case_list_scoped_to_entity(client, seeded_db, db):
    create_case(client, seeded_db, "alice", "entity_user")

    alice_headers = dev_user("alice", "entity_user", entity_id=seeded_db["users"]["alice"].entity_id)
    r = client.get("/api/cases", headers=alice_headers)
    assert r.status_code == 200
    assert len(r.json()) >= 1

    # ADNOC entity_user should not see DMT cases
    adnoc_headers = dev_user("alice_adnoc", "entity_user", entity_id=seeded_db["adnoc"].id)
    r2 = client.get("/api/cases", headers=adnoc_headers)
    assert r2.status_code == 200
    assert all(c["entity_id"] == seeded_db["adnoc"].id for c in r2.json())
