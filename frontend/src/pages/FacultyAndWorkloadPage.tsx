import React, { useEffect, useState } from "react";
import { AlertCircle, Download, Edit3, Eye, Plus, Search, Trash2, X } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { downloadFile } from "../api";
import { ConfirmModal, EmptyState, PaginationBar, ToastBanner } from "../components/UiHelpers";

const ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export function FacultyManagementPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [faculty, setFaculty] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
  const [shifts, setShifts] = useState<any[]>([]);
  const [allocs, setAllocs] = useState<any[]>([]);
  const [workload, setWorkload] = useState<any>(null);

  const [search, setSearch] = useState("");
  const [empFilter, setEmpFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"faculty_code" | "name">("faculty_code");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [viewFac, setViewFac] = useState<any | null>(null);
  const [confirmDel, setConfirmDel] = useState<any | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [form, setForm] = useState({
    faculty_code: "",
    name: "",
    email: "",
    department_id: 1,
    designation: "Assistant Professor",
    employment_type: "Full-Time",
    shift_id: 1,
    working_days: ALL_DAYS,
    max_weekly_hours: 18,
    min_weekly_hours: 6,
    is_active: true,
  });

  const load = () => {
    api.get("/faculty", { params: { department_id: departmentId || undefined } }).then((r) => setFaculty(r.data));
    api.get("/master/departments").then((r) => {
      setDepts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, department_id: f.department_id || r.data[0].id }));
    });
    api.get("/master/shifts").then((r) => {
      setShifts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, shift_id: f.shift_id || r.data[0].id }));
    });
    if (academicYearId) {
      api.get("/faculty/allocations", { params: { academic_year_id: academicYearId } }).then((r) => setAllocs(r.data));
      api.get("/faculty/workload", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setWorkload(r.data));
    }
  };
  useEffect(() => { load(); }, [academicYearId, departmentId]);

  const openAdd = () => {
    setEditingId(null);
    setForm({
      faculty_code: "",
      name: "",
      email: "",
      department_id: depts[0]?.id || 1,
      designation: "Assistant Professor",
      employment_type: "Full-Time",
      shift_id: shifts[0]?.id || 1,
      working_days: ALL_DAYS,
      max_weekly_hours: 18,
      min_weekly_hours: 6,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (f: any) => {
    setEditingId(f.id);
    setForm({
      faculty_code: f.faculty_code,
      name: f.name,
      email: f.email || "",
      department_id: f.department_id,
      designation: f.designation || "Assistant Professor",
      employment_type: f.employment_type,
      shift_id: f.shift_id || shifts[0]?.id || 1,
      working_days: f.working_days || ALL_DAYS,
      max_weekly_hours: f.max_weekly_hours,
      min_weekly_hours: f.min_weekly_hours,
      is_active: f.is_active,
    });
    setModalOpen(true);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingId) {
        await api.put(`/faculty/${editingId}`, form);
        setToast({ type: "success", text: `Updated faculty '${form.name}'. All allocations and reports synchronized.` });
      } else {
        await api.post("/faculty", form);
        setToast({ type: "success", text: `Added faculty '${form.name}'.` });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to save faculty" });
    }
  };

  const handleDelete = async (soft: boolean) => {
    if (!confirmDel) return;
    try {
      const res = await api.delete(`/faculty/${confirmDel.id}`, { params: { soft_deactivate: soft } });
      setToast({
        type: "success",
        text: res.data.deactivated ? `Faculty '${confirmDel.name}' deactivated.` : `Faculty '${confirmDel.name}' deleted.`,
      });
      setConfirmDel(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
      setConfirmDel(null);
    }
  };

  const filtered = faculty
    .filter((f) => {
      if (empFilter && f.employment_type !== empFilter) return false;
      if (statusFilter === "active" && !f.is_active) return false;
      if (statusFilter === "inactive" && f.is_active) return false;
      return f.name.toLowerCase().includes(search.toLowerCase()) || f.faculty_code.toLowerCase().includes(search.toLowerCase());
    })
    .sort((a, b) => String(a[sortBy]).localeCompare(String(b[sortBy])));

  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Faculty Management & Workload Engine</h1>
          <p className="text-sm text-slate-500">Full-Time = 1.0 unit · Part-Time = 0.5 unit · Edits synchronize across allocations, timetables, and reports</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => downloadFile(`/import-export/export-master/faculty_master${departmentId ? `?department_id=${departmentId}` : ""}`, "faculty_master.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5 hover:bg-slate-50">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add New Faculty
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center shadow-sm">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search by Faculty Name or ID..." className="w-full pl-9 pr-3 py-1.5 border rounded-lg text-sm" />
        </div>
        <select value={empFilter} onChange={(e) => { setEmpFilter(e.target.value); setPage(1); }} className="border rounded-lg px-3 py-1.5 text-sm bg-white">
          <option value="">All Employment Types</option>
          <option value="Full-Time">Full-Time</option>
          <option value="Part-Time">Part-Time</option>
        </select>
        <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="border rounded-lg px-3 py-1.5 text-sm bg-white">
          <option value="all">All Status</option>
          <option value="active">Active Only</option>
          <option value="inactive">Inactive Only</option>
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value as any)} className="border rounded-lg px-3 py-1.5 text-sm bg-white">
          <option value="faculty_code">Sort by ID</option>
          <option value="name">Sort by Name</option>
        </select>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No faculty records match" subtitle="Add a new faculty member or import from Excel." />
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-3">ID</th><th className="p-3">Name</th><th className="p-3">Department</th>
                  <th className="p-3">Type</th><th className="p-3">Shift</th><th className="p-3">Min–Max Hrs</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paged.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50">
                    <td className="p-3 font-mono text-xs">{f.faculty_code}</td>
                    <td className="p-3 font-semibold">{f.name}</td>
                    <td className="p-3 text-slate-600">{f.department_name}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${f.employment_type === "Full-Time" ? "bg-blue-100 text-blue-800" : "bg-amber-100 text-amber-800"}`}>
                        {f.employment_type}
                      </span>
                    </td>
                    <td className="p-3 text-xs">{f.shift_name}</td>
                    <td className="p-3 text-xs">{f.min_weekly_hours}h – {f.max_weekly_hours}h</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${f.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>
                        {f.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="p-3 text-right space-x-1">
                      <button onClick={() => setViewFac(f)} className="p-1.5 text-slate-600 hover:bg-slate-100 rounded" title="View Details & Subjects"><Eye className="w-4 h-4 inline" /></button>
                      <button onClick={() => openEdit(f)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded" title="Edit"><Edit3 className="w-4 h-4 inline" /></button>
                      <button onClick={() => setConfirmDel(f)} className="p-1.5 text-red-600 hover:bg-red-50 rounded" title="Delete / Deactivate"><Trash2 className="w-4 h-4 inline" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <PaginationBar total={filtered.length} page={page} pageSize={pageSize} onPageChange={setPage} onPageSizeChange={setPageSize} />
          </>
        )}
      </div>

      {workload && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4 shadow-sm">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Faculty Workload Distribution Dashboard</h2>
            <p className="text-xs text-slate-500">
              Total Demand: {workload.total_demand_hours}h · Unit per 1.0 weight: {workload.unit_hours_per_weight}h (PT target = 50% of FT)
            </p>
          </div>
          {workload.unresolvable_imbalances?.length > 0 && (
            <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900 space-y-1">
              <div className="font-bold flex items-center gap-1.5"><AlertCircle className="w-4 h-4" /> Subject Allocation Imbalance Advisories</div>
              {workload.unresolvable_imbalances.map((im: any, idx: number) => (
                <div key={idx}>• <strong>{im.faculty_name}:</strong> {im.reason}</div>
              ))}
            </div>
          )}
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={workload.faculty_workloads}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="faculty_name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="target_workload" name="Target Workload (h)" fill="#64748b" />
                <Bar dataKey="actual_workload" name="Actual Scheduled (h)" fill="#2563eb" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b text-left uppercase text-slate-500">
                <tr>
                  <th className="p-2.5">Faculty</th><th className="p-2.5">Type</th><th className="p-2.5">Target</th>
                  <th className="p-2.5">Actual</th><th className="p-2.5">Theory</th><th className="p-2.5">Practical (h)</th>
                  <th className="p-2.5">Diff</th><th className="p-2.5">Util %</th><th className="p-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {workload.faculty_workloads.map((w: any) => (
                  <tr key={w.faculty_id}>
                    <td className="p-2.5 font-semibold">{w.faculty_name}</td>
                    <td className="p-2.5">{w.employment_type} ({w.relative_weight})</td>
                    <td className="p-2.5">{w.target_workload}h</td>
                    <td className="p-2.5 font-bold">{w.actual_workload}h</td>
                    <td className="p-2.5">{w.theory_lectures}</td>
                    <td className="p-2.5">{w.practical_hours}h</td>
                    <td className="p-2.5">{w.difference > 0 ? `+${w.difference}` : w.difference}h</td>
                    <td className="p-2.5">{w.utilization_percentage}%</td>
                    <td className="p-2.5">
                      <span className={`px-2 py-0.5 rounded-full font-semibold ${
                        w.status === "Balanced" ? "bg-emerald-100 text-emerald-800" :
                        w.status === "Overloaded" ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-800"
                      }`}>{w.status}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={submit} className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Faculty Member" : "Add Faculty Member"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Faculty ID *</label>
                <input value={form.faculty_code} onChange={(e) => setForm({ ...form, faculty_code: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name *</label>
                <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Email</label>
                <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Designation</label>
                <input value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Employment Type</label>
                <select value={form.employment_type} onChange={(e) => setForm({ ...form, employment_type: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="Full-Time">Full-Time (1.0)</option>
                  <option value="Part-Time">Part-Time (0.5)</option>
                </select>
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Assigned Shift</label>
                <select value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {shifts.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Min Weekly Hours</label>
                <input type="number" step="0.5" value={form.min_weekly_hours} onChange={(e) => setForm({ ...form, min_weekly_hours: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Max Weekly Hours</label>
                <input type="number" step="0.5" value={form.max_weekly_hours} onChange={(e) => setForm({ ...form, max_weekly_hours: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Working Days</label>
                <div className="flex flex-wrap gap-1.5">
                  {ALL_DAYS.map((d) => {
                    const active = form.working_days.includes(d);
                    return (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setForm({ ...form, working_days: active ? form.working_days.filter((x) => x !== d) : [...form.working_days, d] })}
                        className={`px-2 py-1 rounded text-xs font-semibold border ${active ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-600"}`}
                      >
                        {d.slice(0, 3)}
                      </button>
                    );
                  })}
                </div>
              </div>
              <label className="col-span-2 inline-flex items-center gap-2 text-xs font-semibold">
                <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} /> Active
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">{editingId ? "Update Faculty" : "Add Faculty"}</button>
            </div>
          </form>
        </div>
      )}

      {viewFac && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{viewFac.name} ({viewFac.faculty_code})</h3>
              <button onClick={() => setViewFac(null)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-lg">
              <div><strong>Department:</strong> {viewFac.department_name}</div>
              <div><strong>Designation:</strong> {viewFac.designation}</div>
              <div><strong>Employment:</strong> {viewFac.employment_type}</div>
              <div><strong>Shift:</strong> {viewFac.shift_name}</div>
              <div><strong>Workload Range:</strong> {viewFac.min_weekly_hours}h – {viewFac.max_weekly_hours}h</div>
              <div><strong>Working Days:</strong> {(viewFac.working_days || []).map((d: string) => d.slice(0, 3)).join(", ")}</div>
            </div>
            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">Allocated Subjects</div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs">
                {allocs.filter((a) => a.faculty_id === viewFac.id).length === 0 ? (
                  <div className="text-slate-400">No subjects allocated yet.</div>
                ) : (
                  allocs.filter((a) => a.faculty_id === viewFac.id).map((a) => (
                    <div key={a.id} className="p-2 border rounded flex justify-between">
                      <span><strong>{a.subject_code}</strong> - {a.subject_name} ({a.program_label})</span>
                      <span className="px-1.5 py-0.5 bg-blue-50 text-blue-800 rounded">{a.subject_type}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Delete or Deactivate Faculty"
        message={`Remove '${confirmDel?.name}'? If allocations or timetable records exist, use Deactivate to preserve historical timetables.`}
        confirmLabel="Delete Permanently"
        secondaryLabel="Deactivate"
        onConfirm={() => handleDelete(false)}
        onSecondary={() => handleDelete(true)}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}

export function FacultyAllocationsPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [allocs, setAllocs] = useState<any[]>([]);
  const [faculty, setFaculty] = useState<any[]>([]);
  const [schemes, setSchemes] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirmDel, setConfirmDel] = useState<any | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [form, setForm] = useState({ faculty_id: 0, teaching_scheme_entry_id: 0, subject_type: "Both", assigned_weekly_lectures: "" });

  const load = () => {
    if (!academicYearId) return;
    api.get("/faculty/allocations", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setAllocs(r.data));
    api.get("/faculty").then((r) => {
      setFaculty(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, faculty_id: f.faculty_id || r.data[0].id }));
    });
    api.get("/schemes", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
      setSchemes(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, teaching_scheme_entry_id: f.teaching_scheme_entry_id || r.data[0].id }));
    });
  };
  useEffect(() => { load(); }, [academicYearId, departmentId]);

  const openAdd = () => {
    setEditingId(null);
    setForm({ faculty_id: faculty[0]?.id || 0, teaching_scheme_entry_id: schemes[0]?.id || 0, subject_type: "Both", assigned_weekly_lectures: "" });
    setModalOpen(true);
  };

  const openEdit = (a: any) => {
    setEditingId(a.id);
    setForm({
      faculty_id: a.faculty_id,
      teaching_scheme_entry_id: a.teaching_scheme_entry_id,
      subject_type: a.subject_type,
      assigned_weekly_lectures: a.assigned_weekly_lectures != null ? String(a.assigned_weekly_lectures) : "",
    });
    setModalOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = {
        academic_year_id: academicYearId,
        faculty_id: form.faculty_id,
        teaching_scheme_entry_id: form.teaching_scheme_entry_id,
        subject_type: form.subject_type,
        assigned_weekly_lectures: form.assigned_weekly_lectures ? Number(form.assigned_weekly_lectures) : null,
      };
      if (editingId) {
        await api.put(`/faculty/allocations/${editingId}`, payload);
        setToast({ type: "success", text: "Allocation updated." });
      } else {
        await api.post("/faculty/allocations", payload);
        setToast({ type: "success", text: "Faculty allocated to subject." });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to save allocation" });
    }
  };

  const handleDelete = async () => {
    if (!confirmDel) return;
    await api.delete(`/faculty/allocations/${confirmDel.id}`);
    setToast({ type: "success", text: "Allocation removed." });
    setConfirmDel(null);
    load();
  };

  const filtered = allocs.filter(
    (a) =>
      a.faculty_name.toLowerCase().includes(search.toLowerCase()) ||
      a.subject_code.toLowerCase().includes(search.toLowerCase()) ||
      a.subject_name.toLowerCase().includes(search.toLowerCase()) ||
      a.program_label.toLowerCase().includes(search.toLowerCase())
  );
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Faculty Subject Allocations</h1>
          <p className="text-sm text-slate-500">Assign multiple eligible faculty members to a subject, edit allocations, or export to Excel.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search faculty or subject..." className="pl-9 pr-3 py-2 border rounded-lg text-sm bg-white" />
          </div>
          <button onClick={() => downloadFile(`/import-export/export-master/faculty_allocation?academic_year_id=${academicYearId}`, "faculty_allocations.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Allocate Faculty
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No allocations found" subtitle="Allocate faculty to teaching scheme subjects to begin." />
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr><th className="p-3">Faculty</th><th className="p-3">Dept</th><th className="p-3">Program</th><th className="p-3">Subject</th><th className="p-3">Allocation Type</th><th className="p-3 text-right">Actions</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paged.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50">
                    <td className="p-3 font-semibold">{a.faculty_name} <span className="text-xs text-slate-400">({a.employment_type})</span></td>
                    <td className="p-3">{a.faculty_dept}</td>
                    <td className="p-3">{a.program_label}</td>
                    <td className="p-3">{a.subject_code} - {a.subject_name}</td>
                    <td className="p-3">{a.subject_type}</td>
                    <td className="p-3 text-right space-x-1">
                      <button onClick={() => openEdit(a)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded"><Edit3 className="w-4 h-4 inline" /></button>
                      <button onClick={() => setConfirmDel(a)} className="p-1.5 text-red-600 hover:bg-red-50 rounded"><Trash2 className="w-4 h-4 inline" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <PaginationBar total={filtered.length} page={page} pageSize={pageSize} onPageChange={setPage} onPageSizeChange={setPageSize} />
          </>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={save} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Allocation" : "Allocate Faculty to Subject"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Faculty</label>
                <select value={form.faculty_id} onChange={(e) => setForm({ ...form, faculty_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {faculty.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.department_name})</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject & Program</label>
                <select value={form.teaching_scheme_entry_id} onChange={(e) => setForm({ ...form, teaching_scheme_entry_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {schemes.map((s) => <option key={s.id} value={s.id}>{s.program_label} · {s.subject_code} - {s.subject_name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Allocation Type</label>
                  <select value={form.subject_type} onChange={(e) => setForm({ ...form, subject_type: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                    <option value="Both">Theory & Practical</option>
                    <option value="Theory">Theory Only</option>
                    <option value="Practical">Practical Only</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Assigned Hrs (Opt)</label>
                  <input type="number" value={form.assigned_weekly_lectures} onChange={(e) => setForm({ ...form, assigned_weekly_lectures: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
                </div>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Save</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Remove Faculty Allocation"
        message={`Remove '${confirmDel?.faculty_name}' from '${confirmDel?.subject_code}'?`}
        confirmLabel="Remove"
        onConfirm={handleDelete}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}
