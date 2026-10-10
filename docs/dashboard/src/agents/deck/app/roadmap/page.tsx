import type { Metadata } from "next";
import { PageIntro } from "@/components/page-intro";

export const metadata: Metadata = {
  title: "Roadmap",
  description:
    "Phases, exit tests, and a first-month checklist for a small deckbuilder team.",
};

const phases = [
  {
    id: "00",
    name: "Paper",
    exit: "You play your own twelve-card fight twice in one evening without inventing a rule mid-hand.",
    stop: "You are bored and the fix you want is a theme, a coat of paint, or a third mechanic. Stop and change the puzzle.",
    work: "Index cards. One enemy pattern. A coin for hidden intent if you are trying Forecast. No software.",
  },
  {
    id: "01",
    name: "Ugly digital",
    exit: "One turn resolves from data. A script has printed a win rate from two hundred seeded games.",
    stop: "You are polishing rectangles, writing lore, or installing a model. The log is the milestone.",
    work: "Godot or Unity, five UI blocks, JSON cards, Python or TypeScript harness.",
  },
  {
    id: "02",
    name: "One finished picture",
    exit: "A clothed silhouette reads at 160 pixels, and you drew it, and the style bible is one page.",
    stop: "The only version of the character that works is the explicit one. That is a failed silhouette. Draw the coat again.",
    work: "Krita, construction, no generation on this picture.",
  },
  {
    id: "03",
    name: "Vertical slice",
    exit: "Ten people who already like this genre finish a run and at least three ask to go again. You watched without explaining.",
    stop: "You need to narrate the UI for them to finish. Fix the UI. Do not add a chapter.",
    work: "One fighter, one act, one boss, about thirty cards, eight real illustrations, the rest typed frames.",
  },
  {
    id: "04",
    name: "Public SFW demo",
    exit: "A Steam page exists. The demo is on itch. You can say, in one sentence, what the forecast is for.",
    stop: "Wishlists are a signal you set in advance, not a law. A few thousand before a festival, and something on the order of five to ten thousand by a paid launch, is a common indie heuristic for “not invisible.” If you are far under your own line, change the capsule or the first minute. Do not buy ads against a fuzzy gif.",
    work: "Capsule, trailer of the real slice, a build that does not contain Private assets.",
  },
  {
    id: "05",
    name: "Desktop 1.0 or a disciplined Early Access",
    exit: "The content envelope from the avenue explorer is in the game, the foundry is clean, and a stranger can win and lose for an evening.",
    stop: "Early Access while act one is still a prototype. Slay the Spire 2 can survive a mixed launch. You are not that studio yet.",
    work: "Price near $19.99 if it looks finished. Small launch discount. Patch notes a human wrote.",
  },
  {
    id: "06",
    name: "Private pack",
    exit: "It is a separate SKU. Unpublishing it leaves the base game up. Every character in it is the adult from the bible.",
    stop: "Any design that is fun only with the pack installed. Fold that design into Wardrobe or cut it.",
    work: "Extra layers, victory stills, frames. A lawyer if this SKU is load-bearing money. A re-read of Steam, GOG, and your payment processor that month.",
  },
  {
    id: "07",
    name: "Mobile, SFW",
    exit: "The phone binary has no Private bytes. A CI check fails the build if the forbidden path is present. It is a premium purchase.",
    stop: "Porting before the desktop game is a game. A bad PC deckbuilder does not become a good phone game.",
    work: "Touch targets, one-thumb play, the same seeds, no ads. Consoles only after this, with a porter, for the same SFW build.",
  },
];

export default function RoadmapPage() {
  return (
    <div>
      <PageIntro
        kicker="05 · Roadmap"
        title="Exit tests, not a calendar you will miss."
        lede="The avenue explorer’s month range is the envelope. These phases are the gates inside it. A phase is done when the exit is true, including the drawing phases, which run beside the code rather than after it."
      />

      <ol className="flex flex-col gap-3">
        {phases.map((phase) => (
          <li
            key={phase.id}
            className="grid gap-3 rounded-xl bg-card p-4 ring-1 ring-foreground/10 md:grid-cols-[4rem_minmax(0,1fr)]"
          >
            <p className="font-mono text-sm text-primary">{phase.id}</p>
            <div>
              <h2 className="text-2xl">{phase.name}</h2>
              <p className="mt-2 text-sm leading-relaxed">
                <span className="font-medium text-foreground">Exit. </span>
                <span className="text-muted-foreground">{phase.exit}</span>
              </p>
              <p className="mt-2 text-sm leading-relaxed">
                <span className="font-medium text-foreground">Stop if. </span>
                <span className="text-muted-foreground">{phase.stop}</span>
              </p>
              <p className="mt-2 text-sm leading-relaxed">
                <span className="font-medium text-foreground">Work. </span>
                <span className="text-muted-foreground">{phase.work}</span>
              </p>
            </div>
          </li>
        ))}
      </ol>

      <section className="mt-14">
        <h2 className="text-3xl">The first month, on a Monday</h2>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {monday.map((item) => (
            <article
              key={item.title}
              className="rounded-xl border border-border p-4"
            >
              <h3 className="text-xl">{item.title}</h3>
              <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-sm leading-relaxed text-muted-foreground">
                {item.points.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section className="mt-14 max-w-3xl">
        <h2 className="text-3xl">Team shapes</h2>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          One person: you are designer, programmer, and art director. The
          envelope is one fighter and a short card pool. Explicit work is a
          second year, not a milestone you need to feel productive. Two people:
          one of you owns the foundry and the rules, one owns pictures, and you
          swap critiques. Do not both learn Godot and both learn heads in the
          same month. Three people: add a technical artist or someone who will
          actually run playtests and the store page. A third programmer, before
          the paper game is fun, is how the scope grows a companion system you
          cannot illustrate.
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Cash is the small bill: the Steam app fee, a domain, Krita at no
          cost, a Clip Studio license when you earn it, a GPU you may already
          have so adult studies are not uploaded. The large bill is the months.
          Video Game Insights’ hobbyist sketch, about $50,000 in a first year,
          is a pleasant surprise, not rent. Keep the job, or keep a runway that
          assumes the median, until strangers finish runs without you in the
          room.
        </p>
      </section>
    </div>
  );
}

const monday = [
  {
    title: "Week 1",
    points: [
      "Twelve paper cards and one enemy. Play it.",
      "Write the age rule and the three cosmetic grades on one page.",
      "Install Godot. Do not install a model.",
      "Five heads in Krita. Construction only.",
    ],
  },
  {
    title: "Week 2",
    points: [
      "One digital turn, driven by data.",
      "A seeded script and a printed win rate, even an embarrassing one.",
      "One grayscale silhouette at card size, clothed.",
    ],
  },
  {
    title: "Week 3",
    points: [
      "The effect interface, three effects, an agent allowed to add two more in that shape.",
      "A balance note in the repo: what epsilon you will care about later.",
      "Boxes and a head every day. Still no generation.",
    ],
  },
  {
    title: "Week 4",
    points: [
      "A friend plays the paper or the rectangles. You take notes in their words.",
      "Decide Forecast, lanes, or party, and delete the other two from the design doc.",
      "If you are bored, you found out cheaply. Change the puzzle before month two.",
    ],
  },
];
