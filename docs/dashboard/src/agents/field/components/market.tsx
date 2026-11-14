const releases = [
  { label: "2019", value: 18, note: "18 releases" },
  { label: "2024", value: 145, note: "145 releases" },
  { label: "2026, 7.5 mo", value: 253, note: "253 releases" },
  { label: "2026, annualized", value: 403, note: "≈403 / year" },
];

const funnel = [
  { label: "Released with the tag", value: 100, note: "835 games" },
  { label: "Reach 100 reviews", value: 40, note: "about 40%" },
  { label: "Reach 1,000 reviews", value: 11, note: "about 1 in 9" },
  { label: "Reviews held by the top 10", value: 67, note: "67% of 1.20M" },
];

export function Market() {
  return (
    <div className="space-y-10">
      <div className="grid gap-4 md:grid-cols-3">
        <Stat
          value="835"
          label="Released on Steam with the tag, 17 August 2026. Another 769 were announced and unreleased."
        />
        <Stat
          value="1 in 9"
          label="Released games reach 1,000 reviews, roughly 30–50k units by the usual review multiplier. In October 2024 it was 1 in 6."
        />
        <Stat
          value="~$19k"
          label="Median paid title’s estimated lifetime gross at list price, down from about $37k in the 2024 snapshot. An estimate, not a royalty statement."
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Supply" caption="Savepoint, tag “Roguelike Deckbuilder”, August 2026 snapshot." content={<Bars rows={releases} max={403} />} />
        <Panel title="Where attention goes" caption="Same snapshot. Review counts are all-language Steam totals." content={<Bars rows={funnel} max={100} />} />
      </div>

      <div className="overflow-x-auto rounded-2xl border border-border">
        <table className="w-full min-w-[46rem] text-left text-sm">
          <caption className="border-b border-border px-4 py-3 text-left text-xs tracking-wide text-muted-foreground">
            Reference games. Official figures and publisher statements are marked.
            Everything else is a third-party estimate and will not match the next tracker you open.
          </caption>
          <thead className="bg-muted/60 text-xs tracking-wide text-muted-foreground uppercase">
            <tr>
              <th className="px-4 py-3 font-medium">Game</th>
              <th className="px-4 py-3 font-medium">Team</th>
              <th className="px-4 py-3 font-medium">What to steal</th>
              <th className="px-4 py-3 font-medium">Signal</th>
            </tr>
          </thead>
          <tbody>
            <Row
              game="Slay the Spire"
              team="Two founders, then a studio"
              steal="The map is the metagame. Relics change the deck you are willing to draft."
              signal="Official: 1.5 million copies by March 2019. About 800 copies in the first three days. Roughly 30% of early sales from China."
            />
            <Row
              game="Slay the Spire 2"
              team="Mega Crit, now a larger remote team"
              steal="The audience will show up for a sequel and will still call it Mixed."
              signal="Alinea, 9 July 2026: about 7.1 million Steam copies and $141.7 million gross in roughly four months of Early Access. Savepoint, mid-August: 224,676 reviews, 57% positive."
            />
            <Row
              game="Balatro"
              team="One developer, plus publisher Playstack"
              steal="A single verb, extreme feedback, a small art set, a price under $15."
              signal="Playstack said more than 7 million units by October 2025, platforms combined. Raijin, 10 October 2026, estimated about 4.5 million Steam copies and $40.2 million Steam gross, 98% positive."
            />
            <Row
              game="Monster Train"
              team="Small team, likely under ten"
              steal="A positional twist is enough of a hook if the combos sing."
              signal="SteamRev estimate, October 2025: about 784,000 Steam copies, $19.6 million gross, $7.1 million net. Treat the net as a model."
            />
            <Row
              game="Monster Train 2"
              team="Shiny Shoe"
              steal="Gameplay DLC can attach. It cannot protect you from a bigger launch next door."
              signal="Alinea: 525,000 Steam copies and $10 million gross. Railforged DLC: 112,000 copies, $890,000, peak attach above 21%. Daily players fell when Slay the Spire 2 entered Early Access."
            />
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel
          title="Prices drifted down"
          caption="Median launch price of the newest cohort. Savepoint."
          content={
            <>
              <ul className="space-y-3 text-sm">
            <Price year="2020" amount="$17.99" />
            <Price year="2022–2025" amount="$9.99" />
            <Price year="2026, year to date" amount="$9.50" />
          </ul>
          <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
            Five of six releases now launch under $15, and 84% of paid titles
            with a known list price sit under $15. The games people actually
            talk about did not all follow that price down. Balatro is $14.99.
            Slay the Spire 2 and Monster Train 2 are $24.99. A new studio with
            a visible hook can sit at $17.99 or $19.99. A clone cannot.
              </p>
            </>
          }
        />
        <Panel
          title="The adult shelf is a different market"
          caption="KinkyGames snapshot, 10 October 2026. Base games only."
          content={
            <>
              <ul className="space-y-2 text-sm leading-relaxed">
            <li>9,736 adult games tracked, 1,510 released in 2026 so far, 1,656 in all of 2025.</li>
            <li>Visual novel is the common genre: 5,431 titles.</li>
            <li>Median price $9.99. Average $24.96, pulled up by a long tail of premium works.</li>
            <li>Their gross estimate for 7,663 paid adult games is about $1.36 billion. That is their method, and it is not cash in hand.</li>
            <li>The most-reviewed title in the set, Mirror, has 84,022 reviews at 96%. The median game is not Mirror.</li>
              </ul>
            </>
          }
        />
      </div>

      <div className="rounded-2xl border border-[oklch(0.78_0.11_80)/0.35] bg-card p-5 md:p-6">
        <h3 className="font-display text-2xl font-medium">What to plan against</h3>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          These are planning judgments read off the measurements above. They are
          not a fitted forecast.
        </p>
        <ul className="mt-4 grid gap-3 md:grid-cols-2">
          {[
            "Supply stays high into 2027. The unreleased pipeline in August 2026 was already 92% the size of every released game in the tag.",
            "Revenue stays concentrated. The top 5% of titles held 84% of reviews in the 2026 snapshot, up from 75%.",
            "A brand-new studio should budget against the noticed band, around a thousand reviews, and treat a Balatro outcome as luck plus an unusual verb.",
            "The base rate of reaching that band got worse as the tag filled up, from about 1 in 6 to about 1 in 9. A sharper hook moves you inside the funnel. It does not repeal the funnel.",
            "Adult cosmetics do not have a clean public data series. Do not underwrite the project on them. Use Monster Train 2’s 21% gameplay-DLC attach as a ceiling, not a target.",
            "Broader indie demand is still growing. Mordor Intelligence puts a standalone indie market at about $5.54 billion in 2026 and $10.83 billion by 2031. Alinea put Steam near $17.7 billion in 2025, with indie around a quarter of that. Those are different baskets. Neither is your revenue.",
          ].map((item) => (
            <li key={item} className="text-sm leading-relaxed">
              {item}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-2xl border border-border bg-card p-5">
      <p className="font-display text-4xl font-medium tracking-tight text-[oklch(0.84_0.11_85)]">
        {value}
      </p>
      <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{label}</p>
    </div>
  );
}

function Panel({
  title,
  caption,
  content,
}: {
  title: string;
  caption: string;
  content?: React.ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-border bg-card p-5">
      <h3 className="font-display text-xl font-medium">{title}</h3>
      <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{caption}</p>
      <div className="mt-4">{content}</div>
    </div>
  );
}

function Bars({
  rows,
  max,
}: {
  rows: { label: string; value: number; note: string }[];
  max: number;
}) {
  return (
    <div className="space-y-3">
      {rows.map((row) => (
        <div key={row.label}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span>{row.label}</span>
            <span className="font-mono text-xs text-muted-foreground">{row.note}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary"
              style={{ width: `${Math.max(4, (row.value / max) * 100)}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

function Price({ year, amount }: { year: string; amount: string }) {
  return (
    <li className="flex items-baseline justify-between gap-4 border-b border-border pb-2">
      <span className="text-muted-foreground">{year}</span>
      <span className="font-mono">{amount}</span>
    </li>
  );
}

function Row({
  game,
  team,
  steal,
  signal,
}: {
  game: string;
  team: string;
  steal: string;
  signal: string;
}) {
  return (
    <tr className="border-t border-border align-top">
      <th className="px-4 py-3 font-display text-base font-medium">{game}</th>
      <td className="px-4 py-3 text-muted-foreground">{team}</td>
      <td className="px-4 py-3">{steal}</td>
      <td className="px-4 py-3 text-muted-foreground">{signal}</td>
    </tr>
  );
}
