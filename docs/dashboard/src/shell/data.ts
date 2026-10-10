// Merged-view content. Every claim is quoted or paraphrased from the four agents' own files;
// the "where" column names the file so it can be checked. Nothing here is new research.
export type Col = "field" | "deck" | "plan" | "dossier";

export const headlines: Record<Col, { pitch: string; open: string; bullets: string[] }> = {
  field: {
    pitch: "Sell one premium, all-ages desktop game on Steam at about $18–$20, built in Godot 4 with one C# rules assembly shared by the game and a balance lab.",
    open: "#/field",
    bullets: [
      "Hook: encounters designed like optimization problems, plus a post-run ledger showing one true counterfactual.",
      "Ship one character; SFW mobile port after desktop 1.0.",
      "Adult wardrobe later, as a separate build on a store whose processor allows it, never in the Steam depot.",
      "Draw in Krita for months before an agent paints inside your lines.",
    ],
  },
  deck: {
    pitch: "Ship a finished premium deckbuilder on Godot 4, desktop first, with the optimization work in an external balance foundry and a combat puzzle about partial information.",
    open: "#/deckwright",
    bullets: [
      "Avenue explorer recomputes engine, stores, scope and the first 90 days from seven constraints (default: two people at half time, C# in Godot, painted stills).",
      "Base game complete with zero adult assets; explicit art is a separate desktop pack absent from the phone build.",
      "Every character an adult, written down as such; no school setting or uniforms in any pack.",
      "24-week drawing apprenticeship, 60–90 minutes a day, beside the prototype.",
    ],
  },
  plan: {
    pitch: "Steam-first, premium, SFW-core anime deckbuilder with an opt-in adult cosmetic layer, built on Godot 4.6 around a simulation-first rules engine; mobile (SFW) after PC 1.0.",
    open: "#/docs/plan/00-executive-summary",
    bullets: [
      "GDScript first; port hot paths to C# or Rust only if simulation throughput demands it.",
      "1 character at demo, 3 at Early Access, 4–5 at 1.0; $14.99–19.99 EA, $19.99–24.99 at 1.0.",
      "Adult layer as a free off-Steam patch (Kagura model) and/or full edition on DLsite / own store, with a separate legal entity and bank account.",
      "Cash budget to 1.0 (ex-salaries): about $12k lean, about $60k standard.",
    ],
  },
  dossier: {
    pitch: "Premium single-player deckbuilder, two SKUs from one codebase: SFW core plus a cosmetic-only, separable 18+ pack, on Godot 4.x + C# with an engine-agnostic, event-sourced rules core.",
    open: "#/docs/dossier/00-executive-summary",
    bullets: [
      "Adult release Option A: M-rated Steam base + AO cosmetic DLC; Option B (split 18+ edition on GOG/DLsite/direct) kept as a config switch.",
      "$14.99 PC (EA $12.99–14.99), $4.99–9.99 adult pack, mobile SFW $7.99–9.99.",
      "Start solo through the prototype gate; you + artist at the vertical-slice gate.",
      "Budgets: Lean $9–30K, Standard $25–65K, Funded $70–230K (cash, ex-salaries); gates 0–4 with numeric pass marks.",
    ],
  },
};

export const agreements: string[] = [
  "Premium, single-player, desktop-first on Steam; mobile is a later SFW-only port (Apple and Google ban explicit content).",
  "Godot 4 is the recommended engine in all four (Unity 6 is the fallback for mobile/console certainty).",
  "The rules engine is deterministic and headless so simulations, tests and balance search can run without the game window.",
  "Optimization and ML belong offline (balance, seed/encounter search, playtest agents), not as runtime generative content.",
  "Adult material is cosmetic only, never gameplay-gating, and kept out of the SFW build and the phone build.",
  "Every character is an adult by design; the processor-refused themes are a hard line.",
  "AI art sits inside an artist-led workflow (Krita, ComfyUI, Blender, MCP bridges): you draw first, models execute on your work, everything shipped is human-finished and disclosed.",
  "The genre is booming and saturated: ~1,604 tagged titles, top 10 hold ~67% of reviews, median lifetime gross ~$19k. Budget for the small outcome.",
];

export type Diff = { topic: string; impact: "high" | "medium" | "low"; cells: Record<Col, string>; note: string };

