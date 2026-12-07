import io
from pathlib import Path
import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import (
    AcademicYear,
    Department,
    Faculty,
    FacultyShift,
    FacultySubjectAllocation,
    Program,
    StudentBatch,
    TeachingSchemeEntry,
    TeachingSchemeUpload,
    Venue,
)
from app.seed import seed_initial_data
from app.services.reference_scheme_service import parse_reference_teaching_scheme_workbook

REF_XLSX = Path(__file__).resolve().parent.parent / "storage" / "templates" / "reference_teaching_scheme.xlsx"


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "test_enh.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    seed_initial_data(db)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, username="admin", password="admin123"):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_01_to_04_faculty_crud_shift_change_and_dependency_safe_deactivate(client, db_session):
    """Tests 1, 2, 3, 4: Add, Edit (sync across reports/allocations), Change Shift, Delete/Deactivate."""
    hdr = _login(client)
    dept_ca = db_session.query(Department).filter(Department.code == "CA").first()
    dept_cs = db_session.query(Department).filter(Department.code == "CS").first()
    s1 = db_session.query(FacultyShift).filter(FacultyShift.start_time == "07:25").first()
    s2 = db_session.query(FacultyShift).filter(FacultyShift.start_time == "09:15").first()

    # 1. Add new faculty
    r_add = client.post(
        "/api/faculty",
        json={
            "faculty_code": "FAC-NEW01",
            "name": "Prof. Initial Name",
            "department_id": dept_ca.id,
            "employment_type": "Full-Time",
            "shift_id": s1.id,
            "max_weekly_hours": 18,
            "min_weekly_hours": 6,
        },
        headers=hdr,
    )
    assert r_add.status_code == 200
    fid = r_add.json()["id"]

    # Allocate a subject so dependency check & sync can be tested
    ay = db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    scheme = db_session.query(TeachingSchemeEntry).first()
    r_alloc = client.post(
        "/api/faculty/allocations",
        json={"academic_year_id": ay.id, "faculty_id": fid, "teaching_scheme_entry_id": scheme.id, "subject_type": "Theory"},
        headers=hdr,
    )
    assert r_alloc.status_code == 200

    # 2 & 3. Edit faculty name, department & shift -> verify synced in allocations and workload report
    r_upd = client.put(
        f"/api/faculty/{fid}",
        json={
            "faculty_code": "FAC-NEW01",
            "name": "Dr. Updated Sync Name",
            "department_id": dept_cs.id,
            "employment_type": "Full-Time",
            "shift_id": s2.id,
            "max_weekly_hours": 16,
            "min_weekly_hours": 6,
            "is_active": True,
        },
        headers=hdr,
    )
    assert r_upd.status_code == 200

    allocs = client.get(f"/api/faculty/allocations?academic_year_id={ay.id}&faculty_id={fid}", headers=hdr).json()
    assert allocs[0]["faculty_name"] == "Dr. Updated Sync Name"
    assert allocs[0]["faculty_dept"] == "CS"

    wl = client.get(f"/api/faculty/workload?academic_year_id={ay.id}", headers=hdr).json()["faculty_workloads"]
    assert any(w["faculty_id"] == fid and w["faculty_name"] == "Dr. Updated Sync Name" for w in wl)

    # 4. Dependency-safe delete blocked (409), soft deactivate succeeds preserving allocation
    r_del_hard = client.delete(f"/api/faculty/{fid}", headers=hdr)
    assert r_del_hard.status_code == 409
    r_deact = client.delete(f"/api/faculty/{fid}?soft_deactivate=true", headers=hdr)
    assert r_deact.status_code == 200 and r_deact.json()["deactivated"] is True


