export const researchDate = "10 October 2026";

export type Avenue = {
  id: string;
  name: string;
  stance: string;
  fit: string;
  money: string;
  content: string;
  givesUp: string;
  shape: string[];
};

export const avenues: Avenue[] = [
  {
    id: "sfw-steam",
    name: "SFW premium, Steam first",
    stance: "Recommended",
    fit: "A 1–3 person team that wants the deckbuilder audience, a normal payment stack, and a later mobile port of the same game.",
    money: "One premium purchase, about $17.99–$19.99, plus a free demo. Wishlist growth and a Next Fest demo do the distribution work. Optional SFW cosmetic or soundtrack DLC later. Adult wardrobe, if you still want it, is a separate build on a specialist store after 1.0, and it is not in the Steam depot.",
    content: "Combat, story, and store-page art stay in a range Steam, a future mobile store, and a trailer can all show. Characters are adults. Romance and costume can be stylish without being explicit.",
    givesUp: "You do not harvest the adult-catalog search traffic. You also wait, on purpose, before maintaining a second art pass.",
    shape: [
      "Paper prototype and a headless rules sim.",
      "One-act demo that a stranger will replay.",
      "Steam page, demo, Next Fest.",
      "Early Access only if the demo is already loved.",
      "Desktop 1.0, then a SFW mobile port.",
      "Adult cosmetic edition only after the SFW game stands on its own.",
    ],
  },
  {
    id: "dual",
    name: "Two catalogs from the first public build",
    stance: "Viable if the wardrobe is the point",
    fit: "You already know you want an 18+ presentation, and you accept two storefronts, two age gates, and a smaller mainstream first impression.",
    money: "Steam (or itch) sells the SFW game. itch, DLsite, or your own site sells the adult build. Revenue is split, and the adult side depends on processors that have already cut stores off.",
    content: "Same rules, same numbers, two art sets. The adult build swaps portraits, outfits, and a few lines. It does not add sexual combat mechanics, so the balance lab stays one lab.",
    givesUp: "Discovery. Adult-only pages are hidden until the player opts in, and some countries never see them. A mixed marketing message can also convince the Slay the Spire audience that the game is not for them.",
    shape: [
      "Lock the effect grammar before drawing either wardrobe.",
      "Ship the SFW demo publicly.",
      "Keep adult files out of the Steam content upload. Steam asks you to disclose adult content that is in the build even when players cannot reach it.",
      "Sell the adult build where the current processor rules allow it.",
      "Mobile and any later console get the SFW build only.",
    ],
  },
  {
    id: "adult-first",
    name: "Adult-first, mainstream later",
    stance: "A funding path, not a platform path",
    fit: "You need income during a long production, and you are willing to be an adult-game studio first.",
    money: "Patreon or SubscribeStar during development, then DLsite, Nutaku, or itch. Nutaku’s catalog is built around free-to-play purchases, which fights a premium deckbuilder. Patron income is real and revocable.",
    content: "You can be more explicit, inside the themes card networks still allow. Fictional adults only. The March 2026 Patreon standard is a good production rule everywhere: characters must be unmistakably adults.",
    givesUp: "Apple, Google Play, Epic, and consoles. Also the default Steam browse audience. Payment partners tightened this category through 2025 and 2026, so a single-platform adult business is fragile.",
    shape: [
      "Build the combat loop in a SFW prototype anyway, so a later all-ages edition is not a rewrite.",
      "Fund art and music with memberships.",
      "Release the full adult game on specialist stores.",
      "Only then cut an all-ages edition for Steam and mobile.",
    ],
  },
  {
    id: "publisher",
    name: "Self-publish the demo, take a publisher for the launch",
    stance: "After the game is fun",
    fit: "A solo developer who wants help with trailers, festivals, localization, and the business, the way Balatro shipped with Playstack.",
    money: "You give up a share of revenue and some control. In exchange someone who has shipped this genre handles the parts that are not design. Do not sign before a public demo exists. A publisher cannot invent the hook.",
    content: "Whatever you have already decided about SFW versus adult has to be in the contract. Many publishers will not touch an adult SKU, which is another reason to keep that SKU separate.",
    givesUp: "Margin, and the freedom to change storefront strategy without a conversation.",
    shape: [
      "Finish a vertical slice and a trailer.",
      "Talk to publishers with numbers: wishlist count, demo completion, median run length.",
      "Keep the right to ship a SFW version.",
      "Use the publisher for Chinese localization, trailer cuts, and the Next Fest push.",
    ],
  },
  {
    id: "mobile-f2p",
    name: "Mobile free-to-play first",
    stance: "Poor fit",
    fit: "A live-ops studio with a user-acquisition budget. That is not a 1–3 person premium deckbuilder team.",
    money: "Installs are cheap to want and expensive to buy. Mobile RPG revenue has been declining, and the games that still earn are built around long retention systems. Your optimization background would get spent on monetization elasticity instead of combat.",
    content: "Explicit sexual content is not allowed on the Apple App Store or Google Play. An adult cosmetic plan and a mobile-first plan contradict each other.",
    givesUp: "The design. Energy timers, gacha cards, and a battle pass are a different game from Slay the Spire.",
    shape: [
      "Skip this as the first product.",
      "Ship a premium desktop game.",
      "Port that premium game to mobile the way Slay the Spire did, with a touch interface and the same rules.",
    ],
  },
];

