from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import (
    Faculty,
    FacultySubjectAllocation,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
    TimeSlot,
    TimeSlotTemplate,
    TimetableSlot,
    TimetableVersion,
    Venue,
    VenueBlock,
)
from app.services.workload_service import get_workload_settings


def _time_to_mins(t: str) -> int:
    if not t or ":" not in t:
        return 0
    parts = t.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def times_overlap(s1: str, e1: str, s2: str, e2: str) -> bool:
    a1, b1 = _time_to_mins(s1), _time_to_mins(e1)
    a2, b2 = _time_to_mins(s2), _time_to_mins(e2)
    return max(a1, a2) < min(b1, b2)


def is_within_shift(slot_start: str, slot_end: str, shift_start: str, shift_end: str) -> bool:
    return _time_to_mins(slot_start) >= _time_to_mins(shift_start) and _time_to_mins(slot_end) <= _time_to_mins(shift_end)


def is_faculty_available_for_slot(faculty: Faculty, day: str, slot_start: str, slot_end: str) -> Optional[str]:
    if not faculty.is_active:
        return f"Faculty '{faculty.name}' is marked Inactive."
    if faculty.working_days and day not in faculty.working_days:
        return f"Faculty '{faculty.name}' does not work on {day}."
    if faculty.shift:
        if not is_within_shift(slot_start, slot_end, faculty.shift.start_time, faculty.shift.end_time):
            return (
                f"Faculty Shift Conflict: {faculty.name}'s shift is "
                f"{faculty.shift.start_time}-{faculty.shift.end_time}, outside {slot_start}-{slot_end}."
            )
    else:
        return f"Faculty '{faculty.name}' has no shift assigned."

    for unavail in (faculty.unavailable_slots or []):
        u_day = unavail.get("day", "")
        if not u_day or u_day.lower() == day.lower():
            if times_overlap(slot_start, slot_end, unavail.get("start", "00:00"), unavail.get("end", "00:00")):
                return f"Faculty '{faculty.name}' is marked unavailable on {day} ({unavail.get('start')}-{unavail.get('end')})."
    return None


def is_venue_available_for_slot(
    db: Session,
    venue: Venue,
    day: str,
    slot_start: str,
    slot_end: str,
    required_count: int,
    session_type: str,
    allow_practical_in_classroom: bool = False,
) -> Optional[str]:
    if not venue.is_active or venue.status != "Available":
        return f"Venue '{venue.venue_code}' is {venue.status}."
    if venue.available_days and day not in venue.available_days:
        return f"Venue '{venue.venue_code}' is not available on {day}."
    if not is_within_shift(slot_start, slot_end, venue.available_start_time, venue.available_end_time):
        return f"Venue '{venue.venue_code}' available window ({venue.available_start_time}-{venue.available_end_time}) does not cover {slot_start}-{slot_end}."

    if session_type == "Practical":
        if venue.venue_type == "Classroom" and not allow_practical_in_classroom:
            return f"Venue '{venue.venue_code}' is an ordinary Classroom; Practical sessions require a Laboratory."
        effective_cap = (
            min(venue.seating_capacity, venue.computer_capacity)
            if venue.computer_capacity and venue.computer_capacity > 0
            else venue.seating_capacity
        )
        if effective_cap < required_count:
            return f"Laboratory '{venue.venue_code}' capacity ({effective_cap}) is less than batch/student strength ({required_count})."
    else:
        if venue.seating_capacity < required_count:
            return f"Classroom '{venue.venue_code}' capacity ({venue.seating_capacity}) is less than student strength ({required_count})."

    blocks = db.query(VenueBlock).filter(VenueBlock.venue_id == venue.id, VenueBlock.day_of_week == day).all()
    for b in blocks:
        if times_overlap(slot_start, slot_end, b.start_time, b.end_time):
            return f"Venue '{venue.venue_code}' is blocked on {day} ({b.start_time}-{b.end_time}): {b.reason or b.status}."

    return None


