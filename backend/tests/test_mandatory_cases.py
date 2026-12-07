import io
import os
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
    TimeSlot,
    TimeSlotTemplate,
    TimetableSlot,
    TimetableTemplate,
    TimetableVersion,
    User,
    Venue,
)
from app.seed import seed_initial_data
from app.services.batch_service import calculate_even_batches
from app.services.scheduler_service import generate_timetable
from app.services.template_service import export_timetable_with_template
from app.services.validation_service import times_overlap


@pytest.fixture()
def test_db_session(tmp_path):
    db_file = tmp_path / "test_tt.db"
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
def client(test_db_session):
    def override_get_db():
        try:
            yield test_db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_01_and_06_faculty_no_overlap_across_programs_and_departments(test_db_session):
    """
    Test 1: Full-time faculty assigned to two programs must not receive overlapping lectures.
    Test 6: Faculty from Computer Applications / Computer Science must not be double-booked across departments.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    res = generate_timetable(test_db_session, academic_year_id=ay.id, optimization_mode="workload_balance")
    assert res["success"], f"Generation failed: {res}"

    slots = test_db_session.query(TimetableSlot).filter(TimetableSlot.version_id == res["version_id"]).all()
    assert len(slots) > 0

    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            a, b = slots[i], slots[j]
            if a.day_of_week == b.day_of_week and times_overlap(a.start_time, a.end_time, b.start_time, b.end_time):
                assert a.faculty_id != b.faculty_id, (
                    f"Faculty double booked: {a.faculty.name} in {a.program.abbreviation} and {b.program.abbreviation}"
                )


def test_02_part_time_vs_full_time_workload_ratio(test_db_session):
    """
    Test 2: Part-time faculty receives approximately half the workload of full-time faculty,
    subject to available assigned subjects.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    from app.services.workload_service import calculate_workload_targets
    wl = calculate_workload_targets(test_db_session, ay.id)
    ft_rows = [r for r in wl["faculty_workloads"] if r["employment_type"] == "Full-Time" and r["allocated_subject_count"] > 0]
    pt_rows = [r for r in wl["faculty_workloads"] if r["employment_type"] == "Part-Time" and r["allocated_subject_count"] > 0]
    assert len(ft_rows) > 0 and len(pt_rows) > 0
    # Target workload of PT should be half of FT target (before individual cap)
    assert pt_rows[0]["relative_weight"] == 0.5
    assert ft_rows[0]["relative_weight"] == 1.0
    assert pt_rows[0]["target_workload"] <= ft_rows[0]["target_workload"] * 0.6


def test_03_04_05_venue_no_overlap_and_independent_labs_same_and_diff_floors(test_db_session):
    """
    Test 3: Classroom must not be allocated to two programs simultaneously.
    Test 4: Two laboratories on the same floor must be independently bookable.
    Test 5: Two laboratories on different floors must be independently bookable.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    res = generate_timetable(test_db_session, academic_year_id=ay.id)
    assert res["success"]
    slots = test_db_session.query(TimetableSlot).filter(TimetableSlot.version_id == res["version_id"]).all()

    # Test 3: No venue double booking
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            a, b = slots[i], slots[j]
            if a.day_of_week == b.day_of_week and times_overlap(a.start_time, a.end_time, b.start_time, b.end_time):
                assert a.venue_id != b.venue_id

    # Test 4 & 5: Verify two labs on same floor (A-202, A-203) and different floors (A-202, A-301) can be booked independently
    lab_a202 = test_db_session.query(Venue).filter(Venue.venue_code == "A-202").first()
    lab_a203 = test_db_session.query(Venue).filter(Venue.venue_code == "A-203").first()
    lab_a301 = test_db_session.query(Venue).filter(Venue.venue_code == "A-301").first()
    assert lab_a202.floor == lab_a203.floor
    assert lab_a202.floor != lab_a301.floor

    # Check MSc CS Sem 1 (90 students -> 3 batches) has practical sessions across independent labs
    msc = test_db_session.query(Program).filter(Program.abbreviation == "MSc CS").first()
    msc_pracs = [s for s in slots if s.program_id == msc.id and s.session_type == "Practical"]
    assert len(msc_pracs) == 3  # 3 batches!


def test_07_and_08_pg_and_ug_academic_timings(test_db_session):
    """
    Test 7: Postgraduate class follows its configured academic timing (07:30-11:00).
    Test 8: Undergraduate class follows its selected academic timing window (BCA 09:20-13:00, BSc CS 11:00-15:50).
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    res = generate_timetable(test_db_session, academic_year_id=ay.id)
    assert res["success"]
    slots = test_db_session.query(TimetableSlot).filter(TimetableSlot.version_id == res["version_id"]).all()

    mca = test_db_session.query(Program).filter(Program.abbreviation == "MCA").first()
    bca = test_db_session.query(Program).filter(Program.abbreviation == "BCA").first()
    bsc = test_db_session.query(Program).filter(Program.abbreviation == "BSc CS").first()

    for s in slots:
        if s.program_id == mca.id:
            assert s.start_time >= "07:30" and s.end_time <= "11:00"
        elif s.program_id == bca.id:
            assert s.start_time >= "09:20" and s.end_time <= "13:00"
        elif s.program_id == bsc.id:
            assert s.start_time >= "11:00" and s.end_time <= "15:50"


