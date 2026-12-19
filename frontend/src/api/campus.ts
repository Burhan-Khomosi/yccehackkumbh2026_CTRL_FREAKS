export function campusHeaders(ref: string, role: string) {
  return { "X-User-Ref": ref, "X-User-Role": role };
}

export async function uploadTimetable(
  apiBase: string,
  auth: { ref: string; role: string },
  params: { department: string; title?: string; file: File }
) {
  const qs = new URLSearchParams({
    filename: params.file.name,
    department: params.department,
    title: params.title ?? "",
  });
  const res = await fetch(`${apiBase}/timetables/upload?${qs}`, {
    method: "POST",
    headers: { ...campusHeaders(auth.ref, auth.role), "Content-Type": "application/octet-stream" },
    body: params.file,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchNotifications(apiBase: string, auth: { ref: string; role: string }) {
  const res = await fetch(`${apiBase}/notifications`, { headers: campusHeaders(auth.ref, auth.role) });
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ items: Array<{ id: number; category: string; title: string; body: string; due_at?: string | null; tone: string; read: boolean }>; unread: number }>;
}