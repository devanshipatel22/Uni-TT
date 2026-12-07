from datetime import datetime
import json
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from app.config import settings
from app.models import GoogleSheetConnection, TimetableSlot, TimetableVersion
from app.services.excel_service import import_mapped_records, suggest_column_mapping

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]


def is_google_oauth_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def get_oauth_authorization_url(state: str = "univ_tt") -> str:
    if not is_google_oauth_configured():
        raise ValueError(
            "Google OAuth credentials (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET) are not configured on the server."
        )
    from google_auth_oauthlib.flow import Flow

    client_config = {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=settings.GOOGLE_REDIRECT_URI)
    auth_url, _ = flow.authorization_url(access_type="offline", include_granted_scopes="true", state=state, prompt="consent")
    return auth_url


def exchange_code_for_credentials(code: str) -> Dict[str, Any]:
    if not is_google_oauth_configured():
        raise ValueError("Google OAuth credentials are not configured.")
    from google_auth_oauthlib.flow import Flow

    client_config = {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=settings.GOOGLE_REDIRECT_URI)
    flow.fetch_token(code=code)
    creds = flow.credentials
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes or []),
    }


def _build_sheets_service(creds_dict: Dict[str, Any]):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=creds_dict.get("token"),
        refresh_token=creds_dict.get("refresh_token"),
        token_uri=creds_dict.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=creds_dict.get("client_id") or settings.GOOGLE_CLIENT_ID,
        client_secret=creds_dict.get("client_secret") or settings.GOOGLE_CLIENT_SECRET,
        scopes=creds_dict.get("scopes") or SCOPES,
    )
    return build("sheets", "v4", credentials=creds)


def fetch_google_sheet_metadata(spreadsheet_id: str, creds_dict: Dict[str, Any]) -> Dict[str, Any]:
    service = _build_sheets_service(creds_dict)
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    sheets = [s["properties"]["title"] for s in meta.get("sheets", [])]
    return {
        "spreadsheet_id": spreadsheet_id,
        "title": meta.get("properties", {}).get("title", "Untitled"),
        "worksheets": sheets,
    }


def read_google_worksheet_df(spreadsheet_id: str, worksheet_name: str, creds_dict: Dict[str, Any]) -> pd.DataFrame:
    service = _build_sheets_service(creds_dict)
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=f"'{worksheet_name}'")
        .execute()
    )
    values = result.get("values", [])
    if not values:
        return pd.DataFrame()
    headers = [str(h).strip() for h in values[0]]
    rows = []
    for r in values[1:]:
        padded = r + [""] * (len(headers) - len(r))
        rows.append(padded[: len(headers)])
    return pd.DataFrame(rows, columns=headers).fillna("")


def sync_google_sheet_connection(
    db: Session,
    connection_id: int,
    academic_year_id: Optional[int] = None,
    department_id: Optional[int] = None,
) -> Dict[str, Any]:
    conn = db.query(GoogleSheetConnection).filter(GoogleSheetConnection.id == connection_id).first()
    if not conn:
        raise ValueError("Google Sheet connection not found")
    if not conn.credentials_json:
        raise ValueError("No authorized Google credentials linked to this connection. Please authenticate with Google OAuth first.")

    df = read_google_worksheet_df(conn.spreadsheet_id, conn.worksheet_name, conn.credentials_json)
    mapping = conn.column_mapping or suggest_column_mapping(conn.module_type, list(df.columns))
    res = import_mapped_records(
        db,
        module_type=conn.module_type,
        df=df,
        column_mapping=mapping,
        academic_year_id=academic_year_id,
        department_id=department_id,
    )
    conn.last_synced_at = datetime.utcnow()
    db.commit()
    return res


def export_timetable_to_google_sheet(
    db: Session,
    version_id: int,
    spreadsheet_id: str,
    worksheet_name: str,
    creds_dict: Dict[str, Any],
    program_id: Optional[int] = None,
) -> Dict[str, Any]:
    service = _build_sheets_service(creds_dict)
    q = db.query(TimetableSlot).filter(TimetableSlot.version_id == version_id)
    if program_id:
        q = q.filter(TimetableSlot.program_id == program_id)
    slots = q.all()

    rows = [["Program", "Day", "Start Time", "End Time", "Subject Code", "Subject Name", "Type", "Batch", "Faculty", "Venue"]]
    for s in sorted(slots, key=lambda x: (x.program_id, x.day_of_week, x.start_time)):
        rows.append(
            [
                f"{s.program.abbreviation} Sem {s.program.semester} {s.program.section}",
                s.day_of_week,
                s.start_time,
                s.end_time,
                s.scheme_entry.subject_code,
                s.scheme_entry.subject_name,
                s.session_type,
                s.batch.batch_name if s.batch else "All",
                s.faculty.name,
                s.venue.venue_code,
            ]
        )

    body = {"values": rows}
    resp = (
        service.spreadsheets()
        .values()
        .update(
            spreadsheetId=spreadsheet_id,
            range=f"'{worksheet_name}'!A1",
            valueInputOption="USER_ENTERED",
            body=body,
        )
        .execute()
    )
    return {"updated_cells": resp.get("updatedCells", 0), "rows_written": len(rows)}
