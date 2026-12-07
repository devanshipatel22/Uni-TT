import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Lock,
  Unlock,
  RefreshCw,
  Edit3,
  X,
} from "lucide-react";
import api from "../api";
import { Program, TimetableSlotItem, TimetableVersion } from "../types";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export function TimetableGeneratorPage({
  academicYearId,
  departmentId,
  onGenerated,
}: {
  academicYearId: number;
  departmentId: number | null;
  onGenerated: (versionId: number) => void;
}) {
  const [programs, setPrograms] = useState<Program[]>([]);
  const [selectedProgIds, setSelectedProgIds] = useState<number[]>([]);
  const [optMode, setOptMode] = useState("workload_balance");
  const [genAlternatives, setGenAlternatives] = useState(false);
  const [customName, setCustomName] = useState("");
  const [validation, setValidation] = useState<any>(null);
  const [genResult, setGenResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!academicYearId) return;
    api.get("/master/programs", { params: { academic_year_id: academicYearId, department_id: departmentId || undefined } }).then((r) => {
      setPrograms(r.data);
      setSelectedProgIds(r.data.map((p: Program) => p.id));
    });
  }, [academicYearId, departmentId]);

  const runPreValidation = async () => {
    const res = await api.get("/timetables/pre-validate", {
      params: {
        academic_year_id: academicYearId,
        department_id: departmentId || undefined,
        program_ids: selectedProgIds.join(",") || undefined,
      },
    });
    setValidation(res.data);
  };

  const runGenerate = async () => {
    setLoading(true);
    setGenResult(null);
    try {
      const res = await api.post("/timetables/generate", {
        academic_year_id: academicYearId,
        department_id: departmentId || undefined,
        program_ids: selectedProgIds.length > 0 ? selectedProgIds : null,
        optimization_mode: optMode,
        generate_alternatives: genAlternatives,
        name: customName || undefined,
      });
      setGenResult(res.data);
      if (res.data.success && res.data.primary?.version_id) {
        onGenerated(res.data.primary.version_id);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Automated Timetable Generation Engine (CP-SAT)</h1>
        <p className="text-sm text-slate-500">Constraint-based optimization across faculty shifts, cross-department resources, batch bifurcation, and venue capacities.</p>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-5 shadow-sm">
        <div className="grid md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Optimization Priority</label>
            <select value={optMode} onChange={(e) => setOptMode(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm">
              <option value="workload_balance">Option 1: Best Faculty Workload Balance (FT=1.0, PT=0.5)</option>
              <option value="venue_utilization">Option 2: Best Venue & Lab Utilization</option>
              <option value="student_distribution">Option 3: Best Student Daily Distribution</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Version Label (Optional)</label>
            <input value={customName} onChange={(e) => setCustomName(e.target.value)} placeholder="e.g. Fall 2026 Master Schedule" className="w-full border rounded-lg px-3 py-2 text-sm" />
          </div>
          <div className="flex items-center gap-2 pt-5">
            <input id="alt_chk" type="checkbox" checked={genAlternatives} onChange={(e) => setGenAlternatives(e.target.checked)} className="w-4 h-4" />
            <label htmlFor="alt_chk" className="text-sm font-medium text-slate-700">Generate all 3 alternative options to compare</label>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-2">Target Programs ({selectedProgIds.length} selected)</label>
          <div className="flex flex-wrap gap-2">
            {programs.map((p) => {
              const checked = selectedProgIds.includes(p.id);
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedProgIds(checked ? selectedProgIds.filter((x) => x !== p.id) : [...selectedProgIds, p.id])}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${checked ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-600 border-slate-200"}`}
                >
                  {p.abbreviation} Sem {p.semester} {p.section} ({p.academic_window})
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap gap-3 pt-2">
          <button onClick={runPreValidation} className="px-4 py-2.5 bg-slate-800 hover:bg-slate-900 text-white rounded-lg text-sm font-semibold">
            1. Run Pre-Generation Validation
          </button>
          <button
            onClick={runGenerate}
            disabled={loading}
            className="px-5 py-2.5 bg-blue-700 hover:bg-blue-800 text-white rounded-lg text-sm font-semibold flex items-center gap-2 disabled:opacity-50"
          >
            <Cpu className="w-4 h-4" /> {loading ? "Solving Constraints (CP-SAT)..." : "2. Generate Conflict-Free Timetable"}
          </button>
        </div>
      </div>

      {validation && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 font-bold text-base">
            {validation.can_generate ? (
              <><CheckCircle2 className="w-5 h-5 text-emerald-600" /> <span className="text-emerald-800">Pre-Validation Passed — Ready to Generate</span></>
            ) : (
              <><AlertTriangle className="w-5 h-5 text-red-600" /> <span className="text-red-800">Pre-Validation Failed ({validation.critical_errors.length} Critical Errors)</span></>
            )}
          </div>
          {validation.critical_errors.map((e: any, i: number) => (
            <div key={i} className="p-2.5 bg-red-50 border border-red-200 rounded-lg text-xs text-red-800"><strong>[{e.code}]</strong> {e.message}</div>
          ))}
          {validation.warnings.map((w: any, i: number) => (
            <div key={i} className="p-2.5 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800"><strong>[{w.code}]</strong> {w.message}</div>
          ))}
          {validation.passed_checks.map((p: string, i: number) => (
            <div key={i} className="text-xs text-emerald-700">✓ {p}</div>
          ))}
        </div>
      )}

      {genResult && (
        <div className={`border rounded-xl p-5 space-y-3 ${genResult.success ? "bg-emerald-50 border-emerald-200" : "bg-red-50 border-red-200"}`}>
          {genResult.success ? (
            <>
              <div className="font-bold text-emerald-900 text-base">
                Timetable Generated Successfully! ({genResult.results.length} version{genResult.results.length > 1 ? "s" : ""} created)
              </div>
              <div className="grid md:grid-cols-3 gap-3">
                {genResult.results.map((r: any) => (
                  <div key={r.version_id} className="bg-white p-3.5 rounded-lg border border-emerald-200 text-xs space-y-1">
                    <div className="font-bold text-slate-900">{r.version_name}</div>
                    <div>Sessions Scheduled: <strong>{r.total_scheduled}</strong></div>
                    <div>Quality Score: <strong>{r.quality_score}/100</strong></div>
                    <div>Solver: {r.solver_stats?.solver} ({r.solver_stats?.wall_time_sec}s)</div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="space-y-2 text-xs text-red-900">
              <div className="font-bold text-sm">Generation Stopped: {genResult.primary?.reason}</div>
              {(genResult.primary?.unscheduled_report || []).map((u: any, i: number) => (
                <div key={i} className="p-2 bg-white border border-red-200 rounded">
                  <strong>{u.task || u.program}</strong>: {u.reason}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function TimetableEditorPage({
  academicYearId,
  activeVersionId,
  setActiveVersionId,
}: {
  academicYearId: number;
  activeVersionId: number | null;
  setActiveVersionId: (id: number) => void;
}) {
  const [versions, setVersions] = useState<TimetableVersion[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [selectedProgramId, setSelectedProgramId] = useState<number>(0);
  const [slots, setSlots] = useState<TimetableSlotItem[]>([]);
  const [timeTemplates, setTimeTemplates] = useState<any[]>([]);
  const [faculties, setFaculties] = useState<any[]>([]);
  const [venues, setVenues] = useState<any[]>([]);
  const [schemes, setSchemes] = useState<any[]>([]);
  const [editingSlot, setEditingSlot] = useState<TimetableSlotItem | null>(null);
  const [editForm, setEditForm] = useState({ day_of_week: "", time_slot_id: 0, faculty_id: 0, venue_id: 0, teaching_scheme_entry_id: 0 });
  const [conflictError, setConflictError] = useState<string[]>([]);
  const [softWarnings, setSoftWarnings] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [draggedSlot, setDraggedSlot] = useState<TimetableSlotItem | null>(null);

  const loadVersionsAndMeta = async () => {
    if (!academicYearId) return;
    const [vRes, pRes, tRes, fRes, venRes, sRes] = await Promise.all([
      api.get("/timetables/versions", { params: { academic_year_id: academicYearId } }),
      api.get("/master/programs", { params: { academic_year_id: academicYearId } }),
      api.get("/master/time-templates"),
      api.get("/faculty"),
      api.get("/master/venues"),
      api.get("/schemes", { params: { academic_year_id: academicYearId } }),
    ]);
    setVersions(vRes.data);
    setPrograms(pRes.data);
    setTimeTemplates(tRes.data);
    setFaculties(fRes.data);
    setVenues(venRes.data);
    setSchemes(sRes.data);

    const verId = activeVersionId && vRes.data.some((v: any) => v.id === activeVersionId) ? activeVersionId : vRes.data[0]?.id;
    if (verId) setActiveVersionId(verId);
    if (pRes.data.length > 0 && !selectedProgramId) setSelectedProgramId(pRes.data[0].id);
  };

  const loadSlots = async () => {
    if (!activeVersionId) return;
    const res = await api.get(`/timetables/versions/${activeVersionId}/slots`, {
      params: { program_id: selectedProgramId || undefined },
    });
    setSlots(res.data.slots);
  };

  useEffect(() => { loadVersionsAndMeta(); }, [academicYearId]);
  useEffect(() => { loadSlots(); }, [activeVersionId, selectedProgramId]);

  const activeVersion = versions.find((v) => v.id === activeVersionId);
  const currentProgram = programs.find((p) => p.id === selectedProgramId);
  const currentTmpl = timeTemplates.find((t) => t.id === currentProgram?.time_slot_template_id);
  const tmplSlots = (currentTmpl?.slots || []).filter((s: any) => s.slot_type === "lecture" || s.slot_type === "lab");

  const executeSlotUpdate = async (slot: TimetableSlotItem, updates: any) => {
    setConflictError([]);
    setSoftWarnings([]);
    setNotice("");
    try {
      const res = await api.put(`/timetables/versions/${activeVersionId}/slots/${slot.id}`, updates);
      if (res.data.new_version_created) {
        setNotice(`Approved timetable preserved! Created new editable Draft version v${res.data.version_number}.`);
        setActiveVersionId(res.data.version_id);
        await loadVersionsAndMeta();
      } else {
        setNotice("Timetable slot updated cleanly (0 conflicts).");
        await loadSlots();
      }
      setEditingSlot(null);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (detail?.hard_conflicts) {
        setConflictError(detail.hard_conflicts);
        setSoftWarnings(detail.soft_warnings || []);
      } else {
        setConflictError([typeof detail === "string" ? detail : "Failed to update slot"]);
      }
    }
  };

  const regenerateUnlocked = async () => {
    if (!activeVersionId) return;
    const res = await api.post("/timetables/generate", {
      academic_year_id: academicYearId,
      base_version_id: activeVersionId,
      name: `${activeVersion?.name || "Schedule"} (Regen Unlocked)`,
    });
    if (res.data.success) {
      setActiveVersionId(res.data.primary.version_id);
      setNotice("Regenerated unlocked cells while preserving all locked cells!");
      loadVersionsAndMeta();
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Interactive Timetable Editor (Drag & Drop)</h1>
          <p className="text-sm text-slate-500">Drag lectures across slots or click any card to change Faculty, Venue, Time, or Lock state.</p>
        </div>
        <div className="flex flex-wrap gap-2 items-center">
          <select value={activeVersionId || ""} onChange={(e) => setActiveVersionId(Number(e.target.value))} className="border rounded-lg px-3 py-2 text-sm bg-white font-semibold">
            {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number}: {v.name} [{v.status}]</option>)}
          </select>
          <select value={selectedProgramId} onChange={(e) => setSelectedProgramId(Number(e.target.value))} className="border rounded-lg px-3 py-2 text-sm bg-white font-semibold">
            {programs.map((p) => <option key={p.id} value={p.id}>{p.abbreviation} Sem {p.semester} {p.section}</option>)}
          </select>
          <button onClick={regenerateUnlocked} className="px-3 py-2 bg-indigo-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Regenerate Unlocked
          </button>
        </div>
      </div>

      {notice && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm font-medium">{notice}</div>}
      {conflictError.length > 0 && (
        <div className="p-3.5 bg-red-50 border border-red-300 text-red-900 rounded-lg text-sm space-y-1">
          <div className="font-bold flex items-center gap-1.5"><AlertTriangle className="w-4 h-4" /> Scheduling Conflict Blocked Update:</div>
          {conflictError.map((c, i) => <div key={i}>• {c}</div>)}
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto shadow-sm">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="bg-slate-900 text-white">
              <th className="p-3 text-left w-32 border border-slate-700">Time Slot</th>
              {DAYS.slice(0, currentProgram?.teaching_days || 6).map((d) => (
                <th key={d} className="p-3 text-center border border-slate-700 min-w-[160px]">{d}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {tmplSlots.map((ts: any) => (
              <tr key={ts.id}>
                <td className="p-2.5 font-bold bg-slate-50 border border-slate-200 text-slate-700">
                  <div>{ts.label}</div>
                  <div className="text-[11px] font-normal text-slate-500">{ts.start_time} - {ts.end_time}</div>
                </td>
                {DAYS.slice(0, currentProgram?.teaching_days || 6).map((day) => {
                  const matching = slots.filter((s) => s.day_of_week === day && s.start_time === ts.start_time);
                  return (
                    <td
                      key={day}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={() => {
                        if (draggedSlot && !draggedSlot.is_locked) {
                          executeSlotUpdate(draggedSlot, { day_of_week: day, time_slot_id: ts.id });
                        }
                        setDraggedSlot(null);
                      }}
                      className="p-1.5 border border-slate-200 align-top bg-white hover:bg-blue-50/30 transition min-h-[72px]"
                    >
                      <div className="space-y-1.5">
                        {matching.map((s) => (
                          <div
                            key={s.id}
                            draggable={!s.is_locked}
                            onDragStart={() => setDraggedSlot(s)}
                            className={`p-2 rounded-lg border text-[11px] cursor-grab active:cursor-grabbing ${
                              s.session_type === "Practical"
                                ? "bg-indigo-50 border-indigo-200 text-indigo-950"
                                : s.batch_name
                                ? "bg-purple-50 border-purple-200 text-purple-950"
                                : "bg-blue-50 border-blue-200 text-blue-950"
                            }`}
                          >
                            <div className="flex items-center justify-between gap-1 font-bold">
                              <span>{s.subject_code} {s.batch_name ? `[${s.batch_name}]` : ""}</span>
                              <div className="flex items-center gap-1">
                                <button
                                  type="button"
                                  title={s.is_locked ? "Unlock" : "Lock"}
                                  onClick={() => executeSlotUpdate(s, { is_locked: !s.is_locked })}
                                  className="p-0.5 hover:bg-white rounded"
                                >
                                  {s.is_locked ? <Lock className="w-3 h-3 text-amber-600" /> : <Unlock className="w-3 h-3 text-slate-400" />}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingSlot(s);
                                    setEditForm({
                                      day_of_week: s.day_of_week,
                                      time_slot_id: s.time_slot_id,
                                      faculty_id: s.faculty_id,
                                      venue_id: s.venue_id,
                                      teaching_scheme_entry_id: s.teaching_scheme_entry_id,
                                    });
                                    setConflictError([]);
                                  }}
                                  className="p-0.5 hover:bg-white rounded"
                                >
                                  <Edit3 className="w-3 h-3 text-blue-700" />
                                </button>
                              </div>
                            </div>
                            <div className="truncate font-medium">{s.subject_name}</div>
                            <div className="text-[10px] text-slate-600 mt-0.5">{s.faculty_name}</div>
                            <div className="text-[10px] font-semibold text-slate-700">{s.venue_code} · {s.start_time}-{s.end_time}</div>
                          </div>
                        ))}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {editingSlot && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">Edit Session: {editingSlot.subject_code}</h3>
              <button onClick={() => setEditingSlot(null)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            {conflictError.length > 0 && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-800 space-y-1">
                {conflictError.map((c, i) => <div key={i}>• {c}</div>)}
              </div>
            )}
            <div className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject</label>
                <select value={editForm.teaching_scheme_entry_id} onChange={(e) => setEditForm({ ...editForm, teaching_scheme_entry_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {schemes.filter((sc) => sc.program_id === editingSlot.program_id).map((sc) => (
                    <option key={sc.id} value={sc.id}>{sc.subject_code} - {sc.subject_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Day</label>
                <select value={editForm.day_of_week} onChange={(e) => setEditForm({ ...editForm, day_of_week: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Time Slot</label>
                <select value={editForm.time_slot_id} onChange={(e) => setEditForm({ ...editForm, time_slot_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {tmplSlots.map((t: any) => <option key={t.id} value={t.id}>{t.label} ({t.start_time} - {t.end_time})</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Faculty</label>
                <select value={editForm.faculty_id} onChange={(e) => setEditForm({ ...editForm, faculty_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {faculties.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.shift_window})</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Venue / Laboratory</label>
                <select value={editForm.venue_id} onChange={(e) => setEditForm({ ...editForm, venue_id: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2">
                  {venues.map((v) => <option key={v.id} value={v.id}>{v.venue_code} - {v.name} (Cap: {v.seating_capacity})</option>)}
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setEditingSlot(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button onClick={() => executeSlotUpdate(editingSlot, editForm)} className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">
                Validate & Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
