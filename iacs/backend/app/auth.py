"""
JWT validation via Keycloak JWKS.
Dev mode: pass X-Dev-User header with JSON claims instead of a real JWT.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, UserRole

_bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    sub: str
    name: str
    email: str
    role: UserRole
    entity_id: Optional[int] = None
    sector_id: Optional[int] = None
    department_id: Optional[int] = None
    section_id: Optional[int] = None
    db_id: Optional[int] = None


def _parse_claims(payload: dict) -> CurrentUser:
    role_str = payload.get("role")
    if not role_str:
        raise HTTPException(status_code=403, detail="JWT missing role claim")
    try:
        role = UserRole(role_str)
    except ValueError:
        raise HTTPException(status_code=403, detail=f"Unknown role: {role_str}")

    def _int(v) -> Optional[int]:
        try:
            return int(v) if v is not None else None
        except (ValueError, TypeError):
            return None

    return CurrentUser(
        sub=payload["sub"],
        name=payload.get("name", payload.get("preferred_username", "")),
        email=payload.get("email", ""),
        role=role,
        entity_id=_int(payload.get("entity_id")),
        sector_id=_int(payload.get("sector_id")),
        department_id=_int(payload.get("department_id")),
        section_id=_int(payload.get("section_id")),
    )


def _upsert_user(user: CurrentUser, db: Session) -> User:
    db_user = db.query(User).filter_by(keycloak_sub=user.sub).first()
    if db_user:
        db_user.name = user.name
        db_user.email = user.email
        db_user.role = user.role
        db_user.entity_id = user.entity_id
        db_user.sector_id = user.sector_id
        db_user.department_id = user.department_id
        db_user.section_id = user.section_id
    else:
        db_user = User(
            keycloak_sub=user.sub,
            name=user.name,
            email=user.email,
            role=user.role,
            entity_id=user.entity_id,
            sector_id=user.sector_id,
            department_id=user.department_id,
            section_id=user.section_id,
        )
        db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def _validate_jwt_token(token: str) -> dict:
    """Validate a real RS256 JWT from Keycloak. Lazy-imports jwt/cryptography."""
    try:
        import jwt as _jwt
        from jwt import PyJWKClient
    except Exception as e:
        raise HTTPException(status_code=501, detail=f"JWT library unavailable: {e}")

    url = f"{settings.keycloak_url}/realms/{settings.keycloak_realm}/protocol/openid-connect/certs"
    try:
        client = PyJWKClient(url, cache_jwk_set=True, lifespan=360)
        signing_key = client.get_signing_key_from_jwt(token)
        return _jwt.decode(token, signing_key.key, algorithms=["RS256"], options={"verify_aud": False})
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    x_dev_user: Optional[str] = Header(default=None, alias="X-Dev-User"),
    db: Session = Depends(get_db),
) -> CurrentUser:
    # Dev bypass — guarded by dev_mode flag
    if settings.dev_mode and x_dev_user:
        try:
            payload = json.loads(x_dev_user)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid X-Dev-User JSON")
        user = _parse_claims(payload)
        db_user = _upsert_user(user, db)
        user.db_id = db_user.id
        return user

    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = _validate_jwt_token(credentials.credentials)
    user = _parse_claims(payload)
    db_user = _upsert_user(user, db)
    user.db_id = db_user.id
    return user


def require_roles(*roles: UserRole):
    async def _dep(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return current_user
    return _dep
