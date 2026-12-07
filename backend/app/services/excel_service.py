import io
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.config import EXPORT_DIR, UPLOAD_DIR
from app.models import (
    AcademicYear,
    Department,
    Faculty,
    FacultyShift,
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
from app.services.batch_service import generate_and_save_batches


# Target system schemas and column synonyms per module
MODULE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "teaching_scheme": {
        "required": ["subject_code", "subject_name", "subject_type"],
        "fields": {
            "department": ["department", "dept", "department name", "dept name"],
            "program": ["program", "program name", "course", "degree", "programme"],
            "semester": ["semester", "sem", "semester no", "sem no"],
            "section": ["section", "sec", "division"],
            "subject_code": ["subject code", "course code", "code", "sub code", "subject_code"],
            "subject_name": ["subject name", "subject title", "course name", "course title", "subject", "title"],
            "subject_type": ["subject type", "type", "course type", "category"],
            "weekly_theory_lectures": ["weekly theory lectures", "theory lectures", "theory", "lectures/week", "l", "weekly lectures"],
            "weekly_practical_hours": ["weekly practical hours", "practical hours", "lab hours", "practical", "p", "weekly lab hours"],
            "practical_batch_required": ["practical batch requirement", "batch required", "batches", "requires batch"],
            "lecture_duration_mins": ["lecture duration", "lecture mins", "theory duration"],
            "practical_duration_mins": ["practical duration", "lab duration", "practical mins"],
            "practical_slots_per_session": ["practical slots", "slots per lab", "lab slots"],
            "faculty_allocation": ["faculty allocation", "faculty", "faculty name", "faculty code", "instructor"],
            "student_strength": ["student strength", "strength", "students", "enrolled", "total students"],
            "venue_type_required": ["venue type", "room type", "venue"],
            "required_capacity": ["required capacity", "capacity", "min capacity"],
        },
    },
    "faculty_master": {
        "required": ["faculty_code", "name", "department"],
        "fields": {
            "faculty_code": ["faculty id", "faculty code", "emp id", "employee id", "id", "code"],
            "name": ["faculty name", "name", "full name", "teacher name"],
            "email": ["email", "email id", "mail"],
            "department": ["department", "dept", "department name"],
            "designation": ["designation", "role", "title", "position"],
            "employment_type": ["employment type", "type", "job type", "full/part time", "status"],
            "shift": ["assigned shift", "shift", "shift name", "working shift"],
            "working_days": ["working days", "days", "available days"],
            "max_weekly_hours": ["max weekly workload", "max hours", "max workload", "max weekly hours"],
            "min_weekly_hours": ["min weekly workload", "min hours", "min workload", "min weekly hours"],
        },
    },
    "faculty_shift": {
        "required": ["name", "start_time", "end_time"],
        "fields": {
            "name": ["shift name", "name", "shift", "title"],
            "start_time": ["start time", "from", "start", "in time"],
            "end_time": ["end time", "to", "end", "out time"],
            "description": ["description", "notes", "remarks"],
        },
    },
    "faculty_allocation": {
        "required": ["faculty_code", "subject_code"],
        "fields": {
            "faculty_code": ["faculty id", "faculty code", "emp id", "id"],
            "faculty_name": ["faculty name", "name", "teacher"],
            "department": ["department", "dept"],
            "program": ["program", "programme", "course"],
            "semester": ["semester", "sem"],
            "subject_code": ["subject code", "course code", "sub code", "code"],
            "subject_name": ["subject name", "subject title", "course name"],
            "subject_type": ["subject type", "type", "allocation type"],
            "assigned_weekly_lectures": ["assigned weekly lecture requirement", "weekly lectures", "assigned hours"],
        },
    },
    "program_master": {
        "required": ["name", "abbreviation", "degree_level", "semester"],
        "fields": {
            "department": ["department", "dept", "department name"],
            "name": ["program name", "name", "programme"],
            "abbreviation": ["program abbreviation", "abbreviation", "abbr", "short name", "code"],
            "degree_level": ["degree level", "level", "degree"],
            "semester": ["semester", "sem"],
            "section": ["section", "sec"],
            "student_strength": ["student strength", "total student strength", "strength", "students"],
            "teaching_days": ["number of teaching days", "teaching days", "days"],
            "academic_window": ["applicable academic shift", "academic shift", "shift", "timing window"],
        },
    },
    "student_strength": {
        "required": ["program", "semester", "student_strength"],
        "fields": {
            "department": ["department", "dept"],
            "program": ["program", "program name", "programme"],
            "semester": ["semester", "sem"],
            "section": ["section", "sec"],
            "student_strength": ["total student strength", "student strength", "strength", "total students"],
            "subject_code": ["subject code", "course code"],
            "subject_name": ["subject name", "course name"],
            "subject_type": ["practical / theory", "subject type", "type"],
            "max_batch_size": ["batch size limit", "max batch size", "batch limit"],
        },
    },
    "venue_master": {
        "required": ["venue_code", "name", "building", "floor", "venue_type", "seating_capacity"],
        "fields": {
            "venue_code": ["venue id", "venue code", "room id", "room no", "code"],
            "name": ["venue name", "room number", "room name", "name"],
            "building": ["building", "bldg"],
            "block": ["block", "wing"],
            "floor": ["floor", "level"],
            "department": ["department", "dept", "exclusive department"],
            "venue_type": ["venue type", "type", "room type"],
            "seating_capacity": ["seating capacity", "capacity", "seats"],
            "computer_capacity": ["computer capacity", "computers", "pcs", "systems"],
            "facilities": ["equipment / facilities", "facilities", "equipment"],
            "sharing_permitted": ["sharing permitted", "shared", "allow sharing"],
        },
    },
    "timing_slots": {
        "required": ["template_name", "degree_level", "slot_order", "label", "start_time", "end_time", "slot_type"],
        "fields": {
            "template_name": ["template name", "schedule name", "timing name", "academic shift"],
            "degree_level": ["degree level", "level", "program level"],
            "academic_window": ["academic window", "window", "time window"],
            "slot_order": ["slot order", "order", "period", "period no", "sl no"],
            "label": ["label", "slot label", "period name"],
            "start_time": ["start time", "from", "start"],
            "end_time": ["end time", "to", "end"],
            "slot_type": ["slot type", "type", "category"],
            "duration_minutes": ["duration", "duration minutes", "mins"],
        },
    },
}


