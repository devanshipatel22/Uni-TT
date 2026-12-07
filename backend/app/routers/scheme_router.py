from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_COORDINATOR,
    ROLE_DEPARTMENT_ADMIN,
    ROLE_SUPER_ADMIN,
    get_current_user,
    require_roles,
)
from app.database import get_db
from app.models import Faculty, Program, StudentBatch, TeachingSchemeEntry, User
from app.schemas import (
    BatchGenerationIn,
    BatchUpdateIn,
    BlockFacultyAssignIn,
    ProgramBlockBifurcationIn,
    TeachingSchemeEntryIn,
)
from app.services.batch_service import (
    generate_and_save_batches,
    generate_program_theory_blocks,
    requires_batch_bifurcation,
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
            "department_id": e.department_id,
            "department_code": e.department.code if e.department else "",
            "program_id": e.program_id,
            "program_label": f"{e.program.abbreviation} Sem {e.program.semester} {e.program.section}",
            "subject_code": e.subject_code,
            "subject_name": e.subject_name,
            "subject_type": e.subject_type,
            "weekly_theory_lectures": e.weekly_theory_lectures,
            "weekly_practical_hours": e.weekly_practical_hours,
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
    for k, v in payload.model_dump().items():
        setattr(entry, k, v)
    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/{entry_id}")
def delete_scheme_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN])),
):
    entry = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Teaching scheme entry not found")
    db.delete(entry)
    db.commit()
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
