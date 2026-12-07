from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(150), unique=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(40), nullable=False)  # super_admin, department_admin, timetable_coordinator, faculty
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    faculty_id = Column(Integer, ForeignKey("faculty.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    department = relationship("Department", foreign_keys=[department_id])
    faculty = relationship("Faculty", foreign_keys=[faculty_id])


class AcademicYear(Base):
    __tablename__ = "academic_years"

    id = Column(Integer, primary_key=True, index=True)
    label = Column(String(30), unique=True, nullable=False)  # e.g. 2026-27
    start_date = Column(String(20), nullable=True)
    end_date = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False)  # CA, CS
    name = Column(String(150), unique=True, nullable=False)
    head_name = Column(String(150), nullable=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)


class FacultyShift(Base):
    __tablename__ = "faculty_shifts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    start_time = Column(String(10), nullable=False)  # HH:MM 24h e.g. "07:25"
    end_time = Column(String(10), nullable=False)    # HH:MM 24h e.g. "14:25"
    working_days = Column(JSON, default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    description = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)


class TimeSlotTemplate(Base):
    __tablename__ = "time_slot_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    degree_level = Column(String(40), nullable=False)  # Masters, Bachelors, Other
    academic_window = Column(String(60), nullable=False)  # e.g. "07:30 AM - 11:00 AM"
    start_time = Column(String(10), nullable=False)  # "07:30"
    end_time = Column(String(10), nullable=False)    # "11:00"
    days_per_week = Column(Integer, default=6)
    working_days = Column(JSON, default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    consecutive_lectures_allowed = Column(Boolean, default=True)
    practical_multi_slot_allowed = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)

    slots = relationship("TimeSlot", back_populates="template", cascade="all, delete-orphan", order_by="TimeSlot.slot_order")


class TimeSlot(Base):
    __tablename__ = "time_slots"

    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("time_slot_templates.id", ondelete="CASCADE"), nullable=False)
    slot_order = Column(Integer, nullable=False)
    label = Column(String(60), nullable=False)  # e.g. "Slot 1", "Break", "Lab 1"
    start_time = Column(String(10), nullable=False)  # HH:MM 24h
    end_time = Column(String(10), nullable=False)    # HH:MM 24h
    slot_type = Column(String(20), nullable=False)   # lecture, lab, break, lunch
    duration_minutes = Column(Integer, nullable=False)

    template = relationship("TimeSlotTemplate", back_populates="slots")


class Program(Base):
    __tablename__ = "programs"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "department_id", "abbreviation", "semester", "section", name="uq_program_sem_sec"),
    )

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id"), nullable=False)
    name = Column(String(150), nullable=False)
    abbreviation = Column(String(30), nullable=False)  # MCA, BCA, MSc CS, BSc CS
    degree_level = Column(String(40), nullable=False)  # Bachelors, Masters, Other
    semester = Column(Integer, nullable=False)
    section = Column(String(20), default="A")
    student_strength = Column(Integer, default=60)
    max_theory_block_size = Column(Integer, default=60)
    teaching_days = Column(Integer, default=6)
    time_slot_template_id = Column(Integer, ForeignKey("time_slot_templates.id"), nullable=True)
    is_active = Column(Boolean, default=True)

    department = relationship("Department")
    academic_year = relationship("AcademicYear")
    time_slot_template = relationship("TimeSlotTemplate")


