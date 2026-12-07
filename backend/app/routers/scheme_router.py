from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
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
    Faculty,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
    TeachingSchemeUpload,
    TimetableSlot,
    User,
)
from app.schemas import (
    BatchGenerationIn,
    BatchUpdateIn,
    BlockFacultyAssignIn,
    ProgramBlockBifurcationIn,
    ReferenceSchemeCommitIn,
    TeachingSchemeEntryIn,
)
from app.services.batch_service import (
    generate_and_save_batches,
    generate_program_theory_blocks,
    requires_batch_bifurcation,
)
from app.services.reference_scheme_service import (
    commit_reference_teaching_scheme,
    save_and_inspect_reference_workbook,
)

router = APIRouter(prefix="/api/schemes", tags=["Teaching Schemes & Batches"])


@router.get("")
def list_teaching_schemes(
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    program_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(TeachingSchemeEntry)
    if academic_year_id:
        q = q.filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
    if current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id:
        q = q.filter(TeachingSchemeEntry.department_id == current_user.department_id)
    elif department_id:
        q = q.filter(TeachingSchemeEntry.department_id == department_id)
    if program_id:
        q = q.filter(TeachingSchemeEntry.program_id == program_id)

    entries = q.order_by(TeachingSchemeEntry.program_id, TeachingSchemeEntry.subject_code).all()
    return [
        {
            "id": e.id,
            "academic_year_id": e.academic_year_id,
            "academic_year_label": e.academic_year.label if e.academic_year else "",
            "department_id": e.department_id,
            "department_code": e.department.code if e.department else "",
            "department_name": e.department.name if e.department else "",
            "program_id": e.program_id,
            "program_abbreviation": e.program.abbreviation if e.program else "",
            "semester": e.program.semester if e.program else 1,
            "program_label": f"{e.program.abbreviation} Sem {e.program.semester} {e.program.section}",
            "sr_no": getattr(e, "sr_no", None),
            "subject_code": e.subject_code,
            "subject_name": e.subject_name,
            "short_name": getattr(e, "short_name", None),
            "category": getattr(e, "category", None),
            "subject_type": e.subject_type,
            "weekly_theory_lectures": e.weekly_theory_lectures,
            "weekly_tutorials": getattr(e, "weekly_tutorials", 0) or 0,
            "weekly_practical_hours": e.weekly_practical_hours,
            "contact_hours": getattr(e, "contact_hours", 0.0) or 0.0,
            "credits": getattr(e, "credits", 0.0) or 0.0,
            "cie_theory": getattr(e, "cie_theory", 0.0) or 0.0,
            "cie_practical": getattr(e, "cie_practical", 0.0) or 0.0,
            "ese_theory": getattr(e, "ese_theory", 0.0) or 0.0,
            "ese_practical": getattr(e, "ese_practical", 0.0) or 0.0,
            "total_marks": getattr(e, "total_marks", 0.0) or 0.0,
            "is_elective_group": bool(getattr(e, "is_elective_group", False)),
            "upload_id": getattr(e, "upload_id", None),
            "formula_warnings": getattr(e, "formula_warnings", None) or [],
            "created_by": getattr(e, "created_by", None),
            "updated_by": getattr(e, "updated_by", None),
            "updated_at": getattr(e, "updated_at", None),
            "practical_batch_required": e.practical_batch_required,
            "lecture_duration_mins": e.lecture_duration_mins,
            "practical_duration_mins": e.practical_duration_mins,
            "practical_slots_per_session": e.practical_slots_per_session,
            "student_strength": e.student_strength,
            "venue_type_required": e.venue_type_required,
            "required_capacity": e.required_capacity,
            "theory_for_full_section": e.theory_for_full_section,
            "allow_combined_batches": e.allow_combined_batches,
            "allow_parallel_batches": e.allow_parallel_batches,
            "allow_multi_faculty_batches": e.allow_multi_faculty_batches,
            "allow_practical_in_classroom": e.allow_practical_in_classroom,
            "practical_workload_unit": e.practical_workload_unit,
            "allocated_faculty": [
                {"allocation_id": a.id, "faculty_id": a.faculty_id, "name": a.faculty.name, "type": a.subject_type}
                for a in e.allocations
            ],
            "batches": [
                {
                    "id": b.id,
                    "group_kind": getattr(b, "group_kind", "practical_batch"),
                    "batch_name": b.batch_name,
                    "student_count": b.student_count,
                    "max_batch_size": b.max_batch_size,
                    "assigned_faculty_id": getattr(b, "assigned_faculty_id", None),
                    "assigned_faculty_name": b.assigned_faculty.name if getattr(b, "assigned_faculty", None) else None,
                    "is_manual_override": b.is_manual_override,
                }
                for b in e.batches
            ],
        }
        for e in entries
    ]


@router.get("/summary")
def get_teaching_scheme_summary(
    academic_year_id: int,
    program_id: Optional[int] = None,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
    if program_id:
        q = q.filter(TeachingSchemeEntry.program_id == program_id)
    if department_id:
        q = q.filter(TeachingSchemeEntry.department_id == department_id)
    entries = q.all()

    total_theory = sum(e.weekly_theory_lectures or 0 for e in entries)
    total_prac_hours = sum(e.weekly_practical_hours or 0 for e in entries)
    lab_subjects = [e.subject_code for e in entries if (e.weekly_practical_hours or 0) > 0]
    unallocated = [e.subject_code for e in entries if not e.allocations]
    batch_subjects = [e.subject_code for e in entries if requires_batch_bifurcation(e)]
    total_prac_slots = sum(
        (e.weekly_practical_hours or 0) * (len([b for b in e.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]) if [b for b in e.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"] and not e.allow_combined_batches else 1)
        for e in entries
    )

    return {
        "total_subjects": len(entries),
        "total_weekly_theory_lectures": total_theory,
        "total_weekly_practical_hours": total_prac_hours,
        "total_required_weekly_slots": total_theory + total_prac_slots,
        "lab_required_subjects": lab_subjects,
        "batch_bifurcation_subjects": batch_subjects,
        "subjects_missing_faculty": unallocated,
    }


@router.post("")
def create_scheme_entry(
    payload: TeachingSchemeEntryIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    exists = (
        db.query(TeachingSchemeEntry)
        .filter(
            TeachingSchemeEntry.academic_year_id == payload.academic_year_id,
            TeachingSchemeEntry.program_id == payload.program_id,
            TeachingSchemeEntry.subject_code == payload.subject_code,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Subject code already exists in this program & academic year")
    entry = TeachingSchemeEntry(**payload.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    if entry.practical_batch_required and entry.weekly_practical_hours > 0:
        generate_and_save_batches(db, entry.program_id, entry.id, entry.student_strength, 30)
    return entry


@router.put("/{entry_id}")
def update_scheme_entry(
    entry_id: int,
    payload: TeachingSchemeEntryIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    entry = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Teaching scheme entry not found")
    old_l = entry.weekly_theory_lectures
    old_p = entry.weekly_practical_hours
    for k, v in payload.model_dump().items():
        setattr(entry, k, v)
    entry.updated_by = current_user.username
    db.commit()
    db.refresh(entry)
    tt_refs = db.query(TimetableSlot).filter(TimetableSlot.teaching_scheme_entry_id == entry_id).count()
    needs_regen = tt_refs > 0 and (old_l != entry.weekly_theory_lectures or old_p != entry.weekly_practical_hours)
    record_audit(db, current_user, "UPDATE_SUBJECT", "TeachingSchemeEntry", str(entry.id), {"subject_code": entry.subject_code, "needs_regeneration": needs_regen})
    return {"id": entry.id, "subject_code": entry.subject_code, "timetable_needs_regeneration": needs_regen}


@router.delete("/{entry_id}")
def delete_scheme_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    entry = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Teaching scheme entry not found")
    tt_cnt = db.query(TimetableSlot).filter(TimetableSlot.teaching_scheme_entry_id == entry_id).count()
    if tt_cnt > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete subject '{entry.subject_code}': {tt_cnt} timetable slots reference it. Remove from active timetables first.",
        )
    scode = entry.subject_code
    db.delete(entry)
    db.commit()
    record_audit(db, current_user, "DELETE_SUBJECT", "TeachingSchemeEntry", str(entry_id), {"subject_code": scode})
    return {"deleted": True}


# --- Student Strength, Block & Batch Management ---
@router.get("/batches")
def list_batches(
    program_id: Optional[int] = None,
    group_kind: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(StudentBatch)
    if program_id:
        q = q.filter(StudentBatch.program_id == program_id)
    if group_kind:
        q = q.filter(StudentBatch.group_kind == group_kind)
    return [
        {
            "id": b.id,
            "program_id": b.program_id,
            "program_label": f"{b.program.abbreviation} Sem {b.program.semester} {b.program.section}",
            "teaching_scheme_entry_id": b.teaching_scheme_entry_id,
            "subject_code": b.scheme_entry.subject_code if b.scheme_entry else None,
            "subject_name": b.scheme_entry.subject_name if b.scheme_entry else "Program-Wide",
            "group_kind": getattr(b, "group_kind", "practical_batch"),
            "batch_name": b.batch_name,
            "student_count": b.student_count,
            "max_batch_size": b.max_batch_size,
            "assigned_faculty_id": getattr(b, "assigned_faculty_id", None),
            "assigned_faculty_name": b.assigned_faculty.name if getattr(b, "assigned_faculty", None) else None,
            "is_manual_override": b.is_manual_override,
        }
        for b in q.order_by(StudentBatch.program_id, StudentBatch.group_kind, StudentBatch.teaching_scheme_entry_id, StudentBatch.batch_name).all()
    ]


@router.post("/batches/generate")
def generate_batches(
    payload: BatchGenerationIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    batches = generate_and_save_batches(
        db,
        program_id=payload.program_id,
        teaching_scheme_entry_id=payload.teaching_scheme_entry_id,
        total_students=payload.total_students,
        max_batch_size=payload.max_batch_size,
        force_bifurcation=payload.force_bifurcation,
        group_kind=payload.group_kind,
        auto_assign_faculty=payload.auto_assign_faculty,
    )
    return [
        {
            "id": b.id,
            "group_kind": getattr(b, "group_kind", "practical_batch"),
            "batch_name": b.batch_name,
            "student_count": b.student_count,
            "max_batch_size": b.max_batch_size,
            "assigned_faculty_id": getattr(b, "assigned_faculty_id", None),
            "assigned_faculty_name": b.assigned_faculty.name if getattr(b, "assigned_faculty", None) else None,
        }
        for b in batches
    ]


@router.post("/blocks/generate-program")
def generate_program_blocks(
    payload: ProgramBlockBifurcationIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    try:
        return generate_program_theory_blocks(
            db=db,
            program_id=payload.program_id,
            max_block_size=payload.max_block_size,
            auto_assign_faculty=payload.auto_assign_faculty,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/blocks/{block_id}/assign-faculty")
def assign_faculty_to_block(
    block_id: int,
    payload: BlockFacultyAssignIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    block = db.query(StudentBatch).filter(StudentBatch.id == block_id).first()
    if not block:
        raise HTTPException(status_code=404, detail="Block/Batch not found")
    if payload.assigned_faculty_id:
        fac = db.query(Faculty).filter(Faculty.id == payload.assigned_faculty_id).first()
        if not fac:
            raise HTTPException(status_code=404, detail="Faculty not found")
    block.assigned_faculty_id = payload.assigned_faculty_id
    block.is_manual_override = True
    db.commit()
    db.refresh(block)
    return {
        "id": block.id,
        "batch_name": block.batch_name,
        "assigned_faculty_id": block.assigned_faculty_id,
        "assigned_faculty_name": block.assigned_faculty.name if block.assigned_faculty else None,
    }


@router.delete("/blocks/{block_id}")
def delete_block(
    block_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    block = db.query(StudentBatch).filter(StudentBatch.id == block_id).first()
    if not block:
        raise HTTPException(status_code=404, detail="Block/Batch not found")
    scheme = block.scheme_entry
    group_kind = getattr(block, "group_kind", "practical_batch")
    db.delete(block)
    db.flush()
    if scheme and group_kind == "theory_block":
        remaining = [b for b in scheme.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
        if len(remaining) <= 1:
            scheme.theory_for_full_section = True
    db.commit()
    return {"deleted": True}


@router.put("/batches/{program_id}/manual")
def manually_update_batches(
    program_id: int,
    payload: BatchUpdateIn,
    teaching_scheme_entry_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    prog = db.query(Program).filter(Program.id == program_id).first()
    if not prog:
        raise HTTPException(status_code=404, detail="Program not found")
    db.query(StudentBatch).filter(
        StudentBatch.program_id == program_id,
        StudentBatch.teaching_scheme_entry_id == teaching_scheme_entry_id,
        StudentBatch.group_kind == payload.group_kind,
    ).delete()
    created = []
    for item in payload.batches:
        b = StudentBatch(
            program_id=program_id,
            teaching_scheme_entry_id=teaching_scheme_entry_id,
            group_kind=payload.group_kind,
            batch_name=item["batch_name"],
            student_count=int(item["student_count"]),
            max_batch_size=int(item.get("max_batch_size", item["student_count"])),
            assigned_faculty_id=item.get("assigned_faculty_id"),
            is_manual_override=True,
        )
        db.add(b)
        created.append(b)
    db.commit()
    return [{"id": b.id, "batch_name": b.batch_name, "student_count": b.student_count} for b in created]


@router.put("/batches/{batch_id}")
def update_single_batch_or_block(
    batch_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    b = db.query(StudentBatch).filter(StudentBatch.id == batch_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Batch/Block not found")
    if "batch_name" in payload:
        b.batch_name = str(payload["batch_name"])
    if "student_count" in payload:
        b.student_count = int(payload["student_count"])
    if "max_batch_size" in payload:
        b.max_batch_size = int(payload["max_batch_size"])
    if "assigned_faculty_id" in payload:
        b.assigned_faculty_id = payload["assigned_faculty_id"] or None
    b.is_manual_override = True
    db.commit()
    db.refresh(b)
    record_audit(db, current_user, "UPDATE_BATCH", "StudentBatch", str(b.id), payload)
    return {"id": b.id, "batch_name": b.batch_name, "student_count": b.student_count, "max_batch_size": b.max_batch_size}


# --- Module 2 & 3: Reference Teaching Scheme Excel Upload & Dashboard ---
@router.post("/reference/inspect")
async def inspect_reference_teaching_scheme(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    content = await file.read()
    try:
        return save_and_inspect_reference_workbook(file.filename or "teaching_scheme.xlsx", content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse teaching scheme workbook: {exc}")


@router.post("/reference/commit")
def commit_reference_teaching_scheme_endpoint(
    payload: ReferenceSchemeCommitIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    try:
        return commit_reference_teaching_scheme(
            db=db,
            upload_token=payload.upload_token,
            academic_year_id=payload.academic_year_id,
            department_id=payload.department_id,
            program_abbreviation=payload.program_abbreviation,
            program_name=payload.program_name,
            degree_level=payload.degree_level,
            worksheet_name=payload.worksheet_name,
            replace_existing=payload.replace_existing,
            include_tutorials_in_theory=payload.include_tutorials_in_theory,
            practical_slots_per_session=payload.practical_slots_per_session,
            default_student_strength=payload.default_student_strength,
            edited_subjects=payload.subjects,
            current_user=current_user,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/reference/uploads")
def list_reference_uploads(
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(TeachingSchemeUpload)
    if academic_year_id:
        q = q.filter(TeachingSchemeUpload.academic_year_id == academic_year_id)
    if department_id:
        q = q.filter(TeachingSchemeUpload.department_id == department_id)
    return [
        {
            "id": u.id,
            "academic_year_id": u.academic_year_id,
            "department_id": u.department_id,
            "program_abbreviation": u.program_abbreviation,
            "university_name": u.university_name,
            "college_name": u.college_name,
            "department_label": u.department_label,
            "program_label": u.program_label,
            "effective_from": u.effective_from,
            "worksheet_name": u.worksheet_name,
            "original_filename": u.original_filename,
            "uploaded_by": u.uploaded_by,
            "uploaded_at": u.uploaded_at,
            "summary": u.summary_json,
        }
        for u in q.order_by(TeachingSchemeUpload.uploaded_at.desc()).all()
    ]


@router.get("/reference/uploads/{upload_id}/download")
def download_reference_upload(
    upload_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    u = db.query(TeachingSchemeUpload).filter(TeachingSchemeUpload.id == upload_id).first()
    if not u or not Path(u.file_path).exists():
        raise HTTPException(status_code=404, detail="Original uploaded file not found")
    return FileResponse(path=u.file_path, filename=u.original_filename)


@router.get("/dashboard")
def get_teaching_scheme_dashboard(
    academic_year_id: int,
    department_id: Optional[int] = None,
    program_abbreviation: Optional[str] = None,
    semester: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    if eff_dept:
        q = q.filter(TeachingSchemeEntry.department_id == eff_dept)
    entries = q.all()

    if program_abbreviation:
        entries = [e for e in entries if e.program and e.program.abbreviation == program_abbreviation]
    if semester:
        entries = [e for e in entries if e.program and e.program.semester == semester]

    total_lectures = sum(e.weekly_theory_lectures or 0 for e in entries)
    total_tutorials = sum(getattr(e, "weekly_tutorials", 0) or 0 for e in entries)
    total_practicals = sum(e.weekly_practical_hours or 0 for e in entries)
    total_contact = round(sum(getattr(e, "contact_hours", 0.0) or 0.0 for e in entries), 1)
    total_credits = round(sum(getattr(e, "credits", 0.0) or 0.0 for e in entries), 1)

    semesters_avail = sorted({e.program.semester for e in entries if e.program})
    programs_avail = sorted({e.program.abbreviation for e in entries if e.program})

    return {
        "total_subjects": len(entries),
        "total_lecture_requirements": total_lectures,
        "total_tutorial_requirements": total_tutorials,
        "total_practical_requirements": total_practicals,
        "total_contact_hours": total_contact,
        "total_credits": total_credits,
        "available_semesters": semesters_avail,
        "available_programs": programs_avail,
    }