def save_uploaded_spreadsheet(filename: str, content: bytes) -> Tuple[str, Path]:
    upload_id = str(uuid.uuid4())
    ext = Path(filename).suffix.lower() or ".xlsx"
    dest = UPLOAD_DIR / f"{upload_id}{ext}"
    dest.write_bytes(content)
    return upload_id, dest


def find_uploaded_file(upload_id: str) -> Path:
    matches = list(UPLOAD_DIR.glob(f"{upload_id}.*"))
    if not matches:
        raise FileNotFoundError(f"Uploaded file {upload_id} not found")
    return matches[0]


def read_spreadsheet_sheets(file_path: Path) -> Dict[str, Any]:
    ext = file_path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(file_path, dtype=str).fillna("")
        return {
            "sheets": ["Sheet1"],
            "columns_by_sheet": {"Sheet1": list(df.columns)},
            "preview_by_sheet": {"Sheet1": df.head(5).to_dict(orient="records")},
            "row_counts": {"Sheet1": len(df)},
        }
    xl = pd.ExcelFile(file_path)
    columns_by_sheet = {}
    preview_by_sheet = {}
    row_counts = {}
    for sheet in xl.sheet_names:
        df = pd.read_excel(file_path, sheet_name=sheet, dtype=str).fillna("")
        columns_by_sheet[sheet] = [str(c).strip() for c in df.columns]
        df.columns = columns_by_sheet[sheet]
        preview_by_sheet[sheet] = df.head(5).to_dict(orient="records")
        row_counts[sheet] = len(df)
    return {
        "sheets": xl.sheet_names,
        "columns_by_sheet": columns_by_sheet,
        "preview_by_sheet": preview_by_sheet,
        "row_counts": row_counts,
    }


def suggest_column_mapping(module_type: str, columns: List[str]) -> Dict[str, str]:
    schema = MODULE_SCHEMAS.get(module_type)
    if not schema:
        return {}
    normalized_cols = {c.lower().strip(): c for c in columns}
    mapping: Dict[str, str] = {}
    for sys_field, synonyms in schema["fields"].items():
        # Exact match on system field name or synonyms
        if sys_field.lower() in normalized_cols:
            mapping[sys_field] = normalized_cols[sys_field.lower()]
            continue
        for syn in synonyms:
            if syn.lower() in normalized_cols:
                mapping[sys_field] = normalized_cols[syn.lower()]
                break
        if sys_field not in mapping:
            # Partial substring fallback
            for norm_col, orig_col in normalized_cols.items():
                if any(syn in norm_col for syn in synonyms):
                    mapping[sys_field] = orig_col
                    break
    return mapping


def _load_dataframe(file_path: Path, sheet_name: str) -> pd.DataFrame:
    if file_path.suffix.lower() == ".csv":
        df = pd.read_csv(file_path, dtype=str).fillna("")
    else:
        df = pd.read_excel(file_path, sheet_name=sheet_name, dtype=str).fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _to_bool(val: Any, default: bool = False) -> bool:
    s = str(val).strip().lower()
    if s in ("1", "true", "yes", "y", "required"):
        return True
    if s in ("0", "false", "no", "n", ""):
        return False
    return default


def _to_int(val: Any, default: int = 0) -> int:
    try:
        if str(val).strip() == "":
            return default
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def _to_float(val: Any, default: float = 0.0) -> float:
    try:
        if str(val).strip() == "":
            return default
        return float(str(val).strip())
    except (ValueError, TypeError):
        return default


def _normalize_time_str(val: str) -> str:
    s = str(val).strip().upper()
    if not s:
        return ""
    # Handle HH:MM AM/PM or HH:MM
    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M", "%H:%M:%S"):
        try:
            from datetime import datetime
            return datetime.strptime(s, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return s


def generate_error_report_excel(errors: List[Dict[str, Any]]) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Validation Errors"
    headers = ["Row Number", "Field", "Value", "Error Message"]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="B91C1C")
    header_font = Font(bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
    for err in errors:
        ws.append([err.get("row"), err.get("field"), err.get("value", ""), err.get("error")])
    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 60)

    report_id = f"error_report_{uuid.uuid4().hex[:8]}.xlsx"
    out_path = EXPORT_DIR / report_id
    wb.save(out_path)
    return report_id


