from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_COORDINATOR,
    ROLE_DEPARTMENT_ADMIN,
    ROLE_FACULTY,
    ROLE_SUPER_ADMIN,
    get_current_user,
    record_audit,
    require_roles,
)
from app.database import get_db
from app.models import (
    Faculty,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
    TimeSlot,
    TimetableSlot,
    TimetableVersion,
    User,
    Venue,
)
from app.schemas import GenerateRequest, SlotMoveOrEditIn, VersionStatusIn
from app.services.scheduler_service import generate_timetable
from app.services.validation_service import run_pre_generation_validation, validate_slot_modification

router = APIRouter(prefix="/api/timetables", tags=["Timetable Generation, Editor & Views"])


def _serialize_slot(s: TimetableSlot) -> Dict[str, Any]:
    return {
        "id": s.id,
        "version_id": s.version_id,
        "program_id": s.program_id,
        "program_label": f"{s.program.abbreviation} Sem {s.program.semester} {s.program.section}",
        "department_id": s.program.department_id,
        "department_code": s.program.department.code if s.program.department else "",
        "teaching_scheme_entry_id": s.teaching_scheme_entry_id,
        "subject_code": s.scheme_entry.subject_code,
        "subject_name": s.scheme_entry.subject_name,
        "faculty_id": s.faculty_id,
        "faculty_name": s.faculty.name,
        "faculty_code": s.faculty.faculty_code,
        "venue_id": s.venue_id,
        "venue_code": s.venue.venue_code,
        "venue_name": s.venue.name,
        "building": s.venue.building,
        "floor": s.venue.floor,
        "batch_id": s.batch_id,
        "batch_name": s.batch.batch_name if s.batch else None,
        "day_of_week": s.day_of_week,
        "time_slot_id": s.time_slot_id,
        "start_time": s.start_time,
        "end_time": s.end_time,
        "session_type": s.session_type,
        "duration_slots": s.duration_slots,
        "is_locked": s.is_locked,
        "notes": s.notes,
    }


def _clone_version(db: Session, src: TimetableVersion, user: User, new_name: Optional[str] = None) -> TimetableVersion:
    latest = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.academic_year_id == src.academic_year_id)
        .order_by(TimetableVersion.version_number.desc())
        .first()
    )
    next_no = (latest.version_number + 1) if latest else 1
    clone = TimetableVersion(
        academic_year_id=src.academic_year_id,
        department_id=src.department_id,
        program_id=src.program_id,
        version_number=next_no,
        name=new_name or f"{src.name} (Edit v{next_no})",
        status="Draft",
        optimization_mode=src.optimization_mode,
        parent_version_id=src.id,
        quality_score=src.quality_score,
        solver_stats=src.solver_stats,
        created_by_id=user.id,
        is_locked=False,
    )
    db.add(clone)
    db.flush()
    slot_id_map: Dict[int, int] = {}
    for s in src.slots:
        ns = TimetableSlot(
            version_id=clone.id,
            program_id=s.program_id,
            teaching_scheme_entry_id=s.teaching_scheme_entry_id,
            faculty_id=s.faculty_id,
            venue_id=s.venue_id,
            batch_id=s.batch_id,
            day_of_week=s.day_of_week,
            time_slot_id=s.time_slot_id,
            start_time=s.start_time,
            end_time=s.end_time,
            session_type=s.session_type,
            duration_slots=s.duration_slots,
            is_locked=s.is_locked,
            notes=s.notes,
        )
        db.add(ns)
        db.flush()
        slot_id_map[s.id] = ns.id
    db.commit()
    db.refresh(clone)
    return clone, slot_id_map


@router.get("/pre-validate")
def pre_validate(
    academic_year_id: int,
    department_id: Optional[int] = None,
    program_ids: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_DEPARTMENT_ADMIN, ROLE_COORDINATOR])),
):
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    pid_list = [int(x) for x in program_ids.split(",") if x.strip()] if program_ids else None
    return run_pre_generation_validation(db, academic_year_id, eff_dept, pid_list)


@router.post("/generate")
def generate_timetables(
    payload: GenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_DEPARTMENT_ADMIN, ROLE_COORDINATOR])),
):
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else payload.department_id
    modes = (
        ["workload_balance", "venue_utilization", "student_distribution"]
        if payload.generate_alternatives
        else [payload.optimization_mode]
    )
    results = []
    for mode in modes:
        opt_name = f"{payload.name} - {mode.replace('_', ' ').title()}" if payload.name and payload.generate_alternatives else payload.name
        res = generate_timetable(
            db=db,
            academic_year_id=payload.academic_year_id,
            department_id=eff_dept,
            program_ids=payload.program_ids,
            optimization_mode=mode,
            name=opt_name,
            created_by_id=current_user.id,
            base_version_id=payload.base_version_id,
        )
        results.append(res)
        if not res["success"]:
            # If first fails pre-validation or feasibility, return diagnostic immediately
            return {"success": False, "results": results, "primary": res}

    record_audit(
        db,
        current_user,
        "GENERATE_TIMETABLE",
        "TimetableVersion",
        str(results[0].get("version_id")),
        {"modes": modes, "count": len(results)},
    )
    return {"success": True, "results": results, "primary": results[0]}


