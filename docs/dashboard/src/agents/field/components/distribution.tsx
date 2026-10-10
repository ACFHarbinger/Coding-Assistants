const stores = [
  ["Steam", "Yes, if labeled and age-gated", "Some themes excluded since July 2025", "$100 per app, then 30%"],
  ["itch.io", "Fictional adult content, with a banned-theme list", "Stripe suspended for 18+ payments", "You choose the share. Default 10%"],
  ["GOG", "A limited range, by invitation", "Not an open upload", "Negotiated"],
  ["Epic", "No Adults Only sexual content", "Closed for this layer", "Not a path"],
  ["DLsite", "Core of the store, especially Japan", "Visa, Mastercard, and Amex suspended since April 2024", "Commission varies"],
  ["Nutaku", "The point of the platform", "Mostly free-to-play deals", "By agreement"],
  ["Patreon", "Adult/18+ rules, revised March 2026", "Characters must read as adults", "Platform percentage plus fees"],
  ["Your site", "Whatever the processor accepts", "Stripe will not. Specialists such as CCBill will review you", "Higher adult-merchant fees"],
  ["Apple, Google, consoles", "No sexually explicit apps", "Closed", "SFW port only"],
];

export function Distribution() {
  return (
    <div className="space-y-6">
      <div className="overflow-x-auto rounded-2xl border border-border">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <caption className="border-b border-border px-4 py-3 text-left text-xs text-muted-foreground">
            As described by store documents and by Veilwright’s 7 October 2026
            comparison. Check the live policy before you spend a year drawing
            to it. This is not legal advice.
          </caption>
          <thead className="bg-muted/60 text-xs tracking-wide text-muted-foreground uppercase">
            <tr>
              <th className="px-4 py-3 font-medium">Route</th>
              <th className="px-4 py-3 font-medium">Adult content</th>
              <th className="px-4 py-3 font-medium">The catch</th>
              <th className="px-4 py-3 font-medium">Cost</th>
            </tr>
          </thead>
          <tbody>
            {stores.map((row) => (
              <tr key={row[0]} className="border-t border-border align-top">
                {row.map((cell, index) => (
                  <td
                    key={cell}
                    className={`px-4 py-3 ${index === 0 ? "font-medium" : "text-muted-foreground"}`}
                  >
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <article className="rounded-2xl border border-border bg-card p-5">
          <h3 className="font-display text-xl font-medium">One sim, two builds</h3>
          <ul className="mt-3 space-y-2 text-sm leading-relaxed">
            <li>The Steam upload contains no adult assets. Steam’s content survey requires you to disclose adult content that is in the build even when players cannot open it.</li>
            <li>The adult edition is a separate build on a store that currently allows it. Same combat numbers, different portraits and outfits.</li>
            <li>Do not bolt an off-store adult download onto the Steam build. That picks a fight with the distribution agreement and with the age gate.</li>
            <li>Live-generated sexual imagery is out. Steam says it will not ship live-generated adult-only sexual content.</li>
            <li>Card networks, itch, and the 2026 subscription-platform updates converge on the same refusals: anyone under 18 or presented as under 18, non-consent, incest, bestiality. Stay far from that line.</li>
          </ul>
        </article>
        <article className="rounded-2xl border border-border bg-card p-5">
          <h3 className="font-display text-xl font-medium">Why cosmetics, not mechanics</h3>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            A wardrobe pack keeps one ruleset, one balance lab, and one mobile
            port. Sexual combat mechanics fork the game. They also drop you into
            a catalog of nearly ten thousand adult Steam games, most of them
            visual novels, at a $9.99 median. The deckbuilder audience is the
            scarce, valuable one. Market the systems. Offer the wardrobe to
            people who want it, on a store that can sell it, after the SFW game
            is already good.
          </p>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            Patreon’s March 2026 illustrated-content standard is worth adopting
            even if you never use Patreon: characters are unmistakably adults,
            judged on the drawing and the context, not on a birthday in the
            lore.
          </p>
        </article>
      </div>
    </div>
  );
}
