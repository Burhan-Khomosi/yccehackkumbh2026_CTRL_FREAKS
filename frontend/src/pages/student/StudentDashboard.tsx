import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download } from "lucide-react";
import { downloadReport, getErrorMessage } from "../../api/client";
import {
  fetchActionPlans,
  fetchMeetings,
  fetchPlacementReadiness,
  fetchSchedule,
  fetchStudent,
  fetchStudentSummary,
} from "../../api/erp";
import { useAuth } from "../../auth/AuthContext";
import {
  Badge,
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
  MeetingItem,
  ScheduleEntry,
  StudentRecord,
  StudentSummary,
} from "../../types";

export default function StudentDashboard() {
  const { user } = useAuth();
  const [student, setStudent] = useState<StudentRecord | null>(null);
  const [summary, setSummary] = useState<StudentSummary | null>(null);
  const [readiness, setReadiness] = useState<{
    score: number;
    label: string;
    components: Record<string, number>;
    suggestions: string[];
  } | null>(null);
  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [meetings, setMeetings] = useState<MeetingItem[]>([]);
  const [actionPlans, setActionPlans] = useState<ActionPlanItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (!user?.student_id) {
      setError("Student profile is not linked to this account.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [st, sum, rd, tt, mt, ap] = await Promise.all([
        fetchStudent(user.student_id),
        fetchStudentSummary(user.student_id),
        fetchPlacementReadiness(user.student_id),
        fetchSchedule(),
        fetchMeetings(),
        fetchActionPlans(),
      ]);
      setStudent(st);
      setSummary(sum);
      setReadiness(rd);
      setSchedule(tt);
      setMeetings(mt);
      setActionPlans(ap);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [user?.student_id]);

  if (loading) return <Spinner text="Loading student dashboard..." />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  if (!student || !summary) return <EmptyState title="No student profile found" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Welcome, {student.name} ({student.roll_no})
          </h1>
          <p className="text-sm text-slate-500">
            {student.department_name} · Semester {student.semester} · Section {student.section} · Mentor:{" "}
            <span className="font-medium text-slate-700">{student.mentor_name || "Unassigned"}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadReport("students", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>My Record CSV</span>
          </button>
          <button
            onClick={() => downloadReport("risk", "pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Risk Summary PDF</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard
          label="Risk Status"
          value={summary.risk_level}
          hint={summary.at_risk ? "Action required" : "Monitoring normal"}
          tone={summary.at_risk ? "rose" : "emerald"}
        />
        <StatCard
          label="Attendance"
          value={summary.attendance_pct !== null ? `${summary.attendance_pct}%` : "N/A"}
          hint="Minimum target: 75%"
          tone={summary.attendance_pct !== null && summary.attendance_pct < 75 ? "amber" : "indigo"}
        />
        <StatCard
          label="CGPA"
          value={student.cgpa !== null ? student.cgpa.toFixed(2) : "Sem 1"}
          hint={student.prev_cgpa !== null ? `Prev: ${student.prev_cgpa.toFixed(2)}` : "First semester"}
        />
        <StatCard
          label="Active Backlogs"
          value={student.backlog_count}
          tone={student.backlog_count >= 2 ? "amber" : "slate"}
        />
        <StatCard
          label="Readiness Score"
          value={readiness ? `${readiness.score}/100` : "—"}
          hint={`${summary.club_credits} club credits`}
          tone="indigo"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card
          title="Early-Warning Risk Flags"
          subtitle="Deterministic rule-based evaluation (no ML black-box)"
          action={<Badge label={`${summary.risk_flags.length} active`} variant={summary.at_risk ? "high" : "safe"} />}
        >
          {summary.risk_flags.length === 0 ? (
            <EmptyState title="No active risk flags" detail="All academic thresholds are currently healthy." />
          ) : (
            <div className="space-y-2.5">
              {summary.risk_flags.map((f, idx) => (
                <div key={idx} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div>
                    <div className="text-xs font-bold text-slate-800">{f.kind}</div>
                    <div className="mt-0.5 text-xs text-slate-600">{f.reason}</div>
                  </div>
                  <Badge label={f.severity} variant={severityVariant(f.severity)} />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Holistic Development & Placement Readiness"
          subtitle={readiness?.label}
          action={
            <Link to="/student/development" className="text-xs font-semibold text-indigo-600 hover:underline">
              Manage Portfolio →
            </Link>
          }
        >
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div className="rounded-lg bg-slate-50 p-3 text-center">
              <div className="text-lg font-bold text-slate-900">{summary.skills_count}</div>
              <div className="text-slate-500">Skills</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 text-center">
              <div className="text-lg font-bold text-slate-900">{summary.certifications_count}</div>
              <div className="text-slate-500">Certifications</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 text-center">
              <div className="text-lg font-bold text-slate-900">{summary.projects_count}</div>
              <div className="text-slate-500">Projects</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 text-center">
              <div className="text-lg font-bold text-slate-900">{summary.internships_count}</div>
              <div className="text-slate-500">Internships</div>
            </div>
          </div>

          {readiness && readiness.suggestions.length > 0 && (
            <div className="mt-4 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3 text-xs text-indigo-900">
              <div className="font-semibold">Next Checklist Recommendations:</div>
              <ul className="mt-1 list-disc pl-4">
                {readiness.suggestions.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            </div>
          )}
        </Card>
      </div>

      <Card title="My Weekly Timetable" subtitle="Scoped to your department, semester, and section">
        <TimetableGrid entries={schedule} />
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Mentor Meetings" subtitle="Logged sessions with your assigned faculty mentor">
          {meetings.length === 0 ? (
            <EmptyState title="No mentor meetings recorded yet" />
          ) : (
            <div className="space-y-3">
              {meetings.slice(0, 5).map((m) => (
                <div key={m.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                  <div className="flex items-center justify-between font-semibold text-slate-800">
                    <span>{m.mentor_name}</span>
                    <span className="text-slate-500">{m.date}</span>
                  </div>
                  {m.notes && <p className="mt-1 text-slate-600">{m.notes}</p>}
                  {m.action_items.length > 0 && (
                    <ul className="mt-1.5 list-disc pl-4 text-slate-500">
                      {m.action_items.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Mentor Action Plans" subtitle="Follow-up targets assigned by your mentor">
          {actionPlans.length === 0 ? (
            <EmptyState title="No active action plans" />
          ) : (
            <div className="space-y-2.5">
              {actionPlans.map((ap) => (
                <div key={ap.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 text-xs">
                  <div>
                    <div className="font-medium text-slate-800">{ap.text}</div>
                    {ap.due_date && <div className="mt-0.5 text-slate-500">Due: {ap.due_date}</div>}
                  </div>
                  <Badge label={ap.status} variant={severityVariant(ap.status)} />
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
