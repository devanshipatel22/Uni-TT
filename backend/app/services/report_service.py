import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Font, PatternFill
from sqlalchemy.orm import Session

from app.config import EXPORT_DIR
from app.models import (
    Department,
    Faculty,
    FacultySubjectAllocation,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
    TimetableSlot,
    TimetableVersion,
    Venue,
)
from app.services.validation_service import times_overlap
from app.services.workload_service import calculate_workload_targets


def get_dashboard_summary(db: Session, academic_year_id: int, department_id: Optional[int] = None, version_id: Optional[int] = None) -> Dict[str, Any]:
    fac_q = db.query(Faculty).filter(Faculty.is_active == True)
    prog_q = db.query(Program).filter(Program.academic_year_id == academic_year_id, Program.is_active == True)
    scheme_q = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
    if department_id:
        fac_q = fac_q.filter(Faculty.department_id == department_id)
        prog_q = prog_q.filter(Program.department_id == department_id)
        scheme_q = scheme_q.filter(TeachingSchemeEntry.department_id == department_id)

    faculties = fac_q.all()
    programs = prog_q.all()
    schemes = scheme_q.all()
    venues = db.query(Venue).filter(Venue.is_active == True).all()

    classrooms = [v for v in venues if v.venue_type == "Classroom"]
    labs = [v for v in venues if "Laboratory" in v.venue_type]

    # Pick version
    ver = None
    if version_id:
        ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    else:
        ver = (
            db.query(TimetableVersion)
            .filter(TimetableVersion.academic_year_id == academic_year_id)
            .order_by(TimetableVersion.id.desc())
            .first()
        )

    slots = ver.slots if ver else []
    if department_id and slots:
        dept_prog_ids = {p.id for p in programs}
        slots = [s for s in slots if s.program_id in dept_prog_ids]

    workload = calculate_workload_targets(db, academic_year_id, department_id, ver.id if ver else None)
    rows = workload["faculty_workloads"]
    avg_workload = round(sum(r["actual_workload"] for r in rows) / len(rows), 2) if rows else 0.0

    # Conflicts check
    conflicts = detect_version_conflicts(db, ver.id) if ver else {"faculty_conflicts": [], "venue_conflicts": [], "batch_conflicts": []}
    total_conflicts = len(conflicts["faculty_conflicts"]) + len(conflicts["venue_conflicts"]) + len(conflicts["batch_conflicts"])

    # Venue utilization % (occupied slots / (venues * 36 weekly slots approx))
    occupied_hours = sum(s.duration_slots for s in slots)
    total_venue_capacity_slots = max(1, len(venues) * 30)
    venue_util_pct = round(min(100.0, (occupied_hours / total_venue_capacity_slots) * 100.0), 1)

    total_weekly_periods = sum((s.weekly_theory_lectures or 0) + (s.weekly_practical_hours or 0) * max(1, len(s.batches)) for s in schemes)

    return {
        "total_faculty": len(faculties),
        "full_time_faculty": sum(1 for f in faculties if f.employment_type == "Full-Time"),
        "part_time_faculty": sum(1 for f in faculties if f.employment_type == "Part-Time"),
        "total_programs": len(programs),
        "total_subjects": len(schemes),
        "total_weekly_periods": total_weekly_periods,
        "total_scheduled_sessions": len(slots),
        "total_classrooms": len(classrooms),
        "total_laboratories": len(labs),
        "venue_utilization_percentage": venue_util_pct,
        "average_faculty_workload": avg_workload,
        "scheduling_conflicts_count": total_conflicts,
        "active_version": {"id": ver.id, "name": ver.name, "status": ver.status} if ver else None,
        "workload_chart_data": rows,
    }


