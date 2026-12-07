import React, { useEffect, useState } from "react";
import {
  BarChart3,
  BookOpen,
  Building2,
  Calendar,
  CheckSquare,
  Clock,
  Cpu,
  Edit,
  FileSpreadsheet,
  GraduationCap,
  Layers,
  LayoutDashboard,
  LogOut,
  MapPin,
  Settings,
  Shield,
  Users,
  UserCheck,
  CalendarDays,
} from "lucide-react";
import api from "./api";
import { AcademicYear, Department, UserInfo } from "./types";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import { AcademicYearsPage, DepartmentsPage, ProgramsPage, ShiftsAndTimingsPage } from "./pages/MasterDataPages";
import { FacultyAllocationsPage, FacultyManagementPage } from "./pages/FacultyAndWorkloadPage";
import { StudentBatchesPage, TeachingSchemesPage } from "./pages/SchemesAndBatchesPage";
import { FloorOccupancyPage, VenuesManagementPage } from "./pages/VenuesAndOccupancyPage";
import ImportExportPage from "./pages/ImportExportPage";
import { TimetableEditorPage, TimetableGeneratorPage } from "./pages/TimetableGeneratorAndEditorPage";
import TimetableViewsPage from "./pages/TimetableViewsPage";
import { ApprovalsAndVersionsPage, ReportsPage } from "./pages/ReportsAndApprovalsPage";

interface NavItem {
  id: string;
  label: string;
  icon: any;
  roles: string[];
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "academic_years", label: "Academic Years", icon: Calendar, roles: ["super_admin"] },
  { id: "departments", label: "Departments", icon: Building2, roles: ["super_admin", "department_admin"] },
  { id: "programs", label: "Programs & Semesters", icon: GraduationCap, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "schemes", label: "Teaching Schemes", icon: BookOpen, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "faculty", label: "Faculty & Workload", icon: Users, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "allocations", label: "Subject Allocations", icon: UserCheck, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "batches", label: "Blocks & Batches", icon: Layers, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "venues", label: "Venue Management", icon: MapPin, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "shifts", label: "Faculty Shifts", icon: Clock, roles: ["super_admin", "timetable_coordinator"] },
  { id: "timings", label: "Lecture & Lab Timings", icon: CalendarDays, roles: ["super_admin", "timetable_coordinator"] },
  { id: "import_export", label: "Excel / Google Sheets", icon: FileSpreadsheet, roles: ["super_admin", "timetable_coordinator"] },
  { id: "generator", label: "Timetable Generator", icon: Cpu, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "editor", label: "Timetable Editor", icon: Edit, roles: ["super_admin", "timetable_coordinator"] },
  { id: "faculty_tt", label: "Faculty Timetables", icon: Users, roles: ["super_admin", "department_admin", "timetable_coordinator", "faculty"] },
  { id: "program_tt", label: "Program Timetables", icon: GraduationCap, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "occupancy", label: "Venue Occupancy", icon: Building2, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "reports", label: "Reports & Analytics", icon: BarChart3, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "approvals", label: "Approvals & Versions", icon: CheckSquare, roles: ["super_admin", "department_admin", "timetable_coordinator"] },
  { id: "settings", label: "Settings", icon: Settings, roles: ["super_admin", "timetable_coordinator"] },
];

