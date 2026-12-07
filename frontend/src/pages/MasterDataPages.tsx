import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, Edit3, Plus, Search, Trash2, X } from "lucide-react";
import api, { downloadFile } from "../api";
import { AcademicYear, Department, Program } from "../types";
import { ConfirmModal, EmptyState, PaginationBar, ToastBanner } from "../components/UiHelpers";

const ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export function AcademicYearsPage({ onRefresh }: { onRefresh: () => void }) {
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [label, setLabel] = useState("");
  const [startDate, setStartDate] = useState("2027-07-01");
  const [endDate, setEndDate] = useState("2028-05-31");
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const load = () => api.get("/master/academic-years").then((r) => setYears(r.data));
  useEffect(() => { load(); }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/master/academic-years", { label, start_date: startDate, end_date: endDate, is_active: false });
      setLabel("");
      setToast({ type: "success", text: `Academic year '${label}' created.` });
      load();
      onRefresh();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to add academic year" });
    }
  };

  const activate = async (id: number) => {
    await api.put(`/master/academic-years/${id}/activate`);
    setToast({ type: "success", text: "Active academic year updated." });
    load();
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Academic Year Management</h1>
      <ToastBanner toast={toast} onClose={() => setToast(null)} />
      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-end shadow-sm">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Academic Year Label</label>
          <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. 2027-28" className="border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Start Date</label>
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">End Date</label>
          <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="border rounded-lg px-3 py-2 text-sm" />
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
          <Plus className="w-4 h-4" /> Add Academic Year
        </button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-sm">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs uppercase text-slate-500">
            <tr><th className="p-3">Label</th><th className="p-3">Start</th><th className="p-3">End</th><th className="p-3">Status</th><th className="p-3">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {years.map((y) => (
              <tr key={y.id} className="hover:bg-slate-50">
                <td className="p-3 font-semibold">{y.label}</td>
                <td className="p-3">{y.start_date}</td>
                <td className="p-3">{y.end_date}</td>
                <td className="p-3">
                  {y.is_active ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Active
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 rounded-full text-xs bg-slate-100 text-slate-600">Historical</span>
                  )}
                </td>
                <td className="p-3">
                  {!y.is_active && (
                    <button onClick={() => activate(y.id)} className="text-xs font-semibold text-blue-700 hover:underline">
                      Set Active
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function DepartmentsPage() {
  const [depts, setDepts] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({ code: "", name: "", head_name: "", description: "", is_active: true });
  const [confirmDel, setConfirmDel] = useState<any | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const load = () => api.get("/master/departments").then((r) => setDepts(r.data));
  useEffect(() => { load(); }, []);

  const openAdd = () => {
    setEditingId(null);
    setForm({ code: "", name: "", head_name: "", description: "", is_active: true });
    setModalOpen(true);
  };

  const openEdit = (d: any) => {
    setEditingId(d.id);
    setForm({
      code: d.code,
      name: d.name,
      head_name: d.head_name || "",
      description: d.description || "",
      is_active: d.is_active,
    });
    setModalOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingId) {
        await api.put(`/master/departments/${editingId}`, form);
        setToast({ type: "success", text: `Updated department '${form.name}'.` });
      } else {
        await api.post("/master/departments", form);
        setToast({ type: "success", text: `Added department '${form.name}'.` });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Save failed" });
    }
  };

  const handleDelete = async (soft: boolean) => {
    if (!confirmDel) return;
    try {
      const res = await api.delete(`/master/departments/${confirmDel.id}`, { params: { soft_deactivate: soft } });
      setToast({
        type: "success",
        text: res.data.deactivated ? `Department '${confirmDel.name}' deactivated.` : `Department '${confirmDel.name}' deleted.`,
      });
      setConfirmDel(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
      setConfirmDel(null);
    }
  };

  const filtered = depts.filter(
    (d) => d.name.toLowerCase().includes(search.toLowerCase()) || d.code.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Department Management</h1>
          <p className="text-sm text-slate-500">Add, edit, assign HODs, activate/deactivate, or export departments.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search departments..." className="pl-9 pr-3 py-2 border rounded-lg text-sm bg-white" />
          </div>
          <button onClick={() => downloadFile("/import-export/export-master/departments", "departments.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5 hover:bg-slate-50">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add New Department
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No departments found" subtitle="Add a department or adjust your search query." />
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
              <tr><th className="p-3">Code</th><th className="p-3">Department Name</th><th className="p-3">Department Head (HOD)</th><th className="p-3">Description</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50">
                  <td className="p-3"><span className="px-2.5 py-0.5 bg-blue-100 text-blue-800 rounded text-xs font-bold">{d.code}</span></td>
                  <td className="p-3 font-semibold">{d.name}</td>
                  <td className="p-3 text-slate-600">{d.head_name || "—"}</td>
                  <td className="p-3 text-slate-500 text-xs">{d.description}</td>
                  <td className="p-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${d.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>
                      {d.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="p-3 text-right space-x-2">
                    <button onClick={() => openEdit(d)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded" title="Edit"><Edit3 className="w-4 h-4 inline" /></button>
                    <button onClick={() => setConfirmDel(d)} className="p-1.5 text-red-600 hover:bg-red-50 rounded" title="Delete / Deactivate"><Trash2 className="w-4 h-4 inline" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={save} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Department" : "Add Department"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department Code *</label>
                <input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department Name *</label>
                <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department Head (HOD)</label>
                <input value={form.head_name} onChange={(e) => setForm({ ...form, head_name: e.target.value })} placeholder="e.g. Dr. Head Name" className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Description</label>
                <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700">
                <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} /> Active
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">{editingId ? "Update" : "Create"}</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Delete or Deactivate Department"
        message={`Do you want to delete '${confirmDel?.name}'? If programs or faculty depend on it, use Deactivate to preserve historical data.`}
        confirmLabel="Delete Permanently"
        secondaryLabel="Deactivate"
        onConfirm={() => handleDelete(false)}
        onSecondary={() => handleDelete(true)}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}

export function ProgramsPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [programs, setPrograms] = useState<Program[]>([]);
  const [depts, setDepts] = useState<Department[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [degreeFilter, setDegreeFilter] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirmDel, setConfirmDel] = useState<Program | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [form, setForm] = useState({
    department_id: 1,
    name: "",
    abbreviation: "",
    degree_level: "Bachelors",
    semester: 1,
    section: "A",
    student_strength: 60,
    max_theory_block_size: 60,
    teaching_days: 6,
    time_slot_template_id: 0,
    is_active: true,
  });

  const load = () => {
    api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setPrograms(r.data));
    api.get("/master/departments").then((r) => {
      setDepts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, department_id: f.department_id || r.data[0].id }));
    });
    api.get("/master/time-templates").then((r) => {
      setTemplates(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, time_slot_template_id: f.time_slot_template_id || r.data[0].id }));
    });
  };
  useEffect(() => { if (academicYearId) load(); }, [academicYearId, departmentId]);

  const openAdd = () => {
    setEditingId(null);
    setForm({
      department_id: depts[0]?.id || 1,
      name: "",
      abbreviation: "",
      degree_level: "Bachelors",
      semester: 1,
      section: "A",
      student_strength: 60,
      max_theory_block_size: 60,
      teaching_days: 6,
      time_slot_template_id: templates[0]?.id || 0,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (p: Program) => {
    setEditingId(p.id);
    setForm({
      department_id: p.department_id,
      name: p.name,
      abbreviation: p.abbreviation,
      degree_level: p.degree_level,
      semester: p.semester,
      section: p.section,
      student_strength: p.student_strength,
      max_theory_block_size: p.max_theory_block_size || 60,
      teaching_days: p.teaching_days,
      time_slot_template_id: p.time_slot_template_id || 0,
      is_active: p.is_active,
    });
    setModalOpen(true);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        academic_year_id: academicYearId,
        time_slot_template_id: form.time_slot_template_id || null,
      };
      if (editingId) {
        const res = await api.put(`/master/programs/${editingId}`, payload);
        const recalc = res.data?.batches_recalculated || 0;
        setToast({
          type: "success",
          text: `Updated '${form.abbreviation} Sem ${form.semester}'.${recalc > 0 ? ` Recalculated ${recalc} batch/block group(s) automatically.` : ""}`,
        });
      } else {
        await api.post("/master/programs", payload);
        setToast({ type: "success", text: `Added program '${form.abbreviation} Sem ${form.semester}'.` });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to save program" });
    }
  };

  const handleDelete = async (soft: boolean) => {
    if (!confirmDel) return;
    try {
      const res = await api.delete(`/master/programs/${confirmDel.id}`, { params: { soft_deactivate: soft } });
      setToast({
        type: "success",
        text: res.data.deactivated ? `Program deactivated.` : `Program deleted.`,
      });
      setConfirmDel(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
      setConfirmDel(null);
    }
  };

  const filtered = programs.filter(
    (p) =>
      (!degreeFilter || p.degree_level === degreeFilter) &&
      (p.name.toLowerCase().includes(search.toLowerCase()) || p.abbreviation.toLowerCase().includes(search.toLowerCase()))
  );
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Academic Programs & Semesters</h1>
          <p className="text-sm text-slate-500">Changing student strength automatically recalculates dependent batch/block distributions.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search program..." className="pl-9 pr-3 py-2 border rounded-lg text-sm bg-white" />
          </div>
          <select value={degreeFilter} onChange={(e) => { setDegreeFilter(e.target.value); setPage(1); }} className="border rounded-lg px-3 py-2 text-sm bg-white">
            <option value="">All Levels</option>
            <option value="Bachelors">Bachelors</option>
            <option value="Masters">Masters</option>
            <option value="Other">Other</option>
          </select>
          <button onClick={() => downloadFile(`/import-export/export-master/program_master?academic_year_id=${academicYearId}`, "programs.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5 hover:bg-slate-50">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add New Program
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No programs found" subtitle="Add a new program or import a teaching scheme workbook." />
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-3">Department</th><th className="p-3">Program</th><th className="p-3">Level</th>
                  <th className="p-3">Sem / Sec</th><th className="p-3">Strength (Block Cap)</th><th className="p-3">Timing Window</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paged.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="p-3 text-slate-600">{p.department_name}</td>
                    <td className="p-3 font-semibold">{p.name} ({p.abbreviation})</td>
                    <td className="p-3">{p.degree_level}</td>
                    <td className="p-3">Sem {p.semester} · Sec {p.section}</td>
                    <td className="p-3">{p.student_strength} <span className="text-xs text-slate-400">(max {p.max_theory_block_size || 60}/blk)</span></td>
                    <td className="p-3"><span className="px-2 py-0.5 bg-blue-50 text-blue-800 rounded text-xs font-medium">{p.academic_window}</span></td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${p.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>
                        {p.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="p-3 text-right space-x-1">
                      <button onClick={() => openEdit(p)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded" title="Edit"><Edit3 className="w-4 h-4 inline" /></button>
                      <button onClick={() => setConfirmDel(p)} className="p-1.5 text-red-600 hover:bg-red-50 rounded" title="Delete"><Trash2 className="w-4 h-4 inline" /></button>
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
          <form onSubmit={submit} className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Program" : "Add Program"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Program Name *</label>
                <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Abbreviation *</label>
                <input value={form.abbreviation} onChange={(e) => setForm({ ...form, abbreviation: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Degree Level</label>
                <select value={form.degree_level} onChange={(e) => setForm({ ...form, degree_level: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="Bachelors">Bachelors (UG)</option>
                  <option value="Masters">Masters (PG)</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Semester</label>
                  <input type="number" min={1} max={10} value={form.semester} onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Section</label>
                  <input value={form.section} onChange={(e) => setForm({ ...form, section: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Student Strength</label>
                <input type="number" min={1} value={form.student_strength} onChange={(e) => setForm({ ...form, student_strength: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Max Block Size</label>
                <input type="number" min={10} value={form.max_theory_block_size} onChange={(e) => setForm({ ...form, max_theory_block_size: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Academic Timing Window</label>
                <select value={form.time_slot_template_id} onChange={(e) => setForm({ ...form, time_slot_template_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
              <label className="col-span-2 inline-flex items-center gap-2 text-xs font-semibold text-slate-700">
                <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} /> Active
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">{editingId ? "Update Program" : "Create Program"}</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Delete or Deactivate Program"
        message={`Delete '${confirmDel?.abbreviation} Sem ${confirmDel?.semester}'? If teaching schemes or timetables exist, deactivate to preserve records.`}
        confirmLabel="Delete Permanently"
        secondaryLabel="Deactivate"
        onConfirm={() => handleDelete(false)}
        onSecondary={() => handleDelete(true)}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}

export function ShiftsAndTimingsPage({ mode }: { mode: "shifts" | "timings" | "settings" }) {
  const [shifts, setShifts] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [settings, setSettings] = useState<Record<string, any>>({});
  const [shiftModal, setShiftModal] = useState(false);
  const [editingShiftId, setEditingShiftId] = useState<number | null>(null);
  const [shiftForm, setShiftForm] = useState({ name: "", start_time: "08:00", end_time: "15:00", working_days: ALL_DAYS, description: "", is_active: true });
  const [confirmShiftDel, setConfirmShiftDel] = useState<any | null>(null);
  const [slotModal, setSlotModal] = useState<{ templateId: number; slot?: any } | null>(null);
  const [slotForm, setSlotForm] = useState({ slot_order: 1, label: "Slot", start_time: "07:30", end_time: "08:20", slot_type: "lecture", duration_minutes: 50 });
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const load = () => {
    api.get("/master/shifts").then((r) => setShifts(r.data));
    api.get("/master/time-templates").then((r) => setTemplates(r.data));
    api.get("/master/settings").then((r) => setSettings(r.data));
  };
  useEffect(() => { load(); }, []);

  if (mode === "shifts") {
    const openAdd = () => {
      setEditingShiftId(null);
      setShiftForm({ name: "", start_time: "08:00", end_time: "15:00", working_days: ALL_DAYS, description: "", is_active: true });
      setShiftModal(true);
    };
    const openEdit = (s: any) => {
      setEditingShiftId(s.id);
      setShiftForm({ name: s.name, start_time: s.start_time, end_time: s.end_time, working_days: s.working_days || ALL_DAYS, description: s.description || "", is_active: s.is_active });
      setShiftModal(true);
    };
    const saveShift = async (e: React.FormEvent) => {
      e.preventDefault();
      try {
        if (editingShiftId) {
          await api.put(`/master/shifts/${editingShiftId}`, shiftForm);
          setToast({ type: "success", text: `Updated shift '${shiftForm.name}'.` });
        } else {
          await api.post("/master/shifts", shiftForm);
          setToast({ type: "success", text: `Added shift '${shiftForm.name}'.` });
        }
        setShiftModal(false);
        load();
      } catch (err: any) {
        setToast({ type: "error", text: err.response?.data?.detail || "Failed to save shift" });
      }
    };
    const deleteShift = async (soft: boolean) => {
      if (!confirmShiftDel) return;
      try {
        const res = await api.delete(`/master/shifts/${confirmShiftDel.id}`, { params: { soft_deactivate: soft } });
        setToast({ type: "success", text: res.data.deactivated ? "Shift deactivated." : "Shift deleted." });
        setConfirmShiftDel(null);
        load();
      } catch (err: any) {
        setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
        setConfirmShiftDel(null);
      }
    };

    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-slate-900">Faculty Shifts Configuration</h1>
          <div className="flex gap-2">
            <button onClick={() => downloadFile("/import-export/export-master/faculty_shift", "faculty_shifts.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5">
              <Download className="w-4 h-4" /> Export Excel
            </button>
            <button onClick={openAdd} className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
              <Plus className="w-4 h-4" /> Add New Shift
            </button>
          </div>
        </div>
        <ToastBanner toast={toast} onClose={() => setToast(null)} />
        <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
              <tr><th className="p-3">Shift Name</th><th className="p-3">Start</th><th className="p-3">End</th><th className="p-3">Working Days</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shifts.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50">
                  <td className="p-3 font-semibold">{s.name}</td>
                  <td className="p-3 font-mono">{s.start_time}</td>
                  <td className="p-3 font-mono">{s.end_time}</td>
                  <td className="p-3 text-xs">{(s.working_days || ALL_DAYS).map((d: string) => d.slice(0, 3)).join(", ")}</td>
                  <td className="p-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${s.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>
                      {s.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="p-3 text-right space-x-1">
                    <button onClick={() => openEdit(s)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded"><Edit3 className="w-4 h-4 inline" /></button>
                    <button onClick={() => setConfirmShiftDel(s)} className="p-1.5 text-red-600 hover:bg-red-50 rounded"><Trash2 className="w-4 h-4 inline" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {shiftModal && (
          <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
            <form onSubmit={saveShift} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-lg">{editingShiftId ? "Edit Faculty Shift" : "Add Faculty Shift"}</h3>
                <button type="button" onClick={() => setShiftModal(false)}><X className="w-5 h-5 text-slate-400" /></button>
              </div>
              <div className="space-y-3 text-sm">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Shift Name *</label>
                  <input value={shiftForm.name} onChange={(e) => setShiftForm({ ...shiftForm, name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Start Time *</label>
                    <input type="time" value={shiftForm.start_time} onChange={(e) => setShiftForm({ ...shiftForm, start_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">End Time *</label>
                    <input type="time" value={shiftForm.end_time} onChange={(e) => setShiftForm({ ...shiftForm, end_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Working Days</label>
                  <div className="flex flex-wrap gap-2">
                    {ALL_DAYS.map((d) => {
                      const active = shiftForm.working_days.includes(d);
                      return (
                        <button
                          key={d}
                          type="button"
                          onClick={() => setShiftForm({ ...shiftForm, working_days: active ? shiftForm.working_days.filter((x) => x !== d) : [...shiftForm.working_days, d] })}
                          className={`px-2 py-1 rounded text-xs font-semibold border ${active ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-600"}`}
                        >
                          {d.slice(0, 3)}
                        </button>
                      );
                    })}
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Description</label>
                  <input value={shiftForm.description} onChange={(e) => setShiftForm({ ...shiftForm, description: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
                </div>
                <label className="inline-flex items-center gap-2 text-xs font-semibold">
                  <input type="checkbox" checked={shiftForm.is_active} onChange={(e) => setShiftForm({ ...shiftForm, is_active: e.target.checked })} /> Active
                </label>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShiftModal(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Save Shift</button>
              </div>
            </form>
          </div>
        )}

        <ConfirmModal
          open={Boolean(confirmShiftDel)}
          title="Delete or Deactivate Shift"
          message={`Remove shift '${confirmShiftDel?.name}'? If faculty are assigned, deactivate instead.`}
          confirmLabel="Delete"
          secondaryLabel="Deactivate"
          onConfirm={() => deleteShift(false)}
          onSecondary={() => deleteShift(true)}
          onCancel={() => setConfirmShiftDel(null)}
        />
      </div>
    );
  }

  if (mode === "timings") {
    const saveSlot = async (e: React.FormEvent) => {
      e.preventDefault();
      if (!slotModal) return;
      try {
        if (slotModal.slot) {
          await api.put(`/master/time-templates/slots/${slotModal.slot.id}`, slotForm);
          setToast({ type: "success", text: `Updated slot '${slotForm.label}'.` });
        } else {
          await api.post(`/master/time-templates/${slotModal.templateId}/slots`, slotForm);
          setToast({ type: "success", text: `Added slot '${slotForm.label}'.` });
        }
        setSlotModal(null);
        load();
      } catch (err: any) {
        setToast({ type: "error", text: err.response?.data?.detail || "Failed to save slot" });
      }
    };

    const removeSlot = async (slotId: number) => {
      try {
        await api.delete(`/master/time-templates/slots/${slotId}`);
        setToast({ type: "success", text: "Time slot deleted." });
        load();
      } catch (err: any) {
        setToast({ type: "error", text: err.response?.data?.detail || "Cannot delete slot" });
      }
    };

    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Shift-Wise Lecture & Laboratory Timings</h1>
          <p className="text-sm text-slate-500">Add, edit, or remove individual lecture, laboratory, break, or lunch slots per academic timing window.</p>
        </div>
        <ToastBanner toast={toast} onClose={() => setToast(null)} />
        <div className="grid md:grid-cols-2 gap-5">
          {templates.map((t) => (
            <div key={t.id} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded bg-indigo-100 text-indigo-800 text-xs font-bold">{t.degree_level}</span>
                  <span className="text-xs text-slate-500">{t.days_per_week} days/week</span>
                </div>
                <button
                  onClick={() => {
                    setSlotForm({ slot_order: (t.slots?.length || 0) + 1, label: `Slot ${(t.slots?.length || 0) + 1}`, start_time: "07:30", end_time: "08:20", slot_type: "lecture", duration_minutes: 50 });
                    setSlotModal({ templateId: t.id });
                  }}
                  className="px-2.5 py-1 bg-blue-700 text-white rounded text-xs font-semibold flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" /> Add Slot
                </button>
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">{t.name}</h3>
                <p className="text-xs text-slate-500">Window: {t.academic_window}</p>
              </div>
              <table className="w-full text-xs border border-slate-200 rounded">
                <thead className="bg-slate-50 text-slate-500">
                  <tr><th className="p-2 text-left">#</th><th className="p-2 text-left">Label</th><th className="p-2 text-left">Time</th><th className="p-2 text-left">Type</th><th className="p-2 text-left">Mins</th><th className="p-2 text-right">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {t.slots.map((sl: any) => (
                    <tr key={sl.id} className={sl.slot_type === "break" || sl.slot_type === "lunch" ? "bg-amber-50/60" : ""}>
                      <td className="p-2">{sl.slot_order}</td>
                      <td className="p-2 font-medium">{sl.label}</td>
                      <td className="p-2">{sl.start_time} - {sl.end_time}</td>
                      <td className="p-2 capitalize">{sl.slot_type}</td>
                      <td className="p-2">{sl.duration_minutes}</td>
                      <td className="p-2 text-right space-x-1">
                        <button
                          onClick={() => {
                            setSlotForm({ slot_order: sl.slot_order, label: sl.label, start_time: sl.start_time, end_time: sl.end_time, slot_type: sl.slot_type, duration_minutes: sl.duration_minutes });
                            setSlotModal({ templateId: t.id, slot: sl });
                          }}
                          className="p-1 text-blue-700 hover:bg-blue-50 rounded"
                        ><Edit3 className="w-3.5 h-3.5 inline" /></button>
                        <button onClick={() => removeSlot(sl.id)} className="p-1 text-red-600 hover:bg-red-50 rounded"><Trash2 className="w-3.5 h-3.5 inline" /></button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>

        {slotModal && (
          <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
            <form onSubmit={saveSlot} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-lg">{slotModal.slot ? "Edit Time Slot" : "Add Time Slot"}</h3>
                <button type="button" onClick={() => setSlotModal(null)}><X className="w-5 h-5 text-slate-400" /></button>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Order</label>
                  <input type="number" min={1} value={slotForm.slot_order} onChange={(e) => setSlotForm({ ...slotForm, slot_order: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Slot Type</label>
                  <select value={slotForm.slot_type} onChange={(e) => setSlotForm({ ...slotForm, slot_type: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                    <option value="lecture">Lecture</option>
                    <option value="lab">Laboratory</option>
                    <option value="break">Break</option>
                    <option value="lunch">Lunch</option>
                  </select>
                </div>
                <div className="col-span-2">
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Label</label>
                  <input value={slotForm.label} onChange={(e) => setSlotForm({ ...slotForm, label: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Start Time</label>
                  <input type="time" value={slotForm.start_time} onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">End Time</label>
                  <input type="time" value={slotForm.end_time} onChange={(e) => setSlotForm({ ...slotForm, end_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
                <div className="col-span-2">
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Duration (minutes)</label>
                  <input type="number" min={5} value={slotForm.duration_minutes} onChange={(e) => setSlotForm({ ...slotForm, duration_minutes: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" required />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setSlotModal(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Save Slot</button>
              </div>
            </form>
          </div>
        )}
      </div>
    );
  }

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, any> = {};
    Object.entries(settings).forEach(([k, v]) => { payload[k] = v.value; });
    await api.put("/master/settings", payload);
    setToast({ type: "success", text: "System settings saved." });
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Scheduling & Workload Settings</h1>
      <ToastBanner toast={toast} onClose={() => setToast(null)} />
      <form onSubmit={saveSettings} className="bg-white p-6 rounded-xl border border-slate-200 space-y-4 max-w-2xl shadow-sm">
        {Object.entries(settings).map(([k, obj]) => (
          <div key={k} className="grid grid-cols-2 gap-4 items-center">
            <div>
              <div className="text-sm font-semibold text-slate-800">{k}</div>
              <div className="text-xs text-slate-500">{obj.description}</div>
            </div>
            <input
              value={String(obj.value)}
              onChange={(e) => {
                const raw = e.target.value;
                const parsed = !isNaN(Number(raw)) && raw.trim() !== "" ? Number(raw) : raw;
                setSettings({ ...settings, [k]: { ...obj, value: parsed } });
              }}
              className="border rounded-lg px-3 py-2 text-sm"
            />
          </div>
        ))}
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Save Configuration</button>
      </form>
    </div>
  );
}
