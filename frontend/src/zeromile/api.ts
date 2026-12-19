// One place for every network call, so components stay clean.
export const API_BASE =
  (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8001/api/v1";

// If your login stores the JWT under another key, change it here (one place only).
const TOKEN_KEY = "token";

export interface DocItem {
  id: string;
  title: string;
  category: string;
  description: string;
  filename: string;
}
export type RequestStatus = "submitted" | "in_review" | "ready" | "rejected";
export interface DocRequest {
  id: number;
  doc_type: string;
  purpose: string;
  status: RequestStatus;
  created_at: string;
}
export interface ChatMsg {
  role: "user" | "assistant";
  content: string;
}

/** Temporary identity. Replace with the real student id from your auth state. */
export function studentRef(): string {
  return localStorage.getItem("student_ref") ?? "demo-student";
}

function authHeaders(json: boolean): Record<string, string> {
  const h: Record<string, string> = {};
  if (json) h["Content-Type"] = "application/json";
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) h.Authorization = `Bearer ${token}`;
  return h;
}

async function failure(res: Response): Promise<Error> {
  let msg = "Something went wrong. Please try again.";
  try {
    const j = await res.json();
    if (typeof j.detail === "string") msg = j.detail;
  } catch {
    /* body was not JSON */
  }
  return new Error(msg);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: authHeaders(Boolean(init.body)),
  });
  if (!res.ok) throw await failure(res);
  return res.json() as Promise<T>;
}

export const getAssistantStatus = () => request<{ mode: "ai" | "offline" }>("/assistant/status");

export const listDocuments = (q = "", category = "", signal?: AbortSignal) => {
  const p = new URLSearchParams();
  if (q) p.set("q", q);
  if (category) p.set("category", category);
  return request<{ items: DocItem[]; categories: string[] }>(`/documents?${p}`, { signal });
};

export const getRequestTypes = () => request<{ items: string[] }>("/documents/types");

export const listRequests = () =>
  request<{ items: DocRequest[] }>(`/documents/requests?student_ref=${encodeURIComponent(studentRef())}`);

export const createRequest = (doc_type: string, purpose: string) =>
  request<DocRequest>("/documents/requests", {
    method: "POST",
    body: JSON.stringify({ student_ref: studentRef(), doc_type, purpose }),
  });

/** Downloads through fetch (not a plain link) so the auth header is sent. */
export async function downloadDocument(doc: DocItem): Promise<void> {
  const res = await fetch(`${API_BASE}/documents/${doc.id}/download`, { headers: authHeaders(false) });
  if (!res.ok) throw await failure(res);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = doc.filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Reads the server's event stream and hands each piece of text to onToken. */
export async function streamChat(
  messages: ChatMsg[],
  onToken: (t: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_BASE}/assistant/chat`, {
    method: "POST",
    headers: authHeaders(true),
    body: JSON.stringify({ messages }),
    signal,
  });
  if (!res.ok || !res.body) throw await failure(res);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? ""; // the last piece may be half-received; keep it for next round
    for (const ev of events) {
      if (!ev.startsWith("data: ")) continue;
      const payload = ev.slice(6);
      if (payload === "[DONE]") return;
      const json = JSON.parse(payload) as { t?: string; error?: string };
      if (json.error) throw new Error(json.error);
      if (json.t) onToken(json.t);
    }
  }
}
