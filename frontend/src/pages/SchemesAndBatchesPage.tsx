import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  FileSpreadsheet,
  Layers,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import api, { downloadFile } from "../api";
import { ConfirmModal, EmptyState, PaginationBar, ToastBanner } from "../components/UiHelpers";

export function TeachingSchemesPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [schemes, setSchemes] = useState<any[]>([]);
  const [dashboard, setDashboard] = useState<any>(null);
  const [programs, setPrograms] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
  const [uploads, setUploads] = useState<any[]>([]);

  const [filterProgAbbr, setFilterProgAbbr] = useState<string>("");
  const [filterSem, setFilterSem] = useState<string>("");
  const [search, setSearch] = useState<string>("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  // Reference Excel Upload Wizard (Module 2)
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizDeptId, setWizDeptId] = useState<number>(1);
  const [wizProgAbbr, setWizProgAbbr] = useState<string>("BCA");
  const [wizProgName, setWizProgName] = useState<string>("Bachelor of Computer Application");
  const [wizDegree, setWizDegree] = useState<string>("Bachelors");
  const [wizFile, setWizFile] = useState<File | null>(null);
  const [wizParsed, setWizParsed] = useState<any>(null);
  const [wizSheet, setWizSheet] = useState<string>("");
  const [wizReplace, setWizReplace] = useState<boolean>(false);
  const [wizIncludeTut, setWizIncludeTut] = useState<boolean>(false);
  const [wizPracSlots, setWizPracSlots] = useState<number>(2);
  const [wizStrength, setWizStrength] = useState<number>(60);
  const [wizLoading, setWizLoading] = useState(false);

  // Subject Edit & Details Modals
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [viewSubj, setViewSubj] = useState<any | null>(null);
  const [confirmDel, setConfirmDel] = useState<any | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [form, setForm] = useState({
    program_id: 0,
    sr_no: "",
    subject_code: "",
    subject_name: "",
    short_name: "",
    category: "Major (Core)",
    subject_type: "Theory+Practical",
    weekly_theory_lectures: 3,
    weekly_tutorials: 0,
    weekly_practical_hours: 2,
    contact_hours: 5,
    credits: 4,
    cie_theory: 50,
    cie_practical: 25,
    ese_theory: 50,
    ese_practical: 25,
    total_marks: 150,
    practical_batch_required: true,
    practical_slots_per_session: 2,
    student_strength: 60,
    venue_type_required: "Classroom",
    required_capacity: 60,
  });

  const load = () => {
    if (!academicYearId) return;
    api.get("/schemes", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setSchemes(r.data));
    api.get("/schemes/dashboard", {
      params: {
        academic_year_id: academicYearId,
        department_id: departmentId || undefined,
        program_abbreviation: filterProgAbbr || undefined,
        semester: filterSem ? Number(filterSem) : undefined,
      },
    }).then((r) => setDashboard(r.data));
    api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
      setPrograms(r.data);
      if (r.data.length > 0) setForm((f) => ({ ...f, program_id: f.program_id || r.data[0].id }));
    });
    api.get("/master/departments").then((r) => {
      setDepts(r.data);
      if (r.data.length > 0) setWizDeptId((prev) => prev || r.data[0].id);
    });
    api.get("/schemes/reference/uploads", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => setUploads(r.data));
  };
  useEffect(() => { load(); }, [academicYearId, departmentId, filterProgAbbr, filterSem]);

  const handleInspectReference = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wizFile) return;
    setWizLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", wizFile);
      const res = await api.post("/schemes/reference/inspect", fd);
      setWizParsed(res.data);
      const firstSheet = res.data.scheme_sheets?.[0] || "";
      setWizSheet(firstSheet);
      if (firstSheet && res.data.worksheets[firstSheet]) {
        const meta = res.data.worksheets[firstSheet].metadata;
        if (meta.program_name) {
          setWizProgName(meta.program_name);
          if (meta.program_name.toLowerCase().includes("mca")) {
            setWizProgAbbr("MCA");
            setWizDegree("Masters");
          } else if (meta.program_name.toLowerCase().includes("bca") || meta.program_name.toLowerCase().includes("bachelor")) {
            setWizProgAbbr("BCA");
            setWizDegree("Bachelors");
          }
        }
      }
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to read Excel workbook" });
    } finally {
      setWizLoading(false);
    }
  };

  const handleSelectWorksheet = (sname: string) => {
    setWizSheet(sname);
    const meta = wizParsed?.worksheets?.[sname]?.metadata;
    if (meta?.program_name) {
      setWizProgName(meta.program_name);
      if (meta.program_name.toLowerCase().includes("mca") || sname.toLowerCase().includes("mca")) {
        setWizProgAbbr("MCA");
        setWizDegree("Masters");
      } else if (meta.program_name.toLowerCase().includes("bca") || meta.program_name.toLowerCase().includes("bachelor") || sname.toLowerCase().includes("bca")) {
        setWizProgAbbr("BCA");
        setWizDegree("Bachelors");
      }
    }
  };

  const handleCommitReference = async () => {
    if (!wizParsed || !wizSheet) return;
    setWizLoading(true);
    try {
      const wsData = wizParsed.worksheets[wizSheet];
      const res = await api.post("/schemes/reference/commit", {
        upload_token: wizParsed.upload_token,
        academic_year_id: academicYearId,
        department_id: wizDeptId,
        program_abbreviation: wizProgAbbr,
        program_name: wizProgName,
        degree_level: wizDegree,
        worksheet_name: wizSheet,
        replace_existing: wizReplace,
        include_tutorials_in_theory: wizIncludeTut,
        practical_slots_per_session: wizPracSlots,
        default_student_strength: wizStrength,
        subjects: wsData.subjects,
      });
      setToast({
        type: "success",
        text: `Imported ${res.data.imported} new and updated ${res.data.updated} subjects across Semesters ${res.data.semesters_created_or_matched.join(", ")} for ${wizProgAbbr}.`,
      });
      setWizardOpen(false);
      setWizParsed(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to commit teaching scheme" });
    } finally {
      setWizLoading(false);
    }
  };

  const openAdd = () => {
    setEditingId(null);
    setForm({
      program_id: programs[0]?.id || 0,
      sr_no: "",
      subject_code: "",
      subject_name: "",
      short_name: "",
      category: "Major (Core)",
      subject_type: "Theory+Practical",
      weekly_theory_lectures: 3,
      weekly_tutorials: 0,
      weekly_practical_hours: 2,
      contact_hours: 5,
      credits: 4,
      cie_theory: 50,
      cie_practical: 25,
      ese_theory: 50,
      ese_practical: 25,
      total_marks: 150,
      practical_batch_required: true,
      practical_slots_per_session: 2,
      student_strength: 60,
      venue_type_required: "Classroom",
      required_capacity: 60,
    });
    setModalOpen(true);
  };

  const openEdit = (s: any) => {
    setEditingId(s.id);
    setForm({
      program_id: s.program_id,
      sr_no: s.sr_no || "",
      subject_code: s.subject_code,
      subject_name: s.subject_name,
      short_name: s.short_name || "",
      category: s.category || "",
      subject_type: s.subject_type,
      weekly_theory_lectures: s.weekly_theory_lectures,
      weekly_tutorials: s.weekly_tutorials || 0,
      weekly_practical_hours: s.weekly_practical_hours,
      contact_hours: s.contact_hours || 0,
      credits: s.credits || 0,
      cie_theory: s.cie_theory || 0,
      cie_practical: s.cie_practical || 0,
      ese_theory: s.ese_theory || 0,
      ese_practical: s.ese_practical || 0,
      total_marks: s.total_marks || 0,
      practical_batch_required: s.practical_batch_required,
      practical_slots_per_session: s.practical_slots_per_session,
      student_strength: s.student_strength,
      venue_type_required: s.venue_type_required,
      required_capacity: s.required_capacity,
    });
    setModalOpen(true);
  };

  const saveSubject = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const prog = programs.find((p) => p.id === form.program_id);
      const payload = {
        ...form,
        academic_year_id: academicYearId,
        department_id: prog?.department_id || departmentId || 1,
      };
      if (editingId) {
        const res = await api.put(`/schemes/${editingId}`, payload);
        setToast({
          type: "success",
          text: `Updated '${form.subject_code}'.${res.data.timetable_needs_regeneration ? " Note: Existing timetable needs regeneration to reflect updated hours." : ""}`,
        });
      } else {
        await api.post("/schemes", payload);
        setToast({ type: "success", text: `Added subject '${form.subject_code}'.` });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to save subject" });
    }
  };

  const handleDelete = async () => {
    if (!confirmDel) return;
    try {
      await api.delete(`/schemes/${confirmDel.id}`);
      setToast({ type: "success", text: `Deleted subject '${confirmDel.subject_code}'.` });
      setConfirmDel(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
      setConfirmDel(null);
    }
  };

  const filtered = schemes.filter((s) => {
    if (filterProgAbbr && s.program_abbreviation !== filterProgAbbr) return false;
    if (filterSem && String(s.semester) !== filterSem) return false;
    return (
      s.subject_code.toLowerCase().includes(search.toLowerCase()) ||
      s.subject_name.toLowerCase().includes(search.toLowerCase()) ||
      (s.category || "").toLowerCase().includes(search.toLowerCase())
    );
  });
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);
  const wsPreview = wizParsed && wizSheet ? wizParsed.worksheets[wizSheet] : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Teaching Scheme Dashboard & Management</h1>
          <p className="text-sm text-slate-500">Upload university reference Excel workbooks (BCA/MCA + CODE NAMING) or manage individual subjects.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadFile(`/import-export/export-master/teaching_scheme?academic_year_id=${academicYearId}${departmentId ? `&department_id=${departmentId}` : ""}`, "teaching_scheme_export.xlsx")}
            className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5 hover:bg-slate-50"
          >
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button
            onClick={() => { setWizReplace(true); setWizardOpen(true); }}
            className="px-3 py-2 border border-amber-300 bg-amber-50 text-amber-900 rounded-lg text-sm font-semibold flex items-center gap-1.5 hover:bg-amber-100"
          >
            <RefreshCw className="w-4 h-4" /> Replace Teaching Scheme
          </button>
          <button
            onClick={() => { setWizReplace(false); setWizardOpen(true); }}
            className="px-4 py-2 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5"
          >
            <FileSpreadsheet className="w-4 h-4" /> Upload Reference Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add Subject
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      {dashboard && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Total Subjects</div><div className="text-2xl font-bold">{dashboard.total_subjects}</div></div>
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Lecture Req (L)</div><div className="text-2xl font-bold text-blue-700">{dashboard.total_lecture_requirements}</div></div>
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Tutorial Req (T)</div><div className="text-2xl font-bold text-indigo-700">{dashboard.total_tutorial_requirements}</div></div>
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Practical Req (P)</div><div className="text-2xl font-bold text-purple-700">{dashboard.total_practical_requirements}</div></div>
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Contact Hours</div><div className="text-2xl font-bold">{dashboard.total_contact_hours}</div></div>
          <div className="bg-white border rounded-xl p-3.5 shadow-sm"><div className="text-xs text-slate-500">Total Credits</div><div className="text-2xl font-bold text-emerald-700">{dashboard.total_credits}</div></div>
        </div>
      )}

      {/* Filters & Semester Tabs */}
      <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center shadow-sm">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search subject code, name, or category..." className="w-full pl-9 pr-3 py-1.5 border rounded-lg text-sm" />
        </div>
        <select value={filterProgAbbr} onChange={(e) => { setFilterProgAbbr(e.target.value); setPage(1); }} className="border rounded-lg px-3 py-1.5 text-sm bg-white font-semibold">
          <option value="">All Programs</option>
          {(dashboard?.available_programs || []).map((abbr: string) => <option key={abbr} value={abbr}>{abbr}</option>)}
        </select>
        <div className="flex flex-wrap gap-1">
          <button
            onClick={() => { setFilterSem(""); setPage(1); }}
            className={`px-2.5 py-1 rounded text-xs font-semibold border ${!filterSem ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-600"}`}
          >All Sem</button>
          {(dashboard?.available_semesters || [1, 2, 3, 4]).map((sem: number) => (
            <button
              key={sem}
              onClick={() => { setFilterSem(String(sem)); setPage(1); }}
              className={`px-2.5 py-1 rounded text-xs font-semibold border ${filterSem === String(sem) ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-600"}`}
            >Sem {sem}</button>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No teaching scheme subjects found" subtitle="Click 'Upload Reference Excel' to import BCA/MCA teaching schemes or 'Add Subject'." />
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-3">Sr</th><th className="p-3">Program / Sem</th><th className="p-3">Code</th>
                  <th className="p-3">Subject Name</th><th className="p-3">Category</th>
                  <th className="p-3">L / T / P</th><th className="p-3">Hrs / Cr</th>
                  <th className="p-3">Faculty</th><th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paged.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="p-3 text-xs text-slate-500">{s.sr_no || "—"}</td>
                    <td className="p-3 text-xs font-semibold text-slate-700">{s.program_label}</td>
                    <td className="p-3 font-mono text-xs font-bold">{s.subject_code}</td>
                    <td className="p-3">
                      <div className="font-semibold">{s.subject_name}</div>
                      {s.is_elective_group && <span className="text-[10px] px-1.5 py-0.5 bg-purple-100 text-purple-800 rounded font-semibold">Elective Option</span>}
                    </td>
                    <td className="p-3 text-xs">{s.category || <span className="text-slate-400">—</span>}</td>
                    <td className="p-3 font-mono text-xs">{s.weekly_theory_lectures} / {s.weekly_tutorials || 0} / {s.weekly_practical_hours}</td>
                    <td className="p-3 text-xs">{s.contact_hours || 0}h · {s.credits || 0}cr</td>
                    <td className="p-3 text-xs">
                      {s.allocated_faculty?.length > 0 ? s.allocated_faculty.map((f: any) => f.name).join(", ") : <span className="text-red-600 font-semibold">Unallocated</span>}
                    </td>
                    <td className="p-3 text-right space-x-1 whitespace-nowrap">
                      <button onClick={() => setViewSubj(s)} className="p-1.5 text-slate-600 hover:bg-slate-100 rounded" title="View Details"><Eye className="w-4 h-4 inline" /></button>
                      <button onClick={() => openEdit(s)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded" title="Edit Subject"><Edit3 className="w-4 h-4 inline" /></button>
                      <button onClick={() => setConfirmDel(s)} className="p-1.5 text-red-600 hover:bg-red-50 rounded" title="Delete Subject"><Trash2 className="w-4 h-4 inline" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <PaginationBar total={filtered.length} page={page} pageSize={pageSize} onPageChange={setPage} onPageSizeChange={setPageSize} />
          </>
        )}
      </div>

      {/* Uploaded Reference Files History */}
      {uploads.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Uploaded Teaching Scheme Workbooks (Original Files)</h3>
          <div className="grid md:grid-cols-2 gap-3 text-xs">
            {uploads.map((u) => (
              <div key={u.id} className="p-3 border rounded-lg bg-slate-50 flex items-center justify-between gap-2">
                <div>
                  <div className="font-bold text-slate-900">{u.program_label} ({u.worksheet_name})</div>
                  <div className="text-slate-500">{u.university_name} · {u.college_name} · Effective: {u.effective_from || "N/A"}</div>
                  <div className="text-slate-400">Uploaded by {u.uploaded_by} · {new Date(u.uploaded_at).toLocaleString()}</div>
                </div>
                <button
                  onClick={() => downloadFile(`/schemes/reference/uploads/${u.id}/download`, u.original_filename)}
                  className="px-2.5 py-1.5 bg-white border rounded font-semibold text-blue-700 hover:bg-blue-50 flex items-center gap-1 shrink-0"
                >
                  <Download className="w-3.5 h-3.5" /> Original
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Reference Teaching Scheme Upload Wizard Modal (Module 2) */}
      {wizardOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-4xl w-full p-6 space-y-5 shadow-xl max-h-[92vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="font-bold text-lg text-slate-900">Upload Reference Teaching Scheme Excel Workbook</h3>
                <p className="text-xs text-slate-500">Supports MCA_23_24, BCA-25-26, CODE NAMING cross-checking, merged cells & formula evaluation.</p>
              </div>
              <button onClick={() => setWizardOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>

            <form onSubmit={handleInspectReference} className="grid md:grid-cols-4 gap-3 items-end bg-slate-50 p-4 rounded-xl border">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">1. Department</label>
                <select value={wizDeptId} onChange={(e) => setWizDeptId(Number(e.target.value))} className="w-full border rounded-lg px-2.5 py-2 text-sm bg-white">
                  {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">2. Program Abbr</label>
                <input value={wizProgAbbr} onChange={(e) => setWizProgAbbr(e.target.value)} className="w-full border rounded-lg px-2.5 py-2 text-sm bg-white" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">3. Teaching Scheme .xlsx</label>
                <input type="file" accept=".xlsx" onChange={(e) => setWizFile(e.target.files?.[0] || null)} className="w-full border rounded-lg px-2 py-1.5 text-xs bg-white" required />
              </div>
              <button type="submit" disabled={wizLoading} className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center justify-center gap-1.5 disabled:opacity-50">
                <Upload className="w-4 h-4" /> {wizLoading ? "Reading..." : "Inspect Workbook"}
              </button>
            </form>

            {wizParsed && (
              <div className="space-y-4">
                <div className="grid md:grid-cols-4 gap-3 items-end">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Detected Worksheet</label>
                    <select value={wizSheet} onChange={(e) => handleSelectWorksheet(e.target.value)} className="w-full border rounded-lg px-2.5 py-2 text-sm bg-white font-semibold">
                      {wizParsed.scheme_sheets.map((sn: string) => <option key={sn} value={sn}>{sn}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Program Name</label>
                    <input value={wizProgName} onChange={(e) => setWizProgName(e.target.value)} className="w-full border rounded-lg px-2.5 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Degree Level</label>
                    <select value={wizDegree} onChange={(e) => setWizDegree(e.target.value)} className="w-full border rounded-lg px-2.5 py-2 text-sm">
                      <option value="Bachelors">Bachelors</option>
                      <option value="Masters">Masters</option>
                      <option value="Other">Other</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Default Strength</label>
                    <input type="number" min={1} value={wizStrength} onChange={(e) => setWizStrength(Number(e.target.value))} className="w-full border rounded-lg px-2.5 py-2 text-sm" />
                  </div>
                </div>

                {wsPreview && (
                  <>
                    <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-950 grid md:grid-cols-2 gap-2">
                      <div><strong>University:</strong> {wsPreview.metadata.university_name || "—"}</div>
                      <div><strong>College:</strong> {wsPreview.metadata.college_name || "—"}</div>
                      <div><strong>Department:</strong> {wsPreview.metadata.department_name || "—"}</div>
                      <div><strong>Effective From:</strong> {wsPreview.metadata.effective_from || "—"} · <strong>CODE NAMING refs:</strong> {wizParsed.code_naming_count}</div>
                    </div>

                    <div className="flex flex-wrap gap-4 text-xs items-center bg-slate-50 p-3 rounded-lg border">
                      <label className="inline-flex items-center gap-1.5 font-semibold text-amber-900">
                        <input type="checkbox" checked={wizReplace} onChange={(e) => setWizReplace(e.target.checked)} /> Replace Existing Teaching Scheme (for this Program & Academic Year only)
                      </label>
                      <label className="inline-flex items-center gap-1.5">
                        <input type="checkbox" checked={wizIncludeTut} onChange={(e) => setWizIncludeTut(e.target.checked)} /> Combine T. into Theory L.
                      </label>
                      <div className="flex items-center gap-1.5">
                        <span>Practical slots/session:</span>
                        <input type="number" min={1} max={4} value={wizPracSlots} onChange={(e) => setWizPracSlots(Number(e.target.value))} className="w-14 border rounded px-2 py-0.5 bg-white" />
                      </div>
                    </div>

                    {wsPreview.warnings?.length > 0 && (
                      <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900 max-h-28 overflow-y-auto space-y-1">
                        <div className="font-bold flex items-center gap-1"><AlertTriangle className="w-4 h-4" /> Cross-Check Warnings ({wsPreview.warnings.length})</div>
                        {wsPreview.warnings.map((w: any, idx: number) => <div key={idx}>• Sem {w.semester} [{w.subject_code}]: {w.message}</div>)}
                      </div>
                    )}

                    <div className="border rounded-xl overflow-x-auto max-h-64 overflow-y-auto">
                      <table className="w-full text-xs">
                        <thead className="bg-slate-100 sticky top-0 text-left">
                          <tr><th className="p-2">Sem</th><th className="p-2">Code</th><th className="p-2">Subject Name</th><th className="p-2">Category</th><th className="p-2">L</th><th className="p-2">T</th><th className="p-2">P</th><th className="p-2">Hrs</th><th className="p-2">Cr</th><th className="p-2">Marks</th></tr>
                        </thead>
                        <tbody className="divide-y">
                          {wsPreview.subjects.map((sub: any, idx: number) => (
                            <tr key={idx}>
                              <td className="p-2 font-bold">S{sub.semester}</td>
                              <td className="p-2 font-mono">{sub.subject_code}</td>
                              <td className="p-2 font-medium">{sub.subject_name} {sub.short_name ? `(${sub.short_name})` : ""}</td>
                              <td className="p-2">{sub.category || "—"}</td>
                              <td className="p-2">{sub.l}</td>
                              <td className="p-2">{sub.t}</td>
                              <td className="p-2">{sub.p}</td>
                              <td className="p-2">{sub.contact_hours}</td>
                              <td className="p-2">{sub.credits}</td>
                              <td className="p-2">{sub.total_marks}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <div className="flex justify-end gap-2">
                      <button onClick={() => setWizardOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
                      <button onClick={handleCommitReference} disabled={wizLoading} className="px-5 py-2 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-sm font-semibold">
                        {wizLoading ? "Saving..." : `Confirm & Import ${wsPreview.subject_count} Subjects`}
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Add / Edit Subject Modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={saveSubject} className="bg-white rounded-2xl max-w-2xl w-full p-6 space-y-4 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Subject" : "Add Subject"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-3 gap-3 text-sm">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Program & Semester</label>
                <select value={form.program_id} onChange={(e) => setForm({ ...form, program_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester} {p.section}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Code *</label>
                <input value={form.subject_code} onChange={(e) => setForm({ ...form, subject_code: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Name *</label>
                <input value={form.subject_name} onChange={(e) => setForm({ ...form, subject_name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Category</label>
                <input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Lectures (L.)</label>
                <input type="number" min={0} value={form.weekly_theory_lectures} onChange={(e) => setForm({ ...form, weekly_theory_lectures: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Tutorials (T.)</label>
                <input type="number" min={0} value={form.weekly_tutorials} onChange={(e) => setForm({ ...form, weekly_tutorials: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Practical Hrs (P.)</label>
                <input type="number" min={0} value={form.weekly_practical_hours} onChange={(e) => setForm({ ...form, weekly_practical_hours: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Contact Hours</label>
                <input type="number" step="0.5" value={form.contact_hours} onChange={(e) => setForm({ ...form, contact_hours: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Credits</label>
                <input type="number" step="0.5" value={form.credits} onChange={(e) => setForm({ ...form, credits: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Type</label>
                <select value={form.subject_type} onChange={(e) => setForm({ ...form, subject_type: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="Theory">Theory</option>
                  <option value="Practical">Practical</option>
                  <option value="Theory+Practical">Theory+Practical</option>
                  <option value="Tutorial">Tutorial</option>
                  <option value="Project">Project</option>
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">{editingId ? "Update Subject" : "Create Subject"}</button>
            </div>
          </form>
        </div>
      )}

      {/* View Subject Details Modal */}
      {viewSubj && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{viewSubj.subject_code} — {viewSubj.subject_name}</h3>
              <button onClick={() => setViewSubj(null)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-lg">
              <div><strong>Program:</strong> {viewSubj.program_label}</div>
              <div><strong>Category:</strong> {viewSubj.category || "—"}</div>
              <div><strong>Short Name:</strong> {viewSubj.short_name || "—"}</div>
              <div><strong>Teaching Scheme:</strong> L:{viewSubj.weekly_theory_lectures} T:{viewSubj.weekly_tutorials} P:{viewSubj.weekly_practical_hours}</div>
              <div><strong>Contact Hours:</strong> {viewSubj.contact_hours}</div>
              <div><strong>Credits:</strong> {viewSubj.credits}</div>
              <div><strong>CIE (TH / PR):</strong> {viewSubj.cie_theory} / {viewSubj.cie_practical}</div>
              <div><strong>ESE (TH / PR):</strong> {viewSubj.ese_theory} / {viewSubj.ese_practical}</div>
              <div><strong>Total Marks:</strong> {viewSubj.total_marks}</div>
              <div><strong>Audit:</strong> Created by {viewSubj.created_by || "system"} · Updated by {viewSubj.updated_by || "system"}</div>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Delete Subject"
        message={`Delete '${confirmDel?.subject_code} - ${confirmDel?.subject_name}'? Blocked if active timetable slots reference it.`}
        confirmLabel="Delete Subject"
        onConfirm={handleDelete}
        onCancel={() => setConfirmDel(null)}
      />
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
  const [editingBatch, setEditingBatch] = useState<any | null>(null);
  const [editBatchForm, setEditBatchForm] = useState({ batch_name: "", student_count: 30, max_batch_size: 30 });
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const load = () => {
    api.get("/schemes/batches").then((r) => setBatches(r.data));
    if (academicYearId) {
      api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
        setPrograms(r.data);
        if (r.data.length > 0 && !progId) {
          setProgId(r.data[0].id);
          setTotalStudents(r.data[0].student_strength || 60);
          setMaxBlockSize(r.data[0].max_theory_block_size || 50);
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
    try {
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
        setToast({ type: "success", text: "Lecture blocks created and distributed among the subject's allocated faculty!" });
      } else {
        const res = await api.post("/schemes/blocks/generate-program", {
          program_id: progId,
          max_block_size: maxBlockSize,
          auto_assign_faculty: autoAssignFaculty,
        });
        setToast({ type: "success", text: `Created lecture blocks for ${res.data.subjects.length} theory subjects in ${res.data.program_label}.` });
      }
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to generate blocks" });
    }
  };

  const generatePracticalBatches = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/schemes/batches/generate", {
      program_id: progId,
      teaching_scheme_entry_id: schemeId ? Number(schemeId) : null,
      total_students: totalStudents,
      max_batch_size: maxBatchSize,
      force_bifurcation: true,
      group_kind: "practical_batch",
      auto_assign_faculty: autoAssignFaculty,
    });
    setToast({ type: "success", text: "Practical batches recalculated evenly!" });
    load();
  };

  const reassignBlockFaculty = async (blockId: number, facultyId: string) => {
    await api.put(`/schemes/blocks/${blockId}/assign-faculty`, {
      assigned_faculty_id: facultyId ? Number(facultyId) : null,
    });
    setToast({ type: "success", text: "Block faculty assignment updated." });
    load();
  };

  const saveBatchEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingBatch) return;
    await api.put(`/schemes/batches/${editingBatch.id}`, editBatchForm);
    setToast({ type: "success", text: `Updated '${editBatchForm.batch_name}'.` });
    setEditingBatch(null);
    load();
  };

  const deleteBlock = async (blockId: number) => {
    await api.delete(`/schemes/blocks/${blockId}`);
    setToast({ type: "success", text: "Removed block/batch." });
    load();
  };

  const theoryBlocks = batches.filter((b) => b.group_kind === "theory_block" && (!progId || b.program_id === progId));
  const practicalBatches = batches.filter((b) => b.group_kind !== "theory_block" && (!progId || b.program_id === progId));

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
          <p className="text-sm text-slate-500">Split students into Lecture Blocks or Lab Batches, edit sizes, and distribute across faculties.</p>
        </div>
        <div className="flex flex-wrap gap-2 items-center">
          <button onClick={() => downloadFile("/import-export/export-master/batches", "blocks_and_batches.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-xs font-semibold flex items-center gap-1.5">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <div className="flex bg-white border border-slate-200 rounded-xl p-1 shadow-sm">
            <button
              onClick={() => setActiveSubTab("blocks")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${activeSubTab === "blocks" ? "bg-blue-700 text-white" : "text-slate-600"}`}
            >
              <Layers className="w-4 h-4" /> Lecture Blocks
            </button>
            <button
              onClick={() => setActiveSubTab("batches")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${activeSubTab === "batches" ? "bg-blue-700 text-white" : "text-slate-600"}`}
            >
              <Users className="w-4 h-4" /> Practical Batches
            </button>
          </div>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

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
              Automatically distribute Blocks evenly among faculties allocated to each subject
            </label>
          </form>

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
                        {subj.weekly_theory_lectures} L/wk · Faculty: {eligibleTheoryFacs.length > 0 ? eligibleTheoryFacs.map((f: any) => f.name).join(", ") : "None"}
                      </p>
                    </div>
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${subjBlocks.length > 1 ? "bg-purple-100 text-purple-800" : "bg-slate-100 text-slate-600"}`}>
                      {subjBlocks.length > 0 ? `${subjBlocks.length} Blocks` : "Full Section"}
                    </span>
                  </div>

                  {subjBlocks.length === 0 ? (
                    <div className="text-xs text-slate-400 bg-slate-50 p-3 rounded-lg border border-dashed border-slate-200">
                      Single full section ({subj.student_strength} students). Click "Bifurcate & Assign Faculty" above to split.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {subjBlocks.map((blk) => (
                        <div key={blk.id} className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-purple-50/50 border border-purple-200 rounded-lg text-xs">
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 bg-purple-700 text-white rounded font-bold">{blk.batch_name}</span>
                            <span className="font-semibold text-slate-700">{blk.student_count} students</span>
                          </div>
                          <div className="flex items-center gap-1.5">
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
                            <button
                              onClick={() => {
                                setEditingBatch(blk);
                                setEditBatchForm({ batch_name: blk.batch_name, student_count: blk.student_count, max_batch_size: blk.max_batch_size });
                              }}
                              className="p-1 text-blue-700 hover:bg-blue-50 rounded"
                              title="Edit Block"
                            ><Edit3 className="w-3.5 h-3.5" /></button>
                            <button onClick={() => deleteBlock(blk.id)} className="p-1 text-red-500 hover:text-red-700" title="Delete Block">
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
            {practicalBatches.length === 0 ? (
              <EmptyState title="No practical batches configured" subtitle="Select a program and click Auto-Calculate Batches." />
            ) : (
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                  <tr><th className="p-3">Program</th><th className="p-3">Subject</th><th className="p-3">Batch Name</th><th className="p-3">Student Count</th><th className="p-3">Max Limit</th><th className="p-3 text-right">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {practicalBatches.map((b) => (
                    <tr key={b.id}>
                      <td className="p-3 font-semibold">{b.program_label}</td>
                      <td className="p-3">{b.subject_code ? `${b.subject_code} - ${b.subject_name}` : "Program-Wide"}</td>
                      <td className="p-3"><span className="px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded text-xs font-bold">{b.batch_name}</span></td>
                      <td className="p-3 font-bold">{b.student_count}</td>
                      <td className="p-3">{b.max_batch_size}</td>
                      <td className="p-3 text-right space-x-1">
                        <button
                          onClick={() => {
                            setEditingBatch(b);
                            setEditBatchForm({ batch_name: b.batch_name, student_count: b.student_count, max_batch_size: b.max_batch_size });
                          }}
                          className="p-1.5 text-blue-700 hover:bg-blue-50 rounded"
                        ><Edit3 className="w-4 h-4 inline" /></button>
                        <button onClick={() => deleteBlock(b.id)} className="p-1.5 text-red-500 hover:bg-red-50 rounded"><Trash2 className="w-4 h-4 inline" /></button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {editingBatch && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={saveBatchEdit} className="bg-white rounded-2xl max-w-sm w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">Edit Batch / Block</h3>
              <button type="button" onClick={() => setEditingBatch(null)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Name</label>
                <input value={editBatchForm.batch_name} onChange={(e) => setEditBatchForm({ ...editBatchForm, batch_name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Student Count</label>
                <input type="number" min={1} value={editBatchForm.student_count} onChange={(e) => setEditBatchForm({ ...editBatchForm, student_count: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Max Limit</label>
                <input type="number" min={1} value={editBatchForm.max_batch_size} onChange={(e) => setEditBatchForm({ ...editBatchForm, max_batch_size: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditingBatch(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Save</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
