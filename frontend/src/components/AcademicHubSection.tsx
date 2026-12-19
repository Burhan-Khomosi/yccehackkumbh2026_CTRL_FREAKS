import React, { useEffect, useMemo, useState } from "react";

export type PlannerKind = "ASSIGNMENT" | "EXAM" | "EXTRA_CLASS" | "REMINDER";

export interface PlannerItem {
  id: number;
  kind: PlannerKind;
  title: string;
  notes?: string | null;
  due_at: string;
  course_code?: string | null;
  student_group?: string | null;
  room_name?: string | null;
  timeslot_label?: string | null;
  priority: "LOW" | "MEDIUM" | "HIGH";
  completed: boolean;
  remind_before_hours: number;
  conflict_warning?: string | null;
}

interface Props {
  apiBaseUrl?: string;
  authToken?: string | null;
}

const STORAGE_KEY = "ed04_academic_hub_items_v1";

const SEED_ITEMS: PlannerItem[] = [
  {
    id: 1,
    kind: "EXAM",
    title: "COA Mid-Sem & Interrupts Lab",
    notes: "Review pipeline hazards and cache mapping",
    due_at: "2026-12-21T10:00:00Z",
    course_code: "CS302",
    priority: "HIGH",
    completed: false,
    remind_before_hours: 48,
  },
  {
    id: 2,
    kind: "ASSIGNMENT",
    title: "Graph Traversal & DP Problem Set",
    notes: "Upload PDF + complexity notes",
    due_at: "2026-12-20T18:00:00Z",
    course_code: "CS305",
    priority: "MEDIUM",
    completed: false,
    remind_before_hours: 24,
  },
  {
    id: 3,
    kind: "EXTRA_CLASS",
    title: "Remedial Doubt & Disruption Repair Clinic",
    due_at: "2026-12-19T14:00:00Z",
    course_code: "ED04-LAB",
    student_group: "TY-A",
    room_name: "LH-204",
    timeslot_label: "FRI-P4",
    priority: "MEDIUM",
    completed: false,
    remind_before_hours: 12,
  },
  {
    id: 4,
    kind: "REMINDER",
    title: "Mentor Check-in & Action Plan Sync",
    due_at: "2026-12-19T11:30:00Z",
    priority: "LOW",
    completed: false,
    remind_before_hours: 6,
  },
];

