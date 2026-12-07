import React, { useEffect, useState } from "react";
import { Building2, Download, Edit3, Plus, Search, ShieldAlert, Trash2, X } from "lucide-react";
import api, { downloadFile } from "../api";
import { ConfirmModal, EmptyState, PaginationBar, ToastBanner } from "../components/UiHelpers";

export function VenuesManagementPage() {
  const [venues, setVenues] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [blockModalVenue, setBlockModalVenue] = useState<any | null>(null);
  const [blockForm, setBlockForm] = useState({ day_of_week: "Monday", start_time: "09:20", end_time: "11:00", reason: "Maintenance", status: "Maintenance" });
  const [confirmDel, setConfirmDel] = useState<any | null>(null);
  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [form, setForm] = useState({
    venue_code: "",
    name: "",
    building: "Building A",
    block: "Main",
    floor: "First Floor",
    department_id: "",
    venue_type: "Classroom",
    seating_capacity: 60,
    computer_capacity: 0,
    facilities: "",
    sharing_permitted: true,
    status: "Available",
    is_active: true,
  });

  const load = () => {
    api.get("/master/venues").then((r) => setVenues(r.data));
    api.get("/master/departments").then((r) => setDepts(r.data));
  };
  useEffect(() => { load(); }, []);

  const openAdd = () => {
    setEditingId(null);
    setForm({
      venue_code: "",
      name: "",
      building: "Building A",
      block: "Main",
      floor: "First Floor",
      department_id: "",
      venue_type: "Classroom",
      seating_capacity: 60,
      computer_capacity: 0,
      facilities: "",
      sharing_permitted: true,
      status: "Available",
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (v: any) => {
    setEditingId(v.id);
    setForm({
      venue_code: v.venue_code,
      name: v.name,
      building: v.building,
      block: v.block || "Main",
      floor: v.floor,
      department_id: v.department_id ? String(v.department_id) : "",
      venue_type: v.venue_type,
      seating_capacity: v.seating_capacity,
      computer_capacity: v.computer_capacity,
      facilities: v.facilities || "",
      sharing_permitted: v.sharing_permitted,
      status: v.status,
      is_active: v.is_active,
    });
    setModalOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = { ...form, department_id: form.department_id ? Number(form.department_id) : null };
      if (editingId) {
        await api.put(`/master/venues/${editingId}`, payload);
        setToast({ type: "success", text: `Updated venue '${form.venue_code}'. Occupancy & capacity checks synchronized.` });
      } else {
        await api.post("/master/venues", payload);
        setToast({ type: "success", text: `Added venue '${form.venue_code}'.` });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Failed to save venue" });
    }
  };

  const handleDelete = async (soft: boolean) => {
    if (!confirmDel) return;
    try {
      const res = await api.delete(`/master/venues/${confirmDel.id}`, { params: { soft_deactivate: soft } });
      setToast({ type: "success", text: res.data.deactivated ? `Venue '${confirmDel.venue_code}' deactivated.` : `Venue '${confirmDel.venue_code}' deleted.` });
      setConfirmDel(null);
      load();
    } catch (err: any) {
      setToast({ type: "error", text: err.response?.data?.detail || "Delete failed" });
      setConfirmDel(null);
    }
  };

  const addBlock = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!blockModalVenue) return;
    await api.post(`/master/venues/${blockModalVenue.id}/blocks`, blockForm);
    setToast({ type: "success", text: `Added maintenance/reservation block on ${blockModalVenue.venue_code}.` });
    setBlockModalVenue(null);
    load();
  };

  const filtered = venues.filter(
    (v) =>
      (!typeFilter || v.venue_type === typeFilter) &&
      (v.venue_code.toLowerCase().includes(search.toLowerCase()) ||
        v.name.toLowerCase().includes(search.toLowerCase()) ||
        v.building.toLowerCase().includes(search.toLowerCase()) ||
        v.floor.toLowerCase().includes(search.toLowerCase()))
  );
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Classroom & Laboratory Management</h1>
          <p className="text-sm text-slate-500">Add, edit, block for maintenance, or export classrooms and labs. Capacity edits sync immediately.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search venue, building, floor..." className="pl-9 pr-3 py-2 border rounded-lg text-sm bg-white" />
          </div>
          <select value={typeFilter} onChange={(e) => { setTypeFilter(e.target.value); setPage(1); }} className="border rounded-lg px-3 py-2 text-sm bg-white">
            <option value="">All Types</option>
            <option value="Classroom">Classroom</option>
            <option value="Computer Laboratory">Computer Laboratory</option>
            <option value="Specialized Laboratory">Specialized Laboratory</option>
          </select>
          <button onClick={() => downloadFile("/import-export/export-master/venue_master", "venues.xlsx")} className="px-3 py-2 border border-slate-300 bg-white rounded-lg text-sm font-medium flex items-center gap-1.5">
            <Download className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={openAdd} className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add Venue
          </button>
        </div>
      </div>

      <ToastBanner toast={toast} onClose={() => setToast(null)} />

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {filtered.length === 0 ? (
          <EmptyState title="No venues found" subtitle="Add a classroom or laboratory." />
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-3">Code</th><th className="p-3">Name</th><th className="p-3">Building / Floor</th>
                  <th className="p-3">Type</th><th className="p-3">Seating / PCs</th><th className="p-3">Department</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paged.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50">
                    <td className="p-3 font-mono text-xs font-bold">{v.venue_code}</td>
                    <td className="p-3 font-semibold">{v.name}</td>
                    <td className="p-3 text-slate-600">{v.building} · {v.floor}</td>
                    <td className="p-3">{v.venue_type}</td>
                    <td className="p-3">{v.seating_capacity} seats {v.computer_capacity > 0 ? `/ ${v.computer_capacity} PCs` : ""}</td>
                    <td className="p-3 text-xs">{v.department_name}</td>
                    <td className="p-3"><span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${v.status === "Available" ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800"}`}>{v.status}</span></td>
                    <td className="p-3 text-right space-x-1 whitespace-nowrap">
                      <button onClick={() => setBlockModalVenue(v)} className="p-1.5 text-amber-700 hover:bg-amber-50 rounded" title="Block Maintenance"><ShieldAlert className="w-4 h-4 inline" /></button>
                      <button onClick={() => openEdit(v)} className="p-1.5 text-blue-700 hover:bg-blue-50 rounded" title="Edit Venue"><Edit3 className="w-4 h-4 inline" /></button>
                      <button onClick={() => setConfirmDel(v)} className="p-1.5 text-red-600 hover:bg-red-50 rounded" title="Delete / Deactivate"><Trash2 className="w-4 h-4 inline" /></button>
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
          <form onSubmit={save} className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{editingId ? "Edit Venue" : "Add Venue"}</h3>
              <button type="button" onClick={() => setModalOpen(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Venue ID / Code *</label>
                <input value={form.venue_code} onChange={(e) => setForm({ ...form, venue_code: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Room Name *</label>
                <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Building</label>
                <input value={form.building} onChange={(e) => setForm({ ...form, building: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Floor</label>
                <input value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Venue Type</label>
                <select value={form.venue_type} onChange={(e) => setForm({ ...form, venue_type: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="Classroom">Classroom</option>
                  <option value="Computer Laboratory">Computer Laboratory</option>
                  <option value="Specialized Laboratory">Specialized Laboratory</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="">Shared (University-Wide)</option>
                  {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Seating Capacity</label>
                <input type="number" min={1} value={form.seating_capacity} onChange={(e) => setForm({ ...form, seating_capacity: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" required />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Computer Capacity</label>
                <input type="number" min={0} value={form.computer_capacity} onChange={(e) => setForm({ ...form, computer_capacity: Number(e.target.value) })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Availability Status</label>
                <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  <option value="Available">Available</option>
                  <option value="Maintenance">Maintenance</option>
                  <option value="Unavailable">Unavailable</option>
                </select>
              </div>
              <div className="flex items-center pt-5">
                <label className="inline-flex items-center gap-2 text-xs font-semibold">
                  <input type="checkbox" checked={form.sharing_permitted} onChange={(e) => setForm({ ...form, sharing_permitted: e.target.checked })} /> Sharing Permitted
                </label>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">{editingId ? "Update Venue" : "Add Venue"}</button>
            </div>
          </form>
        </div>
      )}

      {blockModalVenue && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={addBlock} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">Block Venue: {blockModalVenue.venue_code}</h3>
              <button type="button" onClick={() => setBlockModalVenue(null)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Day</label>
                <select value={blockForm.day_of_week} onChange={(e) => setBlockForm({ ...blockForm, day_of_week: e.target.value })} className="w-full border rounded-lg px-3 py-2">
                  {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Start</label>
                <input type="time" value={blockForm.start_time} onChange={(e) => setBlockForm({ ...blockForm, start_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">End</label>
                <input type="time" value={blockForm.end_time} onChange={(e) => setBlockForm({ ...blockForm, end_time: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Reason</label>
                <input value={blockForm.reason} onChange={(e) => setBlockForm({ ...blockForm, reason: e.target.value })} className="w-full border rounded-lg px-3 py-2" />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setBlockModalVenue(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-amber-600 text-white rounded-lg text-sm font-semibold">Block Slot</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDel)}
        title="Delete or Deactivate Venue"
        message={`Remove '${confirmDel?.venue_code}'? If timetable slots use this venue, deactivate instead.`}
        confirmLabel="Delete"
        secondaryLabel="Deactivate"
        onConfirm={() => handleDelete(false)}
        onSecondary={() => handleDelete(true)}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}

export function FloorOccupancyPage({ academicYearId }: { academicYearId: number }) {
  const [data, setData] = useState<any>(null);
  const [viewMode, setViewMode] = useState<"floor" | "venue">("floor");
  const [selectedBuilding, setSelectedBuilding] = useState<string>("");
  const [selectedFloor, setSelectedFloor] = useState<string>("");
  const [selectedVenueId, setSelectedVenueId] = useState<number>(0);

  useEffect(() => {
    if (!academicYearId) return;
    api.get("/master/venues/floor-occupancy", { params: { academic_year_id: academicYearId } }).then((r) => {
      setData(r.data);
      const bKeys = Object.keys(r.data.buildings || {});
      if (bKeys.length > 0) {
        setSelectedBuilding(bKeys[0]);
        const fKeys = Object.keys(r.data.buildings[bKeys[0]] || {});
        if (fKeys.length > 0) {
          setSelectedFloor(fKeys[0]);
          const vList = r.data.buildings[bKeys[0]][fKeys[0]] || [];
          if (vList.length > 0) setSelectedVenueId(vList[0].venue_id);
        }
      }
    });
  }, [academicYearId]);

  if (!data) return <div className="p-6 text-slate-500">Loading floor-wise occupancy...</div>;

  const buildings = data.buildings || {};
  const allVenues: any[] = Object.values(buildings).flatMap((floors: any) => Object.values(floors).flat());
  const selectedVenue = allVenues.find((v) => v.venue_id === selectedVenueId) || allVenues[0];

  const indicatorBadge = (ind: string) => {
    if (ind === "Available") return "bg-emerald-100 text-emerald-800";
    if (ind === "Occupied") return "bg-blue-100 text-blue-800";
    if (ind === "Partially Occupied") return "bg-amber-100 text-amber-800";
    if (ind === "Maintenance") return "bg-orange-100 text-orange-800";
    return "bg-red-100 text-red-800";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Floor-Wise Venue Occupancy</h1>
          <p className="text-sm text-slate-500">Active Schedule: {data.version_name || "No timetable generated yet"}</p>
        </div>
        <div className="flex bg-white border rounded-lg p-1">
          <button onClick={() => setViewMode("floor")} className={`px-3 py-1.5 rounded text-sm font-semibold ${viewMode === "floor" ? "bg-blue-700 text-white" : "text-slate-600"}`}>
            View 1: Floor-Wise Occupancy
          </button>
          <button onClick={() => setViewMode("venue")} className={`px-3 py-1.5 rounded text-sm font-semibold ${viewMode === "venue" ? "bg-blue-700 text-white" : "text-slate-600"}`}>
            View 2: Venue-Wise Schedule
          </button>
        </div>
      </div>

      {viewMode === "floor" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <select value={selectedBuilding} onChange={(e) => {
              setSelectedBuilding(e.target.value);
              const fk = Object.keys(buildings[e.target.value] || {})[0] || "";
              setSelectedFloor(fk);
            }} className="border rounded-lg px-3 py-2 text-sm bg-white font-semibold">
              {Object.keys(buildings).map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
            <select value={selectedFloor} onChange={(e) => setSelectedFloor(e.target.value)} className="border rounded-lg px-3 py-2 text-sm bg-white font-semibold">
              {Object.keys(buildings[selectedBuilding] || {}).map((fl) => <option key={fl} value={fl}>{fl}</option>)}
            </select>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {((buildings[selectedBuilding] || {})[selectedFloor] || []).map((v: any) => (
              <div key={v.venue_id} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="text-xs font-mono text-slate-500">{v.venue_code} · {v.venue_type}</div>
                    <h3 className="text-base font-bold text-slate-900">{v.name}</h3>
                    <div className="text-xs text-slate-500">Capacity: {v.seating_capacity} {v.computer_capacity > 0 ? `(${v.computer_capacity} PCs)` : ""}</div>
                  </div>
                  <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${indicatorBadge(v.occupancy_indicator)}`}>{v.occupancy_indicator}</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-2">
                  <div className="bg-blue-600 h-2 rounded-full" style={{ width: `${v.utilization_pct}%` }} />
                </div>
                <div className="text-xs text-slate-600 flex justify-between">
                  <span>{v.occupied_sessions} sessions ({v.occupied_hours}h/wk)</span>
                  <span className="font-semibold">{v.utilization_pct}% utilized</span>
                </div>
                <div className="max-h-36 overflow-y-auto space-y-1 border-t pt-2">
                  {v.schedule.length === 0 ? (
                    <div className="text-xs text-slate-400 italic">No classes scheduled on this floor room.</div>
                  ) : (
                    v.schedule.map((s: any) => (
                      <div key={s.slot_id} className="text-[11px] bg-slate-50 p-1.5 rounded border border-slate-100">
                        <span className="font-bold">{s.day.slice(0, 3)} {s.start_time}-{s.end_time}</span> · {s.program} · {s.subject_code} ({s.faculty})
                      </div>
                    ))
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-3">
            <Building2 className="w-5 h-5 text-blue-700" />
            <select value={selectedVenue?.venue_id || ""} onChange={(e) => setSelectedVenueId(Number(e.target.value))} className="border rounded-lg px-3 py-2 text-sm font-semibold">
              {allVenues.map((v) => <option key={v.venue_id} value={v.venue_id}>{v.building} · {v.floor} · {v.venue_code} ({v.name})</option>)}
            </select>
          </div>
          {selectedVenue && (
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
                <tr><th className="p-3">Day</th><th className="p-3">Time</th><th className="p-3">Program</th><th className="p-3">Subject</th><th className="p-3">Batch</th><th className="p-3">Faculty</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {selectedVenue.schedule.length === 0 ? (
                  <tr><td colSpan={6} className="p-4 text-center text-slate-400">Venue is completely free.</td></tr>
                ) : (
                  selectedVenue.schedule.map((s: any) => (
                    <tr key={s.slot_id}>
                      <td className="p-3 font-semibold">{s.day}</td>
                      <td className="p-3">{s.start_time} - {s.end_time}</td>
                      <td className="p-3">{s.program}</td>
                      <td className="p-3">{s.subject_code} - {s.subject_name}</td>
                      <td className="p-3">{s.batch || "Full"}</td>
                      <td className="p-3">{s.faculty}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
