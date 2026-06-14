"""
Seed script: python -m app.seed

Creates org structure, entities, entity relations, and users (Keycloak + DB).
Safe to run multiple times (idempotent for most resources).
"""
from __future__ import annotations

import asyncio
import httpx

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Department, Entity, EntityRelation, Section, Sector, User, UserRole

Base.metadata.create_all(bind=engine)


async def _kc_token() -> str:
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


async def _ensure_realm(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}", headers=headers)
        if r.status_code == 200:
            return
        r2 = await c.post(
            f"{settings.keycloak_url}/admin/realms",
            headers=headers,
            json={"realm": settings.keycloak_realm, "enabled": True},
        )
        r2.raise_for_status()
        print(f"  Created realm: {settings.keycloak_realm}")


async def _ensure_client(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient() as c:
        r = await c.get(
            f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}/clients",
            headers=headers,
            params={"clientId": settings.keycloak_client_id},
        )
        r.raise_for_status()
        if r.json():
            return
        payload = {
            "clientId": settings.keycloak_client_id,
            "publicClient": True,
            "redirectUris": ["http://localhost:5173/*"],
            "webOrigins": ["http://localhost:5173"],
            "directAccessGrantsEnabled": True,
        }
        r2 = await c.post(
            f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}/clients",
            headers=headers,
            json=payload,
        )
        r2.raise_for_status()
        print(f"  Created client: {settings.keycloak_client_id}")


async def _create_kc_user(token: str, username: str, email: str, claims: dict) -> str | None:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient() as c:
        # Check if exists
        r = await c.get(
            f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}/users",
            headers=headers,
            params={"username": username, "exact": "true"},
        )
        r.raise_for_status()
        existing = r.json()
        if existing:
            return existing[0]["id"]

        payload = {
            "username": username,
            "email": email,
            "firstName": username,
            "lastName": "",
            "enabled": True,
            "credentials": [{"type": "password", "value": "Password1!", "temporary": False}],
            "attributes": {k: [str(v)] for k, v in claims.items() if v is not None},
        }
        r2 = await c.post(
            f"{settings.keycloak_url}/admin/realms/{settings.keycloak_realm}/users",
            headers=headers,
            json=payload,
        )
        r2.raise_for_status()
        location = r2.headers.get("Location", "")
        sub = location.rstrip("/").split("/")[-1]
        return sub


def seed_db(db) -> dict:
    """Seed org structure and entities; return IDs for user creation."""
    ids: dict = {}

    # Sectors
    def get_or_create_sector(name: str) -> Sector:
        s = db.query(Sector).filter_by(name=name).first()
        if not s:
            s = Sector(name=name)
            db.add(s)
            db.flush()
        return s

    gov = get_or_create_sector("Government Services")
    infra = get_or_create_sector("Infrastructure")
    db.commit()

    # Departments
    def get_or_create_dept(name: str, sector_id: int) -> Department:
        d = db.query(Department).filter_by(name=name, sector_id=sector_id).first()
        if not d:
            d = Department(name=name, sector_id=sector_id)
            db.add(d)
            db.flush()
        return d

    strategy = get_or_create_dept("Strategy", gov.id)
    get_or_create_dept("Health Services", gov.id)
    get_or_create_dept("Education Services", gov.id)
    get_or_create_dept("Transport", infra.id)
    get_or_create_dept("Environment", infra.id)
    db.commit()

    # Sections
    def get_or_create_section(name: str, dept_id: int) -> Section:
        s = db.query(Section).filter_by(name=name, department_id=dept_id).first()
        if not s:
            s = Section(name=name, department_id=dept_id)
            db.add(s)
            db.flush()
        return s

    strategic_planning = get_or_create_section("Strategic Planning", strategy.id)
    get_or_create_section("Policy Analysis", strategy.id)
    db.commit()

    # Entities
    def get_or_create_entity(name: str, code: str, intermediate: bool) -> Entity:
        e = db.query(Entity).filter_by(code=code).first()
        if not e:
            e = Entity(name=name, code=code, intermediate_approver_enabled=intermediate)
            db.add(e)
            db.flush()
        return e

    dmt = get_or_create_entity("Dept of Municipalities & Transport", "DMT", True)
    adnoc = get_or_create_entity("Abu Dhabi National Oil Company", "ADNOC", False)
    adek = get_or_create_entity("Dept of Education & Knowledge", "ADEK", True)
    db.commit()

    # Entity relations (all → Strategy)
    for entity in [dmt, adnoc, adek]:
        if not db.query(EntityRelation).filter_by(entity_id=entity.id).first():
            db.add(EntityRelation(entity_id=entity.id, target_department_id=strategy.id))
    db.commit()

    ids["dmt_id"] = dmt.id
    ids["adnoc_id"] = adnoc.id
    ids["adek_id"] = adek.id
    ids["strategy_id"] = strategy.id
    ids["strategic_planning_id"] = strategic_planning.id
    ids["gov_id"] = gov.id
    return ids