def test_05_06_and_19_program_crud_and_strength_batch_recalculation(client, db_session):
    """Tests 5, 6, 19: Add program, Edit program, change student strength 60->90 and verify batch recalculation."""
    hdr = _login(client)
    ay = db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    dept_ca = db_session.query(Department).filter(Department.code == "CA").first()

    # 5. Add program
    r_add = client.post(
        "/api/master/programs",
        json={
            "department_id": dept_ca.id,
            "academic_year_id": ay.id,
            "name": "BCA Honours",
            "abbreviation": "BCAH",
            "degree_level": "Bachelors",
            "semester": 2,
            "section": "A",
            "student_strength": 60,
            "max_theory_block_size": 50,
            "teaching_days": 6,
        },
        headers=hdr,
    )
    assert r_add.status_code == 200
    pid = r_add.json()["id"]

    # Add practical subject with 60 students -> creates 2 batches (30, 30)
    r_sub = client.post(
        "/api/schemes",
        json={
            "academic_year_id": ay.id,
            "department_id": dept_ca.id,
            "program_id": pid,
            "subject_code": "BCAH201",
            "subject_name": "Web Lab",
            "subject_type": "Practical",
            "weekly_theory_lectures": 0,
            "weekly_practical_hours": 2,
            "practical_batch_required": True,
            "student_strength": 60,
            "required_capacity": 60,
        },
        headers=hdr,
    )
    assert r_sub.status_code == 200
    batches_60 = db_session.query(StudentBatch).filter(StudentBatch.program_id == pid).all()
    assert [b.student_count for b in batches_60] == [30, 30]

    # 6 & 19. Edit program strength 60 -> 90 -> verify automatic recalculation to 3 batches (30, 30, 30)
    r_upd = client.put(
        f"/api/master/programs/{pid}",
        json={
            "department_id": dept_ca.id,
            "academic_year_id": ay.id,
            "name": "BCA Honours Updated",
            "abbreviation": "BCAH",
            "degree_level": "Bachelors",
            "semester": 2,
            "section": "A",
            "student_strength": 90,
            "max_theory_block_size": 45,
            "teaching_days": 6,
            "is_active": True,
        },
        headers=hdr,
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["batches_recalculated"] >= 1
    batches_90 = db_session.query(StudentBatch).filter(StudentBatch.program_id == pid).all()
    assert [b.student_count for b in batches_90] == [30, 30, 30]


def test_07_to_17_reference_bca_mca_teaching_scheme_upload_formulas_merges_and_years(client, db_session):
    """
    Tests 7-17: Upload reference BCA & MCA teaching scheme workbook, verify semester detection,
    subject codes/names, L/T/P extraction, merged cells, blank category handling, total rows excluded,
    formula evaluation, duplicate prevention on update, and historical academic-year preservation.
    """
    assert REF_XLSX.exists(), "Reference teaching scheme workbook missing"
    hdr = _login(client)
    ay1 = db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    dept_ca = db_session.query(Department).filter(Department.code == "CA").first()

    # Inspect reference workbook via API
    with open(REF_XLSX, "rb") as f:
        r_insp = client.post(
            "/api/schemes/reference/inspect",
            files={"file": ("For syllabus_BCA 2025-26 NEW Teaching Scheme (2).xlsx", f.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=hdr,
        )
    assert r_insp.status_code == 200
    insp = r_insp.json()
    assert insp["has_code_naming_sheet"] is True
    assert insp["code_naming_count"] == 49
    assert "BCA-25-26" in insp["scheme_sheets"]
    mca_sheet = next(s for s in insp["scheme_sheets"] if "MCA" in s)

    # 7. Commit BCA-25-26 (all 8 semesters, 65 subjects)
    r_bca = client.post(
        "/api/schemes/reference/commit",
        json={
            "upload_token": insp["upload_token"],
            "academic_year_id": ay1.id,
            "department_id": dept_ca.id,
            "program_abbreviation": "BCA_REF",
            "program_name": "Bachelor of Computer Application",
            "degree_level": "Bachelors",
            "worksheet_name": "BCA-25-26",
            "replace_existing": True,
        },
        headers=hdr,
    )
    assert r_bca.status_code == 200
    bca_res = r_bca.json()
    assert bca_res["imported"] == 65
    assert bca_res["semesters_created_or_matched"] == [1, 2, 3, 4, 5, 6, 7, 8]

    # 8. Commit MCA_23_24 (4 semesters, 22 subjects)
    r_mca = client.post(
        "/api/schemes/reference/commit",
        json={
            "upload_token": insp["upload_token"],
            "academic_year_id": ay1.id,
            "department_id": dept_ca.id,
            "program_abbreviation": "MCA_REF",
            "program_name": "MCA",
            "degree_level": "Masters",
            "worksheet_name": mca_sheet,
            "replace_existing": True,
        },
        headers=hdr,
    )
    assert r_mca.status_code == 200
    assert r_mca.json()["imported"] == 22
    assert r_mca.json()["semesters_created_or_matched"] == [1, 2, 3, 4]

    # Verify 10, 11, 12, 14, 15: Exact extracted fields, merged elective inheritance, no Total rows, no raw formulas
    all_schemes = client.get(f"/api/schemes?academic_year_id={ay1.id}", headers=hdr).json()
    bca_entries = [s for s in all_schemes if s["program_abbreviation"] == "BCA_REF"]
    assert len(bca_entries) == 65
    assert all("total" not in s["subject_code"].lower() for s in bca_entries)

    # Merged elective pair CAE1001C & CAE1011C in Sem 1 both have Minor (Elective), L=3, P=2, Credits=4
    cae1 = next(s for s in bca_entries if s["subject_code"] == "CAE1001C")
    cae2 = next(s for s in bca_entries if s["subject_code"] == "CAE1011C")
    assert cae1["category"] == "Minor (Elective)" and cae2["category"] == "Minor (Elective)"
    assert cae2["weekly_theory_lectures"] == 3 and cae2["weekly_practical_hours"] == 2
    assert cae1["is_elective_group"] and cae2["is_elective_group"]

    # Formula-evaluated row CAM1002C (Sem 2): Contact Hours=5, Credits=4, Total Marks=150
    cam1002 = next(s for s in bca_entries if s["subject_code"] == "CAM1002C")
    assert cam1002["contact_hours"] == 5.0 and cam1002["credits"] == 4.0 and cam1002["total_marks"] == 150.0

    # 16. Re-commit same BCA sheet without replace_existing -> updates 65, inserts 0 duplicates!
    r_bca_re = client.post(
        "/api/schemes/reference/commit",
        json={
            "upload_token": insp["upload_token"],
            "academic_year_id": ay1.id,
            "department_id": dept_ca.id,
            "program_abbreviation": "BCA_REF",
            "program_name": "Bachelor of Computer Application",
            "degree_level": "Bachelors",
            "worksheet_name": "BCA-25-26",
            "replace_existing": False,
        },
        headers=hdr,
    )
    assert r_bca_re.status_code == 200
    assert r_bca_re.json()["imported"] == 0
    assert r_bca_re.json()["updated"] == 65

    # 17. Create new academic year 2027-28 and upload BCA scheme -> old academic year 2026-27 stays intact!
    ay2 = client.post("/api/master/academic-years", json={"label": "2027-28", "is_active": False}, headers=hdr).json()
    r_bca_ay2 = client.post(
        "/api/schemes/reference/commit",
        json={
            "upload_token": insp["upload_token"],
            "academic_year_id": ay2["id"],
            "department_id": dept_ca.id,
            "program_abbreviation": "BCA_REF",
            "program_name": "Bachelor of Computer Application",
            "degree_level": "Bachelors",
            "worksheet_name": "BCA-25-26",
            "replace_existing": True,
        },
        headers=hdr,
    )
    assert r_bca_ay2.status_code == 200 and r_bca_ay2.json()["imported"] == 65
    assert db_session.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.academic_year_id == ay1.id).count() >= 87

    # 13 & 15 extra: Blank unmerged category + uncached formula fallback
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CustomScheme"
    ws.append(["Silver Oak University"])
    ws.append(["BCA"])
    ws.append(["Sr No", "Subject Code", "Subject Name", "Category", "Teaching Scheme", None, None, None, None])
    ws.append([None, None, None, None, "L.", "T.", "P.", "Contact Hours", "Credit"])
    ws.append(["Semester 1"])
    ws.append([1, "TST101", "Uncached Formula Subject", None, 3, 1, 2, "=SUM(E6:G6)", "=SUM(E6,F6,G6/2)"])
    tmp_f = Path(REF_XLSX).parent / "_tmp_formula_test.xlsx"
    wb.save(tmp_f)
    try:
        parsed_custom = parse_reference_teaching_scheme_workbook(tmp_f)
        sub = parsed_custom["worksheets"]["CustomScheme"]["subjects"][0]
        assert sub["category"] == ""  # Blank category retained cleanly without creating bogus category
        assert sub["contact_hours"] == 6.0  # Evaluated uncached =SUM(E6:G6)
        assert sub["credits"] == 5.0  # Evaluated uncached =SUM(E6,F6,G6/2)
    finally:
        tmp_f.unlink(missing_ok=True)


def test_16_excel_diff_preview_before_update(client, db_session):
    """Module 5: Verify Excel update diff preview shows Field | Existing Value | New Value before confirming."""
    hdr = _login(client)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Faculty"
    ws.append(["Faculty ID", "Faculty Name", "Department", "Employment Type", "Assigned Shift"])
    ws.append(["FAC-CA01", "Dr. Aarav Mehta Renamed", "CA", "Full-Time", "Shift 2 (09:15 AM - 04:15 PM)"])
    buf = io.BytesIO()
    wb.save(buf)

    r_insp = client.post(
        "/api/import-export/upload/inspect",
        data={"module_type": "faculty_master"},
        files={"file": ("fac_update.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=hdr,
    )
    insp = r_insp.json()
    r_diff = client.post(
        "/api/import-export/upload/preview-diff",
        json={
            "upload_id": insp["upload_id"],
            "module_type": "faculty_master",
            "sheet_name": "Faculty",
            "column_mapping": insp["suggested_mappings"]["Faculty"],
            "import_mode": "update_existing",
        },
        headers=hdr,
    )
    assert r_diff.status_code == 200
    diff = r_diff.json()
    assert diff["summary"]["update"] == 1
    changes = diff["items"][0]["changes"]
    assert any(c["field"] == "Faculty Name" and c["existing"] == "Dr. Aarav Mehta" and c["new"] == "Dr. Aarav Mehta Renamed" for c in changes)


def test_18_and_20_venue_edit_occupancy_and_timetable_generation_with_updated_data(client, db_session):
    """Tests 18 & 20: Edit venue and verify occupancy report updates; generate timetable using updated faculty & L/T/P scheme."""
    hdr = _login(client)
    ay = db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    venue = db_session.query(Venue).filter(Venue.venue_code == "A-101").first()

    # 18. Edit venue name & capacity -> check floor occupancy report reflects update
    r_v = client.put(
        f"/api/master/venues/{venue.id}",
        json={
            "venue_code": "A-101",
            "name": "Room 101 Smart Hall",
            "building": venue.building,
            "block": venue.block,
            "floor": venue.floor,
            "department_id": venue.department_id,
            "venue_type": venue.venue_type,
            "seating_capacity": 88,
            "computer_capacity": 0,
            "sharing_permitted": True,
            "status": "Available",
            "is_active": True,
        },
        headers=hdr,
    )
    assert r_v.status_code == 200
    occ = client.get(f"/api/reports/view/floor_venue_occupancy?academic_year_id={ay.id}", headers=hdr).json()["rows"]
    assert any(r["venue_code"] == "A-101" and r["name"] == "Room 101 Smart Hall" and r["capacity"] == 88 for r in occ)

    # 20. Update a subject with L=2, T=1, P=0 -> generate timetable -> verify exact 2 Theory + 1 Tutorial scheduled
    mca = db_session.query(Program).filter(Program.abbreviation == "MCA").first()
    subj = db_session.query(TeachingSchemeEntry).filter(TeachingSchemeEntry.program_id == mca.id, TeachingSchemeEntry.subject_code == "MCA103").first()
    subj.weekly_theory_lectures = 2
    subj.weekly_tutorials = 1
    db_session.commit()

    gen = client.post("/api/timetables/generate", json={"academic_year_id": ay.id}, headers=hdr)
    assert gen.status_code == 200 and gen.json()["success"]
    vid = gen.json()["primary"]["version_id"]

    slots = client.get(f"/api/timetables/versions/{vid}/slots?program_id={mca.id}&subject_code=MCA103", headers=hdr).json()["slots"]
    assert sum(1 for s in slots if s["session_type"] == "Theory") == 2
    assert sum(1 for s in slots if s["session_type"] == "Tutorial") == 1
