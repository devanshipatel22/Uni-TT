import React, { useEffect, useState } from "react";
import { CheckCircle2, Copy, Download, FileBarChart2, Lock } from "lucide-react";
import api, { downloadFile } from "../api";
import { TimetableVersion, UserInfo } from "../types";

const REPORT_TYPES = [
  { id: "faculty_workload", label: "1. Faculty Workload Distribution Report" },
  { id: "ft_vs_pt_workload", label: "2. Full-Time vs Part-Time Faculty Workload Report" },
  { id: "faculty_subject_allocation", label: "3. Faculty Subject Allocation Report" },
  { id: "scheme_coverage", label: "4. Program-Wise Teaching Scheme Coverage Report" },
  { id: "subject_weekly_lectures", label: "5. Subject-Wise Weekly Lecture Report" },
  { id: "student_batch_distribution", label: "6. Student Batch Distribution Report" },
  { id: "floor_venue_occupancy", label: "7. Floor-Wise Venue Occupancy Report" },
  { id: "classroom_utilization", label: "8. Classroom Utilization Report" },
  { id: "laboratory_utilization", label: "9. Laboratory Utilization Report" },
  { id: "faculty_conflicts", label: "10. Faculty Conflict Report" },
  { id: "venue_conflicts", label: "11. Venue Conflict Report" },
  { id: "batch_conflicts", label: "12. Student Batch Conflict Report" },
  { id: "unscheduled_lectures", label: "13. Unscheduled Lecture Report" },
  { id: "timetable_completion", label: "14. Timetable Completion Report" },
  { id: "department_timetable", label: "15. Department-Wise Timetable Report" },
];

