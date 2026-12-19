import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import type { ChatMsg, DocItem } from "./api";
import { downloadDocument, getAssistantStatus, listDocuments, streamChat } from "./api";

const STARTERS = [
  "Which documents do I need for an internship?",
  "Help me plan my week before exams",
  "How do I get a bonafide certificate?",
  "Ideas to build my skills this semester",
];

const DOC_TAG = /\[\[doc:([\w-]+)\]\]/g;

/** Turns "text [[doc:fee-structure]] text" into text + a downloadable document chip. */
function renderRich(raw: string, docs: Record<string, DocItem>, onGet: (d: DocItem) => void): ReactNode[] {
  const text = raw.replace(/\[\[[^\]]*$/, ""); // hide a half-streamed tag like "[[doc:fe"
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(DOC_TAG)) {
    const at = m.index ?? 0;
    if (at > last) out.push(<span key={`t${last}`}>{text.slice(last, at)}</span>);
    const doc = docs[m[1]];
    if (doc) {
      out.push(
        <button key={`d${at}`} type="button" className="zm-docchip" onClick={() => onGet(doc)}>
          <span className="zm-docchip-title">{doc.title}</span>
          <span className="zm-docchip-act">Download</span>
        </button>,
      );
    }
    last = at + m[0].length;
  }
  if (last < text.length) out.push(<span key={`t${last}`}>{text.slice(last)}</span>);
  return out;
}

export default function ChatGuide({ studentName }: { studentName?: string }) {
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"ai" | "offline" | null>(null);
  const [docs, setDocs] = useState<Record<string, DocItem>>({});
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getAssistantStatus().then((s) => setMode(s.mode)).catch(() => setMode(null));
    listDocuments()
      .then((r) => setDocs(Object.fromEntries(r.items.map((d) => [d.id, d]))))
      .catch(() => undefined);
    return () => abortRef.current?.abort();
  }, []);

  // Jump while text is streaming (smooth scrolling would lag behind), glide when idle.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: busy ? "auto" : "smooth", block: "end" });
  }, [messages, busy]);

  const getDoc = useCallback((d: DocItem) => {
    downloadDocument(d).catch((e: Error) => setError(e.message));
  }, []);

  const send = useCallback(
    async (text: string) => {
      const q = text.trim();
      if (!q || busy) return;
      setError(null);
      setInput("");
      const history: ChatMsg[] = [...messages, { role: "user", content: q }];
      setMessages([...history, { role: "assistant", content: "" }]);
      setBusy(true);

      const ctrl = new AbortController();
      abortRef.current = ctrl;

      // Tokens arrive many times per frame. Collect them and paint once per frame.
      let pending = "";
      let raf = 0;
      const flush = () => {
        raf = 0;
        if (!pending) return;
        const chunk = pending;
        pending = "";
        setMessages((m) => {
          const copy = m.slice();
          const last = copy[copy.length - 1];
          copy[copy.length - 1] = { ...last, content: last.content + chunk };
          return copy;
        });
      };

      let failed = false;
      try {
        await streamChat(history, (t) => {
          pending += t;
          if (!raf) raf = requestAnimationFrame(flush);
        }, ctrl.signal);
      } catch (e) {
        if ((e as Error).name !== "AbortError") {
          failed = true;
          setError((e as Error).message);
        }
      } finally {
        if (raf) cancelAnimationFrame(raf);
        flush();
        if (failed) setMessages((m) => (m[m.length - 1]?.content === "" ? m.slice(0, -1) : m));
        setBusy(false);
      }
    },
    [busy, messages],
  );

  const waiting = busy && messages[messages.length - 1]?.content === "";

  return (
    <section className="zm-plate zm-chat" aria-label="Ask the Guide">
      <header className="zm-plate-head">
        <div>
          <h2>Margdarshak, your guide</h2>
          <p className="zm-sub">Ask about documents, study plans, skills or campus life.</p>
        </div>
        {mode && (
          <span className={`zm-badge ${mode === "ai" ? "is-live" : "is-offline"}`}>
            {mode === "ai" ? "Live AI" : "Offline mode: document search only"}
          </span>
        )}
      </header>

      <div className="zm-log" role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="zm-welcome">
            <p className="zm-welcome-title">
              {studentName ? `Namaste, ${studentName}.` : "Namaste."} Where are you headed?
            </p>
            <div className="zm-starters">
              {STARTERS.map((s) => (
                <button key={s} type="button" className="zm-chip" onClick={() => send(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={`zm-msg ${m.role === "user" ? "is-me" : "is-guide"}`}>
            {m.role === "assistant" ? renderRich(m.content, docs, getDoc) : m.content}
            {m.role === "assistant" && waiting && i === messages.length - 1 && (
              <span className="zm-typing" aria-label="Guide is thinking">
                <i /><i /><i />
              </span>
            )}
          </div>
        ))}
        <div ref={endRef} />
      </div>

      {error && <p className="zm-error" role="alert">{error}</p>}

      <form
        className="zm-compose"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <textarea
          value={input}
          rows={1}
          maxLength={2000}
          placeholder="Type your question"
          aria-label="Your question"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send(input);
            }
          }}
        />
        {busy ? (
          <button type="button" className="zm-btn is-ghost" onClick={() => abortRef.current?.abort()}>
            Stop
          </button>
        ) : (
          <button type="submit" className="zm-btn" disabled={!input.trim()}>
            Ask
          </button>
        )}
      </form>
    </section>
  );
}
