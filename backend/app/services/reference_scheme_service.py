import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter
from sqlalchemy.orm import Session

from app.auth import record_audit
from app.config import EXPORT_DIR, TEMPLATE_DIR, UPLOAD_DIR
from app.models import (
    Department,
    Program,
    TeachingSchemeEntry,
    TeachingSchemeUpload,
    TimeSlotTemplate,
    User,
)
from app.services.batch_service import generate_and_save_batches


def _build_merge_map(ws) -> Dict[Tuple[int, int], Tuple[int, int]]:
    m_map: Dict[Tuple[int, int], Tuple[int, int]] = {}
    for rng in ws.merged_cells.ranges:
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                m_map[(r, c)] = (rng.min_row, rng.min_col)
    return m_map


def _cell_raw(ws, m_map: Dict[Tuple[int, int], Tuple[int, int]], r: int, c: int) -> Any:
    top_r, top_c = m_map.get((r, c), (r, c))
    return ws.cell(row=top_r, column=top_c).value


def _col_row_to_rc(ref: str) -> Tuple[int, int]:
    m = re.match(r"^\$?([A-Za-z]+)\$?(\d+)$", ref.strip())
    if not m:
        raise ValueError(f"Invalid cell ref: {ref}")
    return int(m.group(2)), column_index_from_string(m.group(1))


def _eval_formula(ws_val, ws_form, m_map, r: int, c: int, visited=None) -> Tuple[Any, Optional[str]]:
    """
    Evaluate simple Excel formulas (=SUM(...), =CONCATENATE(...), arithmetic) when cached
    data_only=True value is missing. Never returns a raw formula string.
    """
    if visited is None:
        visited = set()
    if (r, c) in visited:
        return 0.0, f"Circular formula at R{r}C{c}"
    visited.add((r, c))

    cached = _cell_raw(ws_val, m_map, r, c)
    raw_f = _cell_raw(ws_form, m_map, r, c)
    if cached is not None and not (isinstance(cached, str) and cached.strip().startswith("=")):
        return cached, None
    if not isinstance(raw_f, str) or not raw_f.strip().startswith("="):
        return cached, None

    expr = raw_f.strip()[1:].strip()
    try:
        # Handle CONCATENATE(a, b, ...)
        m_cat = re.match(r"^CONCATENATE\((.*)\)$", expr, re.I)
        if m_cat:
            parts = [p.strip() for p in m_cat.group(1).split(",")]
            out = []
            for p in parts:
                if re.match(r"^\$?[A-Za-z]+\$?\d+$", p):
                    rr, cc = _col_row_to_rc(p)
                    v, _ = _eval_formula(ws_val, ws_form, m_map, rr, cc, visited)
                    if isinstance(v, float) and v.is_integer():
                        v = int(v)
                    out.append("" if v is None else str(v))
                else:
                    out.append(p.strip('"').strip("'"))
            return "".join(out), None

        # Expand SUM(arg1, arg2, ...) or SUM(A1:B2)
        def _num_val(rr: int, cc: int) -> float:
            v, _ = _eval_formula(ws_val, ws_form, m_map, rr, cc, visited)
            if v is None or str(v).strip() in ("", "-", "NA", "N/A"):
                return 0.0
            return float(v)

        def _expand_sum(match):
            inner = match.group(1)
            total = 0.0
            for token in inner.split(","):
                token = token.strip()
                if ":" in token:
                    a, b = token.split(":", 1)
                    r1, c1 = _col_row_to_rc(a)
                    r2, c2 = _col_row_to_rc(b)
                    for rr in range(min(r1, r2), max(r1, r2) + 1):
                        for cc in range(min(c1, c2), max(c1, c2) + 1):
                            total += _num_val(rr, cc)
                elif re.match(r"^\$?[A-Za-z]+\$?\d+$", token):
                    rr, cc = _col_row_to_rc(token)
                    total += _num_val(rr, cc)
                else:
                    # Support inline expression like G21/2
                    sub = re.sub(
                        r"\$?[A-Za-z]+\$?\d+",
                        lambda cm: str(_num_val(*_col_row_to_rc(cm.group(0)))),
                        token,
                    )
                    total += float(eval(sub, {"__builtins__": {}}, {}))
            return str(total)

        replaced = re.sub(r"SUM\(([^)]+)\)", _expand_sum, expr, flags=re.I)
        replaced = re.sub(
            r"\$?[A-Za-z]+\$?\d+",
            lambda cm: str(_num_val(*_col_row_to_rc(cm.group(0)))),
            replaced,
        )
        val = float(eval(replaced, {"__builtins__": {}}, {}))
        return round(val, 2), None
    except Exception as exc:
        return 0.0, f"Could not evaluate formula '{raw_f}': {exc}"