export const differences: Diff[] = [
  {
    topic: "How the adult layer reaches Steam players",
    impact: "high",
    cells: {
      field: "Nothing adult in the Steam depot. Adult edition is a separate build on a specialist store after 1.0. \"Do not bolt an off-store adult download onto the Steam build.\"",
      deck: "Separate desktop pack whose files are absent from the base game and the phone build.",
      plan: "SFW build on Steam; adult layer as a free off-Steam patch (Kagura model) and/or full edition on DLsite / own store.",
      dossier: "Option A: Steam M-rated base + AO cosmetic DLC (post-launch NSFW must be separately reviewed DLC). Notes off-site uncensor patches cannot be linked or promoted anywhere on Steam.",
    },
    note: "The written plan's off-Steam patch is the route the other two warn against. The dossier's Steam AO DLC and the Field plan's \"no adult assets in the Steam upload\" are also incompatible. Re-read Steam's current rules before choosing.",
  },
  {
    topic: "Rules-engine language",
    impact: "high",
    cells: {
      field: "One C# rules assembly called by the game and the lab.",
      deck: "C# in Godot by default (explorer also offers GDScript, TypeScript, Rust).",
      plan: "GDScript first; C# or Rust GDExtension only if sim throughput demands it.",
      dossier: "Godot 4.x + C# with a plain .NET core; flags that Godot's C# Android/iOS export is experimental and keeps a GDScript or Unity fallback for mobile.",
    },
    note: "Three plans pick C#; the written plan picks GDScript. The dossier's mobile-export caveat applies to the C# choice; the written plan says Android and iOS export are built in (true for GDScript).",
  },
  {
    topic: "Godot version cited",
    impact: "low",
    cells: { field: "Godot 4.x (pinned)", deck: "Godot 4", plan: "Godot 4.6 (Jan 2026; 4.7 in dev)", dossier: "Godot 4.7 stable (18 June 2026)" },
    note: "Snapshot-date drift between agents. Unverified here; pin whichever is current when you start.",
  },
  {
    topic: "Launch scope",
    impact: "high",
    cells: {
      field: "One character, one verb, three acts, ~70–90 cards at 1.0.",
      deck: "Scope computed by the avenue explorer from team size and pace.",
      plan: "1 character at demo, 3 at Early Access, 4–5 at 1.0 (StS1 precedent).",
      dossier: "Prototype: one character, ~40 cards; EA: character 1 complete, character 2 playable, ~200 cards; character 3 during EA.",
    },
    note: "One character at 1.0 versus four to five is the biggest scope difference between plans.",
  },
  {
    topic: "Price",
    impact: "medium",
    cells: {
      field: "$17.99 or $19.99 with a free demo.",
      deck: "Around $17.99–$19.99 if it looks finished.",
      plan: "$14.99–19.99 at EA, $19.99–24.99 at 1.0; mobile $9.99.",
      dossier: "$14.99 PC (EA $12.99–14.99); adult pack $4.99–9.99; mobile $7.99–9.99. $19.99 only with Monster Train-level production.",
    },
    note: "All are above the genre's $9.50 median launch price; the dossier is the most conservative.",
  },
  {
    topic: "Team and art learning",
    impact: "medium",
    cells: {
      field: "Roadmap per team size (1/2/3). Twelve months of drawing at five focused hours a week.",
      deck: "Default brief: two people at half time. 24-week apprenticeship, 60–90 minutes a day.",
      plan: "Team shapes in 07; from-zero curriculum tied to production milestones (06).",
      dossier: "Start solo; become you + artist at the vertical-slice gate. Realism-first fundamentals (Drawabox → Proko → stylisation).",
    },
    note: "Daily 60–90 min (Deckwright) is roughly twice the weekly practice time of the Field plan's five hours.",
  },
  {
    topic: "Budget",
    impact: "medium",
    cells: {
      field: "Contract only what gates the store page (composer, capsule, translation): \"thousands of dollars, not a second salary\".",
      deck: "No cash total; the explorer gives scope and timing envelopes.",
      plan: "Total to 1.0 ex-salaries ≈ $12k (lean) / ≈ $60k.",
      dossier: "Lean $9–30K → Standard $25–65K; Funded $70–230K.",
    },
    note: "The two written budgets overlap at the low end but use different tiers.",
  },
  {
    topic: "Wishlist gates",
    impact: "medium",
    cells: {
      field: "Wishlists and a Next Fest demo do the distribution work; talk to publishers with numbers.",
      deck: "A few thousand before a festival, about 5–10k by a paid launch (a heuristic, not a law).",
      plan: "Next Fest demo with ≥5k wishlists in hand; Early Access at ≥15k.",
      dossier: "Gate 2: 3,000+ wishlists in ~6 weeks; Gate 3: ≥15K (≥25K preferred) before a $14.99 EA launch.",
    },
    note: "Deckwright's 5–10k launch line is well below the two written plans' 15k EA gate.",
  },
];

export type NumberCheck = { claim: string; cells: Record<Col, string>; note: string };