def import_mapped_records(
    db: Session,
    module_type: str,
    df: pd.DataFrame,
    column_mapping: Dict[str, str],
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    program_id: Optional[int] = None,
    import_mode: str = "upsert",
) -> Dict[str, Any]:
    """
    Validate and import rows from dataframe using explicit column_mapping.
    Never silently drops invalid rows; reports all errors and creates a downloadable error report.
    """
    schema = MODULE_SCHEMAS.get(module_type)
    if not schema:
        raise ValueError(f"Unsupported module type: {module_type}")

    errors: List[Dict[str, Any]] = []
    imported_count = 0
    updated_count = 0

    def get_val(row: pd.Series, sys_field: str) -> str:
        excel_col = column_mapping.get(sys_field)
        if not excel_col or excel_col not in row:
            return ""
        return str(row[excel_col]).strip()

    # Cache lookups
    depts = {d.name.lower(): d for d in db.query(Department).all()}
    for d in db.query(Department).all():
        depts[d.code.lower()] = d
    shifts = {s.name.lower(): s for s in db.query(FacultyShift).all()}

    if not academic_year_id:
        active_ay = db.query(AcademicYear).filter(AcademicYear.is_active == True).first()
        academic_year_id = active_ay.id if active_ay else None

    seen_keys = set()

    for idx, row in df.iterrows():
        row_num = idx + 2  # Excel 1-based + header row
        # Check mandatory fields
        row_has_error = False
        for req in schema["required"]:
            if not get_val(row, req):
                errors.append(
                    {
                        "row": row_num,
                        "field": req,
                        "value": "",
                        "error": f"Mandatory field '{req}' is missing or empty.",
                    }
                )
                row_has_error = True
        if row_has_error:
            continue

        try:
            if module_type == "faculty_shift":
                name = get_val(row, "name")
                st = _normalize_time_str(get_val(row, "start_time"))
                et = _normalize_time_str(get_val(row, "end_time"))
                if name.lower() in seen_keys:
                    errors.append({"row": row_num, "field": "name", "value": name, "error": "Duplicate shift in file."})
                    continue
                seen_keys.add(name.lower())
                existing = db.query(FacultyShift).filter(FacultyShift.name == name).first()
                if existing and import_mode == "add_new":
                    errors.append({"row": row_num, "field": "name", "value": name, "error": "Shift already exists (Add New mode)."})
                    continue
                if not existing and import_mode == "update_existing":
                    errors.append({"row": row_num, "field": "name", "value": name, "error": "Shift not found to update (Update Existing mode)."})
                    continue
                if existing:
                    existing.start_time = st
                    existing.end_time = et
                    existing.description = get_val(row, "description")
                    updated_count += 1
                else:
                    db.add(FacultyShift(name=name, start_time=st, end_time=et, description=get_val(row, "description")))
                    imported_count += 1

            elif module_type == "faculty_master":
                fcode = get_val(row, "faculty_code")
                fname = get_val(row, "name")
                dname = get_val(row, "department")
                dept = depts.get(dname.lower()) or (db.query(Department).filter(Department.id == department_id).first() if department_id else None)
                if not dept:
                    errors.append({"row": row_num, "field": "department", "value": dname, "error": f"Unknown department '{dname}'."})
                    continue
                if fcode.lower() in seen_keys:
                    errors.append({"row": row_num, "field": "faculty_code", "value": fcode, "error": "Duplicate Faculty ID in file."})
                    continue
                seen_keys.add(fcode.lower())

                emp_raw = get_val(row, "employment_type").lower()
                emp_type = "Part-Time" if "part" in emp_raw else "Full-Time"
                shift_name = get_val(row, "shift")
                shift_obj = shifts.get(shift_name.lower()) if shift_name else None
                if shift_name and not shift_obj:
                    # Try matching by time substring
                    for s_obj in db.query(FacultyShift).all():
                        if shift_name.replace(" ", "") in s_obj.name.replace(" ", ""):
                            shift_obj = s_obj
                            break
                days_raw = get_val(row, "working_days")
                working_days = [d.strip() for d in days_raw.split(",") if d.strip()] if days_raw else ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

                existing = db.query(Faculty).filter(Faculty.faculty_code == fcode).first()
                if existing and import_mode == "add_new":
                    errors.append({"row": row_num, "field": "faculty_code", "value": fcode, "error": "Faculty ID already exists (Add New mode)."})
                    continue
                if not existing and import_mode == "update_existing":
                    errors.append({"row": row_num, "field": "faculty_code", "value": fcode, "error": "Faculty ID not found to update (Update Existing mode)."})
                    continue
                if existing:
                    existing.name = fname
                    existing.email = get_val(row, "email") or existing.email
                    existing.department_id = dept.id
                    existing.designation = get_val(row, "designation") or existing.designation
                    existing.employment_type = emp_type
                    if shift_obj:
                        existing.shift_id = shift_obj.id
                    existing.working_days = working_days
                    existing.max_weekly_hours = _to_float(get_val(row, "max_weekly_hours"), 18.0 if emp_type == "Full-Time" else 9.0)
                    existing.min_weekly_hours = _to_float(get_val(row, "min_weekly_hours"), 6.0 if emp_type == "Full-Time" else 3.0)
                    updated_count += 1
                else:
                    db.add(
                        Faculty(
                            faculty_code=fcode,
                            name=fname,
                            email=get_val(row, "email") or None,
                            department_id=dept.id,
                            designation=get_val(row, "designation") or "Assistant Professor",
                            employment_type=emp_type,
                            shift_id=shift_obj.id if shift_obj else None,
                            working_days=working_days,
                            max_weekly_hours=_to_float(get_val(row, "max_weekly_hours"), 18.0 if emp_type == "Full-Time" else 9.0),
                            min_weekly_hours=_to_float(get_val(row, "min_weekly_hours"), 6.0 if emp_type == "Full-Time" else 3.0),
                        )
                    )
                    imported_count += 1

            elif module_type == "venue_master":
                vcode = get_val(row, "venue_code")
                if vcode.lower() in seen_keys:
                    errors.append({"row": row_num, "field": "venue_code", "value": vcode, "error": "Duplicate Venue ID in file."})
                    continue
                seen_keys.add(vcode.lower())
                dname = get_val(row, "department")
                dept = depts.get(dname.lower()) if dname else None
                vtype_raw = get_val(row, "venue_type").lower()
                if "computer" in vtype_raw or "comp lab" in vtype_raw:
                    vtype = "Computer Laboratory"
                elif "lab" in vtype_raw:
                    vtype = "Specialized Laboratory"
                else:
                    vtype = "Classroom"

                existing = db.query(Venue).filter(Venue.venue_code == vcode).first()
                if existing and import_mode == "add_new":
                    errors.append({"row": row_num, "field": "venue_code", "value": vcode, "error": "Venue ID already exists (Add New mode)."})
                    continue
                if not existing and import_mode == "update_existing":
                    errors.append({"row": row_num, "field": "venue_code", "value": vcode, "error": "Venue ID not found to update (Update Existing mode)."})
                    continue
                if existing:
                    existing.name = get_val(row, "name")
                    existing.building = get_val(row, "building")
                    existing.block = get_val(row, "block") or "Main"
                    existing.floor = get_val(row, "floor")
                    existing.department_id = dept.id if dept else None
                    existing.venue_type = vtype
                    existing.seating_capacity = _to_int(get_val(row, "seating_capacity"), 60)
                    existing.computer_capacity = _to_int(get_val(row, "computer_capacity"), 0)
                    existing.facilities = get_val(row, "facilities")
                    existing.sharing_permitted = _to_bool(get_val(row, "sharing_permitted"), False)
                    updated_count += 1
                else:
                    db.add(
                        Venue(
                            venue_code=vcode,
                            name=get_val(row, "name"),
                            building=get_val(row, "building"),
                            block=get_val(row, "block") or "Main",
                            floor=get_val(row, "floor"),
                            department_id=dept.id if dept else None,
                            venue_type=vtype,
                            seating_capacity=_to_int(get_val(row, "seating_capacity"), 60),
                            computer_capacity=_to_int(get_val(row, "computer_capacity"), 0),
                            facilities=get_val(row, "facilities"),
                            sharing_permitted=_to_bool(get_val(row, "sharing_permitted"), False),
                        )
                    )
                    imported_count += 1

            elif module_type == "program_master":
                if not academic_year_id:
                    errors.append({"row": row_num, "field": "academic_year", "value": "", "error": "No active Academic Year specified."})
                    continue
                dname = get_val(row, "department")
                dept = depts.get(dname.lower()) or (db.query(Department).filter(Department.id == department_id).first() if department_id else None)
                if not dept:
                    errors.append({"row": row_num, "field": "department", "value": dname, "error": f"Unknown department '{dname}'."})
                    continue
                abbr = get_val(row, "abbreviation")
                sem = _to_int(get_val(row, "semester"), 1)
                sec = get_val(row, "section") or "A"
                win = get_val(row, "academic_window")
                tmpl = None
                if win:
                    tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.academic_window.ilike(f"%{win}%")).first()
                existing = (
                    db.query(Program)
                    .filter(
                        Program.academic_year_id == academic_year_id,
                        Program.department_id == dept.id,
                        Program.abbreviation == abbr,
                        Program.semester == sem,
                        Program.section == sec,
                    )
                    .first()
                )
                if existing and import_mode == "add_new":
                    errors.append({"row": row_num, "field": "abbreviation", "value": f"{abbr} S{sem}", "error": "Program already exists (Add New mode)."})
                    continue
                if not existing and import_mode == "update_existing":
                    errors.append({"row": row_num, "field": "abbreviation", "value": f"{abbr} S{sem}", "error": "Program not found to update (Update Existing mode)."})
                    continue
                if existing:
                    existing.name = get_val(row, "name")
                    existing.degree_level = get_val(row, "degree_level")
                    existing.student_strength = _to_int(get_val(row, "student_strength"), 60)
                    existing.teaching_days = _to_int(get_val(row, "teaching_days"), 6)
                    if tmpl:
                        existing.time_slot_template_id = tmpl.id
                    updated_count += 1
                else:
                    db.add(
                        Program(
                            department_id=dept.id,
                            academic_year_id=academic_year_id,
                            name=get_val(row, "name"),
                            abbreviation=abbr,
                            degree_level=get_val(row, "degree_level"),
                            semester=sem,
                            section=sec,
                            student_strength=_to_int(get_val(row, "student_strength"), 60),
                            teaching_days=_to_int(get_val(row, "teaching_days"), 6),
                            time_slot_template_id=tmpl.id if tmpl else None,
                        )
                    )
                    imported_count += 1

            elif module_type == "teaching_scheme":
                if not academic_year_id:
                    errors.append({"row": row_num, "field": "academic_year", "value": "", "error": "No active Academic Year specified."})
                    continue
                prog_obj = None
                if program_id:
                    prog_obj = db.query(Program).filter(Program.id == program_id).first()
                if not prog_obj:
                    pname = get_val(row, "program")
                    sem = _to_int(get_val(row, "semester"), 1)
                    sec = get_val(row, "section") or "A"
                    prog_obj = (
                        db.query(Program)
                        .filter(
                            Program.academic_year_id == academic_year_id,
                            (Program.name.ilike(pname) | Program.abbreviation.ilike(pname)),
                            Program.semester == sem,
                            Program.section == sec,
                        )
                        .first()
                    )
                if not prog_obj:
                    errors.append({"row": row_num, "field": "program", "value": get_val(row, "program"), "error": "Matching program and semester not found."})
                    continue

                scode = get_val(row, "subject_code")
                dedup_key = f"{prog_obj.id}:{scode.lower()}"
                if dedup_key in seen_keys:
                    errors.append({"row": row_num, "field": "subject_code", "value": scode, "error": "Duplicate Subject Code for same program in file."})
                    continue
                seen_keys.add(dedup_key)

                strength = _to_int(get_val(row, "student_strength"), prog_obj.student_strength)
                req_cap = _to_int(get_val(row, "required_capacity"), strength)
                existing = (
                    db.query(TeachingSchemeEntry)
                    .filter(
                        TeachingSchemeEntry.academic_year_id == academic_year_id,
                        TeachingSchemeEntry.program_id == prog_obj.id,
                        TeachingSchemeEntry.subject_code == scode,
                    )
                    .first()
                )
                if existing and import_mode == "add_new":
                    errors.append({"row": row_num, "field": "subject_code", "value": scode, "error": "Subject already exists for program & academic year (Add New mode)."})
                    continue
                if not existing and import_mode == "update_existing":
                    errors.append({"row": row_num, "field": "subject_code", "value": scode, "error": "Subject not found to update (Update Existing mode)."})
                    continue
                fields_data = {
                    "academic_year_id": academic_year_id,
                    "department_id": prog_obj.department_id,
                    "program_id": prog_obj.id,
                    "subject_code": scode,
                    "subject_name": get_val(row, "subject_name"),
                    "subject_type": get_val(row, "subject_type"),
                    "weekly_theory_lectures": _to_int(get_val(row, "weekly_theory_lectures"), 0),
                    "weekly_practical_hours": _to_int(get_val(row, "weekly_practical_hours"), 0),
                    "practical_batch_required": _to_bool(get_val(row, "practical_batch_required"), False),
                    "lecture_duration_mins": _to_int(get_val(row, "lecture_duration_mins"), 50),
                    "practical_duration_mins": _to_int(get_val(row, "practical_duration_mins"), 100),
                    "practical_slots_per_session": _to_int(get_val(row, "practical_slots_per_session"), 2),
                    "student_strength": strength,
                    "venue_type_required": get_val(row, "venue_type_required") or ("Laboratory" if _to_int(get_val(row, "weekly_practical_hours"), 0) > 0 and _to_int(get_val(row, "weekly_theory_lectures"), 0) == 0 else "Classroom"),
                    "required_capacity": req_cap,
                }
                if existing:
                    for k, v in fields_data.items():
                        setattr(existing, k, v)
                    scheme_obj = existing
                    updated_count += 1
                else:
                    scheme_obj = TeachingSchemeEntry(**fields_data)
                    db.add(scheme_obj)
                    db.flush()
                    imported_count += 1

                # Optional inline faculty allocation
                fac_ref = get_val(row, "faculty_allocation")
                if fac_ref:
                    for token in [t.strip() for t in fac_ref.split(",") if t.strip()]:
                        fac = db.query(Faculty).filter((Faculty.faculty_code.ilike(token)) | (Faculty.name.ilike(token))).first()
                        if fac:
                            exists_alloc = (
                                db.query(FacultySubjectAllocation)
                                .filter(
                                    FacultySubjectAllocation.faculty_id == fac.id,
                                    FacultySubjectAllocation.teaching_scheme_entry_id == scheme_obj.id,
                                )
                                .first()
                            )
                            if not exists_alloc:
                                db.add(
                                    FacultySubjectAllocation(
                                        academic_year_id=academic_year_id,
                                        faculty_id=fac.id,
                                        teaching_scheme_entry_id=scheme_obj.id,
                                        subject_type="Both",
                                    )
                                )
                        else:
                            errors.append({"row": row_num, "field": "faculty_allocation", "value": token, "error": f"Faculty '{token}' not found; subject imported without this allocation."})

            elif module_type == "faculty_allocation":
                fcode = get_val(row, "faculty_code")
                fname = get_val(row, "faculty_name")
                fac = db.query(Faculty).filter((Faculty.faculty_code.ilike(fcode)) | (Faculty.name.ilike(fname))).first()
                if not fac:
                    errors.append({"row": row_num, "field": "faculty_code", "value": fcode or fname, "error": "Faculty not found."})
                    continue
                scode = get_val(row, "subject_code")
                prog_name = get_val(row, "program")
                sem = _to_int(get_val(row, "semester"), 0)
                q = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.subject_code.ilike(scode))
                if academic_year_id:
                    q = q.filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
                if prog_name and sem:
                    q = q.join(Program).filter((Program.name.ilike(prog_name) | Program.abbreviation.ilike(prog_name)), Program.semester == sem)
                scheme_obj = q.first()
                if not scheme_obj:
                    errors.append({"row": row_num, "field": "subject_code", "value": scode, "error": f"Teaching scheme subject '{scode}' not found."})
                    continue

                stype = get_val(row, "subject_type") or "Both"
                existing = (
                    db.query(FacultySubjectAllocation)
                    .filter(
                        FacultySubjectAllocation.faculty_id == fac.id,
                        FacultySubjectAllocation.teaching_scheme_entry_id == scheme_obj.id,
                        FacultySubjectAllocation.subject_type == stype,
                    )
                    .first()
                )
                req_lec = _to_int(get_val(row, "assigned_weekly_lectures"), 0) or None
                if existing:
                    existing.assigned_weekly_lectures = req_lec
                    updated_count += 1
                else:
                    db.add(
                        FacultySubjectAllocation(
                            academic_year_id=scheme_obj.academic_year_id,
                            faculty_id=fac.id,
                            teaching_scheme_entry_id=scheme_obj.id,
                            subject_type=stype,
                            assigned_weekly_lectures=req_lec,
                        )
                    )
                    imported_count += 1

            elif module_type == "student_strength":
                pname = get_val(row, "program")
                sem = _to_int(get_val(row, "semester"), 1)
                sec = get_val(row, "section") or "A"
                strength = _to_int(get_val(row, "student_strength"), 0)
                max_batch = _to_int(get_val(row, "max_batch_size"), 30)
                prog_obj = (
                    db.query(Program)
                    .filter(
                        (Program.name.ilike(pname) | Program.abbreviation.ilike(pname)),
                        Program.semester == sem,
                        Program.section == sec,
                    )
                    .first()
                )
                if not prog_obj:
                    errors.append({"row": row_num, "field": "program", "value": pname, "error": f"Program '{pname}' Sem {sem} Sec {sec} not found."})
                    continue
                prog_obj.student_strength = strength
                scode = get_val(row, "subject_code")
                scheme_id = None
                if scode:
                    s_obj = db.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.program_id == prog_obj.id, TeachingSchemeEntry.subject_code.ilike(scode)).first()
                    if s_obj:
                        s_obj.student_strength = strength
                        scheme_id = s_obj.id
                generate_and_save_batches(db, prog_obj.id, scheme_id, strength, max_batch, force_bifurcation=bool(scheme_id))
                updated_count += 1

            elif module_type == "timing_slots":
                tname = get_val(row, "template_name")
                dlevel = get_val(row, "degree_level") or "Bachelors"
                win = get_val(row, "academic_window") or f"{get_val(row, 'start_time')} - {get_val(row, 'end_time')}"
                st = _normalize_time_str(get_val(row, "start_time"))
                et = _normalize_time_str(get_val(row, "end_time"))
                tmpl = db.query(TimeSlotTemplate).filter(TimeSlotTemplate.name == tname).first()
                if not tmpl:
                    tmpl = TimeSlotTemplate(
                        name=tname,
                        degree_level=dlevel,
                        academic_window=win,
                        start_time=st,
                        end_time=et,
                    )
                    db.add(tmpl)
                    db.flush()
                order_no = _to_int(get_val(row, "slot_order"), 1)
                dur = _to_int(get_val(row, "duration_minutes"), 50)
                existing_slot = db.query(TimeSlot).filter(TimeSlot.template_id == tmpl.id, TimeSlot.slot_order == order_no).first()
                if existing_slot:
                    existing_slot.label = get_val(row, "label")
                    existing_slot.start_time = st
                    existing_slot.end_time = et
                    existing_slot.slot_type = get_val(row, "slot_type").lower()
                    existing_slot.duration_minutes = dur
                    updated_count += 1
                else:
                    db.add(
                        TimeSlot(
                            template_id=tmpl.id,
                            slot_order=order_no,
                            label=get_val(row, "label"),
                            start_time=st,
                            end_time=et,
                            slot_type=get_val(row, "slot_type").lower(),
                            duration_minutes=dur,
                        )
                    )
                    imported_count += 1
                # Update overall start/end bounds
                if st and (not tmpl.start_time or st < tmpl.start_time):
                    tmpl.start_time = st
                if et and (not tmpl.end_time or et > tmpl.end_time):
                    tmpl.end_time = et

        except Exception as exc:
            errors.append({"row": row_num, "field": "row", "value": "", "error": str(exc)})

    db.commit()
    error_report_file = generate_error_report_excel(errors) if errors else None

    return {
        "module_type": module_type,
        "total_rows": len(df),
        "imported": imported_count,
        "updated": updated_count,
        "error_count": len(errors),
        "errors": errors,
        "error_report_file": error_report_file,
    }