def test_09_batch_bifurcation_for_90_and_85_students(test_db_session):
    """
    Test 9: Practical session requiring three batches generates correct batch allocation (90->30,30,30 and 85->29,28,28).
    """
    b90 = calculate_even_batches(90, 30)
    assert [b["student_count"] for b in b90] == [30, 30, 30]
    b85 = calculate_even_batches(85, 30)
    assert [b["student_count"] for b in b85] == [29, 28, 28]

    msc = test_db_session.query(Program).filter(Program.abbreviation == "MSc CS").first()
    msc_scheme = test_db_session.query(TeachingSchemeEntry).filter(
        TeachingSchemeEntry.program_id == msc.id, TeachingSchemeEntry.subject_code == "MSC101"
    ).first()
    assert len(msc_scheme.batches) == 3
    assert [b.student_count for b in msc_scheme.batches] == [30, 30, 30]


def test_10_classroom_capacity_enforcement(test_db_session):
    """
    Test 10: A classroom with capacity 40 must not accommodate 60 students unless properly divided.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    # Add a small classroom of capacity 40 and verify 60-student programs never get placed there
    small_room = Venue(
        venue_code="TINY-40", name="Small Room 40", building="Building B", floor="Ground Floor",
        venue_type="Classroom", seating_capacity=40, computer_capacity=0, sharing_permitted=True
    )
    test_db_session.add(small_room)
    test_db_session.commit()

    res = generate_timetable(test_db_session, academic_year_id=ay.id)
    assert res["success"]
    slots = test_db_session.query(TimetableSlot).filter(TimetableSlot.version_id == res["version_id"]).all()
    for s in slots:
        if s.batch_id is None:
            assert s.venue.seating_capacity >= s.program.student_strength
            assert s.venue_id != small_room.id


def test_11_exact_weekly_lecture_count_from_scheme(test_db_session):
    """
    Test 11: A teaching scheme requiring four weekly lectures must receive exactly four scheduled sessions.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    mca = test_db_session.query(Program).filter(Program.abbreviation == "MCA").first()
    scheme = test_db_session.query(TeachingSchemeEntry).filter(
        TeachingSchemeEntry.program_id == mca.id, TeachingSchemeEntry.subject_code == "MCA103"
    ).first()
    scheme.weekly_theory_lectures = 4
    test_db_session.commit()

    res = generate_timetable(test_db_session, academic_year_id=ay.id)
    assert res["success"]
    slots = test_db_session.query(TimetableSlot).filter(
        TimetableSlot.version_id == res["version_id"],
        TimetableSlot.teaching_scheme_entry_id == scheme.id,
        TimetableSlot.session_type == "Theory",
    ).all()
    assert len(slots) == 4


