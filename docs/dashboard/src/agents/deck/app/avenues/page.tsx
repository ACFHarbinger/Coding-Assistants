import type { Metadata } from "next";
import { Cite } from "@/components/cite";
import { AvenueExplorer } from "@/components/avenue-explorer";
import { PageIntro } from "@/components/page-intro";
import { Badge } from "@/components/ui/badge";

export const metadata: Metadata = {
  title: "Avenues",
  description:
    "Engine, store, monetization, and adult-content options for a small-team anime roguelike deckbuilder.",
};

const avenues = [
  {
    group: "Engine",
    pick: "Godot 4",
    options: [
      {
        name: "Godot 4 + an external foundry",
        tag: "Default",
        body: "MIT license, no revenue share, a real 2D renderer, and exports for Windows, macOS, Linux, Android, and iOS. C# if you want typed effects. GDScript if you want the editor to get out of the way. The balance foundry lives in Python or TypeScript and reads the same card schema. Community MCP bridges exist for the editor; they are for wiring, not for inventing rules.",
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
        body: "A single-act browser build is a reasonable festival and itch toy. Two years of UI, saves, mods, and mobile export will hurt more in a hand-rolled canvas than in Godot. Phaser is an avenue for the demo, not for 1.0.",
      },
    ],
  },
  {
    group: "Stores",
    pick: "Steam first, explicit pack separable",
    options: [
      {
        name: "Steam SFW base, explicit pack apart",
        tag: "Default",
        body: "The base game is labeled honestly and is complete. Suggestive material uses Steam’s content tools. Explicit material is its own DLC or app id, so a payment-processor complaint can unpublish the pack without unpublishing the game. July 2025 showed that “certain kinds” of adult content can be removed with little notice.",
      },
      {
        name: "SFW game, adult as a free mod",
        tag: "Simpler compliance",
        body: "You ship one clean build everywhere and let adults mod. You avoid a second SKU. You also take on support, piracy of the mod, and no revenue for the art that took the longest. Fine if the explicit work is a gift to yourself. Weak if it is part of the business.",
      },
      {
        name: "Adult-first on itch, DLsite, or your own site",
        tag: "A different company",
        body: "Discovery tilts toward people shopping for explicit games, which trains the product into a visual novel with cards. itch.io’s own July 2025 update: Stripe will not process “content designed for sexual gratification,” and paid adult pages were still being rebuilt. DLsite lost major card brands in 2024. An adult-specialist merchant account is the fallback for a pack, not the home of the game.",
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
        name: "Cosmetic wardrobe, explicit pack separate",
        tag: "Optional revenue",
        body: "Sell alternate frames and costumes that do not change numbers. Price the explicit pack as art, not as the game. House Party on GOG is the structural precedent: a milder base, an Adults Only add-on, two products.",
      },
      {
        name: "Free-to-play, gacha, or energy",
        tag: "Rejected",
        body: "It fights the design, it fights the mobile adult rules, and it is not where Balatro’s phone revenue came from. A deckbuilder that nags you to buy a revive is a different genre with a different reputation.",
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
        <h2 className="text-3xl">How the adult pack stays a cosmetic</h2>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Three grades share one combat ruleset. Wardrobe is clothed and ships
          in every binary, including the phone build you will make later.
          Evening is suggestive — clearer skin, sheer layers, pin-up victory
          stills — and stays on desktop behind the store’s content survey.
          Private is explicit and is a separate desktop product. The mobile
          export is a different preset whose asset roots do not include the
          Private folder. Hiding a sprite at runtime is not compliance. Absence
          is compliance.
          <Cite id="apple" />
          <Cite id="google" />
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Epic’s agreement refuses pornography and Adults Only ratings, so Epic
          receives the Wardrobe build only.
          <Cite id="epic" /> GOG can be pitched the way House Party is sold: base
          game on the main page, explicit add-on beside it, if they want the
          game at all.
          <Cite id="gog" /> Steam can carry a labeled adult game, and since July
          2025 it can also remove “certain kinds” when a payment processor
          objects. Keep Private inside fictional, consensual, adult material,
          and keep a kill switch.
          <Cite id="steam-adult" />
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Gameplay sex scenes are a different craft and a different store
          shelf. This plan is costumes, victory illustrations, and alternate
          card frames. The minute the explicit pack is the only reason to play,
          you are making a visual novel and the deckbuilder comps stop applying.
        </p>
      </section>
    </div>
  );
}
