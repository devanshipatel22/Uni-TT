import React, { useEffect, useState } from "react";
import { Plus, Trash2, CheckCircle2 } from "lucide-react";
import api from "../api";
import { AcademicYear, Department, Program } from "../types";

export function AcademicYearsPage({ onRefresh }: { onRefresh: () => void }) {
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [label, setLabel] = useState("");
  const [startDate, setStartDate] = useState("2027-07-01");
  const [endDate, setEndDate] = useState("2028-05-31");

  const load = () => api.get("/master/academic-years").then((r) => setYears(r.data));
  useEffect(() => { load(); }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/master/academic-years", { label, start_date: startDate, end_date: endDate, is_active: false });
    setLabel("");
    load();
    onRefresh();
  };

  const activate = async (id: number) => {
    await api.put(`/master/academic-years/${id}/activate`);
    load();
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Academic Year Management</h1>
      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-end">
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
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
          <Plus className="w-4 h-4" /> Add Academic Year
        </button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs uppercase text-slate-500">
            <tr><th className="p-3">Label</th><th className="p-3">Start</th><th className="p-3">End</th><th className="p-3">Status</th><th className="p-3">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {years.map((y) => (
              <tr key={y.id}>
                <td className="p-3 font-semibold">{y.label}</td>
                <td className="p-3">{y.start_date}</td>
                <td className="p-3">{y.end_date}</td>
                <td className="p-3">
                  {y.is_active ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Active
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 rounded-full text-xs bg-slate-100 text-slate-600">Archived / Historical</span>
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
  const [depts, setDepts] = useState<Department[]>([]);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const load = () => api.get("/master/departments").then((r) => setDepts(r.data));
  useEffect(() => { load(); }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/master/departments", { code, name, description, is_active: true });
    setCode(""); setName(""); setDescription("");
    load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Departments</h1>
      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Code</label>
          <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. IT" className="border rounded-lg px-3 py-2 text-sm w-28" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Department Name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Department of ..." className="border rounded-lg px-3 py-2 text-sm w-72" required />
        </div>
        <div className="flex-1">
          <label className="block text-xs font-semibold text-slate-600 mb-1">Description</label>
          <input value={description} onChange={(e) => setDescription(e.target.value)} className="border rounded-lg px-3 py-2 text-sm w-full" />
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Department</button>
      </form>
      <div className="grid md:grid-cols-2 gap-4">
        {depts.map((d) => (
          <div key={d.id} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="px-2.5 py-0.5 bg-blue-100 text-blue-800 rounded text-xs font-bold">{d.code}</span>
              <span className="text-xs text-emerald-700 font-semibold">Active</span>
            </div>
            <h3 className="text-lg font-bold text-slate-900 mt-2">{d.name}</h3>
            <p className="text-sm text-slate-500 mt-1">{d.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ProgramsPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [programs, setPrograms] = useState<Program[]>([]);
  const [depts, setDepts] = useState<Department[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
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
  });

  const load = () => {
    api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setPrograms(r.data));
    api.get("/master/departments").then((r) => {
      setDepts(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, department_id: r.data[0].id }));
    });
    api.get("/master/time-templates").then((r) => {
      setTemplates(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, time_slot_template_id: r.data[0].id }));
    });
  };
  useEffect(() => { if (academicYearId) load(); }, [academicYearId, departmentId]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/master/programs", {
      ...form,
      academic_year_id: academicYearId,
      time_slot_template_id: form.time_slot_template_id || null,
    });
    setForm({ ...form, name: "", abbreviation: "" });
    load();
  };

  const remove = async (id: number) => {
    await api.delete(`/master/programs/${id}`);
    load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Academic Programs & Semesters</h1>
      <form onSubmit={submit} className="bg-white p-4 rounded-xl border border-slate-200 grid md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
          <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Program Name</label>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. MSc Data Science" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Abbreviation</label>
          <input value={form.abbreviation} onChange={(e) => setForm({ ...form, abbreviation: e.target.value })} placeholder="e.g. MSc DS" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Degree Level</label>
          <select value={form.degree_level} onChange={(e) => setForm({ ...form, degree_level: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm">
            <option value="Bachelors">Bachelors (UG)</option>
            <option value="Masters">Masters (PG)</option>
            <option value="Other">Other</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Semester & Section</label>
          <div className="flex gap-2">
            <input type="number" min={1} max={10} value={form.semester} onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })} className="w-20 border rounded-lg px-3 py-2 text-sm" />
            <input value={form.section} onChange={(e) => setForm({ ...form, section: e.target.value })} className="w-20 border rounded-lg px-3 py-2 text-sm" />
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Strength & Block Limit</label>
          <div className="flex gap-2">
            <input type="number" min={1} value={form.student_strength} onChange={(e) => setForm({ ...form, student_strength: Number(e.target.value) })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" title="Total Students" />
            <input type="number" min={10} value={form.max_theory_block_size} onChange={(e) => setForm({ ...form, max_theory_block_size: Number(e.target.value) })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" title="Max Students per Block" />
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Academic Timing Window</label>
          <select value={form.time_slot_template_id} onChange={(e) => setForm({ ...form, time_slot_template_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Program</button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="p-3">Department</th><th className="p-3">Program</th><th className="p-3">Level</th>
              <th className="p-3">Sem / Sec</th><th className="p-3">Strength (Block Cap)</th><th className="p-3">Timing Window</th><th className="p-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {programs.map((p) => (
              <tr key={p.id} className="hover:bg-slate-50">
                <td className="p-3 text-slate-600">{p.department_name}</td>
                <td className="p-3 font-semibold">{p.name} ({p.abbreviation})</td>
                <td className="p-3">{p.degree_level}</td>
                <td className="p-3">Sem {p.semester} · Sec {p.section}</td>
                <td className="p-3">{p.student_strength} <span className="text-xs text-slate-400">(max {p.max_theory_block_size || 60}/blk)</span></td>
                <td className="p-3"><span className="px-2 py-0.5 bg-blue-50 text-blue-800 rounded text-xs font-medium">{p.academic_window}</span></td>
                <td className="p-3">
                  <button onClick={() => remove(p.id)} className="text-red-600 hover:text-red-800"><Trash2 className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ShiftsAndTimingsPage({ mode }: { mode: "shifts" | "timings" | "settings" }) {
  const [shifts, setShifts] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [settings, setSettings] = useState<Record<string, any>>({});
  const [shiftForm, setShiftForm] = useState({ name: "", start_time: "08:00", end_time: "15:00", description: "" });
  const [msg, setMsg] = useState("");

  const load = () => {
    api.get("/master/shifts").then((r) => setShifts(r.data));
    api.get("/master/time-templates").then((r) => setTemplates(r.data));
    api.get("/master/settings").then((r) => setSettings(r.data));
  };
  useEffect(() => { load(); }, []);

  if (mode === "shifts") {
    const addShift = async (e: React.FormEvent) => {
      e.preventDefault();
      await api.post("/master/shifts", shiftForm);
      setShiftForm({ name: "", start_time: "08:00", end_time: "15:00", description: "" });
      load();
    };
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900">Faculty Shifts Configuration</h1>
        <form onSubmit={addShift} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Shift Name</label>
            <input value={shiftForm.name} onChange={(e) => setShiftForm({ ...shiftForm, name: e.target.value })} placeholder="Shift 5 (08:00 AM - 03:00 PM)" className="border rounded-lg px-3 py-2 text-sm w-64" required />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Start (24h)</label>
            <input type="time" value={shiftForm.start_time} onChange={(e) => setShiftForm({ ...shiftForm, start_time: e.target.value })} className="border rounded-lg px-3 py-2 text-sm" required />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">End (24h)</label>
            <input type="time" value={shiftForm.end_time} onChange={(e) => setShiftForm({ ...shiftForm, end_time: e.target.value })} className="border rounded-lg px-3 py-2 text-sm" required />
          </div>
          <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Shift</button>
        </form>
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
              <tr><th className="p-3">Shift Name</th><th className="p-3">Start Time</th><th className="p-3">End Time</th><th className="p-3">Description</th><th className="p-3">Delete</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shifts.map((s) => (
                <tr key={s.id}>
                  <td className="p-3 font-semibold">{s.name}</td>
                  <td className="p-3">{s.start_time}</td>
                  <td className="p-3">{s.end_time}</td>
                  <td className="p-3 text-slate-500">{s.description}</td>
                  <td className="p-3">
                    <button onClick={() => api.delete(`/master/shifts/${s.id}`).then(load)} className="text-red-600"><Trash2 className="w-4 h-4" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (mode === "timings") {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900">Shift-Wise Lecture & Laboratory Timings</h1>
        <p className="text-sm text-slate-500">Configured Master's and Bachelor's academic timing windows. You can also import timing sheets via Excel Import.</p>
        <div className="grid md:grid-cols-2 gap-5">
          {templates.map((t) => (
            <div key={t.id} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
              <div className="flex items-center justify-between mb-2">
                <span className="px-2.5 py-0.5 rounded bg-indigo-100 text-indigo-800 text-xs font-bold">{t.degree_level}</span>
                <span className="text-xs text-slate-500">{t.days_per_week} days/week</span>
              </div>
              <h3 className="text-base font-bold text-slate-900">{t.name}</h3>
              <p className="text-xs text-slate-500 mb-3">Window: {t.academic_window}</p>
              <table className="w-full text-xs border border-slate-200 rounded">
                <thead className="bg-slate-50 text-slate-500">
                  <tr><th className="p-2 text-left">#</th><th className="p-2 text-left">Label</th><th className="p-2 text-left">Time</th><th className="p-2 text-left">Type</th><th className="p-2 text-left">Mins</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {t.slots.map((sl: any) => (
                    <tr key={sl.id} className={sl.slot_type === "break" || sl.slot_type === "lunch" ? "bg-amber-50/60" : ""}>
                      <td className="p-2">{sl.slot_order}</td>
                      <td className="p-2 font-medium">{sl.label}</td>
                      <td className="p-2">{sl.start_time} - {sl.end_time}</td>
                      <td className="p-2 capitalize">{sl.slot_type}</td>
                      <td className="p-2">{sl.duration_minutes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      </div>
    );
  }

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, any> = {};
    Object.entries(settings).forEach(([k, v]) => { payload[k] = v.value; });
    await api.put("/master/settings", payload);
    setMsg("System settings saved.");
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Scheduling & Workload Settings</h1>
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm">{msg}</div>}
      <form onSubmit={saveSettings} className="bg-white p-6 rounded-xl border border-slate-200 space-y-4 max-w-2xl">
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
