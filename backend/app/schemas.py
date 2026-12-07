from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class UserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    password: str
    role: str
    department_id: Optional[int] = None
    faculty_id: Optional[int] = None


class AcademicYearIn(BaseModel):
    label: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_active: bool = True


class DepartmentIn(BaseModel):
    code: str
    name: str
    head_name: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True


class FacultyShiftIn(BaseModel):
    name: str
    start_time: str
    end_time: str
    working_days: List[str] = Field(
        default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    )
    description: Optional[str] = None
    is_active: bool = True


class TimeSlotItem(BaseModel):
    slot_order: int
    label: str
    start_time: str
    end_time: str
    slot_type: str  # lecture, lab, break, lunch
    duration_minutes: int


class TimeSlotTemplateIn(BaseModel):
    name: str
    degree_level: str
    academic_window: str
    start_time: str
    end_time: str
    days_per_week: int = 6
    working_days: List[str] = Field(
        default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    )
    consecutive_lectures_allowed: bool = True
    practical_multi_slot_allowed: bool = True
    is_default: bool = False
    slots: List[TimeSlotItem] = []


class ProgramIn(BaseModel):
    department_id: int
    academic_year_id: int
    name: str
    abbreviation: str
    degree_level: str
    semester: int
    section: str = "A"
    student_strength: int = 60
    max_theory_block_size: int = 60
    teaching_days: int = 6
    time_slot_template_id: Optional[int] = None
    is_active: bool = True


class VenueBlockIn(BaseModel):
    day_of_week: str
    start_time: str
    end_time: str
    reason: Optional[str] = None
    status: str = "Maintenance"


class VenueIn(BaseModel):
    venue_code: str
    name: str
    building: str
    block: str = "Main"
    floor: str
    department_id: Optional[int] = None
    venue_type: str
    seating_capacity: int = 60
    computer_capacity: int = 0
    available_days: List[str] = Field(
        default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    )
    available_start_time: str = "07:00"
    available_end_time: str = "18:00"
    facilities: Optional[str] = None
    sharing_permitted: bool = False
    status: str = "Available"
    is_active: bool = True


class FacultyIn(BaseModel):
    faculty_code: str
    name: str
    email: Optional[str] = None
    department_id: int
    designation: str = "Assistant Professor"
    employment_type: str = "Full-Time"
    shift_id: Optional[int] = None
    working_days: List[str] = Field(
        default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    )
    available_slots: List[str] = []
    preferred_slots: List[str] = []
    unavailable_slots: List[Dict[str, str]] = []
    max_weekly_hours: float = 18.0
    min_weekly_hours: float = 6.0
    is_active: bool = True


class TeachingSchemeEntryIn(BaseModel):
    academic_year_id: int
    department_id: int
    program_id: int
    sr_no: Optional[str] = None
    subject_code: str
    subject_name: str
    short_name: Optional[str] = None
    category: Optional[str] = None
    subject_type: str
    weekly_theory_lectures: int = 0
    weekly_tutorials: int = 0
    weekly_practical_hours: int = 0
    contact_hours: float = 0.0
    credits: float = 0.0
    cie_theory: float = 0.0
    cie_practical: float = 0.0
    ese_theory: float = 0.0
    ese_practical: float = 0.0
    total_marks: float = 0.0
    is_elective_group: bool = False
    practical_batch_required: bool = False
    lecture_duration_mins: int = 50
    practical_duration_mins: int = 100
    practical_slots_per_session: int = 2
    student_strength: int = 60
    venue_type_required: str = "Classroom"
    required_capacity: int = 60
    theory_for_full_section: bool = True
    allow_combined_batches: bool = False
    allow_parallel_batches: bool = True
    allow_multi_faculty_batches: bool = True
    allow_practical_in_classroom: bool = False
    practical_workload_unit: float = 1.0


class FacultyAllocationIn(BaseModel):
    academic_year_id: int
    faculty_id: int
    teaching_scheme_entry_id: int
    subject_type: str = "Both"
    assigned_weekly_lectures: Optional[int] = None
    is_primary: bool = True


class BatchGenerationIn(BaseModel):
    program_id: int
    teaching_scheme_entry_id: Optional[int] = None
    total_students: int
    max_batch_size: int = 30
    force_bifurcation: bool = False
    group_kind: str = "practical_batch"  # practical_batch or theory_block
    auto_assign_faculty: bool = True


class ProgramBlockBifurcationIn(BaseModel):
    program_id: int
    max_block_size: int = 60
    auto_assign_faculty: bool = True


class BlockFacultyAssignIn(BaseModel):
    assigned_faculty_id: Optional[int] = None


class BatchUpdateIn(BaseModel):
    batches: List[Dict[str, Any]]  # [{"batch_name": "Batch A", "student_count": 30, "max_batch_size": 30, "assigned_faculty_id": 1}]
    group_kind: str = "practical_batch"


class GenerateRequest(BaseModel):
    academic_year_id: int
    department_id: Optional[int] = None
    program_ids: Optional[List[int]] = None
    optimization_mode: str = "workload_balance"  # workload_balance, venue_utilization, student_distribution
    generate_alternatives: bool = False
    name: Optional[str] = None
    base_version_id: Optional[int] = None  # If provided, preserves locked slots from base version


class SlotMoveOrEditIn(BaseModel):
    day_of_week: Optional[str] = None
    time_slot_id: Optional[int] = None
    faculty_id: Optional[int] = None
    venue_id: Optional[int] = None
    batch_id: Optional[int] = None
    teaching_scheme_entry_id: Optional[int] = None
    is_locked: Optional[bool] = None
    notes: Optional[str] = None
    force: bool = False


class VersionStatusIn(BaseModel):
    status: str  # Draft, Generated, Under Review, Approved, Published, Archived
    notes: Optional[str] = None
    confirm_overwrite: bool = False


class ColumnMappingCommitIn(BaseModel):
    upload_id: str
    module_type: str
    sheet_name: str
    column_mapping: Dict[str, str]
    import_mode: str = "upsert"  # add_new, update_existing, upsert
    academic_year_id: Optional[int] = None
    department_id: Optional[int] = None
    program_id: Optional[int] = None


class ReferenceSchemeCommitIn(BaseModel):
    upload_token: str
    academic_year_id: int
    department_id: int
    program_abbreviation: str
    program_name: Optional[str] = None
    degree_level: str = "Bachelors"
    worksheet_name: str
    replace_existing: bool = False
    include_tutorials_in_theory: bool = False
    practical_slots_per_session: int = 2
    default_student_strength: int = 60
    subjects: Optional[List[Dict[str, Any]]] = None  # Allows user-verified edits from preview!


class TemplateMappingIn(BaseModel):
    sheet_name: str
    program_cell: Optional[str] = None
    semester_cell: Optional[str] = None
    section_cell: Optional[str] = None
    academic_year_cell: Optional[str] = None
    day_columns: Dict[str, str] = {}   # {"Monday": "B", "Tuesday": "C", ...}
    time_rows: Dict[str, int] = {}     # {"07:30-08:20": 6, ...}
    cell_format_pattern: str = "{subject_code} - {subject_name}\n{faculty}\n{venue} {batch}"
    orientation: str = "days_as_columns"  # days_as_columns or days_as_rows
