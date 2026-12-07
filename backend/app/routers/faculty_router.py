from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_COORDINATOR,
    ROLE_DEPARTMENT_ADMIN,
    ROLE_SUPER_ADMIN,
    get_current_user,
    record_audit,
    require_roles,
)
from app.database import get_db
from app.models import Faculty, FacultySubjectAllocation, TimetableSlot, User
from app.schemas import FacultyAllocationIn, FacultyIn
from app.services.workload_service import calculate_workload_targets

router = APIRouter(prefix="/api/faculty", tags=["Faculty & Workload"])


@router.get("")
def list_faculty(
    department_id: Optional[int] = None,
    employment_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Faculty)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter(Faculty.department_id == current_user.department_id)
    elif department_id:
        q = q.filter(Faculty.department_id == department_id)
    if employment_type:
        q = q.filter(Faculty.employment_type == employment_type)

    return [
        {
            "id": f.id,
            "faculty_code": f.faculty_code,
            "name": f.name,
            "email": f.email,
            "department_id": f.department_id,
            "department_name": f.department.name if f.department else "",
            "designation": f.designation,
            "employment_type": f.employment_type,
            "shift_id": f.shift_id,
            "shift_name": f.shift.name if f.shift else "Unassigned",
            "shift_window": f"{f.shift.start_time}-{f.shift.end_time}" if f.shift else "",
            "working_days": f.working_days,
            "available_slots": f.available_slots,
            "preferred_slots": f.preferred_slots,
            "unavailable_slots": f.unavailable_slots,
            "max_weekly_hours": f.max_weekly_hours,
            "min_weekly_hours": f.min_weekly_hours,
            "is_active": f.is_active,
        }
        for f in q.order_by(Faculty.department_id, Faculty.faculty_code).all()
    ]


