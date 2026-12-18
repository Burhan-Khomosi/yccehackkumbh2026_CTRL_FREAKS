import { useEffect, useState } from "react";
import { CheckCircle2, Play, ShieldAlert, Zap } from "lucide-react";
import { getErrorMessage } from "../../api/client";
import {
  evaluateJudgeGroundTruth,
  fetchJudgeOverview,
  fetchSchedule,
  fetchScheduleMeta,
  injectJudgeCohort,
  recomputeRisk,
  triggerDisruption,
} from "../../api/erp";
import { Badge, Banner, Card, ErrorBox, Spinner, StatCard } from "../../components/UI";
import type {
  DisruptionResult,
  GroundTruthEval,
  JudgeOverview,
  ScheduleEntry,
  ScheduleMeta,
} from "../../types";

function verifyClientConflicts(entries: ScheduleEntry[]): string[] {
  const issues: string[] = [];
  const rooms = new Set<string>();
  const faculty = new Set<string>();
  const groups = new Set<string>();
  for (const e of entries) {
    const rk = `${e.room_id}-${e.timeslot_id}`;
    const fk = `${e.faculty_id}-${e.timeslot_id}`;
    const gk = `${e.student_group}-${e.timeslot_id}`;
    if (rooms.has(rk)) issues.push(`Room clash: ${e.room} at ${e.day} P${e.period}`);
    if (faculty.has(fk)) issues.push(`Faculty clash: ${e.faculty} at ${e.day} P${e.period}`);
    if (groups.has(gk)) issues.push(`Group clash: ${e.student_group} at ${e.day} P${e.period}`);
    if (e.group_size > e.room_capacity) {
      issues.push(`Capacity violation: ${e.student_group} (${e.group_size}) > ${e.room} (${e.room_capacity})`);
    }
    rooms.add(rk);
    faculty.add(fk);
    groups.add(gk);
  }
  return issues;
}

