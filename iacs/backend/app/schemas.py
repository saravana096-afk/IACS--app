from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.models import CaseStage, UserRole


# ── Org structure ──────────────────────────────────────────────

class SectorOut(BaseModel):
    id: int
    name: str
    model_config = {"from_attributes": True}


class DepartmentOut(BaseModel):
    id: int
    name: str
    sector_id: int
    model_config = {"from_attributes": True}


class SectionOut(BaseModel):
    id: int
    name: str
    department_id: int
    model_config = {"from_attributes": True}


class SectorCreate(BaseModel):
    name: str


class DepartmentCreate(BaseModel):
    name: str
    sector_id: int


class SectionCreate(BaseModel):
    name: str
    department_id: int


# ── Entity ─────────────────────────────────────────────────────

class EntityOut(BaseModel):
    id: int
    name: str
    code: str
    intermediate_approver_enabled: bool
    is_active: bool
    model_config = {"from_attributes": True}


class EntityCreate(BaseModel):
    name: str
    code: str
    intermediate_approver_enabled: bool = True


class EntityUpdate(BaseModel):
    name: Optional[str] = None
    intermediate_approver_enabled: Optional[bool] = None
    is_active: Optional[bool] = None


# ── Entity Relation ────────────────────────────────────────────

class EntityRelationOut(BaseModel):
    id: int
    entity_id: int
    target_department_id: int
    model_config = {"from_attributes": True}


class EntityRelationCreate(BaseModel):
    entity_id: int
    target_department_id: int


class EntityRelationUpdate(BaseModel):
    target_department_id: int


# ── User ───────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: int
    keycloak_sub: str
    name: str
    email: str
    role: UserRole
    entity_id: Optional[int] = None
    sector_id: Optional[int] = None
    department_id: Optional[int] = None
    section_id: Optional[int] = None
    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    username: str
    name: str
    email: EmailStr
    password: str
    role: UserRole
    entity_id: Optional[int] = None
    sector_id: Optional[int] = None
    department_id: Optional[int] = None
    section_id: Optional[int] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[UserRole] = None
    entity_id: Optional[int] = None
    sector_id: Optional[int] = None
    department_id: Optional[int] = None
    section_id: Optional[int] = None


# ── Case ───────────────────────────────────────────────────────

class CaseCreate(BaseModel):
    request_name: str
    description: str


class CaseHistoryOut(BaseModel):
    id: int
    stage_from: Optional[CaseStage] = None
    stage_to: CaseStage
    action: str
    performed_by: int
    actor_name: Optional[str] = None
    comment: Optional[str] = None
    timestamp: datetime
    model_config = {"from_attributes": True}


class CaseOut(BaseModel):
    id: int
    reference_no: str
    request_name: str
    description: str
    entity_id: int
    current_stage: CaseStage
    target_department_id: Optional[int] = None
    target_section_id: Optional[int] = None
    created_by: int
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class CaseDetailOut(CaseOut):
    history: list[CaseHistoryOut] = []


# ── Task ───────────────────────────────────────────────────────

class TaskOut(BaseModel):
    task_id: str
    task_name: str
    task_key: str
    process_instance_id: str
    case_id: int
    reference_no: str
    request_name: str
    entity_id: int
    current_stage: CaseStage
    created_time: Optional[str] = None
    assignee: Optional[str] = None


class TaskActionRequest(BaseModel):
    action: str
    target_stage: Optional[CaseStage] = None
    target_section_id: Optional[int] = None
    comment: Optional[str] = None


# ── Notification ───────────────────────────────────────────────

class NotificationOut(BaseModel):
    id: int
    case_id: int
    message: str
    is_read: bool
    created_at: datetime
    model_config = {"from_attributes": True}