export type Stack = {
  id: string;
  name: string;
  cost: string;
  best: string;
  language: string;
  desktop: string;
  mobile: string;
  lab: string;
  verdict: string;
};

export const stacks: Stack[] = [
  {
    id: "godot",
    name: "Godot 4, .NET",
    cost: "Free, MIT, no royalty.",
    best: "A 2D card game whose real product is a deterministic rules engine.",
    language: "C# for rules, UI, and tools. GDScript only if you prefer it and accept a slower batch sim.",
    desktop: "Windows, macOS, and Linux from one export. This is the first ship target.",
    mobile: "Android export is usable for a later SFW port. iOS signing needs a Mac. Touch UI has to be designed from the first card layout, not retrofitted.",
    lab: "The same C# assembly runs headless under dotnet test. Python reads the logs. You do not keep a second copy of the rules.",
    verdict: "Default choice. Pin a stable 4.x release the week you start, and do not chase engine upgrades during a content push.",
  },
  {
    id: "unity",
    name: "Unity 6",
    cost: "Personal edition is free under the current revenue and funding limits. Pro was quoted around $2,310 per seat per year in 2026 comparisons. Re-read the license before you commit. Unity has changed it before.",
    best: "You already ship C# in Unity, or a mobile port in year one is a hard requirement.",
    language: "C#. The asset store can save UI time and can also bury you in other people’s card templates.",
    desktop: "Excellent.",
    mobile: "The most beaten-in path to iOS and Android, including plugins you may not want.",
    lab: "Headless mode and batchmode exist. The editor is heavier than Godot for a game that is mostly interface.",
    verdict: "Choose it for the platform pipeline, not for the deckbuilder. If mobile is two years away, the extra machinery is a tax.",
  },
  {
    id: "custom",
    name: "Your own engine",
    cost: "Free libraries, expensive months.",
    best: "A research harness you already have, and a game you are willing to delay.",
    language: "TypeScript with Pixi, or Rust with Bevy. Both can render cards. Neither ships a UI toolkit, an animator, an exporter, and a console-ready input stack as a weekend.",
    desktop: "You will write the windowing, the save system, and the accessibility yourself.",
    mobile: "A second project.",
    lab: "This is the trap. The sim is the part you are good at, so it will feel productive while the game that players touch does not exist.",
    verdict: "Do not. Put the research energy inside a stock engine.",
  },
  {
    id: "gamemaker",
    name: "GameMaker",
    cost: "Free to learn. About $99.99 once, to sell. Console export is a separate enterprise deal.",
    best: "A jam-length prototype of the card loop, thrown away or kept only as a reference.",
    language: "GML. Fine for a prototype, awkward for a large effect grammar and a headless balance lab.",
    desktop: "Proven by many shipped 2D games.",
    mobile: "Supported, with less room to grow a tools pipeline.",
    lab: "You will end up reimplementing the rules in Python anyway.",
    verdict: "A two-week toy if Godot feels unfamiliar. Not the production stack.",
  },
];

