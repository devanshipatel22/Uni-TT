import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Building2,
  CalendarClock,
  CheckCircle2,
  GraduationCap,
  Layers,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../api";

interface Props {
  academicYearId: number;
  departmentId: number | null;
  onNavigate: (tab: string) => void;
}

export default function DashboardPage({ academicYearId, departmentId, onNavigate }: Props) {
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!academicYearId) return;
    setLoading(true);
    api
      .get("/reports/dashboard", {
        params: { academic_year_id: academicYearId, department_id: departmentId || undefined },
      })
      .then((res) => setSummary(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [academicYearId, departmentId]);

  if (loading || !summary) {
    return <div className="p-8 text-slate-500">Loading university timetable analytics...</div>;
  }

  const cards = [
    { label: "Total Faculty", value: summary.total_faculty, sub: `${summary.full_time_faculty} Full-Time · ${summary.part_time_faculty} Part-Time`, icon: Users, color: "text-blue-700 bg-blue-50" },
    { label: "Academic Programs", value: summary.total_programs, sub: `${summary.total_subjects} Subjects configured`, icon: GraduationCap, color: "text-indigo-700 bg-indigo-50" },
    { label: "Weekly Periods", value: summary.total_weekly_periods, sub: `${summary.total_scheduled_sessions} Sessions scheduled`, icon: CalendarClock, color: "text-emerald-700 bg-emerald-50" },
    { label: "Venues & Labs", value: summary.total_classrooms + summary.total_laboratories, sub: `${summary.total_classrooms} Classrooms · ${summary.total_laboratories} Labs`, icon: Building2, color: "text-amber-700 bg-amber-50" },
    { label: "Venue Utilization", value: `${summary.venue_utilization_percentage}%`, sub: `Avg Faculty Load: ${summary.average_faculty_workload}h`, icon: Layers, color: "text-purple-700 bg-purple-50" },
    {
      label: "Scheduling Conflicts",
      value: summary.scheduling_conflicts_count,
      sub: summary.active_version ? `${summary.active_version.name} (${summary.active_version.status})` : "No timetable generated yet",
      icon: summary.scheduling_conflicts_count === 0 ? CheckCircle2 : AlertTriangle,
      color: summary.scheduling_conflicts_count === 0 ? "text-emerald-700 bg-emerald-50" : "text-red-700 bg-red-50",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Academic Scheduling Overview</h1>
          <p className="text-sm text-slate-500">
            Centralized resource summary across Computer Applications & Computer Science
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => onNavigate("import_export")}
            className="px-4 py-2 bg-white border border-slate-300 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Import Excel / Sheets
          </button>
          <button
            onClick={() => onNavigate("generator")}
            className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold hover:bg-blue-800"
          >
            Generate Timetable
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex items-start justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{c.label}</p>
                <p className="text-3xl font-bold text-slate-900 mt-1">{c.value}</p>
                <p className="text-xs text-slate-500 mt-1">{c.sub}</p>
              </div>
              <div className={`p-3 rounded-xl ${c.color}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-bold text-slate-900">Faculty Workload Distribution (Target vs Actual Hours)</h3>
              <p className="text-xs text-slate-500">Full-Time = 1.0 unit · Part-Time = 0.5 unit</p>
            </div>
            <button onClick={() => onNavigate("faculty")} className="text-xs font-semibold text-blue-700 hover:underline">
              View Full Workload Report →
            </button>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.workload_chart_data || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="faculty_name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="target_workload" name="Target Hours" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual_workload" name="Actual Scheduled Hours" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="text-base font-bold text-slate-900 mb-3">Quick Workflow</h3>
            <div className="space-y-2.5 text-sm">
              {[
                { step: "1. Upload Teaching Schemes & Master Data", tab: "import_export" },
                { step: "2. Verify Faculty Shifts & Subject Allocations", tab: "allocations" },
                { step: "3. Bifurcate Student Blocks & Lab Batches", tab: "batches" },
                { step: "4. Run Pre-Validation & CP-SAT Generator", tab: "generator" },
                { step: "5. Manual Drag-Drop Editor & Conflict Check", tab: "editor" },
                { step: "6. Export in Prescribed University Format", tab: "program_tt" },
              ].map((item) => (
                <button
                  key={item.tab}
                  onClick={() => onNavigate(item.tab)}
                  className="w-full text-left px-3 py-2 rounded-lg border border-slate-200 hover:border-blue-400 hover:bg-blue-50/50 transition flex items-center justify-between"
                >
                  <span className="font-medium text-slate-700">{item.step}</span>
                  <BookOpen className="w-4 h-4 text-blue-600" />
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
