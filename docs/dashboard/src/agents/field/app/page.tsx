import { ArtLab } from "@/components/art-lab";
import { Avenues } from "@/components/avenues";
import { Distribution } from "@/components/distribution";
import { Market } from "@/components/market";
import { Revenue } from "@/components/revenue";
import { Roadmap } from "@/components/roadmap";
import { Section } from "@/components/section";
import { SiteHeader } from "@/components/site-header";
import { Sources } from "@/components/sources";
import { Stacks } from "@/components/stacks";
import { Systems } from "@/components/systems";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { researchDate } from "@/lib/plan-data";

const defaults = [
  ["Avenue", "SFW premium on Steam. Adult wardrobe is a later, separate build."],
  ["Engine", "Godot 4 with one C# rules assembly, called by both the game and the lab."],
  ["Price", "$17.99 or $19.99, with a free demo. Clones live at $9.50. You are not a clone."],
  ["Hook", "Encounters designed like optimization problems, with a post-run ledger that shows one true counterfactual."],
  ["Art", "You draw for months before an agent paints inside your lines. Card art is a bust, readable at 300 pixels."],
  ["Scope", "One character, one verb, three acts. Mobile after desktop 1.0. No live image generation."],
];

export default function Home() {
  return (
    <div id="top">
      <SiteHeader />
      <main>
        <section className="relative overflow-hidden">
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,oklch(0.38_0.08_35/0.45),transparent_52%),radial-gradient(ellipse_at_80%_0%,oklch(0.32_0.05_250/0.28),transparent_42%)]" />
          <div className="relative mx-auto max-w-6xl px-5 pt-14 pb-16 md:px-8 md:pt-20 md:pb-24">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="secondary">Research dated {researchDate}</Badge>
              <Badge variant="outline">1–3 people · desktop first</Badge>
            </div>
            <h1 className="mt-6 max-w-4xl font-display text-5xl leading-[0.95] font-medium tracking-tight text-balance md:text-7xl">
              Build the deckbuilder the math wants. Dress it after it is fun.
            </h1>
            <p className="mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground">
              A working plan for an anime-style roguelike deckbuilder in the
              neighborhood of Slay the Spire and Monster Train. The market is
              large and top-heavy. Adult cosmetics can exist, and they cannot
              ride along to mobile. Your edge is the simulation, not a
              prompt-to-image slot machine.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild size="lg">
                <a href="#avenues">Compare the avenues</a>
              </Button>
              <Button asChild size="lg" variant="outline">
                <a href="#money">Run the money</a>
              </Button>
            </div>
          </div>
        </section>

        <section className="border-t border-border bg-card/40">
          <div className="mx-auto grid max-w-6xl gap-px bg-border px-0 md:grid-cols-3">
            {[
              ["22×", "Annual releases versus 2019, on the current pace. More than one new tagged game a day."],
              ["67%", "Of all reviews in the tag sit with the top 10 games, out of 1,200,075 reviews."],
              ["57%", "Positive on Slay the Spire 2, five months into Early Access. The audience showed up and still called it Mixed."],
            ].map(([value, label]) => (
              <div key={value} className="bg-background px-5 py-6 md:px-8">
                <p className="font-display text-4xl font-medium text-primary">{value}</p>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{label}</p>
              </div>
            ))}
          </div>
        </section>

        <Section
          id="thesis"
          index="00"
          kicker="Defaults"
          title="The path to start on"
          lede="Five avenues and four engines are spelled out below. If you want a default you can change later, take this one. It keeps the adult work, the mobile port, and the research lab from destroying each other."
        >
          <dl className="grid gap-3 md:grid-cols-2">
            {defaults.map(([label, body]) => (
              <div key={label} className="rounded-xl border border-border bg-card px-4 py-4">
                <dt className="font-mono text-[11px] tracking-[0.16em] text-primary uppercase">
                  {label}
                </dt>
                <dd className="mt-2 text-sm leading-relaxed">{body}</dd>
              </div>
            ))}
          </dl>
        </Section>

        <Section
          id="market"
          index="01"
          kicker="Market"
          title="The shelf is crowded. The money is not spread out."
          lede="Savepoint counted every Steam game carrying the community tag Roguelike Deckbuilder. Between 28 October 2024 and 17 August 2026 the universe grew 140%, and the odds of a hit got worse."
        >
          <Market />
        </Section>

        <Section
          id="avenues"
          index="02"
          kicker="Avenues"
          title="Five ways to take the game to market"
          lede="Pick one commercial avenue. The others are real, and two of them fight the mobile plan or the payment processors. The recommended avenue sells a premium SFW game first."
        >
          <Avenues />
        </Section>

        <Section
          id="distribution"
          index="03"
          kicker="Stores"
          title="Where an adult wardrobe can actually be sold"
          lede="Since July 2025 the constraint on every route has been the payment company behind the store, not the store’s taste. Desktop can carry a separate adult build. Phones and consoles cannot."
        >
          <Distribution />
        </Section>

        <Section
          id="stack"
          index="04"
          kicker="Stack"
          title="Four engines. One of them is the job."
          lede="The game is a deterministic rules engine wearing a card interface. Choose the tool that lets you batch a hundred thousand fights without writing a renderer."
        >
          <Stacks />
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <article className="rounded-2xl border border-border bg-card p-5">
              <h3 className="font-display text-xl font-medium">How agents should write the code</h3>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted-foreground">
                <li>You design the effect grammar and the invariants. An agent implements a card against those tests.</li>
                <li>Property tests are the spec: energy does not go negative, a fully blocked hit deals zero, the same seed replays the same fight.</li>
                <li>Agents may write importers, UI bindings, and export scripts. They may not add an effect verb because a card idea seemed to need one.</li>
                <li>Code assistants are an internal efficiency tool. Steam’s 2026 disclosure language cares about generative content the player consumes, not about the editor that typed a function.</li>
              </ul>
            </article>
            <article className="rounded-2xl border border-border bg-card p-5">
              <h3 className="font-display text-xl font-medium">Decide these on day one</h3>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted-foreground">
                <li>Cards are readable without hover. Touch needs a tap-to-inspect and a 44 pixel target.</li>
                <li>Layout scales. The mobile port will otherwise be a rewrite.</li>
                <li>Saves are versioned. You will break the schema, on purpose, for a year.</li>
                <li>Simplified Chinese is a launch language if the demo lands. Slay the Spire’s early sales were about 30% from China. A human translator owns the final text.</li>
              </ul>
            </article>
          </div>
        </Section>

        <Section
          id="systems"
          index="05"
          kicker="Systems"
          title="Use the optimization work where players can feel it"
          lede="A deckbuilder’s enemy is a designed puzzle, not a neural net. The machine-learning and optimization practice belongs in the tools that keep the puzzle fair, plus two features a player can point at."
        >
          <Systems />
        </Section>

        <Section
          id="art"
          index="06"
          kicker="Art"
          title="Learn to draw. Then let an agent work inside the drawing."
          lede="The useful analogy is not “prompt, receive image.” It is the way you already use a coding model: a question in the browser, a boilerplate edit, a pattern you specified, or a draft you then rewrite. Generation is the last of those, and only after you can tell that the draft is wrong."
        >
          <ArtLab />

          <div className="mt-8 grid gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
            <article className="rounded-2xl border border-border bg-card p-5 md:p-6">
              <h3 className="font-display text-2xl font-medium">Twelve months beside the game</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                Five focused hours a week. One skill at a time. A written note
                after each session: what you attempted, what failed, what the
                next repetition changes. The vertical slice uses a style you
                can reconstruct with the model turned off.
              </p>
              <ol className="mt-4 space-y-3 text-sm leading-relaxed">
                <li>
                  <span className="text-primary">Months 1–3.</span> Krita only.
                  Construction, value groups, heads, hands, cloth. The model is
                  allowed to critique a photo of the study. It is not allowed
                  to draw it.
                </li>
                <li>
                  <span className="text-primary">Months 4–6.</span> A one-page
                  style bible: palette, line weight, how a bust sits in the
                  card frame. ControlNet may clean your own lines. You still
                  own the lines.
                </li>
                <li>
                  <span className="text-primary">Months 7–9.</span> One
                  character you can redraw from memory. Blender mannequins, via
                  an MCP session, for the angles you cannot yet turn. A LoRA
                  only if you have a few dozen images that already look like
                  the same person drew them, and only trained on those.
                </li>
                <li>
                  <span className="text-primary">Months 10–12.</span> Production
                  passes for the demo: line, flats, a shadow pass inside your
                  masks, then your paint-over. The capsule image can be
                  commissioned from a human artist if yours is not ready.
                  Study that commission. Do not paste it into every card.
                </li>
              </ol>
            </article>
            <article className="rounded-2xl border border-border bg-card p-5 md:p-6">
              <h3 className="font-display text-2xl font-medium">The cooperative loop</h3>
              <ol className="mt-4 space-y-3 text-sm leading-relaxed">
                <li>You thumbnail values in Krita. Thirty seconds. No prompt.</li>
                <li>You write a pose note. In Blender, the agent builds a mannequin and a camera through mcp-for-blender, then you render line, depth, and normal. Generated meshes are reference, not the character.</li>
                <li>Those renders are ControlNet inputs on a saved graph in Krita AI Diffusion. The graph is the pattern. You do not rebuild it every card.</li>
                <li>krita-mcp sets the prompt in the checkpoint’s dialect, paints rough region masks from your selection, generates, and drops the result on a new layer in the open file.</li>
                <li>You correct. If a region cannot be corrected, you redraw it. Another seed is not a correction.</li>
              </ol>
              <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
                Private master studies teach the eye. They do not ship. Do not
                train on a living artist’s commercial work, or on scraped
                animation frames. Read the license of any checkpoint you use.
                If a shipped pixel was generated, say so on the Steam content
                survey. Pre-generated art is allowed and reviewed like any
                other art. Live-generated images during play are a different,
                stricter box, and the adult version of that box is closed.
              </p>
            </article>
          </div>

          <div className="mt-4 rounded-2xl border border-border bg-card p-5">
            <h3 className="font-display text-xl font-medium">What “anime” means at card size</h3>
            <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">
              Graphic silhouette, a limited palette, a face that reads in a
              bust crop, hair as masses rather than strands. Study Cobalt Core
              and Wildfrost for how little art a great deckbuilder needs, and
              Chrono Ark for an anime presentation in this genre. Study Into
              the Breach for the readability bar. The production target is a
              few dozen busts and a handful of enemy silhouettes, not a
              painted cutscene per fight. VFX are a short list: hit, block,
              status, exhaust.
            </p>
          </div>
        </Section>

        <Section
          id="roadmap"
          index="07"
          kicker="Roadmap"
          title="One character, then the calendar"
          lede="Team size changes the dates. It should not change the scope. Version one is one fighter, roughly 70 to 90 cards, three acts, a dozen enemy types, a short relic list, and one boss whose pattern you can explain out loud."
        >
          <Roadmap />
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <article className="rounded-2xl border border-border bg-card p-5">
              <h3 className="font-display text-xl font-medium">In the first month</h3>
              <ol className="mt-3 list-decimal space-y-2 pl-4 text-sm leading-relaxed">
                <li>Write the effect grammar on one page. If a card needs a new verb, the verb is a decision, not a favor.</li>
                <li>Play thirty paper cards until a friend loses and deals again.</li>
                <li>Install Krita and draw heads for five hours. Do not install a diffusion model yet.</li>
                <li>Pin Godot 4.x and make an empty .NET project with one test that plays a seeded fight.</li>
                <li>Write down, in a sentence, who the adult edition is for, and which store would sell it. Then ignore that edition until the paper game is fun.</li>
              </ol>
            </article>
            <article className="rounded-2xl border border-border bg-card p-5">
              <h3 className="font-display text-xl font-medium">Explicitly later</h3>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted-foreground">
                <li>A second and third character. They are the expansion, or they are the reason 1.0 slips a year.</li>
                <li>The mobile port. Same rules, new layout, SFW art only. iOS signing needs a Mac when you get there.</li>
                <li>The adult build. Separate project export, separate store, after you can draw the SFW model sheet without help.</li>
                <li>Multiplayer, crafting, procedural card text, gacha, energy timers, a battle pass.</li>
              </ul>
            </article>
          </div>
        </Section>

        <Section
          id="money"
          index="08"
          kicker="Money"
          title="Budget the noticed case. Model the rest."
          lede="The genre’s median estimated lifetime gross fell to about $19,200 while the tag doubled. A thousand reviews, times the common 30–50× multiplier, is the band where a small team’s time starts to pay. Move the sliders. The output is arithmetic."
        >
          <Revenue />
          <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted-foreground">
            Contract the things that gate the store page if you cannot yet do
            them: a composer, a capsule illustration, a Simplified Chinese
            translation. Those are thousands of dollars, not a second salary.
            Keep a mailing list you own. Steam, itch, DLsite, and the
            membership platforms all changed their adult rules between 2024
            and 2026.
          </p>
        </Section>

        <Section
          id="risks"
          index="09"
          kicker="Risks"
          title="What actually kills this project"
          lede="The interesting failure is not a bad engine choice. It is a good engine, a year of generated portraits, and a combat loop nobody replays."
        >
          <div className="grid gap-3 md:grid-cols-2">
            {[
              ["The tag is a template now", "More than one tagged release a day. Another Slay the Spire with anime portraits is invisible. The hook has to be describable in a sentence and visible in a clip."],
              ["The quality bar just moved", "Slay the Spire 2 made enormous money in Early Access and still sits at Mixed. A new studio does not get that much forgiveness. The demo is the product until it is loved."],
              ["Adult assets inside the SFW build", "One depot can age-gate the whole game, hide it in some countries, and close the mobile port. Keep the files out."],
              ["A processor changes its mind", "Valve, itch, DLsite, Patreon, and SubscribeStar all moved because of card networks. A business with one adult storefront and no mailing list is a business with one point of failure."],
              ["Art scope versus art skill", "You have not drawn seriously since school. The curriculum above is the mitigation. Shipping a painted epic in month four is how the game dies."],
              ["Two sources of truth", "A Python sim and a Godot sim will diverge. Players will hit the bug the notebook said was impossible."],
              ["Generated sameness", "Players can see a LoRA that never met a drawing. Disclosure is required for shipped generated art, and disclosure does not make it good. The paint-over is the quality bar."],
              ["Learning and shipping at once", "Five hours of drawing is practice. The other hours finish the sim. If both feel like homework, cut card count before you cut the practice, because the practice is the scarce skill."],
            ].map(([title, body]) => (
              <article key={title} className="rounded-xl border border-border bg-card p-4">
                <h3 className="font-display text-lg font-medium">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
              </article>
            ))}
          </div>
        </Section>

        <Section
          id="sources"
          index="10"
          kicker="Sources"
          title="Where the numbers come from"
          lede="Review-multiplier revenues are upper-bound envelopes before discounts, regional pricing, refunds, and the store cut. When a figure is a company’s own statement, the section above says so. Policies on adult payments should be re-read the month you open a store account."
        >
          <Sources />
          <p className="mt-6 max-w-3xl text-sm leading-relaxed text-muted-foreground">
            Nothing here is legal, tax, or store-compliance advice. The adult
            line that card networks currently refuse — sexual content involving
            anyone under 18 or drawn to read as under 18, non-consent, incest,
            bestiality — is not a creative gray area to explore. It is the
            line that gets a game removed and a processor account closed.
          </p>
        </Section>
      </main>
      <footer className="border-t border-border py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 text-xs text-muted-foreground md:px-8">
          <p>Field plan for a small-team anime roguelike deckbuilder.</p>
          <a href="#top" className="hover:text-foreground">
            Back to the top
          </a>
        </div>
      </footer>
    </div>
  );
}
