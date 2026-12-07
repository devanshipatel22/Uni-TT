export interface UserInfo {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: "super_admin" | "department_admin" | "timetable_coordinator" | "faculty";
  department_id: number | null;
  department_name: string | null;
  faculty_id: number | null;
}

export interface AcademicYear {
  id: number;
  label: string;
  start_date?: string;
  end_date?: string;
  is_active: boolean;
}

export interface Department {
  id: number;
  code: string;
  name: string;
  description?: string;
  is_active: boolean;
}

export interface Program {
  id: number;
  department_id: number;
  department_name: string;
  academic_year_id: number;
  academic_year_label: string;
  name: string;
  abbreviation: string;
  degree_level: string;
  semester: number;
  section: string;
  student_strength: number;
  max_theory_block_size?: number;
  teaching_days: number;
  time_slot_template_id: number | null;
  academic_window: string;
  is_active: boolean;
}

export interface TimetableSlotItem {
  id: number;
  version_id: number;
  program_id: number;
  program_label: string;
  department_id: number;
  department_code: string;
  teaching_scheme_entry_id: number;
  subject_code: string;
  subject_name: string;
  faculty_id: number;
  faculty_name: string;
  faculty_code: string;
  venue_id: number;
  venue_code: string;
  venue_name: string;
  building: string;
  floor: string;
  batch_id: number | null;
  batch_name: string | null;
  day_of_week: string;
  time_slot_id: number;
  start_time: string;
  end_time: string;
  session_type: string;
  duration_slots: number;
  is_locked: boolean;
  notes?: string;
}

export interface TimetableVersion {
  id: number;
  academic_year_id: number;
  department_id: number | null;
  version_number: number;
  name: string;
  status: string;
  optimization_mode: string;
  parent_version_id: number | null;
  quality_score: number;
  solver_stats: Record<string, any>;
  slot_count: number;
  is_locked: boolean;
  created_at: string;
  approved_at: string | null;
  notes?: string;
}