@router.post("")
def create_faculty(
    payload: FacultyIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    if db.query(Faculty).filter(Faculty.faculty_code == payload.faculty_code).first():
        raise HTTPException(status_code=400, detail="Faculty ID already exists")
    f = Faculty(**payload.model_dump())
    db.add(f)
    db.commit()
    db.refresh(f)
    record_audit(db, current_user, "CREATE_FACULTY", "Faculty", str(f.id), {"faculty_code": f.faculty_code})
    db.refresh(f)
    return f


@router.put("/{faculty_id}")
def update_faculty(
    faculty_id: int,
    payload: FacultyIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    f = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Faculty not found")
    dup = db.query(Faculty).filter(Faculty.id != faculty_id, Faculty.faculty_code == payload.faculty_code).first()
    if dup:
        raise HTTPException(status_code=400, detail="Another faculty member already uses this Faculty ID")
    old = {"faculty_code": f.faculty_code, "name": f.name, "department_id": f.department_id, "shift_id": f.shift_id}
    for k, v in payload.model_dump().items():
        setattr(f, k, v)
    db.commit()
    db.refresh(f)
    record_audit(db, current_user, "UPDATE_FACULTY", "Faculty", str(f.id), {"old": old, "new": {"faculty_code": f.faculty_code, "name": f.name, "department_id": f.department_id, "shift_id": f.shift_id}})
    db.refresh(f)
    return f


@router.delete("/{faculty_id}")
def delete_faculty(
    faculty_id: int,
    soft_deactivate: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    f = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Faculty not found")
    tt_cnt = db.query(TimetableSlot).filter(TimetableSlot.faculty_id == faculty_id).count()
    alloc_cnt = db.query(FacultySubjectAllocation).filter(FacultySubjectAllocation.faculty_id == faculty_id).count()
    if (tt_cnt + alloc_cnt) > 0:
        if soft_deactivate:
            f.is_active = False
            db.commit()
            record_audit(db, current_user, "DEACTIVATE_FACULTY", "Faculty", str(faculty_id), {"name": f.name})
            return {"deactivated": True, "deleted": False}
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete faculty '{f.name}': {alloc_cnt} subject allocations and {tt_cnt} timetable slots depend on this faculty. Deactivate instead.",
        )
    db.delete(f)
    db.commit()
    record_audit(db, current_user, "DELETE_FACULTY", "Faculty", str(faculty_id), {"name": f.name})
    return {"deleted": True}


# --- Faculty Subject Allocations ---
@router.get("/allocations")
def list_allocations(
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    faculty_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(FacultySubjectAllocation)
    if academic_year_id:
        q = q.filter(FacultySubjectAllocation.academic_year_id == academic_year_id)
    if faculty_id:
        q = q.filter(FacultySubjectAllocation.faculty_id == faculty_id)
    rows = []
    for a in q.all():
        if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
            if a.faculty.department_id != current_user.department_id and a.scheme_entry.department_id != current_user.department_id:
                continue
        elif department_id:
            if a.faculty.department_id != department_id and a.scheme_entry.department_id != department_id:
                continue
        rows.append({
            "id": a.id,
            "academic_year_id": a.academic_year_id,
            "faculty_id": a.faculty_id,
            "faculty_code": a.faculty.faculty_code,
            "faculty_name": a.faculty.name,
            "faculty_dept": a.faculty.department.code if a.faculty.department else "",
            "employment_type": a.faculty.employment_type,
            "teaching_scheme_entry_id": a.teaching_scheme_entry_id,
            "subject_code": a.scheme_entry.subject_code,
            "subject_name": a.scheme_entry.subject_name,
            "program_id": a.scheme_entry.program_id,
            "program_label": f"{a.scheme_entry.program.abbreviation} Sem {a.scheme_entry.program.semester} {a.scheme_entry.program.section}",
            "subject_type": a.subject_type,
            "assigned_weekly_lectures": a.assigned_weekly_lectures,
            "is_primary": a.is_primary,
        })
    return rows


@router.post("/allocations")
def create_allocation(
    payload: FacultyAllocationIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    exists = (
        db.query(FacultySubjectAllocation)
        .filter(
            FacultySubjectAllocation.faculty_id == payload.faculty_id,
            FacultySubjectAllocation.teaching_scheme_entry_id == payload.teaching_scheme_entry_id,
            FacultySubjectAllocation.subject_type == payload.subject_type,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Allocation already exists")
    alloc = FacultySubjectAllocation(**payload.model_dump())
    db.add(alloc)
    db.commit()
    db.refresh(alloc)
    return alloc


@router.put("/allocations/{alloc_id}")
def update_allocation(
    alloc_id: int,
    payload: FacultyAllocationIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    alloc = db.query(FacultySubjectAllocation).filter(FacultySubjectAllocation.id == alloc_id).first()
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
    dup = (
        db.query(FacultySubjectAllocation)
        .filter(
            FacultySubjectAllocation.id != alloc_id,
            FacultySubjectAllocation.faculty_id == payload.faculty_id,
            FacultySubjectAllocation.teaching_scheme_entry_id == payload.teaching_scheme_entry_id,
            FacultySubjectAllocation.subject_type == payload.subject_type,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail="Duplicate faculty subject allocation")
    for k, v in payload.model_dump().items():
        setattr(alloc, k, v)
    db.commit()
    db.refresh(alloc)
    record_audit(db, current_user, "UPDATE_ALLOCATION", "FacultySubjectAllocation", str(alloc.id), payload.model_dump())
    db.refresh(alloc)
    return alloc


@router.delete("/allocations/{alloc_id}")
def delete_allocation(
    alloc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    alloc = db.query(FacultySubjectAllocation).filter(FacultySubjectAllocation.id == alloc_id).first()
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
    db.delete(alloc)
    db.commit()
    return {"deleted": True}


# --- Workload Distribution Engine Dashboard ---
@router.get("/workload")
def get_workload_dashboard(
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    return calculate_workload_targets(db, academic_year_id, eff_dept, version_id)
