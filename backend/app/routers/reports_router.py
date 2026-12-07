from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import ROLE_DEPARTMENT_ADMIN, ROLE_FACULTY, get_current_user
from app.database import get_db
from app.models import AuditLog, User
from app.services.report_service import export_report_excel, generate_report_data, get_dashboard_summary

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])


@router.get("/dashboard")
def dashboard_metrics(
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    return get_dashboard_summary(db, academic_year_id, eff_dept, version_id)


@router.get("/view/{report_type}")
def view_report(
    report_type: str,
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == ROLE_FACULTY:
        raise HTTPException(status_code=403, detail="Faculty role does not have access to administrative reports")
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    try:
        return generate_report_data(db, report_type, academic_year_id, eff_dept, version_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/export/{report_type}")
def download_report_excel(
    report_type: str,
    academic_year_id: int,
    department_id: Optional[int] = None,
    version_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == ROLE_FACULTY:
        raise HTTPException(status_code=403, detail="Permission denied")
    eff_dept = current_user.department_id if (current_user.role == ROLE_DEPARTMENT_ADMIN and current_user.department_id) else department_id
    data = generate_report_data(db, report_type, academic_year_id, eff_dept, version_id)
    path = export_report_excel(data)
    return FileResponse(path=str(path), filename=f"{report_type}.xlsx")


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "username": l.username,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "timestamp": l.timestamp,
        }
        for l in logs
    ]