@router.get("/versions")
def list_versions(
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(TimetableVersion)
    if academic_year_id:
        q = q.filter(TimetableVersion.academic_year_id == academic_year_id)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter((TimetableVersion.department_id == current_user.department_id) | (TimetableVersion.department_id == None))
    elif department_id:
        q = q.filter((TimetableVersion.department_id == department_id) | (TimetableVersion.department_id == None))

    versions = q.order_by(TimetableVersion.version_number.desc()).all()
    return [
        {
            "id": v.id,
            "academic_year_id": v.academic_year_id,
            "department_id": v.department_id,
            "version_number": v.version_number,
            "name": v.name,
            "status": v.status,
            "optimization_mode": v.optimization_mode,
            "parent_version_id": v.parent_version_id,
            "quality_score": v.quality_score,
            "solver_stats": v.solver_stats,
            "slot_count": len(v.slots),
            "is_locked": v.is_locked,
            "created_at": v.created_at,
            "approved_at": v.approved_at,
            "notes": v.notes,
        }
        for v in versions
    ]


@router.get("/versions/{version_id}/slots")
def get_version_slots(
    version_id: int,
    program_id: Optional[int] = None,
    faculty_id: Optional[int] = None,
    venue_id: Optional[int] = None,
    department_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    batch_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")

    q = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id)
    # Role restriction for Faculty: only see own schedule
    if current_user.role == ROLE_FACULTY:
        if not current_user.faculty_id:
            return {"version": {"id": ver.id, "name": ver.name, "status": ver.status}, "slots": []}
        q = q.filter(TimetableSlot.faculty_id == current_user.faculty_id)
    elif current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        dept_pids = [p.id for p in db.query(Program).filter(Program.department_id == current_user.department_id).all()]
        q = q.filter(TimetableSlot.program_id.in_(dept_pids))
    else:
        if department_id:
            dept_pids = [p.id for p in db.query(Program).filter(Program.department_id == department_id).all()]
            q = q.filter(TimetableSlot.program_id.in_(dept_pids))

    if program_id:
        q = q.filter(TimetableSlot.program_id == program_id)
    if faculty_id:
        q = q.filter(TimetableSlot.faculty_id == faculty_id)
    if venue_id:
        q = q.filter(TimetableSlot.venue_id == venue_id)
    if batch_id:
        q = q.filter(TimetableSlot.batch_id == batch_id)

    slots = q.all()
    if subject_code:
        slots = [s for s in slots if s.scheme_entry.subject_code.lower() == subject_code.lower()]

    return {
        "version": {
            "id": ver.id,
            "name": ver.name,
            "version_number": ver.version_number,
            "status": ver.status,
            "is_locked": ver.is_locked,
            "quality_score": ver.quality_score,
        },
        "slots": [_serialize_slot(s) for s in sorted(slots, key=lambda x: (x.day_of_week, x.start_time))],
    }


@router.post("/versions/{version_id}/slots/{slot_id}/validate")
def validate_edit_slot(
    version_id: int,
    slot_id: int,
    payload: SlotMoveOrEditIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    slot = db.query(TimetableSlot).filter(TimetableSlot.id == slot_id, TimetableSlot.version_id == version_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Timetable slot not found")
    return validate_slot_modification(
        db=db,
        version_id=version_id,
        slot_id=slot_id,
        program_id=slot.program_id,
        scheme_entry_id=payload.teaching_scheme_entry_id or slot.teaching_scheme_entry_id,
        day_of_week=payload.day_of_week or slot.day_of_week,
        time_slot_id=payload.time_slot_id or slot.time_slot_id,
        faculty_id=payload.faculty_id or slot.faculty_id,
        venue_id=payload.venue_id or slot.venue_id,
        batch_id=payload.batch_id if payload.batch_id is not None else slot.batch_id,
    )


@router.put("/versions/{version_id}/slots/{slot_id}")
def edit_or_move_slot(
    version_id: int,
    slot_id: int,
    payload: SlotMoveOrEditIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")

    target_ver = ver
    target_slot_id = slot_id
    new_version_created = False

    # Mandatory Rule (Test 15): Editing an Approved or Published timetable MUST create a new version!
    if ver.status in ("Approved", "Published") or ver.is_locked:
        target_ver, slot_map = _clone_version(db, ver, current_user)
        target_slot_id = slot_map.get(slot_id, slot_id)
        new_version_created = True

    slot = db.query(TimetableSlot).filter(TimetableSlot.id == target_slot_id, TimetableSlot.version_id == target_ver.id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Timetable slot not found")

    new_day = payload.day_of_week or slot.day_of_week
    new_ts_id = payload.time_slot_id or slot.time_slot_id
    new_fac_id = payload.faculty_id or slot.faculty_id
    new_ven_id = payload.venue_id or slot.venue_id
    new_batch_id = payload.batch_id if payload.batch_id is not None else slot.batch_id
    new_scheme_id = payload.teaching_scheme_entry_id or slot.teaching_scheme_entry_id

    # If only toggling lock without changing placement, skip conflict check
    only_lock_toggle = (
        payload.is_locked is not None
        and payload.day_of_week is None
        and payload.time_slot_id is None
        and payload.faculty_id is None
        and payload.venue_id is None
    )

    if not only_lock_toggle:
        check = validate_slot_modification(
            db=db,
            version_id=target_ver.id,
            slot_id=slot.id,
            program_id=slot.program_id,
            scheme_entry_id=new_scheme_id,
            day_of_week=new_day,
            time_slot_id=new_ts_id,
            faculty_id=new_fac_id,
            venue_id=new_ven_id,
            batch_id=new_batch_id,
        )
        if not check["valid"] and not payload.force:
            raise HTTPException(
                status_code=409,
                detail={"message": "Scheduling conflict detected", "hard_conflicts": check["hard_conflicts"], "soft_warnings": check["soft_warnings"]},
            )
        slot.start_time = check["computed_start_time"]
        slot.end_time = check["computed_end_time"]

    slot.day_of_week = new_day
    slot.time_slot_id = new_ts_id
    slot.faculty_id = new_fac_id
    slot.venue_id = new_ven_id
    slot.batch_id = new_batch_id
    slot.teaching_scheme_entry_id = new_scheme_id
    if payload.is_locked is not None:
        slot.is_locked = payload.is_locked
    if payload.notes is not None:
        slot.notes = payload.notes

    db.commit()
    db.refresh(slot)

    record_audit(
        db,
        current_user,
        "EDIT_TIMETABLE_SLOT",
        "TimetableSlot",
        str(slot.id),
        {"version_id": target_ver.id, "new_version_created": new_version_created, "day": slot.day_of_week, "time": f"{slot.start_time}-{slot.end_time}"},
    )

    return {
        "new_version_created": new_version_created,
        "version_id": target_ver.id,
        "version_number": target_ver.version_number,
        "version_status": target_ver.status,
        "slot": _serialize_slot(slot),
    }


@router.put("/versions/{version_id}/status")
def update_version_status(
    version_id: int,
    payload: VersionStatusIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_DEPARTMENT_ADMIN, ROLE_COORDINATOR])),
):
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")

    if payload.status in ("Approved", "Published") and current_user.role not in (ROLE_SUPER_ADMIN, ROLE_DEPARTMENT_ADMIN):
        raise HTTPException(status_code=403, detail="Only Super Admin or Department Admin (HOD) can approve or publish timetables.")

    if ver.status in ("Approved", "Published") and payload.status in ("Draft", "Generated") and not payload.confirm_overwrite:
        raise HTTPException(status_code=400, detail="Cannot revert an approved timetable without confirmation.")

    ver.status = payload.status
    if payload.notes:
        ver.notes = payload.notes
    if payload.status == "Approved":
        ver.approved_by_id = current_user.id
        ver.approved_at = datetime.utcnow()
        ver.is_locked = True
    elif payload.status == "Published":
        ver.is_locked = True
    elif payload.status in ("Draft", "Generated"):
        ver.is_locked = False

    db.commit()
    record_audit(db, current_user, "UPDATE_VERSION_STATUS", "TimetableVersion", str(ver.id), {"status": ver.status})
    return {"id": ver.id, "status": ver.status, "is_locked": ver.is_locked}


@router.post("/versions/{version_id}/clone")
def clone_version_endpoint(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")
    clone, _ = _clone_version(db, ver, current_user, new_name=f"{ver.name} (Copy)")
    return {"id": clone.id, "version_number": clone.version_number, "name": clone.name, "status": clone.status}


@router.get("/versions/compare")
def compare_versions(
    version_a_id: int,
    version_b_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    va = db.query(TimetableVersion).filter(TimetableVersion.id == version_a_id).first()
    vb = db.query(TimetableVersion).filter(TimetableVersion.id == version_b_id).first()
    if not va or not vb:
        raise HTTPException(status_code=404, detail="One or both versions not found")

    def summarize(v: TimetableVersion):
        fac_hours: Dict[str, int] = {}
        for s in v.slots:
            fac_hours[s.faculty.name] = fac_hours.get(s.faculty.name, 0) + s.duration_slots
        return {
            "id": v.id,
            "name": v.name,
            "status": v.status,
            "optimization_mode": v.optimization_mode,
            "quality_score": v.quality_score,
            "total_slots": len(v.slots),
            "venues_used": len({s.venue_id for s in v.slots}),
            "faculty_hours": fac_hours,
        }

    return {"version_a": summarize(va), "version_b": summarize(vb)}
