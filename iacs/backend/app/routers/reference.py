from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Department, Entity, Section, Sector
from app.schemas import DepartmentOut, EntityOut, SectionOut, SectorOut

router = APIRouter()


@router.get("/entities", response_model=list[EntityOut])
async def ref_entities(_=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Entity).filter_by(is_active=True).all()


@router.get("/sectors", response_model=list[SectorOut])
async def ref_sectors(_=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Sector).all()


@router.get("/departments", response_model=list[DepartmentOut])
async def ref_departments(_=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Department).all()


@router.get("/sections", response_model=list[SectionOut])
async def ref_sections(_=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Section).all()