class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True, index=True)
    venue_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    building = Column(String(80), nullable=False)
    block = Column(String(40), default="Main")
    floor = Column(String(40), nullable=False)  # Ground Floor, First Floor, Second Floor, Third Floor
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)  # null = shared
    venue_type = Column(String(40), nullable=False)  # Classroom, Computer Laboratory, Specialized Laboratory
    seating_capacity = Column(Integer, nullable=False, default=60)
    computer_capacity = Column(Integer, nullable=False, default=0)
    available_days = Column(JSON, default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    available_start_time = Column(String(10), default="07:00")
    available_end_time = Column(String(10), default="18:00")
    facilities = Column(Text, nullable=True)
    sharing_permitted = Column(Boolean, default=False)
    status = Column(String(30), default="Available")  # Available, Maintenance, Unavailable
    is_active = Column(Boolean, default=True)

    department = relationship("Department")
    blocks = relationship("VenueBlock", back_populates="venue", cascade="all, delete-orphan")


class VenueBlock(Base):
    __tablename__ = "venue_blocks"

    id = Column(Integer, primary_key=True, index=True)
    venue_id = Column(Integer, ForeignKey("venues.id", ondelete="CASCADE"), nullable=False)
    day_of_week = Column(String(20), nullable=False)
    start_time = Column(String(10), nullable=False)
    end_time = Column(String(10), nullable=False)
    reason = Column(String(255), nullable=True)
    status = Column(String(30), default="Maintenance")

    venue = relationship("Venue", back_populates="blocks")


class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    faculty_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), nullable=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    designation = Column(String(80), default="Assistant Professor")
    employment_type = Column(String(30), nullable=False, default="Full-Time")  # Full-Time, Part-Time
    shift_id = Column(Integer, ForeignKey("faculty_shifts.id"), nullable=True)
    working_days = Column(JSON, default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    available_slots = Column(JSON, default=list)    # optional specific available slot labels/times
    preferred_slots = Column(JSON, default=list)
    unavailable_slots = Column(JSON, default=list)  # list of {"day": "Monday", "start": "07:30", "end": "09:15"}
    max_weekly_hours = Column(Float, default=18.0)
    min_weekly_hours = Column(Float, default=6.0)
    is_active = Column(Boolean, default=True)

    department = relationship("Department")
    shift = relationship("FacultyShift")


class TeachingSchemeUpload(Base):
    __tablename__ = "teaching_scheme_uploads"

    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    program_abbreviation = Column(String(40), nullable=False)
    university_name = Column(String(200), nullable=True)
    college_name = Column(String(200), nullable=True)
    department_label = Column(String(200), nullable=True)
    program_label = Column(String(200), nullable=True)
    effective_from = Column(String(80), nullable=True)
    worksheet_name = Column(String(120), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    uploaded_by = Column(String(80), nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    summary_json = Column(JSON, default=dict)


class TeachingSchemeEntry(Base):
    __tablename__ = "teaching_scheme_entries"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "program_id", "subject_code", name="uq_scheme_prog_subj"),
    )

    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    sr_no = Column(String(20), nullable=True)
    subject_code = Column(String(40), nullable=False, index=True)
    subject_name = Column(String(180), nullable=False)
    short_name = Column(String(60), nullable=True)
    category = Column(String(120), nullable=True)
    subject_type = Column(String(30), nullable=False)  # Theory, Practical, Tutorial, Project, Theory+Practical
    weekly_theory_lectures = Column(Integer, default=0)   # L.
    weekly_tutorials = Column(Integer, default=0)         # T.
    weekly_practical_hours = Column(Integer, default=0)   # P.
    contact_hours = Column(Float, default=0.0)
    credits = Column(Float, default=0.0)
    cie_theory = Column(Float, default=0.0)
    cie_practical = Column(Float, default=0.0)
    ese_theory = Column(Float, default=0.0)
    ese_practical = Column(Float, default=0.0)
    total_marks = Column(Float, default=0.0)
    is_elective_group = Column(Boolean, default=False)
    upload_id = Column(Integer, ForeignKey("teaching_scheme_uploads.id", ondelete="SET NULL"), nullable=True)
    formula_warnings = Column(JSON, default=list)
    created_by = Column(String(80), nullable=True)
    updated_by = Column(String(80), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    practical_batch_required = Column(Boolean, default=False)
    lecture_duration_mins = Column(Integer, default=50)
    practical_duration_mins = Column(Integer, default=100)
    practical_slots_per_session = Column(Integer, default=2)  # how many consecutive slots 1 practical session takes
    student_strength = Column(Integer, default=60)
    venue_type_required = Column(String(30), default="Classroom")  # Classroom, Laboratory, Either
    required_capacity = Column(Integer, default=60)
    theory_for_full_section = Column(Boolean, default=True)
    allow_combined_batches = Column(Boolean, default=False)
    allow_parallel_batches = Column(Boolean, default=True)
    allow_multi_faculty_batches = Column(Boolean, default=True)
    allow_practical_in_classroom = Column(Boolean, default=False)
    practical_workload_unit = Column(Float, default=1.0)  # workload multiplier per hour or per session

    academic_year = relationship("AcademicYear")
    department = relationship("Department")
    program = relationship("Program")
    upload = relationship("TeachingSchemeUpload")
    allocations = relationship("FacultySubjectAllocation", back_populates="scheme_entry", cascade="all, delete-orphan")
    batches = relationship("StudentBatch", back_populates="scheme_entry", cascade="all, delete-orphan")


class FacultySubjectAllocation(Base):
    __tablename__ = "faculty_subject_allocations"
    __table_args__ = (
        UniqueConstraint("faculty_id", "teaching_scheme_entry_id", "subject_type", name="uq_fac_subj_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False)
    teaching_scheme_entry_id = Column(Integer, ForeignKey("teaching_scheme_entries.id", ondelete="CASCADE"), nullable=False)
    subject_type = Column(String(30), default="Both")  # Theory, Practical, Both
    assigned_weekly_lectures = Column(Integer, nullable=True)
    is_primary = Column(Boolean, default=True)

    faculty = relationship("Faculty")
    scheme_entry = relationship("TeachingSchemeEntry", back_populates="allocations")


class StudentBatch(Base):
    __tablename__ = "student_batches"

    id = Column(Integer, primary_key=True, index=True)
    program_id = Column(Integer, ForeignKey("programs.id", ondelete="CASCADE"), nullable=False)
    teaching_scheme_entry_id = Column(Integer, ForeignKey("teaching_scheme_entries.id", ondelete="CASCADE"), nullable=True)
    group_kind = Column(String(30), default="practical_batch")  # practical_batch or theory_block
    batch_name = Column(String(40), nullable=False)  # Batch A, Batch B or Block 1, Block 2
    student_count = Column(Integer, nullable=False)
    max_batch_size = Column(Integer, nullable=False, default=30)
    assigned_faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="SET NULL"), nullable=True)
    is_manual_override = Column(Boolean, default=False)

    program = relationship("Program")
    scheme_entry = relationship("TeachingSchemeEntry", back_populates="batches")
    assigned_faculty = relationship("Faculty", foreign_keys=[assigned_faculty_id])


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(JSON, nullable=False)
    description = Column(String(255), nullable=True)


class TimetableVersion(Base):
    __tablename__ = "timetable_versions"

    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=True)
    version_number = Column(Integer, nullable=False, default=1)
    name = Column(String(150), nullable=False)
    status = Column(String(30), nullable=False, default="Draft")  # Draft, Generated, Under Review, Approved, Published, Archived
    optimization_mode = Column(String(50), default="workload_balance")  # workload_balance, venue_utilization, student_distribution
    parent_version_id = Column(Integer, ForeignKey("timetable_versions.id"), nullable=True)
    notes = Column(Text, nullable=True)
    quality_score = Column(Float, default=0.0)
    solver_stats = Column(JSON, default=dict)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)
    is_locked = Column(Boolean, default=False)

    academic_year = relationship("AcademicYear")
    department = relationship("Department")
    program = relationship("Program")
    slots = relationship("TimetableSlot", back_populates="version", cascade="all, delete-orphan")