export default function JudgeMode() {
  const [overview, setOverview] = useState<JudgeOverview | null>(null);
  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [meta, setMeta] = useState<ScheduleMeta | null>(null);
  const [clientIssues, setClientIssues] = useState<string[]>([]);
  const [repairDiff, setRepairDiff] = useState<DisruptionResult | null>(null);
  const [gtSeed, setGtSeed] = useState<GroundTruthEval | null>(null);
  const [gtInj, setGtInj] = useState<GroundTruthEval | null>(null);
  const [cohortTag, setCohortTag] = useState("LIVE");
  const [cohortCount, setCohortCount] = useState(20);

  const [disKind, setDisKind] = useState<"ROOM" | "FACULTY">("ROOM");
  const [disRoomId, setDisRoomId] = useState(1);
  const [disFacultyId, setDisFacultyId] = useState(1);
  const [disSlotId, setDisSlotId] = useState(1);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [ov, tt, mt, seedEval] = await Promise.all([
        fetchJudgeOverview(),
        fetchSchedule(),
        fetchScheduleMeta(),
        evaluateJudgeGroundTruth("seed"),
      ]);
      setOverview(ov);
      setSchedule(tt);
      setMeta(mt);
      if (tt.length > 0) {
        setDisRoomId(tt[0].room_id);
        setDisFacultyId(tt[0].faculty_id);
        setDisSlotId(tt[0].timeslot_id);
      }
      setClientIssues(verifyClientConflicts(tt));
      setGtSeed(seedEval);
      try {
        const injEval = await evaluateJudgeGroundTruth("injected");
        setGtInj(injEval);
      } catch {
        setGtInj(null);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading) return <Spinner text="Loading Judge Mode..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-0.5 text-xs font-bold text-amber-900">
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>LIVE STAGE VERIFICATION CONSOLE</span>
          </div>
          <h1 className="mt-1 text-xl font-bold text-slate-900">Judge Mode — Unseen Drills &amp; Invariants</h1>
          <p className="text-sm text-slate-500">
            Inject unseen timetable disruptions or fresh student cohorts and verify 0 conflicts and 100% risk accuracy live.
          </p>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {notice && <Banner tone="success" message={notice} />}

      {overview && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          <StatCard label="Students in DB" value={overview.students_total} hint={`${overview.unassigned_students} unassigned`} tone="indigo" />
          <StatCard label="Mentor Cap Violations" value={overview.mentor_capacity_violations} tone={overview.mentor_capacity_violations === 0 ? "emerald" : "rose"} />
          <StatCard label="Server TT Conflicts" value={overview.timetable_conflicts} hint={`${overview.timetable_entries} classes`} tone={overview.timetable_conflicts === 0 ? "emerald" : "rose"} />
          <StatCard label="Browser TT Check" value={clientIssues.length} hint="Independent client check" tone={clientIssues.length === 0 ? "emerald" : "rose"} />
          <StatCard label="Audit Log Rows" value={overview.audit_entries} hint={`${overview.disruptions_resolved} repairs`} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Drill A: Unseen Timetable Disruption & Live Repair" subtitle="Reassigns affected classes while preserving all unaffected entries">
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <select value={disKind} onChange={(e) => setDisKind(e.target.value as "ROOM" | "FACULTY")} className="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option value="ROOM">ROOM Outage</option>
                <option value="FACULTY">FACULTY Outage</option>
              </select>
              {disKind === "ROOM" ? (
                <select value={disRoomId} onChange={(e) => setDisRoomId(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  {(meta?.rooms || []).map((r) => (
                    <option key={r.id} value={r.id}>{r.name} (cap {r.capacity})</option>
                  ))}
                </select>
              ) : (
                <select value={disFacultyId} onChange={(e) => setDisFacultyId(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  {(meta?.faculty || []).map((f) => (
                    <option key={f.id} value={f.id}>{f.name}</option>
                  ))}
                </select>
              )}
              <select value={disSlotId} onChange={(e) => setDisSlotId(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                {(meta?.timeslots || []).map((t) => (
                  <option key={t.id} value={t.id}>{t.day} P{t.period}</option>
                ))}
              </select>
            </div>

            <button
              disabled={busy !== null}
              onClick={async () => {
                setBusy("drill-a");
                setError(null);
                try {
                  const res = await triggerDisruption({
                    kind: disKind,
                    room_id: disKind === "ROOM" ? disRoomId : undefined,
                    faculty_id: disKind === "FACULTY" ? disFacultyId : undefined,
                    timeslot_ids: [disSlotId],
                    note: "Judge Mode live drill",
                  });
                  setRepairDiff(res);
                  setNotice(`Live repair complete: ${res.moved.length} moved, ${res.conflict_count} conflicts.`);
                  await load();
                } catch (err) {
                  setError(getErrorMessage(err));
                } finally {
                  setBusy(null);
                }
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
            >
              <Zap className="h-3.5 w-3.5" />
              <span>{busy === "drill-a" ? "Repairing..." : "Inject Disruption & Verify 0 Conflicts"}</span>
            </button>

            {repairDiff && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-emerald-900">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Disruption #{repairDiff.disruption_id}: {repairDiff.moved.length} moved · {repairDiff.conflict_count} conflicts</span>
                </div>
                {repairDiff.moved.map((m) => (
                  <div key={m.entry_id} className="mt-2 rounded border border-slate-200 bg-white p-2">
                    <div className="font-semibold text-slate-800">{m.course} · {m.student_group}</div>
                    <div className="mt-0.5 text-rose-700">Before: {m.from.room} · {m.from.faculty} · {m.from.timeslot}</div>
                    <div className="text-emerald-700">After: {m.to.room} · {m.to.faculty} · {m.to.timeslot}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card title="Drill B: Fresh At-Risk Cohort Injection & Ground-Truth Accuracy" subtitle="Injects synthetic unseen cohort and evaluates rule engine precision & recall">
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500">Cohort Size</label>
                <input
                  type="number"
                  min={5}
                  max={100}
                  value={cohortCount}
                  onChange={(e) => setCohortCount(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500">Cohort Tag</label>
                <input
                  value={cohortTag}
                  maxLength={6}
                  onChange={(e) => setCohortTag(e.target.value.toUpperCase())}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
            </div>

            <button
              disabled={busy !== null}
              onClick={async () => {
                setBusy("drill-b");
                setError(null);
                try {
                  const inj = await injectJudgeCohort(cohortCount, cohortTag);
                  const rec = await recomputeRisk();
                  setNotice(
                    `Injected ${inj.injected} students (tag ${inj.tag}); scanned ${rec.students_scanned} students; ${rec.at_risk_students} total at risk.`
                  );
                  await load();
                } catch (err) {
                  setError(getErrorMessage(err));
                } finally {
                  setBusy(null);
                }
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" />
              <span>{busy === "drill-b" ? "Injecting & Recomputing..." : "Inject Cohort + Recompute Risk"}</span>
            </button>

            <div className="grid gap-3 sm:grid-cols-2">
              {gtSeed && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between font-bold text-slate-800">
                    <span>Base Seed ({gtSeed.evaluated})</span>
                    <Badge label={`P=${gtSeed.precision} R=${gtSeed.recall}`} variant={gtSeed.precision === 1 && gtSeed.recall === 1 ? "safe" : "med"} />
                  </div>
                  <div className="mt-1 text-slate-600">TP={gtSeed.tp} · FP={gtSeed.fp} · FN={gtSeed.fn} · TN={gtSeed.tn}</div>
                </div>
              )}
              {gtInj && (
                <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 p-3 text-xs">
                  <div className="flex items-center justify-between font-bold text-indigo-950">
                    <span>Injected Cohort ({gtInj.evaluated})</span>
                    <Badge label={`P=${gtInj.precision} R=${gtInj.recall}`} variant={gtInj.precision === 1 && gtInj.recall === 1 ? "safe" : "med"} />
                  </div>
                  <div className="mt-1 text-indigo-800">TP={gtInj.tp} · FP={gtInj.fp} · FN={gtInj.fn} · TN={gtInj.tn}</div>
                </div>
              )}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
