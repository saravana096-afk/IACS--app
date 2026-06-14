from __future__ import annotations

import asyncio
from typing import Optional

import aiosmtplib
from email.mime.text import MIMEText
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CaseHistory, CaseStage, Notification, User, UserRole


def record_history(
    db: Session,
    case_id: int,
    stage_to: CaseStage,
    action: str,
    performed_by: int,
    stage_from: Optional[CaseStage] = None,
    comment: Optional[str] = None,
) -> None:
    row = CaseHistory(
        case_id=case_id,
        stage_from=stage_from,
        stage_to=stage_to,
        action=action,
        performed_by=performed_by,
        comment=comment,
    )
    db.add(row)
    db.commit()


def notify_in_app(db: Session, user_ids: list[int], case_id: int, message: str) -> None:
    for uid in user_ids:
        db.add(Notification(user_id=uid, case_id=case_id, message=message))
    db.commit()


def notify_email(
    background_tasks: BackgroundTasks,
    recipients: list[str],
    subject: str,
    body: str,
) -> None:
    if not recipients:
        return
    background_tasks.add_task(_send_email, recipients, subject, body)


async def _send_email(recipients: list[str], subject: str, body: str) -> None:
    msg = MIMEText(body, "plain")
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from
    msg["To"] = ", ".join(recipients)
    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
        )
    except Exception:
        pass  # Email is best-effort; don't fail the request


def entity_user_ids(db: Session, entity_id: int) -> list[int]:
    rows = (
        db.query(User.id)
        .filter(User.entity_id == entity_id)
        .all()
    )
    return [r.id for r in rows]


def entity_user_emails(db: Session, entity_id: int) -> list[str]:
    rows = (
        db.query(User.email)
        .filter(User.entity_id == entity_id)
        .all()
    )
    return [r.email for r in rows]


def org_unit_user_ids(db: Session, role: UserRole, **kwargs) -> list[int]:
    q = db.query(User.id).filter(User.role == role)
    for attr, val in kwargs.items():
        q = q.filter(getattr(User, attr) == val)
    return [r.id for r in q.all()]


def org_unit_user_emails(db: Session, role: UserRole, **kwargs) -> list[str]:
    q = db.query(User.email).filter(User.role == role)
    for attr, val in kwargs.items():
        q = q.filter(getattr(User, attr) == val)
    return [r.email for r in q.all()]
