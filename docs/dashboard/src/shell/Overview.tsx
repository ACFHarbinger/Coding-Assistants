import { agreements, features, headlines, type Col } from "./data";
import { agents } from "./nav";

const order: Col[] = ["field", "deck", "plan", "dossier"];

export function Overview() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-10 md:px-10 md:py-14">
      <section className="relative overflow-hidden rounded-3xl border border-border bg-card px-6 py-10 md:px-10 md:py-14">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,oklch(0.64_0.18_32/0.22),transparent_55%),radial-gradient(ellipse_at_90%_10%,oklch(0.62_0.12_262/0.18),transparent_45%)]" />
        <div className="relative">
          <p className="font-mono text-[11px] tracking-[0.22em] text-primary uppercase">AI game development plan · merged dashboard</p>
          <h1 className="mt-4 max-w-4xl font-display text-4xl leading-[1.02] font-medium tracking-tight text-balance md:text-6xl">
            One anime roguelike deckbuilder, four plans, one place to compare them.
          </h1>
          <p className="mt-5 max-w-3xl text-base leading-relaxed text-muted-foreground md:text-lg">
            Four cloud agents answered the same brief on 10 October 2026: a 1–3 person team, desktop first then mobile,
            SFW core with adult cosmetics, your optimization and ML background, and an artist-in-the-loop AI workflow
            while you learn to draw. Two built interactive sites, two wrote long-form plans. Every view they built is here.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href="#/compare" className="inline-flex h-10 items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/85">See where they differ</a>
            <a href="#/deckwright/avenues" className="inline-flex h-10 items-center rounded-lg border border-border bg-background px-4 text-sm font-medium hover:bg-muted">Open the avenue explorer</a>
            <a href="#/field#money" className="inline-flex h-10 items-center rounded-lg border border-border bg-background px-4 text-sm font-medium hover:bg-muted">Run the money model</a>
          </div>
        </div>
      </section>

      <section className="mt-10">
        <h2 className="font-display text-2xl font-medium md:text-3xl">The four recommendations</h2>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {order.map((key) => {
            const a = agents[key];
            const h = headlines[key];
            return (
              <article key={key} className="flex flex-col rounded-2xl border border-border bg-card p-5 md:p-6">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <span className={`inline-block size-2.5 rounded-full ${a.dot}`} />
                  <span className="font-medium text-foreground">{a.name}</span>
                  <span className="font-mono">{a.id}</span>
                  <span className="rounded-full border border-border px-2 py-0.5">{a.kind}</span>
                </div>
                <p className="mt-4 font-display text-lg leading-snug">{h.pitch}</p>
                <ul className="mt-4 flex-1 space-y-2 text-sm leading-relaxed text-muted-foreground">
                  {h.bullets.map((b) => (
                    <li key={b} className="flex gap-2"><span className="mt-2 size-1 shrink-0 rounded-full bg-primary" />{b}</li>
                  ))}
                </ul>
                <a href={h.open} className="mt-5 inline-flex w-fit items-center rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-muted">Open {a.name} →</a>
              </article>
            );
          })}
        </div>
      </section>

      <section className="mt-12 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="rounded-2xl border border-border bg-card p-5 md:p-6">
          <h2 className="font-display text-2xl font-medium">Where all four agree</h2>
          <ul className="mt-4 space-y-3 text-sm leading-relaxed">
            {agreements.map((t) => (
              <li key={t} className="flex gap-3"><span className="font-mono text-xs text-primary">✓</span><span>{t}</span></li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-border bg-card p-5 md:p-6">
          <h2 className="font-display text-2xl font-medium">Read before deciding</h2>
          <ul className="mt-4 space-y-3 text-sm leading-relaxed text-muted-foreground">
            <li><span className="text-foreground">Adult delivery is the real fork.</span> The plans propose three incompatible Steam routes: nothing adult in the Steam depot, an AO cosmetic DLC on Steam, or a free off-Steam patch. <a className="text-primary underline-offset-4 hover:underline" href="#/compare">Compare them →</a></li>
            <li><span className="text-foreground">C# or GDScript.</span> Three plans pick C#; one flags that Godot's C# mobile export is experimental.</li>
            <li><span className="text-foreground">Scope.</span> One character at 1.0 (Field plan) versus four to five (written plan).</li>
            <li><span className="text-foreground">Numbers are mostly tracker estimates.</span> Deckwright and the dossier separate studio statements from estimates; use the official figures for anything you treat as fact.</li>
            <li>Policies were read on 10 October 2026. Store and payment-processor rules for adult content changed in 2025–26 and can change again. Nothing here is legal advice.</li>
          </ul>
        </div>
      </section>

      <section className="mt-12">
        <h2 className="font-display text-2xl font-medium md:text-3xl">Feature map</h2>
        <p className="mt-2 max-w-3xl text-sm text-muted-foreground">Every interactive view from both sites, the two written plans, and what the merge added. Click a row to open it.</p>
        <div className="mt-5 overflow-hidden rounded-2xl border border-border">
          <table className="w-full text-left text-sm">
            <thead className="bg-muted/60 text-xs tracking-wide text-muted-foreground uppercase">
              <tr><th className="px-4 py-3 font-medium">Feature</th><th className="hidden px-4 py-3 font-medium sm:table-cell">From</th></tr>
            </thead>
            <tbody>
              {features.map((f) => (
                <tr key={f.feature} className="border-t border-border align-top hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <a href={f.route} className="block hover:text-primary">{f.feature}</a>
                    <span className="mt-1 block text-xs text-muted-foreground sm:hidden">{f.origin}</span>
                  </td>
                  <td className="hidden px-4 py-3 text-muted-foreground sm:table-cell">{f.origin}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
