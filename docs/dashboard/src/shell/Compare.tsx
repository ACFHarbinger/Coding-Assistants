import { useState } from "react";
import { differences, numbers, type Col } from "./data";
import { agents } from "./nav";

const cols: Col[] = ["field", "deck", "plan", "dossier"];
const impactStyle = {
  high: "border-[oklch(0.64_0.18_32/0.5)] text-[oklch(0.64_0.18_32)]",
  medium: "border-border text-foreground",
  low: "border-border text-muted-foreground",
} as const;

export function Compare() {
  const [only, setOnly] = useState<"all" | "high">("all");
  const rows = differences.filter((d) => only === "all" || d.impact === "high");
  return (
    <div className="mx-auto max-w-7xl px-5 py-10 md:px-10 md:py-14">
      <p className="font-mono text-[11px] tracking-[0.22em] text-primary uppercase">Merged view</p>
      <h1 className="mt-3 font-display text-4xl font-medium tracking-tight md:text-5xl">Where the plans differ</h1>
      <p className="mt-4 max-w-3xl text-muted-foreground">
        Each cell paraphrases or quotes that plan's own files. The note under each row says why it matters.
        The number checks below show the same market facts as each agent reported them.
      </p>

      <div className="mt-6 flex flex-wrap items-center gap-2" role="group" aria-label="Filter decisions">
        {(["all", "high"] as const).map((v) => (
          <button key={v} type="button" onClick={() => setOnly(v)}
            className={`rounded-full border px-3 py-1.5 text-sm ${only === v ? "border-primary bg-primary text-primary-foreground" : "border-border bg-card hover:bg-muted"}`}>
            {v === "all" ? `All decisions (${differences.length})` : `High impact only (${differences.filter((d) => d.impact === "high").length})`}
          </button>
        ))}
      </div>

      <div className="mt-6 space-y-5">
        {rows.map((d) => (
          <article key={d.topic} className="rounded-2xl border border-border bg-card">
            <header className="flex flex-wrap items-center gap-3 border-b border-border px-5 py-4">
              <h2 className="font-display text-xl font-medium">{d.topic}</h2>
              <span className={`rounded-full border px-2 py-0.5 font-mono text-[10px] tracking-[0.14em] uppercase ${impactStyle[d.impact]}`}>{d.impact} impact</span>
            </header>
            <div className="grid gap-px bg-border sm:grid-cols-2 xl:grid-cols-4">
              {cols.map((c) => (
                <div key={c} className="bg-card px-5 py-4">
                  <p className="flex items-center gap-2 font-mono text-[10px] tracking-[0.14em] text-muted-foreground uppercase">
                    <span className={`inline-block size-2 rounded-full ${agents[c].dot}`} />{agents[c].name}
                  </p>
                  <p className="mt-2 text-sm leading-relaxed">{d.cells[c]}</p>
                </div>
              ))}
            </div>
            <p className="border-t border-border bg-muted/40 px-5 py-3 text-sm leading-relaxed text-muted-foreground">{d.note}</p>
          </article>
        ))}
      </div>

      <h2 id="numbers" className="mt-14 scroll-mt-20 font-display text-3xl font-medium">Number checks</h2>
      <p className="mt-2 max-w-3xl text-sm text-muted-foreground">Same facts, four write-ups. Most gaps come from different trackers, dates, or series.</p>
      <div className="mt-5 overflow-x-auto rounded-2xl border border-border">
        <table className="w-full min-w-[60rem] text-left text-sm">
          <thead className="bg-muted/60 text-xs tracking-wide text-muted-foreground uppercase">
            <tr>
              <th className="px-4 py-3 font-medium">Claim</th>
              {cols.map((c) => <th key={c} className="px-4 py-3 font-medium">{agents[c].name}</th>)}
              <th className="px-4 py-3 font-medium">Reading</th>
            </tr>
          </thead>
          <tbody>
            {numbers.map((n) => (
              <tr key={n.claim} className="border-t border-border align-top">
                <td className="px-4 py-3 font-medium">{n.claim}</td>
                {cols.map((c) => <td key={c} className="px-4 py-3 text-muted-foreground">{n.cells[c]}</td>)}
                <td className="px-4 py-3">{n.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
