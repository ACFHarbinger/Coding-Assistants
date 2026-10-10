import Link from "next/link";
import { Cite } from "@/components/cite";
import { buttonVariants } from "@/components/ui/button";
import { recommend, DEFAULT_BRIEF } from "@/lib/recommend";

const plan = recommend(DEFAULT_BRIEF);

export default function HomePage() {
  return (
    <div>
      <p className="font-mono text-[0.7rem] tracking-[0.2em] text-primary uppercase">
        Production atlas · 1–3 people
      </p>
      <h1 className="mt-3 max-w-4xl text-5xl leading-[0.95] text-balance sm:text-6xl">
        Build a deckbuilder you can draw, balance, and still sell after the
        adult pack is removed.
      </h1>
      <p className="mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground">
        The roguelike-deckbuilder tag on Steam more than doubled between late
        2024 and August 2026, and the typical new release got smaller.
        <Cite id="genre" /> Slay the Spire 2 sold three million copies in a
        week because it is the sequel.
        <Cite id="sts2" /> That number is a lighthouse. It is not a budget.
      </p>

      <div className="mt-8 flex flex-wrap gap-3">
        <Link href="/avenues" className={buttonVariants({ size: "lg" })}>
          Open the avenue explorer
        </Link>
        <Link
          href="/market"
          className={buttonVariants({ size: "lg", variant: "outline" })}
        >
          Read the market first
        </Link>
      </div>

      <section className="mt-12 grid gap-4 md:grid-cols-3">
        <Fact
          kicker="Genre, 22 months"
          value="352 → 835"
          detail="Released Steam games tagged roguelike deckbuilder, Oct 2024 to Aug 2026. The chance a released title has 1,000 or more reviews went from about 1 in 6 to about 1 in 9. That 1-in-9 is a stock count, not your launch odds."
          cite="genre"
        />
        <Fact
          kicker="A realistic hit"
          value="~$5M"
          detail="Chrono Ark, an anime party deckbuilder, is estimated around $5.1–5.95 million Steam gross. It is the comp to respect. It is also a heavier game than you should start."
          cite="chrono"
        />
        <Fact
          kicker="The floor"
          value="$249"
          detail="One 2026 writeup puts the median Steam release of 2025 at $249 gross. Among 2024 indie games that already made $500, the self-published median was $3,285. Plan so the small number does not end the studio."
          cite="median-249"
        />
      </section>

      <section className="mt-14 grid gap-10 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div>
          <h2 className="text-3xl">The path, if you start without special constraints</h2>
          <p className="mt-3 leading-relaxed text-muted-foreground">
            Two people, half time, desktop first, consoles only after the PC
            game has reviews, painted stills, C# in the client, a separate
            explicit pack. Change any of that in the explorer and the
            recommendation moves with it.
          </p>
          <dl className="mt-6 flex flex-col gap-4">
            <Row term="Engine" detail={plan.engine} />
            <Row term="Why" detail={plan.engineWhy} />
            <Row term="Combat" detail={`${plan.mechanic}. ${plan.mechanicWhy}`} />
            <Row term="Adult work" detail={plan.content} />
            <Row term="Scope" detail={`${plan.scope.characters}. ${plan.scope.cards}. ${plan.scope.illustrations}. ${plan.scope.envelope}`} />
          </dl>
        </div>
        <aside className="rounded-xl bg-secondary p-5 text-secondary-foreground">
          <p className="font-mono text-[0.68rem] tracking-[0.18em] uppercase opacity-80">
            Three rules that do not depend on the explorer
          </p>
          <ol className="mt-4 flex flex-col gap-4 text-sm leading-relaxed">
            <li>
              <span className="font-heading text-lg">The base game is finished with zero adult assets.</span>
              <span className="mt-1 block opacity-90">
                Power never sits behind a costume. A player who never opens the explicit pack still has the whole game.
              </span>
            </li>
            <li>
              <span className="font-heading text-lg">Every character is an adult, written down as such.</span>
              <span className="mt-1 block opacity-90">
                Adult proportions, no school setting, no school uniforms, no “looks young” designs in any pack. Payment networks already cite sexual exploitation of a minor as a reason to drop a merchant.
              </span>
            </li>
            <li>
              <span className="font-heading text-lg">You learn the silhouette before a model paints inside it.</span>
              <span className="mt-1 block opacity-90">
                The coding habit you already trust — ask, boilerplate, a pattern you designed, a draft you edit — is the art pipeline. One-shot prompting is the path that skips the practice.
              </span>
            </li>
          </ol>
        </aside>
      </section>

      <section className="mt-14">
        <h2 className="text-3xl">Where your actual skills go</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <Skill
            title="Optimization"
            body="A balance foundry outside the game: seeded playouts, a power-budget integer program, and encounter search that maximizes interesting turns inside a win-rate band. The player never sees a solver. They see a fair fight."
            href="/systems"
          />
          <Skill
            title="Machine learning"
            body="Offline policies for playtesting, and a measurement of how much a perfect-information oracle beats the player’s forecast. If the gap is huge, the fight is a coin flip and you redesign it. No generative model in the combat loop."
            href="/systems"
          />
          <Skill
            title="Learning to draw"
            body="Ninety minutes a day in Krita for six months, construction before costume, and MCP plus diffusion only after you can draw the head you are asking the tool to help finish."
            href="/craft"
          />
        </div>
      </section>

      <section className="mt-14 max-w-3xl">
        <h2 className="text-3xl">What this atlas refuses</h2>
        <ul className="mt-4 flex flex-col gap-2 leading-relaxed text-muted-foreground">
          <li>A free-to-play energy system. Balatro’s mobile money was an upfront purchase.</li>
          <li>A custom engine, or Bevy, as the place the game lives.</li>
          <li>Explicit files inside the iOS or Android binary, even behind a flag.</li>
          <li>Live-generated card art in the shipping build.</li>
          <li>Training a style model on another artist’s work, or on a copyrighted anime.</li>
          <li>Treating Slay the Spire 2’s week-one sales as a planning case for a new studio.</li>
        </ul>
      </section>
    </div>
  );
}

function Fact({
  kicker,
  value,
  detail,
  cite,
}: {
  kicker: string;
  value: string;
  detail: string;
  cite: string;
}) {
  return (
    <article className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
      <p className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
        {kicker}
      </p>
      <p className="mt-2 font-heading text-3xl">{value}</p>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        {detail}
        <Cite id={cite} />
      </p>
    </article>
  );
}

function Row({ term, detail }: { term: string; detail: string }) {
  return (
    <div className="grid gap-1 border-t border-border pt-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
      <dt className="font-mono text-xs tracking-wider text-primary uppercase">{term}</dt>
      <dd className="text-sm leading-relaxed">{detail}</dd>
    </div>
  );
}

function Skill({
  title,
  body,
  href,
}: {
  title: string;
  body: string;
  href: string;
}) {
  return (
    <Link
      href={href}
      className="rounded-xl bg-card p-4 ring-1 ring-foreground/10 hover:ring-primary/40"
    >
      <h3 className="text-xl">{title}</h3>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
    </Link>
  );
}
