import React, { useState } from "react";
import { GraduationCap, Lock, ShieldCheck, User as UserIcon } from "lucide-react";
import api from "../api";
import { UserInfo } from "../types";

interface Props {
  onLogin: (token: string, user: UserInfo) => void;
}

const QUICK_ROLES = [
  { label: "Super Admin", username: "admin", pass: "admin123", desc: "Full university access" },
  { label: "HOD (CA)", username: "hod_ca", pass: "hod123", desc: "Computer Applications" },
  { label: "HOD (CS)", username: "hod_cs", pass: "hod123", desc: "Computer Science" },
  { label: "Coordinator", username: "coordinator", pass: "coord123", desc: "Upload, Generate & Edit" },
  { label: "Faculty", username: "aarav", pass: "faculty123", desc: "View own timetable" },
];

export default function LoginPage({ onLogin }: Props) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const form = new URLSearchParams();
      form.append("username", username);
      form.append("password", password);
      const res = await api.post("/auth/login", form, {
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });
      onLogin(res.data.access_token, res.data.user);
    } catch (err: any) {
      if (!err.response || err.response.status >= 502) {
        setError("Cannot reach backend API server. If hosted on Render free tier, it may be waking up (wait 20–30s and retry).");
      } else {
        setError(err.response?.data?.detail || "Login failed");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 flex items-center justify-center p-6">
      <div className="max-w-4xl w-full grid md:grid-cols-2 bg-white rounded-2xl shadow-2xl overflow-hidden">
        <div className="bg-blue-900 text-white p-8 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2.5 bg-blue-700 rounded-xl">
                <GraduationCap className="w-7 h-7" />
              </div>
              <div>
                <h1 className="text-xl font-bold leading-tight">University Timetable Portal</h1>
                <p className="text-xs text-blue-200">Automated Scheduling & Resource Optimization</p>
              </div>
            </div>
            <p className="text-sm text-blue-100 leading-relaxed mb-6">
              Constraint-based scheduling powered by Google OR-Tools CP-SAT across Computer Applications and Computer Science.
            </p>
            <div className="space-y-2 text-xs text-blue-200">
              <div className="flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-emerald-400" /> Cross-department conflict prevention</div>
              <div className="flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-emerald-400" /> Full-Time (1.0) & Part-Time (0.5) workload balancing</div>
              <div className="flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-emerald-400" /> Excel / Google Sheets & prescribed template export</div>
            </div>
          </div>

          <div className="mt-8 pt-6 border-t border-blue-800">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-300 mb-2">Role Accounts (Click to Fill)</p>
            <div className="grid grid-cols-2 gap-2">
              {QUICK_ROLES.map((r) => (
                <button
                  key={r.username}
                  type="button"
                  onClick={() => {
                    setUsername(r.username);
                    setPassword(r.pass);
                  }}
                  className="text-left p-2 rounded-lg bg-blue-800/60 hover:bg-blue-700 transition border border-blue-700/50"
                >
                  <div className="text-xs font-semibold text-white">{r.label}</div>
                  <div className="text-[11px] text-blue-200 truncate">{r.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="p-8 flex flex-col justify-center">
          <h2 className="text-2xl font-bold text-slate-900 mb-1">Sign in to Portal</h2>
          <p className="text-sm text-slate-500 mb-6">Enter your university administrator, coordinator, or faculty credentials.</p>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Username</label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full pl-10 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-600 outline-none"
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-600 outline-none"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-blue-700 hover:bg-blue-800 text-white font-semibold rounded-lg text-sm transition disabled:opacity-50"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