export default function App() {
  const [user, setUser] = useState<UserInfo | null>(() => {
    const raw = localStorage.getItem("tt_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [selectedAyId, setSelectedAyId] = useState<number>(0);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selectedDeptId, setSelectedDeptId] = useState<number | null>(null);
  const [activeVersionId, setActiveVersionId] = useState<number | null>(null);

  const loadBootstrap = async () => {
    try {
      const [ayRes, deptRes] = await Promise.all([
        api.get("/master/academic-years"),
        api.get("/master/departments"),
      ]);
      setAcademicYears(ayRes.data);
      const activeAy = ayRes.data.find((y: AcademicYear) => y.is_active) || ayRes.data[0];
      if (activeAy && !selectedAyId) setSelectedAyId(activeAy.id);
      setDepartments(deptRes.data);
    } catch {
      // Ignore if unauthenticated
    }
  };

  useEffect(() => {
    if (user) {
      if (user.role === "faculty") setActiveTab("faculty_tt");
      if (user.role === "department_admin" && user.department_id) {
        setSelectedDeptId(user.department_id);
      }
      loadBootstrap();
    }
  }, [user]);

  const handleLogin = (token: string, userInfo: UserInfo) => {
    localStorage.setItem("tt_token", token);
    localStorage.setItem("tt_user", JSON.stringify(userInfo));
    setUser(userInfo);
    setActiveTab(userInfo.role === "faculty" ? "faculty_tt" : "dashboard");
  };

  const handleLogout = () => {
    localStorage.removeItem("tt_token");
    localStorage.removeItem("tt_user");
    setUser(null);
  };

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 text-slate-200 flex flex-col shrink-0">
        <div className="p-4 border-b border-slate-800 flex items-center gap-2.5">
          <div className="p-2 bg-blue-600 rounded-lg text-white">
            <GraduationCap className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-sm text-white leading-tight">UniTimetable</div>
            <div className="text-[11px] text-slate-400">Automated Scheduling</div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-0.5">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition ${
                  active ? "bg-blue-700 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800 text-xs">
          <div className="flex items-center gap-2 mb-2">
            <Shield className="w-4 h-4 text-blue-400" />
            <div className="truncate">
              <div className="font-semibold text-white truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-400 capitalize">{user.role.replace("_", " ")}</div>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full py-1.5 px-2.5 bg-slate-800 hover:bg-red-900/60 text-slate-300 hover:text-white rounded-lg flex items-center justify-center gap-1.5 transition"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            University Academic Administration Portal
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-500">Academic Year:</span>
              <select
                value={selectedAyId}
                onChange={(e) => setSelectedAyId(Number(e.target.value))}
                className="border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-semibold bg-white"
              >
                {academicYears.map((y) => (
                  <option key={y.id} value={y.id}>{y.label} {y.is_active ? "(Active)" : ""}</option>
                ))}
              </select>
            </div>
            {user.role !== "faculty" && (
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-slate-500">Department:</span>
                <select
                  value={selectedDeptId ?? ""}
                  disabled={user.role === "department_admin" && Boolean(user.department_id)}
                  onChange={(e) => setSelectedDeptId(e.target.value ? Number(e.target.value) : null)}
                  className="border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-semibold bg-white"
                >
                  <option value="">All Departments (Centralized)</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          {activeTab === "dashboard" && <DashboardPage academicYearId={selectedAyId} departmentId={selectedDeptId} onNavigate={setActiveTab} />}
          {activeTab === "academic_years" && <AcademicYearsPage onRefresh={loadBootstrap} />}
          {activeTab === "departments" && <DepartmentsPage />}
          {activeTab === "programs" && <ProgramsPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "schemes" && <TeachingSchemesPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "faculty" && <FacultyManagementPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "allocations" && <FacultyAllocationsPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "batches" && <StudentBatchesPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "venues" && <VenuesManagementPage />}
          {activeTab === "shifts" && <ShiftsAndTimingsPage mode="shifts" />}
          {activeTab === "timings" && <ShiftsAndTimingsPage mode="timings" />}
          {activeTab === "settings" && <ShiftsAndTimingsPage mode="settings" />}
          {activeTab === "import_export" && <ImportExportPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "generator" && (
            <TimetableGeneratorPage
              academicYearId={selectedAyId}
              departmentId={selectedDeptId}
              onGenerated={(vid) => setActiveVersionId(vid)}
            />
          )}
          {activeTab === "editor" && (
            <TimetableEditorPage
              academicYearId={selectedAyId}
              activeVersionId={activeVersionId}
              setActiveVersionId={setActiveVersionId}
            />
          )}
          {activeTab === "faculty_tt" && (
            <TimetableViewsPage
              academicYearId={selectedAyId}
              activeVersionId={activeVersionId}
              setActiveVersionId={setActiveVersionId}
              user={user}
              initialMode="faculty"
            />
          )}
          {activeTab === "program_tt" && (
            <TimetableViewsPage
              academicYearId={selectedAyId}
              activeVersionId={activeVersionId}
              setActiveVersionId={setActiveVersionId}
              user={user}
              initialMode="program"
            />
          )}
          {activeTab === "occupancy" && <FloorOccupancyPage academicYearId={selectedAyId} />}
          {activeTab === "reports" && <ReportsPage academicYearId={selectedAyId} departmentId={selectedDeptId} />}
          {activeTab === "approvals" && (
            <ApprovalsAndVersionsPage
              academicYearId={selectedAyId}
              user={user}
              onSelectVersion={(vid) => {
                setActiveVersionId(vid);
                setActiveTab(user.role === "department_admin" ? "program_tt" : "editor");
              }}
            />
          )}
        </main>
      </div>
    </div>
  );
}
