export type TeamSize = 1 | 2 | 3;
export type Pace = "nights" | "half" | "full";
export type ConsoleIntent = "pc-only" | "later" | "required";
export type AdultPlan = "wardrobe" | "split" | "in-base";
export type ArtDepth = "system" | "illustrated" | "animated";
export type CodeHome = "gdscript" | "csharp" | "typescript" | "rust";
export type Mechanic = "forecast" | "lanes" | "party";

export type Brief = {
  team: TeamSize;
  pace: Pace;
  console: ConsoleIntent;
  adult: AdultPlan;
  art: ArtDepth;
  code: CodeHome;
  mechanic: Mechanic;
};

export const DEFAULT_BRIEF: Brief = {
  team: 2,
  pace: "half",
  console: "later",
  adult: "split",
  art: "illustrated",
  code: "csharp",
  mechanic: "forecast",
};

export type Severity = "stop" | "watch" | "note";

export type Warning = { severity: Severity; text: string };

export type Plan = {
  engine: string;
  engineWhy: string;
  foundry: string;
  mechanic: string;
  mechanicWhy: string;
  content: string;
  stores: string[];
  scope: {
    characters: string;
    cards: string;
    illustrations: string;
    envelope: string;
  };
  firstNinety: string[];
  warnings: Warning[];
};

const PACE_LABEL: Record<Pace, string> = {
  nights: "nights and weekends",
  half: "about half time",
  full: "full time",
};

export function recommend(brief: Brief): Plan {
  const warnings: Warning[] = [];
  const scope = buildScope(brief);

  if (brief.adult === "in-base") {
    warnings.push({
      severity: "stop",
      text: "Explicit art inside the base binary blocks the App Store, Google Play, and the Epic Games Store, and it puts the whole Steam listing on the payment-processor risk surface that moved in July 2025. Split the pack. The rest of this plan assumes you do.",
    });
  }

  if (brief.console === "required" && brief.team === 1) {
    warnings.push({
      severity: "stop",
      text: "A required console launch is a second product: certification, accounts, and a porter. Ship the PC game first, even if Unity is the engine you pick so the port is possible later.",
    });
  }

  if (brief.mechanic === "party" && brief.team === 1 && brief.pace === "nights") {
    warnings.push({
      severity: "stop",
      text: "A party roster is a content machine. Chrono Ark, the closest anime comp, is a party RPG and still a multi-year production. On solo nights, pick Forecast or cut the roster to two companions.",
    });
  }

  if (brief.art === "animated" && brief.team === 1) {
    warnings.push({
      severity: "watch",
      text: "Full character animation plus learning to draw plus a new combat system is three apprenticeships. Animate one portrait and one attack flourish. Leave the rest as strong stills until the loop is fun.",
    });
  }

  if (brief.code === "rust") {
    warnings.push({
      severity: "watch",
      text: "Rust is a good language for a simulator if you already think in it. It is a poor place to learn UI, cards, and anime illustration at the same time. Keep Bevy as a weekend spike, not the shipping engine.",
    });
  }

  if (brief.art === "system") {
    warnings.push({
      severity: "note",
      text: "Systemic art, in the Balatro sense, is how a solo developer ships. It also refuses the drawing practice you said you want. Use it for UI chrome and card frames, and still paint a small set of originals.",
    });
  }

  if (brief.console === "later") {
    warnings.push({
      severity: "note",
      text: "Consoles stay off the critical path. Revisit them only after the PC game has reviews a porter or publisher can read. Godot console work goes through a third party such as W4 Games; Unity’s console path is first-party and still not free of process.",
    });
  }

  warnings.push({
    severity: "note",
    text: "Every character is an adult, written down as such in the style bible, with adult proportions. No school setting, no school uniforms, no childlike faces in any pack. That constraint is ethical, and it is also how Steam, payment networks, and mobile stores treat this material.",
  });

  return {
    engine: engineName(brief),
    engineWhy: engineWhy(brief),
    foundry: foundryLine(brief),
    mechanic: mechanicName(brief.mechanic),
    mechanicWhy: mechanicWhy(brief.mechanic),
    content: contentLine(brief),
    stores: storeLines(brief),
    scope: {
      characters: scope.characters,
      cards: scope.cards,
      illustrations: scope.illustrations,
      envelope: `${scope.lo}–${scope.hi} months at ${PACE_LABEL[brief.pace]}, ${brief.team} ${brief.team === 1 ? "person" : "people"}. A planning envelope, not a forecast.`,
    },
    firstNinety: firstNinety(brief),
    warnings,
  };
}