def export_timetable_standard_excel(
    db: Session,
    version_id: int,
    program_id: Optional[int] = None,
) -> Path:
    version = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not version:
        raise ValueError("Timetable version not found")

    q = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id)
    if program_id:
        q = q.filter(TimetableSlot.program_id == program_id)
    slots = q.all()

    wb = openpyxl.Workbook()
    # Remove default sheet after creating per-program sheets
    default_ws = wb.active

    slots_by_prog: Dict[int, List[TimetableSlot]] = {}
    for s in slots:
        slots_by_prog.setdefault(s.program_id, []).append(s)

    days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    header_fill = PatternFill("solid", fgColor="1E3A8A")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    if not slots_by_prog:
        default_ws.title = "Empty Timetable"
        default_ws.append(["No scheduled slots in this timetable version."])
    else:
        for pid, pslots in slots_by_prog.items():
            prog = db.query(Program).filter(Program.id == pid).first()
            sheet_title = f"{prog.abbreviation}_S{prog.semester}_{prog.section}"[:31] if prog else f"Prog_{pid}"
            ws = wb.create_sheet(title=sheet_title)
            ws.append([f"UNIVERSITY TIMETABLE - {prog.name if prog else ''} (Sem {prog.semester if prog else ''}, Sec {prog.section if prog else ''})"])
            ws["A1"].font = Font(bold=True, size=13, color="1E3A8A")
            ws.append([f"Version: {version.name} | Status: {version.status}"])
            ws.append([])

            headers = ["Time Slot"] + days_order
            ws.append(headers)
            for cell in ws[4]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = thin_border

            # Collect unique time ranges sorted
            time_keys = sorted({(s.start_time, s.end_time) for s in pslots})
            for row_idx, (st, et) in enumerate(time_keys, start=5):
                ws.cell(row=row_idx, column=1, value=f"{st} - {et}").font = Font(bold=True)
                ws.cell(row=row_idx, column=1).border = thin_border
                ws.cell(row=row_idx, column=1).alignment = Alignment(horizontal="center", vertical="center")
                for col_idx, day in enumerate(days_order, start=2):
                    matching = [s for s in pslots if s.day_of_week == day and s.start_time == st]
                    lines = []
                    for m in matching:
                        batch_lbl = f" [{m.batch.batch_name}]" if m.batch else ""
                        lines.append(
                            f"{m.scheme_entry.subject_code} ({m.session_type}){batch_lbl}\n"
                            f"{m.scheme_entry.subject_name}\n"
                            f"Fac: {m.faculty.name} | Room: {m.venue.venue_code}"
                        )
                    c = ws.cell(row=row_idx, column=col_idx, value="\n---\n".join(lines))
                    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                    c.border = thin_border
                ws.row_dimensions[row_idx].height = 55
            ws.column_dimensions["A"].width = 18
            for col_idx in range(2, 8):
                col_letter = openpyxl.utils.get_column_letter(col_idx)
                ws.column_dimensions[col_letter].width = 28

        wb.remove(default_ws)

    out_path = EXPORT_DIR / f"timetable_v{version_id}_{uuid.uuid4().hex[:6]}.xlsx"
    wb.save(out_path)
    return out_path