class TimetableSlot(Base):
    __tablename__ = "timetable_slots"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("timetable_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False, index=True)
    teaching_scheme_entry_id = Column(Integer, ForeignKey("teaching_scheme_entries.id"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculty.id"), nullable=False, index=True)
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("student_batches.id"), nullable=True)
    day_of_week = Column(String(20), nullable=False, index=True)
    time_slot_id = Column(Integer, ForeignKey("time_slots.id"), nullable=False)
    start_time = Column(String(10), nullable=False)
    end_time = Column(String(10), nullable=False)
    session_type = Column(String(30), nullable=False)  # Theory, Practical, Tutorial, Project
    duration_slots = Column(Integer, default=1)
    is_locked = Column(Boolean, default=False)
    notes = Column(String(255), nullable=True)

    version = relationship("TimetableVersion", back_populates="slots")
    program = relationship("Program")
    scheme_entry = relationship("TeachingSchemeEntry")
    faculty = relationship("Faculty")
    venue = relationship("Venue")
    batch = relationship("StudentBatch")
    time_slot = relationship("TimeSlot")


class TimetableTemplate(Base):
    __tablename__ = "timetable_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    file_path = Column(String(500), nullable=False)
    original_filename = Column(String(255), nullable=False)
    sheet_name = Column(String(100), nullable=False)
    mapping_config = Column(JSON, default=dict)
    preview_grid = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class GoogleSheetConnection(Base):
    __tablename__ = "google_sheet_connections"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    spreadsheet_id = Column(String(255), nullable=False)
    spreadsheet_title = Column(String(255), nullable=True)
    worksheet_name = Column(String(150), nullable=False)
    module_type = Column(String(60), nullable=False)
    column_mapping = Column(JSON, default=dict)
    credentials_json = Column(JSON, nullable=True)
    last_synced_at = Column(DateTime, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    username = Column(String(80), nullable=True)
    action = Column(String(80), nullable=False)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(String(80), nullable=True)
    details = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=datetime.utcnow)
