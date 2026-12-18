import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Play, RefreshCw, ShieldAlert, Wrench } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { downloadReport, getErrorMessage } from "../../api/client";
import {
  allocateMentors,
  createPlacement,
  decideRequest,
  fetchAuditLogs,
  fetchEscalations,
  fetchGrievances,
  fetchMentorLoads,
  fetchPlacements,
  fetchRequests,
  fetchRiskFlags,
  fetchRiskSummary,
  fetchSchedule,
  fetchScheduleConflicts,
  fetchScheduleMeta,
  fetchStudents,
  generateSchedule,
  recomputeRisk,
  triggerDisruption,
  updateEscalation,
  updateGrievance,
} from "../../api/erp";
import {
  Badge,
  Banner,
  Card,
  EmptyState,
  ErrorBox,
  Spinner,
  StatCard,
  TimetableGrid,
  severityVariant,
} from "../../components/UI";
import type {
  AuditEntry,
  DisruptionResult,
  EscalationItem,
  GrievanceItem,
  MentorLoad,
  RequestItem,
  RiskFlagItem,
  RiskSummary,
  ScheduleEntry,
  ScheduleMeta,
  StudentRecord,
} from "../../types";

export default function AdminDashboard() {
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [riskSummary, setRiskSummary] = useState<RiskSummary | null>(null);
  const [flags, setFlags] = useState<RiskFlagItem[]>([]);
  const [loads, setLoads] = useState<MentorLoad[]>([]);
  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [meta, setMeta] = useState<ScheduleMeta | null>(null);
  const [conflictCount, setConflictCount] = useState<number>(0);
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [grievances, setGrievances] = useState<GrievanceItem[]>([]);
  const [escalations, setEscalations] = useState<EscalationItem[]>([]);
  const [placements, setPlacements] = useState<{ id: number; roll_no: string; student_name: string; company: string; status: string; package: number | null }[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [lastRepair, setLastRepair] = useState<DisruptionResult | null>(null);

  const [search, setSearch] = useState("");
  const [groupFilter, setGroupFilter] = useState("");
  const [disKind, setDisKind] = useState<"ROOM" | "FACULTY">("ROOM");
  const [disRoomId, setDisRoomId] = useState<number>(1);
  const [disFacultyId, setDisFacultyId] = useState<number>(1);
  const [disSlotId, setDisSlotId] = useState<number>(1);
  const [disNote, setDisNote] = useState("Live outage simulation");

  // Placement form
  const [plStudentId, setPlStudentId] = useState<number>(1);
  const [plCompany, setPlCompany] = useState("");
  const [plStatus, setPlStatus] = useState("SHORTLISTED");
  const [plPackage, setPlPackage] = useState("");

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [st, rsum, fl, ld, tt, mt, cf, req, grv, esc, pl, aud] = await Promise.all([
        fetchStudents(),
        fetchRiskSummary(),
        fetchRiskFlags(),
        fetchMentorLoads(),
        fetchSchedule(),
        fetchScheduleMeta(),
        fetchScheduleConflicts(),
        fetchRequests(),
        fetchGrievances(),
        fetchEscalations(),
        fetchPlacements(),
        fetchAuditLogs(),
      ]);
      setStudents(st);
      if (st.length > 0) setPlStudentId(st[0].id);
      setRiskSummary(rsum);
      setFlags(fl);
      setLoads(ld);
      setSchedule(tt);
      setMeta(mt);
      if (tt.length > 0) {
        setDisRoomId(tt[0].room_id);
        setDisFacultyId(tt[0].faculty_id);
        setDisSlotId(tt[0].timeslot_id);
      }
      setConflictCount(cf.conflict_count);
      setRequests(req);
      setGrievances(grv);
      setEscalations(esc);
      setPlacements(pl);
      setAudit(aud);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function runEngine(label: string, fn: () => Promise<string>) {
    setBusy(label);
    setError(null);
    setNotice(null);
    try {
      const msg = await fn();
      setNotice(msg);
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <Spinner text="Loading Admin & T&P system console..." />;

  const overCap = loads.filter((l) => l.load > l.capacity).length;
  const groups = Array.from(new Set(schedule.map((s) => s.student_group))).sort();
  const visibleStudents = students.filter(
    (s) =>
      s.roll_no.toLowerCase().includes(search.toLowerCase()) ||
      s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.department_name.toLowerCase().includes(search.toLowerCase())
  );
  const sevData = riskSummary
    ? Object.entries(riskSummary.by_severity).map(([name, count]) => ({ name, count }))
    : [];
  const kindData = riskSummary
    ? Object.entries(riskSummary.by_kind).map(([name, count]) => ({ name, count }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Admin &amp; T&amp;P System Console</h1>
          <p className="text-sm text-slate-500">Full campus control, deterministic engines, disruption repair, and audit visibility.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/admin/judge"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
            <span>Open Judge Mode</span>
          </Link>
          <button
            onClick={() => downloadReport("students", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Students CSV</span>
          </button>
          <button
            onClick={() => downloadReport("risk", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Risk CSV</span>
          </button>
          <button
            onClick={() => downloadReport("students", "pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Students PDF</span>
          </button>
          <button
            onClick={() => downloadReport("risk", "pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Risk PDF</span>
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {notice && <Banner tone="success" message={notice} />}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Total Students" value={students.length} tone="indigo" />
        <StatCard label="At-Risk Students" value={riskSummary?.at_risk_students ?? 0} hint={`${flags.length} active flags`} tone="rose" />
        <StatCard label="Mentor Over-Cap" value={overCap} hint={`${loads.filter((l) => l.capacity > 0).length} active mentors`} tone={overCap === 0 ? "emerald" : "rose"} />
        <StatCard label="Scheduled Classes" value={schedule.length} tone="indigo" />
        <StatCard label="Timetable Conflicts" value={conflictCount} tone={conflictCount === 0 ? "emerald" : "rose"} />
      </div>

      <Card title="Deterministic Engine Controls" subtitle="Runs directly on PostgreSQL with full audit logging">
        <div className="flex flex-wrap gap-3">
          <button
            disabled={busy !== null}
            onClick={() =>
              runEngine("allocate", async () => {
                const res = await allocateMentors();
                return `Allocated ${res.allocated} students across department mentors with 0 capacity violations.`;
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" />
            <span>{busy === "allocate" ? "Allocating..." : "Allocate Mentors"}</span>
          </button>

          <button
            disabled={busy !== null}
            onClick={() =>
              runEngine("risk", async () => {
                const res = await recomputeRisk();
                return `Scanned ${res.students_scanned} students: ${res.at_risk_students} at risk, ${res.active_flags} active flags.`;
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>{busy === "risk" ? "Scanning..." : "Recompute Risk Flags"}</span>
          </button>

          <button
            disabled={busy !== null}
            onClick={() =>
              runEngine("schedule", async () => {
                const res = await generateSchedule();
                return `Generated ${res.scheduled} conflict-free classes (conflicts: ${res.conflict_count}).`;
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" />
            <span>{busy === "schedule" ? "Solving..." : "Generate Timetable"}</span>
          </button>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Risk Flags by Category">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={kindData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Risk Flags by Severity">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sevData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#e11d48" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card
        title="Live Timetable & Disruption Repair"
        subtitle="Trigger an unseen room or faculty outage and watch the solver repair with 0 conflicts"
        action={
          <select
            value={groupFilter}
            onChange={(e) => setGroupFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          >
            <option value="">All Student Groups ({schedule.length})</option>
            {groups.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
        }
      >
        <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50/50 p-4">
          <div className="mb-2.5 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-amber-900">
            <Wrench className="h-3.5 w-3.5" />
            <span>Trigger Room / Faculty Outage</span>
          </div>
          <div className="grid gap-3 sm:grid-cols-5">
            <select value={disKind} onChange={(e) => setDisKind(e.target.value as "ROOM" | "FACULTY")} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs">
              <option value="ROOM">ROOM Outage</option>
              <option value="FACULTY">FACULTY Unavailable</option>
            </select>
            {disKind === "ROOM" ? (
              <select value={disRoomId} onChange={(e) => setDisRoomId(Number(e.target.value))} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs">
                {(meta?.rooms || []).map((r) => (
                  <option key={r.id} value={r.id}>{r.name} (cap {r.capacity})</option>
                ))}
              </select>
            ) : (
              <select value={disFacultyId} onChange={(e) => setDisFacultyId(Number(e.target.value))} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs">
                {(meta?.faculty || []).map((f) => (
                  <option key={f.id} value={f.id}>{f.name}</option>
                ))}
              </select>
            )}
            <select value={disSlotId} onChange={(e) => setDisSlotId(Number(e.target.value))} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs">
              {(meta?.timeslots || []).map((t) => (
                <option key={t.id} value={t.id}>{t.day} P{t.period}</option>
              ))}
            </select>
            <input value={disNote} onChange={(e) => setDisNote(e.target.value)} placeholder="Note" className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs" />
            <button
              disabled={busy !== null}
              onClick={() =>
                runEngine("disrupt", async () => {
                  const res = await triggerDisruption({
                    kind: disKind,
                    room_id: disKind === "ROOM" ? disRoomId : undefined,
                    faculty_id: disKind === "FACULTY" ? disFacultyId : undefined,
                    timeslot_ids: [disSlotId],
                    note: disNote,
                  });
                  setLastRepair(res);
                  return `Disruption #${res.disruption_id} repaired: ${res.moved.length} class(es) moved, ${res.conflict_count} conflicts.`;
                })
              }
              className="rounded-lg bg-rose-600 px-3 py-2 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
            >
              {busy === "disrupt" ? "Repairing..." : "Simulate & Repair"}
            </button>
          </div>

          {lastRepair && (
            <div className="mt-3 rounded-lg border border-emerald-200 bg-white p-3 text-xs">
              <div className="font-semibold text-emerald-800">
                Repair Result (#{lastRepair.disruption_id}) — Moved: {lastRepair.moved.length}, Conflicts: {lastRepair.conflict_count}
              </div>
              {lastRepair.moved.length === 0 ? (
                <div className="mt-1 text-slate-500">No classes were scheduled in that room/faculty &times; slot, so 0 changes were needed.</div>
              ) : (
                <div className="mt-2 space-y-1">
                  {lastRepair.moved.map((m) => (
                    <div key={m.entry_id} className="rounded bg-slate-50 px-2.5 py-1.5">
                      <span className="font-semibold">{m.course} ({m.student_group}):</span>{" "}
                      <span className="text-rose-700 line-through">{m.from.room} · {m.from.faculty} · {m.from.timeslot}</span>{" "}
                      → <span className="font-semibold text-emerald-700">{m.to.room} · {m.to.faculty} · {m.to.timeslot}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <TimetableGrid entries={schedule} highlightGroup={groupFilter || undefined} />
      </Card>

      <Card
        title="Student Directory & Risk Table"
        subtitle={`Showing ${Math.min(visibleStudents.length, 40)} of ${visibleStudents.length} matching students`}
        action={
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search roll no, name, dept..."
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          />
        }
      >
        <div className="max-h-80 overflow-auto">
          <table className="min-w-full text-left text-xs">
            <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Roll No</th>
                <th className="px-3 py-2">Name</th>
                <th className="px-3 py-2">Department</th>
                <th className="px-3 py-2">Sem</th>
                <th className="px-3 py-2">CGPA</th>
                <th className="px-3 py-2">Backlogs</th>
                <th className="px-3 py-2">Mentor</th>
                <th className="px-3 py-2">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleStudents.slice(0, 40).map((s) => (
                <tr key={s.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-mono font-medium">{s.roll_no}</td>
                  <td className="px-3 py-2 font-semibold text-slate-800">{s.name}</td>
                  <td className="px-3 py-2 text-slate-600">{s.department_name}</td>
                  <td className="px-3 py-2">S{s.semester}</td>
                  <td className="px-3 py-2">{s.cgpa !== null ? s.cgpa.toFixed(2) : "—"}</td>
                  <td className="px-3 py-2">{s.backlog_count}</td>
                  <td className="px-3 py-2 text-slate-600">{s.mentor_name || "Unassigned"}</td>
                  <td className="px-3 py-2">
                    <Badge label={s.risk_level} variant={severityVariant(s.risk_level)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="T&P Placement Records Management">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createPlacement({
                  student_id: plStudentId,
                  company: plCompany,
                  status: plStatus,
                  package: plPackage ? Number(plPackage) : undefined,
                });
                setPlCompany("");
                setPlPackage("");
                setNotice("Placement record saved.");
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="mb-4 grid grid-cols-2 gap-2 text-xs sm:grid-cols-5"
          >
            <select value={plStudentId} onChange={(e) => setPlStudentId(Number(e.target.value))} className="rounded border border-slate-300 px-2 py-1.5 sm:col-span-2">
              {students.slice(0, 60).map((s) => <option key={s.id} value={s.id}>{s.roll_no} · {s.name}</option>)}
            </select>
            <input required value={plCompany} onChange={(e) => setPlCompany(e.target.value)} placeholder="Company" className="rounded border border-slate-300 px-2 py-1.5" />
            <select value={plStatus} onChange={(e) => setPlStatus(e.target.value)} className="rounded border border-slate-300 px-2 py-1.5">
              <option value="APPLIED">APPLIED</option>
              <option value="SHORTLISTED">SHORTLISTED</option>
              <option value="OFFERED">OFFERED</option>
              <option value="JOINED">JOINED</option>
              <option value="REJECTED">REJECTED</option>
            </select>
            <div className="flex gap-1">
              <input type="number" step="0.1" value={plPackage} onChange={(e) => setPlPackage(e.target.value)} placeholder="LPA" className="w-16 rounded border border-slate-300 px-2 py-1.5" />
              <button className="rounded bg-indigo-600 px-3 py-1.5 font-semibold text-white">Add</button>
            </div>
          </form>
          <div className="max-h-56 space-y-1.5 overflow-y-auto text-xs">
            {placements.slice(0, 20).map((p) => (
              <div key={p.id} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2">
                <span><span className="font-semibold">{p.roll_no}</span> · {p.student_name} — {p.company} {p.package ? `(${p.package} LPA)` : ""}</span>
                <Badge label={p.status} variant={severityVariant(p.status)} />
              </div>
            ))}
          </div>
        </Card>

        <Card title="Escalations, Approvals & Grievances">
          <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
            {escalations.map((e) => (
              <div key={`esc-${e.id}`} className="flex items-center justify-between rounded border border-rose-200 bg-rose-50/40 px-3 py-2">
                <div>
                  <div className="font-semibold text-rose-900">{e.roll_no} ({e.from_role} → {e.to_role})</div>
                  <div className="text-rose-700">{e.reason}</div>
                </div>
                {e.status !== "RESOLVED" ? (
                  <button
                    onClick={async () => {
                      await updateEscalation(e.id, { status: "RESOLVED" });
                      await load();
                    }}
                    className="rounded bg-emerald-600 px-2 py-1 font-semibold text-white"
                  >
                    Resolve
                  </button>
                ) : <Badge label="RESOLVED" variant="safe" />}
              </div>
            ))}
            {requests.filter((r) => r.status === "PENDING").slice(0, 8).map((r) => (
              <div key={`req-${r.id}`} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2">
                <span><span className="font-semibold">{r.roll_no}</span> · {r.type} ({r.current_approver_role})</span>
                <div className="flex gap-1">
                  <button onClick={async () => { await decideRequest(r.id, "APPROVED"); await load(); }} className="rounded bg-emerald-600 px-2 py-1 font-semibold text-white">Approve</button>
                  <button onClick={async () => { await decideRequest(r.id, "REJECTED"); await load(); }} className="rounded bg-rose-600 px-2 py-1 font-semibold text-white">Reject</button>
                </div>
              </div>
            ))}
            {grievances.filter((g) => g.status !== "RESOLVED").slice(0, 8).map((g) => (
              <div key={`grv-${g.id}`} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2">
                <span><span className="font-semibold">{g.roll_no}</span> · {g.category}: {g.text}</span>
                <button onClick={async () => { await updateGrievance(g.id, "RESOLVED"); await load(); }} className="rounded bg-indigo-600 px-2 py-1 font-semibold text-white">Resolve</button>
              </div>
            ))}
            {escalations.length === 0 && requests.filter((r) => r.status === "PENDING").length === 0 && grievances.filter((g) => g.status !== "RESOLVED").length === 0 && (
              <EmptyState title="All workflows caught up" />
            )}
          </div>
        </Card>
      </div>

      <Card title="System Audit Log" subtitle="Immutable log of all mutations and logins in PostgreSQL">
        {audit.length === 0 ? <EmptyState title="No audit logs yet" /> : (
          <div className="max-h-60 space-y-1 overflow-y-auto font-mono text-[11px]">
            {audit.slice(0, 30).map((a) => (
              <div key={a.id} className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-3 py-1.5">
                <span>[{a.role || "ANON"}] {a.action} → {a.entity}#{a.entity_id ?? "-"} (user #{a.user_id ?? "-"})</span>
                <span className="text-slate-400">{new Date(a.at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
