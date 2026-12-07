from typing import Any, Dict, List, Optional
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
from app.models import (
    AcademicYear,
    Department,
    FacultyShift,
    Program,
    SystemSetting,
    TimeSlot,
    TimeSlotTemplate,
    TimetableSlot,
    TimetableVersion,
    User,
    Venue,
    VenueBlock,
)
from app.schemas import (
    AcademicYearIn,
    DepartmentIn,
    FacultyShiftIn,
    ProgramIn,
    TimeSlotTemplateIn,
    VenueBlockIn,
    VenueIn,
)

router = APIRouter(prefix="/api/master", tags=["Master Data & Configuration"])


# --- Academic Years ---
@router.get("/academic-years")
def list_academic_years(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [
        {"id": y.id, "label": y.label, "start_date": y.start_date, "end_date": y.end_date, "is_active": y.is_active}
        for y in db.query(AcademicYear).order_by(AcademicYear.id.desc()).all()
    ]


@router.post("/academic-years")
def create_academic_year(
    payload: AcademicYearIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    if db.query(AcademicYear).filter(AcademicYear.label == payload.label).first():
        raise HTTPException(status_code=400, detail="Academic year already exists")
    if payload.is_active:
        db.query(AcademicYear).update({"is_active": False})
    ay = AcademicYear(**payload.model_dump())
    db.add(ay)
    db.commit()
    db.refresh(ay)
    record_audit(db, current_user, "CREATE_ACADEMIC_YEAR", "AcademicYear", str(ay.id), {"label": ay.label})
    return ay


@router.put("/academic-years/{ay_id}/activate")
def activate_academic_year(
    ay_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    ay = db.query(AcademicYear).filter(AcademicYear.id == ay_id).first()
    if not ay:
        raise HTTPException(status_code=404, detail="Academic year not found")
    db.query(AcademicYear).update({"is_active": False})
    ay.is_active = True
    db.commit()
    return {"id": ay.id, "label": ay.label, "is_active": True}


# --- Departments ---
@router.get("/departments")
def list_departments(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = db.query(Department)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter(Department.id == current_user.department_id)
    return [{"id": d.id, "code": d.code, "name": d.name, "description": d.description, "is_active": d.is_active} for d in q.all()]


@router.post("/departments")
def create_department(
    payload: DepartmentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


# --- Faculty Shifts ---
@router.get("/shifts")
def list_shifts(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [
        {"id": s.id, "name": s.name, "start_time": s.start_time, "end_time": s.end_time, "description": s.description, "is_active": s.is_active}
        for s in db.query(FacultyShift).order_by(FacultyShift.start_time).all()
    ]


@router.post("/shifts")
def create_shift(
    payload: FacultyShiftIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    s = FacultyShift(**payload.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/shifts/{shift_id}")
def update_shift(
    shift_id: int,
    payload: FacultyShiftIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    s = db.query(FacultyShift).filter(FacultyShift.id == shift_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shift not found")
    for k, v in payload.model_dump().items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/shifts/{shift_id}")
def delete_shift(
    shift_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    s = db.query(FacultyShift).filter(FacultyShift.id == shift_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shift not found")
    db.delete(s)
    db.commit()
    return {"deleted": True}


# --- Time Slot Templates & Lecture/Lab Timings ---
@router.get("/time-templates")
def list_time_templates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    templates = db.query(TimeSlotTemplate).order_by(TimeSlotTemplate.id).all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "degree_level": t.degree_level,
            "academic_window": t.academic_window,
            "start_time": t.start_time,
            "end_time": t.end_time,
            "days_per_week": t.days_per_week,
            "working_days": t.working_days,
            "consecutive_lectures_allowed": t.consecutive_lectures_allowed,
            "practical_multi_slot_allowed": t.practical_multi_slot_allowed,
            "is_default": t.is_default,
            "slots": [
                {
                    "id": sl.id,
                    "slot_order": sl.slot_order,
                    "label": sl.label,
                    "start_time": sl.start_time,
                    "end_time": sl.end_time,
                    "slot_type": sl.slot_type,
                    "duration_minutes": sl.duration_minutes,
                }
                for sl in sorted(t.slots, key=lambda x: x.slot_order)
            ],
        }
        for t in templates
    ]


@router.post("/time-templates")
def create_time_template(
    payload: TimeSlotTemplateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    data = payload.model_dump(exclude={"slots"})
    tmpl = TimeSlotTemplate(**data)
    db.add(tmpl)
    db.flush()
    for sl in payload.slots:
        db.add(TimeSlot(template_id=tmpl.id, **sl.model_dump()))
    db.commit()
    db.refresh(tmpl)
    return {"id": tmpl.id, "name": tmpl.name}


@router.put("/time-templates/{template_id}")
def update_time_template(
    template_id: int,
    payload: TimeSlotTemplateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.id == template_id).first()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Time slot template not found")
    for k, v in payload.model_dump(exclude={"slots"}).items():
        setattr(tmpl, k, v)
    if payload.slots:
        db.query(TimeSlot).filter(TimeSlot.template_id == tmpl.id).delete()
        for sl in payload.slots:
            db.add(TimeSlot(template_id=tmpl.id, **sl.model_dump()))
    db.commit()
    return {"id": tmpl.id, "updated": True}


# --- Programs ---
@router.get("/programs")
def list_programs(
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Program)
    if academic_year_id:
        q = q.filter(Program.academic_year_id == academic_year_id)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter(Program.department_id == current_user.department_id)
    elif department_id:
        q = q.filter(Program.department_id == department_id)

    return [
        {
            "id": p.id,
            "department_id": p.department_id,
            "department_name": p.department.name if p.department else "",
            "academic_year_id": p.academic_year_id,
            "academic_year_label": p.academic_year.label if p.academic_year else "",
            "name": p.name,
            "abbreviation": p.abbreviation,
            "degree_level": p.degree_level,
            "semester": p.semester,
            "section": p.section,
            "student_strength": p.student_strength,
            "max_theory_block_size": getattr(p, "max_theory_block_size", 60),
            "teaching_days": p.teaching_days,
            "time_slot_template_id": p.time_slot_template_id,
            "academic_window": p.time_slot_template.academic_window if p.time_slot_template else "Unassigned",
            "is_active": p.is_active,
        }
        for p in q.order_by(Program.department_id, Program.abbreviation, Program.semester).all()
    ]


@router.post("/programs")
def create_program(
    payload: ProgramIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    p = Program(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    record_audit(db, current_user, "CREATE_PROGRAM", "Program", str(p.id), {"name": p.name, "sem": p.semester})
    return p


@router.put("/programs/{program_id}")
def update_program(
    program_id: int,
    payload: ProgramIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    p = db.query(Program).filter(Program.id == program_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    for k, v in payload.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/programs/{program_id}")
def delete_program(
    program_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    p = db.query(Program).filter(Program.id == program_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    db.delete(p)
    db.commit()
    return {"deleted": True}


# --- Venues & Floor-Wise Occupancy ---
@router.get("/venues")
def list_venues(
    building: Optional[str] = None,
    floor: Optional[str] = None,
    venue_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Venue)
    if building:
        q = q.filter(Venue.building == building)
    if floor:
        q = q.filter(Venue.floor == floor)
    if venue_type:
        q = q.filter(Venue.venue_type == venue_type)
    return [
        {
            "id": v.id,
            "venue_code": v.venue_code,
            "name": v.name,
            "building": v.building,
            "block": v.block,
            "floor": v.floor,
            "department_id": v.department_id,
            "department_name": v.department.name if v.department else "Shared (University-Wide)",
            "venue_type": v.venue_type,
            "seating_capacity": v.seating_capacity,
            "computer_capacity": v.computer_capacity,
            "available_days": v.available_days,
            "available_start_time": v.available_start_time,
            "available_end_time": v.available_end_time,
            "facilities": v.facilities,
            "sharing_permitted": v.sharing_permitted,
            "status": v.status,
            "is_active": v.is_active,
            "blocks": [
                {"id": b.id, "day_of_week": b.day_of_week, "start_time": b.start_time, "end_time": b.end_time, "reason": b.reason, "status": b.status}
                for b in v.blocks
            ],
        }
        for v in q.order_by(Venue.building, Venue.floor, Venue.venue_code).all()
    ]


@router.post("/venues")
def create_venue(
    payload: VenueIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    if db.query(Venue).filter(Venue.venue_code == payload.venue_code).first():
        raise HTTPException(status_code=400, detail="Venue code already exists")
    v = Venue(**payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


@router.put("/venues/{venue_id}")
def update_venue(
    venue_id: int,
    payload: VenueIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    v = db.query(Venue).filter(Venue.id == venue_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Venue not found")
    for k, val in payload.model_dump().items():
        setattr(v, k, val)
    db.commit()
    db.refresh(v)
    return v


@router.post("/venues/{venue_id}/blocks")
def add_venue_block(
    venue_id: int,
    payload: VenueBlockIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    v = db.query(Venue).filter(Venue.id == venue_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Venue not found")
    b = VenueBlock(venue_id=venue_id, **payload.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


@router.delete("/venues/blocks/{block_id}")
def delete_venue_block(
    block_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    b = db.query(VenueBlock).filter(VenueBlock.id == block_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Block not found")
    db.delete(b)
    db.commit()
    return {"deleted": True}


@router.get("/venues/floor-occupancy")
def get_floor_wise_occupancy(
    version_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    day_of_week: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns Building -> Floor -> Venue occupancy details for View 1 (Floor-Wise) and View 2 (Venue-Wise).
    """
    ver = None
    if version_id:
        ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    else:
        q = db.query(TimetableVersion)
        if academic_year_id:
            q = q.filter(TimetableVersion.academic_year_id == academic_year_id)
        ver = q.order_by(TimetableVersion.id.desc()).first()

    slots = ver.slots if ver else []
    if day_of_week:
        slots = [s for s in slots if s.day_of_week == day_of_week]

    venues = db.query(Venue).order_by(Venue.building, Venue.floor, Venue.venue_code).all()
    hierarchy: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}

    for v in venues:
        v_slots = [s for s in slots if s.venue_id == v.id]
        occupied_hours = sum(s.duration_slots for s in v_slots)
        if v.status == "Maintenance":
            occ_indicator = "Maintenance"
        elif v.status == "Unavailable" or not v.is_active:
            occ_indicator = "Unavailable"
        elif occupied_hours > 0:
            occ_indicator = "Partially Occupied" if (v.sharing_permitted and occupied_hours < 25) else "Occupied"
        else:
            occ_indicator = "Available"

        v_info = {
            "venue_id": v.id,
            "venue_code": v.venue_code,
            "name": v.name,
            "building": v.building,
            "block": v.block,
            "floor": v.floor,
            "venue_type": v.venue_type,
            "seating_capacity": v.seating_capacity,
            "computer_capacity": v.computer_capacity,
            "status": v.status,
            "occupancy_indicator": occ_indicator,
            "occupied_sessions": len(v_slots),
            "occupied_hours": occupied_hours,
            "utilization_pct": round(min(100.0, (occupied_hours / 30.0) * 100.0), 1),
            "blocks": [
                {"day": b.day_of_week, "start": b.start_time, "end": b.end_time, "reason": b.reason, "status": b.status}
                for b in v.blocks
            ],
            "schedule": [
                {
                    "slot_id": s.id,
                    "day": s.day_of_week,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "program": f"{s.program.abbreviation} Sem {s.program.semester} {s.program.section}",
                    "semester": s.program.semester,
                    "department": s.program.department.code if s.program.department else "",
                    "subject_code": s.scheme_entry.subject_code,
                    "subject_name": s.scheme_entry.subject_name,
                    "session_type": s.session_type,
                    "batch": s.batch.batch_name if s.batch else None,
                    "faculty": s.faculty.name,
                }
                for s in sorted(v_slots, key=lambda x: (x.day_of_week, x.start_time))
            ],
        }
        hierarchy.setdefault(v.building, {}).setdefault(v.floor, []).append(v_info)

    return {
        "version_id": ver.id if ver else None,
        "version_name": ver.name if ver else None,
        "buildings": hierarchy,
    }


# --- System Settings ---
@router.get("/settings")
def get_settings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return {s.key: {"value": s.value, "description": s.description} for s in db.query(SystemSetting).all()}


@router.put("/settings")
def update_settings(
    updates: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    for k, v in updates.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(SystemSetting(key=k, value=v))
    db.commit()
    record_audit(db, current_user, "UPDATE_SETTINGS", "SystemSetting", "global", updates)
    return {"updated": True}