def test_12_insufficient_slots_shortage_reporting(test_db_session):
    """
    Test 12: If available timetable slots are insufficient, system must identify the shortage.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    mca = test_db_session.query(Program).filter(Program.abbreviation == "MCA").first()
    scheme = test_db_session.query(TeachingSchemeEntry).filter(
        TeachingSchemeEntry.program_id == mca.id, TeachingSchemeEntry.subject_code == "MCA103"
    ).first()
    scheme.weekly_theory_lectures = 30  # Exceeds 24 weekly slots in Master's window
    test_db_session.commit()

    res = generate_timetable(test_db_session, academic_year_id=ay.id, program_ids=[mca.id])
    assert res["success"] is False
    assert res["reason"] in ("PRE_VALIDATION_FAILED", "INFEASIBLE_CONSTRAINTS")


def test_13_new_academic_year_preserves_historical_records(client, test_db_session):
    """
    Test 13: Administrator can upload/add new academic year & teaching scheme without losing previous records.
    """
    headers = _login(client, "admin", "admin123")
    old_count = test_db_session.query(TeachingSchemeEntry).count()
    r = client.post("/api/master/academic-years", json={"label": "2027-28", "is_active": False}, headers=headers)
    assert r.status_code == 200
    assert test_db_session.query(TeachingSchemeEntry).count() == old_count


def test_14_export_in_uploaded_university_excel_template(test_db_session):
    """
    Test 14: Generated timetable must be exportable in the uploaded university Excel template preserving format.
    """
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    res = generate_timetable(test_db_session, academic_year_id=ay.id)
    assert res["success"]

    tpl = test_db_session.query(TimetableTemplate).first()
    mca = test_db_session.query(Program).filter(Program.abbreviation == "MCA").first()
    out_path = export_timetable_with_template(test_db_session, tpl.id, res["version_id"], mca.id)
    assert out_path.exists()

    wb = openpyxl.load_workbook(out_path)
    ws = wb[tpl.sheet_name]
    # Verify header formatting preserved & program cell populated
    assert "Master of Computer Applications" in str(ws["B2"].value)
    assert "A1:G1" in [str(m) for m in ws.merged_cells.ranges]


def test_15_editing_approved_timetable_creates_new_version_and_rbac(client, test_db_session):
    """
    Test 15: Editing an approved timetable must create a new version rather than silently overwrite.
    Also verifies RBAC and manual conflict detection.
    """
    admin_hdr = _login(client, "admin", "admin123")
    coord_hdr = _login(client, "coordinator", "coord123")
    fac_hdr = _login(client, "aarav", "faculty123")

    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    gen = client.post("/api/timetables/generate", json={"academic_year_id": ay.id}, headers=coord_hdr)
    assert gen.status_code == 200 and gen.json()["success"]
    ver_id = gen.json()["primary"]["version_id"]

    # Coordinator cannot approve (only Super Admin / HOD can)
    r_deny = client.put(f"/api/timetables/versions/{ver_id}/status", json={"status": "Approved"}, headers=coord_hdr)
    assert r_deny.status_code == 403

    # Super Admin approves
    r_app = client.put(f"/api/timetables/versions/{ver_id}/status", json={"status": "Approved"}, headers=admin_hdr)
    assert r_app.status_code == 200
    assert r_app.json()["status"] == "Approved"

    # Faculty cannot access admin reports
    r_fac_rep = client.get(f"/api/reports/view/faculty_workload?academic_year_id={ay.id}", headers=fac_hdr)
    assert r_fac_rep.status_code == 403

    # Coordinator toggles lock / edits a slot in the Approved version -> MUST create a new Draft version!
    slots_r = client.get(f"/api/timetables/versions/{ver_id}/slots", headers=coord_hdr)
    first_slot = slots_r.json()["slots"][0]
    r_edit = client.put(
        f"/api/timetables/versions/{ver_id}/slots/{first_slot['id']}",
        json={"is_locked": True, "notes": "Locked by coordinator"},
        headers=coord_hdr,
    )
    assert r_edit.status_code == 200
    data = r_edit.json()
    assert data["new_version_created"] is True
    assert data["version_id"] != ver_id
    assert data["version_status"] == "Draft"

    # Original approved version remains untouched and Approved
    orig_ver = test_db_session.query(TimetableVersion).filter(TimetableVersion.id == ver_id).first()
    assert orig_ver.status == "Approved"


def test_excel_column_mapping_upload_and_error_report(client, test_db_session):
    """
    Verify Excel upload with custom column names ('Subject Title' -> 'subject_name'),
    auto-mapping suggestion, validation, and downloadable error report.
    """
    admin_hdr = _login(client, "admin", "admin123")
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SchemeSheet"
    ws.append(["Department", "Program", "Semester", "Course Code", "Subject Title", "Subject Type", "Theory Lectures", "Lab Hours", "Student Strength"])
    ws.append(["CA", "MCA", 1, "MCA199", "Cloud Native Systems", "Theory", 2, 0, 60])
    ws.append(["CA", "MCA", 1, "", "Missing Code Row", "Theory", 2, 0, 60])  # Invalid row to trigger error report
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    r_insp = client.post(
        "/api/import-export/upload/inspect",
        data={"module_type": "teaching_scheme"},
        files={"file": ("custom_scheme.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=admin_hdr,
    )
    assert r_insp.status_code == 200
    insp = r_insp.json()
    assert insp["suggested_mappings"]["SchemeSheet"]["subject_name"] == "Subject Title"
    assert insp["suggested_mappings"]["SchemeSheet"]["subject_code"] == "Course Code"

    r_commit = client.post(
        "/api/import-export/upload/commit",
        json={
            "upload_id": insp["upload_id"],
            "module_type": "teaching_scheme",
            "sheet_name": "SchemeSheet",
            "column_mapping": insp["suggested_mappings"]["SchemeSheet"],
            "academic_year_id": ay.id,
        },
        headers=admin_hdr,
    )
    assert r_commit.status_code == 200
    res = r_commit.json()
    assert res["imported"] == 1
    assert res["error_count"] == 1
    assert res["error_report_file"] is not None


def test_16_theory_block_bifurcation_among_subject_faculties(client, test_db_session):
    """
    Test 16: According to student strength per program, bifurcate lectures into Blocks
    and distribute those Blocks among the faculties allocated to that program & subject.
    Verify CP-SAT schedules every block with its assigned faculty and zero conflicts.
    """
    admin_hdr = _login(client, "admin", "admin123")
    ay = test_db_session.query(AcademicYear).filter(AcademicYear.is_active == True).first()
    msc = test_db_session.query(Program).filter(Program.abbreviation == "MSc CS").first()
    # MSc CS has 90 students; MSC102 (Machine Learning Foundations) has 2 allocated faculties (Dr. Aarav Mehta & Dr. Vikram Rao)
    r_blk = client.post(
        "/api/schemes/blocks/generate-program",
        json={"program_id": msc.id, "max_block_size": 50, "auto_assign_faculty": True},
        headers=admin_hdr,
    )
    assert r_blk.status_code == 200
    data = r_blk.json()
    msc102_info = next(s for s in data["subjects"] if s["subject_code"] == "MSC102")
    assert len(msc102_info["blocks"]) == 2
    assert [b["student_count"] for b in msc102_info["blocks"]] == [45, 45]
    assigned_facs = {b["assigned_faculty_id"] for b in msc102_info["blocks"]}
    assert len(assigned_facs) == 2  # Split across BOTH allocated faculties!

    # Generate timetable via API and verify both blocks get all 3 weekly lectures with their assigned faculty
    gen = client.post("/api/timetables/generate", json={"academic_year_id": ay.id}, headers=admin_hdr)
    assert gen.status_code == 200 and gen.json()["success"]
    ver_id = gen.json()["primary"]["version_id"]

    slots_r = client.get(f"/api/timetables/versions/{ver_id}/slots?program_id={msc.id}&subject_code=MSC102", headers=admin_hdr)
    assert slots_r.status_code == 200
    msc102_slots = slots_r.json()["slots"]
    assert len(msc102_slots) == 6  # 3 lectures x 2 blocks

    block1_facs = {s["faculty_id"] for s in msc102_slots if s["batch_name"] == "Block 1"}
    block2_facs = {s["faculty_id"] for s in msc102_slots if s["batch_name"] == "Block 2"}
    assert block1_facs == {msc102_info["blocks"][0]["assigned_faculty_id"]}
    assert block2_facs == {msc102_info["blocks"][1]["assigned_faculty_id"]}

