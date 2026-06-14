from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit import (
    entity_user_emails, entity_user_ids, notify_email, notify_in_app,
    org_unit_user_emails, org_unit_user_ids, record_history,
)
from app.auth import CurrentUser, get_current_user
from app.database import get_db
from app.flowable import (
    FlowableError, change_state, claim_task, complete_task,
    get_process_variables, get_task, get_tasks, set_process_variables, unclaim_task,
)
from app.models import Case, CaseStage, Department, Section, User, UserRole
from app.schemas import TaskActionRequest, TaskOut

router = APIRouter()

# Maps CaseStage → Flowable activity id (task key in BPMN)
STAGE_TO_ACTIVITY: dict[CaseStage, str] = {
    CaseStage.FIRST_APPROVAL: "task_first_approval",
    CaseStage.INTERMEDIATE_APPROVAL: "task_intermediate_approval",
    CaseStage.ENTITY_HEAD_APPROVAL: "task_entity_head_approval",
    CaseStage.ADEO_TRIAGE: "task_adeo_triage",
    CaseStage.SECTION_HEAD_REVIEW: "task_section_head_review",
    CaseStage.SECTION_ANALYST_ANALYSIS: "task_section_analyst_analysis",
    CaseStage.DEPT_ANALYST_REVIEW: "task_dept_analyst_review",
    CaseStage.DEPT_HEAD_APPROVAL: "task_dept_head_approval",
    CaseStage.SECTOR_HEAD_FINAL: "task_sector_head_final",
}

# Maps Flowable task key → CaseStage
ACTIVITY_TO_STAGE: dict[str, CaseStage] = {v: k for k, v in STAGE_TO_ACTIVITY.items()}


def _candidate_group(user: CurrentUser) -> str:
    role = user.role.value
    if user.role in (UserRole.ENTITY_USER, UserRole.FIRST_APPROVER, UserRole.INTERMEDIATE_APPROVER, UserRole.ENTITY_HEAD):
        return f"{role}:entity:{user.entity_id}"
    if user.role in (UserRole.DEPARTMENT_HEAD, UserRole.DEPARTMENT_ANALYST):
        return f"{role}:dept:{user.department_id}"
    if user.role in (UserRole.SECTION_HEAD, UserRole.SECTION_ANALYST):
        return f"{role}:section:{user.section_id}"
    if user.role == UserRole.SECTOR_HEAD:
        return f"{role}:sector:{user.sector_id}"
    return role


async def _enrich_task(task: dict, db: Session) -> TaskOut | None:
    proc_vars = {}
    try:
        proc_vars = await get_process_variables(task["processInstanceId"])
    except FlowableError:
        pass

    case_id = proc_vars.get("case_id")
    if not case_id:
        return None
    case = db.query(Case).filter_by(id=int(case_id)).first()
    if not case:
        return None

    return TaskOut(
        task_id=task["id"],
        task_name=task.get("name", ""),
        task_key=task.get("taskDefinitionKey", ""),
        process_instance_id=task["processInstanceId"],
        case_id=case.id,
        reference_no=case.reference_no,
        request_name=case.request_name,
        entity_id=case.entity_id,
        current_stage=case.current_stage,
        created_time=task.get("createTime"),
        assignee=task.get("assignee"),
    )


