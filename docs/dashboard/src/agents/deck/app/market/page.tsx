import type { Metadata } from "next";
import { Cite } from "@/components/cite";
import { PageIntro } from "@/components/page-intro";
import { YieldSketch } from "@/components/yield-sketch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export const metadata: Metadata = {
  title: "Market",
  description:
    "Steam deckbuilder supply, comparable sales, mobile premium ports, and what a 1–3 person team should plan around.",
};

export default function MarketPage() {
  return (
    <div>
      <PageIntro
        kicker="01 · Market"
        title="The audience is real. The median launch is not a career."
        lede="Read the official numbers first, then the estimates with their ranges, then the planning implication. Two estimators that disagree are both in the atlas. A single tidy dollar figure would be a story."
      />

      <section>
        <h2 className="text-3xl">What actually happened</h2>
        <div className="mt-4 overflow-hidden rounded-xl ring-1 ring-foreground/10">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Event</TableHead>
                <TableHead>Figure</TableHead>
                <TableHead>How to hold it</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {events.map((event) => (
                <TableRow key={event.name}>
                  <TableCell className="whitespace-normal font-medium">
                    {event.name}
                  </TableCell>
                  <TableCell className="whitespace-normal">{event.figure}</TableCell>
                  <TableCell className="whitespace-normal text-muted-foreground">
                    {event.hold}
                    <Cite id={event.cite} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">The tag filled up, and the hits stayed on top</h2>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          Savepoint Research counted the same Steam tag twice. Between 28
          October 2024 and 17 August 2026 the roguelike-deckbuilder universe
          grew from 667 games to 1,604. Released games went from 352 to 835.
          The first seven and a half months of 2026 alone saw 253 releases,
          against 145 in all of 2024.
          <Cite id="genre" />
        </p>
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <Bar
            label="Released titles"
            before={352}
            after={835}
            max={835}
          />
          <Bar
            label="Announced, unreleased"
            before={315}
            after={769}
            max={835}
          />
        </div>
        <dl className="mt-6 grid gap-4 sm:grid-cols-3">
          <Stat
            label="Median reviews, released"
            value="93 → 52"
            note="The catalog got younger. A low median is not only “quality fell.” Median positive ratio actually edged from 85.6% to 86.7%."
          />
          <Stat
            label="1,000+ reviews"
            value="1 in 6 → 1 in 9"
            note="55 of 352, then 90 of 835. This is a stock ratio. It includes Slay the Spire and Balatro. A game launching tomorrow does not inherit an 11% chance."
          />
          <Stat
            label="Top 5% share of reviews"
            value="75% → 84%"
            note="Total reviews in the tag grew 126%, to 1.2 million. More of that attention pooled at the top."
          />
        </dl>
        <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          Their revenue model multiplies reviews by 30–50 and by list price,
          before discounts, refunds, regional pricing, and the platform cut.
          Under that model the tag’s lifetime gross rose from $285–474 million
          to $682 million–$1.14 billion, while the median released paid title’s
          estimated lifetime gross roughly halved, from about $37,000 to about
          $19,200. Supply grew. The typical game’s estimated take did not.
          Median launch price of the newest cohort fell from $10.99 to $9.50,
          and 84% of priced games in the later snapshot listed under $15.
        </p>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">Comps, in the order you should care about them</h2>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Comp
            title="Slay the Spire 2"
            line="3,000,000 units in about a week"
            body="Official, Mega Crit, 13 March 2026, a week after Early Access. More than 25 million runs. In the August tag snapshot it was also the most-reviewed game in the tag and sitting at 57% positive, “Mixed.” A sequel can spend trust. A new studio does not have that trust. Ignore the unit count for your spreadsheet. Remember the review score."
            cite="sts2"
          />
          <Comp
            title="Slay the Spire"
            line="Estimates from ~5 million / $81M to ~7.7 million / $230M"
            body="GamesBerry and Raijin cluster near 5–5.5 million Steam copies and low-eighty millions of gross. SteamData.AI is near 7.7 million and $230 million. Mega Crit has not published a matching lifetime total in these sources. The original also took a long Early Access. The genre you would be entering is the one this game created."
            cite="sts-est"
          />
          <Comp
            title="Balatro"
            line="5 million units by January 2025; $21.3M estimated on mobile"
            body="One developer, LocalThunk, with publisher Playstack. The art is a system, not a painted cast. Mobile launched 26 September 2024 at $9.99 with no ads. Early AppMagic tracking had about $4.4 million in two months; a 2025 retelling puts lifetime mobile at $21.3 million and 3.1 million downloads. This is the existence proof for a solo deckbuilder and for a premium phone port. It is not a proof that painted anime production is cheap."
            cite="premium-mobile"
          />
          <Comp
            title="Chrono Ark"
            line="About $5.1–5.95M Steam gross"
            body="The comp that matches “anime” and “deckbuilder” at once, with the caveat that it is a party RPG. Raijin’s October 2026 model: 338k copies, $5.1M, 91% of 13,792 reviews. SteamData.AI is higher. List price about $24.99. If your game is one fighter and eighty cards, you are aiming under this, not at Slay the Spire."
            cite="chrono"
          />
          <Comp
            title="Monster Train"
            line="500,000 players in 11 months"
            body="Shiny Shoe’s own figure, players rather than revenue. Later Steam models scatter. The design lesson is the lane puzzle, which is good and now occupied by a sequel. Monster Train 2 shipped 21 May 2025. Do not hang a budget on an early third-party dollar figure for it."
            cite="monster-train"
          />
          <Comp
            title="A smaller anime deckbuilder"
            line="Touhou: Lost Branch of Legend, models from ~$0.6M to ~$2.3M"
            body="Released August 2022, $29.99, about 93% positive on roughly two thousand reviews. Three public models disagree by a factor of four. The honest use of this comp is humility about small-game telemetry, plus evidence that a specific anime audience will pay above the genre’s $9.50 median if the game is actually theirs."
            cite="touhou"
          />
        </div>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">Where a 1–3 person team sits</h2>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          Video Game Insights, data through September 2024, draws a rule of
          thumb and warns that it is only that. Hobbyists of one or two people
          land around 2–20 thousand first-year units and about $50,000.
          “Small teams” of about three to fifteen land around 20–200 thousand
          units and about $1 million. Those are segment sketches, not medians,
          and a tiny team that breaks out is counted in a bigger bucket after
          the fact.
          <Cite id="vgi" /> By 2024 more than half of Steam indie full-game
          revenue was coming from a handful of Triple-I titles.
        </p>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          A separate 2024 scrape, games with at least $500, found a
          self-published median of $3,285 and a publisher-backed median of
          $16,222. About 85% of indie revenue in that set sat in the top 10%.
          Tags with higher medians included NSFW, nudity, anime, simulation,
          strategy, and roguelite. That is a demand hint and a trap: the NSFW
          median is pulled by hits and by cheap visual novels, and the cheap
          end of that catalog is what payment processors squeezed in 2025.
          <Cite id="jordan" />
          <Cite id="steam-adult" />
        </p>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          The $249 median for all Steam games released in 2025 and the ~$19,200
          median inside this tag are not a contradiction. One is every release.
          The other is an estimate inside a tag, using reviews and list price,
          and it still fell by about half while the tag doubled.
          <Cite id="median-249" />
          <Cite id="genre" />
        </p>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">Mobile is a second launch, and it pays premiums</h2>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          Premium mobile releases rose 77% in 2025, to just under 750, while
          free-to-play still took 96% of downloads. Ports from PC and consoles
          went from 7 to 23, and port revenue rose about 45%. Balatro and Slay
          the Spire are the deckbuilder evidence: on the order of $21 million
          and $13 million of mobile gross respectively, in AppMagic-based
          reporting, without turning into ad games.
          <Cite id="premium-mobile" />
          <Cite id="balatro-mobile-early" />
          Ship desktop first. Port the finished SFW build. Do not design the
          combat around a phone store’s free-to-play habits.
        </p>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">A straight line, not a prediction</h2>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          If the 2026 release pace inside the tag held — about 400 games a year,
          annualized from 253 in seven and a half months — the released catalog
          would sit near 1,200 titles a year after the August 2026 snapshot.
          The announced pipeline was already 769. The pace can cool. The
          planning fact does not need the pace to hold: you will launch into a
          crowded tag, under a falling typical price, with attention still
          pooled in a few games. Differentiation is a mechanic someone can
          describe in a sentence, and a silhouette they have not seen.
        </p>
      </section>

      <section className="mt-12">
        <h2 className="text-3xl">Price the game like a finished object</h2>
        <p className="mt-3 mb-4 max-w-3xl leading-relaxed text-muted-foreground">
          $9.99 matches the flooded median and signals a thin game. $24.99 is
          what Chrono Ark can ask because it is a party RPG with years of
          content. A focused one- or two-fighter deckbuilder with real
          illustrations belongs around $17.99–$19.99, with a demo, and with a
          launch discount of ten or fifteen percent rather than half off. Move
          the scratch pad. Notice how far one thousand copies is from eight
          thousand, and how far eight thousand is from three million.
        </p>
        <YieldSketch />
      </section>
    </div>
  );
}

const events = [
  {
    name: "Slay the Spire 2, week one",
    figure: "3,000,000 units",
    hold: "Studio statement. Not a template.",
    cite: "sts2",
  },
  {
    name: "Monster Train, first 11 months",
    figure: "500,000 players",
    hold: "Studio statement. Players, not dollars.",
    cite: "monster-train",
  },
  {
    name: "Inscryption, ten days",
    figure: "250,000 copies",
    hold: "Publisher statement, several PC stores.",
    cite: "inscryption",
  },
  {
    name: "Balatro, by January 2025",
    figure: "5,000,000 units",
    hold: "Statista. Global, not Steam-only.",
    cite: "balatro-units",
  },
  {
    name: "Tag median, estimated lifetime gross",
    figure: "~$37k → ~$19.2k",
    hold: "Review-multiplier estimate. True net is lower.",
    cite: "genre",
  },
];

function Bar({
  label,
  before,
  after,
  max,
}: {
  label: string;
  before: number;
  after: number;
  max: number;
}) {
  return (
    <div className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
      <p className="text-sm">{label}</p>
      <div className="mt-3 flex flex-col gap-2">
        <Row year="Oct 2024" value={before} max={max} tone="bg-chart-2" />
        <Row year="Aug 2026" value={after} max={max} tone="bg-primary" />
      </div>
    </div>
  );
}

function Row({
  year,
  value,
  max,
  tone,
}: {
  year: string;
  value: number;
  max: number;
  tone: string;
}) {
  return (
    <div className="grid grid-cols-[5rem_minmax(0,1fr)_3rem] items-center gap-2 text-xs">
      <span className="text-muted-foreground">{year}</span>
      <span className="h-2 rounded-full bg-muted">
        <span
          className={`block h-2 rounded-full ${tone}`}
          style={{ width: `${(value / max) * 100}%` }}
        />
      </span>
      <span className="text-right font-mono tabular-nums">{value}</span>
    </div>
  );
}

function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="rounded-xl border border-border p-4">
      <p className="font-mono text-[0.68rem] tracking-wider text-muted-foreground uppercase">
        {label}
      </p>
      <p className="mt-1 font-heading text-2xl">{value}</p>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{note}</p>
    </div>
  );
}

function Comp({
  title,
  line,
  body,
  cite,
}: {
  title: string;
  line: string;
  body: string;
  cite: string;
}) {
  return (
    <article className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
      <h3 className="text-xl">{title}</h3>
      <p className="mt-1 font-mono text-sm text-primary">{line}</p>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        {body}
        <Cite id={cite} />
      </p>
    </article>
  );
}