def export_timetable_csv(db: Session, version_id: int, program_id: Optional[int] = None) -> Path:
    q = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id)
    if program_id:
        q = q.filter(TimetableSlot.program_id == program_id)
    rows = []
    for s in q.all():
        rows.append(
            {
                "Program": f"{s.program.abbreviation} Sem {s.program.semester} {s.program.section}",
                "Day": s.day_of_week,
                "Start Time": s.start_time,
                "End Time": s.end_time,
                "Subject Code": s.scheme_entry.subject_code,
                "Subject Name": s.scheme_entry.subject_name,
                "Session Type": s.session_type,
                "Batch": s.batch.batch_name if s.batch else "All",
                "Faculty": s.faculty.name,
                "Venue": f"{s.venue.venue_code} ({s.venue.building} - {s.venue.floor})",
            }
        )
    df = pd.DataFrame(rows)
    out_path = EXPORT_DIR / f"timetable_v{version_id}_{uuid.uuid4().hex[:6]}.csv"
    df.to_csv(out_path, index=False)
    return out_path


def export_timetable_pdf(db: Session, version_id: int, program_id: Optional[int] = None) -> Path:
    version = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    q = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id)
    if program_id:
        q = q.filter(TimetableSlot.program_id == program_id)
    slots = q.all()

    out_path = EXPORT_DIR / f"timetable_v{version_id}_{uuid.uuid4().hex[:6]}.pdf"
    doc = SimpleDocTemplate(str(out_path), pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"University Timetable Report - {version.name if version else ''}", styles["Title"]),
        Spacer(1, 10),
    ]
    data = [["Program", "Day", "Time", "Subject", "Type", "Batch", "Faculty", "Venue"]]
    for s in sorted(slots, key=lambda x: (x.program_id, x.day_of_week, x.start_time)):
        data.append(
            [
                f"{s.program.abbreviation} S{s.program.semester}",
                s.day_of_week[:3],
                f"{s.start_time}-{s.end_time}",
                f"{s.scheme_entry.subject_code} {s.scheme_entry.subject_name[:24]}",
                s.session_type,
                s.batch.batch_name if s.batch else "Full",
                s.faculty.name[:22],
                s.venue.venue_code,
            ]
        )
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return out_path


