const playerFacing = [
  {
    name: "Seed auditor",
    body: "A daily or custom seed is rejected when a strong heuristic’s solved difficulty falls outside a band you set. Players feel fairness. You are running a constrained optimization at content-build time, not an LLM in the fight.",
  },
  {
    name: "Run ledger",
    body: "After a loss, a shallow search offers one counterfactual: the defensive card on turn four survives the hit the attack did not. It is a search result with a depth limit, written in your effect grammar, so it cannot hallucinate a rule.",
  },
  {
    name: "Sparring",
    body: "A heuristic plays your deck against a test dummy so you can try a build. Campaign enemies stay hand-authored puzzles. The fantasy is the puzzle, the way Into the Breach’s fantasy is the puzzle.",
  },
];

const lab = [
  {
    name: "Power budget",
    body: "Each card is a vector of costs and effects inside a template a designer wrote. A small linear or integer program proposes legal numbers. It does not invent the template.",
  },
  {
    name: "Inclusion effects",
    body: "A portfolio of heuristics plays a hundred thousand seeded fights. Logistic regression, or a Shapley-style attribution, flags cards whose presence moves win rate outside the band you wanted.",
  },
  {
    name: "Unbounded combo search",
    body: "Maximize damage subject to energy, draw, and exhaust. If the objective is unbounded, the set is broken. This catches the infinite before a streamer does.",
  },
  {
    name: "Offline calibration",
    body: "Playtest logs update encounter weights inside a hand-authored pool. A contextual bandit can rank the pool. It cannot add a new enemy.",
  },
];

export function Systems() {
  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-border bg-card p-5 md:p-6">
        <h3 className="font-display text-2xl font-medium">The architecture that makes the lab real</h3>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          Write the rules once, in C#, inside the Godot .NET project. Effects are
          data plus a closed set of operations: deal, block, draw, apply, move,
          exhaust. Randomness is an explicit stream keyed by the run seed.
          Presentation never rolls its own dice. A <span className="font-mono text-xs">dotnet test</span> project
          references that assembly and plays fights with no window open. Python
          enters only after the log exists.
        </p>
        <pre className="mt-4 overflow-x-auto rounded-xl bg-background p-4 font-mono text-xs leading-relaxed text-[oklch(0.84_0.04_90)]">
{`cards.json          designer-owned templates
sim/                C# rules, seeded, no engine types
godot/              UI, animation, audio, input
tests/              property tests and batch self-play
notebooks/          pandas, regression, the combo LP`}
        </pre>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <List
          title="Worth showing to a player"
          items={playerFacing}
        />
        <List title="Worth keeping in the lab" items={lab} />
      </div>

      <div className="rounded-2xl border border-primary/40 bg-card p-5">
        <h3 className="font-display text-xl font-medium">Leave these out of the shipping game</h3>
        <ul className="mt-3 grid gap-2 text-sm leading-relaxed md:grid-cols-2">
          <li>LLM-written card text at runtime. It will break the effect grammar, and live-generated text is a Steam disclosure plus a guardrail problem.</li>
          <li>Image generation during play. Quality will drift, and live-generated adult imagery is prohibited on Steam.</li>
          <li>An AI dungeon master. The genre’s enemies are readable patterns. An opaque policy network is a worse enemy.</li>
          <li>A second simulation in Python “for research.” It will disagree with the game, and you will trust the wrong one.</li>
        </ul>
      </div>
    </div>
  );
}

function List({
  title,
  items,
}: {
  title: string;
  items: { name: string; body: string }[];
}) {
  return (
    <div className="rounded-2xl border border-border bg-card p-5">
      <h3 className="font-display text-xl font-medium">{title}</h3>
      <ul className="mt-4 space-y-4">
        {items.map((item) => (
          <li key={item.name}>
            <p className="font-medium">{item.name}</p>
            <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
              {item.body}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}
