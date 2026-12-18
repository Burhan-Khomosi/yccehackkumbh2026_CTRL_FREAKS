import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";
import type { ScheduleEntry } from "../types";

export function Card({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5">
          <div>
            {title && <h2 className="text-sm font-semibold text-slate-900">{title}</h2>}
            {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  tone = "slate",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "slate" | "indigo" | "emerald" | "amber" | "rose";
}) {
  const tones = {
    slate: "border-slate-200 bg-white text-slate-900",
    indigo: "border-indigo-200 bg-indigo-50/50 text-indigo-950",
    emerald: "border-emerald-200 bg-emerald-50/50 text-emerald-950",
    amber: "border-amber-200 bg-amber-50/50 text-amber-950",
    rose: "border-rose-200 bg-rose-50/60 text-rose-950",
  };
  return (
    <div className={`rounded-xl border p-4 shadow-sm ${tones[tone]}`}>
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1.5 text-2xl font-bold tabular-nums">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

export function Badge({
  label,
  variant = "slate",
}: {
  label: string;
  variant?: "slate" | "high" | "med" | "low" | "safe" | "info";
}) {
  const styles = {
    slate: "bg-slate-100 text-slate-700 ring-slate-200",
    high: "bg-rose-100 text-rose-800 ring-rose-200",
    med: "bg-amber-100 text-amber-800 ring-amber-200",
    low: "bg-sky-100 text-sky-800 ring-sky-200",
    safe: "bg-emerald-100 text-emerald-800 ring-emerald-200",
    info: "bg-indigo-100 text-indigo-800 ring-indigo-200",
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${styles[variant]}`}>
      {label}
    </span>
  );
}

export function severityVariant(sev: string): "high" | "med" | "low" | "safe" | "slate" {
  switch (sev.toUpperCase()) {
    case "HIGH":
    case "REJECTED":
    case "OVERDUE":
      return "high";
    case "MED":
    case "WATCH":
    case "PENDING":
    case "OPEN":
    case "ESCALATED":
      return "med";
    case "LOW":
    case "IN_PROGRESS":
    case "ACKNOWLEDGED":
      return "low";
    case "SAFE":
    case "APPROVED":
    case "DONE":
    case "RESOLVED":
    case "JOINED":
    case "OFFERED":
      return "safe";
    default:
      return "slate";
  }
}

export function Spinner({ text = "Loading..." }: { text?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
      <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
      <span>{text}</span>
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="shrink-0 rounded-lg bg-rose-600 px-3 py-1 text-xs font-medium text-white hover:bg-rose-700"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function Banner({ tone, message }: { tone: "success" | "info"; message: string }) {
  const cls =
    tone === "success"
      ? "border-emerald-200 bg-emerald-50 text-emerald-900"
      : "border-indigo-200 bg-indigo-50 text-indigo-900";
  const Icon = tone === "success" ? CheckCircle2 : Info;
  return (
    <div className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm ${cls}`}>
      <Icon className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({ title, detail }: { title: string; detail?: string }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center">
      <div className="text-sm font-medium text-slate-700">{title}</div>
      {detail && <div className="mt-1 text-xs text-slate-500">{detail}</div>}
    </div>
  );
}

const DAYS = ["MON", "TUE", "WED", "THU", "FRI"] as const;
const PERIODS = [1, 2, 3, 4, 5, 6] as const;

export function TimetableGrid({
  entries,
  highlightGroup,
}: {
  entries: ScheduleEntry[];
  highlightGroup?: string;
}) {
  const filtered = highlightGroup
    ? entries.filter((e) => e.student_group === highlightGroup)
    : entries;

  if (filtered.length === 0) {
    return (
      <EmptyState
        title="No timetable entries scheduled yet"
        detail="An Admin can generate a conflict-free timetable from the Admin Dashboard."
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full border-collapse text-xs">
        <thead>
          <tr className="bg-slate-100 text-slate-600">
            <th className="border border-slate-200 px-3 py-2 text-left font-semibold">Period / Day</th>
            {DAYS.map((d) => (
              <th key={d} className="border border-slate-200 px-3 py-2 text-left font-semibold">
                {d}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {PERIODS.map((p) => (
            <tr key={p} className="align-top">
              <td className="border border-slate-200 bg-slate-50 px-3 py-2 font-semibold text-slate-700">
                P{p}
              </td>
              {DAYS.map((d) => {
                const cell = filtered.filter((e) => e.day === d && e.period === p);
                return (
                  <td key={d} className="min-w-[155px] border border-slate-200 p-1.5">
                    {cell.length === 0 ? (
                      <span className="text-[11px] text-slate-300">—</span>
                    ) : (
                      <div className="space-y-1.5">
                        {cell.map((item) => (
                          <div
                            key={item.id}
                            className="rounded-lg border border-indigo-100 bg-indigo-50/70 p-2 text-[11px]"
                          >
                            <div className="font-semibold text-indigo-950">{item.course}</div>
                            <div className="mt-0.5 text-slate-600">
                              {item.student_group} · {item.room} (cap {item.room_capacity})
                            </div>
                            <div className="text-slate-500">{item.faculty}</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
