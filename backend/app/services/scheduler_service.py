from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from ortools.sat.python import cp_model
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
)
from app.services.validation_service import (
    is_faculty_available_for_slot,
    is_venue_available_for_slot,
    run_pre_generation_validation,
    times_overlap,
)
from app.services.workload_service import calculate_workload_targets, get_workload_settings

DEFAULT_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


@dataclass
class SessionTask:
    task_id: int
    program: Program
    scheme: TeachingSchemeEntry
    session_type: str  # Theory, Practical, Tutorial, Project
    duration_slots: int
    batch: Optional[StudentBatch]
    student_count: int
    eligible_faculty_ids: List[int]
    eligible_venue_ids: List[int]
    label: str
    locked_assignment: Optional[Dict[str, Any]] = None
    candidate_placements: List[Tuple[str, int, int, int, str, str, int]] = field(default_factory=list)
    # candidate tuple: (day, start_time_slot_id, faculty_id, venue_id, start_time, end_time, slot_order_idx)


def _get_program_days(program: Program, template: TimeSlotTemplate) -> List[str]:
    days = template.working_days or DEFAULT_DAYS
    limit = program.teaching_days or template.days_per_week or len(days)
    return days[:limit]


def _build_tasks_for_programs(
    db: Session,
    academic_year_id: int,
    programs: List[Program],
    base_version_id: Optional[int] = None,
) -> Tuple[List[SessionTask], List[Dict[str, Any]]]:
    tasks: List[SessionTask] = []
    diagnostics: List[Dict[str, Any]] = []
    all_venues = db.query(Venue).filter(Venue.is_active == True, Venue.status == "Available").all()

    locked_slots_by_key: Dict[Tuple[int, int, str, Optional[int]], List[TimetableSlot]] = {}
    if base_version_id:
        locked = (
            db.query(TimetableSlot)
            .filter(TimetableSlot.version_id == base_version_id, TimetableSlot.is_locked == True)
            .all()
        )
        for ls in locked:
            key = (ls.program_id, ls.teaching_scheme_entry_id, ls.session_type, ls.batch_id)
            locked_slots_by_key.setdefault(key, []).append(ls)

    tid = 0
    for prog in programs:
        tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.id == prog.time_slot_template_id).first()
        if not tmpl:
            diagnostics.append({"program": prog.abbreviation, "reason": "Missing time slot template."})
            continue

        all_tmpl_slots = sorted(tmpl.slots, key=lambda x: x.slot_order)
        days = _get_program_days(prog, tmpl)

        schemes = db.query(TeachingSchemeEntry).filter(
            TeachingSchemeEntry.academic_year_id == academic_year_id,
            TeachingSchemeEntry.program_id == prog.id,
        ).all()

        for scheme in schemes:
            allocs = db.query(FacultySubjectAllocation).filter(
                FacultySubjectAllocation.teaching_scheme_entry_id == scheme.id
            ).all()

            theory_facs = [
                a.faculty for a in allocs
                if a.faculty and a.faculty.is_active and a.subject_type in ("Theory", "Both", "Tutorial", "Project")
            ]
            prac_facs = [
                a.faculty for a in allocs
                if a.faculty and a.faculty.is_active and a.subject_type in ("Practical", "Both")
            ]
            if not theory_facs:
                theory_facs = [a.faculty for a in allocs if a.faculty and a.faculty.is_active]
            if not prac_facs:
                prac_facs = [a.faculty for a in allocs if a.faculty and a.faculty.is_active]

            theory_blocks = [b for b in scheme.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
            practical_batches = [b for b in scheme.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]

            # 1. Theory / Tutorial / Project tasks (supports Theory Block bifurcation & per-block faculty assignment)
            theory_count = int(scheme.weekly_theory_lectures or 0)
            tut_count = int(getattr(scheme, "weekly_tutorials", 0) or 0)
            session_specs = []
            if theory_count > 0:
                session_specs.append(("Project" if scheme.subject_type == "Project" else ("Tutorial" if scheme.subject_type == "Tutorial" else "Theory"), theory_count))
            if tut_count > 0:
                session_specs.append(("Tutorial", tut_count))

            for sess_kind, sess_cnt in session_specs:
                t_batches: List[Optional[StudentBatch]] = (
                    theory_blocks
                    if theory_blocks
                    else (practical_batches if (not scheme.theory_for_full_section and practical_batches) else [None])
                )
                for batch in t_batches:
                    req_cap = batch.student_count if batch else (scheme.required_capacity or scheme.student_strength or prog.student_strength)
                    block_facs = (
                        [batch.assigned_faculty]
                        if (batch and getattr(batch, "assigned_faculty_id", None) and batch.assigned_faculty and batch.assigned_faculty.is_active)
                        else theory_facs
                    )
                    eligible_venues = [
                        v for v in all_venues
                        if (v.venue_type == "Classroom" or scheme.venue_type_required == "Either")
                        and v.seating_capacity >= req_cap
                        and (v.department_id is None or v.department_id == prog.department_id or v.sharing_permitted)
                    ]
                    locked_list = list(locked_slots_by_key.get((prog.id, scheme.id, sess_kind, batch.id if batch else None), []))
                    b_lbl = f" [{batch.batch_name}]" if batch else ""
                    for idx in range(sess_cnt):
                        locked_item = locked_list.pop(0) if locked_list else None
                        task = SessionTask(
                            task_id=tid,
                            program=prog,
                            scheme=scheme,
                            session_type=sess_kind,
                            duration_slots=1,
                            batch=batch,
                            student_count=req_cap,
                            eligible_faculty_ids=[f.id for f in block_facs],
                            eligible_venue_ids=[v.id for v in eligible_venues],
                            label=f"{prog.abbreviation} S{prog.semester} {scheme.subject_code} {sess_kind}{b_lbl} #{idx + 1}",
                        )
                        if locked_item:
                            task.locked_assignment = {
                                "day": locked_item.day_of_week,
                                "time_slot_id": locked_item.time_slot_id,
                                "faculty_id": locked_item.faculty_id,
                                "venue_id": locked_item.venue_id,
                                "start_time": locked_item.start_time,
                                "end_time": locked_item.end_time,
                            }
                        # Build candidate placements
                        for d in days:
                            for s_idx, sl in enumerate(all_tmpl_slots):
                                if sl.slot_type not in ("lecture", "lab"):
                                    continue
                                if locked_item and (d != locked_item.day_of_week or sl.id != locked_item.time_slot_id):
                                    continue
                                for fac in block_facs:
                                    if locked_item and fac.id != locked_item.faculty_id:
                                        continue
                                    if is_faculty_available_for_slot(fac, d, sl.start_time, sl.end_time):
                                        continue
                                    for ven in eligible_venues:
                                        if locked_item and ven.id != locked_item.venue_id:
                                            continue
                                        if is_venue_available_for_slot(db, ven, d, sl.start_time, sl.end_time, req_cap, "Theory"):
                                            continue
                                        task.candidate_placements.append((d, sl.id, fac.id, ven.id, sl.start_time, sl.end_time, s_idx))
                        if not task.candidate_placements:
                            diagnostics.append({
                                "task": task.label,
                                "subject_code": scheme.subject_code,
                                "program": f"{prog.abbreviation} S{prog.semester}",
                                "reason": "No valid (day, time_slot, faculty_shift, classroom_capacity) combination available.",
                            })
                        tasks.append(task)
                        tid += 1

            # 2. Practical tasks
            prac_hours = int(scheme.weekly_practical_hours or 0)
            if prac_hours > 0:
                slots_per_sess = max(1, int(scheme.practical_slots_per_session or 2))
                sessions_per_batch = max(1, round(prac_hours / slots_per_sess))
                p_batches: List[Optional[StudentBatch]] = (
                    practical_batches if (practical_batches and not scheme.allow_combined_batches) else [None]
                )
                for b_idx, batch in enumerate(p_batches):
                    req_cap = batch.student_count if batch else (scheme.required_capacity or scheme.student_strength or prog.student_strength)
                    p_facs = (
                        [batch.assigned_faculty]
                        if (batch and getattr(batch, "assigned_faculty_id", None) and batch.assigned_faculty and batch.assigned_faculty.is_active)
                        else prac_facs
                    )
                    eligible_venues = [
                        v for v in all_venues
                        if ("Laboratory" in v.venue_type or scheme.allow_practical_in_classroom)
                        and (min(v.seating_capacity, v.computer_capacity) if v.computer_capacity > 0 else v.seating_capacity) >= req_cap
                        and (v.department_id is None or v.department_id == prog.department_id or v.sharing_permitted)
                    ]
                    locked_list = list(locked_slots_by_key.get((prog.id, scheme.id, "Practical", batch.id if batch else None), []))
                    for sess_i in range(sessions_per_batch):
                        locked_item = locked_list.pop(0) if locked_list else None
                        b_lbl = f" [{batch.batch_name}]" if batch else ""
                        task = SessionTask(
                            task_id=tid,
                            program=prog,
                            scheme=scheme,
                            session_type="Practical",
                            duration_slots=slots_per_sess,
                            batch=batch,
                            student_count=req_cap,
                            eligible_faculty_ids=[f.id for f in p_facs],
                            eligible_venue_ids=[v.id for v in eligible_venues],
                            label=f"{prog.abbreviation} S{prog.semester} {scheme.subject_code} Practical{b_lbl} #{sess_i + 1}",
                        )
                        if locked_item:
                            task.locked_assignment = {
                                "day": locked_item.day_of_week,
                                "time_slot_id": locked_item.time_slot_id,
                                "faculty_id": locked_item.faculty_id,
                                "venue_id": locked_item.venue_id,
                                "start_time": locked_item.start_time,
                                "end_time": locked_item.end_time,
                            }
                        # Consecutive instructional slots of length slots_per_sess
                        for d in days:
                            for s_idx in range(len(all_tmpl_slots) - slots_per_sess + 1):
                                window = all_tmpl_slots[s_idx : s_idx + slots_per_sess]
                                if any(w.slot_type not in ("lecture", "lab") for w in window):
                                    continue
                                start_sl = window[0]
                                end_sl = window[-1]
                                if locked_item and (d != locked_item.day_of_week or start_sl.id != locked_item.time_slot_id):
                                    continue
                                for fac in p_facs:
                                    if locked_item and fac.id != locked_item.faculty_id:
                                        continue
                                    if is_faculty_available_for_slot(fac, d, start_sl.start_time, end_sl.end_time):
                                        continue
                                    for ven in eligible_venues:
                                        if locked_item and ven.id != locked_item.venue_id:
                                            continue
                                        if is_venue_available_for_slot(
                                            db, ven, d, start_sl.start_time, end_sl.end_time, req_cap, "Practical", scheme.allow_practical_in_classroom
                                        ):
                                            continue
                                        task.candidate_placements.append(
                                            (d, start_sl.id, fac.id, ven.id, start_sl.start_time, end_sl.end_time, s_idx)
                                        )
                        if not task.candidate_placements:
                            diagnostics.append({
                                "task": task.label,
                                "subject_code": scheme.subject_code,
                                "program": f"{prog.abbreviation} S{prog.semester}",
                                "reason": f"No valid {slots_per_sess}-slot consecutive lab window with eligible faculty shift and lab capacity >= {req_cap}.",
                            })
                        tasks.append(task)
                        tid += 1

    return tasks, diagnostics


def _solve_cp_sat(
    db: Session,
    academic_year_id: int,
    tasks: List[SessionTask],
    target_program_ids: List[int],
    optimization_mode: str,
    allow_unscheduled: bool = False,
) -> Dict[str, Any]:
    """
    Build and solve Google OR-Tools CP-SAT model.
    Enforces cross-department faculty/venue non-overlap against both tasks AND
    already-approved/published timetables of other programs in the same academic year.
    """
    model = cp_model.CpModel()
    cfg = get_workload_settings(db)
    workload_info = calculate_workload_targets(db, academic_year_id)
    fac_target_map = {r["faculty_id"]: r["target_workload"] for r in workload_info["faculty_workloads"]}

    # Gather external occupied slots from active/approved versions of OTHER programs in this academic year
    external_slots: List[TimetableSlot] = []
    other_versions = (
        db.query(TimetableVersion)
        .filter(
            TimetableVersion.academic_year_id == academic_year_id,
            TimetableVersion.status.in_(["Approved", "Published"]),
        )
        .all()
    )
    for ov in other_versions:
        for sl in ov.slots:
            if sl.program_id not in target_program_ids:
                external_slots.append(sl)

    # Filter out candidate placements conflicting with external approved slots
    if external_slots:
        for t in tasks:
            filtered = []
            for cand in t.candidate_placements:
                d, _, fac_id, ven_id, st, et, _ = cand
                conflict = False
                for ex in external_slots:
                    if ex.day_of_week == d and times_overlap(st, et, ex.start_time, ex.end_time):
                        if ex.faculty_id == fac_id or ex.venue_id == ven_id:
                            conflict = True
                            break
                if not conflict:
                    filtered.append(cand)
            t.candidate_placements = filtered

    # Create decision variables x[(task_id, cand_idx)]
    x: Dict[Tuple[int, int], cp_model.IntVar] = {}
    unscheduled_vars: Dict[int, cp_model.IntVar] = {}

    for t in tasks:
        if not t.candidate_placements:
            if allow_unscheduled:
                u = model.NewBoolVar(f"unsched_{t.task_id}")
                model.Add(u == 1)
                unscheduled_vars[t.task_id] = u
                continue
            else:
                return {"status": "INFEASIBLE", "assignments": [], "unscheduled": [t]}

        vars_for_task = []
        for c_idx in range(len(t.candidate_placements)):
            v = model.NewBoolVar(f"x_{t.task_id}_{c_idx}")
            x[(t.task_id, c_idx)] = v
            vars_for_task.append(v)

        if allow_unscheduled:
            u = model.NewBoolVar(f"unsched_{t.task_id}")
            unscheduled_vars[t.task_id] = u
            model.Add(sum(vars_for_task) + u == 1)
        else:
            model.AddExactlyOne(vars_for_task)

    # Index placements by day for fast pairwise/bucket overlap constraints
    # Use time-point sweep over all unique start/end boundaries per day!
    days_present = sorted({c[0] for t in tasks for c in t.candidate_placements})

    for d in days_present:
        # Collect all start times on day d
        time_points = sorted({c[4] for t in tasks for c in t.candidate_placements if c[0] == d})

        # 1. Faculty no-overlap at every time point
        fac_ids = sorted({c[2] for t in tasks for c in t.candidate_placements if c[0] == d})
        for fid in fac_ids:
            for tp in time_points:
                active = [
                    x[(t.task_id, c_idx)]
                    for t in tasks
                    for c_idx, c in enumerate(t.candidate_placements)
                    if c[0] == d and c[2] == fid and c[4] <= tp < c[5]
                ]
                if len(active) > 1:
                    model.Add(sum(active) <= 1)

        # 2. Venue no-overlap at every time point
        ven_ids = sorted({c[3] for t in tasks for c in t.candidate_placements if c[0] == d})
        for vid in ven_ids:
            for tp in time_points:
                active = [
                    x[(t.task_id, c_idx)]
                    for t in tasks
                    for c_idx, c in enumerate(t.candidate_placements)
                    if c[0] == d and c[3] == vid and c[4] <= tp < c[5]
                ]
                if len(active) > 1:
                    model.Add(sum(active) <= 1)

        # 3. Student / Block / Batch no-overlap within each program
        # Group by (group_kind, batch_name) so Block 1 across subjects never overlaps itself,
        # Block 1 & Block 2 CAN run in parallel, Batch A & Batch B CAN run in parallel,
        # and full-section / theory_block / practical_batch modes remain mutually exclusive.
        prog_ids = sorted({t.program.id for t in tasks})
        for pid in prog_ids:
            prog_tasks = [t for t in tasks if t.program.id == pid]
            theory_block_names = sorted({t.batch.batch_name for t in prog_tasks if t.batch is not None and getattr(t.batch, "group_kind", "practical_batch") == "theory_block"})
            prac_batch_names = sorted({t.batch.batch_name for t in prog_tasks if t.batch is not None and getattr(t.batch, "group_kind", "practical_batch") != "theory_block"})
            for tp in time_points:
                full_sec_active = [
                    x[(t.task_id, c_idx)]
                    for t in prog_tasks if t.batch is None
                    for c_idx, c in enumerate(t.candidate_placements)
                    if c[0] == d and c[4] <= tp < c[5]
                ]
                if len(full_sec_active) > 1:
                    model.Add(sum(full_sec_active) <= 1)

                block_actives = {}
                for b_name in theory_block_names:
                    ba = [
                        x[(t.task_id, c_idx)]
                        for t in prog_tasks
                        if t.batch is not None and getattr(t.batch, "group_kind", "practical_batch") == "theory_block" and t.batch.batch_name == b_name
                        for c_idx, c in enumerate(t.candidate_placements)
                        if c[0] == d and c[4] <= tp < c[5]
                    ]
                    block_actives[b_name] = ba
                    if not prac_batch_names and len(full_sec_active) + len(ba) > 1:
                        model.Add(sum(full_sec_active + ba) <= 1)

                prac_actives = {}
                for p_name in prac_batch_names:
                    pa = [
                        x[(t.task_id, c_idx)]
                        for t in prog_tasks
                        if t.batch is not None and getattr(t.batch, "group_kind", "practical_batch") != "theory_block" and t.batch.batch_name == p_name
                        for c_idx, c in enumerate(t.candidate_placements)
                        if c[0] == d and c[4] <= tp < c[5]
                    ]
                    prac_actives[p_name] = pa
                    if not theory_block_names and len(full_sec_active) + len(pa) > 1:
                        model.Add(sum(full_sec_active + pa) <= 1)

                if theory_block_names and prac_batch_names:
                    for b_name, ba in block_actives.items():
                        for p_name, pa in prac_actives.items():
                            combined = full_sec_active + ba + pa
                            if len(combined) > 1:
                                model.Add(sum(combined) <= 1)

    # 4. Faculty maximum weekly hours constraint
    all_faculties = db.query(Faculty).filter(Faculty.is_active == True).all()
    faculty_load_exprs: Dict[int, cp_model.LinearExpr] = {}
    for fac in all_faculties:
        terms = []
        for t in tasks:
            if fac.id not in t.eligible_faculty_ids:
                continue
            for c_idx, c in enumerate(t.candidate_placements):
                if c[2] == fac.id:
                    terms.append(t.duration_slots * x[(t.task_id, c_idx)])
        if terms:
            load_var = model.NewIntVar(0, 100, f"load_{fac.id}")
            model.Add(load_var == sum(terms))
            max_h = int(round(float(fac.max_weekly_hours or cfg["default_max_weekly_hours"])))
            model.Add(load_var <= max_h)
            faculty_load_exprs[fac.id] = load_var

    # Objective function
    obj_terms = []
    if allow_unscheduled and unscheduled_vars:
        for u in unscheduled_vars.values():
            obj_terms.append(10000 * u)

    # Soft objective 1: Workload balance (especially weighted in workload_balance mode)
    w_balance_weight = 60 if optimization_mode == "workload_balance" else 25
    for fid, load_var in faculty_load_exprs.items():
        fac = next((f for f in all_faculties if f.id == fid), None)
        if not fac:
            continue
        # Scaled integer target (multiply by 2 to handle 0.5 cleanly)
        target_scaled = int(round(fac_target_map.get(fid, 8.0) * 2))
        dev_pos = model.NewIntVar(0, 200, f"dev_pos_{fid}")
        dev_neg = model.NewIntVar(0, 200, f"dev_neg_{fid}")
        model.Add(2 * load_var - target_scaled == dev_pos - dev_neg)
        obj_terms.append(w_balance_weight * (dev_pos + dev_neg))

    # Soft objective 2: Spread same subject across different days (avoid >1 theory lecture of same subject on same day)
    w_spread_weight = 40 if optimization_mode == "student_distribution" else 20
    subj_prog_pairs = {(t.program.id, t.scheme.id) for t in tasks if t.session_type != "Practical"}
    for pid, sid in subj_prog_pairs:
        sub_tasks = [t for t in tasks if t.program.id == pid and t.scheme.id == sid and t.session_type != "Practical"]
        if len(sub_tasks) <= 1:
            continue
        for d in days_present:
            day_terms = [
                x[(t.task_id, c_idx)]
                for t in sub_tasks
                for c_idx, c in enumerate(t.candidate_placements)
                if c[0] == d
            ]
            if len(day_terms) > 1:
                excess = model.NewIntVar(0, len(day_terms), f"excess_{pid}_{sid}_{d}")
                model.Add(sum(day_terms) - 1 <= excess)
                obj_terms.append(w_spread_weight * excess)

    # Soft objective 3: Venue utilization (prefer department-owned rooms over shared rooms, and compact slot orders)
    w_venue_weight = 15 if optimization_mode == "venue_utilization" else 5
    venue_map = {v.id: v for v in db.query(Venue).all()}
    for t in tasks:
        for c_idx, c in enumerate(t.candidate_placements):
            ven = venue_map.get(c[3])
            penalty = 0
            if ven and ven.department_id is None:
                penalty += w_venue_weight  # mild preference for dept-owned venue before shared
            if optimization_mode == "student_distribution":
                penalty += c[6]  # prefer earlier compact slots to minimize student idle gaps
            if penalty > 0:
                obj_terms.append(penalty * x[(t.task_id, c_idx)])

    if obj_terms:
        model.Minimize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 15.0
    solver.parameters.num_search_workers = 4
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {
            "status": "INFEASIBLE",
            "solver_status": solver.StatusName(status),
            "assignments": [],
            "unscheduled": tasks,
        }

    assignments = []
    unscheduled = []
    for t in tasks:
        if allow_unscheduled and t.task_id in unscheduled_vars and solver.Value(unscheduled_vars[t.task_id]) == 1:
            unscheduled.append(t)
            continue
        chosen = None
        for c_idx, c in enumerate(t.candidate_placements):
            if (t.task_id, c_idx) in x and solver.Value(x[(t.task_id, c_idx)]) == 1:
                chosen = c
                break
        if chosen:
            assignments.append((t, chosen))
        else:
            unscheduled.append(t)

    return {
        "status": solver.StatusName(status),
        "objective_value": solver.ObjectiveValue(),
        "wall_time": round(solver.WallTime(), 3),
        "assignments": assignments,
        "unscheduled": unscheduled,
    }


def generate_timetable(
    db: Session,
    academic_year_id: int,
    department_id: Optional[int] = None,
    program_ids: Optional[List[int]] = None,
    optimization_mode: str = "workload_balance",
    name: Optional[str] = None,
    created_by_id: Optional[int] = None,
    base_version_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    End-to-end automated timetable generation:
    1. Run pre-generation validation.
    2. Build tasks & candidate placements.
    3. Solve strictly via OR-Tools CP-SAT.
    4. If infeasible, run diagnostic pass to explain exact unscheduled sessions & constraints.
    5. Persist TimetableVersion and TimetableSlots if feasible.
    """
    validation = run_pre_generation_validation(db, academic_year_id, department_id, program_ids)
    if not validation["can_generate"]:
        return {
            "success": False,
            "reason": "PRE_VALIDATION_FAILED",
            "validation": validation,
            "unscheduled_report": [],
        }

    prog_q = db.query(Program).filter(Program.academic_year_id == academic_year_id, Program.is_active == True)
    if department_id:
        prog_q = prog_q.filter(Program.department_id == department_id)
    if program_ids:
        prog_q = prog_q.filter(Program.id.in_(program_ids))
    programs = prog_q.all()
    target_pids = [p.id for p in programs]

    tasks, task_diags = _build_tasks_for_programs(db, academic_year_id, programs, base_version_id=base_version_id)
    if task_diags:
        return {
            "success": False,
            "reason": "NO_VALID_PLACEMENTS",
            "validation": validation,
            "unscheduled_report": task_diags,
        }

    result = _solve_cp_sat(db, academic_year_id, tasks, target_pids, optimization_mode, allow_unscheduled=False)
    if result["status"] == "INFEASIBLE":
        # Run diagnostic solve to isolate which tasks could not fit
        diag_res = _solve_cp_sat(db, academic_year_id, tasks, target_pids, optimization_mode, allow_unscheduled=True)
        unsched_report = []
        for ut in diag_res["unscheduled"]:
            unsched_report.append({
                "task": ut.label,
                "program": f"{ut.program.abbreviation} S{ut.program.semester}",
                "subject_code": ut.scheme.subject_code,
                "session_type": ut.session_type,
                "required_capacity": ut.student_count,
                "eligible_faculty_count": len(ut.eligible_faculty_ids),
                "eligible_venue_count": len(ut.eligible_venue_ids),
                "candidate_slots_count": len(ut.candidate_placements),
                "reason": "Insufficient non-conflicting slots across faculty shift, venue availability, or student schedule.",
            })
        return {
            "success": False,
            "reason": "INFEASIBLE_CONSTRAINTS",
            "validation": validation,
            "unscheduled_report": unsched_report,
            "scheduled_partial_count": len(diag_res["assignments"]),
            "total_tasks_count": len(tasks),
        }

    # Determine next version number
    latest_ver = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.academic_year_id == academic_year_id)
        .order_by(TimetableVersion.version_number.desc())
        .first()
    )
    next_ver_no = (latest_ver.version_number + 1) if latest_ver else 1

    ver_name = name or f"Timetable v{next_ver_no} ({optimization_mode.replace('_', ' ').title()})"
    version = TimetableVersion(
        academic_year_id=academic_year_id,
        department_id=department_id,
        program_id=program_ids[0] if program_ids and len(program_ids) == 1 else None,
        version_number=next_ver_no,
        name=ver_name,
        status="Generated",
        optimization_mode=optimization_mode,
        parent_version_id=base_version_id,
        quality_score=max(0.0, round(100.0 - min(99.0, float(result.get("objective_value", 0.0)) / 100.0), 1)),
        solver_stats={
            "solver": "Google OR-Tools CP-SAT",
            "status": result["status"],
            "wall_time_sec": result["wall_time"],
            "total_sessions_scheduled": len(result["assignments"]),
        },
        created_by_id=created_by_id,
    )
    db.add(version)
    db.flush()

    for task, cand in result["assignments"]:
        day, start_slot_id, fac_id, ven_id, st, et, _ = cand
        is_locked = bool(task.locked_assignment)
        db.add(
            TimetableSlot(
                version_id=version.id,
                program_id=task.program.id,
                teaching_scheme_entry_id=task.scheme.id,
                faculty_id=fac_id,
                venue_id=ven_id,
                batch_id=task.batch.id if task.batch else None,
                day_of_week=day,
                time_slot_id=start_slot_id,
                start_time=st,
                end_time=et,
                session_type=task.session_type,
                duration_slots=task.duration_slots,
                is_locked=is_locked,
            )
        )

    db.commit()
    db.refresh(version)

    return {
        "success": True,
        "version_id": version.id,
        "version_number": version.version_number,
        "version_name": version.name,
        "status": version.status,
        "quality_score": version.quality_score,
        "solver_stats": version.solver_stats,
        "total_scheduled": len(result["assignments"]),
        "unscheduled_report": [],
    }
