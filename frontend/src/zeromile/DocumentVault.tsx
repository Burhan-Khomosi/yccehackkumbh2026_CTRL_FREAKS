import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { DocItem, DocRequest, RequestStatus } from "./api";
import { createRequest, downloadDocument, getRequestTypes, listDocuments, listRequests } from "./api";

const STEPS: { key: RequestStatus; label: string }[] = [
  { key: "submitted", label: "Submitted" },
  { key: "in_review", label: "In review" },
  { key: "ready", label: "Ready to collect" },
];

function Progress({ status }: { status: RequestStatus }) {
  if (status === "rejected") return <p className="zm-reject">Needs attention. Please visit the office.</p>;
  const at = STEPS.findIndex((s) => s.key === status);
  return (
    <ol className="zm-steps">
      {STEPS.map((s, i) => (
        <li key={s.key} className={i <= at ? "is-done" : ""}>
          {s.label}
        </li>
      ))}
    </ol>
  );
}

export default function DocumentVault() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [items, setItems] = useState<DocItem[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [types, setTypes] = useState<string[]>([]);
  const [requests, setRequests] = useState<DocRequest[]>([]);
  const [docType, setDocType] = useState("");
  const [purpose, setPurpose] = useState("");
  const [sending, setSending] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  // Search as you type, but wait 250 ms after the last keystroke and cancel stale requests.
  useEffect(() => {
    const ctrl = new AbortController();
    setLoading(true);
    const timer = setTimeout(() => {
      listDocuments(query, category, ctrl.signal)
        .then((r) => {
          setItems(r.items);
          setCategories(r.categories);
          setError(null);
        })
        .catch((e: Error) => {
          if (e.name !== "AbortError") setError(e.message);
        })
        .finally(() => {
          if (!ctrl.signal.aborted) setLoading(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [query, category]);

  useEffect(() => {
    getRequestTypes().then((r) => {
      setTypes(r.items);
      setDocType(r.items[0] ?? "");
    }).catch(() => undefined);
    listRequests().then((r) => setRequests(r.items)).catch(() => undefined);
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!docType || sending) return;
    setSending(true);
    setNote(null);
    try {
      const made = await createRequest(docType, purpose);
      setRequests((r) => [made, ...r]);
      setPurpose("");
      setNote(`${made.doc_type} requested. Track it below.`);
    } catch (err) {
      setNote((err as Error).message);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="zm-vault">
      <section className="zm-plate" aria-label="Document library">
        <header className="zm-plate-head">
          <div>
            <h2>Document Vault</h2>
            <p className="zm-sub">Find and download official college documents.</p>
          </div>
        </header>

        <input
          className="zm-search"
          type="search"
          value={query}
          placeholder="Search: fees, hostel, internship"
          aria-label="Search documents"
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="zm-filters" role="group" aria-label="Filter by category">
          {["", ...categories].map((c) => (
            <button
              key={c || "all"}
              type="button"
              className={`zm-chip ${category === c ? "is-on" : ""}`}
              aria-pressed={category === c}
              onClick={() => setCategory(c)}
            >
              {c || "All"}
            </button>
          ))}
        </div>

        {error && <p className="zm-error" role="alert">{error}</p>}
        <ul className={`zm-docs ${loading ? "is-loading" : ""}`}>
          {items.map((d) => (
            <li key={d.id} className="zm-doc">
              <span className="zm-doc-cat">{d.category}</span>
              <h3>{d.title}</h3>
              <p>{d.description}</p>
              <button
                type="button"
                className="zm-btn is-small"
                onClick={() => downloadDocument(d).catch((e: Error) => setError(e.message))}
              >
                Download
              </button>
            </li>
          ))}
        </ul>
        {!loading && items.length === 0 && !error && (
          <p className="zm-empty">Nothing matches "{query}". Try a shorter word, or request it from the office.</p>
        )}
      </section>

      <aside className="zm-plate" aria-label="Request an official document">
        <header className="zm-plate-head">
          <div>
            <h2>Request an official document</h2>
            <p className="zm-sub">Certificates are issued by the office. Ask here and track it.</p>
          </div>
        </header>
        <form onSubmit={submit} className="zm-form">
          <label>
            Document
            <select value={docType} onChange={(e) => setDocType(e.target.value)}>
              {types.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
          <label>
            What is it for?
            <textarea
              rows={2}
              maxLength={300}
              value={purpose}
              placeholder="Scholarship form, passport, internship"
              onChange={(e) => setPurpose(e.target.value)}
            />
          </label>
          <button className="zm-btn" disabled={sending || !docType}>
            {sending ? "Sending" : "Send request"}
          </button>
          {note && <p className="zm-note" role="status">{note}</p>}
        </form>

        <h3 className="zm-h3">Your requests</h3>
        {requests.length === 0 ? (
          <p className="zm-empty">No requests yet. Your first one will show up here.</p>
        ) : (
          <ul className="zm-reqs">
            {requests.map((r) => (
              <li key={r.id}>
                <strong>{r.doc_type}</strong>
                {r.purpose && <span className="zm-purpose">{r.purpose}</span>}
                <Progress status={r.status} />
              </li>
            ))}
          </ul>
        )}
      </aside>
    </div>
  );
}