def run_pre_generation_validation(
    db: Session,
    academic_year_id: int,
    department_id: Optional[int] = None,
    program_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    critical_errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    passed_checks: List[str] = []
    actions_required: List[str] = []

    prog_q = db.query(Program).filter(Program.academic_year_id == academic_year_id, Program.is_active == True)
    if department_id:
        prog_q = prog_q.filter(Program.department_id == department_id)
    if program_ids:
        prog_q = prog_q.filter(Program.id.in_(program_ids))
    programs = prog_q.all()

    if not programs:
        critical_errors.append({"code": "NO_PROGRAMS", "message": "No active programs found for the selected Academic Year / Department."})
        actions_required.append("Create or import at least one active program.")
        return {
            "can_generate": False,
            "critical_errors": critical_errors,
            "warnings": warnings,
            "passed_checks": passed_checks,
            "actions_required": actions_required,
        }

    # Check duplicate faculty codes & venue codes
    all_fac = db.query(Faculty).filter(Faculty.is_active == True).all()
    if not all_fac:
        critical_errors.append({"code": "NO_FACULTY", "message": "No active faculty members exist in the system."})
    else:
        missing_shifts = [f.name for f in all_fac if not f.shift_id]
        if missing_shifts:
            warnings.append({"code": "MISSING_SHIFT", "message": f"Faculty without assigned shift: {', '.join(missing_shifts[:5])}"})
        else:
            passed_checks.append("All active faculty members have assigned working shifts.")

    all_venues = db.query(Venue).filter(Venue.is_active == True, Venue.status == "Available").all()
    if not all_venues:
        critical_errors.append({"code": "NO_VENUES", "message": "No available classrooms or laboratories found."})
    else:
        classrooms = [v for v in all_venues if v.venue_type == "Classroom"]
        labs = [v for v in all_venues if "Laboratory" in v.venue_type]
        passed_checks.append(f"Venues available: {len(classrooms)} classrooms, {len(labs)} laboratories.")

    cfg = get_workload_settings(db)
    faculty_estimated_hours: Dict[int, float] = {}

    for prog in programs:
        if not prog.student_strength or prog.student_strength <= 0:
            critical_errors.append({"code": "MISSING_STRENGTH", "message": f"{prog.abbreviation} Sem {prog.semester} {prog.section}: Student strength is missing or 0."})

        if not prog.time_slot_template_id:
            critical_errors.append({"code": "MISSING_TIMING", "message": f"{prog.abbreviation} Sem {prog.semester} {prog.section}: No lecture/lab timing template assigned."})
            actions_required.append(f"Assign a Time Slot Template to {prog.abbreviation} Sem {prog.semester}.")
            continue

        tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.id == prog.time_slot_template_id).first()
        slots = [s for s in (tmpl.slots if tmpl else []) if s.slot_type in ("lecture", "lab")]
        if not slots:
            critical_errors.append({"code": "EMPTY_TIMING_SLOTS", "message": f"Time template '{tmpl.name if tmpl else ''}' has no instructional slots."})
            continue

        schemes = db.query(TeachingSchemeEntry).filter(
            TeachingSchemeEntry.academic_year_id == academic_year_id,
            TeachingSchemeEntry.program_id == prog.id,
        ).all()
        if not schemes:
            critical_errors.append({"code": "MISSING_SCHEME", "message": f"{prog.abbreviation} Sem {prog.semester} {prog.section}: No teaching scheme subjects uploaded."})
            actions_required.append(f"Upload teaching scheme for {prog.abbreviation} Sem {prog.semester}.")
            continue

        # Check duplicate subject codes within program
        seen_codes = set()
        total_prog_slots_needed = 0
        for s in schemes:
            if s.subject_code in seen_codes:
                critical_errors.append({"code": "DUP_SUBJECT", "message": f"Duplicate subject code '{s.subject_code}' in {prog.abbreviation} Sem {prog.semester}."})
            seen_codes.add(s.subject_code)

            if (s.weekly_theory_lectures or 0) == 0 and (s.weekly_practical_hours or 0) == 0:
                warnings.append({"code": "ZERO_HOURS", "message": f"{s.subject_code} ({s.subject_name}) has 0 weekly theory and practical hours."})

            allocs = db.query(FacultySubjectAllocation).filter(FacultySubjectAllocation.teaching_scheme_entry_id == s.id).all()
            if not allocs:
                critical_errors.append({
                    "code": "NO_FACULTY_ALLOC",
                    "message": f"{prog.abbreviation} S{prog.semester} - {s.subject_code} ({s.subject_name}): No faculty allocated.",
                })
                actions_required.append(f"Allocate faculty to {s.subject_code} ({prog.abbreviation} S{prog.semester}).")
            else:
                # Check if at least one allocated faculty's shift overlaps program's academic time window
                prog_start = tmpl.start_time
                prog_end = tmpl.end_time
                valid_shift_fac = []
                for a in allocs:
                    fac = a.faculty
                    if fac and fac.is_active and fac.shift:
                        # Check if at least one slot in template falls within faculty shift
                        fits_any = any(is_within_shift(sl.start_time, sl.end_time, fac.shift.start_time, fac.shift.end_time) for sl in slots)
                        if fits_any:
                            valid_shift_fac.append(fac)
                if not valid_shift_fac:
                    critical_errors.append({
                        "code": "SHIFT_MISMATCH",
                        "message": f"{prog.abbreviation} S{prog.semester} {s.subject_code}: None of the allocated faculty work during program window {prog_start}-{prog_end}.",
                    })
                    actions_required.append(f"Adjust shift or assign eligible faculty for {s.subject_code}.")
                else:
                    # Estimate load
                    total_subj_hrs = float(s.weekly_theory_lectures or 0) + float(s.weekly_practical_hours or 0)
                    share = total_subj_hrs / len(valid_shift_fac)
                    for vf in valid_shift_fac:
                        faculty_estimated_hours[vf.id] = faculty_estimated_hours.get(vf.id, 0.0) + share

            # Check venue capacity
            if (s.weekly_theory_lectures or 0) > 0:
                theory_blocks = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
                req_cap = (
                    max([b.student_count for b in theory_blocks])
                    if theory_blocks
                    else (s.required_capacity or s.student_strength or prog.student_strength)
                )
                suitable_rooms = [
                    v for v in all_venues
                    if (v.venue_type == "Classroom" or s.venue_type_required == "Either")
                    and v.seating_capacity >= req_cap
                    and (v.department_id is None or v.department_id == prog.department_id or v.sharing_permitted)
                ]
                if not suitable_rooms:
                    critical_errors.append({
                        "code": "INSUFFICIENT_CLASSROOM_CAP",
                        "message": f"{prog.abbreviation} S{prog.semester} {s.subject_code}: No classroom has seating capacity >= {req_cap}.",
                    })
                    actions_required.append(f"Add larger classroom or enable block bifurcation for {s.subject_code}.")

            if (s.weekly_practical_hours or 0) > 0:
                batches = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]
                req_lab_cap = max([b.student_count for b in batches], default=(s.required_capacity or s.student_strength))
                suitable_labs = [
                    v for v in all_venues
                    if ("Laboratory" in v.venue_type or s.allow_practical_in_classroom)
                    and (min(v.seating_capacity, v.computer_capacity) if v.computer_capacity > 0 else v.seating_capacity) >= req_lab_cap
                    and (v.department_id is None or v.department_id == prog.department_id or v.sharing_permitted)
                ]
                if not suitable_labs:
                    critical_errors.append({
                        "code": "INSUFFICIENT_LAB_CAP",
                        "message": f"{prog.abbreviation} S{prog.semester} {s.subject_code}: No laboratory has capacity >= {req_lab_cap}.",
                    })
                    actions_required.append(f"Bifurcate students into smaller practical batches or add larger lab for {s.subject_code}.")

            total_prog_slots_needed += (s.weekly_theory_lectures or 0) + (s.weekly_practical_hours or 0)

        # Check available weekly slots for program
        available_weekly_slots = len(slots) * (prog.teaching_days or len(tmpl.working_days or []))
        # Account for parallel lab batches & parallel theory blocks occupying 1 time window
        min_time_slots_needed = sum((s.weekly_theory_lectures or 0) for s in schemes) + sum(
            (s.weekly_practical_hours or 0) if s.allow_parallel_batches else (s.weekly_practical_hours or 0) * max(1, len([b for b in s.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]))
            for s in schemes
        )
        if min_time_slots_needed > available_weekly_slots:
            critical_errors.append({
                "code": "INSUFFICIENT_PROGRAM_SLOTS",
                "message": f"{prog.abbreviation} S{prog.semester} {prog.section}: Needs at least {min_time_slots_needed} weekly slots, but template only provides {available_weekly_slots}.",
            })

    # Check estimated faculty overload
    for fid, est_h in faculty_estimated_hours.items():
        fac = db.query(Faculty).filter(Faculty.id == fid).first()
        if fac and est_h > float(fac.max_weekly_hours or cfg["default_max_weekly_hours"]):
            warnings.append({
                "code": "FACULTY_POTENTIAL_OVERLOAD",
                "message": f"{fac.name} estimated load ~{est_h:.1f}h exceeds configured max {fac.max_weekly_hours}h.",
            })

    if not critical_errors:
        passed_checks.append("All teaching schemes, faculty allocations, shifts, time slots, and venue capacities passed hard validation.")

    return {
        "can_generate": len(critical_errors) == 0,
        "critical_errors": critical_errors,
        "warnings": warnings,
        "passed_checks": passed_checks,
        "actions_required": list(dict.fromkeys(actions_required)),
    }