def detect_version_conflicts(db: Session, version_id: int) -> Dict[str, List[Dict[str, Any]]]:
    slots = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id).all()
    fac_conflicts = []
    ven_conflicts = []
    batch_conflicts = []

    for i in range(len(slots)):
        a = slots[i]
        for j in range(i + 1, len(slots)):
            b = slots[j]
            if a.day_of_week != b.day_of_week:
                continue
            if not times_overlap(a.start_time, a.end_time, b.start_time, b.end_time):
                continue
            if a.faculty_id == b.faculty_id:
                fac_conflicts.append({
                    "day": a.day_of_week,
                    "time": f"{a.start_time}-{a.end_time}",
                    "faculty": a.faculty.name,
                    "program_a": f"{a.program.abbreviation} S{a.program.semester}",
                    "program_b": f"{b.program.abbreviation} S{b.program.semester}",
                })
            if a.venue_id == b.venue_id:
                ven_conflicts.append({
                    "day": a.day_of_week,
                    "time": f"{a.start_time}-{a.end_time}",
                    "venue": a.venue.venue_code,
                    "program_a": f"{a.program.abbreviation} S{a.program.semester}",
                    "program_b": f"{b.program.abbreviation} S{b.program.semester}",
                })
            if a.program_id == b.program_id and (a.batch_id is None or b.batch_id is None or a.batch_id == b.batch_id):
                batch_conflicts.append({
                    "day": a.day_of_week,
                    "time": f"{a.start_time}-{a.end_time}",
                    "program": f"{a.program.abbreviation} S{a.program.semester}",
                    "subject_a": a.scheme_entry.subject_code,
                    "subject_b": b.scheme_entry.subject_code,
                })

    return {
        "faculty_conflicts": fac_conflicts,
        "venue_conflicts": ven_conflicts,
        "batch_conflicts": batch_conflicts,
    }


