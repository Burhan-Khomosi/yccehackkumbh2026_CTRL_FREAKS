import { useState } from "react";
import ChatGuide from "./ChatGuide";
import DocumentVault from "./DocumentVault";
import GrowthTrail from "./GrowthTrail";
import type { Pillar } from "./GrowthTrail";
import "./zeromile.css";

type Tab = "trail" | "guide" | "vault";

const TABS: { id: Tab; label: string }[] = [
  { id: "trail", label: "Growth Trail" },
  { id: "guide", label: "Ask the Guide" },
  { id: "vault", label: "Document Vault" },
];

interface Props {
  studentName?: string;
  pillars?: Pillar[];
}

/** Mount this anywhere in your app: <ZeroMileHub studentName="Aarav" /> */
export default function ZeroMileHub({ studentName, pillars }: Props) {
  const [tab, setTab] = useState<Tab>("trail");
  // A tab is built the first time it is opened, then kept alive (just hidden),
  // so the chat conversation survives switching tabs and unused tabs cost nothing.
  const [opened, setOpened] = useState<Set<Tab>>(new Set(["trail"]));

  const go = (t: Tab) => {
    setTab(t);
    setOpened((s) => (s.has(t) ? s : new Set(s).add(t)));
  };

  return (
    <div className="zm-root">
      <div className="zm-wrap">
        <header className="zm-head">
          <div className="zm-brand">
            <svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true">
              <path d="M8 40V18a14 14 0 0 1 28 0v22z" fill="#f7f9f4" stroke="#10352d" strokeWidth="2.5" />
              <path d="M8 18a14 14 0 0 1 28 0z" fill="#f28c0f" stroke="#10352d" strokeWidth="2.5" />
              <text x="22" y="34" textAnchor="middle" fontSize="13" fontWeight="800" fill="#10352d">0</text>
            </svg>
            <div>
              <h1>Zero Mile</h1>
              <p>Every distance is measured from where you stand today.</p>
            </div>
          </div>

          <nav className="zm-tabs" role="tablist" aria-label="Sections">
            {TABS.map((t) => (
              <button
                key={t.id}
                role="tab"
                id={`zm-tab-${t.id}`}
                aria-selected={tab === t.id}
                aria-controls={`zm-panel-${t.id}`}
                className="zm-tab"
                onClick={() => go(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </header>

        <main>
          {opened.has("trail") && (
            <div role="tabpanel" id="zm-panel-trail" aria-labelledby="zm-tab-trail" hidden={tab !== "trail"}>
              <GrowthTrail pillars={pillars} />
            </div>
          )}
          {opened.has("guide") && (
            <div role="tabpanel" id="zm-panel-guide" aria-labelledby="zm-tab-guide" hidden={tab !== "guide"}>
              <ChatGuide studentName={studentName} />
            </div>
          )}
          {opened.has("vault") && (
            <div role="tabpanel" id="zm-panel-vault" aria-labelledby="zm-tab-vault" hidden={tab !== "vault"}>
              <DocumentVault />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
