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
    Faculty,
    FacultyShift,
    Program,
    StudentBatch,
    SystemSetting,
    TeachingSchemeEntry,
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
    TimeSlotItem,
    TimeSlotTemplateIn,
    VenueBlockIn,
    VenueIn,
)
from app.services.batch_service import generate_and_save_batches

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
    db.refresh(ay)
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
def list_departments(include_inactive: bool = True, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = db.query(Department)
    if not include_inactive:
        q = q.filter(Department.is_active == True)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter(Department.id == current_user.department_id)
    return [
        {
            "id": d.id,
            "code": d.code,
            "name": d.name,
            "head_name": getattr(d, "head_name", None),
            "description": d.description,
            "is_active": d.is_active,
        }
        for d in q.order_by(Department.id).all()
    ]


@router.post("/departments")
def create_department(
    payload: DepartmentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    if db.query(Department).filter((Department.code == payload.code) | (Department.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Department code or name already exists")
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    record_audit(db, current_user, "CREATE_DEPARTMENT", "Department", str(dept.id), payload.model_dump())
    db.refresh(dept)
    return dept


@router.put("/departments/{dept_id}")
def update_department(
    dept_id: int,
    payload: DepartmentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    dup = db.query(Department).filter(
        Department.id != dept_id,
        ((Department.code == payload.code) | (Department.name == payload.name)),
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail="Another department already uses this code or name")
    old = {"code": dept.code, "name": dept.name, "head_name": getattr(dept, "head_name", None), "is_active": dept.is_active}
    for k, v in payload.model_dump().items():
        setattr(dept, k, v)
    db.commit()
    db.refresh(dept)
    record_audit(db, current_user, "UPDATE_DEPARTMENT", "Department", str(dept.id), {"old": old, "new": payload.model_dump()})
    db.refresh(dept)
    return dept


@router.delete("/departments/{dept_id}")
def delete_department(
    dept_id: int,
    soft_deactivate: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    prog_cnt = db.query(Program).filter(Program.department_id == dept_id).count()
    fac_cnt = db.query(Faculty).filter(Faculty.department_id == dept_id).count()
    sch_cnt = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.department_id == dept_id).count()
    if (prog_cnt + fac_cnt + sch_cnt) > 0:
        if soft_deactivate:
            dept.is_active = False
            db.commit()
            record_audit(db, current_user, "DEACTIVATE_DEPARTMENT", "Department", str(dept_id), {"name": dept.name})
            return {"deactivated": True, "deleted": False}
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete department '{dept.name}': {prog_cnt} programs, {fac_cnt} faculty, and {sch_cnt} subjects depend on it. Deactivate instead.",
        )
    db.delete(dept)
    db.commit()
    record_audit(db, current_user, "DELETE_DEPARTMENT", "Department", str(dept_id), {"name": dept.name})
    return {"deleted": True}


# --- Faculty Shifts ---
@router.get("/shifts")
def list_shifts(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [
        {
            "id": s.id,
            "name": s.name,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "working_days": getattr(s, "working_days", None) or ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
            "description": s.description,
            "is_active": s.is_active,
        }
        for s in db.query(FacultyShift).order_by(FacultyShift.start_time).all()
    ]


@router.post("/shifts")
def create_shift(
    payload: FacultyShiftIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    if db.query(FacultyShift).filter(FacultyShift.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Shift name already exists")
    s = FacultyShift(**payload.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    record_audit(db, current_user, "CREATE_SHIFT", "FacultyShift", str(s.id), payload.model_dump())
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
    record_audit(db, current_user, "UPDATE_SHIFT", "FacultyShift", str(s.id), payload.model_dump())
    db.refresh(s)
    return s


@router.delete("/shifts/{shift_id}")
def delete_shift(
    shift_id: int,
    soft_deactivate: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    s = db.query(FacultyShift).filter(FacultyShift.id == shift_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shift not found")
    fac_cnt = db.query(Faculty).filter(Faculty.shift_id == shift_id).count()
    if fac_cnt > 0:
        if soft_deactivate:
            s.is_active = False
            db.commit()
            record_audit(db, current_user, "DEACTIVATE_SHIFT", "FacultyShift", str(shift_id), {"name": s.name})
            return {"deactivated": True, "deleted": False}
        raise HTTPException(status_code=409, detail=f"Cannot delete shift '{s.name}': {fac_cnt} faculty members are assigned to it. Deactivate or reassign faculty first.")
    db.delete(s)
    db.commit()
    record_audit(db, current_user, "DELETE_SHIFT", "FacultyShift", str(shift_id), {"name": s.name})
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
    record_audit(db, current_user, "UPDATE_TIME_TEMPLATE", "TimeSlotTemplate", str(tmpl.id), {"name": tmpl.name})
    return {"id": tmpl.id, "updated": True}


@router.post("/time-templates/{template_id}/slots")
def add_time_slot_to_template(
    template_id: int,
    payload: TimeSlotItem,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.id == template_id).first()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Time slot template not found")
    sl = TimeSlot(template_id=template_id, **payload.model_dump())
    db.add(sl)
    db.commit()
    db.refresh(sl)
    record_audit(db, current_user, "ADD_TIME_SLOT", "TimeSlot", str(sl.id), payload.model_dump())
    db.refresh(sl)
    return sl


@router.put("/time-templates/slots/{slot_id}")
def update_time_slot(
    slot_id: int,
    payload: TimeSlotItem,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    sl = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not sl:
        raise HTTPException(status_code=404, detail="Time slot not found")
    for k, v in payload.model_dump().items():
        setattr(sl, k, v)
    db.commit()
    db.refresh(sl)
    record_audit(db, current_user, "UPDATE_TIME_SLOT", "TimeSlot", str(sl.id), payload.model_dump())
    db.refresh(sl)
    return sl


@router.delete("/time-templates/slots/{slot_id}")
def delete_time_slot(
    slot_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    sl = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not sl:
        raise HTTPException(status_code=404, detail="Time slot not found")
    used = db.query(TimetableSlot).filter(TimetableSlot.time_slot_id == slot_id).count()
    if used > 0:
        raise HTTPException(status_code=409, detail=f"Cannot delete time slot: {used} timetable sessions reference it.")
    db.delete(sl)
    db.commit()
    record_audit(db, current_user, "DELETE_TIME_SLOT", "TimeSlot", str(slot_id), {})
    return {"deleted": True}


@router.delete("/time-templates/{template_id}")
def delete_time_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.id == template_id).first()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Time slot template not found")
    prog_cnt = db.query(Program).filter(Program.time_slot_template_id == template_id).count()
    if prog_cnt > 0:
        raise HTTPException(status_code=409, detail=f"Cannot delete timing template: {prog_cnt} programs use it.")
    db.delete(tmpl)
    db.commit()
    return {"deleted": True}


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
    db.refresh(p)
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
    old_strength = p.student_strength
    old_block_cap = getattr(p, "max_theory_block_size", 60)
    for k, v in payload.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)

    # Dynamic Data Synchronization (Module 4): recalculate batches/blocks if strength or block size changed
    batches_recalculated = 0
    if p.student_strength != old_strength or getattr(p, "max_theory_block_size", 60) != old_block_cap:
        schemes = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.program_id == p.id).all()
        for s in schemes:
            s.student_strength = p.student_strength
            s.required_capacity = p.student_strength
            if s.weekly_practical_hours > 0 and p.student_strength > 30:
                s.practical_batch_required = True
                generate_and_save_batches(db, p.id, s.id, p.student_strength, 30, group_kind="practical_batch")
                batches_recalculated += 1
            existing_blocks = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
            if existing_blocks:
                generate_and_save_batches(db, p.id, s.id, p.student_strength, getattr(p, "max_theory_block_size", 60), force_bifurcation=True, group_kind="theory_block")
                batches_recalculated += 1
        db.commit()

    record_audit(db, current_user, "UPDATE_PROGRAM", "Program", str(p.id), {"name": p.name, "strength": p.student_strength, "batches_recalculated": batches_recalculated})
    return {
        "id": p.id,
        "name": p.name,
        "student_strength": p.student_strength,
        "batches_recalculated": batches_recalculated,
    }


@router.delete("/programs/{program_id}")
def delete_program(
    program_id: int,
    soft_deactivate: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    p = db.query(Program).filter(Program.id == program_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    sch_cnt = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.program_id == program_id).count()
    tt_cnt = db.query(TimetableSlot).filter(TimetableSlot.program_id == program_id).count()
    if (sch_cnt + tt_cnt) > 0:
        if soft_deactivate:
            p.is_active = False
            db.commit()
            record_audit(db, current_user, "DEACTIVATE_PROGRAM", "Program", str(program_id), {"name": p.name})
            return {"deactivated": True, "deleted": False}
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete '{p.abbreviation} Sem {p.semester}': {sch_cnt} teaching scheme subjects and {tt_cnt} timetable slots depend on it. Deactivate instead.",
        )
    db.delete(p)
    db.commit()
    record_audit(db, current_user, "DELETE_PROGRAM", "Program", str(program_id), {"name": p.name})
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
    dup = db.query(Venue).filter(Venue.id != venue_id, Venue.venue_code == payload.venue_code).first()
    if dup:
        raise HTTPException(status_code=400, detail="Another venue already uses this Venue ID")
    for k, val in payload.model_dump().items():
        setattr(v, k, val)
    db.commit()
    db.refresh(v)
    record_audit(db, current_user, "UPDATE_VENUE", "Venue", str(v.id), {"venue_code": v.venue_code, "seating_capacity": v.seating_capacity})
    db.refresh(v)
    return v


@router.delete("/venues/{venue_id}")
def delete_venue(
    venue_id: int,
    soft_deactivate: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    v = db.query(Venue).filter(Venue.id == venue_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Venue not found")
    tt_cnt = db.query(TimetableSlot).filter(TimetableSlot.venue_id == venue_id).count()
    if tt_cnt > 0:
        if soft_deactivate:
            v.is_active = False
            v.status = "Unavailable"
            db.commit()
            record_audit(db, current_user, "DEACTIVATE_VENUE", "Venue", str(venue_id), {"venue_code": v.venue_code})
            return {"deactivated": True, "deleted": False}
        raise HTTPException(status_code=409, detail=f"Cannot delete venue '{v.venue_code}': {tt_cnt} timetable slots reference it. Deactivate or mark Unavailable instead.")
    db.delete(v)
    db.commit()
    record_audit(db, current_user, "DELETE_VENUE", "Venue", str(venue_id), {"venue_code": v.venue_code})
    return {"deleted": True}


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
