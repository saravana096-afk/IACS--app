import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean, DateTime, Enum, ForeignKey, Integer, String, Text,
    UniqueConstraint, func, select
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class CaseStage(str, enum.Enum):
    DRAFT = "DRAFT"
    FIRST_APPROVAL = "FIRST_APPROVAL"
    INTERMEDIATE_APPROVAL = "INTERMEDIATE_APPROVAL"
    ENTITY_HEAD_APPROVAL = "ENTITY_HEAD_APPROVAL"
    ADEO_TRIAGE = "ADEO_TRIAGE"
    SECTION_HEAD_REVIEW = "SECTION_HEAD_REVIEW"
    SECTION_ANALYST_ANALYSIS = "SECTION_ANALYST_ANALYSIS"
    DEPT_ANALYST_REVIEW = "DEPT_ANALYST_REVIEW"
    DEPT_HEAD_APPROVAL = "DEPT_HEAD_APPROVAL"
    SECTOR_HEAD_FINAL = "SECTOR_HEAD_FINAL"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"


class UserRole(str, enum.Enum):
    ENTITY_USER = "entity_user"
    FIRST_APPROVER = "first_approver"
    INTERMEDIATE_APPROVER = "intermediate_approver"
    ENTITY_HEAD = "entity_head"
    DEPARTMENT_HEAD = "department_head"
    DEPARTMENT_ANALYST = "department_analyst"
    SECTION_HEAD = "section_head"
    SECTION_ANALYST = "section_analyst"
    SECTOR_HEAD = "sector_head"
    ADMIN = "admin"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Sector(Base):
    __tablename__ = "sector"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)

    departments: Mapped[list["Department"]] = relationship(back_populates="sector")


class Department(Base):
    __tablename__ = "department"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sector_id: Mapped[int] = mapped_column(ForeignKey("sector.id"), nullable=False)

    sector: Mapped["Sector"] = relationship(back_populates="departments")
    sections: Mapped[list["Section"]] = relationship(back_populates="department")
    entity_relations: Mapped[list["EntityRelation"]] = relationship(back_populates="department")


class Section(Base):
    __tablename__ = "section"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("department.id"), nullable=False)

    department: Mapped["Department"] = relationship(back_populates="sections")


class Entity(Base):
    __tablename__ = "entity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    intermediate_approver_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    entity_relations: Mapped[list["EntityRelation"]] = relationship(back_populates="entity")
    users: Mapped[list["User"]] = relationship(back_populates="entity")
    cases: Mapped[list["Case"]] = relationship(back_populates="entity")


class EntityRelation(Base):
    __tablename__ = "entity_relation"
    __table_args__ = (UniqueConstraint("entity_id", name="uq_entity_relation_entity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entity.id"), nullable=False)
    target_department_id: Mapped[int] = mapped_column(ForeignKey("department.id"), nullable=False)

    entity: Mapped["Entity"] = relationship(back_populates="entity_relations")
    department: Mapped["Department"] = relationship(back_populates="entity_relations")


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    keycloak_sub: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(ForeignKey("entity.id"), nullable=True)
    sector_id: Mapped[int | None] = mapped_column(ForeignKey("sector.id"), nullable=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("department.id"), nullable=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("section.id"), nullable=True)

    entity: Mapped["Entity | None"] = relationship(back_populates="users")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user")


class Case(Base):
    __tablename__ = "case"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_no: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    request_name: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entity.id"), nullable=False)
    current_stage: Mapped[CaseStage] = mapped_column(Enum(CaseStage), nullable=False, default=CaseStage.DRAFT)
    target_department_id: Mapped[int | None] = mapped_column(ForeignKey("department.id"), nullable=True)
    target_section_id: Mapped[int | None] = mapped_column(ForeignKey("section.id"), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    flowable_process_instance_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    entity: Mapped["Entity"] = relationship(back_populates="cases")
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    history: Mapped[list["CaseHistory"]] = relationship(back_populates="case", order_by="CaseHistory.timestamp")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="case")


class CaseHistory(Base):
    __tablename__ = "case_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case.id"), nullable=False)
    stage_from: Mapped[CaseStage | None] = mapped_column(Enum(CaseStage), nullable=True)
    stage_to: Mapped[CaseStage] = mapped_column(Enum(CaseStage), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    performed_by: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    case: Mapped["Case"] = relationship(back_populates="history")
    actor: Mapped["User"] = relationship(foreign_keys=[performed_by])


class Notification(Base):
    __tablename__ = "notification"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    case_id: Mapped[int] = mapped_column(ForeignKey("case.id"), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    user: Mapped["User"] = relationship(back_populates="notifications")
    case: Mapped["Case"] = relationship(back_populates="notifications")
