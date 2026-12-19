import { useMemo } from "react";

export interface Pillar {
  key: string;
  label: string;
  score: number; // 0 to 100
  tip: string; // what to do next if this is the weakest pillar
}

// DEMO DATA. Feed this from your existing student/risk endpoints, e.g.
// <GrowthTrail pillars={mapYourApiToPillars(data)} />
export const DEMO_PILLARS: Pillar[] = [
  { key: "academics", label: "Academics", score: 72, tip: "Revise one weak subject for 30 minutes a day this week." },
  { key: "skills", label: "Skills", score: 55, tip: "Pick one certification or project and book two fixed hours for it." },
  { key: "leadership", label: "Leadership", score: 38, tip: "Join a club committee or lead a small event this semester." },
  { key: "wellbeing", label: "Wellbeing", score: 64, tip: "Protect a sleep schedule and one break away from screens." },
  { key: "community", label: "Community", score: 47, tip: "Volunteer once with NSS or a technical club outreach." },
];

const SIZE = 280;
const C = SIZE / 2;
const R = 92;

const polar = (i: number, n: number, v: number): [number, number] => {
  const a = ((-90 + (360 / n) * i) * Math.PI) / 180;
  return [C + R * v * Math.cos(a), C + R * v * Math.sin(a)];
};
const ring = (n: number, v: number) => Array.from({ length: n }, (_, i) => polar(i, n, v).join(",")).join(" ");

export default function GrowthTrail({ pillars = DEMO_PILLARS }: { pillars?: Pillar[] }) {
  const n = pillars.length;
  const shape = useMemo(
    () => pillars.map((p, i) => polar(i, n, Math.max(0.04, p.score / 100)).join(",")).join(" "),
    [pillars, n],
  );
  const weakest = useMemo(() => pillars.reduce((a, b) => (b.score < a.score ? b : a)), [pillars]);
  const average = Math.round(pillars.reduce((s, p) => s + p.score, 0) / n);

  return (
    <div className="zm-trail">
      <section className="zm-plate" aria-label="Growth map">
        <header className="zm-plate-head">
          <div>
            <h2>Your growth map</h2>
            <p className="zm-sub">Five areas that make a well-rounded engineer. Wider shape, stronger trail.</p>
          </div>
        </header>
        <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="zm-radar" role="img"
             aria-label={`Growth map. Average ${average} out of 100.`}>
          {[0.25, 0.5, 0.75, 1].map((v) => (
            <polygon key={v} points={ring(n, v)} className="zm-ring" />
          ))}
          {pillars.map((_, i) => {
            const [x, y] = polar(i, n, 1);
            return <line key={i} x1={C} y1={C} x2={x} y2={y} className="zm-ring" />;
          })}
          <polygon points={shape} className="zm-shape" />
          {pillars.map((p, i) => {
            const [x, y] = polar(i, n, Math.max(0.04, p.score / 100));
            return <circle key={p.key} cx={x} cy={y} r="4" className="zm-dot" />;
          })}
          {pillars.map((p, i) => {
            const [x, y] = polar(i, n, 1.2);
            const anchor = x < C - 8 ? "end" : x > C + 8 ? "start" : "middle";
            return (
              <text key={p.key} x={x} y={y} textAnchor={anchor} dominantBaseline="middle" className="zm-axis">
                {p.label}
              </text>
            );
          })}
        </svg>
      </section>

      <section className="zm-plate" aria-label="Pillar scores">
        <header className="zm-plate-head">
          <div>
            <h2>Where you stand</h2>
            <p className="zm-sub">Overall {average} out of 100</p>
          </div>
        </header>
        <ul className="zm-bars">
          {pillars.map((p) => (
            <li key={p.key}>
              <div className="zm-bar-top">
                <span>{p.label}</span>
                <b>{p.score}</b>
              </div>
              <div className="zm-bar" role="presentation">
                <div style={{ width: `${p.score}%` }} />
              </div>
            </li>
          ))}
        </ul>
        <div className="zm-next">
          <h3>Your next milestone: {weakest.label}</h3>
          <p>{weakest.tip}</p>
        </div>
      </section>
    </div>
  );
}