export const numbers: NumberCheck[] = [
  {
    claim: "Slay the Spire 2",
    cells: {
      field: "≈7.1M Steam copies, $141.7M gross in four months of EA (Alinea, 9 Jul 2026); 57% positive.",
      deck: "Uses only Mega Crit's own figure: 3,000,000 sold in about a week. \"A lighthouse, not a budget.\"",
      plan: "3M in week one, ~7M (~$140M) by June; #1 Steam title by units 2026 YTD; ~10–12 person team.",
      dossier: "~$142M in four months of EA.",
    },
    note: "Consistent once you separate the official 3M/week figure from tracker estimates.",
  },
  {
    claim: "Balatro",
    cells: {
      field: "Playstack: 7M+ units across platforms (Oct 2025); a tracker estimates ~4.5M Steam copies.",
      deck: "Statista: 5M units by Jan 2025; mobile revenue above $9M.",
      plan: "~6M Steam units, plus ~3.1M downloads / ~$21M on mobile.",
      dossier: "~$21M on mobile.",
    },
    note: "Steam-only estimates range from ~4.5M to ~6M depending on tracker and date.",
  },
  {
    claim: "Chance of reaching 1,000 reviews",
    cells: {
      field: "About 1 in 9 released games (was 1 in 6 in Oct 2024).",
      deck: "1 in 9, but it counts the whole back catalog, so a new launch does not inherit an 11% chance.",
      plan: "~11% of released titles.",
      dossier: "About 5–8% of entrants, versus ~4% Steam-wide.",
    },
    note: "Same Savepoint snapshot; Deckwright and the dossier explain why the forward-looking odds are lower than 11%.",
  },
  {
    claim: "Release pace in the tag",
    cells: {
      field: "22× annual releases versus 2019; more than one tagged game a day.",
      deck: "Released titles 352 → 835 (Oct 2024 → Aug 2026).",
      plan: "253 shipped in the first 7.5 months of 2026 (~403/yr) vs 18 in 2019.",
      dossier: "143 → 224 → 316 tagged releases (2024 → 2025 → late Sep 2026).",
    },
    note: "The dossier uses a different release series from the other three, so its yearly counts are lower. Both show steep growth.",
  },
  {
    claim: "Typical outcome",
    cells: {
      field: "Median paid title's lifetime gross fell from ~$37,000 to ~$19,200.",
      deck: "Same ~$19,200 median for the tag; a median Steam release in 2025 reported at $249 gross.",
      plan: "~$37k → ~$19k; 40% clear 100 reviews.",
      dossier: "Tag median lifetime gross roughly halved to ~$19K.",
    },
    note: "Agreement. Deckwright adds the Steam-wide $249 median as a floor.",
  },
];

export type Feature = { feature: string; origin: string; route: string };

export const features: Feature[] = [
  { feature: "Merged shell: grouped sidebar, `/` filter, phone drawer, hash deep links, in-page anchors, palette switch (Original / Night / Paper)", origin: "Merge", route: "#/overview" },
  { feature: "Overview: the four recommendations side by side, agreements, feature map", origin: "Merge (content from all four)", route: "#/overview" },
  { feature: "Where the plans differ: decision table and number checks with each plan's wording", origin: "Merge (content from all four)", route: "#/compare" },
  { feature: "Hero with headline stats (22×, 67%, 57%) and the six defaults", origin: "Field plan", route: "#/field#thesis" },
  { feature: "Market: stat tiles, supply and attention bar charts, comps", origin: "Field plan", route: "#/field#market" },
  { feature: "Five-avenue switcher (fit, money, content, trade-offs, steps)", origin: "Field plan", route: "#/field#avenues" },
  { feature: "Storefront table for adult content (9 routes) and the one-sim-two-builds rules", origin: "Field plan", route: "#/field#distribution" },
  { feature: "Engine picker by priority plus tabbed comparison of four engines", origin: "Field plan", route: "#/field#stack" },
  { feature: "Systems: player-facing vs lab uses of optimization, repo layout, what to leave out", origin: "Field plan", route: "#/field#systems" },
  { feature: "Art lab: four-level artist/agent ladder, twelve-month practice plan", origin: "Field plan", route: "#/field#art" },
  { feature: "Roadmap by team size (1/2/3 people), first month, explicitly later", origin: "Field plan", route: "#/field#roadmap" },
  { feature: "Money model: Quiet / Noticed / Hit presets and eight sliders (copies, price, realization, store cut, team, months, cosmetic attach and price) → illustrative net and per-person monthly", origin: "Field plan", route: "#/field#money" },
  { feature: "Risk cards and source accordions", origin: "Field plan", route: "#/field#sources" },
  { feature: "Atlas home: recommended path and three fixed rules", origin: "Deckwright", route: "#/deckwright" },
  { feature: "Market page with comps and the yield scratch pad (copies × price slider, after-cut gross)", origin: "Deckwright", route: "#/deckwright/market" },
  { feature: "Avenue explorer: seven constraints → engine, stores, scope, warnings, first 90 days", origin: "Deckwright", route: "#/deckwright/avenues" },
  { feature: "Craft: 24-week apprenticeship and the Krita / ComfyUI / Blender workflow ladder", origin: "Deckwright", route: "#/deckwright/craft" },
  { feature: "Systems page: balance foundry and the forecast combat puzzle", origin: "Deckwright", route: "#/deckwright/systems" },
  { feature: "Roadmap of exit tests, risks page", origin: "Deckwright", route: "#/deckwright/roadmap" },
  { feature: "Source ledger with Official / Estimate / Policy / Secondary tags and inline citation links", origin: "Deckwright", route: "#/deckwright/sources" },
  { feature: "Written plan reader: nine documents plus README, cross-links kept, heading anchors", origin: "Written plan (reader added by the merge)", route: "#/docs/plan/00-executive-summary" },
  { feature: "Research dossier reader: nine documents plus README", origin: "Research dossier (reader added by the merge)", route: "#/docs/dossier/00-executive-summary" },
];