def validate_slot_modification(
    db: Session,
    version_id: int,
    slot_id: Optional[int],
    program_id: int,
    scheme_entry_id: int,
    day_of_week: str,
    time_slot_id: int,
    faculty_id: int,
    venue_id: int,
    batch_id: Optional[int],
) -> Dict[str, Any]:
    """
    Validate a manual timetable edit/drag-and-drop against all hard and soft constraints.
    """
    hard_conflicts: List[str] = []
    soft_warnings: List[str] = []

    time_slot = db.query(TimeSlot).filter(TimeSlot.id == time_slot_id).first()
    faculty = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    venue = db.query(Venue).filter(Venue.id == venue_id).first()
    scheme = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.id == scheme_entry_id).first()
    program = db.query(Program).filter(Program.id == program_id).first()

    if not all([time_slot, faculty, venue, scheme, program]):
        return {"valid": False, "hard_conflicts": ["Invalid reference ID provided."], "soft_warnings": []}

    # Determine end time (if practical takes multiple slots, look up consecutive end)
    start_time = time_slot.start_time
    end_time = time_slot.end_time
    session_type = "Practical" if (slot_id and db.query(TimetableSlot).get(slot_id).session_type == "Practical") else (
        "Practical" if scheme.subject_type == "Practical" else "Theory"
    )
    if session_type == "Practical" and scheme.practical_slots_per_session > 1:
        tmpl_slots = (
            db.query(TimeSlot)
            .filter(TimeSlot.template_id == time_slot.template_id, TimeSlot.slot_order >= time_slot.slot_order)
            .order_by(TimeSlot.slot_order)
            .limit(scheme.practical_slots_per_session)
            .all()
        )
        if len(tmpl_slots) == scheme.practical_slots_per_session:
            end_time = tmpl_slots[-1].end_time

    # 1. Faculty eligibility check
    alloc = (
        db.query(FacultySubjectAllocation)
        .filter(
            FacultySubjectAllocation.faculty_id == faculty_id,
            FacultySubjectAllocation.teaching_scheme_entry_id == scheme_entry_id,
        )
        .first()
    )
    if not alloc:
        hard_conflicts.append(
            f"Faculty Allocation Error: {faculty.name} is not allocated to {scheme.subject_code} ({scheme.subject_name})."
        )

    # 2. Faculty shift & availability
    fac_avail_err = is_faculty_available_for_slot(faculty, day_of_week, start_time, end_time)
    if fac_avail_err:
        hard_conflicts.append(fac_avail_err)

    # 3. Venue availability & capacity
    batch = db.query(StudentBatch).filter(StudentBatch.id == batch_id).first() if batch_id else None
    req_count = batch.student_count if batch else (scheme.required_capacity or program.student_strength)
    ven_err = is_venue_available_for_slot(
        db, venue, day_of_week, start_time, end_time, req_count, session_type, scheme.allow_practical_in_classroom
    )
    if ven_err:
        hard_conflicts.append(ven_err)

    # 4. Cross-program/cross-department conflicts inside the same version
    other_slots = (
        db.query(TimetableSlot)
        .filter(TimetableSlot.version_id == version_id, TimetableSlot.day_of_week == day_of_week)
        .all()
    )
    for o in other_slots:
        if slot_id and o.id == slot_id:
            continue
        if not times_overlap(start_time, end_time, o.start_time, o.end_time):
            continue

        if o.faculty_id == faculty_id:
            hard_conflicts.append(
                f"Faculty Conflict: {faculty.name} is already allocated to "
                f"{o.program.abbreviation} Semester {o.program.semester} from {o.start_time} to {o.end_time}."
            )
        if o.venue_id == venue_id:
            hard_conflicts.append(
                f"Venue Conflict: {venue.venue_code} is already occupied by "
                f"{o.program.abbreviation} Semester {o.program.semester} from {o.start_time} to {o.end_time}."
            )
        if o.program_id == program_id:
            o_kind = getattr(o.batch, "group_kind", None) if o.batch else None
            o_name = o.batch.batch_name if o.batch else None
            new_kind = getattr(batch, "group_kind", None) if batch else None
            new_name = batch.batch_name if batch else None
            same_or_incompatible = (
                o.batch_id is None
                or batch_id is None
                or o.batch_id == batch_id
                or (o_kind == new_kind and o_name == new_name)
                or (o_kind != new_kind)
            )
            if same_or_incompatible:
                b_txt = f" ({batch.batch_name})" if batch else ""
                hard_conflicts.append(
                    f"Student/Batch Conflict: {program.abbreviation} Semester {program.semester}{b_txt} "
                    f"already has {o.scheme_entry.subject_code} from {o.start_time} to {o.end_time}."
                )

    # 5. Soft warning: faculty weekly hours
    fac_slots = [
        o for o in db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id, TimetableSlot.faculty_id == faculty_id).all()
        if not (slot_id and o.id == slot_id)
    ]
    total_hrs = sum(o.duration_slots for o in fac_slots) + (scheme.practical_slots_per_session if session_type == "Practical" else 1)
    if total_hrs > float(faculty.max_weekly_hours or 18.0):
        soft_warnings.append(f"Workload Warning: {faculty.name} would reach {total_hrs}h (max {faculty.max_weekly_hours}h).")

    return {
        "valid": len(hard_conflicts) == 0,
        "hard_conflicts": hard_conflicts,
        "soft_warnings": soft_warnings,
        "computed_start_time": start_time,
        "computed_end_time": end_time,
    }
