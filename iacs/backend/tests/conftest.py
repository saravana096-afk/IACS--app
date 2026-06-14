"""
Test configuration. Uses SQLite in-memory and mocks Flowable + email.
Tests authenticate via X-Dev-User header (requires DEV_MODE=true).
"""
from __future__ import annotations

import json
import os
import pytest
from unittest.mock import AsyncMock, patch

os.environ["DATABASE_URL"] = "sqlite:///./test_iacs.db"
os.environ["DEV_MODE"] = "true"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Import after env vars are set
from app.database import Base, get_db
from app.main import create_app
from app.models import Department, Entity, EntityRelation, Section, Sector, User, UserRole

# Use a file-based SQLite so all sessions share state
TEST_DB_PATH = "./test_iacs.db"
test_engine = create_engine(f"sqlite:///{TEST_DB_PATH}", connect_args={"check_same_thread": False})


@event.listens_for(test_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True, scope="session")
def create_tables():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@pytest.fixture
def db(create_tables):
    session = TestSessionLocal()
    yield session
    session.close()
    # Clear all rows between tests
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()


@pytest.fixture
def client(db):
    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with patch("app.main.deploy_bpmn", new_callable=AsyncMock):
        with patch("app.main.Base") as mock_base:
            mock_base.metadata.create_all = lambda **kw: None
            with TestClient(app) as c:
                yield c


@pytest.fixture
def seeded_db(db):
    """Populate minimal org structure + users for workflow tests."""
    gov = Sector(name="Government Services")
    db.add(gov)
    db.flush()

    strategy = Department(name="Strategy", sector_id=gov.id)
    db.add(strategy)
    db.flush()

    sp = Section(name="Strategic Planning", department_id=strategy.id)
    db.add(sp)
    db.flush()

    dmt = Entity(name="DMT", code="DMT", intermediate_approver_enabled=True)
    adnoc = Entity(name="ADNOC", code="ADNOC", intermediate_approver_enabled=False)
    db.add_all([dmt, adnoc])
    db.flush()

    db.add(EntityRelation(entity_id=dmt.id, target_department_id=strategy.id))
    db.add(EntityRelation(entity_id=adnoc.id, target_department_id=strategy.id))
    db.flush()

    users = {
        "alice": User(keycloak_sub="sub-alice", name="alice", email="alice@t.com",
                      role=UserRole.ENTITY_USER, entity_id=dmt.id),
        "bob_first": User(keycloak_sub="sub-bob", name="bob_first", email="bob@t.com",
                          role=UserRole.FIRST_APPROVER, entity_id=dmt.id),
        "carol_mid": User(keycloak_sub="sub-carol", name="carol_mid", email="carol@t.com",
                          role=UserRole.INTERMEDIATE_APPROVER, entity_id=dmt.id),
        "dave_head": User(keycloak_sub="sub-dave", name="dave_head", email="dave@t.com",
                          role=UserRole.ENTITY_HEAD, entity_id=dmt.id),
        "dina_dept": User(keycloak_sub="sub-dina", name="dina_dept", email="dina@t.com",
                          role=UserRole.DEPARTMENT_HEAD, department_id=strategy.id),
        "dan_analyst": User(keycloak_sub="sub-dan", name="dan_analyst", email="dan@t.com",
                            role=UserRole.DEPARTMENT_ANALYST, department_id=strategy.id),
        "sara_section": User(keycloak_sub="sub-sara", name="sara_section", email="sara@t.com",
                             role=UserRole.SECTION_HEAD, section_id=sp.id, department_id=strategy.id),
        "sam_analyst": User(keycloak_sub="sub-sam", name="sam_analyst", email="sam@t.com",
                            role=UserRole.SECTION_ANALYST, section_id=sp.id),
        "sven_sector": User(keycloak_sub="sub-sven", name="sven_sector", email="sven@t.com",
                            role=UserRole.SECTOR_HEAD, sector_id=gov.id),
    }
    for u in users.values():
        db.add(u)
    db.commit()

    return {
        "users": users,
        "dmt": dmt,
        "adnoc": adnoc,
        "strategy": strategy,
        "sp": sp,
        "gov": gov,
    }


def dev_user(username: str, role: str, **claims) -> dict:
    return {"X-Dev-User": json.dumps({
        "sub": f"sub-{username}",
        "name": username,
        "email": f"{username}@t.com",
        "role": role,
        **claims,
    })}
