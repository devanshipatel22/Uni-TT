import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, Upload, CheckCircle2, AlertTriangle, Link2 } from "lucide-react";
import api, { downloadFile } from "../api";

const MODULES = [
  { id: "teaching_scheme", label: "5. Teaching Scheme Sheet" },
  { id: "faculty_master", label: "1. Faculty Master Sheet" },
  { id: "faculty_shift", label: "2. Faculty Shift Sheet" },
  { id: "faculty_allocation", label: "3. Faculty Subject Allocation Sheet" },
  { id: "program_master", label: "4. Program Master Sheet" },
  { id: "student_strength", label: "6. Student Strength Sheet" },
  { id: "venue_master", label: "7. Venue Master Sheet" },
  { id: "timing_slots", label: "8/9. Lecture & Laboratory Timing Sheet" },
];

export default function ImportExportPage({ academicYearId, departmentId }: { academicYearId: number; departmentId: number | null }) {
  const [moduleType, setModuleType] = useState("teaching_scheme");
  const [file, setFile] = useState<File | null>(null);
  const [inspection, setInspection] = useState<any>(null);
  const [selectedSheet, setSelectedSheet] = useState("");
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [importResult, setImportResult] = useState<any>(null);

  // University Template Upload
  const [templates, setTemplates] = useState<any[]>([]);
  const [tplName, setTplName] = useState("");
  const [tplFile, setTplFile] = useState<File | null>(null);
  const [activeTpl, setActiveTpl] = useState<any>(null);
  const [tplMap, setTplMap] = useState<any>(null);

  // Google Sheets
  const [gsStatus, setGsStatus] = useState<any>(null);

  const loadMeta = () => {
    api.get("/import-export/templates").then((r) => {
      setTemplates(r.data);
      if (r.data.length > 0 && !activeTpl) {
        setActiveTpl(r.data[0]);
        setTplMap(r.data[0].mapping_config);
      }
    });
    api.get("/import-export/gsheets/status").then((r) => setGsStatus(r.data)).catch(() => {});
  };
  useEffect(() => { loadMeta(); }, []);

  const handleInspect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append("module_type", moduleType);
    fd.append("file", file);
    const res = await api.post("/import-export/upload/inspect", fd);
    setInspection(res.data);
    const firstSheet = res.data.sheets[0];
    setSelectedSheet(firstSheet);
    setMapping(res.data.suggested_mappings[firstSheet] || {});
    setImportResult(null);
  };

  const handleCommit = async () => {
    if (!inspection) return;
    const res = await api.post("/import-export/upload/commit", {
      upload_id: inspection.upload_id,
      module_type: moduleType,
      sheet_name: selectedSheet,
      column_mapping: mapping,
      academic_year_id: academicYearId,
      department_id: departmentId || undefined,
    });
    setImportResult(res.data);
  };

  const handleUploadTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tplFile || !tplName) return;
    const fd = new FormData();
    fd.append("name", tplName);
    fd.append("file", tplFile);
    const res = await api.post("/import-export/templates/upload", fd);
    setTplName("");
    setTplFile(null);
    loadMeta();
    setActiveTpl(res.data);
    setTplMap(res.data.mapping_config);
  };

  const saveTplMapping = async () => {
    if (!activeTpl || !tplMap) return;
    await api.put(`/import-export/templates/${activeTpl.id}/mapping`, tplMap);
    loadMeta();
    alert("University template cell mapping saved!");
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Excel, University Template & Google Sheets Hub</h1>
        <p className="text-sm text-slate-500">Upload spreadsheets with interactive column mapping, validation error reports, and prescribed template preservation.</p>
      </div>

      {/* Section 1: Spreadsheet Import & Column Mapping */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-emerald-700" /> Excel / CSV Master Data Import
          </h2>
          <button
            type="button"
            onClick={() => downloadFile(`/import-export/sample-sheet/${moduleType}`, `sample_${moduleType}.xlsx`)}
            className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50 flex items-center gap-1.5"
          >
            <Download className="w-4 h-4" /> Download Sample Excel for Selected Module
          </button>
        </div>

        <form onSubmit={handleInspect} className="grid md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">1. Target Upload Module</label>
            <select value={moduleType} onChange={(e) => { setModuleType(e.target.value); setInspection(null); setImportResult(null); }} className="w-full border rounded-lg px-3 py-2 text-sm">
              {MODULES.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">2. Select Excel (.xlsx/.xls) or CSV</label>
            <input type="file" accept=".xlsx,.xls,.csv" onChange={(e) => setFile(e.target.files?.[0] || null)} className="w-full border rounded-lg px-3 py-1.5 text-sm" required />
          </div>
          <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center justify-center gap-1.5">
            <Upload className="w-4 h-4" /> Read & Suggest Column Mappings
          </button>
        </form>

        {inspection && (
          <div className="border-t pt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Worksheet</label>
                <select value={selectedSheet} onChange={(e) => {
                  setSelectedSheet(e.target.value);
                  setMapping(inspection.suggested_mappings[e.target.value] || {});
                }} className="border rounded-lg px-3 py-1.5 text-sm">
                  {inspection.sheets.map((s: string) => <option key={s} value={s}>{s} ({inspection.row_counts[s]} rows)</option>)}
                </select>
              </div>
              <div className="text-xs text-slate-500 mt-4">Map your spreadsheet columns to system fields below (auto-suggested):</div>
            </div>

            <div className="grid md:grid-cols-3 gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
              {inspection.target_schema.fields.map((sysField: string) => {
                const isReq = inspection.target_schema.required.includes(sysField);
                return (
                  <div key={sysField}>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {sysField} {isReq && <span className="text-red-600">*</span>}
                    </label>
                    <select
                      value={mapping[sysField] || ""}
                      onChange={(e) => setMapping({ ...mapping, [sysField]: e.target.value })}
                      className="w-full border rounded px-2.5 py-1.5 text-xs bg-white"
                    >
                      <option value="">-- Not Mapped --</option>
                      {(inspection.columns_by_sheet[selectedSheet] || []).map((col: string) => (
                        <option key={col} value={col}>{col}</option>
                      ))}
                    </select>
                  </div>
                );
              })}
            </div>

            <button onClick={handleCommit} className="px-5 py-2.5 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-sm font-semibold">
              Validate & Import Records into Database
            </button>
          </div>
        )}

        {importResult && (
          <div className={`p-4 rounded-xl border ${importResult.error_count > 0 ? "bg-amber-50 border-amber-200" : "bg-emerald-50 border-emerald-200"} space-y-2`}>
            <div className="flex items-center justify-between">
              <div className="font-bold text-sm flex items-center gap-2">
                {importResult.error_count === 0 ? <CheckCircle2 className="w-5 h-5 text-emerald-700" /> : <AlertTriangle className="w-5 h-5 text-amber-700" />}
                Processed {importResult.total_rows} rows: {importResult.imported} imported, {importResult.updated} updated, {importResult.error_count} errors.
              </div>
              {importResult.error_report_file && (
                <button
                  onClick={() => downloadFile(`/import-export/error-report/${importResult.error_report_file}`, importResult.error_report_file)}
                  className="px-3 py-1.5 bg-red-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> Download Error Report (.xlsx)
                </button>
              )}
            </div>
            {importResult.errors?.length > 0 && (
              <div className="max-h-40 overflow-y-auto text-xs text-red-800 space-y-1">
                {importResult.errors.map((err: any, i: number) => (
                  <div key={i}>Row {err.row} [{err.field}]: {err.error}</div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Section 2: University Prescribed Timetable Template Upload & Mapping */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-5 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900">University Prescribed Timetable Format Template</h2>
        <p className="text-xs text-slate-500">Upload the official university Excel template. Borders, merged cells, widths, headers, and logos are preserved during export.</p>

        <form onSubmit={handleUploadTemplate} className="flex flex-wrap gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Template Name</label>
            <input value={tplName} onChange={(e) => setTplName(e.target.value)} placeholder="e.g. Science Faculty Official Format" className="border rounded-lg px-3 py-2 text-sm w-64" required />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Excel Template (.xlsx)</label>
            <input type="file" accept=".xlsx" onChange={(e) => setTplFile(e.target.files?.[0] || null)} className="border rounded-lg px-3 py-1.5 text-sm" required />
          </div>
          <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Upload & Inspect Template</button>
        </form>

        <div className="flex flex-wrap gap-2">
          {templates.map((t) => (
            <button
              key={t.id}
              onClick={() => { setActiveTpl(t); setTplMap(t.mapping_config); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${activeTpl?.id === t.id ? "bg-blue-700 text-white border-blue-700" : "bg-slate-50 text-slate-700 border-slate-200"}`}
            >
              {t.name} ({t.original_filename})
            </button>
          ))}
        </div>

        {activeTpl && tplMap && (
          <div className="grid md:grid-cols-2 gap-4 bg-slate-50 p-4 rounded-xl border border-slate-200">
            <div className="space-y-3">
              <div className="text-xs font-bold uppercase text-slate-600">Header Cell Mapping</div>
              <div className="grid grid-cols-2 gap-2">
                {["program_cell", "semester_cell", "section_cell", "academic_year_cell"].map((k) => (
                  <div key={k}>
                    <label className="block text-[11px] font-semibold text-slate-600">{k.replace("_", " ")}</label>
                    <input value={tplMap[k] || ""} onChange={(e) => setTplMap({ ...tplMap, [k]: e.target.value })} placeholder="e.g. B2" className="w-full border rounded px-2 py-1 text-xs bg-white" />
                  </div>
                ))}
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Day Columns (JSON)</label>
                <textarea rows={2} value={JSON.stringify(tplMap.day_columns || {})} onChange={(e) => {
                  try { setTplMap({ ...tplMap, day_columns: JSON.parse(e.target.value) }); } catch {}
                }} className="w-full border rounded px-2 py-1 text-xs font-mono bg-white" />
              </div>
              <button onClick={saveTplMapping} className="px-4 py-1.5 bg-blue-700 text-white rounded text-xs font-semibold">Save Cell Mapping</button>
            </div>
            <div>
              <div className="text-xs font-bold uppercase text-slate-600 mb-1">Time Slot Rows (JSON: "HH:MM - HH:MM": rowNumber)</div>
              <textarea rows={5} value={JSON.stringify(tplMap.time_rows || {}, null, 2)} onChange={(e) => {
                try { setTplMap({ ...tplMap, time_rows: JSON.parse(e.target.value) }); } catch {}
              }} className="w-full border rounded px-2 py-1 text-xs font-mono bg-white" />
            </div>
          </div>
        )}
      </div>

      {/* Section 3: Google Sheets Authorized Integration */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-3 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2"><Link2 className="w-5 h-5 text-blue-700" /> Google Sheets Authorized Integration</h2>
        <p className="text-xs text-slate-500">
          OAuth Status: {gsStatus?.oauth_configured ? <span className="text-emerald-700 font-semibold">Configured & Ready</span> : <span className="text-amber-700 font-semibold">Set GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET in backend .env to enable live OAuth consent</span>}
        </p>
        {gsStatus?.oauth_configured && (
          <button
            onClick={async () => {
              const res = await api.get("/import-export/gsheets/auth-url");
              window.open(res.data.auth_url, "_blank");
            }}
            className="px-4 py-2 bg-emerald-700 text-white rounded-lg text-xs font-semibold"
          >
            Authorize Google Account (OAuth 2.0)
          </button>
        )}
      </div>
    </div>
  );
}
