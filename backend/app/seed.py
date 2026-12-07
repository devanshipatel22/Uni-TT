from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_COORDINATOR,
    ROLE_DEPARTMENT_ADMIN,
    ROLE_FACULTY,
    ROLE_SUPER_ADMIN,
    get_password_hash,
)
from app.config import TEMPLATE_DIR
from app.models import (
    AcademicYear,
    Department,
    Faculty,
    FacultyShift,
    FacultySubjectAllocation,
    Program,
    SystemSetting,
    TeachingSchemeEntry,
    TimeSlot,
    TimeSlotTemplate,
    TimetableTemplate,
    User,
    Venue,
)
from app.services.batch_service import generate_and_save_batches


def _create_sample_university_template(db: Session):
    if db.query(TimetableTemplate).count() > 0:
        return
    tpl_path = TEMPLATE_DIR / "university_prescribed_template.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Weekly Timetable"

    # Styled University Header
    ws.merge_cells("A1:G1")
    ws["A1"] = "UNIVERSITY ACADEMIC TIMETABLE (PRESCRIBED FORMAT)"
    ws["A1"].font = Font(bold=True, size=14, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="0F172A")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    ws["A2"] = "Program:"
    ws["B2"] = ""  # program_cell
    ws["C2"] = "Semester:"
    ws["D2"] = ""  # semester_cell
    ws["E2"] = "Section:"
    ws["F2"] = ""  # section_cell
    ws["G2"] = ""  # academic_year_cell
    for col in ("A", "C", "E"):
        ws[f"{col}2"].font = Font(bold=True)

    headers = ["Time Slot", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    ws.append(headers)  # Row 3
    thin = Border(
        left=Side(style="thin", color="334155"),
        right=Side(style="thin", color="334155"),
        top=Side(style="thin", color="334155"),
        bottom=Side(style="thin", color="334155"),
    )
    for c_idx in range(1, 8):
        cell = ws.cell(row=3, column=c_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E40AF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin

    slot_labels = [
        "07:30 - 08:20",
        "08:20 - 09:10",
        "09:20 - 10:10",
        "10:10 - 11:00",
        "11:00 - 11:50",
        "11:50 - 12:40",
        "13:00 - 13:50",
        "13:50 - 14:40",
        "14:40 - 15:30",
    ]
    time_rows = {}
    for idx, label in enumerate(slot_labels, start=4):
        ws.cell(row=idx, column=1, value=label).font = Font(bold=True)
        for c_idx in range(1, 8):
            c = ws.cell(row=idx, column=c_idx)
            c.border = thin
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[idx].height = 48
        time_rows[label] = idx

    ws.column_dimensions["A"].width = 18
    for col in ("B", "C", "D", "E", "F", "G"):
        ws.column_dimensions[col].width = 26

    wb.save(tpl_path)

    from app.services.template_service import inspect_template_workbook
    inspection = inspect_template_workbook(tpl_path)
    mapping = {
        "sheet_name": "Weekly Timetable",
        "program_cell": "B2",
        "semester_cell": "D2",
        "section_cell": "F2",
        "academic_year_cell": "G2",
        "day_columns": {
            "Monday": "B",
            "Tuesday": "C",
            "Wednesday": "D",
            "Thursday": "E",
            "Friday": "F",
            "Saturday": "G",
        },
        "time_rows": time_rows,
        "cell_format_pattern": "{subject_code} - {subject_name}\n{faculty}\n{venue} {batch}",
        "orientation": "days_as_columns",
    }
    db.add(
        TimetableTemplate(
            name="University Prescribed Standard Format",
            file_path=str(tpl_path),
            original_filename="university_prescribed_template.xlsx",
            sheet_name="Weekly Timetable",
            mapping_config=mapping,
            preview_grid=inspection,
        )
    )
    db.commit()


def seed_initial_data(db: Session):
    if db.query(Department).count() > 0:
        return

    # 1. System Settings
    default_settings = [
        ("full_time_unit", 1.0, "Full-Time faculty relative workload unit"),
        ("part_time_unit", 0.5, "Part-Time faculty relative workload unit"),
        ("practical_count_mode", "actual_hours", "Count practicals as actual_hours or slot_unit"),
        ("default_max_weekly_hours", 18.0, "Default max weekly hours for full-time faculty"),
        ("default_min_weekly_hours", 6.0, "Default min weekly hours for full-time faculty"),
        ("default_max_classroom_size", 80, "Max students per classroom"),
        ("default_max_lab_batch_size", 30, "Max students per practical batch"),
        ("max_consecutive_lectures", 3, "Preferred max consecutive lectures per faculty"),
    ]
    for k, v, desc in default_settings:
        db.add(SystemSetting(key=k, value=v, description=desc))

    # 2. Academic Year
    ay = AcademicYear(label="2026-27", start_date="2026-07-01", end_date="2027-05-31", is_active=True)
    db.add(ay)
    db.flush()

    # 3. Departments
    dept_ca = Department(
        code="CA",
        name="Department of Computer Applications",
        description="Undergraduate & Postgraduate Computer Applications (BCA, MCA)",
    )
    dept_cs = Department(
        code="CS",
        name="Department of Computer Science",
        description="Undergraduate & Postgraduate Computer Science (BSc CS, MSc CS)",
    )
    db.add_all([dept_ca, dept_cs])
    db.flush()

    # 4. Faculty Shifts (from specification 5.1)
    s1 = FacultyShift(name="Shift 1 (07:25 AM - 02:25 PM)", start_time="07:25", end_time="14:25", description="Morning full-day shift")
    s2 = FacultyShift(name="Shift 2 (09:15 AM - 04:15 PM)", start_time="09:15", end_time="16:15", description="Regular day shift")
    s3 = FacultyShift(name="Shift 3 (09:15 AM - 01:00 PM)", start_time="09:15", end_time="13:00", description="Half-day / Part-time morning shift")
    s4 = FacultyShift(name="Shift 4 (10:00 AM - 05:00 PM)", start_time="10:00", end_time="17:00", description="Late day shift")
    db.add_all([s1, s2, s3, s4])
    db.flush()

    # 5. Time Slot Templates (Section 9)
    # A. Master's: 07:30 AM - 11:00 AM
    t_pg = TimeSlotTemplate(
        name="Master's Morning Window (07:30 AM - 11:00 AM)",
        degree_level="Masters",
        academic_window="07:30 AM - 11:00 AM",
        start_time="07:30",
        end_time="11:00",
        days_per_week=6,
        is_default=True,
    )
    db.add(t_pg)
    db.flush()
    for order, lbl, st, et, stype, dur in [
        (1, "Slot 1", "07:30", "08:20", "lecture", 50),
        (2, "Slot 2", "08:20", "09:10", "lecture", 50),
        (3, "Break", "09:10", "09:20", "break", 10),
        (4, "Slot 3", "09:20", "10:10", "lecture", 50),
        (5, "Slot 4", "10:10", "11:00", "lecture", 50),
    ]:
        db.add(TimeSlot(template_id=t_pg.id, slot_order=order, label=lbl, start_time=st, end_time=et, slot_type=stype, duration_minutes=dur))

    # B1. Bachelor's Window 1: 07:30 AM - 11:00 AM
    t_ug1 = TimeSlotTemplate(
        name="Bachelor's Window 1 (07:30 AM - 11:00 AM)",
        degree_level="Bachelors",
        academic_window="07:30 AM - 11:00 AM",
        start_time="07:30",
        end_time="11:00",
        days_per_week=6,
    )
    db.add(t_ug1)
    db.flush()
    for order, lbl, st, et, stype, dur in [
        (1, "Slot 1", "07:30", "08:20", "lecture", 50),
        (2, "Slot 2", "08:20", "09:10", "lecture", 50),
        (3, "Break", "09:10", "09:20", "break", 10),
        (4, "Slot 3", "09:20", "10:10", "lecture", 50),
        (5, "Slot 4", "10:10", "11:00", "lecture", 50),
    ]:
        db.add(TimeSlot(template_id=t_ug1.id, slot_order=order, label=lbl, start_time=st, end_time=et, slot_type=stype, duration_minutes=dur))

    # B2. Bachelor's Window 2: 09:20 AM - 01:00 PM
    t_ug2 = TimeSlotTemplate(
        name="Bachelor's Window 2 (09:20 AM - 01:00 PM)",
        degree_level="Bachelors",
        academic_window="09:20 AM - 01:00 PM",
        start_time="09:20",
        end_time="13:00",
        days_per_week=6,
        is_default=True,
    )
    db.add(t_ug2)
    db.flush()
    for order, lbl, st, et, stype, dur in [
        (1, "Slot 1", "09:20", "10:10", "lecture", 50),
        (2, "Slot 2", "10:10", "11:00", "lecture", 50),
        (3, "Break", "11:00", "11:15", "break", 15),
        (4, "Slot 3", "11:15", "12:05", "lecture", 50),
        (5, "Slot 4", "12:05", "12:55", "lecture", 50),
    ]:
        db.add(TimeSlot(template_id=t_ug2.id, slot_order=order, label=lbl, start_time=st, end_time=et, slot_type=stype, duration_minutes=dur))

    # B3. Bachelor's Window 3: 11:00 AM - 03:50 PM
    t_ug3 = TimeSlotTemplate(
        name="Bachelor's Window 3 (11:00 AM - 03:50 PM)",
        degree_level="Bachelors",
        academic_window="11:00 AM - 03:50 PM",
        start_time="11:00",
        end_time="15:50",
        days_per_week=6,
    )
    db.add(t_ug3)
    db.flush()
    for order, lbl, st, et, stype, dur in [
        (1, "Slot 1", "11:00", "11:50", "lecture", 50),
        (2, "Slot 2", "11:50", "12:40", "lecture", 50),
        (3, "Lunch", "12:40", "13:10", "lunch", 30),
        (4, "Slot 3", "13:10", "14:00", "lecture", 50),
        (5, "Slot 4", "14:00", "14:50", "lecture", 50),
        (6, "Slot 5", "14:50", "15:40", "lecture", 50),
    ]:
        db.add(TimeSlot(template_id=t_ug3.id, slot_order=order, label=lbl, start_time=st, end_time=et, slot_type=stype, duration_minutes=dur))

    # 6. Venues across Building A and Building B
    venues_data = [
        ("A-101", "Room 101", "Building A", "Main", "Ground Floor", dept_ca.id, "Classroom", 70, 0, True),
        ("A-102", "Room 102", "Building A", "Main", "Ground Floor", dept_cs.id, "Classroom", 95, 0, True),
        ("A-201", "Room 201", "Building A", "Main", "First Floor", None, "Classroom", 90, 0, True),
        ("A-202", "Computer Lab 1", "Building A", "Main", "First Floor", dept_ca.id, "Computer Laboratory", 35, 35, True),
        ("A-203", "Computer Lab 2", "Building A", "Main", "First Floor", dept_ca.id, "Computer Laboratory", 35, 35, True),
        ("A-301", "AI & Data Lab", "Building A", "Main", "Second Floor", dept_cs.id, "Computer Laboratory", 35, 35, True),
        ("A-302", "Systems Lab", "Building A", "Main", "Second Floor", dept_cs.id, "Computer Laboratory", 35, 35, True),
        ("B-101", "Seminar Hall B1", "Building B", "East", "Ground Floor", None, "Classroom", 120, 0, True),
        ("B-201", "Cloud Lab B2", "Building B", "East", "First Floor", None, "Specialized Laboratory", 35, 35, True),
        ("B-301", "Room B-301", "Building B", "East", "Second Floor", None, "Classroom", 65, 0, True),
    ]
    for code, name, bldg, blk, flr, did, vtype, scap, ccap, share in venues_data:
        db.add(
            Venue(
                venue_code=code,
                name=name,
                building=bldg,
                block=blk,
                floor=flr,
                department_id=did,
                venue_type=vtype,
                seating_capacity=scap,
                computer_capacity=ccap,
                sharing_permitted=share,
                facilities="Projector, Smart Board" if vtype == "Classroom" else "Workstations, Linux/Windows Dual Boot, LAN",
            )
        )
    db.flush()

    # 7. Faculty Members (CA & CS, Full-Time & Part-Time, across shifts)
    f1 = Faculty(faculty_code="FAC-CA01", name="Dr. Aarav Mehta", email="aarav@uni.edu", department_id=dept_ca.id, designation="Professor", employment_type="Full-Time", shift_id=s1.id, max_weekly_hours=18, min_weekly_hours=8)
    f2 = Faculty(faculty_code="FAC-CA02", name="Prof. Priya Nair", email="priya@uni.edu", department_id=dept_ca.id, designation="Assistant Professor", employment_type="Full-Time", shift_id=s1.id, max_weekly_hours=18, min_weekly_hours=8)
    f3 = Faculty(faculty_code="FAC-CA03", name="Ms. Ritu Sharma", email="ritu@uni.edu", department_id=dept_ca.id, designation="Visiting Lecturer", employment_type="Part-Time", shift_id=s3.id, max_weekly_hours=10, min_weekly_hours=4)
    f4 = Faculty(faculty_code="FAC-CS01", name="Dr. Vikram Rao", email="vikram@uni.edu", department_id=dept_cs.id, designation="Associate Professor", employment_type="Full-Time", shift_id=s1.id, max_weekly_hours=18, min_weekly_hours=8)
    f5 = Faculty(faculty_code="FAC-CS02", name="Prof. Sneha Iyer", email="sneha@uni.edu", department_id=dept_cs.id, designation="Assistant Professor", employment_type="Full-Time", shift_id=s2.id, max_weekly_hours=18, min_weekly_hours=8)
    f6 = Faculty(faculty_code="FAC-CS03", name="Mr. Karan Joshi", email="karan@uni.edu", department_id=dept_cs.id, designation="Adjunct Faculty", employment_type="Part-Time", shift_id=s3.id, max_weekly_hours=10, min_weekly_hours=4)
    db.add_all([f1, f2, f3, f4, f5, f6])
    db.flush()

    # 8. Academic Programs
    p_mca = Program(department_id=dept_ca.id, academic_year_id=ay.id, name="Master of Computer Applications", abbreviation="MCA", degree_level="Masters", semester=1, section="A", student_strength=60, teaching_days=6, time_slot_template_id=t_pg.id)
    p_bca = Program(department_id=dept_ca.id, academic_year_id=ay.id, name="Bachelor of Computer Applications", abbreviation="BCA", degree_level="Bachelors", semester=1, section="A", student_strength=60, teaching_days=6, time_slot_template_id=t_ug2.id)
    p_msc = Program(department_id=dept_cs.id, academic_year_id=ay.id, name="MSc Computer Science", abbreviation="MSc CS", degree_level="Masters", semester=1, section="A", student_strength=90, teaching_days=6, time_slot_template_id=t_pg.id)
    p_bsc = Program(department_id=dept_cs.id, academic_year_id=ay.id, name="BSc Computer Science", abbreviation="BSc CS", degree_level="Bachelors", semester=1, section="A", student_strength=60, teaching_days=6, time_slot_template_id=t_ug3.id)
    db.add_all([p_mca, p_bca, p_msc, p_bsc])
    db.flush()

    # 9. Teaching Schemes & Allocations & Automatic Batches
    schemes_seed = [
        # MCA Sem 1 (60 students -> 2 lab batches of 30)
        (dept_ca.id, p_mca.id, "MCA101", "Advanced Data Structures", "Theory+Practical", 3, 2, True, 60, "Classroom", [f1]),
        (dept_ca.id, p_mca.id, "MCA102", "Enterprise Java & Web", "Theory+Practical", 3, 2, True, 60, "Classroom", [f2, f4]),  # Shared CS faculty Dr. Vikram Rao!
        (dept_ca.id, p_mca.id, "MCA103", "Database Management Systems", "Theory", 3, 0, False, 60, "Classroom", [f1, f2]),
        # BCA Sem 1 (09:20 - 13:00 -> Shift 1/2/3 compatible!)
        (dept_ca.id, p_bca.id, "BCA101", "Programming in C", "Theory+Practical", 3, 2, True, 60, "Classroom", [f2, f3]),
        (dept_ca.id, p_bca.id, "BCA102", "Computer Fundamentals", "Theory", 3, 0, False, 60, "Classroom", [f3]),
        # MSc CS Sem 1 (90 students -> 3 lab batches of 30!)
        (dept_cs.id, p_msc.id, "MSC101", "Design & Analysis of Algorithms", "Theory+Practical", 3, 2, True, 90, "Classroom", [f4]),
        (dept_cs.id, p_msc.id, "MSC102", "Machine Learning Foundations", "Theory", 3, 0, False, 90, "Classroom", [f1, f4]),
        # BSc CS Sem 1 (11:00 - 15:50 -> Shift 1/2/4 compatible!)
        (dept_cs.id, p_bsc.id, "BSC101", "Python Programming", "Theory+Practical", 3, 2, True, 60, "Classroom", [f5]),
        (dept_cs.id, p_bsc.id, "BSC102", "Discrete Mathematics", "Theory", 3, 0, False, 60, "Classroom", [f5]),
    ]
    for did, pid, scode, sname, stype, wt, wp, batch_req, strength, vtype, facs in schemes_seed:
        entry = TeachingSchemeEntry(
            academic_year_id=ay.id,
            department_id=did,
            program_id=pid,
            subject_code=scode,
            subject_name=sname,
            subject_type=stype,
            weekly_theory_lectures=wt,
            weekly_practical_hours=wp,
            practical_batch_required=batch_req,
            practical_slots_per_session=2,
            student_strength=strength,
            venue_type_required=vtype,
            required_capacity=strength,
        )
        db.add(entry)
        db.flush()
        for f_obj in facs:
            db.add(FacultySubjectAllocation(academic_year_id=ay.id, faculty_id=f_obj.id, teaching_scheme_entry_id=entry.id, subject_type="Both"))
        if batch_req and wp > 0:
            generate_and_save_batches(db, pid, entry.id, strength, 30)

    # 10. Users (RBAC roles)
    users = [
        User(username="admin", email="admin@university.edu", full_name="Super Administrator", hashed_password=get_password_hash("admin123"), role=ROLE_SUPER_ADMIN),
        User(username="hod_ca", email="hod.ca@university.edu", full_name="HOD Computer Applications", hashed_password=get_password_hash("hod123"), role=ROLE_DEPARTMENT_ADMIN, department_id=dept_ca.id),
        User(username="hod_cs", email="hod.cs@university.edu", full_name="HOD Computer Science", hashed_password=get_password_hash("hod123"), role=ROLE_DEPARTMENT_ADMIN, department_id=dept_cs.id),
        User(username="coordinator", email="coord@university.edu", full_name="Timetable Coordinator", hashed_password=get_password_hash("coord123"), role=ROLE_COORDINATOR),
        User(username="aarav", email="aarav@uni.edu", full_name="Dr. Aarav Mehta", hashed_password=get_password_hash("faculty123"), role=ROLE_FACULTY, department_id=dept_ca.id, faculty_id=f1.id),
    ]
    db.add_all(users)
    db.commit()

    # 11. Sample University Excel Template
    _create_sample_university_template(db)
