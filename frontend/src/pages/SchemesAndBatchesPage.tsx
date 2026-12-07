import React, { useEffect, useState } from "react";
import { Layers, Plus, Trash2, Users, CheckCircle2, UserCheck } from "lucide-react";
import api from "../api";

export function TeachingSchemesPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [schemes, setSchemes] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [programs, setPrograms] = useState<any[]>([]);
  const [selectedProgram, setSelectedProgram] = useState<string>("");
  const [form, setForm] = useState({
    program_id: 0,
    subject_code: "",
    subject_name: "",
    subject_type: "Theory+Practical",
    weekly_theory_lectures: 3,
    weekly_practical_hours: 2,
    practical_batch_required: true,
    practical_slots_per_session: 2,
    student_strength: 60,
    venue_type_required: "Classroom",
    required_capacity: 60,
  });

  const load = () => {
    if (!academicYearId) return;
    const params: any = { academic_year_id: academicYearId, department_id: departmentId || undefined };
    if (selectedProgram) params.program_id = Number(selectedProgram);
    api.get("/schemes", { params }).then((r) => setSchemes(r.data));
    api.get("/schemes/summary", { params }).then((r) => setSummary(r.data));
    api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
      setPrograms(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, program_id: f.program_id || r.data[0].id }));
    });
  };
  useEffect(() => { load(); }, [academicYearId, departmentId, selectedProgram]);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    const prog = programs.find((p) => p.id === form.program_id);
    await api.post("/schemes", {
      ...form,
      academic_year_id: academicYearId,
      department_id: prog?.department_id || departmentId || 1,
    });
    setForm({ ...form, subject_code: "", subject_name: "" });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Teaching Scheme Management</h1>
        <select value={selectedProgram} onChange={(e) => setSelectedProgram(e.target.value)} className="border rounded-lg px-3 py-2 text-sm bg-white">
          <option value="">All Programs</option>
          {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester} {p.section}</option>)}
        </select>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="bg-white border rounded-xl p-3.5"><div className="text-xs text-slate-500">Subjects</div><div className="text-xl font-bold">{summary.total_subjects}</div></div>
          <div className="bg-white border rounded-xl p-3.5"><div className="text-xs text-slate-500">Weekly Theory</div><div className="text-xl font-bold">{summary.total_weekly_theory_lectures}</div></div>
          <div className="bg-white border rounded-xl p-3.5"><div className="text-xs text-slate-500">Weekly Lab Hours</div><div className="text-xl font-bold">{summary.total_weekly_practical_hours}</div></div>
          <div className="bg-white border rounded-xl p-3.5"><div className="text-xs text-slate-500">Total Required Slots</div><div className="text-xl font-bold text-blue-700">{summary.total_required_weekly_slots}</div></div>
          <div className="bg-white border rounded-xl p-3.5"><div className="text-xs text-slate-500">Missing Faculty</div><div className={`text-xl font-bold ${summary.subjects_missing_faculty.length > 0 ? "text-red-600" : "text-emerald-600"}`}>{summary.subjects_missing_faculty.length}</div></div>
        </div>
      )}

      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 grid md:grid-cols-5 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Program</label>
          <select value={form.program_id} onChange={(e) => setForm({ ...form, program_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2 text-sm">
            {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} S{p.semester}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Code</label>
          <input value={form.subject_code} onChange={(e) => setForm({ ...form, subject_code: e.target.value })} placeholder="MCA104" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Name</label>
          <input value={form.subject_name} onChange={(e) => setForm({ ...form, subject_name: e.target.value })} placeholder="Subject Title" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Theory / Prac Hrs</label>
          <div className="flex gap-2">
            <input type="number" min={0} value={form.weekly_theory_lectures} onChange={(e) => setForm({ ...form, weekly_theory_lectures: Number(e.target.value) })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" title="Weekly Theory" />
            <input type="number" min={0} value={form.weekly_practical_hours} onChange={(e) => setForm({ ...form, weekly_practical_hours: Number(e.target.value) })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" title="Weekly Practical Hours" />
          </div>
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Subject</button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="p-3">Program</th><th className="p-3">Code</th><th className="p-3">Subject Name</th>
              <th className="p-3">Theory/Wk</th><th className="p-3">Practical Hrs</th><th className="p-3">Batches</th>
              <th className="p-3">Allocated Faculty</th><th className="p-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {schemes.map((s) => (
              <tr key={s.id}>
                <td className="p-3 text-xs font-semibold text-slate-600">{s.program_label}</td>
                <td className="p-3 font-mono text-xs">{s.subject_code}</td>
                <td className="p-3 font-semibold">{s.subject_name}</td>
                <td className="p-3">{s.weekly_theory_lectures}</td>
                <td className="p-3">{s.weekly_practical_hours}h</td>
                <td className="p-3 text-xs">
                  {s.batches?.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {s.batches.map((b: any) => (
                        <span key={b.id} className={`px-1.5 py-0.5 rounded font-medium ${b.group_kind === "theory_block" ? "bg-purple-100 text-purple-800" : "bg-indigo-100 text-indigo-800"}`}>
                          {b.batch_name} ({b.student_count}){b.assigned_faculty_name ? ` · ${b.assigned_faculty_name.split(" ").slice(-1)[0]}` : ""}
                        </span>
                      ))}
                    </div>
                  ) : "Full Section"}
                </td>
                <td className="p-3 text-xs">
                  {s.allocated_faculty?.length > 0 ? s.allocated_faculty.map((f: any) => f.name).join(", ") : <span className="text-red-600 font-semibold">Unallocated</span>}
                </td>
                <td className="p-3"><button onClick={() => api.delete(`/schemes/${s.id}`).then(load)} className="text-red-600"><Trash2 className="w-4 h-4" /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StudentBatchesPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [activeSubTab, setActiveSubTab] = useState<"blocks" | "batches">("blocks");
  const [batches, setBatches] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [schemes, setSchemes] = useState<any[]>([]);
  const [progId, setProgId] = useState<number>(0);
  const [schemeId, setSchemeId] = useState<string>("");
  const [totalStudents, setTotalStudents] = useState<number>(90);
  const [maxBatchSize, setMaxBatchSize] = useState<number>(30);
  const [maxBlockSize, setMaxBlockSize] = useState<number>(50);
  const [autoAssignFaculty, setAutoAssignFaculty] = useState<boolean>(true);
  const [notice, setNotice] = useState<string>("");

  const load = () => {
    api.get("/schemes/batches").then((r) => setBatches(r.data));
    if (academicYearId) {
      api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
        setPrograms(r.data);
        if (r.data.length > 0) {
          const target = r.data.find((p: any) => p.id === progId) || r.data[0];
          if (!progId) {
            setProgId(target.id);
            setTotalStudents(target.student_strength || 60);
            setMaxBlockSize(target.max_theory_block_size || 50);
          }
        }
      });
      api.get("/schemes", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setSchemes(r.data));
    }
  };
  useEffect(() => { load(); }, [academicYearId, departmentId]);

  const selectedProgram = programs.find((p) => p.id === progId);
  const programSchemes = schemes.filter((s) => s.program_id === progId);

  const handleProgramChange = (newId: number) => {
    setProgId(newId);
    setSchemeId("");
    const p = programs.find((x) => x.id === newId);
    if (p) {
      setTotalStudents(p.student_strength || 60);
      setMaxBlockSize(p.max_theory_block_size || 50);
    }
  };

  const generateBlocksForProgram = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice("");
    if (schemeId) {
      await api.post("/schemes/batches/generate", {
        program_id: progId,
        teaching_scheme_entry_id: Number(schemeId),
        total_students: totalStudents,
        max_batch_size: maxBlockSize,
        force_bifurcation: true,
        group_kind: "theory_block",
        auto_assign_faculty: autoAssignFaculty,
      });
      setNotice("Lecture blocks created and distributed among the subject's allocated faculty!");
    } else {
      const res = await api.post("/schemes/blocks/generate-program", {
        program_id: progId,
        max_block_size: maxBlockSize,
        auto_assign_faculty: autoAssignFaculty,
      });
      setNotice(`Created lecture blocks for ${res.data.subjects.length} theory subjects in ${res.data.program_label} and distributed across subject faculties.`);
    }
    load();
  };

  const generatePracticalBatches = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice("");
    await api.post("/schemes/batches/generate", {
      program_id: progId,
      teaching_scheme_entry_id: schemeId ? Number(schemeId) : null,
      total_students: totalStudents,
      max_batch_size: maxBatchSize,
      force_bifurcation: true,
      group_kind: "practical_batch",
      auto_assign_faculty: autoAssignFaculty,
    });
    setNotice("Practical batches auto-calculated evenly!");
    load();
  };

  const reassignBlockFaculty = async (blockId: number, facultyId: string) => {
    await api.put(`/schemes/blocks/${blockId}/assign-faculty`, {
      assigned_faculty_id: facultyId ? Number(facultyId) : null,
    });
    setNotice("Block faculty assignment updated.");
    load();
  };

  const deleteBlock = async (blockId: number) => {
    await api.delete(`/schemes/blocks/${blockId}`);
    load();
  };

  const theoryBlocks = batches.filter((b) => b.group_kind === "theory_block" && (!progId || b.program_id === progId));
  const practicalBatches = batches.filter((b) => b.group_kind !== "theory_block" && (!progId || b.program_id === progId));

  // Group theory blocks by subject for clear card view
  const blocksBySubject: Record<string, any[]> = {};
  theoryBlocks.forEach((b) => {
    const key = `${b.teaching_scheme_entry_id || 0}`;
    if (!blocksBySubject[key]) blocksBySubject[key] = [];
    blocksBySubject[key].push(b);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student Strength, Block & Batch Bifurcation</h1>
          <p className="text-sm text-slate-500">
            Bifurcate students into Lecture Blocks per program and distribute them among faculties teaching each subject, or split Practical Lab Batches.
          </p>
        </div>
        <div className="flex bg-white border border-slate-200 rounded-xl p-1 shadow-sm">
          <button
            onClick={() => setActiveSubTab("blocks")}
            className={`px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${activeSubTab === "blocks" ? "bg-blue-700 text-white" : "text-slate-600 hover:bg-slate-50"}`}
          >
            <Layers className="w-4 h-4" /> Lecture Block Bifurcation (Theory)
          </button>
          <button
            onClick={() => setActiveSubTab("batches")}
            className={`px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${activeSubTab === "batches" ? "bg-blue-700 text-white" : "text-slate-600 hover:bg-slate-50"}`}
          >
            <Users className="w-4 h-4" /> Practical Lab Batches
          </button>
        </div>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-sm font-medium flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" /> {notice}
        </div>
      )}

      {activeSubTab === "blocks" ? (
        <div className="space-y-6">
          <form onSubmit={generateBlocksForProgram} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Create Lecture Blocks & Distribute Among Subject Faculties</h2>
              {selectedProgram && (
                <span className="px-3 py-1 bg-blue-50 text-blue-800 rounded-full text-xs font-semibold">
                  Program Strength: {selectedProgram.student_strength} Students
                </span>
              )}
            </div>
            <div className="grid md:grid-cols-4 gap-4 items-end">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">1. Select Program</label>
                <select value={progId} onChange={(e) => handleProgramChange(Number(e.target.value))} className="w-full border rounded-lg px-3 py-2 text-sm bg-white">
                  {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester} ({p.student_strength} students)</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">2. Target Subject</label>
                <select value={schemeId} onChange={(e) => setSchemeId(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm bg-white">
                  <option value="">All Theory Subjects in Program</option>
                  {programSchemes.filter((s) => s.weekly_theory_lectures > 0).map((s) => (
                    <option key={s.id} value={s.id}>{s.subject_code} - {s.subject_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">3. Max Students per Block</label>
                <input type="number" min={10} value={maxBlockSize} onChange={(e) => setMaxBlockSize(Number(e.target.value))} className="w-full border rounded-lg px-3 py-2 text-sm" />
              </div>
              <button type="submit" className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center justify-center gap-1.5">
                <Plus className="w-4 h-4" /> Bifurcate & Assign Faculty
              </button>
            </div>
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input type="checkbox" checked={autoAssignFaculty} onChange={(e) => setAutoAssignFaculty(e.target.checked)} className="w-4 h-4 rounded" />
              Automatically distribute Blocks evenly among the faculties allocated to take lectures for each subject (respecting Full-Time 1.0 / Part-Time 0.5)
            </label>
          </form>

          {programSchemes.filter((s) => s.weekly_theory_lectures > 0).length > 0 && (
            <div className="grid md:grid-cols-2 gap-4">
              {programSchemes.filter((s) => s.weekly_theory_lectures > 0).map((subj) => {
                const subjBlocks = blocksBySubject[String(subj.id)] || [];
                const eligibleTheoryFacs = subj.allocated_faculty || [];
                return (
                  <div key={subj.id} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-xs font-mono font-bold text-blue-700">{subj.subject_code}</span>
                        <h3 className="text-sm font-bold text-slate-900">{subj.subject_name}</h3>
                        <p className="text-xs text-slate-500">
                          {subj.weekly_theory_lectures} lectures/week · Allocated Faculty: {eligibleTheoryFacs.length > 0 ? eligibleTheoryFacs.map((f: any) => f.name).join(", ") : "None"}
                        </p>
                      </div>
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${subjBlocks.length > 1 ? "bg-purple-100 text-purple-800" : "bg-slate-100 text-slate-600"}`}>
                        {subjBlocks.length > 0 ? `${subjBlocks.length} Blocks` : "Full Section"}
                      </span>
                    </div>

                    {subjBlocks.length === 0 ? (
                      <div className="text-xs text-slate-400 bg-slate-50 p-3 rounded-lg border border-dashed border-slate-200">
                        Currently scheduled as a single full section ({subj.student_strength} students). Click "Bifurcate & Assign Faculty" above to split into Blocks.
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {subjBlocks.map((blk) => (
                          <div key={blk.id} className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-purple-50/50 border border-purple-200 rounded-lg text-xs">
                            <div className="flex items-center gap-2">
                              <span className="px-2 py-0.5 bg-purple-700 text-white rounded font-bold">{blk.batch_name}</span>
                              <span className="font-semibold text-slate-700">{blk.student_count} students</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <UserCheck className="w-3.5 h-3.5 text-purple-700" />
                              <select
                                value={blk.assigned_faculty_id || ""}
                                onChange={(e) => reassignBlockFaculty(blk.id, e.target.value)}
                                className="border border-purple-200 rounded px-2 py-1 text-xs bg-white font-medium"
                              >
                                <option value="">Any Allocated Faculty</option>
                                {eligibleTheoryFacs.map((f: any) => (
                                  <option key={f.faculty_id} value={f.faculty_id}>{f.name}</option>
                                ))}
                              </select>
                              <button onClick={() => deleteBlock(blk.id)} className="text-red-500 hover:text-red-700" title="Remove Block">
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-6">
          <form onSubmit={generatePracticalBatches} className="bg-white p-5 rounded-xl border border-slate-200 grid md:grid-cols-5 gap-3 items-end shadow-sm">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Program</label>
              <select value={progId} onChange={(e) => handleProgramChange(Number(e.target.value))} className="w-full border rounded-lg px-3 py-2 text-sm">
                {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Practical Subject</label>
              <select value={schemeId} onChange={(e) => setSchemeId(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm">
                <option value="">Program-Wide Batches</option>
                {programSchemes.map((s) => <option key={s.id} value={s.id}>{s.subject_code} - {s.subject_name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Total Students</label>
              <input type="number" min={1} value={totalStudents} onChange={(e) => setTotalStudents(Number(e.target.value))} className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Max Lab Batch Size</label>
              <input type="number" min={1} value={maxBatchSize} onChange={(e) => setMaxBatchSize(Number(e.target.value))} className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center justify-center gap-1.5">
              <Users className="w-4 h-4" /> Auto-Calculate Batches
            </button>
          </form>

          <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr><th className="p-3">Program</th><th className="p-3">Subject</th><th className="p-3">Batch Name</th><th className="p-3">Student Count</th><th className="p-3">Max Limit</th><th className="p-3">Action</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {practicalBatches.map((b) => (
                  <tr key={b.id}>
                    <td className="p-3 font-semibold">{b.program_label}</td>
                    <td className="p-3">{b.subject_code ? `${b.subject_code} - ${b.subject_name}` : "Program-Wide"}</td>
                    <td className="p-3"><span className="px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded text-xs font-bold">{b.batch_name}</span></td>
                    <td className="p-3 font-bold">{b.student_count}</td>
                    <td className="p-3">{b.max_batch_size}</td>
                    <td className="p-3"><button onClick={() => deleteBlock(b.id)} className="text-red-500"><Trash2 className="w-4 h-4" /></button></td>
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
