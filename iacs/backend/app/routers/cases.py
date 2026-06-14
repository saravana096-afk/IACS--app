from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit import entity_user_emails, entity_user_ids, notify_email, notify_in_app, record_history
from app.auth import CurrentUser, get_current_user
from app.database import get_db
from app.flowable import start_process, FlowableError
from app.models import Case, CaseHistory, CaseStage, Entity, EntityRelation, User, UserRole
from app.schemas import CaseCreate, CaseDetailOut, CaseHistoryOut, CaseOut

router = APIRouter()

ENTITY_ROLES = {UserRole.ENTITY_USER, UserRole.FIRST_APPROVER, UserRole.INTERMEDIATE_APPROVER, UserRole.ENTITY_HEAD}
ADEO_ROLES = {UserRole.DEPARTMENT_HEAD, UserRole.DEPARTMENT_ANALYST, UserRole.SECTION_HEAD, UserRole.SECTION_ANALYST, UserRole.SECTOR_HEAD}


def _gen_reference(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.query(func.count(Case.id)).scalar() + 1
    return f"IACS-{year}-{count:06d}"


@router.post("", response_model=CaseOut, status_code=201)
async def create_case(
    body: CaseCreate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ENTITY_ROLES:
        raise HTTPException(status_code=403, detail="Entity role required")
    if not current_user.entity_id:
        raise HTTPException(status_code=400, detail="User has no entity assigned")

    entity = db.query(Entity).filter_by(id=current_user.entity_id, is_active=True).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    relation = db.query(EntityRelation).filter_by(entity_id=entity.id).first()
    if not relation:
        raise HTTPException(status_code=400, detail="No ADEO department mapped for this entity")

    case = Case(
        reference_no=_gen_reference(db),
        request_name=body.request_name,
        description=body.description,
        entity_id=entity.id,
        current_stage=CaseStage.DRAFT,
        created_by=current_user.db_id,
        target_department_id=relation.target_department_id,
    )
    db.add(case)
    db.flush()  # get case.id before commit

    # Start Flowable process
    proc_vars = {
        "case_id": case.id,
        "entity_id": entity.id,
        "intermediate_approver_enabled": entity.intermediate_approver_enabled,
        "created_by_role": current_user.role.value,
        "target_dept_id": relation.target_department_id,
        "entity_head_action": "approve",  # default; overridden at entity head step
    }
    try:
        process_id = await start_process("entity-request", proc_vars)
        case.flowable_process_instance_id = process_id
    except FlowableError:
        # Proceed without Flowable in dev (no Flowable running)
        pass

    # Determine first stage
    first_stage = _first_stage(current_user.role, entity)
    case.current_stage = first_stage
    db.commit()
    db.refresh(case)

    record_history(db, case.id, first_stage, "created", current_user.db_id)

    # Notify first approvers
    approver_ids = entity_user_ids(db, entity.id)
    notify_in_app(db, approver_ids, case.id, f"New case {case.reference_no} submitted: {case.request_name}")
    notify_email(background_tasks, entity_user_emails(db, entity.id), f"New case: {case.reference_no}", body.request_name)

    return case


def _first_stage(role: UserRole, entity: Entity) -> CaseStage:
    if role == UserRole.FIRST_APPROVER:
        # Skip first approval — go to intermediate or entity head
        if entity.intermediate_approver_enabled:
            return CaseStage.INTERMEDIATE_APPROVAL
        return CaseStage.ENTITY_HEAD_APPROVAL
    return CaseStage.FIRST_APPROVAL


@router.get("", response_model=list[CaseOut])
async def list_cases(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Case)
    if current_user.role in ENTITY_ROLES:
        q = q.filter(Case.entity_id == current_user.entity_id)
    elif current_user.role in (UserRole.DEPARTMENT_HEAD, UserRole.DEPARTMENT_ANALYST):
        q = q.filter(Case.target_department_id == current_user.department_id)
    elif current_user.role in (UserRole.SECTION_HEAD, UserRole.SECTION_ANALYST):
        q = q.filter(Case.target_section_id == current_user.section_id)
    elif current_user.role == UserRole.SECTOR_HEAD:
        pass  # sector head sees all (or filter by sector later)
    elif current_user.role == UserRole.ADMIN:
        pass  # admin sees all
    return q.order_by(Case.created_at.desc()).all()


@router.get("/{case_id}", response_model=CaseDetailOut)
async def get_case(
    case_id: int,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    history = []
    for h in case.history:
        history.append(CaseHistoryOut(
            id=h.id,
            stage_from=h.stage_from,
            stage_to=h.stage_to,
            action=h.action,
            performed_by=h.performed_by,
            actor_name=h.actor.name if h.actor else None,
            comment=h.comment,
            timestamp=h.timestamp,
        ))

    result = CaseDetailOut.model_validate(case)
    result.history = history
    return result
