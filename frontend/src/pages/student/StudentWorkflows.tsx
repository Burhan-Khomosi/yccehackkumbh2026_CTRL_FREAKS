import { useEffect, useState } from "react";
import { getErrorMessage } from "../../api/client";
import { createGrievance, createRequest, fetchGrievances, fetchRequests } from "../../api/erp";
import { Badge, Banner, Card, EmptyState, ErrorBox, Spinner, severityVariant } from "../../components/UI";
import type { GrievanceItem, RequestItem } from "../../types";

export default function StudentWorkflows() {
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [grievances, setGrievances] = useState<GrievanceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [reqType, setReqType] = useState("LEAVE");
  const [reqDetails, setReqDetails] = useState("");
  const [grvCat, setGrvCat] = useState("ACADEMIC");
  const [grvText, setGrvText] = useState("");

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [reqs, grvs] = await Promise.all([fetchRequests(), fetchGrievances()]);
      setRequests(reqs);
      setGrievances(grvs);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading) return <Spinner text="Loading requests and grievances..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Campus Requests &amp; Grievances</h1>
        <p className="text-sm text-slate-500">Submit Leave, Medical, Bonafide, or NOC requests and track SLA-backed grievances.</p>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {notice && <Banner tone="success" message={notice} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Submit Campus Request">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createRequest({ type: reqType, details: reqDetails });
                setReqDetails("");
                setNotice(`${reqType} request submitted.`);
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="space-y-3"
          >
            <select value={reqType} onChange={(e) => setReqType(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
              <option value="LEAVE">LEAVE (Approver: Mentor)</option>
              <option value="MEDICAL">MEDICAL (Approver: Mentor)</option>
              <option value="BONAFIDE">BONAFIDE (Approver: HOD)</option>
              <option value="NOC">NOC (Approver: Admin)</option>
            </select>
            <textarea
              required
              value={reqDetails}
              onChange={(e) => setReqDetails(e.target.value)}
              rows={3}
              placeholder="Reason or details..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <button className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              Submit Request
            </button>
          </form>
        </Card>

        <Card title="Submit Grievance (3-Day SLA)">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError(null);
              try {
                await createGrievance({ category: grvCat, text: grvText });
                setGrvText("");
                setNotice("Grievance submitted with 72-hour SLA tracking.");
                await load();
              } catch (err) {
                setError(getErrorMessage(err));
              }
            }}
            className="space-y-3"
          >
            <select value={grvCat} onChange={(e) => setGrvCat(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
              <option value="ACADEMIC">ACADEMIC</option>
              <option value="FACILITIES">FACILITIES</option>
              <option value="ADMINISTRATIVE">ADMINISTRATIVE</option>
              <option value="OTHER">OTHER</option>
            </select>
            <textarea
              required
              minLength={5}
              value={grvText}
              onChange={(e) => setGrvText(e.target.value)}
              rows={3}
              placeholder="Describe your concern (min 5 chars)..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <button className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              Submit Grievance
            </button>
          </form>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="My Requests">
          {requests.length === 0 ? <EmptyState title="No requests submitted" /> : (
            <div className="space-y-2.5">
              {requests.map((r) => (
                <div key={r.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{r.type} · Approver: {r.current_approver_role}</div>
                    {r.details && <div className="mt-0.5 text-slate-600">{r.details}</div>}
                  </div>
                  <Badge label={r.status} variant={severityVariant(r.status)} />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="My Grievances">
          {grievances.length === 0 ? <EmptyState title="No grievances submitted" /> : (
            <div className="space-y-2.5">
              {grievances.map((g) => (
                <div key={g.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{g.category} · Assigned: {g.assigned_role}</div>
                    <div className="mt-0.5 text-slate-600">{g.text}</div>
                    <div className="mt-1 text-[11px] text-slate-400">SLA Due: {new Date(g.sla_due_at).toLocaleDateString()}</div>
                  </div>
                  <Badge label={g.status} variant={severityVariant(g.status)} />
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