async def seed_users(ids: dict, db) -> None:
    try:
        token = await _kc_token()
        await _ensure_realm(token)
        # Refresh token after realm creation
        token = await _kc_token()
        await _ensure_client(token)
        token = await _kc_token()
        use_keycloak = True
    except Exception as e:
        print(f"  [warn] Keycloak not reachable — skipping Keycloak user creation: {e}")
        use_keycloak = False
        token = ""

    users = [
        ("alice", "alice@iacs.local", UserRole.ENTITY_USER,
         {"role": "entity_user", "entity_id": ids["dmt_id"]}),
        ("bob_first", "bob_first@iacs.local", UserRole.FIRST_APPROVER,
         {"role": "first_approver", "entity_id": ids["dmt_id"]}),
        ("carol_mid", "carol_mid@iacs.local", UserRole.INTERMEDIATE_APPROVER,
         {"role": "intermediate_approver", "entity_id": ids["dmt_id"]}),
        ("dave_head", "dave_head@iacs.local", UserRole.ENTITY_HEAD,
         {"role": "entity_head", "entity_id": ids["dmt_id"]}),
        ("dina_dept", "dina_dept@iacs.local", UserRole.DEPARTMENT_HEAD,
         {"role": "department_head", "department_id": ids["strategy_id"]}),
        ("dan_analyst", "dan_analyst@iacs.local", UserRole.DEPARTMENT_ANALYST,
         {"role": "department_analyst", "department_id": ids["strategy_id"]}),
        ("sara_section", "sara_section@iacs.local", UserRole.SECTION_HEAD,
         {"role": "section_head", "section_id": ids["strategic_planning_id"], "department_id": ids["strategy_id"]}),
        ("sam_analyst", "sam_analyst@iacs.local", UserRole.SECTION_ANALYST,
         {"role": "section_analyst", "section_id": ids["strategic_planning_id"]}),
        ("sven_sector", "sven_sector@iacs.local", UserRole.SECTOR_HEAD,
         {"role": "sector_head", "sector_id": ids["gov_id"]}),
        ("admin", "admin@iacs.local", UserRole.ADMIN, {"role": "admin"}),
    ]

    for username, email, role, claims in users:
        kc_sub = f"dev-{username}"
        if use_keycloak:
            result = await _create_kc_user(token, username, email, claims)
            if result:
                kc_sub = result

        db_user = db.query(User).filter_by(email=email).first()
        if not db_user:
            db_user = User(
                keycloak_sub=kc_sub,
                name=username,
                email=email,
                role=role,
                entity_id=claims.get("entity_id"),
                sector_id=claims.get("sector_id"),
                department_id=claims.get("department_id"),
                section_id=claims.get("section_id"),
            )
            db.add(db_user)
        db.commit()
        print(f"  User seeded: {username} ({role.value})")


async def main() -> None:
    db = SessionLocal()
    try:
        print("Seeding org structure and entities...")
        ids = seed_db(db)
        print("Seeding users...")
        await seed_users(ids, db)
        print("Done.")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
