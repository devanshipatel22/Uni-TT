import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import api, { downloadFile } from "../api";
import { TimetableSlotItem, TimetableVersion, UserInfo } from "../types";

export default function TimetableViewsPage({
  academicYearId,
  activeVersionId,
  setActiveVersionId,
  user,
  initialMode = "program",
}: {
  academicYearId: number;
  activeVersionId: number | null;
  setActiveVersionId: (id: number) => void;
  user: UserInfo;
  initialMode?: "program" | "faculty" | "university";
}) {
  const [versions, setVersions] = useState<TimetableVersion[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [faculties, setFaculties] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [viewMode, setViewMode] = useState<string>(user.role === "faculty" ? "faculty" : initialMode);
  const [filterProgramId, setFilterProgramId] = useState<string>("");
  const [filterFacultyId, setFilterFacultyId] = useState<string>("");
  const [filterSubject, setFilterSubject] = useState<string>("");
  const [selectedTemplateId, setSelectedTemplateId] = useState<number>(0);
  const [slots, setSlots] = useState<TimetableSlotItem[]>([]);

  useEffect(() => {
    setViewMode(user.role === "faculty" ? "faculty" : initialMode);
  }, [initialMode, user.role]);

  useEffect(() => {
    if (!academicYearId) return;
    Promise.all([
      api.get("/timetables/versions", { params: { academic_year_id: academicYearId } }),
      api.get("/master/programs", { params: { academic_year_id: academicYearId } }),
      api.get("/faculty"),
      api.get("/import-export/templates"),
    ]).then(([v, p, f, t]) => {
      setVersions(v.data);
      setPrograms(p.data);
      setFaculties(f.data);
      setTemplates(t.data);
      if (v.data.length > 0 && !activeVersionId) setActiveVersionId(v.data[0].id);
      if (p.data.length > 0 && !filterProgramId) setFilterProgramId(String(p.data[0].id));
      if (t.data.length > 0) setSelectedTemplateId(t.data[0].id);
    });
  }, [academicYearId]);

  useEffect(() => {
    if (!activeVersionId) return;
    const params: any = {};
    if (viewMode === "program" && filterProgramId) params.program_id = Number(filterProgramId);
    if (viewMode === "faculty" && filterFacultyId && user.role !== "faculty") params.faculty_id = Number(filterFacultyId);
    if (filterSubject.trim()) params.subject_code = filterSubject.trim();
    api.get(`/timetables/versions/${activeVersionId}/slots`, { params }).then((r) => setSlots(r.data.slots));
  }, [activeVersionId, viewMode, filterProgramId, filterFacultyId, filterSubject, user.role]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {viewMode === "faculty" ? "Faculty-Wise Weekly Timetable" : viewMode === "university" ? "University-Wide & Subject Timetable" : "Program & Batch-Wise Timetable"}
          </h1>
          <p className="text-sm text-slate-500">Filter by program, faculty, or subject and export in University Excel Template, Standard Excel, CSV, or PDF.</p>
        </div>
        {activeVersionId && (
          <div className="flex flex-wrap gap-2">
            {selectedTemplateId > 0 && filterProgramId && (
              <button
                onClick={() => downloadFile(`/import-export/export/template-excel/${activeVersionId}?template_id=${selectedTemplateId}&program_id=${filterProgramId}`, `university_timetable_v${activeVersionId}.xlsx`)}
                className="px-3 py-2 bg-emerald-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5"
              >
                <FileSpreadsheet className="w-4 h-4" /> Export Prescribed Template (.xlsx)
              </button>
            )}
            <button
              onClick={() => downloadFile(`/import-export/export/standard-excel/${activeVersionId}`, `timetable_v${activeVersionId}.xlsx`)}
              className="px-3 py-2 bg-blue-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5"
            >
              <Download className="w-4 h-4" /> Excel
            </button>
            <button
              onClick={() => downloadFile(`/import-export/export/csv/${activeVersionId}`, `timetable_v${activeVersionId}.csv`)}
              className="px-3 py-2 bg-white border border-slate-300 text-slate-700 rounded-lg text-xs font-semibold"
            >
              CSV
            </button>
            <button
              onClick={() => downloadFile(`/import-export/export/pdf/${activeVersionId}`, `timetable_v${activeVersionId}.pdf`)}
              className="px-3 py-2 bg-white border border-slate-300 text-slate-700 rounded-lg text-xs font-semibold"
            >
              PDF
            </button>
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-3 items-center">
        <select value={activeVersionId || ""} onChange={(e) => setActiveVersionId(Number(e.target.value))} className="border rounded-lg px-3 py-2 text-sm font-semibold">
          {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number}: {v.name} ({v.status})</option>)}
        </select>

        {user.role !== "faculty" && (
          <>
            <select value={viewMode} onChange={(e) => setViewMode(e.target.value)} className="border rounded-lg px-3 py-2 text-sm">
              <option value="program">Program-Wise / Batch-Wise</option>
              <option value="faculty">Faculty-Wise</option>
              <option value="university">University-Wide / Subject-Wise</option>
            </select>
            {viewMode === "program" && (
              <select value={filterProgramId} onChange={(e) => setFilterProgramId(e.target.value)} className="border rounded-lg px-3 py-2 text-sm">
                <option value="">All Programs</option>
                {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester} {p.section}</option>)}
              </select>
            )}
            {viewMode === "faculty" && (
              <select value={filterFacultyId} onChange={(e) => setFilterFacultyId(e.target.value)} className="border rounded-lg px-3 py-2 text-sm">
                <option value="">All Faculty</option>
                {faculties.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.department_name})</option>)}
              </select>
            )}
            <input value={filterSubject} onChange={(e) => setFilterSubject(e.target.value)} placeholder="Filter Subject Code..." className="border rounded-lg px-3 py-2 text-sm w-44" />
          </>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto shadow-sm">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="p-3">Day</th><th className="p-3">Time</th><th className="p-3">Dept / Program</th>
              <th className="p-3">Subject</th><th className="p-3">Type</th><th className="p-3">Batch</th>
              <th className="p-3">Faculty</th><th className="p-3">Venue & Floor</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {slots.length === 0 ? (
              <tr><td colSpan={8} className="p-6 text-center text-slate-400">No timetable sessions found. Generate a timetable first.</td></tr>
            ) : (
              slots.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50">
                  <td className="p-3 font-semibold">{s.day_of_week}</td>
                  <td className="p-3 font-mono text-xs">{s.start_time} - {s.end_time}</td>
                  <td className="p-3"><span className="px-2 py-0.5 bg-slate-100 rounded text-xs font-bold mr-1">{s.department_code}</span>{s.program_label}</td>
                  <td className="p-3 font-semibold">{s.subject_code} - {s.subject_name}</td>
                  <td className="p-3"><span className={`px-2 py-0.5 rounded text-xs font-semibold ${s.session_type === "Practical" ? "bg-indigo-100 text-indigo-800" : "bg-blue-100 text-blue-800"}`}>{s.session_type}</span></td>
                  <td className="p-3">{s.batch_name || "Full Section"}</td>
                  <td className="p-3">{s.faculty_name}</td>
                  <td className="p-3 text-xs">{s.venue_code} ({s.building}, {s.floor})</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
