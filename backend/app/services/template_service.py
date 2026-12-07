import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.config import EXPORT_DIR, TEMPLATE_DIR
from app.models import Program, TimetableSlot, TimetableTemplate, TimetableVersion


DAYS_LIST = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def inspect_template_workbook(file_path: Path, max_rows: int = 30, max_cols: int = 12) -> Dict[str, Any]:
    """
    Read an uploaded Excel timetable template preserving metadata for mapping UI:
    sheet names, merged cell ranges, and a preview grid with cell coordinates.
    """
    wb = openpyxl.load_workbook(file_path, data_only=False)
    sheets_info = {}
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows_preview = []
        detected_days: Dict[str, str] = {}
        detected_times: Dict[str, int] = {}

        r_limit = min(ws.max_row or 1, max_rows)
        c_limit = min(ws.max_column or 1, max_cols)
        for r in range(1, r_limit + 1):
            row_cells = []
            for c in range(1, c_limit + 1):
                val = ws.cell(row=r, column=c).value
                col_letter = get_column_letter(c)
                coord = f"{col_letter}{r}"
                sval = str(val).strip() if val is not None else ""
                row_cells.append({"coord": coord, "row": r, "col": col_letter, "value": sval})

                # Auto-detect day headers
                for d in DAYS_LIST:
                    if sval.lower() == d.lower() or sval.lower() == d[:3].lower():
                        detected_days[d] = col_letter

                # Auto-detect time slot rows (e.g. 07:30 - 08:20 or 7:30)
                if ":" in sval and any(ch.isdigit() for ch in sval) and ("-" in sval or "to" in sval.lower()):
                    detected_times[sval] = r

            rows_preview.append(row_cells)

        sheets_info[sheet_name] = {
            "max_row": ws.max_row,
            "max_column": ws.max_column,
            "merged_cells": [str(m) for m in ws.merged_cells.ranges],
            "image_count": len(getattr(ws, "_images", [])),
            "preview_rows": rows_preview,
            "suggested_day_columns": detected_days,
            "suggested_time_rows": detected_times,
        }

    return {
        "sheets": wb.sheetnames,
        "sheets_info": sheets_info,
    }


def save_timetable_template(
    db: Session,
    name: str,
    original_filename: str,
    content: bytes,
    department_id: Optional[int] = None,
) -> TimetableTemplate:
    dest_name = f"tpl_{uuid.uuid4().hex[:10]}.xlsx"
    dest_path = TEMPLATE_DIR / dest_name
    dest_path.write_bytes(content)

    inspection = inspect_template_workbook(dest_path)
    first_sheet = inspection["sheets"][0]
    first_info = inspection["sheets_info"][first_sheet]
    default_mapping = {
        "sheet_name": first_sheet,
        "program_cell": "",
        "semester_cell": "",
        "section_cell": "",
        "academic_year_cell": "",
        "day_columns": first_info["suggested_day_columns"],
        "time_rows": first_info["suggested_time_rows"],
        "cell_format_pattern": "{subject_code} - {subject_name}\n{faculty}\n{venue} {batch}",
        "orientation": "days_as_columns",
    }

    tpl = TimetableTemplate(
        name=name,
        department_id=department_id,
        file_path=str(dest_path),
        original_filename=original_filename,
        sheet_name=first_sheet,
        mapping_config=default_mapping,
        preview_grid=inspection,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl


def _write_cell_preserving_merge(ws, row: int, col_letter: str, value: str):
    """
    If target cell is part of a merged range, write to the top-left cell of that merged range
    so OpenPyXL never throws 'MergedCell object attribute value is read-only' and preserves layout.
    """
    coord = f"{col_letter}{row}"
    target = ws[coord]
    for m_range in ws.merged_cells.ranges:
        if coord in m_range:
            top_left = ws.cell(row=m_range.min_row, column=m_range.min_col)
            top_left.value = value
            return
    target.value = value


def _match_time_row(time_rows: Dict[str, int], start_time: str, end_time: str) -> Optional[int]:
    """
    Match a slot's start_time/end_time to a mapped template row key (e.g., '07:30 - 08:20' or '07:30').
    """
    for key, r_idx in time_rows.items():
        clean = key.replace(" ", "").lower()
        if start_time in clean:
            return int(r_idx)
        # Try 12h stripped leading zero e.g. 7:30
        if start_time.startswith("0") and start_time[1:] in clean:
            return int(r_idx)
    return None


def export_timetable_with_template(
    db: Session,
    template_id: int,
    version_id: int,
    program_id: int,
) -> Path:
    """
    Load the original uploaded university Excel template, copy it to exports,
    and populate ONLY the mapped cells while preserving all formatting, borders,
    merged cells, font styles, column widths, row heights, headers, and logos.
    """
    tpl = db.query(TimetableTemplate).filter(TimetableTemplate.id == template_id).first()
    if not tpl:
        raise ValueError("Timetable template not found")

    version = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    program = db.query(Program).filter(Program.id == program_id).first()
    if not version or not program:
        raise ValueError("Version or Program not found")

    src_path = Path(tpl.file_path)
    if not src_path.exists():
        raise FileNotFoundError("Template file missing on disk")

    out_path = EXPORT_DIR / f"univ_tt_{program.abbreviation}_S{program.semester}_{uuid.uuid4().hex[:6]}.xlsx"
    shutil.copy2(src_path, out_path)

    wb = openpyxl.load_workbook(out_path)
    cfg = tpl.mapping_config or {}
    sheet_name = cfg.get("sheet_name") or tpl.sheet_name
    ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb.active

    # Populate header cells if mapped
    if cfg.get("program_cell"):
        ws[cfg["program_cell"]] = f"{program.name} ({program.abbreviation})"
    if cfg.get("semester_cell"):
        ws[cfg["semester_cell"]] = f"Semester {program.semester}"
    if cfg.get("section_cell"):
        ws[cfg["section_cell"]] = f"Section {program.section}"
    if cfg.get("academic_year_cell") and program.academic_year:
        ws[cfg["academic_year_cell"]] = program.academic_year.label

    slots = (
        db.query(TimetableSlot)
        .filter(TimetableSlot.version_id == version_id, TimetableSlot.program_id == program_id)
        .all()
    )

    day_cols: Dict[str, str] = cfg.get("day_columns") or {}
    time_rows: Dict[str, int] = cfg.get("time_rows") or {}
    pattern: str = cfg.get("cell_format_pattern") or "{subject_code} - {subject_name}\n{faculty}\n{venue} {batch}"

    # Group slots by (day, row_idx) in case parallel practical batches share the same time cell
    cell_entries: Dict[tuple, List[str]] = {}
    for s in slots:
        col_letter = day_cols.get(s.day_of_week) or day_cols.get(s.day_of_week[:3])
        row_idx = _match_time_row(time_rows, s.start_time, s.end_time)
        if not col_letter or not row_idx:
            continue
        batch_str = f"[{s.batch.batch_name}]" if s.batch else ""
        text = pattern.format(
            subject_code=s.scheme_entry.subject_code,
            subject_name=s.scheme_entry.subject_name,
            faculty=s.faculty.name,
            venue=s.venue.venue_code,
            batch=batch_str,
            type=s.session_type,
        ).strip()
        cell_entries.setdefault((row_idx, col_letter), []).append(text)

    for (row_idx, col_letter), texts in cell_entries.items():
        combined = "\n---\n".join(texts)
        _write_cell_preserving_merge(ws, row_idx, col_letter, combined)

    wb.save(out_path)
    return out_path