def preview_import_diff(
    db: Session,
    module_type: str,
    df: pd.DataFrame,
    column_mapping: Dict[str, str],
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    program_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Compare incoming spreadsheet rows against existing DB records using unique keys
    and return a field-level diff table (Field | Existing Value | New Value) before updating.
    """
    def get_val(row: pd.Series, sys_field: str) -> str:
        excel_col = column_mapping.get(sys_field)
        if not excel_col or excel_col not in row:
            return ""
        return str(row[excel_col]).strip()

    if not academic_year_id:
        active_ay = db.query(AcademicYear).filter(AcademicYear.is_active == True).first()
        academic_year_id = active_ay.id if active_ay else None

    depts = {d.name.lower(): d for d in db.query(Department).all()}
    for d in db.query(Department).all():
        depts[d.code.lower()] = d
    shifts = {s.name.lower(): s for s in db.query(FacultyShift).all()}

    items: List[Dict[str, Any]] = []
    for idx, row in df.iterrows():
        row_num = idx + 2
        if module_type == "faculty_master":
            fcode = get_val(row, "faculty_code")
            if not fcode:
                continue
            existing = db.query(Faculty).filter(Faculty.faculty_code == fcode).first()
            new_name = get_val(row, "name")
            new_shift = get_val(row, "shift")
            new_emp = "Part-Time" if "part" in get_val(row, "employment_type").lower() else "Full-Time"
            new_dept = get_val(row, "department")
            if not existing:
                items.append({"row": row_num, "key": fcode, "action": "CREATE", "changes": [{"field": "Faculty Name", "existing": "—", "new": new_name}]})
            else:
                changes = []
                if new_name and new_name != existing.name:
                    changes.append({"field": "Faculty Name", "existing": existing.name, "new": new_name})
                old_shift = existing.shift.name if existing.shift else ""
                if new_shift and new_shift.lower() != old_shift.lower():
                    changes.append({"field": "Shift", "existing": old_shift or "Unassigned", "new": new_shift})
                if get_val(row, "employment_type") and new_emp != existing.employment_type:
                    changes.append({"field": "Employment Type", "existing": existing.employment_type, "new": new_emp})
                old_dept = existing.department.name if existing.department else ""
                if new_dept and new_dept.lower() not in (old_dept.lower(), (existing.department.code.lower() if existing.department else "")):
                    changes.append({"field": "Department", "existing": old_dept, "new": new_dept})
                items.append({"row": row_num, "key": fcode, "action": "UPDATE" if changes else "UNCHANGED", "changes": changes})

        elif module_type == "venue_master":
            vcode = get_val(row, "venue_code")
            if not vcode:
                continue
            existing = db.query(Venue).filter(Venue.venue_code == vcode).first()
            if not existing:
                items.append({"row": row_num, "key": vcode, "action": "CREATE", "changes": [{"field": "Venue Name", "existing": "—", "new": get_val(row, "name")}]})
            else:
                changes = []
                if get_val(row, "name") and get_val(row, "name") != existing.name:
                    changes.append({"field": "Venue Name", "existing": existing.name, "new": get_val(row, "name")})
                new_cap = _to_int(get_val(row, "seating_capacity"), existing.seating_capacity)
                if new_cap != existing.seating_capacity:
                    changes.append({"field": "Seating Capacity", "existing": str(existing.seating_capacity), "new": str(new_cap)})
                if get_val(row, "floor") and get_val(row, "floor") != existing.floor:
                    changes.append({"field": "Floor", "existing": existing.floor, "new": get_val(row, "floor")})
                items.append({"row": row_num, "key": vcode, "action": "UPDATE" if changes else "UNCHANGED", "changes": changes})

        elif module_type == "teaching_scheme":
            scode = get_val(row, "subject_code")
            if not scode:
                continue
            prog_obj = db.query(Program).filter(Program.id == program_id).first() if program_id else None
            if not prog_obj:
                pname = get_val(row, "program")
                sem = _to_int(get_val(row, "semester"), 1)
                sec = get_val(row, "section") or "A"
                prog_obj = db.query(Program).filter(
                    Program.academic_year_id == academic_year_id,
                    (Program.name.ilike(pname) | Program.abbreviation.ilike(pname)),
                    Program.semester == sem,
                    Program.section == sec,
                ).first()
            existing = (
                db.query(TeachingSchemeEntry)
                .filter(
                    TeachingSchemeEntry.academic_year_id == academic_year_id,
                    TeachingSchemeEntry.program_id == prog_obj.id,
                    TeachingSchemeEntry.subject_code == scode,
                )
                .first()
                if prog_obj else None
            )
            if not existing:
                items.append({"row": row_num, "key": scode, "action": "CREATE", "changes": [{"field": "Subject Name", "existing": "—", "new": get_val(row, "subject_name")}]})
            else:
                changes = []
                if get_val(row, "subject_name") and get_val(row, "subject_name") != existing.subject_name:
                    changes.append({"field": "Subject Name", "existing": existing.subject_name, "new": get_val(row, "subject_name")})
                nl = _to_int(get_val(row, "weekly_theory_lectures"), existing.weekly_theory_lectures)
                if nl != existing.weekly_theory_lectures:
                    changes.append({"field": "Weekly Theory", "existing": str(existing.weekly_theory_lectures), "new": str(nl)})
                np = _to_int(get_val(row, "weekly_practical_hours"), existing.weekly_practical_hours)
                if np != existing.weekly_practical_hours:
                    changes.append({"field": "Weekly Practical", "existing": str(existing.weekly_practical_hours), "new": str(np)})
                items.append({"row": row_num, "key": scode, "action": "UPDATE" if changes else "UNCHANGED", "changes": changes})

        elif module_type == "program_master":
            abbr = get_val(row, "abbreviation")
            sem = _to_int(get_val(row, "semester"), 1)
            sec = get_val(row, "section") or "A"
            dname = get_val(row, "department")
            dept = depts.get(dname.lower()) if dname else None
            existing = (
                db.query(Program)
                .filter(
                    Program.academic_year_id == academic_year_id,
                    Program.department_id == dept.id,
                    Program.abbreviation == abbr,
                    Program.semester == sem,
                    Program.section == sec,
                )
                .first()
                if dept else None
            )
            key = f"{abbr} S{sem} {sec}"
            if not existing:
                items.append({"row": row_num, "key": key, "action": "CREATE", "changes": [{"field": "Program Name", "existing": "—", "new": get_val(row, "name")}]})
            else:
                changes = []
                if get_val(row, "name") and get_val(row, "name") != existing.name:
                    changes.append({"field": "Program Name", "existing": existing.name, "new": get_val(row, "name")})
                ns = _to_int(get_val(row, "student_strength"), existing.student_strength)
                if ns != existing.student_strength:
                    changes.append({"field": "Student Strength", "existing": str(existing.student_strength), "new": str(ns)})
                items.append({"row": row_num, "key": key, "action": "UPDATE" if changes else "UNCHANGED", "changes": changes})

    return {
        "module_type": module_type,
        "summary": {
            "create": sum(1 for i in items if i["action"] == "CREATE"),
            "update": sum(1 for i in items if i["action"] == "UPDATE"),
            "unchanged": sum(1 for i in items if i["action"] == "UNCHANGED"),
        },
        "items": items,
    }


def export_master_data_excel(
    db: Session,
    module_type: str,
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    program_id: Optional[int] = None,
) -> Path:
    """Export any master module's current database records cleanly to Excel (.xlsx)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = module_type[:31]
    headers: List[str] = []
    rows: List[List[Any]] = []

    if module_type == "faculty_master":
        headers = ["Faculty ID", "Faculty Name", "Email", "Department", "Designation", "Employment Type", "Assigned Shift", "Working Days", "Min Hours", "Max Hours", "Active"]
        q = db.query(Faculty)
        if department_id:
            q = q.filter(Faculty.department_id == department_id)
        for f in q.order_by(Faculty.faculty_code).all():
            rows.append([f.faculty_code, f.name, f.email or "", f.department.name if f.department else "", f.designation, f.employment_type, f.shift.name if f.shift else "", ", ".join(f.working_days or []), f.min_weekly_hours, f.max_weekly_hours, f.is_active])
    elif module_type == "departments":
        headers = ["Code", "Department Name", "HOD", "Description", "Active"]
        for d in db.query(Department).all():
            rows.append([d.code, d.name, getattr(d, "head_name", "") or "", d.description or "", d.is_active])
    elif module_type == "program_master":
        headers = ["Academic Year", "Department", "Program Name", "Abbreviation", "Degree Level", "Semester", "Section", "Student Strength", "Max Block Size", "Teaching Days", "Academic Window"]
        q = db.query(Program)
        if academic_year_id:
            q = q.filter(Program.academic_year_id == academic_year_id)
        if department_id:
            q = q.filter(Program.department_id == department_id)
        for p in q.all():
            rows.append([p.academic_year.label if p.academic_year else "", p.department.name if p.department else "", p.name, p.abbreviation, p.degree_level, p.semester, p.section, p.student_strength, getattr(p, "max_theory_block_size", 60), p.teaching_days, p.time_slot_template.academic_window if p.time_slot_template else ""])
    elif module_type == "teaching_scheme":
        headers = ["Sr No", "Academic Year", "Department", "Program", "Semester", "Subject Code", "Subject Name", "Short Name", "Category", "L.", "T.", "P.", "Contact Hours", "Credit", "CIE(TH)", "CIE(PR)", "ESE(TH)", "ESE(PR)", "Total Marks"]
        q = db.query(TeachingSchemeEntry)
        if academic_year_id:
            q = q.filter(TeachingSchemeEntry.academic_year_id == academic_year_id)
        if department_id:
            q = q.filter(TeachingSchemeEntry.department_id == department_id)
        if program_id:
            q = q.filter(TeachingSchemeEntry.program_id == program_id)
        for s in q.order_by(TeachingSchemeEntry.program_id, TeachingSchemeEntry.subject_code).all():
            rows.append([getattr(s, "sr_no", "") or "", s.academic_year.label if s.academic_year else "", s.department.code if s.department else "", s.program.abbreviation if s.program else "", s.program.semester if s.program else "", s.subject_code, s.subject_name, getattr(s, "short_name", "") or "", getattr(s, "category", "") or "", s.weekly_theory_lectures, getattr(s, "weekly_tutorials", 0), s.weekly_practical_hours, getattr(s, "contact_hours", 0.0), getattr(s, "credits", 0.0), getattr(s, "cie_theory", 0.0), getattr(s, "cie_practical", 0.0), getattr(s, "ese_theory", 0.0), getattr(s, "ese_practical", 0.0), getattr(s, "total_marks", 0.0)])
    elif module_type == "venue_master":
        headers = ["Venue ID", "Venue Name", "Building", "Block", "Floor", "Department", "Venue Type", "Seating Capacity", "Computer Capacity", "Sharing Permitted", "Status"]
        for v in db.query(Venue).order_by(Venue.building, Venue.floor, Venue.venue_code).all():
            rows.append([v.venue_code, v.name, v.building, v.block, v.floor, v.department.name if v.department else "Shared", v.venue_type, v.seating_capacity, v.computer_capacity, v.sharing_permitted, v.status])
    elif module_type == "faculty_shift":
        headers = ["Shift Name", "Start Time", "End Time", "Working Days", "Description", "Active"]
        for sh in db.query(FacultyShift).all():
            rows.append([sh.name, sh.start_time, sh.end_time, ", ".join(getattr(sh, "working_days", None) or []), sh.description or "", sh.is_active])
    elif module_type == "faculty_allocation":
        headers = ["Faculty ID", "Faculty Name", "Department", "Program", "Semester", "Subject Code", "Subject Name", "Subject Type", "Assigned Lectures"]
        q = db.query(FacultySubjectAllocation)
        if academic_year_id:
            q = q.filter(FacultySubjectAllocation.academic_year_id == academic_year_id)
        for a in q.all():
            rows.append([a.faculty.faculty_code, a.faculty.name, a.faculty.department.code if a.faculty.department else "", a.scheme_entry.program.abbreviation, a.scheme_entry.program.semester, a.scheme_entry.subject_code, a.scheme_entry.subject_name, a.subject_type, a.assigned_weekly_lectures or ""])
    elif module_type == "batches":
        headers = ["Program", "Subject Code", "Group Kind", "Batch / Block Name", "Student Count", "Max Limit", "Assigned Faculty"]
        for b in db.query(StudentBatch).all():
            rows.append([f"{b.program.abbreviation} S{b.program.semester} {b.program.section}", b.scheme_entry.subject_code if b.scheme_entry else "Program-Wide", getattr(b, "group_kind", "practical_batch"), b.batch_name, b.student_count, b.max_batch_size, b.assigned_faculty.name if getattr(b, "assigned_faculty", None) else ""])
    else:
        raise ValueError(f"Unsupported export module: {module_type}")

    ws.append(headers)
    fill = PatternFill("solid", fgColor="1E3A8A")
    font = Font(bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
    for r in rows:
        ws.append(r)
    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 48)

    out_path = EXPORT_DIR / f"export_{module_type}_{uuid.uuid4().hex[:6]}.xlsx"
    wb.save(out_path)
    return out_path