export const artLevels = [
  {
    id: "ask",
    coding: "Ask a question in the browser",
    name: "Critique",
    human: "You draw the study. You photograph or export it. You ask a specific question against a rubric: silhouette, construction, value groups, color, tangents, readability at card width.",
    agent: "The model answers in words. It may mark up a copy. It does not replace the drawing.",
    done: "You can say what you will change on the next attempt, and the next attempt is drawn by you.",
    failure: "You ask “make this good” and trace whatever comes back. You practiced prompting, not drawing.",
  },
  {
    id: "boilerplate",
    coding: "Let a CLI tool write boilerplate",
    name: "Scaffold",
    human: "You decide the canvas size, the palette, the layer names, and the pose in one sentence.",
    agent: "Through a Krita MCP, it creates the document, the perspective guides, the named layers, and the export preset. In Blender it can build a mannequin and a camera.",
    done: "You start drawing on a correct file in under a minute, and you can throw the file away without losing a decision.",
    failure: "The scaffold becomes the picture. Guides are not art direction.",
  },
  {
    id: "pattern",
    coding: "Implement a pattern you already designed",
    name: "Pass",
    human: "You supply line art, a flat color script, and masks. The style bible is already written. A saved ComfyUI graph inside Krita AI Diffusion is the pattern, the way a repository pattern is a pattern.",
    agent: "It runs that graph: line-art ControlNet, a shadow pass inside your mask, a prompt written in the dialect the checkpoint actually wants. Booru tags for a booru anime model, sentences for a natural-language model.",
    done: "The new layer is a proposal under your lines. You paint the parts that break the model sheet.",
    failure: "You raise denoise until the model invents a different character, then call it a pass.",
  },
  {
    id: "draft",
    coding: "Draft a feature, then edit it",
    name: "Paint-over",
    human: "You provide a thumbnail, a posed mannequin render, a palette, and the expression note. You remain able to redraw the result.",
    agent: "It proposes a full color draft at low denoise into a new layer, using your depth and line renders as controls. krita-mcp applies it to the open document so it lands in your undo history.",
    done: "You spend the evening painting, not rerolling. The shipped pixels contain your corrections, and you can disclose the generated layer honestly.",
    failure: "A slot machine. Fifty seeds, no drawing, a card that does not match the card next to it.",
  },
];

export const roadmap: Record<
  "1" | "2" | "3",
  { phase: string; span: string; outcome: string }[]
> = {
  "1": [
    {
      phase: "Rules on paper",
      span: "Weeks 1–6",
      outcome:
        "Thirty cards, one fighter, one enemy pattern, played with real cards on a table. A written effect grammar. No engine yet.",
    },
    {
      phase: "Headless sim",
      span: "Weeks 6–10",
      outcome:
        "The same thirty cards in C#. Seeded, logged, covered by property tests. A dumb heuristic can finish a fight.",
    },
    {
      phase: "Ugly playable",
      span: "Months 3–5",
      outcome:
        "Godot UI over that sim. Placeholder portraits. You can lose a run. Art practice is five hours a week and is not on the critical path.",
    },
    {
      phase: "One finished character",
      span: "Months 5–8",
      outcome:
        "Model sheet, bust cards that read at 300 pixels, a capsule sketch. Strangers play an act.",
    },
    {
      phase: "Public demo",
      span: "Months 8–12",
      outcome:
        "Steam page after, not before, someone outside the team asks to play again. Simplified Chinese glossary started.",
    },
    {
      phase: "Early Access or a long demo",
      span: "Months 12–18",
      outcome:
        "About 70–90 cards, three acts, one boss. Early Access only if the demo’s reviews are already strong.",
    },
    {
      phase: "Desktop 1.0",
      span: "Months 18–24",
      outcome:
        "Content locked, soundtrack, trailer, launch discount plan. Mobile and any adult edition are explicitly not in this date.",
    },
  ],
  "2": [
    {
      phase: "Split the work",
      span: "Weeks 1–4",
      outcome:
        "One person owns the effect grammar and the sim. The other owns the style bible and starts drawing immediately. Both play the paper game.",
    },
    {
      phase: "Slice",
      span: "Months 2–4",
      outcome:
        "Playable fight and a real portrait in the same week. The art direction is no longer theoretical.",
    },
    {
      phase: "Demo and page",
      span: "Months 4–8",
      outcome:
        "A Next Fest candidate. Music is contracted if neither of you is a composer.",
    },
    {
      phase: "1.0 desktop",
      span: "Months 10–16",
      outcome:
        "The calendar shrinks because art and code overlap. It does not shrink because the card count grew.",
    },
    {
      phase: "Port and wardrobe",
      span: "After 1.0",
      outcome:
        "SFW mobile port, then a decision about a separate adult build using the style you can now actually draw.",
    },
  ],
  "3": [
    {
      phase: "Three lanes",
      span: "Month 1",
      outcome:
        "Design and simulation, art direction, and audio plus community. Nobody’s lane is “help.”",
    },
    {
      phase: "Weekly playtest",
      span: "Months 2–6",
      outcome:
        "A build every week. The third person runs the playtests and the wishlist pipeline so the designer does not also become the marketing department.",
    },
    {
      phase: "Demo",
      span: "Months 5–8",
      outcome:
        "Same scope as the solo demo. The extra person buys polish and a trailer, not a second character.",
    },
    {
      phase: "1.0",
      span: "Months 9–14",
      outcome:
        "Reachable if scope stays at one fighter. A third character is how three-person teams miss a year.",
    },
  ],
};