@router.get("/workbasket", response_model=list[TaskOut])
async def workbasket(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = _candidate_group(current_user)
    try:
        raw_tasks = await get_tasks(candidate_group=group)
    except FlowableError:
        return []

    result = []
    for t in raw_tasks:
        enriched = await _enrich_task(t, db)
        if enriched:
            result.append(enriched)
    return result


@router.get("/worklist", response_model=list[TaskOut])
async def worklist(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        raw_tasks = await get_tasks(assignee=current_user.sub)
    except FlowableError:
        return []

    result = []
    for t in raw_tasks:
        enriched = await _enrich_task(t, db)
        if enriched:
            result.append(enriched)
    return result


@router.post("/{task_id}/claim", status_code=204)
async def claim(
    task_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        await claim_task(task_id, current_user.sub)
    except FlowableError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)


@router.post("/{task_id}/release", status_code=204)
async def release(
    task_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        await unclaim_task(task_id)
    except FlowableError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)


@router.post("/{task_id}/action", status_code=204)
async def task_action(
    task_id: str,
    body: TaskActionRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Fetch task from Flowable
    try:
        raw_task = await get_task(task_id)
    except FlowableError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)

    process_id = raw_task["processInstanceId"]

    try:
        proc_vars = await get_process_variables(process_id)
    except FlowableError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)

    case_id = int(proc_vars.get("case_id", 0))
    case = db.query(Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    stage_from = case.current_stage
    action = body.action

    # ── REJECT (entity_head only) ──────────────────────────────────────────
    if action == "reject":
        if current_user.role != UserRole.ENTITY_HEAD:
            raise HTTPException(status_code=403, detail="Only entity_head can reject")
        try:
            await set_process_variables(process_id, {"entity_head_action": "reject"})
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.REJECTED
        db.commit()
        record_history(db, case.id, CaseStage.REJECTED, "reject", current_user.db_id, stage_from, body.comment)
        creator = db.query(User).filter_by(id=case.created_by).first()
        if creator:
            notify_in_app(db, [creator.id], case.id, f"Case {case.reference_no} was rejected.")
            notify_email(background_tasks, [creator.email], f"Case Rejected: {case.reference_no}", body.comment or "")
        return

    # ── RETURN ─────────────────────────────────────────────────────────────
    if action == "return":
        if not body.target_stage:
            raise HTTPException(status_code=400, detail="target_stage required for return")
        target_activity = STAGE_TO_ACTIVITY.get(body.target_stage)
        if not target_activity:
            raise HTTPException(status_code=400, detail="Invalid target_stage for return")
        try:
            await complete_task(task_id, {"action": "return"})
            await change_state(process_id, target_activity)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = body.target_stage
        db.commit()
        record_history(db, case.id, body.target_stage, "return", current_user.db_id, stage_from, body.comment)
        # Notify entity users when returned from ADEO
        if current_user.role == UserRole.DEPARTMENT_HEAD:
            ids = entity_user_ids(db, case.entity_id)
            emails = entity_user_emails(db, case.entity_id)
            notify_in_app(db, ids, case.id, f"Case {case.reference_no} returned for revision.")
            notify_email(background_tasks, emails, f"Case Returned: {case.reference_no}", body.comment or "")
        return

    # ── TRIAGE: assign to section ──────────────────────────────────────────
    if action == "assign_to_section":
        if current_user.role != UserRole.DEPARTMENT_HEAD:
            raise HTTPException(status_code=403, detail="Only department_head can assign triage")
        if not body.target_section_id:
            raise HTTPException(status_code=400, detail="target_section_id required")
        section = db.query(Section).filter_by(id=body.target_section_id).first()
        if not section:
            raise HTTPException(status_code=404, detail="Section not found")
        try:
            await set_process_variables(process_id, {
                "triage_path": "section",
                "target_section_id": body.target_section_id,
            })
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.SECTION_HEAD_REVIEW
        case.target_section_id = body.target_section_id
        db.commit()
        record_history(db, case.id, CaseStage.SECTION_HEAD_REVIEW, "assign_to_section", current_user.db_id, stage_from, body.comment)
        _notify_org_unit(db, background_tasks, case, UserRole.SECTION_HEAD, section_id=body.target_section_id,
                         msg=f"Case {case.reference_no} assigned to your section.")
        return

    # ── TRIAGE: assign to dept analyst ────────────────────────────────────
    if action == "assign_to_analyst":
        if current_user.role != UserRole.DEPARTMENT_HEAD:
            raise HTTPException(status_code=403, detail="Only department_head can assign triage")
        try:
            await set_process_variables(process_id, {"triage_path": "analyst"})
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.DEPT_ANALYST_REVIEW
        db.commit()
        record_history(db, case.id, CaseStage.DEPT_ANALYST_REVIEW, "assign_to_analyst", current_user.db_id, stage_from, body.comment)
        _notify_org_unit(db, background_tasks, case, UserRole.DEPARTMENT_ANALYST, department_id=current_user.department_id,
                         msg=f"Case {case.reference_no} assigned for analyst review.")
        return

    # ── SECTION HEAD: send to section analyst ────────────────────────────
    if action == "send_to_analyst":
        if current_user.role != UserRole.SECTION_HEAD:
            raise HTTPException(status_code=403, detail="Only section_head can send to analyst")
        try:
            await set_process_variables(process_id, {"section_action": "send_to_analyst"})
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.SECTION_ANALYST_ANALYSIS
        db.commit()
        record_history(db, case.id, CaseStage.SECTION_ANALYST_ANALYSIS, "send_to_analyst", current_user.db_id, stage_from, body.comment)
        _notify_org_unit(db, background_tasks, case, UserRole.SECTION_ANALYST, section_id=current_user.section_id,
                         msg=f"Case {case.reference_no} requires your analysis.")
        return

    # ── SECTION ANALYST: complete analysis ────────────────────────────────
    if action == "approve_analysis":
        if current_user.role != UserRole.SECTION_ANALYST:
            raise HTTPException(status_code=403, detail="Only section_analyst can complete analysis")
        try:
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.SECTION_HEAD_REVIEW
        db.commit()
        record_history(db, case.id, CaseStage.SECTION_HEAD_REVIEW, "approve_analysis", current_user.db_id, stage_from, body.comment)
        _notify_org_unit(db, background_tasks, case, UserRole.SECTION_HEAD, section_id=current_user.section_id,
                         msg=f"Analysis complete for case {case.reference_no}.")
        return

    # ── SECTION HEAD: approve (send to dept analyst) ──────────────────────
    if action == "approve" and current_user.role == UserRole.SECTION_HEAD:
        try:
            await set_process_variables(process_id, {"section_action": "approve"})
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)
        case.current_stage = CaseStage.DEPT_ANALYST_REVIEW
        db.commit()
        record_history(db, case.id, CaseStage.DEPT_ANALYST_REVIEW, "approve", current_user.db_id, stage_from, body.comment)
        _notify_org_unit(db, background_tasks, case, UserRole.DEPARTMENT_ANALYST, department_id=case.target_department_id,
                         msg=f"Case {case.reference_no} ready for dept analyst review.")
        return

    # ── GENERIC APPROVE (advances to next stage in flow) ──────────────────
    if action == "approve":
        next_stage = _next_stage(case.current_stage, current_user.role)
        if not next_stage:
            raise HTTPException(status_code=400, detail=f"No next stage from {case.current_stage}")

        flowable_vars: dict = {}
        if case.current_stage == CaseStage.ENTITY_HEAD_APPROVAL:
            flowable_vars["entity_head_action"] = "approve"

        try:
            if flowable_vars:
                await set_process_variables(process_id, flowable_vars)
            await complete_task(task_id)
        except FlowableError as e:
            raise HTTPException(status_code=e.status_code, detail=e.detail)

        case.current_stage = next_stage
        db.commit()
        record_history(db, case.id, next_stage, "approve", current_user.db_id, stage_from, body.comment)
        _notify_next_stage(db, background_tasks, case, next_stage)
        return

    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")


def _next_stage(current: CaseStage, role: UserRole) -> CaseStage | None:
    mapping: dict[CaseStage, CaseStage] = {
        CaseStage.FIRST_APPROVAL: CaseStage.INTERMEDIATE_APPROVAL,
        CaseStage.INTERMEDIATE_APPROVAL: CaseStage.ENTITY_HEAD_APPROVAL,
        CaseStage.ENTITY_HEAD_APPROVAL: CaseStage.ADEO_TRIAGE,
        CaseStage.DEPT_ANALYST_REVIEW: CaseStage.DEPT_HEAD_APPROVAL,
        CaseStage.DEPT_HEAD_APPROVAL: CaseStage.SECTOR_HEAD_FINAL,
        CaseStage.SECTOR_HEAD_FINAL: CaseStage.RESOLVED,
    }
    return mapping.get(current)


def _notify_org_unit(
    db: Session,
    background_tasks: BackgroundTasks,
    case: Case,
    role: UserRole,
    msg: str,
    **kwargs,
) -> None:
    ids = org_unit_user_ids(db, role, **kwargs)
    emails = org_unit_user_emails(db, role, **kwargs)
    notify_in_app(db, ids, case.id, msg)
    notify_email(background_tasks, emails, f"IACS: {case.reference_no}", msg)


def _notify_next_stage(
    db: Session,
    background_tasks: BackgroundTasks,
    case: Case,
    next_stage: CaseStage,
) -> None:
    msg = f"Case {case.reference_no} is now at stage {next_stage.value}."
    if next_stage == CaseStage.INTERMEDIATE_APPROVAL:
        _notify_org_unit(db, background_tasks, case, UserRole.INTERMEDIATE_APPROVER, msg=msg, entity_id=case.entity_id)
    elif next_stage == CaseStage.ENTITY_HEAD_APPROVAL:
        _notify_org_unit(db, background_tasks, case, UserRole.ENTITY_HEAD, msg=msg, entity_id=case.entity_id)
    elif next_stage == CaseStage.ADEO_TRIAGE:
        _notify_org_unit(db, background_tasks, case, UserRole.DEPARTMENT_HEAD, msg=msg, department_id=case.target_department_id)
    elif next_stage == CaseStage.DEPT_HEAD_APPROVAL:
        _notify_org_unit(db, background_tasks, case, UserRole.DEPARTMENT_HEAD, msg=msg, department_id=case.target_department_id)
    elif next_stage == CaseStage.SECTOR_HEAD_FINAL:
        # Sector head lookup needs sector_id — get from department
        dept = db.query(Department).filter_by(id=case.target_department_id).first()
        if dept:
            _notify_org_unit(db, background_tasks, case, UserRole.SECTOR_HEAD, msg=msg, sector_id=dept.sector_id)
    elif next_stage == CaseStage.RESOLVED:
        ids = entity_user_ids(db, case.entity_id)
        emails = entity_user_emails(db, case.entity_id)
        notify_in_app(db, ids, case.id, f"Case {case.reference_no} has been RESOLVED.")
        notify_email(background_tasks, emails, f"Case Resolved: {case.reference_no}", "Your case has been resolved.")
