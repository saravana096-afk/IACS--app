from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import httpx

from app.auth import CurrentUser, require_roles
from app.config import settings
from app.database import get_db
from app.models import (
    Department, Entity, EntityRelation, Section, Sector, User, UserRole
)
from app.schemas import (
    DepartmentCreate, DepartmentOut, EntityCreate, EntityOut, EntityRelationCreate,
    EntityRelationOut, EntityRelationUpdate, EntityUpdate, SectionCreate, SectionOut,
    SectorCreate, SectorOut, UserCreate, UserOut, UserUpdate,
)

router = APIRouter()
_admin_dep = require_roles(UserRole.ADMIN)


# ── Sectors ────────────────────────────────────────────────────

@router.post("/sectors", response_model=SectorOut, status_code=201)
async def create_sector(body: SectorCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    sector = Sector(name=body.name)
    db.add(sector)
    db.commit()
    db.refresh(sector)
    return sector


@router.get("/sectors", response_model=list[SectorOut])
async def list_sectors(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(Sector).all()


# ── Departments ────────────────────────────────────────────────

@router.post("/departments", response_model=DepartmentOut, status_code=201)
async def create_department(body: DepartmentCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    dept = Department(name=body.name, sector_id=body.sector_id)
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/departments", response_model=list[DepartmentOut])
async def list_departments(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(Department).all()


# ── Sections ───────────────────────────────────────────────────

@router.post("/sections", response_model=SectionOut, status_code=201)
async def create_section(body: SectionCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    section = Section(name=body.name, department_id=body.department_id)
    db.add(section)
    db.commit()
    db.refresh(section)
    return section


@router.get("/sections", response_model=list[SectionOut])
async def list_sections(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(Section).all()


# ── Entities ───────────────────────────────────────────────────

@router.post("/entities", response_model=EntityOut, status_code=201)
async def create_entity(body: EntityCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    entity = Entity(name=body.name, code=body.code, intermediate_approver_enabled=body.intermediate_approver_enabled)
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


@router.get("/entities", response_model=list[EntityOut])
async def list_entities(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(Entity).all()


@router.put("/entities/{entity_id}", response_model=EntityOut)
async def update_entity(entity_id: int, body: EntityUpdate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    entity = db.query(Entity).filter_by(id=entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    if body.name is not None:
        entity.name = body.name
    if body.intermediate_approver_enabled is not None:
        entity.intermediate_approver_enabled = body.intermediate_approver_enabled
    if body.is_active is not None:
        entity.is_active = body.is_active
    db.commit()
    db.refresh(entity)
    return entity


# ── Entity Relations ───────────────────────────────────────────

@router.post("/entity-relations", response_model=EntityRelationOut, status_code=201)
async def create_entity_relation(body: EntityRelationCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    rel = EntityRelation(entity_id=body.entity_id, target_department_id=body.target_department_id)
    db.add(rel)
    db.commit()
    db.refresh(rel)
    return rel


@router.get("/entity-relations", response_model=list[EntityRelationOut])
async def list_entity_relations(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(EntityRelation).all()


@router.put("/entity-relations/{rel_id}", response_model=EntityRelationOut)
async def update_entity_relation(rel_id: int, body: EntityRelationUpdate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    rel = db.query(EntityRelation).filter_by(id=rel_id).first()
    if not rel:
        raise HTTPException(status_code=404, detail="Relation not found")
    rel.target_department_id = body.target_department_id
    db.commit()
    db.refresh(rel)
    return rel


@router.delete("/entity-relations/{rel_id}", status_code=204)
async def delete_entity_relation(rel_id: int, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    rel = db.query(EntityRelation).filter_by(id=rel_id).first()
    if not rel:
        raise HTTPException(status_code=404, detail="Relation not found")
    db.delete(rel)
    db.commit()


# ── Users ──────────────────────────────────────────────────────

async def _keycloak_admin_token() -> str:
    async with httpx.AsyncClient() as c:
        r = await c.post(
            f"{settings.keycloak_url}/realms/master/protocol/openid-connect/token",
            data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": settings.keycloak_admin_user,
                "password": settings.keycloak_admin_password,
            },
        )
        r.raise_for_status()
        return r.json()["access_token"]


async def _create_keycloak_user(token: str, username: str, email: str, password: str, claims: dict) -> str:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "username": username,
        "email": email,
        "enabled": True,
        "credentials": [{"type": "password", "value": password, "temporary": False}],
        "attributes": {k: [str(v)] for k, v in claims.items() if v is not None},
    }
    async with httpx.AsyncClient() as c:
        r = await c.post(
            f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}/users",
            headers=headers,
            json=payload,
        )
        if r.status_code == 409:
            raise HTTPException(status_code=409, detail="User already exists in Keycloak")
        r.raise_for_status()
        location = r.headers.get("Location", "")
        return location.rstrip("/").split("/")[-1]


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(body: UserCreate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    claims = {
        "role": body.role.value,
        "entity_id": body.entity_id,
        "sector_id": body.sector_id,
        "department_id": body.department_id,
        "section_id": body.section_id,
    }
    try:
        token = await _keycloak_admin_token()
        kc_sub = await _create_keycloak_user(token, body.username, body.email, body.password, claims)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Keycloak error: {e}")

    user = User(
        keycloak_sub=kc_sub,
        name=body.name,
        email=body.email,
        role=body.role,
        entity_id=body.entity_id,
        sector_id=body.sector_id,
        department_id=body.department_id,
        section_id=body.section_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserOut])
async def list_users(_: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    return db.query(User).all()


@router.put("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserUpdate, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    for field, val in body.model_dump(exclude_unset=True).items():
        setattr(user, field, val)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, _: CurrentUser = Depends(_admin_dep), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()
