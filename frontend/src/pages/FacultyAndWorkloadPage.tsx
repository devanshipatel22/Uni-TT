import React, { useEffect, useState } from "react";
import { Trash2, AlertCircle } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../api";

export function FacultyManagementPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [faculty, setFaculty] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
  const [shifts, setShifts] = useState<any[]>([]);
  const [workload, setWorkload] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [form, setForm] = useState({
    faculty_code: "",
    name: "",
    email: "",
    department_id: 1,
    designation: "Assistant Professor",
    employment_type: "Full-Time",
    shift_id: 1,
    max_weekly_hours: 18,
    min_weekly_hours: 6,
  });

  const load = () => {
    api.get("/faculty", { params: { department_id: departmentId || undefined } }).then((r) => setFaculty(r.data));
    api.get("/master/departments").then((r) => {
      setDepts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, department_id: r.data[0].id }));
    });
    api.get("/master/shifts").then((r) => {
      setShifts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, shift_id: r.data[0].id }));
    });
    if (academicYearId) {
      api.get("/faculty/workload", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setWorkload(r.data));
    }
  };
  useEffect(() => { load(); }, [academicYearId, departmentId]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/faculty", form);
    setForm({ ...form, faculty_code: "", name: "", email: "" });
    load();
  };

  const filtered = faculty.filter((f) => f.name.toLowerCase().includes(search.toLowerCase()) || f.faculty_code.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Faculty Management & Workload Engine</h1>
          <p className="text-sm text-slate-500">Full-Time = 1.0 unit · Part-Time = 0.5 unit · Shift-constrained scheduling</p>
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search faculty..." className="border rounded-lg px-3 py-2 text-sm w-64" />
      </div>

      <form onSubmit={submit} className="bg-white p-4 rounded-xl border border-slate-200 grid md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Faculty ID</label>
          <input value={form.faculty_code} onChange={(e) => setForm({ ...form, faculty_code: e.target.value })} placeholder="FAC-CA04" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Dr. Name" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
          <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Employment Type</label>
          <select value={form.employment_type} onChange={(e) => setForm({ ...form, employment_type: e.target.value, max_weekly_hours: e.target.value === "Part-Time" ? 10 : 18 })} className="w-full border rounded-lg px-3 py-2 text-sm">
            <option value="Full-Time">Full-Time (1.0)</option>
            <option value="Part-Time">Part-Time (0.5)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Assigned Shift</label>
          <select value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {shifts.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Max Weekly Hours</label>
          <input type="number" value={form.max_weekly_hours} onChange={(e) => setForm({ ...form, max_weekly_hours: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Designation</label>
          <input value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Faculty</button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="p-3">ID</th><th className="p-3">Name</th><th className="p-3">Department</th>
              <th className="p-3">Type</th><th className="p-3">Shift</th><th className="p-3">Max Hrs</th><th className="p-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((f) => (
              <tr key={f.id}>
                <td className="p-3 font-mono text-xs">{f.faculty_code}</td>
                <td className="p-3 font-semibold">{f.name}</td>
                <td className="p-3 text-slate-600">{f.department_name}</td>
                <td className="p-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${f.employment_type === "Full-Time" ? "bg-blue-100 text-blue-800" : "bg-amber-100 text-amber-800"}`}>
                    {f.employment_type}
                  </span>
                </td>
                <td className="p-3 text-xs">{f.shift_name}</td>
                <td className="p-3">{f.max_weekly_hours}h</td>
                <td className="p-3">
                  <button onClick={() => api.delete(`/faculty/${f.id}`).then(load)} className="text-red-600"><Trash2 className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {workload && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold text-slate-900">Faculty Workload Distribution Dashboard</h2>
              <p className="text-xs text-slate-500">
                Total Demand: {workload.total_demand_hours}h · Unit per 1.0 weight: {workload.unit_hours_per_weight}h (PT target = 50% of FT)
              </p>
            </div>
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
    </div>
  );
}

export function FacultyAllocationsPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [allocs, setAllocs] = useState<any[]>([]);
  const [faculty, setFaculty] = useState<any[]>([]);
  const [schemes, setSchemes] = useState<any[]>([]);
  const [form, setForm] = useState({ faculty_id: 0, teaching_scheme_entry_id: 0, subject_type: "Both" });
  const [error, setError] = useState("");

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

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/faculty/allocations", { ...form, academic_year_id: academicYearId });
      load();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to allocate");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Faculty Subject Allocations</h1>
      <p className="text-sm text-slate-500">Only explicitly allocated faculty can be scheduled for a subject. Cross-department allocations are supported and conflict-checked.</p>
      {error && <div className="p-3 bg-red-50 text-red-700 border border-red-200 rounded-lg text-sm">{error}</div>}
      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 grid md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Faculty</label>
          <select value={form.faculty_id} onChange={(e) => setForm({ ...form, faculty_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {faculty.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.department_name})</option>)}
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs font-semibold text-slate-600 mb-1">Subject (Program & Semester)</label>
          <select value={form.teaching_scheme_entry_id} onChange={(e) => setForm({ ...form, teaching_scheme_entry_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {schemes.map((s) => <option key={s.id} value={s.id}>{s.program_label} · {s.subject_code} - {s.subject_name}</option>)}
          </select>
        </div>
        <div className="flex gap-2">
          <select value={form.subject_type} onChange={(e) => setForm({ ...form, subject_type: e.target.value })} className="border rounded-lg px-3 py-2 text-sm">
            <option value="Both">Theory & Practical</option>
            <option value="Theory">Theory Only</option>
            <option value="Practical">Practical Only</option>
          </select>
          <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Allocate</button>
        </div>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr><th className="p-3">Faculty</th><th className="p-3">Dept</th><th className="p-3">Program</th><th className="p-3">Subject</th><th className="p-3">Allocation Type</th><th className="p-3">Remove</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {allocs.map((a) => (
              <tr key={a.id}>
                <td className="p-3 font-semibold">{a.faculty_name} <span className="text-xs text-slate-400">({a.employment_type})</span></td>
                <td className="p-3">{a.faculty_dept}</td>
                <td className="p-3">{a.program_label}</td>
                <td className="p-3">{a.subject_code} - {a.subject_name}</td>
                <td className="p-3">{a.subject_type}</td>
                <td className="p-3"><button onClick={() => api.delete(`/faculty/allocations/${a.id}`).then(load)} className="text-red-600"><Trash2 className="w-4 h-4" /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
