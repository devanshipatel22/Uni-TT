from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from app.models import (
    Faculty,
    FacultySubjectAllocation,
    SystemSetting,
    TeachingSchemeEntry,
    TimetableSlot,
    TimetableVersion,
)


def get_workload_settings(db: Session) -> Dict[str, float]:
    defaults = {
        "full_time_unit": 1.0,
        "part_time_unit": 0.5,
        "practical_count_mode": "actual_hours",  # or "slot_unit"
        "default_max_weekly_hours": 18.0,
        "default_min_weekly_hours": 6.0,
        "max_consecutive_lectures": 3,
    }
    rows = db.query(SystemSetting).all()
    for r in rows:
        if r.key in defaults:
            defaults[r.key] = r.value
    return defaults


def compute_scheme_total_units(
    scheme: TeachingSchemeEntry,
    practical_count_mode: str = "actual_hours",
    num_batches: int = 1,
    num_theory_blocks: int = 1,
) -> Dict[str, float]:
    theory_units = float((scheme.weekly_theory_lectures or 0) + (getattr(scheme, "weekly_tutorials", 0) or 0)) * max(1, num_theory_blocks)
    practical_sessions = 0
    if scheme.weekly_practical_hours and scheme.weekly_practical_hours > 0:
        slots_per_session = max(1, scheme.practical_slots_per_session or 2)
        # How many practical sessions per batch per week
        practical_sessions = max(1, round(scheme.weekly_practical_hours / slots_per_session))

    batch_multiplier = num_batches if (scheme.practical_batch_required and not scheme.allow_combined_batches) else 1
    total_practical_hours = float(scheme.weekly_practical_hours or 0) * batch_multiplier

    if practical_count_mode == "slot_unit":
        practical_units = total_practical_hours * float(scheme.practical_workload_unit or 1.0)
    else:
        practical_units = total_practical_hours

    return {
        "theory_units": theory_units,
        "practical_units": practical_units,
        "practical_sessions_total": practical_sessions * batch_multiplier,
        "total_units": theory_units + practical_units,
    }


