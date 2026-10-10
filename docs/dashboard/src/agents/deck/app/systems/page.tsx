import type { Metadata } from "next";
import { PageIntro } from "@/components/page-intro";
import { Badge } from "@/components/ui/badge";

export const metadata: Metadata = {
  title: "Systems",
  description:
    "Where mathematical optimization and machine learning belong in a small-team deckbuilder.",
};

const systems = [
  {
    tier: "Build with the prototype",
    name: "A seeded combat log",
    body: "Every fight is a pure function of a seed, a deck, and a policy. The RNG is explicit. The log is JSON. Two hundred random games that print a win rate are worth more, in week three, than a neural net. Without this, every later idea is a feeling.",
  },
  {
    tier: "Build with the prototype",
    name: "Marginal card report",
    body: "Add one card to a fixed baseline deck, play a few thousand games with a dumb-but-legal policy and a greedy heuristic, and record the change in win rate, variance, and turn count. A pull request that moves a number past an epsilon you chose fails CI unless the commit message is a design note. You are the designer. The threshold is the test.",
  },
  {
    tier: "Build once twenty cards exist",
    name: "Power-budget solver",
    body: "Ablate each effect primitive and fit a curve from energy to win rate, so a primitive has an empirical cost. An integer program then asks whether a card’s printed cost matches the sum of its primitives, whether a common outruns a rare, and whether each fighter has a fifteen-card core that a heuristic can win with inside a band. OR-Tools or any real MIP solver, in the Python sidecar. The fantasy of the card stays in your head. The residual is what you look at on Monday.",
  },
  {
    tier: "Build once twenty cards exist",
    name: "Encounter search",
    body: "An enemy pattern is a short string over a small alphabet: hit for N, guard, apply a debuff, spend a turn charging. Search for strings whose win rate against the heuristic sits in a band you chose, and whose turns often contain two player lines within ten points of each other. That second term is the product. A fight the bot always wins, or a fight with one obvious line, both fail. This is constrained search. It is not a language model writing a boss.",
  },
  {
    tier: "The mechanic itself",
    name: "Forecast, measured against an oracle",
    body: "The player sees a small distribution over the enemy’s next intent. Cards buy a look, collapse a branch, or pay off if the player named the branch. Offline, compute the regret of that information set against a perfect-information oracle. If the oracle’s advantage is enormous, the cloud is decoration and the fight is a guess. If the advantage is tiny, you showed too much. Tune the window until the puzzle is real. Put the probabilities on the screen in plain numbers. This genre respects a designer who is not cheating.",
  },
  {
    tier: "After strangers are playing",
    name: "A playtest policy",
    body: "Log your own runs, opt-in, and train a small policy by imitation or by self-play on the simulator. Its job is to find broken combos at 3 a.m. so you do not need forty testers. It ships as a tool. It does not ship as a marketing sentence until it is actually better than the heuristic on the metrics you published.",
  },
  {
    tier: "After strangers are playing",
    name: "A synergy map for the designer",
    body: "Embed cards by their effect vectors, not by fluffy text. The UI shows near-duplicates and missing answers: a lot of draw, no exhaust; a lot of block, nothing that punishes it. You decide which hole is a feature. Clustering is a lens. It is not a content generator.",
  },
  {
    tier: "Only if the game earns it",
    name: "A loss, explained",
    body: "After a defeat, show the line the search thinks mattered: you were one block short of the turn-four multi-hit in most winning lines. Players of this genre like this. It is also easy to make smug and wrong. Ship it when the search agrees with good players, not when the model is new.",
  },
];

export default function SystemsPage() {
  return (
    <div>
      <PageIntro
        kicker="04 · Systems"
        title="Use the math where a deckbuilder is already a math problem."
        lede="The unfair advantage is not an “AI opponent” on the store page. It is a studio that can tell, overnight, whether a card is lying about its cost. The player-facing expression of that skill is a combat puzzle about partial information, with probabilities you would be willing to defend."
      />

      <div className="grid gap-3">
        {systems.map((system) => (
          <article
            key={system.name}
            className="grid gap-2 rounded-xl bg-card p-4 ring-1 ring-foreground/10 md:grid-cols-[14rem_minmax(0,1fr)]"
          >
            <div>
              <Badge variant="outline">{system.tier}</Badge>
              <h2 className="mt-2 text-2xl">{system.name}</h2>
            </div>
            <p className="text-sm leading-relaxed text-muted-foreground md:pt-1">
              {system.body}
            </p>
          </article>
        ))}
      </div>

      <section className="mt-14 grid gap-8 lg:grid-cols-2">
        <div>
          <h2 className="text-3xl">Architecture</h2>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            Godot, or Unity if consoles forced that choice, runs the game.
            Cards are data. A sidecar — Python with a MIP solver, or TypeScript
            if that is the language you will actually maintain — imports that
            data and writes reports. The sidecar is not in the player build.
            Telemetry, if you add it, is opt-in, aggregate, and described in
            the store page. You publish balance notes the way Mega Crit
            publishes patch notes. The notes are part of the product in this
            genre.
          </p>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            Determinism is the constraint that makes the rest possible. If a
            fight cannot be replayed from a seed, you do not have a foundry.
            You have anecdotes.
          </p>
        </div>
        <div>
          <h2 className="text-3xl">Leave these out</h2>
          <ul className="mt-3 flex flex-col gap-2 text-sm leading-relaxed text-muted-foreground">
            <li>A language model that writes card text at runtime. It breaks the budget, and it trips Steam’s live-generation rules.</li>
            <li>Personalized drop rates. The genre’s players will notice, and they will be right to leave.</li>
            <li>A difficulty that secretly changes because a model thinks the player is bored. Offer a visible ascension. Let them choose.</li>
            <li>Training on gameplay you did not disclose. The opt-in is the feature.</li>
            <li>Spending the first three months on a learned agent before the paper game is fun. A greedy heuristic is enough to catch a card that says 1 and costs 4.</li>
          </ul>
        </div>
      </section>

      <section className="mt-14 max-w-3xl">
        <h2 className="text-3xl">What “forecast” feels like in the hand</h2>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          The enemy has committed to a hidden intent drawn from a distribution
          you can see: 50% a heavy hit, 30% a guard, 20% a debuff. You have
          three energy. Scout spends one and names the branch. Bind spends two
          and deletes the heavy hit from the support, at the cost of the turn
          you might have needed to block it. Answer is a card that is weak
          unless you named the branch correctly, in which case it is the turn.
          None of this needs a network. It needs a distribution small enough to
          read, and a foundry honest enough to tell you when the optimal line
          is “always block.” If the optimal line is always block, you cut a
          number. That is the job your background is for.
        </p>
      </section>
    </div>
  );
}