export const AcademicHubSection: React.FC<Props> = ({
  apiBaseUrl = "http://localhost:8001/api/v1",
  authToken,
}) => {
  const [items, setItems] = useState<PlannerItem[]>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? (JSON.parse(raw) as PlannerItem[]) : SEED_ITEMS;
    } catch {
      return SEED_ITEMS;
    }
  });
  const [filter, setFilter] = useState<"ALL" | PlannerKind>("ALL");
  const [kind, setKind] = useState<PlannerKind>("ASSIGNMENT");
  const [title, setTitle] = useState("");
  const [courseCode, setCourseCode] = useState("");
  const [dueAt, setDueAt] = useState("2026-12-22T09:00");
  const [roomName, setRoomName] = useState("");
  const [timeslotLabel, setTimeslotLabel] = useState("");
  const [priority, setPriority] = useState<"LOW" | "MEDIUM" | "HIGH">("MEDIUM");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      // ignore storage quota issues
    }
  }, [items]);

  useEffect(() => {
    if (!authToken) return;
    let active = true;
    fetch(`${apiBaseUrl}/planner/items`, {
      headers: { Authorization: `Bearer ${authToken}` },
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((data: PlannerItem[] | null) => {
        if (active && Array.isArray(data) && data.length > 0) {
          setItems(data);
        }
      })
      .catch(() => {
        // stay on local/cached items if offline
      });
    return () => {
      active = false;
    };
  }, [apiBaseUrl, authToken]);

  const filtered = useMemo(
    () => (filter === "ALL" ? items : items.filter((i) => i.kind === filter)),
    [items, filter]
  );

  const upcomingCount = useMemo(() => items.filter((i) => !i.completed).length, [items]);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;

    const isoDue = new Date(dueAt).toISOString();
    const clash =
      kind === "EXTRA_CLASS" && timeslotLabel.trim()
        ? items.find(
            (i) =>
              !i.completed &&
              i.kind === "EXTRA_CLASS" &&
              i.timeslot_label?.toLowerCase() === timeslotLabel.trim().toLowerCase()
          )
        : undefined;

    const draft: PlannerItem = {
      id: Date.now(),
      kind,
      title: title.trim(),
      course_code: courseCode.trim() || null,
      due_at: isoDue,
      room_name: roomName.trim() || null,
      timeslot_label: timeslotLabel.trim() || null,
      priority,
      completed: false,
      remind_before_hours: kind === "EXAM" ? 48 : 24,
      conflict_warning: clash
        ? `Potential clash with "${clash.title}" at ${clash.timeslot_label}`
        : null,
    };

    if (authToken) {
      try {
        const res = await fetch(`${apiBaseUrl}/planner/items`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${authToken}`,
          },
          body: JSON.stringify(draft),
        });
        if (res.ok) {
          const saved = (await res.json()) as PlannerItem;
          setItems((prev) => [saved, ...prev]);
          setStatusMsg("Saved to backend planner.");
        } else {
          setItems((prev) => [draft, ...prev]);
          setStatusMsg("Saved locally (backend rejected request).");
        }
      } catch {
        setItems((prev) => [draft, ...prev]);
        setStatusMsg("Saved locally (backend unreachable).");
      }
    } else {
      setItems((prev) => [draft, ...prev]);
      setStatusMsg("Added to Academic Hub.");
    }

    setTitle("");
    setRoomName("");
    setTimeslotLabel("");
  }

  async function toggleComplete(id: number) {
    const target = items.find((i) => i.id === id);
    if (!target) return;
    const nextCompleted = !target.completed;
    setItems((prev) =>
      prev.map((i) => (i.id === id ? { ...i, completed: nextCompleted } : i))
    );
    if (authToken) {
      fetch(`${apiBaseUrl}/planner/items/${id}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${authToken}`,
        },
        body: JSON.stringify({ completed: nextCompleted }),
      }).catch(() => {});
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Academic Hub — Scheduler, Assignments, Exams & Reminders
          </h2>
          <p className="text-sm text-slate-600">
            {upcomingCount} active items • Extra classes check for slot overlaps before locking in.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(["ALL", "ASSIGNMENT", "EXAM", "EXTRA_CLASS", "REMINDER"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                filter === tab
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tab.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleAdd} className="grid grid-cols-1 gap-2 md:grid-cols-6">
        <select
          value={kind}
          onChange={(e) => setKind(e.target.value as PlannerKind)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="ASSIGNMENT">Assignment</option>
          <option value="EXAM">Exam</option>
          <option value="EXTRA_CLASS">Extra Class</option>
          <option value="REMINDER">Reminder</option>
        </select>
        <input
          type="text"
          placeholder="Title (e.g. OS Lab Viva)"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
          required
        />
        <input
          type="datetime-local"
          value={dueAt}
          onChange={(e) => setDueAt(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          type="text"
          placeholder="Course (CS302)"
          value={courseCode}
          onChange={(e) => setCourseCode(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value as "LOW" | "MEDIUM" | "HIGH")}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="LOW">Low</option>
          <option value="MEDIUM">Medium</option>
          <option value="HIGH">High</option>
        </select>
        {kind === "EXTRA_CLASS" && (
          <>
            <input
              type="text"
              placeholder="Slot (e.g. FRI-P4)"
              value={timeslotLabel}
              onChange={(e) => setTimeslotLabel(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
            />
            <input
              type="text"
              placeholder="Room (e.g. LH-204)"
              value={roomName}
              onChange={(e) => setRoomName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
            />
          </>
        )}
        <button
          type="submit"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 md:col-span-2"
        >
          Add to Hub
        </button>
      </form>

      {statusMsg && <p className="text-xs text-emerald-700">{statusMsg}</p>}

      <div className="divide-y divide-slate-100">
        {filtered.map((item) => (
          <div
            key={item.id}
            className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
          >
            <div className="flex items-start gap-3">
              <input
                type="checkbox"
                checked={item.completed}
                onChange={() => toggleComplete(item.id)}
                className="mt-1 h-4 w-4 rounded border-slate-300"
              />
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {item.kind.replace("_", " ")}
                  </span>
                  {item.course_code && (
                    <span className="text-xs font-medium text-blue-700">{item.course_code}</span>
                  )}
                  <span
                    className={`font-medium ${
                      item.completed ? "line-through text-slate-400" : "text-slate-900"
                    }`}
                  >
                    {item.title}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  Due: {new Date(item.due_at).toLocaleString()}
                  {item.timeslot_label ? ` • Slot: ${item.timeslot_label}` : ""}
                  {item.room_name ? ` • Room: ${item.room_name}` : ""}
                </p>
                {item.conflict_warning && (
                  <p className="mt-1 text-xs font-medium text-amber-700">
                    Warning: {item.conflict_warning}
                  </p>
                )}
              </div>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                item.priority === "HIGH"
                  ? "bg-rose-100 text-rose-700"
                  : item.priority === "MEDIUM"
                  ? "bg-amber-100 text-amber-700"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              {item.priority}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
};