function engineName(brief: Brief): string {
  if (brief.console === "required") return "Unity 6 for the client";
  if (brief.code === "csharp") return "Godot 4 with C#";
  if (brief.code === "gdscript") return "Godot 4 with GDScript";
  if (brief.code === "typescript") return "Godot 4 client, TypeScript foundry";
  return "Godot 4 client, Python foundry";
}

function engineWhy(brief: Brief): string {
  if (brief.console === "required") {
    return "Pick Unity only because console certification is a launch requirement. The game is still 2D, data-driven, and premium. Keep the balance foundry outside the editor so a later engine argument does not throw away the math.";
  }
  if (brief.code === "typescript") {
    return "Godot owns scenes, input, animation, and export to desktop and later mobile. TypeScript owns the part that matches how you already work: a seeded simulator and an optimizer you can unit-test. A Phaser build is a fair public demo, and a weak place to live for two years.";
  }
  if (brief.code === "rust") {
    return "Ship on Godot. Use Rust only if the Python foundry is actually slow, which a card game with a few thousand simulated games will not be. Bevy would teach you an engine while you are trying to learn a combat puzzle and a drawing practice.";
  }
  if (brief.code === "csharp") {
    return "C# in Godot gives you typed combat effects and a language you can share with the foundry’s data contracts. You avoid Unity’s runtime-fee history and you keep a purpose-built 2D renderer. GDScript remains available for UI glue if a scene is faster that way.";
  }
  return "GDScript is the shortest path from an empty project to a hand of cards. Use it if the editor should disappear. Keep effects as data, not as one-off scripts, so the foundry can read the same rules the game runs.";
}

function foundryLine(brief: Brief): string {
  const lang =
    brief.code === "typescript"
      ? "TypeScript"
      : brief.code === "rust"
        ? "Python first, Rust only after a profile says so"
        : "Python with a real solver (OR-Tools or equivalent)";
  return `${lang}, reading the same card schema the game ships. It never runs inside the player’s combat loop.`;
}

function mechanicName(mechanic: Mechanic): string {
  if (mechanic === "forecast") return "Forecast duel";
  if (mechanic === "lanes") return "Lane assignment";
  return "Party bonds";
}

function mechanicWhy(mechanic: Mechanic): string {
  if (mechanic === "forecast") {
    return "The player sees a small, honest probability cloud of enemy intents and spends cards to look, to collapse a branch, or to answer the branch they named. The puzzle uses your optimization background in the design, not as a neural net in the HUD. It is also one screen, which a tiny team can finish.";
  }
  if (mechanic === "lanes") {
    return "Monster Train’s vertical defense is the reference: several lanes, a shared hand, and a visible assignment problem. It is a strong game shape and a crowded one. Take it only if the forecast duel does not excite you after two weeks of paper play.";
  }
  return "Companions change the card pool the way a party RPG does. Chrono Ark shows the audience exists. It also shows the art and writing load. Choose this when someone on the team wants to own characters more than systems.";
}

function contentLine(brief: Brief): string {
  if (brief.adult === "wardrobe") {
    return "One all-ages wardrobe. Costumes, frames, and victory stills that can ship on Steam, GOG, Epic, and later mobile. No explicit pack in this plan. You can add one later only as a separate desktop product.";
  }
  if (brief.adult === "in-base") {
    return "Refuse the in-base explicit build. Use three grades anyway: Wardrobe ships everywhere, Evening is suggestive and desktop-only, Private is an explicit desktop pack whose files are absent from the mobile export.";
  }
  return "Three grades, one ruleset. Wardrobe ships everywhere, including the future mobile binary. Evening is suggestive, desktop-only, behind Steam’s content tools. Private is explicit, a separate desktop SKU, never required for power, and compiled out of mobile rather than merely hidden.";
}

