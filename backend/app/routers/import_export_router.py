import io
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
import openpyxl
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_COORDINATOR,
    ROLE_FACULTY,
    ROLE_SUPER_ADMIN,
    get_current_user,
    record_audit,
    require_roles,
)
from app.config import EXPORT_DIR
from app.database import get_db
from app.models import GoogleSheetConnection, TimetableTemplate, User
from app.schemas import ColumnMappingCommitIn, TemplateMappingIn
from app.services.excel_service import (
    MODULE_SCHEMAS,
    _load_dataframe,
    export_master_data_excel,
    export_timetable_csv,
    export_timetable_pdf,
    export_timetable_standard_excel,
    find_uploaded_file,
    import_mapped_records,
    preview_import_diff,
    read_spreadsheet_sheets,
    save_uploaded_spreadsheet,
    suggest_column_mapping,
)
from app.services.gsheets_service import (
    exchange_code_for_credentials,
    export_timetable_to_google_sheet,
    fetch_google_sheet_metadata,
    get_oauth_authorization_url,
    is_google_oauth_configured,
    sync_google_sheet_connection,
)
from app.services.template_service import export_timetable_with_template, save_timetable_template

router = APIRouter(prefix="/api/import-export", tags=["Excel, Templates & Google Sheets"])


@router.get("/modules")
def list_import_modules(current_user: User = Depends(get_current_user)):
    return {
        k: {"required": v["required"], "fields": list(v["fields"].keys())}
        for k, v in MODULE_SCHEMAS.items()
    }


