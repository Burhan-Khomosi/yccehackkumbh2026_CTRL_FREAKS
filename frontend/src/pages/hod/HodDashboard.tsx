import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { downloadReport, getErrorMessage } from "../../api/client";
import {
  decideRequest,
  fetchAuditLogs,
  fetchEscalations,
  fetchGrievanceSla,
  fetchGrievances,
  fetchMentorLoads,
  fetchPlacements,
  fetchRequests,
  fetchRiskSummary,
  fetchSchedule,
  fetchStudents,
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
  EscalationItem,
  GrievanceItem,
  MentorLoad,
  RequestItem,
  RiskSummary,
  ScheduleEntry,
  StudentRecord,
} from "../../types";

export default function HodDashboard({ showScheduleOnly = false }: { showScheduleOnly?: boolean }) {
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [summary, setSummary] = useState<RiskSummary | null>(null);
  const [loads, setLoads] = useState<MentorLoad[]>([]);
  const [escalations, setEscalations] = useState<EscalationItem[]>([]);
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [grievances, setGrievances] = useState<GrievanceItem[]>([]);
  const [sla, setSla] = useState<{ open: number; overdue: number } | null>(null);
  const [placements, setPlacements] = useState<{ id: number; roll_no: string; student_name: string; company: string; status: string; package: number | null }[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [st, sum, ld, esc, req, grv, sl, pl, aud, tt] = await Promise.all([
        fetchStudents(),
        fetchRiskSummary(),
        fetchMentorLoads(),
        fetchEscalations(),
        fetchRequests(),
        fetchGrievances(),
        fetchGrievanceSla(),
        fetchPlacements(),
        fetchAuditLogs(),
        fetchSchedule(),
      ]);
      setStudents(st);
      setSummary(sum);
      setLoads(ld);
      setEscalations(esc);
      setRequests(req);
      setGrievances(grv);
      setSla({ open: sl.open, overdue: sl.overdue });
      setPlacements(pl);
      setAudit(aud);
      setSchedule(tt);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading) return <Spinner text="Loading department overview..." />;

  if (showScheduleOnly) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Department Timetable</h1>
        {error && <ErrorBox message={error} onRetry={load} />}
        <Card title="Department Classes" subtitle="Read-only department-scoped schedule">
          <TimetableGrid entries={schedule} />
        </Card>
      </div>
    );
  }

  const kindData = summary
    ? Object.entries(summary.by_kind).map(([name, count]) => ({ name, count }))
    : [];
  const mentorData = loads
    .filter((l) => l.capacity > 0)
    .map((l) => ({ name: l.name.replace(/^Prof\.\s+|^Dr\.\s+/, ""), load: l.load, capacity: l.capacity }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">HOD Department Overview</h1>
          <p className="text-sm text-slate-500">Scoped strictly to your department in PostgreSQL.</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => downloadReport("students", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Dept Students CSV</span>
          </button>
          <button
            onClick={() => downloadReport("risk", "pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Dept Risk PDF</span>
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {notice && <Banner tone="success" message={notice} />}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Dept Students" value={students.length} tone="indigo" />
        <StatCard label="At-Risk Students" value={summary?.at_risk_students ?? 0} tone="rose" />
        <StatCard label="Open Escalations" value={escalations.filter((e) => e.status !== "RESOLVED").length} tone="amber" />
        <StatCard label="Open Grievances" value={sla?.open ?? 0} hint={`${sla?.overdue ?? 0} overdue`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Department Risk Flags by Category">
          {kindData.length === 0 ? <EmptyState title="No chart data" /> : (
            <div className="h-56 w-full">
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
          )}
        </Card>

        <Card title="Department Mentor Load vs Capacity">
          {mentorData.length === 0 ? <EmptyState title="No mentors in department" /> : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={mentorData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="load" name="Assigned" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="capacity" name="Max Cap" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Escalations Inbox" subtitle="Mentor → HOD → Admin escalation chain">
          {escalations.length === 0 ? <EmptyState title="No escalations in department" /> : (
            <div className="space-y-2.5 text-xs">
              {escalations.map((e) => (
                <div key={e.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
                  <div>
                    <div className="font-semibold text-slate-800">{e.roll_no} · {e.student_name} ({e.from_role} → {e.to_role})</div>
                    <div className="text-slate-600">{e.reason}</div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge label={e.status} variant={severityVariant(e.status)} />
                    {e.status !== "RESOLVED" && (
                      <>
                        <button
                          onClick={async () => {
                            await updateEscalation(e.id, { status: "RESOLVED" });
                            setNotice("Escalation resolved.");
                            await load();
                          }}
                          className="rounded bg-emerald-600 px-2 py-1 font-semibold text-white"
                        >
                          Resolve
                        </button>
                        {e.to_role !== "ADMIN" && (
                          <button
                            onClick={async () => {
                              await updateEscalation(e.id, { escalate_to_admin: true });
                              setNotice("Escalated to Admin.");
                              await load();
                            }}
                            className="rounded bg-rose-600 px-2 py-1 font-semibold text-white"
                          >
                            To Admin
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Department Approvals & Grievances">
          <div className="space-y-2.5 text-xs">
            {requests.filter((r) => r.status === "PENDING").map((r) => (
              <div key={`r-${r.id}`} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5">
                <div>
                  <div className="font-semibold text-slate-800">{r.roll_no} · {r.type} Request</div>
                  <div className="text-slate-500">{r.details || "—"}</div>
                </div>
                <div className="flex gap-1.5">
                  <button
                    onClick={async () => {
                      await decideRequest(r.id, "APPROVED");
                      setNotice("Request approved.");
                      await load();
                    }}
                    className="rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white"
                  >
                    Approve
                  </button>
                  <button
                    onClick={async () => {
                      await decideRequest(r.id, "REJECTED");
                      setNotice("Request rejected.");
                      await load();
                    }}
                    className="rounded bg-rose-600 px-2.5 py-1 font-semibold text-white"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
            {grievances.map((g) => (
              <div key={`g-${g.id}`} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5">
                <div>
                  <div className="font-semibold text-slate-800">{g.roll_no} · {g.category}</div>
                  <div className="text-slate-600">{g.text}</div>
                </div>
                {g.status !== "RESOLVED" ? (
                  <button
                    onClick={async () => {
                      await updateGrievance(g.id, "RESOLVED");
                      setNotice("Grievance marked resolved.");
                      await load();
                    }}
                    className="rounded bg-indigo-600 px-2.5 py-1 font-semibold text-white"
                  >
                    Resolve
                  </button>
                ) : (
                  <Badge label="RESOLVED" variant="safe" />
                )}
              </div>
            ))}
            {requests.filter((r) => r.status === "PENDING").length === 0 && grievances.length === 0 && (
              <EmptyState title="No pending approvals or grievances" />
            )}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Department T&P Placement View" subtitle="Recent department student placement activity">
          {placements.length === 0 ? <EmptyState title="No placement records" /> : (
            <div className="max-h-64 space-y-2 overflow-y-auto text-xs">
              {placements.slice(0, 15).map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5">
                  <div>
                    <span className="font-semibold text-slate-800">{p.roll_no} · {p.student_name}</span>
                    <span className="text-slate-500"> · {p.company}</span>
                  </div>
                  <Badge label={p.status} variant={severityVariant(p.status)} />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Department Audit Trail" subtitle="Latest department-scoped activity">
          {audit.length === 0 ? <EmptyState title="No audit logs yet" /> : (
            <div className="max-h-64 space-y-1.5 overflow-y-auto font-mono text-[11px]">
              {audit.slice(0, 20).map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-2.5 py-1.5">
                  <span>{a.role} · {a.action} · {a.entity}#{a.entity_id ?? "-"}</span>
                  <span className="text-slate-400">{new Date(a.at).toLocaleTimeString()}</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
