import type { Metadata } from "next";
import { Cite } from "@/components/cite";
import { AvenueExplorer } from "@/components/avenue-explorer";
import { PageIntro } from "@/components/page-intro";
import { Badge } from "@/components/ui/badge";

export const metadata: Metadata = {
  title: "Avenues",
  description:
    "Engine, store, and monetization options for a small-team anime roguelike deckbuilder.",
};

const avenues = [
  {
    group: "Engine",
    pick: "Godot 4",
    options: [
      {
        name: "Godot 4 + an external foundry",
        tag: "Default",
        body: "MIT license, no revenue share, a real 2D renderer, and exports for Windows, macOS, and Linux. C# if you want typed effects. GDScript if you want the editor to get out of the way. The balance foundry lives in Python or TypeScript and reads the same card schema. Community MCP bridges exist for the editor; they are for wiring, not for inventing rules.",
      },
      {
        name: "Unity 6",
        tag: "If consoles are a requirement",
        body: "First-party console paths, a huge asset store, and C#. The personal tier has been free under a revenue threshold in recent public comparisons; confirm the current license before you bet the studio on it. The 2023 runtime-fee episode is a trust cost, not a current invoice. Choose Unity when a console SKU is on the critical path. Otherwise it is extra editor for a 2D card game.",
      },
      {
        name: "Bevy, or a custom engine",
        tag: "Spike only",
        body: "A good way to enjoy Rust. A bad way to spend the years you meant to spend on combat and drawing. If the foundry ever needs Rust, extract a crate. Do not make the renderer your research project.",
      },
      {
        name: "A web demo in TypeScript",
        tag: "Marketing, not the product",
        body: "A single-act browser build is a reasonable festival and itch toy. Two years of UI, saves, and mods will hurt more in a hand-rolled canvas than in Godot. Phaser is an avenue for the demo, not for 1.0.",
      },
    ],
  },
  {
    group: "Stores",
    pick: "Steam first, cosmetic pack separable",
    options: [
      {
        name: "Steam base, cosmetic pack apart",
        tag: "Default",
        body: "The base game is complete on its own. Cosmetic material uses the store’s content tools. Pack material is its own DLC or app id, so a store-policy complaint can unpublish the pack without unpublishing the game.",
      },
      {
        name: "Base game, cosmetics as a free mod",
        tag: "Simpler compliance",
        body: "You ship one build everywhere and let players mod. You avoid a second SKU. You also take on support, piracy of the mod, and no revenue for the art that took the longest. Fine if the cosmetic work is a gift to yourself. Weak if it is part of the business.",
      },
      {
        name: "Alternative stores first (itch, DLsite, own site)",
        tag: "A different company",
        body: "Discovery tilts toward people shopping for that shelf’s specialty, which trains the product away from the deckbuilder comps. Store payment terms moved in 2025 and can move again; read the terms the month you submit. A specialist merchant account is the fallback for a pack, not the home of the game.",
      },
      {
        name: "Publisher, then everywhere",
        tag: "After a slice",
        body: "In the 2024 set of games that already made $500, publisher-backed titles had a higher median than self-published ones. That comparison is confounded: publishers pick games that were already going to do better. A publisher earns its cut when it brings a shelf you cannot open, especially consoles or a Japanese campaign. Do not sign one to feel legitimate before ten strangers have finished a run.",
      },
    ],
  },
  {
    group: "Money",
    pick: "Premium, demo, no energy",
    options: [
      {
        name: "Premium around $18–$20",
        tag: "Default",
        body: "Demo required. Launch discount small. The genre’s median list price compressed toward $9.50 because of supply, not because players refuse to pay for a finished deckbuilder. Slay the Spire and Chrono Ark both live at $25.",
      },
      {
        name: "Early Access",
        tag: "Only if act one is fun",
        body: "Mega Crit earned the right to do this in public for years. Slay the Spire 2’s mixed early reviews are the warning label on spending that right. If your first act is a prototype, keep it on itch with a password. If strangers ask for another run, then a public Early Access is a distribution avenue.",
      },
      {
        name: "Cosmetic wardrobe, pack separate",
        tag: "Optional revenue",
        body: "Sell alternate frames and costumes that do not change numbers. Price the pack as art, not as the game. Two products: a base game and a clearly marked add-on.",
      },
      {
        name: "Free-to-play, gacha, or energy",
        tag: "Rejected",
        body: "It fights the design. A deckbuilder that nags you to buy a revive is a different genre with a different reputation.",
      },
    ],
  },
];

export default function AvenuesPage() {
  return (
    <div>
      <PageIntro
        kicker="02 · Avenues"
        title="Several legal shapes. One that a tiny team can finish."
        lede="The explorer applies the constraints to a concrete plan. The cards under it are the avenues it is choosing among, including the ones it keeps refusing."
      />
      <AvenueExplorer />

      <section className="mt-14 flex flex-col gap-10">
        {avenues.map((group) => (
          <div key={group.group}>
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-3xl">{group.group}</h2>
              <p className="text-sm text-muted-foreground">
                Default lean: {group.pick}
              </p>
            </div>
            <div className="grid gap-3 lg:grid-cols-2">
              {group.options.map((option) => (
                <article
                  key={option.name}
                  className="rounded-xl bg-card p-4 ring-1 ring-foreground/10"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-xl">{option.name}</h3>
                    <Badge variant="outline">{option.tag}</Badge>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                    {option.body}
                  </p>
                </article>
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="mt-14 max-w-3xl">
        <h2 className="text-3xl">How the cosmetic pack stays a cosmetic</h2>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Three grades share one combat ruleset. Wardrobe ships in every
          binary. Evening adds alternate victory stills on desktop behind the
          store’s content survey. Private is a separate desktop product.
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Store terms decide which build each shelf receives; the ledger on
          the sources page tracks the current terms. Keep a kill switch so a
          pulled pack never takes the base game down with it.
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          This plan is costumes, victory illustrations, and alternate card
          frames. The minute the cosmetic pack is the only reason to play, the
          deckbuilder comps stop applying.
        </p>
      </section>
    </div>
  );
}
