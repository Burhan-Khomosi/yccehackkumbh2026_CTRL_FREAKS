import React, { useEffect, useState } from "react";
import { getErrorMessage } from "../../api/client";
import {
  addCertification,
  addHackathon,
  addInternship,
  addProject,
  addSkill,
  fetchCertifications,
  fetchClubCatalog,
  fetchClubs,
  fetchGrowthPlans,
  fetchHackathons,
  fetchInternships,
  fetchPlacements,
  fetchProjects,
  fetchSkills,
  joinClub,
  saveGrowthPlan,
} from "../../api/erp";
import { Badge, Banner, Card, EmptyState, ErrorBox, Spinner, severityVariant } from "../../components/UI";

type Tab = "skills" | "certs" | "projects" | "hackathons" | "internships" | "clubs" | "growth" | "placements";

export default function StudentDevelopment() {
  const [tab, setTab] = useState<Tab>("skills");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [skills, setSkills] = useState<{ id: number; name: string; level: string }[]>([]);
  const [certs, setCerts] = useState<{ id: number; title: string; issuer: string; issued_on: string | null }[]>([]);
  const [projects, setProjects] = useState<{ id: number; title: string; description: string | null; link: string | null }[]>([]);
  const [hackathons, setHackathons] = useState<{ id: number; name: string; result: string | null }[]>([]);
  const [internships, setInternships] = useState<{ id: number; company: string; role: string; from_date: string; to_date: string }[]>([]);
  const [clubs, setClubs] = useState<{ id: number; club_id: number; club: string; credits: number }[]>([]);
  const [catalog, setCatalog] = useState<{ id: number; name: string }[]>([]);
  const [growth, setGrowth] = useState<{ id: number; semester: number; goals: { goals?: string[] }; status: string }[]>([]);
  const [placements, setPlacements] = useState<{ id: number; company: string; status: string; package: number | null }[]>([]);

  // Form states
  const [skillName, setSkillName] = useState("");
  const [skillLevel, setSkillLevel] = useState("INTERMEDIATE");
  const [certTitle, setCertTitle] = useState("");
  const [certIssuer, setCertIssuer] = useState("");
  const [projTitle, setProjTitle] = useState("");
  const [projDesc, setProjDesc] = useState("");
  const [hackName, setHackName] = useState("");
  const [hackResult, setHackResult] = useState("Finalist");
  const [intCompany, setIntCompany] = useState("");
  const [intRole, setIntRole] = useState("");
  const [intFrom, setIntFrom] = useState("2026-05-15");
  const [intTo, setIntTo] = useState("2026-07-15");
  const [clubId, setClubId] = useState<number>(1);
  const [clubCredits, setClubCredits] = useState<number>(2);
  const [gpSem, setGpSem] = useState<number>(5);
  const [gpGoals, setGpGoals] = useState("Complete full-stack project, Maintain >85% attendance");
  const [gpStatus, setGpStatus] = useState("ACTIVE");

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [sk, ce, pr, hk, itn, cl, cat, gp, pl] = await Promise.all([
        fetchSkills(),
        fetchCertifications(),
        fetchProjects(),
        fetchHackathons(),
        fetchInternships(),
        fetchClubs(),
        fetchClubCatalog(),
        fetchGrowthPlans(),
        fetchPlacements(),
      ]);
      setSkills(sk);
      setCerts(ce);
      setProjects(pr);
      setHackathons(hk);
      setInternships(itn);
      setClubs(cl);
      setCatalog(cat);
      if (cat.length > 0) setClubId(cat[0].id);
      setGrowth(gp);
      setPlacements(pl);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function submitAction(fn: () => Promise<unknown>, msg: string) {
    setNotice(null);
    setError(null);
    try {
      await fn();
      setNotice(msg);
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  const tabs: { key: Tab; label: string }[] = [
    { key: "skills", label: `Skills (${skills.length})` },
    { key: "certs", label: `Certifications (${certs.length})` },
    { key: "projects", label: `Projects (${projects.length})` },
    { key: "hackathons", label: `Hackathons (${hackathons.length})` },
    { key: "internships", label: `Internships (${internships.length})` },
    { key: "clubs", label: `Clubs (${clubs.length})` },
    { key: "growth", label: `Growth Plans (${growth.length})` },
    { key: "placements", label: `Placements (${placements.length})` },
  ];

  if (loading) return <Spinner text="Loading development portfolio..." />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Holistic Development &amp; Portfolio</h1>
        <p className="text-sm text-slate-500">All updates persist immediately to PostgreSQL and update your placement readiness score.</p>
      </div>

      {error && <ErrorBox message={error} onRetry={loadAll} />}
      {notice && <Banner tone="success" message={notice} />}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              tab === t.key ? "bg-indigo-600 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "skills" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add / Update Skill">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(async () => {
                  await addSkill({ name: skillName, level: skillLevel });
                  setSkillName("");
                }, "Skill saved to PostgreSQL.");
              }}
              className="space-y-3 text-sm"
            >
              <input
                required
                value={skillName}
                onChange={(e) => setSkillName(e.target.value)}
                placeholder="e.g. TypeScript, PostgreSQL"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <select
                value={skillLevel}
                onChange={(e) => setSkillLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              >
                <option value="BEGINNER">BEGINNER</option>
                <option value="INTERMEDIATE">INTERMEDIATE</option>
                <option value="ADVANCED">ADVANCED</option>
              </select>
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
                Save Skill
              </button>
            </form>
          </Card>
          <Card title="My Skills" className="lg:col-span-2">
            {skills.length === 0 ? (
              <EmptyState title="No skills added yet" />
            ) : (
              <div className="flex flex-wrap gap-2">
                {skills.map((s) => (
                  <div key={s.id} className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
                    <span className="font-semibold text-slate-800">{s.name}</span>
                    <Badge label={s.level} variant="info" />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "certs" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add Certification">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(async () => {
                  await addCertification({ title: certTitle, issuer: certIssuer });
                  setCertTitle("");
                  setCertIssuer("");
                }, "Certification added.");
              }}
              className="space-y-3"
            >
              <input required value={certTitle} onChange={(e) => setCertTitle(e.target.value)} placeholder="Title" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <input required value={certIssuer} onChange={(e) => setCertIssuer(e.target.value)} placeholder="Issuer (e.g. NPTEL)" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Add Certification</button>
            </form>
          </Card>
          <Card title="My Certifications" className="lg:col-span-2">
            {certs.length === 0 ? <EmptyState title="No certifications yet" /> : (
              <div className="space-y-2">
                {certs.map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <div>
                      <div className="font-semibold text-slate-800">{c.title}</div>
                      <div className="text-slate-500">{c.issuer}</div>
                    </div>
                    <span className="text-slate-400">{c.issued_on || "Verified"}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "projects" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add Project">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(async () => {
                  await addProject({ title: projTitle, description: projDesc });
                  setProjTitle("");
                  setProjDesc("");
                }, "Project added.");
              }}
              className="space-y-3"
            >
              <input required value={projTitle} onChange={(e) => setProjTitle(e.target.value)} placeholder="Project Title" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <textarea value={projDesc} onChange={(e) => setProjDesc(e.target.value)} placeholder="Brief description" rows={3} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Add Project</button>
            </form>
          </Card>
          <Card title="My Projects" className="lg:col-span-2">
            {projects.length === 0 ? <EmptyState title="No projects yet" /> : (
              <div className="space-y-2">
                {projects.map((p) => (
                  <div key={p.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                    <div className="font-semibold text-slate-800">{p.title}</div>
                    {p.description && <div className="mt-0.5 text-slate-600">{p.description}</div>}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "hackathons" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add Hackathon">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(async () => {
                  await addHackathon({ name: hackName, result: hackResult });
                  setHackName("");
                }, "Hackathon added.");
              }}
              className="space-y-3"
            >
              <input required value={hackName} onChange={(e) => setHackName(e.target.value)} placeholder="Hackathon Name" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <input value={hackResult} onChange={(e) => setHackResult(e.target.value)} placeholder="Result (Winner, Finalist...)" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Add Hackathon</button>
            </form>
          </Card>
          <Card title="My Hackathons" className="lg:col-span-2">
            {hackathons.length === 0 ? <EmptyState title="No hackathons recorded" /> : (
              <div className="space-y-2">
                {hackathons.map((h) => (
                  <div key={h.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <span className="font-semibold text-slate-800">{h.name}</span>
                    {h.result && <Badge label={h.result} variant="safe" />}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "internships" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add Internship">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(async () => {
                  await addInternship({ company: intCompany, role: intRole, from_date: intFrom, to_date: intTo });
                  setIntCompany("");
                  setIntRole("");
                }, "Internship added.");
              }}
              className="space-y-3"
            >
              <input required value={intCompany} onChange={(e) => setIntCompany(e.target.value)} placeholder="Company" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <input required value={intRole} onChange={(e) => setIntRole(e.target.value)} placeholder="Role" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <input type="date" value={intFrom} onChange={(e) => setIntFrom(e.target.value)} className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs" />
                <input type="date" value={intTo} onChange={(e) => setIntTo(e.target.value)} className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs" />
              </div>
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Add Internship</button>
            </form>
          </Card>
          <Card title="My Internships" className="lg:col-span-2">
            {internships.length === 0 ? <EmptyState title="No internships recorded" /> : (
              <div className="space-y-2">
                {internships.map((i) => (
                  <div key={i.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <div>
                      <div className="font-semibold text-slate-800">{i.company}</div>
                      <div className="text-slate-500">{i.role}</div>
                    </div>
                    <span className="text-slate-500">{i.from_date} → {i.to_date}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "clubs" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Join / Update Club Credits">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAction(() => joinClub({ club_id: clubId, credits: clubCredits }), "Club membership updated.");
              }}
              className="space-y-3"
            >
              <select value={clubId} onChange={(e) => setClubId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                {catalog.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <input type="number" min={0} max={10} value={clubCredits} onChange={(e) => setClubCredits(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Save Club Membership</button>
            </form>
          </Card>
          <Card title="My Club Memberships" className="lg:col-span-2">
            {clubs.length === 0 ? <EmptyState title="Not enrolled in any clubs yet" /> : (
              <div className="space-y-2">
                {clubs.map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <span className="font-semibold text-slate-800">{c.club}</span>
                    <Badge label={`${c.credits} credits`} variant="info" />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "growth" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Save Semester Growth Plan">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const list = gpGoals.split(",").map((g) => g.trim()).filter(Boolean);
                submitAction(() => saveGrowthPlan({ semester: gpSem, goals_json: { goals: list }, status: gpStatus }), "Growth plan saved.");
              }}
              className="space-y-3"
            >
              <input type="number" min={1} max={8} value={gpSem} onChange={(e) => setGpSem(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <textarea value={gpGoals} onChange={(e) => setGpGoals(e.target.value)} rows={3} placeholder="Comma-separated goals" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              <select value={gpStatus} onChange={(e) => setGpStatus(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option value="DRAFT">DRAFT</option>
                <option value="ACTIVE">ACTIVE</option>
                <option value="COMPLETED">COMPLETED</option>
              </select>
              <button className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white">Save Plan</button>
            </form>
          </Card>
          <Card title="Semester Growth Plans" className="lg:col-span-2">
            {growth.length === 0 ? <EmptyState title="No growth plans yet" /> : (
              <div className="space-y-3">
                {growth.map((g) => (
                  <div key={g.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>Semester {g.semester}</span>
                      <Badge label={g.status} variant={severityVariant(g.status)} />
                    </div>
                    <ul className="mt-1.5 list-disc pl-4 text-slate-600">
                      {(g.goals.goals || []).map((item, idx) => <li key={idx}>{item}</li>)}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "placements" && (
        <Card title="My T&P Placement Records">
          {placements.length === 0 ? <EmptyState title="No placement applications recorded yet" detail="Final-year students (Semester 7) receive T&P drive records." /> : (
            <div className="space-y-2">
              {placements.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{p.company}</div>
                    {p.package !== null && <div className="text-slate-500">Package: {p.package} LPA</div>}
                  </div>
                  <Badge label={p.status} variant={severityVariant(p.status)} />
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
