import math
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from app.models import (
    Faculty,
    FacultySubjectAllocation,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
)


def calculate_even_batches(
    total_students: int,
    max_batch_size: int,
    prefix: str = "Batch",
    use_numbers: bool = False,
) -> List[Dict]:
    """
    Distribute total_students evenly across minimum required batches/blocks without exceeding max_batch_size.
    Example: 85 students, max 30 -> 3 batches: [29, 28, 28].
    Example: 120 students, max 60 -> 2 blocks: [60, 60] (Block 1, Block 2).
    """
    if total_students <= 0:
        return []
    if max_batch_size <= 0:
        max_batch_size = total_students

    num_batches = math.ceil(total_students / max_batch_size)
    base_count, remainder = divmod(total_students, num_batches)
    batches = []
    for idx in range(num_batches):
        count = base_count + (1 if idx < remainder else 0)
        suffix = str(idx + 1) if use_numbers else (chr(ord("A") + idx) if idx < 26 else f"B{idx + 1}")
        batches.append(
            {
                "batch_name": f"{prefix} {suffix}",
                "student_count": count,
                "max_batch_size": max_batch_size,
            }
        )
    return batches


def requires_batch_bifurcation(
    scheme: TeachingSchemeEntry,
    max_lab_batch_size: int = 30,
    max_classroom_size: int = 80,
) -> bool:
    """
    Determine whether a subject requires batch bifurcation based on subject type,
    practical flags, student strength, and capacity limits.
    """
    if scheme.practical_batch_required and scheme.weekly_practical_hours > 0:
        return True
    if scheme.weekly_practical_hours > 0 and scheme.student_strength > max_lab_batch_size:
        return True
    if not scheme.theory_for_full_section and scheme.student_strength > max_classroom_size:
        return True
    return False


def pick_faculty_distribution_for_blocks(
    faculties: List[Faculty],
    num_blocks: int,
) -> List[Optional[int]]:
    """
    Distribute num_blocks fairly across the faculties allocated to take lectures for that
    program and subject, weighting Full-Time (1.0) vs Part-Time (0.5) so blocks are balanced.
    """
    if not faculties or num_blocks <= 0:
        return [None] * num_blocks

    assigned_counts = {f.id: 0 for f in faculties}
    weights = {f.id: (1.0 if f.employment_type == "Full-Time" else 0.5) for f in faculties}
    result: List[Optional[int]] = []
    for _ in range(num_blocks):
        chosen = min(faculties, key=lambda f: (assigned_counts[f.id] / weights[f.id], assigned_counts[f.id]))
        assigned_counts[chosen.id] += 1
        result.append(chosen.id)
    return result


def generate_and_save_batches(
    db: Session,
    program_id: int,
    teaching_scheme_entry_id: Optional[int],
    total_students: int,
    max_batch_size: int,
    force_bifurcation: bool = False,
    group_kind: str = "practical_batch",
    auto_assign_faculty: bool = True,
) -> List[StudentBatch]:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise ValueError(f"Program {program_id} not found")

    scheme = None
    if teaching_scheme_entry_id:
        scheme = (
            db.query(TeachingSchemeEntry)
            .filter(TeachingSchemeEntry.id == teaching_scheme_entry_id)
            .first()
        )
        if not scheme:
            raise ValueError(f"Teaching scheme entry {teaching_scheme_entry_id} not found")
        if group_kind == "practical_batch" and not force_bifurcation and not requires_batch_bifurcation(scheme, max_batch_size):
            db.query(StudentBatch).filter(
                StudentBatch.program_id == program_id,
                StudentBatch.teaching_scheme_entry_id == teaching_scheme_entry_id,
                StudentBatch.group_kind == "practical_batch",
            ).delete()
            db.commit()
            return []

    db.query(StudentBatch).filter(
        StudentBatch.program_id == program_id,
        StudentBatch.teaching_scheme_entry_id == teaching_scheme_entry_id,
        StudentBatch.group_kind == group_kind,
    ).delete()

    is_block = group_kind == "theory_block"
    computed = calculate_even_batches(
        total_students,
        max_batch_size,
        prefix="Block" if is_block else "Batch",
        use_numbers=is_block,
    )

    assigned_fac_ids: List[Optional[int]] = [None] * len(computed)
    if auto_assign_faculty and scheme and computed:
        allocs = (
            db.query(FacultySubjectAllocation)
            .filter(FacultySubjectAllocation.teaching_scheme_entry_id == scheme.id)
            .order_by(FacultySubjectAllocation.is_primary.desc(), FacultySubjectAllocation.id)
            .all()
        )
        if is_block:
            eligible = [
                a.faculty for a in allocs
                if a.faculty and a.faculty.is_active and a.subject_type in ("Theory", "Both", "Tutorial", "Project")
            ]
        else:
            eligible = [
                a.faculty for a in allocs
                if a.faculty and a.faculty.is_active and a.subject_type in ("Practical", "Both")
            ]
        if not eligible:
            eligible = [a.faculty for a in allocs if a.faculty and a.faculty.is_active]
        assigned_fac_ids = pick_faculty_distribution_for_blocks(eligible, len(computed))

    if is_block and scheme:
        scheme.theory_for_full_section = len(computed) <= 1

    created: List[StudentBatch] = []
    for idx, b in enumerate(computed):
        row = StudentBatch(
            program_id=program_id,
            teaching_scheme_entry_id=teaching_scheme_entry_id,
            group_kind=group_kind,
            batch_name=b["batch_name"],
            student_count=b["student_count"],
            max_batch_size=b["max_batch_size"],
            assigned_faculty_id=assigned_fac_ids[idx],
            is_manual_override=False,
        )
        db.add(row)
        created.append(row)
    db.commit()
    for row in created:
        db.refresh(row)
    return created


def generate_program_theory_blocks(
    db: Session,
    program_id: int,
    max_block_size: int,
    auto_assign_faculty: bool = True,
) -> Dict:
    """
    Bifurcate all theory subjects in a program into Blocks according to program student strength
    and distribute those Blocks across the faculties taking lectures in each subject.
    """
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise ValueError(f"Program {program_id} not found")

    program.max_theory_block_size = max_block_size
    schemes = (
        db.query(TeachingSchemeEntry)
        .filter(TeachingSchemeEntry.program_id == program_id)
        .order_by(TeachingSchemeEntry.subject_code)
        .all()
    )
    results = []
    for s in schemes:
        if (s.weekly_theory_lectures or 0) <= 0:
            continue
        strength = s.student_strength or program.student_strength
        blocks = generate_and_save_batches(
            db=db,
            program_id=program_id,
            teaching_scheme_entry_id=s.id,
            total_students=strength,
            max_batch_size=max_block_size,
            force_bifurcation=True,
            group_kind="theory_block",
            auto_assign_faculty=auto_assign_faculty,
        )
        results.append({
            "subject_code": s.subject_code,
            "subject_name": s.subject_name,
            "blocks": [
                {
                    "id": b.id,
                    "batch_name": b.batch_name,
                    "student_count": b.student_count,
                    "assigned_faculty_id": b.assigned_faculty_id,
                    "assigned_faculty_name": b.assigned_faculty.name if b.assigned_faculty else "Unassigned",
                }
                for b in blocks
            ],
        })
    db.commit()
    return {
        "program_id": program_id,
        "program_label": f"{program.abbreviation} Sem {program.semester} {program.section}",
        "student_strength": program.student_strength,
        "max_block_size": max_block_size,
        "subjects": results,
    }