def generate_report_data(
    db: Session,
    report_type: str,
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
) -> Dict[str, Any]:
    ver = None
    if version_id:
        ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    else:
        ver = (
            db.query(TimetableVersion)
            .filter(TimetableVersion.academic_year_id == academic_year_id)
            .order_by(TimetableVersion.id.desc())
            .first()
        )
    slots = ver.slots if ver else []
    if department_id and slots:
        dept_pids = {p.id for p in db.query(Program).filter(Program.department_id == department_id).all()}
        slots = [s for s in slots if s.program_id in dept_pids]

    if report_type == "faculty_workload":
        wl = calculate_workload_targets(db, academic_year_id, department_id, ver.id if ver else None)
        return {"title": "Faculty Workload Distribution Report", "columns": ["faculty_code", "faculty_name", "department_name", "employment_type", "target_workload", "actual_workload", "theory_lectures", "practical_hours", "difference", "utilization_percentage", "status"], "rows": wl["faculty_workloads"]}

    if report_type == "ft_vs_pt_workload":
        wl = calculate_workload_targets(db, academic_year_id, department_id, ver.id if ver else None)["faculty_workloads"]
        summary = []
        for etype in ("Full-Time", "Part-Time"):
            grp = [r for r in wl if r["employment_type"] == etype]
            summary.append({
                "employment_type": etype,
                "faculty_count": len(grp),
                "avg_target": round(sum(r["target_workload"] for r in grp) / max(1, len(grp)), 2),
                "avg_actual": round(sum(r["actual_workload"] for r in grp) / max(1, len(grp)), 2),
                "total_hours": round(sum(r["actual_workload"] for r in grp), 2),
            })
        return {"title": "Full-Time vs Part-Time Faculty Workload Report", "columns": ["employment_type", "faculty_count", "avg_target", "avg_actual", "total_hours"], "rows": summary}

    if report_type == "faculty_subject_allocation":
        allocs = db.query(FacultySubjectAllocation).filter(FacultySubjectAllocation.academic_year_id == academic_year_id).all()
        rows = []
        for a in allocs:
            if department_id and a.faculty.department_id != department_id:
                continue
            rows.append({
                "faculty_code": a.faculty.faculty_code,
                "faculty_name": a.faculty.name,
                "department": a.faculty.department.name if a.faculty.department else "",
                "program": f"{a.scheme_entry.program.abbreviation} S{a.scheme_entry.program.semester}",
                "subject_code": a.scheme_entry.subject_code,
                "subject_name": a.scheme_entry.subject_name,
                "subject_type": a.subject_type,
            })
        return {"title": "Faculty Subject Allocation Report", "columns": ["faculty_code", "faculty_name", "department", "program", "subject_code", "subject_name", "subject_type"], "rows": rows}

    if report_type in ("scheme_coverage", "subject_weekly_lectures", "unscheduled_lectures", "timetable_completion"):
        q = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
        if department_id:
            q = q.filter(TeachingSchemeEntry.department_id == department_id)
        schemes = q.all()
        rows = []
        for s in schemes:
            theory_blocks = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") == "theory_block"]
            prac_batches = [b for b in s.batches if getattr(b, "group_kind", "practical_batch") != "theory_block"]
            req_theory = (s.weekly_theory_lectures or 0) * (len(theory_blocks) if theory_blocks else 1)
            batches = len(prac_batches) if (prac_batches and not s.allow_combined_batches) else 1
            slots_per_sess = max(1, s.practical_slots_per_session or 2)
            req_prac_sess = (max(1, round(s.weekly_practical_hours / slots_per_sess)) * batches) if (s.weekly_practical_hours or 0) > 0 else 0
            sched_theory = sum(1 for sl in slots if sl.teaching_scheme_entry_id == s.id and sl.session_type != "Practical")
            sched_prac = sum(1 for sl in slots if sl.teaching_scheme_entry_id == s.id and sl.session_type == "Practical")
            missing = max(0, (req_theory - sched_theory) + (req_prac_sess - sched_prac))
            row = {
                "program": f"{s.program.abbreviation} S{s.program.semester}",
                "subject_code": s.subject_code,
                "subject_name": s.subject_name,
                "required_theory": req_theory,
                "scheduled_theory": sched_theory,
                "required_practical_sessions": req_prac_sess,
                "scheduled_practical_sessions": sched_prac,
                "unscheduled_count": missing,
                "completion_pct": round(((sched_theory + sched_prac) / max(1, req_theory + req_prac_sess)) * 100.0, 1),
            }
            if report_type == "unscheduled_lectures" and missing == 0:
                continue
            rows.append(row)
        titles = {
            "scheme_coverage": "Program-Wise Teaching Scheme Coverage Report",
            "subject_weekly_lectures": "Subject-Wise Weekly Lecture Report",
            "unscheduled_lectures": "Unscheduled Lecture Report",
            "timetable_completion": "Timetable Completion Report",
        }
        return {"title": titles[report_type], "columns": ["program", "subject_code", "subject_name", "required_theory", "scheduled_theory", "required_practical_sessions", "scheduled_practical_sessions", "unscheduled_count", "completion_pct"], "rows": rows}

    if report_type == "student_batch_distribution":
        batches = db.query(StudentBatch).all()
        rows = []
        for b in batches:
            if department_id and b.program.department_id != department_id:
                continue
            rows.append({
                "program": f"{b.program.abbreviation} S{b.program.semester} {b.program.section}",
                "subject_code": b.scheme_entry.subject_code if b.scheme_entry else "Program-Wide",
                "group_kind": "Theory Block" if getattr(b, "group_kind", "practical_batch") == "theory_block" else "Practical Batch",
                "batch_name": b.batch_name,
                "student_count": b.student_count,
                "max_batch_size": b.max_batch_size,
                "assigned_faculty": b.assigned_faculty.name if getattr(b, "assigned_faculty", None) else "Auto / Pool",
                "manual_override": b.is_manual_override,
            })
        return {"title": "Student Block & Batch Distribution Report", "columns": ["program", "subject_code", "group_kind", "batch_name", "student_count", "max_batch_size", "assigned_faculty", "manual_override"], "rows": rows}

    if report_type in ("floor_venue_occupancy", "classroom_utilization", "laboratory_utilization"):
        venues = db.query(Venue).filter(Venue.is_active == True).all()
        rows = []
        for v in venues:
            if report_type == "classroom_utilization" and v.venue_type != "Classroom":
                continue
            if report_type == "laboratory_utilization" and "Laboratory" not in v.venue_type:
                continue
            v_slots = [sl for sl in (ver.slots if ver else []) if sl.venue_id == v.id]
            occupied_hrs = sum(sl.duration_slots for sl in v_slots)
            util = round(min(100.0, (occupied_hrs / 30.0) * 100.0), 1)
            rows.append({
                "building": v.building,
                "floor": v.floor,
                "venue_code": v.venue_code,
                "name": v.name,
                "venue_type": v.venue_type,
                "capacity": v.seating_capacity,
                "occupied_sessions": len(v_slots),
                "occupied_hours": occupied_hrs,
                "utilization_pct": util,
                "status": v.status,
            })
        titles = {
            "floor_venue_occupancy": "Floor-Wise Venue Occupancy Report",
            "classroom_utilization": "Classroom Utilization Report",
            "laboratory_utilization": "Laboratory Utilization Report",
        }
        return {"title": titles[report_type], "columns": ["building", "floor", "venue_code", "name", "venue_type", "capacity", "occupied_sessions", "occupied_hours", "utilization_pct", "status"], "rows": rows}

    if report_type in ("faculty_conflicts", "venue_conflicts", "batch_conflicts"):
        c = detect_version_conflicts(db, ver.id) if ver else {"faculty_conflicts": [], "venue_conflicts": [], "batch_conflicts": []}
        key_map = {
            "faculty_conflicts": ("Faculty Conflict Report", c["faculty_conflicts"], ["day", "time", "faculty", "program_a", "program_b"]),
            "venue_conflicts": ("Venue Conflict Report", c["venue_conflicts"], ["day", "time", "venue", "program_a", "program_b"]),
            "batch_conflicts": ("Student Batch Conflict Report", c["batch_conflicts"], ["day", "time", "program", "subject_a", "subject_b"]),
        }
        title, rows, cols = key_map[report_type]
        return {"title": title, "columns": cols, "rows": rows}

    if report_type == "department_timetable":
        rows = []
        for s in sorted(slots, key=lambda x: (x.program.department_id, x.program_id, x.day_of_week, x.start_time)):
            rows.append({
                "department": s.program.department.name if s.program.department else "",
                "program": f"{s.program.abbreviation} S{s.program.semester} {s.program.section}",
                "day": s.day_of_week,
                "time": f"{s.start_time}-{s.end_time}",
                "subject": f"{s.scheme_entry.subject_code} - {s.scheme_entry.subject_name}",
                "type": s.session_type,
                "batch": s.batch.batch_name if s.batch else "All",
                "faculty": s.faculty.name,
                "venue": s.venue.venue_code,
            })
        return {"title": "Department-Wise Timetable Report", "columns": ["department", "program", "day", "time", "subject", "type", "batch", "faculty", "venue"], "rows": rows}

    raise ValueError(f"Unknown report type: {report_type}")


def export_report_excel(report_data: Dict[str, Any]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append([report_data["title"]])
    ws["A1"].font = Font(bold=True, size=13, color="1E3A8A")
    ws.append([])
    cols = report_data["columns"]
    ws.append([c.replace("_", " ").title() for c in cols])
    fill = PatternFill("solid", fgColor="1E3A8A")
    font = Font(bold=True, color="FFFFFF")
    for cell in ws[3]:
        cell.fill = fill
        cell.font = font
    for r in report_data["rows"]:
        ws.append([r.get(c, "") for c in cols])
    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 45)
    out_path = EXPORT_DIR / f"report_{uuid.uuid4().hex[:8]}.xlsx"
    wb.save(out_path)
    return out_path