function storeLines(brief: Brief): string[] {
  const lines = [
    "Free SFW demo on itch.io for playtests. Do not put explicit pages on a store whose card processor is still refusing that category.",
    "Steam page early, SFW capsule and trailer, wishlist campaign before you add content you are tired of drawing.",
    "Premium launch around $17.99–$19.99 if the slice looks finished. The genre’s median list price fell toward $9.50 because thin games flooded the tag. Do not follow them down.",
  ];
  if (brief.adult !== "wardrobe") {
    lines.push(
      "Explicit pack as its own Steam DLC or app id, so it can be unpublished without taking the game with it. GOG is the curated precedent for an Adults Only add-on sold beside a milder base game.",
    );
  }
  lines.push(
    "Epic Games Store only for a build that is not pornography and not Adults Only. Read the distribution agreement again at submission time.",
  );
  lines.push(
    "Mobile six to twelve months after the desktop game is actually done. Premium, no ads, Wardrobe cosmetics only. Apple’s guideline 1.1.4 and Google Play’s sexual-content policy are bans, not age gates.",
  );
  if (brief.console !== "pc-only") {
    lines.push(
      "Consoles last, with a publisher or a specialist porter, and only for the SFW build.",
    );
  }
  return lines;
}

function firstNinety(brief: Brief): string[] {
  const engine =
    brief.console === "required" ? "Unity" : "Godot 4";
  return [
    "Week 1, on paper: twelve cards, one enemy, a notebook for hidden intent. If you do not want a second game, change the mechanic before you open the editor.",
    `Week 2: ${engine} draws five rectangles and resolves one turn from data, not from hard-coded buttons.`,
    "Week 2, beside the code: Krita, one brush, five heads from construction. No generation, no tracing into the game.",
    "Week 3: a seeded log. A script plays 200 random legal games and prints a win rate. The number can be bad. The pipeline cannot be.",
    "Week 6: twenty cards, one boss pattern, and a single clothed silhouette that still reads at 160 pixels.",
    "Week 12: ten people who like this genre finish a run of your ugly slice. You watch. You do not explain.",
  ];
}

function buildScope(brief: Brief): {
  characters: string;
  cards: string;
  illustrations: string;
  lo: number;
  hi: number;
} {
  let lo = brief.pace === "nights" ? 22 : brief.pace === "half" ? 12 : 9;
  let hi = brief.pace === "nights" ? 32 : brief.pace === "half" ? 18 : 14;
  if (brief.team === 2) {
    lo = Math.max(8, lo - 2);
    hi = Math.max(lo + 3, hi - 2);
  }
  if (brief.team === 3) {
    lo = Math.max(7, lo - 4);
    hi = Math.max(lo + 3, hi - 4);
  }

  let characters: number = brief.team;
  let cardLo = brief.team === 1 ? 50 : brief.team === 2 ? 100 : 140;
  let cardHi = brief.team === 1 ? 80 : brief.team === 2 ? 140 : 180;
  let artLo = brief.team === 1 ? 16 : brief.team === 2 ? 32 : 48;
  let artHi = brief.team === 1 ? 28 : brief.team === 2 ? 50 : 70;

  if (brief.pace === "nights") {
    cardHi -= 10;
    artHi -= 6;
  }
  if (brief.pace === "full" && brief.team > 1) {
    cardHi += 20;
    artHi += 10;
  }
  if (brief.art === "animated") {
    hi = Math.round(hi * 1.3);
    characters = Math.max(1, characters - 1);
    artLo = Math.round(artLo * 0.7);
    artHi = Math.round(artHi * 0.75);
  }
  if (brief.art === "system") {
    lo = Math.round(lo * 0.85);
    hi = Math.round(hi * 0.9);
    artLo = Math.max(8, Math.round(artLo * 0.45));
    artHi = Math.max(12, Math.round(artHi * 0.5));
  }
  if (brief.mechanic === "party") {
    characters += 2;
    cardLo = Math.round(cardLo * 1.25);
    cardHi = Math.round(cardHi * 1.3);
    hi = Math.round(hi * 1.2);
  }
  if (brief.mechanic === "lanes") {
    cardLo = Math.round(cardLo * 1.05);
    cardHi = Math.round(cardHi * 1.1);
  }

  const characterLabel =
    brief.mechanic === "party"
      ? `${characters} playable or companion portraits`
      : `${characters} playable fighter${characters === 1 ? "" : "s"}`;

  return {
    characters: characterLabel,
    cards: `${cardLo}–${cardHi} cards in the 1.0 pool`,
    illustrations:
      brief.art === "animated"
        ? `${artLo}–${artHi} finished stills, plus animation on one portrait only`
        : `${artLo}–${artHi} finished illustrations, the rest as frames, icons, and type`,
    lo,
    hi,
  };
}
