import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { downloadReport, getErrorMessage } from "../../api/client";
import {
  createActionPlan,
  createEscalation,
  createMeeting,
  decideRequest,
  fetchActionPlans,
  fetchEscalations,
  fetchGrievances,
  fetchMeetings,
  fetchRequests,
  fetchRiskFlags,
  fetchSchedule,
  fetchStudents,
  updateActionPlan,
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
  ActionPlanItem,
  EscalationItem,
  GrievanceItem,
  MeetingItem,
  RequestItem,
  RiskFlagItem,
  ScheduleEntry,
  StudentRecord,
} from "../../types";

export default function MentorDashboard({ showScheduleOnly = false }: { showScheduleOnly?: boolean }) {
  const [mentees, setMentees] = useState<StudentRecord[]>([]);
  const [flags, setFlags] = useState<RiskFlagItem[]>([]);
  const [meetings, setMeetings] = useState<MeetingItem[]>([]);
  const [plans, setPlans] = useState<ActionPlanItem[]>([]);
  const [escalations, setEscalations] = useState<EscalationItem[]>([]);
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [grievances, setGrievances] = useState<GrievanceItem[]>([]);
  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [selectedStudentId, setSelectedStudentId] = useState<number>(0);
  const [meetNotes, setMeetNotes] = useState("");
  const [meetItems, setMeetItems] = useState("Weekly attendance check-in");
  const [planText, setPlanText] = useState("");
  const [escReason, setEscReason] = useState("");

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [st, fl, mt, ap, esc, req, grv, tt] = await Promise.all([
        fetchStudents(),
        fetchRiskFlags(),
        fetchMeetings(),
        fetchActionPlans(),
        fetchEscalations(),
        fetchRequests(),
        fetchGrievances(),
        fetchSchedule(),
      ]);
      setMentees(st);
      if (st.length > 0 && !selectedStudentId) setSelectedStudentId(st[0].id);
      setFlags(fl);
      setMeetings(mt);
      setPlans(ap);
      setEscalations(esc);
      setRequests(req);
      setGrievances(grv);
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

  if (loading) return <Spinner text="Loading mentor console..." />;

  if (showScheduleOnly) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-bold text-slate-900">My Teaching Schedule</h1>
        {error && <ErrorBox message={error} onRetry={load} />}
        <Card title="Assigned Classes" subtitle="Scoped strictly to your faculty profile">
          <TimetableGrid entries={schedule} />
        </Card>
      </div>
    );
  }

  const atRiskCount = mentees.filter((m) => m.at_risk).length;
  const pendingReqs = requests.filter((r) => r.status === "PENDING");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Faculty Mentor Console</h1>
          <p className="text-sm text-slate-500">Scoped strictly to your assigned mentees in PostgreSQL.</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => downloadReport("students", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Mentees CSV</span>
          </button>
          <button
            onClick={() => downloadReport("risk", "pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Mentee Risk PDF</span>
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {notice && <Banner tone="success" message={notice} />}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Assigned Mentees" value={mentees.length} tone="indigo" />
        <StatCard label="At-Risk Mentees" value={atRiskCount} tone={atRiskCount > 0 ? "rose" : "emerald"} />
        <StatCard label="Open Risk Flags" value={flags.length} tone="amber" />
        <StatCard label="Pending Approvals" value={pendingReqs.length} />
      </div>

      <Card title="My Assigned Mentees" subtitle="Click any mentee to select them for meeting logs, action plans, or escalation">
        {mentees.length === 0 ? <EmptyState title="No mentees assigned yet" /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2.5">Roll No</th>
                  <th className="px-3 py-2.5">Name</th>
                  <th className="px-3 py-2.5">Sem</th>
                  <th className="px-3 py-2.5">CGPA</th>
                  <th className="px-3 py-2.5">Backlogs</th>
                  <th className="px-3 py-2.5">Risk</th>
                  <th className="px-3 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {mentees.map((m) => (
                  <tr key={m.id} className={selectedStudentId === m.id ? "bg-indigo-50/50" : "hover:bg-slate-50"}>
                    <td className="px-3 py-2 font-mono font-medium">{m.roll_no}</td>
                    <td className="px-3 py-2 font-semibold text-slate-800">{m.name}</td>
                    <td className="px-3 py-2">S{m.semester}</td>
                    <td className="px-3 py-2">{m.cgpa !== null ? m.cgpa.toFixed(2) : "—"}</td>
                    <td className="px-3 py-2">{m.backlog_count}</td>
                    <td className="px-3 py-2">
                      <Badge label={m.risk_level} variant={severityVariant(m.risk_level)} />
                    </td>
                    <td className="px-3 py-2">
                      <button
                        onClick={() => setSelectedStudentId(m.id)}
                        className="text-xs font-semibold text-indigo-600 hover:underline"
                      >
                        Select
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Log Mentor Meeting">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createMeeting({
                  student_id: selectedStudentId,
                  date: new Date().toISOString().slice(0, 10),
                  notes: meetNotes,
                  action_items: meetItems.split(",").map((x) => x.trim()).filter(Boolean),
                });
                setMeetNotes("");
                setNotice("Mentor meeting logged.");
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="space-y-3"
          >
            <select value={selectedStudentId} onChange={(e) => setSelectedStudentId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
              {mentees.map((m) => <option key={m.id} value={m.id}>{m.roll_no} · {m.name}</option>)}
            </select>
            <textarea required value={meetNotes} onChange={(e) => setMeetNotes(e.target.value)} rows={2} placeholder="Discussion notes..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
            <input value={meetItems} onChange={(e) => setMeetItems(e.target.value)} placeholder="Comma-separated action items" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
            <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Save Meeting Log</button>
          </form>
        </Card>

        <Card title="Create Action Plan">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createActionPlan({ student_id: selectedStudentId, text: planText });
                setPlanText("");
                setNotice("Action plan assigned to mentee.");
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="space-y-3"
          >
            <select value={selectedStudentId} onChange={(e) => setSelectedStudentId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
              {mentees.map((m) => <option key={m.id} value={m.id}>{m.roll_no} · {m.name}</option>)}
            </select>
            <textarea required minLength={3} value={planText} onChange={(e) => setPlanText(e.target.value)} rows={3} placeholder="Corrective action item..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
            <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Assign Action Plan</button>
          </form>
        </Card>

        <Card title="Escalate Mentee to HOD">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createEscalation({ student_id: selectedStudentId, reason: escReason });
                setEscReason("");
                setNotice("Escalation sent to HOD.");
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="space-y-3"
          >
            <select value={selectedStudentId} onChange={(e) => setSelectedStudentId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
              {mentees.map((m) => <option key={m.id} value={m.id}>{m.roll_no} · {m.name}</option>)}
            </select>
            <textarea required minLength={3} value={escReason} onChange={(e) => setEscReason(e.target.value)} rows={3} placeholder="Reason for escalation to HOD..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
            <button className="w-full rounded-lg bg-rose-600 py-2 text-xs font-semibold text-white hover:bg-rose-700">Escalate to HOD</button>
          </form>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Open Mentee Risk Flags">
          {flags.length === 0 ? <EmptyState title="No active flags among your mentees" /> : (
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {flags.map((f) => (
                <div key={f.id} className="flex items-start justify-between gap-2 rounded-lg border border-slate-200 p-2.5 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{f.roll_no} · {f.student_name} ({f.kind})</div>
                    <div className="text-slate-600">{f.reason}</div>
                  </div>
                  <Badge label={f.severity} variant={severityVariant(f.severity)} />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Action Plans & Escalations">
          <div className="space-y-2.5 text-xs">
            {plans.slice(0, 6).map((ap) => (
              <div key={ap.id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5">
                <div>
                  <div className="font-semibold text-slate-800">{ap.roll_no} · {ap.student_name}</div>
                  <div className="text-slate-600">{ap.text}</div>
                </div>
                <select
                  value={ap.status}
                  onChange={async (e) => {
                    try {
                      await updateActionPlan(ap.id, e.target.value);
                      await load();
                    } catch (err) {
                      setError(getErrorMessage(err));
                    }
                  }}
                  className="rounded border border-slate-300 px-2 py-1 text-[11px]"
                >
                  <option value="OPEN">OPEN</option>
                  <option value="IN_PROGRESS">IN_PROGRESS</option>
                  <option value="DONE">DONE</option>
                  <option value="CANCELLED">CANCELLED</option>
                </select>
              </div>
            ))}
            {escalations.map((esc) => (
              <div key={`e-${esc.id}`} className="flex items-center justify-between rounded-lg border border-rose-200 bg-rose-50/50 p-2.5">
                <div>
                  <div className="font-semibold text-rose-900">Escalated: {esc.roll_no} → {esc.to_role}</div>
                  <div className="text-rose-700">{esc.reason}</div>
                </div>
                <Badge label={esc.status} variant={severityVariant(esc.status)} />
              </div>
            ))}
            {plans.length === 0 && escalations.length === 0 && <EmptyState title="No action plans or escalations yet" />}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Mentee Leave / Medical Requests">
          {requests.length === 0 ? <EmptyState title="No requests from mentees" /> : (
            <div className="space-y-2.5 text-xs">
              {requests.map((r) => (
                <div key={r.id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5">
                  <div>
                    <div className="font-semibold text-slate-800">{r.roll_no} · {r.student_name} ({r.type})</div>
                    <div className="text-slate-500">{r.details || "—"}</div>
                  </div>
                  {r.status === "PENDING" && r.current_approver_role === "MENTOR" ? (
                    <div className="flex gap-1.5">
                      <button
                        onClick={async () => {
                          await decideRequest(r.id, "APPROVED");
                          await load();
                        }}
                        className="rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white"
                      >
                        Approve
                      </button>
                      <button
                        onClick={async () => {
                          await decideRequest(r.id, "REJECTED");
                          await load();
                        }}
                        className="rounded bg-rose-600 px-2.5 py-1 font-semibold text-white"
                      >
                        Reject
                      </button>
                    </div>
                  ) : (
                    <Badge label={r.status} variant={severityVariant(r.status)} />
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Mentee Grievances">
          {grievances.length === 0 ? <EmptyState title="No mentee grievances" /> : (
            <div className="space-y-2.5 text-xs">
              {grievances.map((g) => (
                <div key={g.id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5">
                  <div>
                    <div className="font-semibold text-slate-800">{g.roll_no} · {g.category}</div>
                    <div className="text-slate-600">{g.text}</div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge label={g.status} variant={severityVariant(g.status)} />
                    {g.status !== "RESOLVED" && (
                      <button
                        onClick={async () => {
                          await updateGrievance(g.id, "ESCALATED");
                          await load();
                        }}
                        className="rounded border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-semibold text-amber-800"
                      >
                        Escalate
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
