import React, { useEffect, useState } from "react";
import { Building2, Layers, ShieldAlert } from "lucide-react";
import api from "../api";

export function VenuesManagementPage() {
  const [venues, setVenues] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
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
    sharing_permitted: true,
    status: "Available",
  });

  const load = () => {
    api.get("/master/venues").then((r) => setVenues(r.data));
    api.get("/master/departments").then((r) => setDepts(r.data));
  };
  useEffect(() => { load(); }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/master/venues", {
      ...form,
      department_id: form.department_id ? Number(form.department_id) : null,
    });
    setForm({ ...form, venue_code: "", name: "" });
    load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Classroom & Laboratory Management</h1>
      <form onSubmit={add} className="bg-white p-4 rounded-xl border border-slate-200 grid md:grid-cols-5 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Venue ID / Code</label>
          <input value={form.venue_code} onChange={(e) => setForm({ ...form, venue_code: e.target.value })} placeholder="A-401" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Room Name</label>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Room 401" className="w-full border rounded-lg px-3 py-2 text-sm" required />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Building & Floor</label>
          <div className="flex gap-1">
            <input value={form.building} onChange={(e) => setForm({ ...form, building: e.target.value })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" />
            <input value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} className="w-1/2 border rounded-lg px-2 py-2 text-sm" />
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Type & Capacity</label>
          <div className="flex gap-1">
            <select value={form.venue_type} onChange={(e) => setForm({ ...form, venue_type: e.target.value })} className="w-2/3 border rounded-lg px-2 py-2 text-sm">
              <option value="Classroom">Classroom</option>
              <option value="Computer Laboratory">Computer Lab</option>
              <option value="Specialized Laboratory">Specialized Lab</option>
            </select>
            <input type="number" value={form.seating_capacity} onChange={(e) => setForm({ ...form, seating_capacity: Number(e.target.value), computer_capacity: form.venue_type.includes("Lab") ? Number(e.target.value) : 0 })} className="w-1/3 border rounded-lg px-2 py-2 text-sm" />
          </div>
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-lg text-sm font-semibold">Add Venue</button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="p-3">Code</th><th className="p-3">Name</th><th className="p-3">Building / Floor</th>
              <th className="p-3">Type</th><th className="p-3">Seating / PCs</th><th className="p-3">Department</th><th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {venues.map((v) => (
              <tr key={v.id}>
                <td className="p-3 font-mono text-xs font-bold">{v.venue_code}</td>
                <td className="p-3 font-semibold">{v.name}</td>
                <td className="p-3 text-slate-600">{v.building} · {v.floor}</td>
                <td className="p-3">{v.venue_type}</td>
                <td className="p-3">{v.seating_capacity} seats {v.computer_capacity > 0 ? `/ ${v.computer_capacity} PCs` : ""}</td>
                <td className="p-3 text-xs">{v.department_name}</td>
                <td className="p-3"><span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${v.status === "Available" ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800"}`}>{v.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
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