def _clean_code(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    s = str(val).strip()
    if s.endswith(".0") and s[:-2].isdigit():
        return s[:-2]
    return s


def _clean_num(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if s in ("", "-", "–", "NA", "N/A"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_code_naming_sheet(wb_val, wb_form) -> Dict[str, Dict[str, Any]]:
    """
    Parse CODE NAMING worksheet strictly as a cross-check reference map.
    Never imports these rows as subjects.
    """
    sheet_name = next((s for s in wb_val.sheetnames if s.strip().upper() == "CODE NAMING"), None)
    if not sheet_name:
        return {}

    ws_v = wb_val[sheet_name]
    ws_f = wb_form[sheet_name]
    m_map = _build_merge_map(ws_v)

    ref_map: Dict[str, Dict[str, Any]] = {}
    code_col = None
    name_col = None
    cat_col = None
    sem_col = None

    for r in range(1, min(ws_v.max_row + 1, 20)):
        for c in range(1, ws_v.max_column + 1):
            v = str(_cell_raw(ws_v, m_map, r, c) or "").strip().lower()
            if "final code" in v:
                code_col = c
            elif v == "semester":
                sem_col = c

    if not code_col:
        code_col = 7
    name_col = code_col + 1
    cat_col = code_col + 2

    for r in range(1, ws_v.max_row + 1):
        code_val, _ = _eval_formula(ws_v, ws_f, m_map, r, code_col)
        code = _clean_code(code_val)
        if not code or "final code" in code.lower() or len(code) < 4:
            continue
        subj_name = str(_cell_raw(ws_v, m_map, r, name_col) or "").strip()
        category = str(_cell_raw(ws_v, m_map, r, cat_col) or "").strip()
        sem_raw = _cell_raw(ws_v, m_map, r, sem_col) if sem_col else None
        sem_no = int(_clean_num(sem_raw)) if sem_raw is not None else None
        if subj_name or category:
            ref_map[code.upper()] = {
                "subject_code": code,
                "subject_name": subj_name,
                "category": category,
                "semester": sem_no,
            }
    return ref_map


def _detect_header_columns(ws_v, m_map, header_row: int) -> Dict[str, int]:
    """
    Given a header row (containing Sr No / Subject Code / Subject Name), examine both header_row
    and header_row + 1 (for L., T., P., Contact Hours, Credit, CIE, ESE, Total Marks) to build
    an exact column index map regardless of MCA vs BCA layout differences.
    """
    cols: Dict[str, int] = {}
    max_c = min(ws_v.max_column + 1, 22)
    name_cols: List[int] = []

    for r in (header_row, header_row + 1):
        if r > ws_v.max_row:
            continue
        for c in range(1, max_c):
            raw = str(_cell_raw(ws_v, m_map, r, c) or "").strip()
            low = re.sub(r"\s+", " ", raw.lower())
            if not low:
                continue
            if "sr" in low and "no" in low and "sr_no" not in cols:
                cols["sr_no"] = c
            elif "subject code" in low or "course code" in low:
                cols["subject_code"] = c
            elif "subject name" in low or "course name" in low:
                if c not in name_cols:
                    name_cols.append(c)
            elif low == "category":
                cols["category"] = c
            elif low in ("l", "l."):
                cols["l"] = c
            elif low in ("t", "t."):
                cols["t"] = c
            elif low in ("p", "p."):
                cols["p"] = c
            elif "contact" in low and "hour" in low:
                cols["contact_hours"] = c
            elif "credit" in low:
                cols["credits"] = c
            elif "cie" in low and "th" in low:
                cols["cie_th"] = c
            elif "cie" in low and "pr" in low:
                cols["cie_pr"] = c
            elif "ese" in low and "th" in low:
                cols["ese_th"] = c
            elif "ese" in low and "pr" in low:
                cols["ese_pr"] = c
            elif "total" in low:
                cols["total_marks"] = c

    if name_cols:
        cols["subject_name"] = name_cols[0]
        if len(name_cols) > 1:
            cols["short_name"] = name_cols[1]
    if "sr_no" not in cols and "subject_code" in cols and cols["subject_code"] > 1:
        cols["sr_no"] = cols["subject_code"] - 1
    return cols


def parse_reference_teaching_scheme_workbook(file_path: Path) -> Dict[str, Any]:
    """
    Parse an Excel workbook following the university reference teaching scheme format
    (e.g. 'For syllabus_BCA 2025-26 NEW Teaching Scheme (2).xlsx' with MCA_23_24, BCA-25-26, CODE NAMING).
    Returns worksheets, metadata, cross-check warnings, and all extracted subjects grouped by worksheet.
    """
    wb_val = openpyxl.load_workbook(file_path, data_only=True)
    wb_form = openpyxl.load_workbook(file_path, data_only=False)

    code_naming_map = _parse_code_naming_sheet(wb_val, wb_form)
    worksheets_data: Dict[str, Any] = {}
    scheme_sheets: List[str] = []

    for sname in wb_val.sheetnames:
        if sname.strip().upper() == "CODE NAMING":
            continue
        ws_v = wb_val[sname]
        ws_f = wb_form[sname]
        m_map = _build_merge_map(ws_v)

        metadata = {
            "university_name": "",
            "college_name": "",
            "department_name": "",
            "program_name": "",
            "effective_from": "",
        }
        # Scan first 10 rows for metadata
        for r in range(1, min(ws_v.max_row + 1, 10)):
            val = str(_cell_raw(ws_v, m_map, r, 1) or "").strip()
            if not val:
                continue
            low = val.lower()
            if "sr" in low or "subject code" in low or low.startswith("semester"):
                break
            if "university" in low:
                metadata["university_name"] = val
            elif "college" in low or "institute" in low:
                metadata["college_name"] = val
            elif "department" in low:
                metadata["department_name"] = val
            elif "effective" in low:
                metadata["effective_from"] = val.split(":", 1)[-1].strip() if ":" in val else val
            else:
                metadata["program_name"] = val

        current_sem: Optional[int] = None
        col_map: Dict[str, int] = {}
        subjects: List[Dict[str, Any]] = []
        warnings: List[Dict[str, Any]] = []
        r = 1

        while r <= ws_v.max_row:
            c1 = str(_cell_raw(ws_v, m_map, r, 1) or "").strip()
            c2 = str(_cell_raw(ws_v, m_map, r, 2) or "").strip()
            c3 = str(_cell_raw(ws_v, m_map, r, 3) or "").strip()
            row_joined = " ".join(x for x in (c1, c2, c3) if x).strip()

            # 1. Detect Semester boundary
            sem_match = re.match(r"^\s*semester\s*[-:]?\s*(\d+)", c1, re.I)
            if sem_match:
                current_sem = int(sem_match.group(1))
                r += 1
                continue

            # 2. Detect Header row (repeats before semesters in BCA-25-26)
            if ("subject code" in c2.lower() and "subject name" in c3.lower()) or (
                "sr" in c1.lower() and "subject code" in c2.lower()
            ):
                col_map = _detect_header_columns(ws_v, m_map, r)
                r += 2  # Skip header + subheader row (L., T., P., ...)
                continue

            # 3. Skip subheader/total/summary/empty rows
            low_row = row_joined.lower()
            if not row_joined or low_row.startswith("total") or "total marks" in low_row or "total credit" in low_row:
                r += 1
                continue
            if not col_map or "subject_code" not in col_map:
                r += 1
                continue

            # Check if this row is a valid subject row
            code_raw, code_warn = _eval_formula(ws_v, ws_f, m_map, r, col_map["subject_code"])
            subj_code = _clean_code(code_raw)
            name_raw = _cell_raw(ws_v, m_map, r, col_map["subject_name"])
            subj_name = str(name_raw or "").strip()

            # Skip rows without a subject code or name, or summary/header remnants
            if not subj_code or not subj_name or subj_code.lower() in ("subject code", "total", "total marks"):
                r += 1
                continue

            # Detect whether this row shares merged L/T/P/Category with adjacent row (Elective group)
            cat_col = col_map.get("category")
            is_elective = False
            if cat_col and (r, cat_col) in m_map:
                top_r, _ = m_map[(r, cat_col)]
                # Check if another row also maps to the same top_r in cat_col
                for rng in ws_v.merged_cells.ranges:
                    if rng.min_row <= r <= rng.max_row and rng.min_col <= cat_col <= rng.max_col and rng.max_row > rng.min_row:
                        is_elective = True
                        break

            sr_val = _clean_code(ws_v.cell(r, col_map["sr_no"]).value) if "sr_no" in col_map else ""
            short_name = str(ws_v.cell(r, col_map["short_name"]).value or "").strip() if "short_name" in col_map else ""
            category_raw = _cell_raw(ws_v, m_map, r, cat_col) if cat_col else ""
            category = str(category_raw or "").strip()

            row_formula_warnings: List[str] = []
            if code_warn:
                row_formula_warnings.append(code_warn)

            def _read_metric(key: str) -> float:
                if key not in col_map:
                    return 0.0
                v, w = _eval_formula(ws_v, ws_f, m_map, r, col_map[key])
                if w:
                    row_formula_warnings.append(f"{key}: {w}")
                return _clean_num(v)

            l_val = int(round(_read_metric("l")))
            t_val = int(round(_read_metric("t")))
            p_val = int(round(_read_metric("p")))
            contact_hrs = _read_metric("contact_hours")
            credits = _read_metric("credits")
            cie_th = _read_metric("cie_th")
            cie_pr = _read_metric("cie_pr")
            ese_th = _read_metric("ese_th")
            ese_pr = _read_metric("ese_pr")
            total_marks = _read_metric("total_marks")

            # Cross-check against CODE NAMING reference sheet
            if code_naming_map:
                ref = code_naming_map.get(subj_code.upper())
                if ref:
                    if ref["subject_name"] and ref["subject_name"].lower() != subj_name.lower():
                        warnings.append({
                            "semester": current_sem or 1,
                            "subject_code": subj_code,
                            "type": "CODE_NAMING_NAME_MISMATCH",
                            "message": f"{subj_code}: Sheet name '{subj_name}' differs from CODE NAMING '{ref['subject_name']}'.",
                        })
                    if ref["category"] and category and ref["category"].lower() != category.lower():
                        warnings.append({
                            "semester": current_sem or 1,
                            "subject_code": subj_code,
                            "type": "CODE_NAMING_CATEGORY_MISMATCH",
                            "message": f"{subj_code}: Category '{category}' differs from CODE NAMING '{ref['category']}'.",
                        })
                elif "C" in subj_code.upper() and sname.strip().upper().startswith("BCA"):
                    warnings.append({
                        "semester": current_sem or 1,
                        "subject_code": subj_code,
                        "type": "CODE_NAMING_MISSING",
                        "message": f"{subj_code} ({subj_name}) not listed in CODE NAMING reference sheet.",
                    })

            if not category:
                warnings.append({
                    "semester": current_sem or 1,
                    "subject_code": subj_code,
                    "type": "BLANK_CATEGORY",
                    "message": f"{subj_code} ({subj_name}) has a blank Category cell (retained empty without inventing a new category).",
                })

            if row_formula_warnings:
                warnings.append({
                    "semester": current_sem or 1,
                    "subject_code": subj_code,
                    "type": "FORMULA_WARNING",
                    "message": "; ".join(row_formula_warnings),
                })

            subjects.append({
                "sr_no": sr_val,
                "semester": current_sem or 1,
                "subject_code": subj_code,
                "subject_name": subj_name,
                "short_name": short_name,
                "category": category,
                "l": l_val,
                "t": t_val,
                "p": p_val,
                "contact_hours": contact_hrs,
                "credits": credits,
                "cie_theory": cie_th,
                "cie_practical": cie_pr,
                "ese_theory": ese_th,
                "ese_practical": ese_pr,
                "total_marks": total_marks,
                "is_elective_group": is_elective,
                "formula_warnings": row_formula_warnings,
            })
            r += 1

        if subjects:
            scheme_sheets.append(sname)
            sem_summary: Dict[int, Dict[str, Any]] = {}
            for sub in subjects:
                sem = sub["semester"]
                bucket = sem_summary.setdefault(sem, {
                    "semester": sem,
                    "subjects": 0,
                    "l_total": 0,
                    "t_total": 0,
                    "p_total": 0,
                    "contact_hours": 0.0,
                    "credits": 0.0,
                })
                bucket["subjects"] += 1
                bucket["l_total"] += sub["l"]
                bucket["t_total"] += sub["t"]
                bucket["p_total"] += sub["p"]
                bucket["contact_hours"] += sub["contact_hours"]
                bucket["credits"] += sub["credits"]

            worksheets_data[sname] = {
                "worksheet_name": sname,
                "metadata": metadata,
                "subject_count": len(subjects),
                "semesters": sorted(sem_summary.values(), key=lambda x: x["semester"]),
                "subjects": subjects,
                "warnings": warnings,
            }

    return {
        "scheme_sheets": scheme_sheets,
        "has_code_naming_sheet": bool(code_naming_map),
        "code_naming_count": len(code_naming_map),
        "worksheets": worksheets_data,
    }


def _infer_subject_type(l_val: int, t_val: int, p_val: int, category: str) -> str:
    if "project" in category.lower() or "ojt" in category.lower():
        return "Project"
    if l_val > 0 and p_val > 0:
        return "Theory+Practical"
    if p_val > 0:
        return "Practical"
    if t_val > 0 and l_val == 0:
        return "Tutorial"
    return "Theory"


def save_and_inspect_reference_workbook(filename: str, content: bytes) -> Dict[str, Any]:
    token = f"refscheme_{uuid.uuid4().hex[:10]}"
    dest = UPLOAD_DIR / f"{token}.xlsx"
    dest.write_bytes(content)
    parsed = parse_reference_teaching_scheme_workbook(dest)
    parsed["upload_token"] = token
    parsed["original_filename"] = filename
    return parsed


def commit_reference_teaching_scheme(
    db: Session,
    upload_token: str,
    academic_year_id: int,
    department_id: int,
    program_abbreviation: str,
    program_name: Optional[str],
    degree_level: str,
    worksheet_name: str,
    replace_existing: bool = False,
    include_tutorials_in_theory: bool = False,
    practical_slots_per_session: int = 2,
    default_student_strength: int = 60,
    edited_subjects: Optional[List[Dict[str, Any]]] = None,
    current_user: Optional[User] = None,
) -> Dict[str, Any]:
    src = UPLOAD_DIR / f"{upload_token}.xlsx"
    if not src.exists():
        raise FileNotFoundError("Uploaded teaching scheme file not found or expired")

    parsed = parse_reference_teaching_scheme_workbook(src)
    ws_data = parsed["worksheets"].get(worksheet_name)
    if not ws_data:
        raise ValueError(f"Worksheet '{worksheet_name}' not found in uploaded workbook")

    # Persist copy of original uploaded workbook in templates/schemes archive
    archive_path = TEMPLATE_DIR / f"{upload_token}_{worksheet_name.strip().replace(' ', '_')}.xlsx"
    shutil.copy2(src, archive_path)

    meta = ws_data["metadata"]
    subjects = edited_subjects if edited_subjects is not None else ws_data["subjects"]
    eff_prog_name = program_name or meta.get("program_name") or program_abbreviation

    upload_rec = TeachingSchemeUpload(
        academic_year_id=academic_year_id,
        department_id=department_id,
        program_abbreviation=program_abbreviation,
        university_name=meta.get("university_name"),
        college_name=meta.get("college_name"),
        department_label=meta.get("department_name"),
        program_label=eff_prog_name,
        effective_from=meta.get("effective_from"),
        worksheet_name=worksheet_name,
        original_filename=src.name,
        file_path=str(archive_path),
        uploaded_by=current_user.username if current_user else "system",
        summary_json={"semesters": ws_data["semesters"], "subject_count": len(subjects)},
    )
    db.add(upload_rec)
    db.flush()

    default_tmpl = (
        db.query(TimeSlotTemplate)
        .filter(TimeSlotTemplate.degree_level == degree_level)
        .order_by(TimeSlotTemplate.is_default.desc())
        .first()
    )

    semesters_in_payload = sorted({int(s["semester"]) for s in subjects})
    prog_by_sem: Dict[int, Program] = {}
    for sem in semesters_in_payload:
        prog = (
            db.query(Program)
            .filter(
                Program.academic_year_id == academic_year_id,
                Program.department_id == department_id,
                Program.abbreviation == program_abbreviation,
                Program.semester == sem,
                Program.section == "A",
            )
            .first()
        )
        if not prog:
            prog = Program(
                department_id=department_id,
                academic_year_id=academic_year_id,
                name=eff_prog_name,
                abbreviation=program_abbreviation,
                degree_level=degree_level,
                semester=sem,
                section="A",
                student_strength=default_student_strength,
                time_slot_template_id=default_tmpl.id if default_tmpl else None,
            )
            db.add(prog)
            db.flush()
        prog_by_sem[sem] = prog

        if replace_existing:
            db.query(TeachingSchemeEntry).filter(
                TeachingSchemeEntry.academic_year_id == academic_year_id,
                TeachingSchemeEntry.program_id == prog.id,
            ).delete()

    imported = 0
    updated = 0
    for s in subjects:
        sem = int(s["semester"])
        prog = prog_by_sem[sem]
        l_val = int(s.get("l", 0))
        t_val = int(s.get("t", 0))
        p_val = int(s.get("p", 0))
        theory_slots = l_val + (t_val if include_tutorials_in_theory else 0)
        tut_slots = 0 if include_tutorials_in_theory else t_val
        category = str(s.get("category") or "").strip()
        stype = _infer_subject_type(l_val, t_val, p_val, category)
        scode = str(s["subject_code"]).strip()

        existing = (
            db.query(TeachingSchemeEntry)
            .filter(
                TeachingSchemeEntry.academic_year_id == academic_year_id,
                TeachingSchemeEntry.program_id == prog.id,
                TeachingSchemeEntry.subject_code == scode,
            )
            .first()
        )
        fields = {
            "academic_year_id": academic_year_id,
            "department_id": department_id,
            "program_id": prog.id,
            "sr_no": str(s.get("sr_no") or ""),
            "subject_code": scode,
            "subject_name": str(s["subject_name"]).strip(),
            "short_name": str(s.get("short_name") or "").strip() or None,
            "category": category or None,
            "subject_type": stype,
            "weekly_theory_lectures": theory_slots,
            "weekly_tutorials": tut_slots,
            "weekly_practical_hours": p_val,
            "contact_hours": float(s.get("contact_hours") or 0.0),
            "credits": float(s.get("credits") or 0.0),
            "cie_theory": float(s.get("cie_theory") or 0.0),
            "cie_practical": float(s.get("cie_practical") or 0.0),
            "ese_theory": float(s.get("ese_theory") or 0.0),
            "ese_practical": float(s.get("ese_practical") or 0.0),
            "total_marks": float(s.get("total_marks") or 0.0),
            "is_elective_group": bool(s.get("is_elective_group", False)),
            "upload_id": upload_rec.id,
            "formula_warnings": s.get("formula_warnings") or [],
            "practical_slots_per_session": practical_slots_per_session,
            "practical_batch_required": p_val > 0 and prog.student_strength > 30,
            "student_strength": prog.student_strength,
            "venue_type_required": "Laboratory" if (p_val > 0 and theory_slots == 0) else "Classroom",
            "required_capacity": prog.student_strength,
            "updated_by": current_user.username if current_user else "system",
        }
        if existing:
            for k, v in fields.items():
                setattr(existing, k, v)
            entry = existing
            updated += 1
        else:
            fields["created_by"] = current_user.username if current_user else "system"
            entry = TeachingSchemeEntry(**fields)
            db.add(entry)
            db.flush()
            imported += 1

        if entry.practical_batch_required and p_val > 0 and not entry.batches:
            generate_and_save_batches(db, prog.id, entry.id, prog.student_strength, 30)

    db.commit()
    record_audit(
        db,
        current_user,
        "IMPORT_REFERENCE_TEACHING_SCHEME",
        "TeachingSchemeUpload",
        str(upload_rec.id),
        {
            "program": program_abbreviation,
            "worksheet": worksheet_name,
            "imported": imported,
            "updated": updated,
            "replace_existing": replace_existing,
        },
    )

    return {
        "upload_id": upload_rec.id,
        "program_abbreviation": program_abbreviation,
        "semesters_created_or_matched": semesters_in_payload,
        "imported": imported,
        "updated": updated,
        "warnings": ws_data["warnings"],
    }
