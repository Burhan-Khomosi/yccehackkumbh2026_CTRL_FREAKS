import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck, Lock, Mail } from "lucide-react";
import { getErrorMessage } from "../api/client";
import { fetchHealthApi } from "../api/erp";
import { homeRouteForRole, useAuth } from "../auth/AuthContext";
import { ErrorBox } from "../components/UI";

const DEMO_ACCOUNTS = [
  { role: "Student", email: "student@demo.local", hint: "Profile, portfolio, timetable, requests" },
  { role: "Mentor", email: "mentor@demo.local", hint: "Mentees, risk flags, meetings, action plans" },
  { role: "HOD", email: "hod@demo.local", hint: "CSE department overview, escalations, SLA" },
  { role: "Admin", email: "admin@demo.local", hint: "Engines, timetable repair, Judge Mode, audit" },
];

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("admin@demo.local");
  const [password, setPassword] = useState("Demo@12345");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dbStatus, setDbStatus] = useState<"checking" | "up" | "down">("checking");

  useEffect(() => {
    if (user) {
      navigate(homeRouteForRole(user.role), { replace: true });
    }
  }, [user, navigate]);

  useEffect(() => {
    fetchHealthApi()
      .then((h) => setDbStatus(h.database === "up" ? "up" : "down"))
      .catch(() => setDbStatus("down"));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const loggedIn = await login(email, password);
      navigate(homeRouteForRole(loggedIn.role), { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 p-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-slate-800 bg-white shadow-2xl md:grid-cols-5">
        <div className="flex flex-col justify-between bg-slate-900 p-8 text-slate-100 md:col-span-2">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 px-3 py-1 text-xs font-semibold text-indigo-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>YCCE HACKumbh 2026 · ED-04</span>
            </div>
            <h1 className="mt-4 text-2xl font-bold tracking-tight text-white">
              Student Development & Mentor-Mentee ERP
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              Deterministic mentor allocation, early-warning risk detection, conflict-free timetable repair, and strict 4-role RBAC backed by PostgreSQL.
            </p>
          </div>

          <div className="mt-8 space-y-3 border-t border-slate-800 pt-5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">PostgreSQL API Status</span>
              <span
                className={`rounded-full px-2.5 py-0.5 font-semibold ${
                  dbStatus === "up"
                    ? "bg-emerald-500/20 text-emerald-300"
                    : dbStatus === "down"
                      ? "bg-rose-500/20 text-rose-300"
                      : "bg-slate-700 text-slate-300"
                }`}
              >
                {dbStatus === "up" ? "Connected" : dbStatus === "down" ? "Offline" : "Checking..."}
              </span>
            </div>
            <div className="text-slate-500">Team CTRL_FREAKS</div>
          </div>
        </div>

        <div className="p-8 md:col-span-3">
          <h2 className="text-xl font-bold text-slate-900">Sign in to Campus ERP</h2>
          <p className="mt-1 text-sm text-slate-500">
            Access is verified and scoped server-side via JWT &amp; PostgreSQL.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && <ErrorBox message={error} />}

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Email
              </label>
              <div className="relative mt-1">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                  placeholder="name@demo.local"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Password
              </label>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div className="mt-7 border-t border-slate-200 pt-5">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Quick Demo Logins (password: <code className="text-slate-700">Demo@12345</code>)
            </div>
            <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword("Demo@12345");
                    setError(null);
                  }}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-left transition hover:border-indigo-300 hover:bg-indigo-50/50"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">{acc.role}</span>
                    <span className="text-[11px] text-indigo-600">{acc.email}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-500">{acc.hint}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