@router.post("/upload/inspect")
async def upload_and_inspect_spreadsheet(
    module_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    if module_type not in MODULE_SCHEMAS:
        raise HTTPException(status_code=400, detail=f"Invalid module_type '{module_type}'")
    content = await file.read()
    upload_id, path = save_uploaded_spreadsheet(file.filename or "upload.xlsx", content)
    info = read_spreadsheet_sheets(path)
    suggested_mappings = {
        sheet: suggest_column_mapping(module_type, cols)
        for sheet, cols in info["columns_by_sheet"].items()
    }
    return {
        "upload_id": upload_id,
        "filename": file.filename,
        "module_type": module_type,
        "sheets": info["sheets"],
        "columns_by_sheet": info["columns_by_sheet"],
        "preview_by_sheet": info["preview_by_sheet"],
        "row_counts": info["row_counts"],
        "suggested_mappings": suggested_mappings,
        "target_schema": {
            "required": MODULE_SCHEMAS[module_type]["required"],
            "fields": list(MODULE_SCHEMAS[module_type]["fields"].keys()),
        },
    }


@router.post("/upload/preview-diff")
def preview_mapped_import_diff(
    payload: ColumnMappingCommitIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    try:
        path = find_uploaded_file(payload.upload_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Uploaded file expired or not found")
    df = _load_dataframe(path, payload.sheet_name)
    return preview_import_diff(
        db=db,
        module_type=payload.module_type,
        df=df,
        column_mapping=payload.column_mapping,
        academic_year_id=payload.academic_year_id,
        department_id=payload.department_id,
        program_id=payload.program_id,
    )


@router.post("/upload/commit")
def commit_mapped_import(
    payload: ColumnMappingCommitIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    try:
        path = find_uploaded_file(payload.upload_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Uploaded file expired or not found")

    df = _load_dataframe(path, payload.sheet_name)
    result = import_mapped_records(
        db=db,
        module_type=payload.module_type,
        df=df,
        column_mapping=payload.column_mapping,
        academic_year_id=payload.academic_year_id,
        department_id=payload.department_id,
        program_id=payload.program_id,
        import_mode=payload.import_mode,
    )
    record_audit(
        db,
        current_user,
        "EXCEL_IMPORT",
        payload.module_type,
        payload.upload_id,
        {"mode": payload.import_mode, "imported": result["imported"], "updated": result["updated"], "errors": result["error_count"]},
    )
    return result


@router.get("/export-master/{module_type}")
def download_master_data_excel(
    module_type: str,
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    program_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        path = export_master_data_excel(db, module_type, academic_year_id, department_id, program_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return FileResponse(path=str(path), filename=f"{module_type}_export.xlsx")


@router.get("/sample-sheet/{module_type}")
def download_sample_excel_template(module_type: str, current_user: User = Depends(get_current_user)):
    if module_type not in MODULE_SCHEMAS:
        raise HTTPException(status_code=400, detail="Unknown module type")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = module_type[:31]
    fields = list(MODULE_SCHEMAS[module_type]["fields"].keys())
    headers = [f.replace("_", " ").title() for f in fields]
    ws.append(headers)
    out = EXPORT_DIR / f"sample_{module_type}.xlsx"
    wb.save(out)
    return FileResponse(path=str(out), filename=f"sample_{module_type}.xlsx")


@router.get("/error-report/{filename}")
def download_error_report(filename: str):
    path = EXPORT_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Error report not found")
    return FileResponse(path=str(path), filename=filename)


# --- University Timetable Format Template ---
@router.get("/templates")
def list_templates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [
        {
            "id": t.id,
            "name": t.name,
            "department_id": t.department_id,
            "original_filename": t.original_filename,
            "sheet_name": t.sheet_name,
            "mapping_config": t.mapping_config,
            "preview_grid": t.preview_grid,
            "created_at": t.created_at,
        }
        for t in db.query(TimetableTemplate).order_by(TimetableTemplate.id.desc()).all()
    ]


@router.post("/templates/upload")
async def upload_university_template(
    name: str = Form(...),
    department_id: Optional[int] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
    db: Session = Depends(get_db),
):
    content = await file.read()
    tpl = save_timetable_template(db, name=name, original_filename=file.filename or "template.xlsx", content=content, department_id=department_id)
    record_audit(db, current_user, "UPLOAD_TEMPLATE", "TimetableTemplate", str(tpl.id), {"name": name})
    return {
        "id": tpl.id,
        "name": tpl.name,
        "sheet_name": tpl.sheet_name,
        "mapping_config": tpl.mapping_config,
        "preview_grid": tpl.preview_grid,
    }


@router.put("/templates/{template_id}/mapping")
def update_template_mapping(
    template_id: int,
    payload: TemplateMappingIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    tpl = db.query(TimetableTemplate).filter(TimetableTemplate.id == template_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    tpl.sheet_name = payload.sheet_name
    tpl.mapping_config = payload.model_dump()
    db.commit()
    db.refresh(tpl)
    return {"id": tpl.id, "mapping_config": tpl.mapping_config}


# --- Timetable Exports (Standard Excel, University Template Excel, CSV, PDF) ---
@router.get("/export/standard-excel/{version_id}")
def download_standard_excel(
    version_id: int,
    program_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path = export_timetable_standard_excel(db, version_id, program_id)
    return FileResponse(path=str(path), filename=path.name)


@router.get("/export/template-excel/{version_id}")
def download_university_template_excel(
    version_id: int,
    template_id: int,
    program_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path = export_timetable_with_template(db, template_id=template_id, version_id=version_id, program_id=program_id)
    return FileResponse(path=str(path), filename=path.name)


@router.get("/export/csv/{version_id}")
def download_timetable_csv(
    version_id: int,
    program_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path = export_timetable_csv(db, version_id, program_id)
    return FileResponse(path=str(path), filename=path.name)


@router.get("/export/pdf/{version_id}")
def download_timetable_pdf(
    version_id: int,
    program_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path = export_timetable_pdf(db, version_id, program_id)
    return FileResponse(path=str(path), filename=path.name)


# --- Google Sheets OAuth & Sync ---
@router.get("/gsheets/status")
def gsheets_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    conns = db.query(GoogleSheetConnection).all()
    return {
        "oauth_configured": is_google_oauth_configured(),
        "connections": [
            {
                "id": c.id,
                "name": c.name,
                "spreadsheet_id": c.spreadsheet_id,
                "spreadsheet_title": c.spreadsheet_title,
                "worksheet_name": c.worksheet_name,
                "module_type": c.module_type,
                "has_credentials": bool(c.credentials_json),
                "last_synced_at": c.last_synced_at,
            }
            for c in conns
        ],
    }


@router.get("/gsheets/auth-url")
def gsheets_auth_url(current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR]))):
    try:
        url = get_oauth_authorization_url()
        return {"auth_url": url}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/gsheets/callback")
def gsheets_oauth_callback(code: str, state: str = "univ_tt"):
    try:
        creds = exchange_code_for_credentials(code)
        return {"authenticated": True, "credentials": creds}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/gsheets/connections")
def create_gsheet_connection(
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    conn = GoogleSheetConnection(
        name=payload["name"],
        spreadsheet_id=payload["spreadsheet_id"],
        spreadsheet_title=payload.get("spreadsheet_title"),
        worksheet_name=payload["worksheet_name"],
        module_type=payload["module_type"],
        column_mapping=payload.get("column_mapping", {}),
        credentials_json=payload.get("credentials_json"),
        created_by_id=current_user.id,
    )
    if conn.credentials_json and not conn.spreadsheet_title:
        try:
            meta = fetch_google_sheet_metadata(conn.spreadsheet_id, conn.credentials_json)
            conn.spreadsheet_title = meta["title"]
        except Exception:
            pass
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return {"id": conn.id, "name": conn.name}


@router.post("/gsheets/connections/{conn_id}/sync")
def sync_gsheet(
    conn_id: int,
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    try:
        return sync_google_sheet_connection(db, conn_id, academic_year_id, department_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/gsheets/export/{version_id}")
def export_to_gsheet(
    version_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_COORDINATOR])),
):
    conn_id = payload.get("connection_id")
    creds = payload.get("credentials_json")
    spreadsheet_id = payload.get("spreadsheet_id")
    worksheet_name = payload.get("worksheet_name", "Timetable")
    if conn_id:
        conn = db.query(GoogleSheetConnection).filter(GoogleSheetConnection.id == conn_id).first()
        if not conn or not conn.credentials_json:
            raise HTTPException(status_code=400, detail="Authorized Google connection not found")
        creds = conn.credentials_json
        spreadsheet_id = conn.spreadsheet_id
        worksheet_name = payload.get("worksheet_name") or conn.worksheet_name
    if not creds or not spreadsheet_id:
        raise HTTPException(status_code=400, detail="Google OAuth credentials and spreadsheet_id are required")
    return export_timetable_to_google_sheet(db, version_id, spreadsheet_id, worksheet_name, creds, payload.get("program_id"))