def calculate_workload_targets(
    db: Session,
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
) -> Dict:
    """
    Calculate relative workload targets (Full-Time = 1.0, Part-Time = 0.5)
    across eligible allocated faculty, and compare against actual scheduled slots
    (if version_id is provided) or allocated subject load.
    """
    cfg = get_workload_settings(db)
    ft_weight = float(cfg["full_time_unit"])
    pt_weight = float(cfg["part_time_unit"])
    practical_mode = str(cfg["practical_count_mode"])

    fac_query = db.query(Faculty).filter(Faculty.is_active == True)
    if department_id:
        fac_query = fac_query.filter(Faculty.department_id == department_id)
    faculties = fac_query.order_by(Faculty.id).all()

    scheme_query = db.query(TeachingSchemeEntry).filter(
        TeachingSchemeEntry.academic_year_id == academic_year_id
    )
    if department_id:
        scheme_query = scheme_query.filter(TeachingSchemeEntry.department_id == department_id)
    schemes = scheme_query.all()

    # Calculate total demand hours across schemes
    total_demand_units = 0.0
    scheme_demands: Dict[int, Dict[str, float]] = {}
    for s in schemes:
        prac_batches = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]
        theory_blocks = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
        num_batches = len(prac_batches) if prac_batches else 1
        num_blocks = len(theory_blocks) if (not s.theory_for_full_section and theory_blocks) else 1
        demand = compute_scheme_total_units(s, practical_mode, num_batches, num_blocks)
        scheme_demands[s.id] = demand
        total_demand_units += demand["total_units"]

    # Map allocations per faculty
    allocations = (
        db.query(FacultySubjectAllocation)
        .filter(FacultySubjectAllocation.academic_year_id == academic_year_id)
        .all()
    )
    fac_alloc_map: Dict[int, List[FacultySubjectAllocation]] = {}
    for a in allocations:
        fac_alloc_map.setdefault(a.faculty_id, []).append(a)

    # Active allocated faculty weight pool
    eligible_faculties = [f for f in faculties if fac_alloc_map.get(f.id)]
    pool_for_ratio = eligible_faculties if eligible_faculties else faculties

    total_weight = sum(
        ft_weight if f.employment_type == "Full-Time" else pt_weight
        for f in pool_for_ratio
    )
    unit_hours_per_weight = (total_demand_units / total_weight) if total_weight > 0 else 0.0

    # Actual scheduled slots from version (or latest generated/approved version)
    actual_slots: List[TimetableSlot] = []
    if version_id:
        actual_slots = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id).all()
    else:
        latest_ver = (
            db.query(TimetableVersion)
            .filter(TimetableVersion.academic_year_id == academic_year_id)
            .order_by(TimetableVersion.id.desc())
            .first()
        )
        if latest_ver:
            actual_slots = db.query(TimetableSlot).filter(TimetableSlot.version_id == latest_ver.id).all()

    slots_by_faculty: Dict[int, List[TimetableSlot]] = {}
    for sl in actual_slots:
        slots_by_faculty.setdefault(sl.faculty_id, []).append(sl)

    rows = []
    imbalances = []
    for f in faculties:
        weight = ft_weight if f.employment_type == "Full-Time" else pt_weight
        is_allocated = bool(fac_alloc_map.get(f.id))
        raw_target = round(unit_hours_per_weight * weight, 2) if is_allocated else 0.0
        # Cap target by max_weekly_hours if configured
        target_hours = min(raw_target, float(f.max_weekly_hours or 18.0)) if raw_target > 0 else 0.0

        f_slots = slots_by_faculty.get(f.id, [])
        theory_count = sum(1 for sl in f_slots if sl.session_type in ("Theory", "Tutorial", "Project"))
        practical_sessions = sum(1 for sl in f_slots if sl.session_type == "Practical")
        practical_hours = sum(sl.duration_slots for sl in f_slots if sl.session_type == "Practical")
        actual_hours = float(theory_count + practical_hours)

        # Also estimate maximum achievable hours from allocated subjects
        max_allocatable = 0.0
        for a in fac_alloc_map.get(f.id, []):
            d = scheme_demands.get(a.teaching_scheme_entry_id)
            if d:
                max_allocatable += d["total_units"]

        diff = round(actual_hours - target_hours, 2)
        util_pct = round((actual_hours / target_hours) * 100.0, 1) if target_hours > 0 else 0.0

        if actual_hours > float(f.max_weekly_hours or 18.0):
            status = "Overloaded"
        elif target_hours > 0 and actual_hours < target_hours * 0.75:
            status = "Underloaded"
        elif target_hours > 0 and actual_hours > target_hours * 1.25:
            status = "Overloaded"
        else:
            status = "Balanced"

        if is_allocated and max_allocatable < target_hours * 0.7:
            imbalances.append(
                {
                    "faculty_id": f.id,
                    "faculty_name": f.name,
                    "reason": f"Allocated subjects total {max_allocatable:.1f}h, below proportional target {target_hours:.1f}h. Assign more subjects to balance.",
                }
            )

        rows.append(
            {
                "faculty_id": f.id,
                "faculty_code": f.faculty_code,
                "faculty_name": f.name,
                "department_id": f.department_id,
                "department_name": f.department.name if f.department else "",
                "employment_type": f.employment_type,
                "relative_weight": weight,
                "target_workload": target_hours,
                "actual_workload": actual_hours,
                "theory_lectures": theory_count,
                "practical_sessions": practical_sessions,
                "practical_hours": practical_hours,
                "total_teaching_hours": actual_hours,
                "difference": diff,
                "utilization_percentage": util_pct,
                "status": status,
                "max_weekly_hours": f.max_weekly_hours,
                "min_weekly_hours": f.min_weekly_hours,
                "allocated_subject_count": len(fac_alloc_map.get(f.id, [])),
                "max_allocatable_hours": round(max_allocatable, 2),
            }
        )

    return {
        "total_demand_hours": round(total_demand_units, 2),
        "full_time_unit": ft_weight,
        "part_time_unit": pt_weight,
        "unit_hours_per_weight": round(unit_hours_per_weight, 2),
        "faculty_workloads": rows,
        "unresolvable_imbalances": imbalances,
    }