export const sources = [
  {
    title: "Savepoint Research, roguelike deckbuilder market on Steam",
    href: "https://savepointresearch.com/",
    note: "Live collection 17 August 2026. 1,604 tagged titles, prices, review concentration, review-multiplier revenue estimates.",
  },
  {
    title: "Savepoint Research, October 2024 versus August 2026",
    href: "https://savepointresearch.com/roguelike-deckbuilder-market-2024-vs-2026",
    note: "Same tag measured twice. Hit rate, median gross, and concentration.",
  },
  {
    title: "Alinea Analytics, via Icon Era’s roguelike sales roundup",
    href: "https://icon-era.com/statistics/roguelike-sales/",
    note: "Genre Steam gross, and the July 2026 Slay the Spire 2 copy and revenue estimates. Estimates, not Valve statements.",
  },
  {
    title: "Alinea Analytics, Steam DLC attach rates",
    href: "https://alineaanalytics.substack.com/p/steam-dlc-data-high-attach-rates",
    note: "Monster Train 2 copies, gross, and the Railforged DLC attach rate.",
  },
  {
    title: "Raijin, Balatro Steam estimate",
    href: "https://raijin.gg/app/2379780/Balatro",
    note: "Steam-only estimate as of 10 October 2026. Narrower than Playstack’s all-platform unit claim.",
  },
  {
    title: "Game Developer, Slay the Spire 1.5 million",
    href: "https://www.gamedeveloper.com/business/after-a-worrisome-start-i-slay-the-spire-i-has-sold-more-than-1-5-million-copies",
    note: "Mega Crit’s own early milestone, GDC 2019, including the slow first days and the China share.",
  },
  {
    title: "Mega Crit, about the studio",
    href: "https://www.megacrit.com/about/",
    note: "Started as two people. The sequel is a larger remote team.",
  },
  {
    title: "Shane the Gamer, indie statistics roundup",
    href: "https://www.shanethegamer.com/research/indie-games-statistics/",
    note: "Mordor Intelligence indie market figures and Alinea’s 2025 Steam totals.",
  },
  {
    title: "SUPERJUMP, State of Indie 2026, part 2",
    href: "https://www.superjumpmagazine.com/state-of-indie-2026-part-2-economics-and-pricing/",
    note: "Indie-tag Steam revenue and the wider industry context.",
  },
  {
    title: "Sensor Tower, Action and Strategy deep dive",
    href: "https://sensortower.com/blog/gaming-deep-dive-action-and-strategy",
    note: "Slay the Spire 2’s share of deckbuilder revenue, and the multi-year mobile RPG decline.",
  },
  {
    title: "KinkyGames, adult games on Steam",
    href: "https://kinkygames.io/sfw/stats/",
    note: "Snapshot 10 October 2026. Title counts, prices, genre mix, their revenue estimate.",
  },
  {
    title: "Veilwright Studio, where adult games can be sold in 2026",
    href: "https://veilwrightstudio.com/journal/where-to-sell-adult-games/",
    note: "Store comparison updated 7 October 2026. Not legal advice. Policies move.",
  },
  {
    title: "Steamworks onboarding rules",
    href: "https://partner.steamgames.com/doc/gettingstarted/onboarding",
    note: "Adult labeling, and the July 2025 payment-processor clause.",
  },
  {
    title: "Steamworks content survey",
    href: "https://partner.steamgames.com/doc/gettingstarted/contentsurvey",
    note: "Disclose adult content present in the build. Pre-generated versus live-generated AI. No live-generated adult sexual content.",
  },
  {
    title: "itch.io, NSFW update",
    href: "https://itch.io/updates/update-on-nsfw-content",
    note: "July 2025 deindexing and the Stripe suspension for 18+ payments.",
  },
  {
    title: "Krita AI Diffusion",
    href: "https://github.com/Acly/krita-ai-diffusion",
    note: "Inpaint, ControlNet, regions, and custom ComfyUI workflows inside Krita.",
  },
  {
    title: "krita-mcp",
    href: "https://github.com/chafamaster2000/krita-mcp",
    note: "An MCP bridge that drives AI Diffusion inside the open document.",
  },
  {
    title: "mcp-for-blender",
    href: "https://github.com/ahujasid/mcp-for-blender",
    note: "MCP control of a live Blender session, including viewport checks and Python.",
  },
];