export function ReportsPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [reportType, setReportType] = useState("faculty_workload");
  const [report, setReport] = useState<any>(null);

  useEffect(() => {
    if (!academicYearId) return;
    api.get(`/reports/view/${reportType}`, {
      params: { academic_year_id: academicYearId, department_id: departmentId || undefined },
    }).then((r) => setReport(r.data)).catch(() => setReport(null));
  }, [reportType, academicYearId, departmentId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports & Analytics</h1>
          <p className="text-sm text-slate-500">15 operational reports with real-time database metrics and Excel export.</p>
        </div>
        <button
          onClick={() => downloadFile(`/reports/export/${reportType}?academic_year_id=${academicYearId}${departmentId ? `&department_id=${departmentId}` : ""}`, `${reportType}.xlsx`)}
          className="px-4 py-2 bg-emerald-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5"
        >
          <Download className="w-4 h-4" /> Export Report (.xlsx)
        </button>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 flex items-center gap-3">
        <FileBarChart2 className="w-5 h-5 text-blue-700" />
        <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="border rounded-lg px-3 py-2 text-sm font-semibold flex-1 max-w-lg">
          {REPORT_TYPES.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
        </select>
      </div>

      {report && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto shadow-sm">
          <div className="p-4 border-b bg-slate-50 font-bold text-slate-800">{report.title} ({report.rows.length} records)</div>
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
              <tr>{report.columns.map((c: string) => <th key={c} className="p-3">{c.replace(/_/g, " ")}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {report.rows.length === 0 ? (
                <tr><td colSpan={report.columns.length} className="p-5 text-center text-slate-400">No records / 0 conflicts found.</td></tr>
              ) : (
                report.rows.map((row: any, idx: number) => (
                  <tr key={idx}>
                    {report.columns.map((c: string) => <td key={c} className="p-3">{String(row[c] ?? "")}</td>)}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function ApprovalsAndVersionsPage({
  academicYearId,
  user,
  onSelectVersion,
}: {
  academicYearId: number;
  user: UserInfo;
  onSelectVersion: (id: number) => void;
}) {
  const [versions, setVersions] = useState<TimetableVersion[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [compareA, setCompareA] = useState<number>(0);
  const [compareB, setCompareB] = useState<number>(0);
  const [comparison, setComparison] = useState<any>(null);
  const [err, setErr] = useState("");

  const load = () => {
    if (!academicYearId) return;
    api.get("/timetables/versions", { params: { academic_year_id: academicYearId } }).then((r) => {
      setVersions(r.data);
      if (r.data.length >= 2) {
        setCompareA(r.data[0].id);
        setCompareB(r.data[1].id);
      }
    });
    api.get("/reports/audit-logs").then((r) => setLogs(r.data)).catch(() => {});
  };
  useEffect(() => { load(); }, [academicYearId]);

  const changeStatus = async (id: number, status: string) => {
    setErr("");
    try {
      await api.put(`/timetables/versions/${id}/status`, { status, confirm_overwrite: true });
      load();
    } catch (e: any) {
      setErr(e.response?.data?.detail || "Status update failed");
    }
  };

  const runCompare = async () => {
    if (!compareA || !compareB) return;
    const res = await api.get("/timetables/versions/compare", { params: { version_a_id: compareA, version_b_id: compareB } });
    setComparison(res.data);
  };

  const canApprove = user.role === "super_admin" || user.role === "department_admin";

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Timetable Approvals, Versions & Audit Trail</h1>
      {err && <div className="p-3 bg-red-50 border border-red-200 text-red-800 rounded-lg text-sm">{err}</div>}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto shadow-sm">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr><th className="p-3">Ver</th><th className="p-3">Name</th><th className="p-3">Mode</th><th className="p-3">Score</th><th className="p-3">Slots</th><th className="p-3">Status</th><th className="p-3">Workflow Actions</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {versions.map((v) => (
              <tr key={v.id}>
                <td className="p-3 font-bold">v{v.version_number}</td>
                <td className="p-3 font-semibold">{v.name} {v.is_locked && <Lock className="w-3.5 h-3.5 inline text-amber-600 ml-1" />}</td>
                <td className="p-3 text-xs">{v.optimization_mode}</td>
                <td className="p-3">{v.quality_score}/100</td>
                <td className="p-3">{v.slot_count}</td>
                <td className="p-3">
                  <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                    v.status === "Approved" || v.status === "Published" ? "bg-emerald-100 text-emerald-800" :
                    v.status === "Under Review" ? "bg-amber-100 text-amber-800" : "bg-blue-100 text-blue-800"
                  }`}>{v.status}</span>
                </td>
                <td className="p-3 flex flex-wrap gap-1.5">
                  <button onClick={() => onSelectVersion(v.id)} className="px-2.5 py-1 border rounded text-xs font-semibold hover:bg-slate-50">Open</button>
                  <button onClick={() => api.post(`/timetables/versions/${v.id}/clone`).then(load)} className="px-2.5 py-1 border rounded text-xs font-semibold flex items-center gap-1"><Copy className="w-3 h-3" /> Clone</button>
                  {v.status !== "Under Review" && v.status !== "Approved" && (
                    <button onClick={() => changeStatus(v.id, "Under Review")} className="px-2.5 py-1 bg-amber-600 text-white rounded text-xs font-semibold">Submit Review</button>
                  )}
                  {canApprove && v.status !== "Approved" && v.status !== "Published" && (
                    <button onClick={() => changeStatus(v.id, "Approved")} className="px-2.5 py-1 bg-emerald-700 text-white rounded text-xs font-semibold flex items-center gap-1"><CheckCircle2 className="w-3 h-3" /> Approve</button>
                  )}
                  {canApprove && v.status === "Approved" && (
                    <button onClick={() => changeStatus(v.id, "Published")} className="px-2.5 py-1 bg-blue-700 text-white rounded text-xs font-semibold">Publish</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {versions.length >= 2 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Compare Timetable Versions</h2>
          <div className="flex flex-wrap gap-3 items-center">
            <select value={compareA} onChange={(e) => setCompareA(Number(e.target.value))} className="border rounded-lg px-3 py-1.5 text-sm">
              {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number}: {v.name}</option>)}
            </select>
            <span className="text-sm font-bold text-slate-400">vs</span>
            <select value={compareB} onChange={(e) => setCompareB(Number(e.target.value))} className="border rounded-lg px-3 py-1.5 text-sm">
              {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number}: {v.name}</option>)}
            </select>
            <button onClick={runCompare} className="px-4 py-1.5 bg-slate-800 text-white rounded-lg text-sm font-semibold">Compare</button>
          </div>
          {comparison && (
            <div className="grid md:grid-cols-2 gap-4 text-xs">
              {[comparison.version_a, comparison.version_b].map((v: any) => (
                <div key={v.id} className="p-4 bg-slate-50 rounded-lg border space-y-1">
                  <div className="font-bold text-sm">{v.name} ({v.status})</div>
                  <div>Quality Score: <strong>{v.quality_score}</strong> · Total Slots: <strong>{v.total_slots}</strong> · Venues Used: <strong>{v.venues_used}</strong></div>
                  <div className="pt-2 font-semibold">Faculty Hours:</div>
                  {Object.entries(v.faculty_hours || {}).map(([fn, hrs]: any) => <div key={fn}>• {fn}: {hrs}h</div>)}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <h2 className="text-base font-bold text-slate-900">Recent Audit Logs</h2>
        <div className="max-h-56 overflow-y-auto divide-y divide-slate-100 text-xs">
          {logs.map((l) => (
            <div key={l.id} className="py-2 flex justify-between">
              <span><strong>{l.username}</strong> · {l.action} · {l.entity_type} #{l.entity_id}</span>
              <span className="text-slate-400">{new Date(l.timestamp).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
