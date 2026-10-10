export const AS_OF = "10 October 2026";

export type SourceKind = "Official" | "Estimate" | "Policy" | "Secondary";

export type Source = {
  id: string;
  title: string;
  outlet: string;
  url: string;
  when: string;
  kind: SourceKind;
  summary: string;
};

export const sources: Source[] = [
  {
    id: "sts2",
    title: "The Neowsletter, March 2026",
    outlet: "Mega Crit",
    url: "https://megacrit.com/news/2026-3-13-neowsletter-issue-20/",
    when: "13 March 2026",
    kind: "Official",
    summary:
      "Mega Crit said Slay the Spire 2 had sold 3,000,000 units in about a week after the 5 March 2026 Early Access launch, with more than 25,000,000 runs attempted. Run tracking started after launch, so the run count is a floor.",
  },
  {
    id: "genre",
    title: "How much did the roguelike deckbuilder market grow on Steam, 2024–2026?",
    outlet: "Savepoint Research",
    url: "https://savepointresearch.com/roguelike-deckbuilder-market-2024-vs-2026",
    when: "Snapshots 28 Oct 2024 and 17 Aug 2026",
    kind: "Estimate",
    summary:
      "Every Steam game tagged Roguelike Deckbuilder: 667 titles to 1,604 (+140%). Released titles 352 to 835 (+137%). Announced pipeline 315 to 769. Odds of 1,000+ reviews worsened from 55/352 (about 1 in 6) to 90/835 (about 1 in 9). Median review count 93 to 52. Top 10 games’ share of reviews 64% to 67%, while total reviews grew from 531,373 to 1,200,075. Top 5% share 75% to 84%. Review-multiplier lifetime gross for the tag: $285–474M to $682M–$1,137M. Median released paid title’s estimated lifetime gross about $37,000 to about $19,200. Median launch price of the newest cohort $10.99 (2024, n=115) to $9.50 (2026 through 17 Aug, n=239). Share of paid titles under $15 rose from 76% to 84%. Slay the Spire 2 had 224,676 reviews and 57% positive (“Mixed”) in the later snapshot. Balatro’s reviews grew from 52,014 to 197,022. 253 releases in the first 7.5 months of 2026 versus 145 in all of 2024. Units are estimated as 30–50× reviews times list price, before discounts, refunds, regional pricing, and the platform cut.",
  },
  {
    id: "sts-est",
    title: "Slay the Spire sales estimates",
    outlet: "GamesBerry, Raijin, SteamData.AI",
    url: "https://gamesberry.app/game/slay-the-spire",
    when: "Observed October 2026",
    kind: "Estimate",
    summary:
      "The original game’s Steam lifetime is not a published Mega Crit total in these sources. GamesBerry: about 5 million copies and $81.1M gross, range $40.6–202.8M, from 219,283 reviews, price $24.99 as of 9 Oct 2026. Raijin: about 5.5 million copies and $82.5M gross. SteamData.AI: about 7.7 million units and about $230M gross. The spread is the point. Use the studio’s own sequel announcement for anything you treat as fact.",
  },
  {
    id: "balatro-units",
    title: "Balatro global unit sales",
    outlet: "Statista",
    url: "https://www.statista.com/statistics/1546856/balatro-global-unit-sales/",
    when: "January 2025 figure",
    kind: "Secondary",
    summary:
      "Statista reports Balatro at 5 million units by January 2025, with over 1 million in the first month after the February 2024 release, developed by LocalThunk and published by Playstack. The same page describes mobile “in-app purchase” revenue above $9 million by January 2025. Later reporting from the developer’s side describes the mobile game as a premium purchase with no ads. Treat the $9 million as an app-store gross figure, not as evidence of a gacha.",
  },
  {
    id: "balatro-mobile-early",
    title: "Balatro nears $4.4m on mobile",
    outlet: "PocketGamer.biz, citing AppMagic",
    url: "https://www.pocketgamer.biz/balatro-nears-44m-on-mobile-amid-a-sudden-spending-surge/",
    when: "About two months after the 26 September 2024 mobile launch",
    kind: "Estimate",
    summary:
      "Almost $4.4 million gross mobile revenue in two months. $1 million in the first week. Premium price of $9.99. No in-app purchases and no ads. LocalThunk said the mobile game would not add predatory monetization.",
  },
  {
    id: "premium-mobile",
    title: "Premium mobile games are back, releases up 77% in 2025",
    outlet: "AppMagic data as retold by GamesIndustry and secondary writeups",
    url: "https://db.readgg.com/db/stories/premium-mobile-games-are-back-with-releases-up-77-in-2025",
    when: "2025 totals, reported into 2026",
    kind: "Estimate",
    summary:
      "Premium mobile releases rose 77% in 2025 to just under 750 titles. Free-to-play was still 96% of downloads. PC and console ports to mobile went from 7 in 2024 to 23 in 2025, and port revenue was up 44.6% year over year. Balatro: $21.3 million mobile revenue and 3.1 million downloads. Slay the Spire lifetime mobile revenue is quoted as $13.1 million in one retelling and $13.7 million in another of the same dataset. Human Fall Flat $7.8 million, Dead Cells $6.5 million. These are vendor estimates, not studio filings.",
  },
  {
    id: "monster-train",
    title: "Monster Train welcomes 500,000 players",
    outlet: "Shiny Shoe",
    url: "https://shinyshoe.com/news/monster-train-welcomes-500000-players/",
    when: "About 11 months after the May 2020 launch",
    kind: "Official",
    summary:
      "Shiny Shoe said the game had hosted over 500,000 players in its first 11 months. Later third-party Steam models disagree with each other (one public model around 552,000 Steam units, another around 784,000 units and roughly $20 million gross). The studio number is the one to quote. It is players, not a revenue statement.",
  },
  {
    id: "inscryption",
    title: "Inscryption sales report",
    outlet: "Devolver Digital, via press",
    url: "https://www.gamepressure.com/newsroom/inscryption-is-a-great-success/zb3bb4",
    when: "About ten days after the 19 October 2021 launch",
    kind: "Official",
    summary:
      "Devolver said sales passed 250,000 copies in about ten days, across Steam, GOG, and Humble. The useful lesson is the demo: the game began as a 48-hour Ludum Dare prototype.",
  },
  {
    id: "chrono",
    title: "Chrono Ark Steam estimates",
    outlet: "Raijin and SteamData.AI",
    url: "https://raijin.gg/app/1188930/Chrono_Ark",
    when: "October 2026",
    kind: "Estimate",
    summary:
      "Closest widely cited anime roguelike-deckbuilder comp, and it is also a party RPG, so it is a heavier game than a one-fighter duel. Raijin, 4 October 2026: about 338,300 Steam copies and $5.1 million gross, 91% positive across 13,792 reviews. SteamData.AI: about $5.95 million and 449,000 units. Full release 3 May 2024, list price about $24.99. Use the band, not a single dollar.",
  },
  {
    id: "touhou",
    title: "Touhou: Lost Branch of Legend estimates",
    outlet: "SteamData.AI, SteamPulse/VGI, GameRevenueData",
    url: "https://steamdata.ai/game/1140150/touhou-lost-branch-of-legend",
    when: "2026 observations of a 17 August 2022 release",
    kind: "Estimate",
    summary:
      "A smaller anime deckbuilder with a 93% positive score and on the order of 2,000 reviews, priced at $29.99. Public models do not agree: roughly $0.6 million, $1.5 million, and $2.3 million gross depending on the site. Quote it only as “a focused anime deckbuilder can clear a living, and the measurement error is large.”",
  },
  {
    id: "vgi",
    title: "Global Indie Games Market Report 2024",
    outlet: "Video Game Insights / Sensor Tower",
    url: "https://app.sensortower.com/vgi/assets/reports/VGI_Global_Indie_Games_Market_Report_2024.pdf",
    when: "Data as of 30 September 2024",
    kind: "Estimate",
    summary:
      "Their segmentation is a rule of thumb for first-year performance, and they say so. Hobbyists (1–2 people): on the order of 2–20k units and about $50k. Small teams (about 3–15): 20–200k units and about $1 million. Middle market (about 15–50): 200k–1 million units and about $10 million. Triple-I (50+): 1 million-plus units and $50 million-plus. By 2024, more than half of indie full-game revenue on Steam was coming from a handful of Triple-I titles. A 1–3 person studio sits on the hobbyist/small-team line. The $1 million band is not a median.",
  },
  {
    id: "jordan",
    title: "AA and indie Steam games with at least $500 revenue in 2024",
    outlet: "IndiegameJordan, using GameDiscoverCo and Gamalytic estimates",
    url: "https://www.reddit.com/r/GameDevelopment/comments/1ihl5lr/i_collected_data_on_all_the_aa_indie_games_that/",
    when: "Collected mid-January 2025",
    kind: "Estimate",
    summary:
      "About 18,000 Steam games released in 2024. Filtering to AA, indie, and hobbyist titles with at least $500 left 5,773 games; games under $500 were the largest cut, from about 18,000 down to 6,509 before the other filters. 84.98% of indie revenue and 83.92% of AA revenue sat in the top 10% of each set. Median revenue in this already-successful slice: $3,285 self-published, $16,222 publisher-backed. Tags with higher medians included NSFW, nudity, anime, simulation, strategy, and roguelite/roguelike. Lower medians included puzzle, arcade, platformer, and top-down. Balatro’s 2024 revenue in that dataset was about $28.0 million. Publisher correlation is not a causal claim.",
  },
  {
    id: "median-249",
    title: "Where the money is in making games in 2026",
    outlet: "Games Are Eating the World",
    url: "https://gamesareeatingtheworld.com/magazine/where-the-money-is-in-making-games",
    when: "2026, describing 2025 releases",
    kind: "Secondary",
    summary:
      "Reports a $249 median gross for a Steam game released in 2025, about $174 after a 30% platform cut, and says half of 2026 releases were under $290. About 300 of roughly 20,000 games shipped on Steam in 2025 passed $1 million (1.5% of that cohort). Also claims 12% of Steam indies eventually clear $1 million lifetime, a $30–60k median indie development cost, and 2025 funding mix of 56% self-funded, 28% publishing or project funding, 11% crowdfunding. This is a different universe from the genre study: all Steam releases, not the deckbuilder tag, and a different estimator. Read them together.",
  },
  {
    id: "steam-adult",
    title: "Steam payment-processor adult-content rule",
    outlet: "Valve, via Ars Technica, Kotaku, and Game Developer",
    url: "https://arstechnica.com/gaming/2025/07/steam-cracks-down-on-some-sex-games-to-appease-payment-processors/",
    when: "July–August 2025",
    kind: "Policy",
    summary:
      "In July 2025 Valve added a rule against content that may violate the rules of Steam’s payment processors, card networks, banks, or internet providers, “in particular, certain kinds of adult only content.” Games referencing incest, and some using slave or prison sexual framing, were removed. Valve told Kotaku that Mastercard did not speak to Valve directly; processors cited Mastercard Rule 5.12.7, which bars illegal transactions and, at the network’s discretion, material that may damage the brand, with examples including nonconsensual sexual behavior, sexual exploitation of a minor, nonconsensual mutilation, and bestiality. Labeled, age-gated adult content was not banned as a class. The phrase “certain kinds” is still vague.",
  },
  {
    id: "itch",
    title: "itch.io NSFW updates",
    outlet: "itch.io",
    url: "https://itch.io/updates/update-on-nsfw-content",
    when: "July 2025",
    kind: "Policy",
    summary:
      "Payment-processor scrutiny led itch.io to deindex NSFW pages and audit them. Stripe told itch.io it cannot support “content designed for sexual gratification.” Free adult pages were reindexed on 31 July 2025 if payments were disabled. Paid adult reindexing was still in progress, with itch.io looking for other processors. Sexualized images of real people are forbidden. Depictions of minors or minor-presenting characters are forbidden. Fictional illustrated adult content can be allowed when it is legal and within the processor rules.",
  },
  {
    id: "epic",
    title: "Epic Games Store distribution agreement",
    outlet: "Epic Games",
    url: "https://dev.epicgames.com/portal/en-US/distribution-agreement",
    when: "Current public agreement",
    kind: "Policy",
    summary:
      "The product must not be pornography or intended for sexual gratification, and it must not carry an ESRB Adults Only rating (a blockchain exception exists and does not help here). An explicit pack does not belong on Epic. A non-explicit build might.",
  },
  {
    id: "apple",
    title: "App Review Guidelines, 1.1.4",
    outlet: "Apple",
    url: "https://developer.apple.com/app-store/review/guidelines/",
    when: "Current public guidelines",
    kind: "Policy",
    summary:
      "Overtly sexual or pornographic material is disallowed: explicit descriptions or displays of sexual organs or activities intended to stimulate erotic rather than aesthetic or emotional feelings. There is no adult toggle that makes an explicit card pack acceptable on iOS.",
  },
  {
    id: "google",
    title: "Google Play sexual content policy",
    outlet: "Google Play",
    url: "https://support.google.com/googleplay/android-developer/answer/9878810",
    when: "Current public policy",
    kind: "Policy",
    summary:
      "Apps that contain or promote sexual content, pornography, or services intended to be sexually gratifying are not allowed. Nudity can be allowed when the primary purpose is educational, documentary, scientific, or artistic, and it is not gratuitous. Sexually suggestive nude or minimally clothed poses are listed among the things not to ship. A deckbuilder’s explicit costume pack does not fit the artistic-nudity exception as Google describes it.",
  },
  {
    id: "gog",
    title: "GOG mature catalog and explicit add-ons",
    outlet: "GOG",
    url: "https://www.gog.com/en/game/house_party_explicit_content_addon",
    when: "House Party add-on page; FreedomToBuy campaign August 2025",
    kind: "Policy",
    summary:
      "GOG is curated and does sell explicit games, including ESRB Adults Only add-ons kept separate from a milder base game. House Party’s explicit add-on is the structural precedent: the base game stays sellable on stricter shelves, the adult scenes live in a DLC. In August 2025 GOG publicly opposed payment-processor delistings. Curation means they can still say no.",
  },
  {
    id: "dlsite",
    title: "DLsite card-brand suspension",
    outlet: "Automaton West",
    url: "https://automaton-media.com/en/news/dlsite-disables-visa-mastercard-payment-after-attempt-to-outsmart-credit-card-companies/",
    when: "April 2024",
    kind: "Secondary",
    summary:
      "DLsite suspended Visa and Mastercard, then American Express, after a dispute over adult-content tags. JCB was the remaining card brand in that report. A Japanese adult storefront is not a stable day-one cash register.",
  },
  {
    id: "usco",
    title: "Copyright and Artificial Intelligence, Part 2: Copyrightability",
    outlet: "U.S. Copyright Office",
    url: "https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf",
    when: "January 2025 report, building on the March 2023 registration guidance",
    kind: "Policy",
    summary:
      "U.S. copyright protects human-authored expression. Prompts alone generally do not make a person the author of the output. Human-authored expressive inputs, creative selection and arrangement, and creative modifications can be protected even when AI-generated material is also in the work. Purely AI-generated material is not. This is United States doctrine. Other countries differ. It is not a substitute for reading the model’s license.",
  },
  {
    id: "steam-ai",
    title: "Steam AI disclosure wording",
    outlet: "Valve, as reported by GamingOnLinux and PC Gamer from the developer form",
    url: "https://www.gamingonlinux.com/2026/01/valve-tweak-steam-ai-disclosure-form-for-developers-to-clarify-its-for-content-consumed-by-players/",
    when: "January 2026 clarification of the 2024 policy",
    kind: "Policy",
    summary:
      "The form asks about AI content that ships with the game or appears in marketing and is consumed by players: artwork, sound, narrative, localization. Efficiency tools are not the focus. Pre-generated and live-generated content are separate. Live generation also requires a description of guardrails against illegal output. Steam’s earlier statement to GamesIndustry still stands in spirit: the developer is responsible for having the rights, and training-data law is unsettled.",
  },
  {
    id: "krita-ai",
    title: "Krita AI Diffusion",
    outlet: "Acly",
    url: "https://github.com/Acly/krita-ai-diffusion",
    when: "Plugin docs current through 2026",
    kind: "Secondary",
    summary:
      "A Krita plugin with ComfyUI underneath. Generation can be limited to a selection, refined at a chosen strength, split by region prompts tied to layers, and guided with ControlNet (line art, scribble, pose, depth, canny) and IP-Adapter references. Custom ComfyUI graphs can be run from Krita with the canvas as input and a Krita Output node. This is the in-editor tool, as opposed to a prompt box in a browser.",
  },
  {
    id: "krita-mcp",
    title: "Krita MCP adapters",
    outlet: "dcc-mcp and Thunda10 Paintbridge",
    url: "https://github.com/dcc-mcp/dcc-mcp-krita",
    when: "2026",
    kind: "Secondary",
    summary:
      "dcc-mcp-krita exposes a typed catalog: documents, layers, bounded pixel writes, filters are more limited, save and export, with loopback auth and no caller-supplied Python. Paintbridge, published on itch.io in October 2026, advertises a wider painting catalog (shapes, gradients, Krita’s filters, canvas snapshots the assistant can see) for Claude, Cursor, and similar clients, also on localhost. Either is a junior hand inside a file you already structured. Neither is a reason to skip learning the brush.",
  },
  {
    id: "blender-mcp",
    title: "Blender Lab MCP server",
    outlet: "Blender",
    url: "https://www.blender.org/lab/mcp-server/",
    when: "Requires Blender 5.1 or newer",
    kind: "Official",
    summary:
      "Blender’s own lab project: an add-on inside Blender and a separate MCP process. It is a natural-language interface to Blender’s Python API. Use it to block in a pose mannequin or a prop you will draw over. Do not take a second career in production 3D unless a teammate already has one.",
  },
  {
    id: "godot-mcp",
    title: "Community Godot MCP servers",
    outlet: "mkdevkit/godot-mcp and others",
    url: "https://github.com/mkdevkit/godot-mcp",
    when: "2026, Godot 4.4+",
    kind: "Secondary",
    summary:
      "Open-source bridges that let an MCP client call the Godot 4 editor. Useful once a project exists, for scene wiring and inspection. They are not an official engine feature and they are the wrong way to invent the combat rules.",
  },
];

export function sourceById(id: string): Source {
  const found = sources.find((source) => source.id === id);
  if (!found) throw new Error(`Unknown source ${id}`);
  return found;
}
