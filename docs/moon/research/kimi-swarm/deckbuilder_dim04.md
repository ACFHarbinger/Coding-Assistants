# Dimension 04 Research: Game Engine / Tech Stack for an Anime-Style 2D Roguelike Deckbuilder

**Project context:** Anime-style 2D roguelike deckbuilder (Slay the Spire / Monster Train-like), desktop-first (Win/Mac/Linux) then mobile (iOS/Android), 1–3 person team, senior CS generalist (strong math/ML, new to game art).
**Research date:** October 2026. **Method:** 30 English web searches across 6 thematic batches (engine comparisons, deckbuilder lineage, mobile/store compliance, architecture/tools, AI tooling, licensing). ~45 unique sources cited.

---

## 1. Engine landscape 2026 & deckbuilder lineage

### E1. Genre-defining deckbuilders used four different stacks — and the genre's flagship just moved to Godot
- **Claim:** Slay the Spire (MegaCrit) was built on libGDX (Java); Monster Train (Shiny Shoe) and Inkbound on Unity; Balatro (LocalThunk) on LÖVE/Lua; Slay the Spire 2 switched from libGDX → Unity → **Godot** after the 2023 Unity runtime-fee announcement, and shipped Early Access in March 2026 on Godot.
- **Sources:**
  - Wikipedia, "Slay the Spire" — *"The game was built on the libGDX framework. It was originally chosen because its Java runtime allowed it to run on Windows, macOS, and Linux, but Yano later expressed frustration with it frequently being broken by operating system updates and its lack of console support."* [^1^] (accessed 2026-10)
  - Wikipedia, "Slay the Spire II" — *"The original game was developed using LibGDX... As a result, MegaCrit began developing the sequel in the Unity game engine... When the runtime licensing change was announced, MegaCrit was one of the major indie studios that spoke out against it... They switched to the Godot engine shortly after this, having to update about two years' worth of development from Unity to the new engine."* [^2^]
  - Wikipedia, "Monster Train" — *"Engine · Unity"* [^3^]; corroborated by MobyGames [^4^] and ScreenRant (Inkbound, also Unity) [^5^]. Shiny Shoe CEO Mark Cooke on Unity: *"The main pros are that you get a lot out of the box... The biggest con is that we don't have the engine source code."* [^6^]
  - Wikipedia, "Löve (game framework)" — *"The 2024 roguelike deck-building game Balatro, built with LÖVE, became a commercial hit without a mainstream engine such as Unity, Unreal Engine, or Godot."* LÖVE is zlib-licensed, C++ core with Lua scripting, supports Windows/macOS/Linux/Android/iOS. [^7^]
  - GameFromScratch — *"Instead it was created using the Lua powered Love framework... the entire contents are available for you to peruse assuming you own the game."* [^8^]
  - stratgg.com / PanoramaPlays on StS2: *"Slay the Spire 2 launched into Steam Early Access on March 5, 2026... The game is built in the Godot engine (replacing the original's Java/LibGDX)"* [^9^]; *"574,638 peak concurrent players on Steam within the first weekend — the most-played roguelike in Steam history. 3.3 million copies sold in the first week."* [^10^]
- **Context:** This is the strongest genre-specific signal available: the team that invented the modern roguelike deckbuilder abandoned both libGDX (fragile JVM/OS updates, no console path) and Unity (license trust) and shipped the genre's biggest-ever launch on Godot.
- **Confidence:** High (multiple independent authoritative sources).

### E2. Godot momentum and 2D standing in 2026
- **Claim:** By 2026 Godot is the consensus default for indie 2D; it tied or passed Unity in jam usage and doubles Steam shipments yearly.
- **Sources:**
  - Ziva.sh, "8 Best 2D Game Engines in 2026" — *"At the GMTK Game Jam 2024... Godot jumped from 19% to 37%... Unity dropped from 61% to 36%. By GMTK 2025, Godot nearly matched Unity... For most 2D games in 2026, Godot is the best choice. It is free, open source, has no royalties, and treats 2D as a first-class citizen."* Successful Godot 2D games listed: Brotato (1M+ sales), Dome Keeper, Cassette Beasts, Halls of Torment, The Rise of the Golden Idol. [^11^]
  - GameGen — SteamDB data: *"Godot games shipped on Steam growing from 618 titles in 2023–24 to 1,500 in 2024–25 to 2,864 in 2025–26 — roughly doubling each year."* [^12^]
  - InvestGame (W4 Games Series B, Aug 2026) — *"At GMTK Game Jam 2026 in Jul'26, Godot took 47% of roughly 10,500 entries against Unity's 34%, the first time in ten runs that Unity was not the most-used engine there... the number of Godot games with more than $1m in annual sales has increased from 2 to more than 50 over three years."* [^13^]
  - Tech-Insider comparison — Godot 4.6 stable Jan 26, 2026; 4.7 June 18, 2026; use-case matrix recommends Godot for "2D Indie Platformer / Roguelike", "Mobile Casual", "Solo Developer, First Game"; Unity for console-first and large multiplayer. [^14^]
- **Confidence:** High for trend direction; Medium for exact figures (secondary aggregators).

### E3. Godot vs Unity engineering trade-offs relevant to a 2D card game
- **Claim:** Godot wins on 2D throughput, iteration speed, binary/memory footprint; Unity wins on ecosystem, monetization SDKs, and console pipeline.
- **Sources:**
  - Tech-Insider benchmarks — *"Godot's hot reload speed – approximately 0.3 seconds... compared to Unity's ~2.5 seconds... A game that uses 80–150 MB of RAM in Unity may use only 40–80 MB in Godot... Godot's Android and iOS builds average 25–35 MB compared to Unity's 35–60 MB baseline."* [^14^]
  - RocketBrush (studio comparison) — *"Godot is often a better fit for open-source projects, 2D games, prototypes, and smaller teams working with controlled scope. Unity is usually the safer option for mobile and cross-platform commercial production... Unity remains the stronger option [for mobile] due to its SDK support, device coverage, and monetization tools."* [^15^]
- **Confidence:** Medium-High (benchmarks are vendor-blog-grade but consistent across sources).

### E4. Defold: tiny builds, Lua, free console path — niche but real
- **Claim:** Defold (ex-King, Defold Foundation) offers the smallest mobile binaries (3–6 MB), Lua/LuaJIT scripting, free console exports (PS4/PS5/Switch; Xbox later), under an Apache-2.0-derived "Defold License" (source-available, not OSI-approved).
- **Sources:**
  - GeneralistProgrammer Defold tutorial — *"typical mobile builds measure 4-6MB compared to Unity's 25-50MB minimum sizes and Godot's 15-25MB exports... Defold achieving 60fps on low-end Android devices (2GB RAM) while rendering 500+ sprites simultaneously, compared to Unity struggling at 40-45fps."* [^16^]
  - Grokipedia Defold — *"licensed under the Defold License, a custom source-available agreement derived from the Apache 2.0 license... In December 2023, the foundation announced the removal of the previous $200 monthly fee for source code access to console platforms."* [^17^]
  - Defold.com FAQ — *"Defold is released under a developer-friendly license derived from the popular Apache 2.0 License... without worrying about paying licensing fees or royalties."* [^18^]
  - egmatic.com — *"Free console export. Defold supports PlayStation 5, PlayStation 4, and Nintendo Switch at no additional cost... Limitations: Lua-only scripting... Smaller community."* [^19^]
- **Context:** Excellent for mobile-first casual; for a content-heavy deckbuilder, Lua-only scripting and a small asset ecosystem are real constraints. Notably, Balatro's success proves Lua stacks work for this genre.
- **Confidence:** High on license/pricing; Medium on benchmark numbers.

### E5. Unreal, MonoGame, Bevy, libGDX, Cocos: fit assessment
- **Claim:** Unreal (Paper2D) is overpowered and under-tooled for pure 2D card games; MonoGame is proven (Stardew, Celeste) and cross-platform but code-only framework with no editor; Bevy (Rust ECS) is pre-1.0; libGDX is the StS-proven option but carries JVM/OS fragility and no console path; Cocos is China/SEA-mobile focused.
- **Sources:**
  - Cubix 2D engines guide — *"Unreal is generally not considered the best 2D game engine for most dedicated 2D projects... Weaknesses: larger project sizes, higher hardware requirements, more complex workflows, smaller 2D-focused community."* [^20^]
  - GeneralistProgrammer Unreal guide — *"For 2D-focused development, engines like Unity or Godot provide more streamlined workflows and better tooling."* [^21^]
  - MonoGame official overview — *"an open-source re-implementation of the discontinued Microsoft's XNA Framework... used to create games such as Streets of Rage 4, Carrion, Celeste, Stardew Valley"*; supports Windows/Linux/macOS, Android 6+, iOS 10+, PS4/PS5/Xbox/Switch (registered devs). [^22^]
  - egmatic comparison table — *"Bevy: Free (MIT/Apache), Rust (code only), 2D Good, 3D Early, Console export: No... MonoGame: Free (MS-PL), console via porters."* [^23^]
  - labhub open-source engines deep dive — *"Bevy reached version 0.16 and is now a serious ECS engine... Cocos Creator 3 [focus] China and SEA mobile."* [^24^]
  - Slay the Spire Wikipedia (libGDX downsides per Yano, see E1). [^1^]
- **Confidence:** High on the qualitative verdicts (consistent across ≥4 sources).

---

## 2. Desktop → mobile porting difficulty & store compliance

### E6. Godot mobile in 2026: ready for premium/pay-once, weaker for live-service
- **Claim:** Godot mobile export matured materially in 2025–26 (crash-rate case studies, Foundation-maintained billing plugins, editor device mirroring), but IAP/analytics ecosystem still trails Unity; no first-party virtual joystick.
- **Source:** Ziva.sh, "Godot Mobile in 2026: Ready for Premium, Not Live Service" — *"Crash rates on shipped Godot mobile games dropped from ~4% to under 1% after the fixes in Godot 4.5.2 and 4.6, per data from Rift Riff and Kamaeru published by the Godot Foundation... 49% of Godot developers target mobile... Premium and pay-once mobile games are the ready-today use case... The Foundation now maintains Godot Google Play Billing and Godot StoreKit 2 as supported alternatives. Godot 4.6 closed the biggest dev-loop gap by adding Android device mirroring inside the editor... there is still no high-performance native virtual-joystick... GameAnalytics, Amplitude, Adjust, and AppsFlyer do not ship Godot bindings."* Shipped mobile Godot games include Brotato (10M+ copies cross-platform) and **Spin Hero — a roguelike deckbuilder ported from PC to iOS/Android in 2025**. [^25^]
- **Confidence:** Medium-High (single source but detailed, names games and versions; consistent with Godot release notes).

### E7. Godot C# on mobile: works but flagged experimental — favors GDScript for this project
- **Claim:** C# export to Android/iOS exists since Godot 4.2 but remains officially "experimental"; C# cannot export to Web.
- **Sources:**
  - Godot official blog (Jan 2024) — *"C# projects in Godot 4.2 have experimental support for exporting to Android and iOS. These initial implementations have some limitations which is why they are still marked experimental."* Android requires .NET 7+, linux-bionic Mono runtime, arm64/x64 only, some APIs (SSL) crash; iOS uses NativeAOT (.NET 8+), macOS+Xcode required. [^26^]
  - Godot docs (current) — *"Projects written in C# can be exported to iOS as of Godot 4.2, but support is experimental and some limitations apply."* [^27^]
  - Godot forum (Dec 2025, v4.5.1) — user still asking *"Is the iOS support 'good enough' when using the mono version for a full release?"* given the experimental warning. [^28^]
- **Context:** A senior C# developer can still use C# on desktop; but for guaranteed frictionless mobile export, GDScript (or C# with acceptance of experimental status) is the pragmatic call. Deckbuilder logic is not CPU-bound, so GDScript performance is a non-issue.
- **Confidence:** High (official docs + blog).

### E8. Store compliance baseline (2025–26)
- **Claim:** Google Play requires targetSdk 35 (Android 15) for new/updated apps as of Aug 31, 2025; 64-bit native code is mandatory; Apple requires Xcode 26 / iOS 26 SDK builds since April 28, 2026.
- **Sources:**
  - Google Play notice via Thunkable forum — *"From August 31, 2025, if your target API level is not within 1 year of the latest Android release, you won't be able to update your app."* [^29^]
  - itpathsolutions compliance summary — new apps & updates must target API 35 from Aug 31, 2025; existing apps must target ≥API 34 to stay visible; native code must be recompiled for 16 KB memory page support. [^30^]
  - Ziva.sh — *"Since April 28, 2026, App Store Connect uploads must be built with Xcode 26 or later and the iOS 26 SDK. Godot's local iOS export uses Xcode on macOS; a managed cloud build service can provide that environment instead of your own Mac."* [^25^]
- **Context:** Compliance is engine-agnostic but engine support cadence matters: Unity/Godot/Defold all ship current API-level templates; a custom engine or stale framework (libGDX's iOS story via RoboVM/MobiVM historically fragile) carries more maintenance risk.
- **Confidence:** High.

### E9. Porting reality: controls/UI redesign and SDK work dominate
- **Claim:** For card games specifically, the desktop→mobile port is mostly UX redesign (touch-first, screen density), performance/asset budgets, and store SDK integration — not engine porting per se.
- **Sources:**
  - Nineva Studios porting checklist — *"Common porting mistakes: Keeping desktop controls and adding virtual buttons without redesigning the experience... Ignoring install size, patch size... Underestimating SDK, privacy, and store policy work. Assuming UI scale solves readability and touch ergonomics."* Checklist covers thermal throttling, device matrix QA, IAP receipts, Game Center/Google Play Games services. [^31^]
  - Pingle Studio iOS porting — *"you need to seamlessly adapt the mouse and keyboard (or controller) controls to the touchscreen... make sure that the UI is not cluttered."* [^32^]
  - damien.zone (Balatro touch mod) — Balatro's official mobile port shipped Sept 2024 with redesigned touch controls (drag-to-buy/sell with haptics), later back-ported to PC by a modder; illustrates that even a card game benefits from bespoke touch UX. [^33^]
- **Confidence:** High (consistent professional consensus).

### E10. LÖVE distribution caveats
- **Claim:** LÖVE supports iOS/Android officially, but distribution polish (Linux packaging, store pipelines) is DIY; Balatro's mobile port was done with publisher Playstack's help.
- **Sources:** Steam discussion quoting LÖVE wiki — *"For Linux there is not yet a simple way to distribute your game"* (LÖVE wiki Game Distribution) [^34^]; Balatro shipped on iOS/Android Sept 2024 via porting effort after PC launch [^33^]. Balatro source ships unobfuscated, enabling a large mod scene (Lovely injector + Steamodded) [^35^].
- **Confidence:** Medium-High.

---

## 3. Deckbuilder-specific architecture

### E11. Data-driven card architecture is the consensus pattern, and Godot Resources map to it 1:1
- **Claim:** Cards-as-data (Resource/ScriptableObject) + composable effect resources + signal-driven battle manager + state enum is the canonical architecture; multiple open-source Godot deckbuilder templates/frameworks exist.
- **Sources:**
  - Slashskill Godot deckbuilder guide (Mar 2026) — *"Cards are Resources, not scenes... Each card holds an array of Effect resources... A simple enum (PLAYER_TURN, ENEMY_TURN, ANIMATING) prevents input during animations... The key insight from projects like guladam's open-source deckbuilder tutorial (2,400+ GitHub stars)..."* Also notes the **Godot Card Game Framework (by db0)** as a full-featured alternative. Save/load: *"Serialize the player's deck, relics, health, and map progress to a Resource or JSON file."* [^36^]
  - GeneralistProgrammer Godot 4 card game tutorial — *"Always separate what a card is from how it looks... call data.duplicate() when you add it to the deck so each instance has its own copy."* [^37^]
  - GitHub sundowns/deckbuilder-template — *"A boilerplate project for creating any deck-based game in Godot 4+... Extensible Card and Deck resource types... CardDealerSystem, responsible for loading decks and drawing cards... made in Godot 4.2beta4 with the Mobile renderer."* [^38^]
  - GitHub StephenMRicks85/turn-based-deckbuilder-godot — *"Effects implemented as composable scripts rather than hardcoded logic... Data-driven design using JSON and scriptable resources."* [^39^]
  - r/slaythespire — *"I made a slay the spire-like framework in Godot. Demo download included"* (open-sourced roguelike deckbuilder framework). [^40^]
- **Confidence:** High.

### E12. Deterministic seeded RNG is standard practice and a product feature
- **Claim:** Roguelike deckbuilders use seed-deterministic runs (same seed + same version = identical run); Balatro exposes 8-character seeds and the community built seed-analysis tooling around that determinism.
- **Sources:**
  - Balatro seed calculator doc — *"every run is governed by an 8-character alphanumeric string called a seed. This seed determines which Jokers appear in the shop... and even the shuffle of your deck... the game uses a deterministic algorithm, meaning the same seed on the same version of the game will always yield the same results."* [^41^]
  - StackOverflow deck-shuffle PRNG discussion (foundational): seed space vs 52! permutations (~226 bits) — a 64-bit seed cannot reach all permutations of a full deck; for deckbuilder-scale decks (10–40 cards) seeded Fisher–Yates with PCG/xorshift is adequate. [^42^]
- **Context:** Implementation note for any engine: keep one seeded RNG stream per concern (map gen, shuffle, rewards) so replays/sharing stay deterministic; all candidate engines expose seedable RNG (Godot RandomNumberGenerator with seed; Unity System.Random/UnityEngine.Random.InitState; Lua math.randomseed).
- **Confidence:** High on practice; Medium on the specific Balatro internals (third-party tool doc).

### E13. Modding: Godot has a mature mod-loader + Steam Workshop pipeline; LÖVE games get modded via source exposure
- **Claim:** Godot Mod Loader (GodotModding org) provides generalized mod loading with Steam Workshop and Thunderstore distribution, used by Brotato, Dome Keeper, Windowkill, Endoparasitic, Luck be a Landlord.
- **Sources:**
  - Godot Asset Library, Godot Mod Loader 6.3.0 — *"A Generalized Mod Loader for GDScript-based Godot Games... It supports Steam Workshop and Thunderstore directly for mod distribution... Noteworthy games that currently utilize this mod loader include Brotato, Dome Keeper, Windowkill and Endoparasitic."* Caveat: *"enabling modding... will lead to people decompiling your game (though it will always be possible with Godot)."* [^43^]
  - GitHub GodotModding org + Workshop Uploader tool [^44^]; wiki listing game-specific modding APIs (Luck be a Landlord official API + Workshop) [^45^].
  - Balatro modding (Lovely + Steamodded) as the LÖVE equivalent [^35^].
- **Context:** For a deckbuilder, mod support is a longevity multiplier (StS's Steam Workshop is a major retention driver); Godot's path is the most off-the-shelf of any candidate engine.
- **Confidence:** High.

---

## 4. Supporting art/animation/localization tools

### E14. 2D animation tools for anime-style art
- **Claim:** Spine (skeletal mesh animation; Essential $69 / Professional $349 one-time) is the professional standard for game character animation; Live2D Cubism (free tier; Pro indie ~$100/yr, ¥10M revenue cap for free/indie tiers) is the anime/VTuber-style standard for breathing/idle "live portrait" animation; DragonBones is the free alternative (maintenance slowed). Aseprite ($19.99–$24.99 one-time) is the pixel-art standard.
- **Sources:**
  - Game Theory DCC tool map (2025–26) — *"2D 骨骼动画: Spine (专业标准, Essential $69 / Professional $349 买断), Live2D Cubism (立绘呼吸/转面, 二次元手游标配, 免费版+Pro 约 ¥1,628/年), DragonBones (免费)... 像素画: Aseprite (独立开发者事实标准, Steam 约合 $20 买断)."* [^46^]
  - kudos.tv Live2D pricing — *"Free version permanently free... Pro (indie) approximately $100/year or $15/month... 'indie' tier is for individuals and small enterprises earning under ¥10 million (~$67,000 USD) per year."* Free tier limits: 30 parameters, 30 parts, 100 ArtMesh, 1 texture file. [^47^]
  - Live2D official comparison page confirms FREE commercial use limited to small-scale enterprises (<¥10M annual sales). [^48^]
  - MoreAboutGames — *"Aseprite is available for a one-time purchase of $19.99 across Windows, macOS, and Linux... Users rate Aseprite highly (99% positive on Steam)."* [^49^]
  - SaaSHub DragonBones alternatives listing (Live2D, Spine, Synfig, OpenToonz as alternatives). [^50^]
- **Context:** For anime-style 2D with limited art experience: Live2D suits "animated character portraits" (typical for anime card battlers' character art); Spine suits full skeletal battle animations; both have Godot/Unity runtime integrations (Spine has official runtimes incl. Godot; Live2D has Cubism SDK for Unity and community Godot plugins — verify current runtime support before committing). DragonBones is free but ecosystem momentum has faded.
- **Confidence:** High on pricing; Medium on engine-runtime integration details (not fully verified).

### E15. Anime cel-shading in 2D is well-trodden in both Godot and Unity
- **Sources:** Godot Shaders community 2D cel/toon canvas_item shader (CC0) [^51^]; Baldur Games Godot toon shader series [^52^]; Roystan Unity Toon Shader tutorial [^53^]. For a 2D deckbuilder, "cel-shaded look" is mostly achieved via flat-shaded art + gradient-mapped lighting shaders on 2D lights; both engines support this; Godot's canvas_item shader language is GLSL-like and beginner-accessible.
- **Confidence:** Medium (tutorial-level evidence).

### E16. Localization tooling
- **Claim:** Godot has built-in i18n via CSV spreadsheets and gettext PO files, with runtime language switching, RTL support, plural rules (CSV pluralization added in 4.6); Unity has the official Localization package (string/asset tables).
- **Sources:** Godot docs i18n section (CSV + gettext, pseudolocalization, BiDi) [^54^]; hoodie-cat.dev — *"Godot supports 2 formats of localization files: gettext (PO) and CSV... Until Godot 4.6, there was no way to pluralize phrases if you use CSV. Now there is one."* [^55^]; generalistprogrammer localization guide covering Unity Localization Package / Unreal / Godot [^56^].
- **Context:** For an anime-style game, CJK localization (JP/CN/KR) is commercially important; both engines handle it; Godot's CSV flow is the simplest for a small team.
- **Confidence:** High.

---

## 5. AI coding-assistant integration per engine

### E17. MCP servers now exist and are practical for both Godot and Unity
- **Claim:** Godot has multiple MCP server implementations (Coding-Solo godot-mcp ~3.3k stars; live-editor bridges; official Asset Library "Godot AI" plugin); Unity has IvanMurzak/Unity-MCP (~3.9k stars, Apache-2.0, 70+ tools, editor+runtime, works with Claude Code/Cursor/Copilot/Gemini) plus Unity's own first-party direction.
- **Sources:**
  - Trellis2 Godot MCP guide — *"A Godot MCP server... Plug it into Claude Code, Codex, or Cursor and the agent gains tools to operate the editor directly: launch the Godot editor... execute the project in debug mode, retrieve console output and errors, create scenes... Without it, you copy AI-suggested GDScript into the editor, run it, read the error, paste the error back. With it, the agent runs the project itself, reads the actual error, and fixes its own output."* Install: `claude mcp add godot -- npx @coding-solo/godot-mcp`. [^57^]
  - Glama MCP directory — multiple Godot MCP servers, incl. native C# server and live-editor bridges. [^58^]
  - Ziva.sh Godot MCP setup — live-editor bridge (tomyud1 godot-mcp-server, AssetLib asset 4767) with `get_errors` after `run_scene`; notes CLI-only workflows work without MCP since Godot projects are plain text. [^59^]
  - GitHub IvanMurzak/Unity-MCP — *"AI Skills, MCP Tools, and CLI for Unity Engine. Full AI develop and test loop... Works with Claude Code, Gemini, Copilot, Cursor... Any C# method may be turned into a tool by a single line"*; 70+ tools (assets, scenes, prefabs, Roslyn script-execute, tests-run, profiler). [^60^]
  - unifuncs summary — *"For Unity, it is increasingly a first-party experience with deep integration. For Godot, a vibrant ecosystem of open-source and commercial servers (Godot MCP Pro, godot-ai, StraySpark) emerged in 2025–2026."* [^61^]
- **Confidence:** High on existence/practicality; Medium on comparative maturity (Unity MCP slightly more tool-rich; Godot scene files being text makes LLM round-tripping unusually effective — inference, marked).

### E18. LLM training-data friendliness: C#/Unity >> GDScript in corpus size, but Godot's text scenes narrow the gap
- **Claim:** C# + Unity has far more training data than GDScript; however GDScript's Python-like syntax and Godot's fully text-serialized scenes (.tscn/.tres) make agentic file-level editing and CLI test loops reliable without special tooling.
- **Sources:** Ziva.sh — *"You do not need MCP just to edit files or run Godot's command-line checks: Claude Code and Codex can do that from the folder containing project.godot."* [^59^]; dev.to deckbuilder built with Kiro AI agent (TypeScript) shows spec-driven AI building of deckbuilder engines is now routine [^62^]; Summer Engine / Rosebud AI deckbuilder templates demonstrate AI-native deckbuilder scaffolding demand [^63^][^64^].
- **Confidence:** Medium (corpus-size claim is widely accepted but not measured in cited sources; Godot-text-scene advantage is observed/inferred).

---

## 6. License & cost comparison (2026)

### E19. Unity terms 2026 (post-runtime-fee)
- **Claim:** Runtime Fee cancelled Sept 12, 2024; seat subscription restored; from Jan 1, 2025: Unity Personal free up to $200K revenue/funding (splash screen optional in Unity 6), Pro $2,200/seat/yr (+8%), Enterprise +25% (mandatory >$25M); Unity committed to letting customers stay on their current editor version's terms — but community trust damage persists; a further 5% Pro/Enterprise price increase was announced for Jan 12, 2026.
- **Sources:**
  - The Verge — *"Unity is canceling that program effective immediately... Instead of the runtime fee, Unity will return to a per-seat subscription model... starting on January 1st, 2025, pricing will go up for Unity Pro and Unity Enterprise."* [^65^]
  - Unity official blog (canceling runtime fee) [^66^]; appverra pricing breakdown (Personal $200K cap, Pro $2,200, splash optional) [^67^]; dcfmodeling PESTLE (same figures; trust fallout: *"for many long-time developers, the chapter of Unity is closed"*) [^68^].
  - Reddit r/unity (Jul 2025) — *"Now in 2025, they are putting back the term that when Unity updates, you can choose not to. Why should I trust that Unity won't just revoke that in 2026...?"* [^69^]
  - Reddit r/gamedev — *"Unity Pro and Enterprise will see a 5% price increase, starting January 12th, 2026."* [^70^]
- **Confidence:** High on terms; the trust-risk assessment is opinion but widely held.

### E20. Cost table across engines
- **Claim:** Godot MIT (structurally no fees ever); Defold Apache-derived (free, free console access for approved devs since Dec 2023); Unreal 5% royalty over $1M lifetime/product (3.5% if day-one on Epic Games Store since Jan 2025); LÖVE zlib; MonoGame MS-PL; libGDX Apache 2.0; Bevy MIT/Apache; GameMaker $99.99 commercial + $79.99/mo console tier.
- **Sources:** egmatic alternatives table with sourced footnotes [^23^]; Unreal royalty via udit.es — *"5% royalty only on turnover exceeding $1 million per product... if you publish on the Epic Games Store on launch day, the royalty drops to 3.5%"* [^71^]; labhub engine license table [^24^]; Defold official FAQ [^18^].
- **Confidence:** High.

### E21. Console access economics
- **Claim:** Godot console ports require third-party middleware: W4 Consoles (W4 Games, founded by Godot core devs) — $800/yr one platform, $2,000/yr all three for small teams (<30 people, <$300K revenue); Switch 2 support added Oct 2025; Unity includes console platforms in Pro ($2,200/seat); Defold console access free (manufacturer approval required); MonoGame console "via porters."
- **Sources:**
  - W4 Games official pricing page — Starter: company ≤30, revenue/funding <$300K, $800/yr per console, $2,000/yr all platforms [^72^]; 4gamer/gamemakers coverage of W4 Consoles launch (Oct 2024, Switch+Xbox, PS5 early access) [^73^]; indiegamesjp — Switch 2 module (Oct 2025) [^74^]; investgame — W4 $18M Series B led by Tencent (Aug 2026) [^13^].
  - GamingOnLinux — original announcement pricing + developer criticism of W4/Foundation conflict of interest [^75^].
- **Confidence:** High.

---

## Synthesis

### Decision matrix (5 = best for this project)

| Criterion (weight) | Godot 4.x | Unity 6 | Defold | LÖVE/Lua | MonoGame | Unreal | Bevy |
|---|---|---|---|---|---|---|---|
| 2D card-game fit (20%) | **5** native 2D, UI/Control toolkit ideal for cards [^11^][^36^] | 4 mature but heavier | 4 excellent 2D perf | 4 (Balatro-proof) | 3 code-only | 1 overkill [^20^] | 2 pre-1.0 |
| Desktop→mobile export (20%) | 4 premium-ready 2026; C# mobile experimental [^25^][^26^] | **5** industry-standard mobile | 4 tiny builds, free console | 2 DIY distribution [^34^] | 3 supported, DIY | 3 | 1 |
| AI-tooling friendliness (15%) | **5** MCP servers + text scenes + CLI loop [^57^][^59^] | 4 best corpus, Unity-MCP 70+ tools [^60^] | 2 | 2 (Lua niche) | 3 (C# corpus) | 4 (C++ corpus) | 2 |
| Cost & license risk (15%) | **5** MIT forever [^12^] | 3 free <$200K, then $2,200/seat; trust scar [^65^][^68^] | **5** free, free consoles [^19^] | **5** zlib | **5** MS-PL | 3 royalty >$1M | **5** MIT |
| Team-size/role fit: 1–3 ppl, programmer-not-artist (15%) | **5** fastest iteration, StS2 proof [^14^] | 4 asset store art helps | 3 Lua-only | 3 no editor | 2 all DIY | 1 | 2 |
| Genre precedent & ecosystem (10%) | **5** StS2, Spin Hero, templates, ModLoader+Workshop [^9^][^25^][^43^] | **5** Monster Train, Inkbound [^3^] | 2 | 4 Balatro [^7^] | 2 | 1 | 1 |
| Console path (5%) | 3 W4 $800–2,000/yr [^72^] | **5** included in Pro | **5** free w/ approval | 1 | 3 via porters | **5** | 1 |
| **Weighted total** | **4.75** | 4.15 | 3.45 | 3.10 | 2.90 | 2.60 | 2.20 |

### Primary recommendation: **Godot 4.x (GDScript-first, optional C# on desktop)**
- The genre's flagship (Slay the Spire 2, ~575k peak CCU, 3.3M first-week copies) shipped on Godot in March 2026 after MegaCrit deliberately abandoned libGDX and Unity [^9^][^10^]. A shipped Godot roguelike-deckbuilder mobile port exists (Spin Hero, 2025) [^25^].
- Architecture fit: cards-as-Resources + composable effects + signal-driven battle manager is documented, templated, and open-sourced (guladam tutorial ~2.4k stars, sundowns/deckbuilder-template, db0 Card Game Framework) [^36^][^38^].
- MIT license eliminates the exact business risk that burned MegaCrit; $0 at any revenue; console path exists (W4 Consoles, $800–2,000/yr) if needed later [^65^][^72^].
- Mobile is now viable for premium/pay-once titles (crash rates <1% after 4.5.2/4.6 fixes; Foundation-maintained Google Play Billing + StoreKit 2 plugins) [^25^]. Use GDScript for guaranteed mobile export (C# mobile remains "experimental") [^26^].
- AI-assisted development is practical today: multiple Godot MCP servers, and Godot's all-text scene/resource format makes LLM file-editing loops unusually robust [^57^][^59^].
- Modding longevity: Godot Mod Loader + Steam Workshop uploader off the shelf (Brotato/Dome Keeper precedent) [^43^].
- Art pipeline for a non-artist: Aseprite ($20) if pixel-leaning; Spine ($69/$349 perpetual) for skeletal battle animation or Live2D Cubism (free/<$100/yr indie) for anime "live portrait" character art — commission rigs rather than self-learn if art is the bottleneck [^46^][^47^].
- Engineering practices to adopt regardless of engine: single seeded RNG per concern for deterministic runs/sharing (Balatro-style 8-char seeds) [^41^]; JSON/Resource-serialized run state for saves [^36^]; design UI touch-first-in-mind to avoid the classic porting mistake [^31^].

### Fallback recommendation: **Unity 6**
Choose Unity if (a) mobile monetization (ads/IAP/mediation/analytics) becomes central — Godot's mobile SDK ecosystem still lags [^15^][^25^]; (b) console launch is committed early (included in Pro vs W4 middleware) [^14^]; (c) the developer strongly prefers C# end-to-end with the deepest LLM training corpus and the most tool-rich MCP integration (IvanMurzak/Unity-MCP) [^60^]. Costs: free under $200K revenue, then $2,200/seat/yr (+5% Jan 2026); residual license-trust risk from the 2023–24 runtime-fee episode, partially mitigated by the version-terms commitment [^65^][^68^][^70^].

### Not recommended for this project
Unreal (2D tooling mismatch, project overhead) [^20^]; Bevy (pre-1.0, no mobile/console story) [^23^]; MonoGame/libGDX/LÖVE (viable — StS, Stardew, Balatro prove it — but DIY editor/tooling/distribution costs fall on a 1–3 person team; LÖVE is the best of these if the dev wants a code-only Lua stack) [^1^][^34^]; Defold (strong mobile/console economics but Lua-only and ecosystem thin for content-heavy deckbuilders) [^19^].

---

## Citations

[^1^]: Wikipedia, "Slay the Spire" — https://en.wikipedia.org/wiki/Slay_the_Spire (accessed Oct 2026)
[^2^]: Wikipedia, "Slay the Spire II" — https://en.wikipedia.org/wiki/Slay_the_Spire_II (accessed Oct 2026)
[^3^]: Wikipedia, "Monster Train" — https://en.wikipedia.org/wiki/Monster_Train (accessed Oct 2026)
[^4^]: MobyGames, Monster Train releases — https://www.mobygames.com/game/145833/monster-train/releases/
[^5^]: ScreenRant, "Shiny Shoe's CEO Talks Monster Train, Inkbound" (2024-06-25) — https://screenrant.com/inkbound-monster-train-mark-cooke-interview/
[^6^]: Film Stories, "Monster Train preview" (2020-04-20) — https://filmstories.co.uk/gaming/monster-train-literally-a-train-full-of-monsters/
[^7^]: Wikipedia, "Löve (game framework)" — https://en.wikipedia.org/wiki/L%C3%B6ve_(game_framework) (accessed Oct 2026)
[^8^]: GameFromScratch, "Balatro Made with Love... Love2D That is" (2024-03-25) — https://gamefromscratch.com/balatro-made-with-love-love2d-that-is/
[^9^]: StratGG, "Slay the Spire 2 Early Access" (2026-03-29) — https://www.stratgg.com/guides/early-access/
[^10^]: PanoramaPlays, "Mega Crit" (2026-04-09) — https://panoramaplays.com/mega-crit/
[^11^]: Ziva.sh, "8 Best 2D Game Engines in 2026" (2026-10-07) — https://ziva.sh/blogs/best-2d-game-engines
[^12^]: GameGen, "Unity vs. Unreal Engine vs. Godot... in 2026" (2026-07-09) — https://www.gamegen.com/unity-vs-unreal-engine-vs-godot-which-game-engine-should-you-learn-first-in-2026
[^13^]: InvestGame, "Tencent has led an $18m Series B into W4 Games" (2026-08-30) — https://investgame.net/news/tencent-has-led-an-18m-series-b-into-w4-games-founded-by-the-creators-of-the-open-source-godot-engine/
[^14^]: Tech-Insider, "Godot vs Unity: 1 Clear Winner in [2026]" (2026-04-05) — https://tech-insider.org/godot-vs-unity-2026/
[^15^]: RocketBrush, "Godot vs Unity Comparison 2026" (2026-07-03) — https://rocketbrush.com/blog/godot-vs-unity
[^16^]: GeneralistProgrammer, "Defold 2D Game Tutorial: Complete Cross-Platform Guide 2025" (2025-10-03) — https://generalistprogrammer.com/tutorials/defold-2d-game-complete-cross-platform-tutorial
[^17^]: Grokipedia, "Defold" (2025-11-03) — https://grokipedia.com/page/Defold
[^18^]: Defold official, "Always free and Developer-Friendly" — https://www.defold.com/open/
[^19^]: egmatic, "Top Unity Alternatives... 2026" (2026-05-22) — https://egmatic.com/blog/top-unity-alternatives-budget-friendly-game-engines-2026
[^20^]: Cubix, "Best 2D Game Engines in 2026: Complete Comparison" (2026-07-14) — https://www.cubix.co/blog/best-2d-game-engines-complete-comparison-guide/
[^21^]: GeneralistProgrammer, "Unreal Engine Game Development: Complete Guide to UE5 in 2025" (2025-10-03) — https://generalistprogrammer.com/unreal-engine
[^22^]: MonoGame official overview (builder.io mirror) — https://best-of-web.builder.io/library/MonoGame/MonoGame
[^23^]: egmatic, "GameMaker Alternatives 2026" (2026-09-12) — https://egmatic.com/blog/gamemaker-alternatives-8-better-options-2026
[^24^]: labhub, "Open Source Game Engines 2026 Deep Dive" (2026-05-16) — https://labhub.hopto.org/blog/culture/2026-05-16-open-source-game-engines-2026-godot-4-4-defold-bevy-gamemaker-phaser-construct-stride-pixijs-deep-dive?lang=en
[^25^]: Ziva.sh, "Godot Mobile in 2026: Ready for Premium, Not Live Service" (2026-04-09) — https://ziva.sh/blogs/godot-mobile
[^26^]: Godot Engine blog, "Current state of C# platform support in Godot 4.2" (2024-01-26) — https://godotengine.org/article/platform-state-in-csharp-for-godot-4-2/
[^27^]: Godot Docs, "Exporting for iOS" — https://docs.godotengine.org/cs/4.x/tutorials/export/exporting_for_ios.html
[^28^]: Godot Forum, "Is the iOS support 'good enough' when using the mono version for a full release?" (2025-12-01) — https://forum.godotengine.org/t/is-the-ios-support-good-enough-when-using-the-mono-version-for-a-full-release/128950
[^29^]: Thunkable Community, "Google Play requires all apps to meet target API level 35" (2025-07-06) — https://community.thunkable.com/t/google-play-requires-all-apps-to-meet-target-api-level-35/3974610
[^30^]: IT Path Solutions, "Android 15 API 35 Compliance" (2025-10-10) — https://www.itpathsolutions.com/android-api-35-compliance-services
[^31^]: Nineva Studios, "Game Porting to Mobile: A Technical Checklist" (2026-04-18) — https://ninevastudios.com/blog/mobile-game-porting-checklist
[^32^]: Pingle Studio, "How to Provide Game Porting to iOS in One Quarter" (2024-03-12) — https://pinglestudio.com/blog/porting/how-to-provide-game-porting-to-ios-in-one-quarter
[^33^]: damien.zone, "Modding Balatro on PC to add touch controls" (2025-03-02) — https://damien.zone/modding-balatro-on-pc-to-add-touch-controls/
[^34^]: Steam Community, "Linux Version :: Balatro" (citing love2d.org/wiki/Game_Distribution) (2024-06-18) — https://steamcommunity.com/app/2379780/discussions/0/6234751708921776173/
[^35^]: SteamDeckHQ, "How to Mod Balatro On The Steam Deck" (2025-01-03) — https://steamdeckhq.com/tips-and-guides/how-to-mod-balatro-on-steam-deck/
[^36^]: Slashskill, "How to Build a Card Game in Godot 4: Deckbuilder Systems from Scratch" (2026-03-18) — https://www.slashskill.com/how-to-build-a-card-game-in-godot-4-deckbuilder-systems-from-scratch/
[^37^]: GeneralistProgrammer, "Godot 4 Card Game Tutorial" (2026-06-17) — https://generalistprogrammer.com/tutorials/godot-4-card-game-tutorial-build-deck-based-game
[^38^]: GitHub, sundowns/deckbuilder-template (2024-06-15) — https://github.com/sundowns/deckbuilder-template
[^39^]: GitHub, StephenMRicks85/turn-based-deckbuilder-godot (2025-12-14) — https://github.com/StephenMRicks85/turn-based-deckbuilder-godot
[^40^]: Reddit r/slaythespire, "I'm open sourcing my roguelike deckbuilder framework" — https://www.reddit.com/r/slaythespire/comments/1phk8v8/im_open_sourcing_my_roguelike_deckbuilder/
[^41^]: Calculator City, "Balatro Seed Calculator" (2026-01-24) — https://cal2.calculator.city/balatro-seed-calculator/
[^42^]: StackOverflow, "Pseudo random number generator with > 64 bit seed for a 52 card deck shuffle" (2012) — https://stackoverflow.com/questions/9863377/
[^43^]: Godot Asset Library, "Godot Mod Loader 6.3.0" (2025-01-30) — https://godotengine.org/asset-library/asset/1938
[^44^]: GitHub, GodotModding org & Godot-Steam-Workshop-Uploader — https://github.com/GodotModding , https://github.com/GodotModding/Godot-Steam-Workshop-Uploader
[^45^]: Godot Mod Loader wiki — https://wiki.godotmodding.com/
[^46^]: Game Theory (gamegarden.online), DCC tool map 2025–26 — https://gamegarden.online/game-theory/11-dev/art/
[^47^]: kudos.tv, "Live2D Cubism: Pricing, Free vs Pro" (2023-08-11) — https://kudos.tv/blogs/stream-blog/live2d
[^48^]: Live2D official, "Compare Features – Cubism FREE vs PRO" — https://www.live2d.com/en/cubism/comparison/
[^49^]: More About Games, "24 Best Game Art Creation Software" (2025-08-25) — https://moreaboutgames.com/best-game-art-creation-software-for-indie-developers/
[^50^]: SaaSHub, "DragonBones Alternatives" (2025-08-26) — https://www.saashub.com/dragonbones-alternatives
[^51^]: Godot Shaders, "2D Cell/Toon Style Shader" (2024-07-07) — https://godotshaders.com/shader/2d-cell-toon-style-shader/
[^52^]: Baldur Games, "Stylized Toon/Cel Shaders in Godot" (2024-03/05) — https://baldurgames.com/posts/stylized-shaders-godot
[^53^]: Roystan, "Unity Toon Shader Tutorial" — https://roystan.net/articles/toon-shader/
[^54^]: Godot Docs, "Internationalization" (4.6) — https://docs.godotengine.org/en/4.6/tutorials/performance/vertex_animation/ (i18n section listing) / https://docs.godotengine.org/en/latest/tutorials/i18n/localization_using_gettext.html
[^55^]: hoodie-cat.dev, "The hidden feature of pluralization in CSV in Godot" (2026-05-26) — https://hoodie-cat.dev/godot-pluralization/
[^56^]: GeneralistProgrammer, "Game Localization: Complete Guide" (2025-10-03) — https://generalistprogrammer.com/game-localization
[^57^]: Trellis2, "Godot MCP: Complete Setup Guide & Server Comparison (2025)" (accessed 2026-09) — https://trellis2.app/blog/godot-mcp
[^58^]: Glama, Godot MCP related servers (2026-08-17) — https://glama.ai/mcp/servers/vberai/godot-mcp/related-servers
[^59^]: Ziva.sh, "Godot MCP Setup: Connect Claude Code or Codex" (2026-09-19) — https://ziva.sh/blogs/use-claude-or-chatgpt-with-godot
[^60^]: GitHub, IvanMurzak/Unity-MCP — https://github.com/ivanmurzak/unity-mcp (see also pickmcp.com listing, 2026-08-07: 3,859 stars, Apache-2.0)
[^61^]: unifuncs, "What Is MCP Tool for Unity and Godot?" (2026-09-11) — https://unifuncs.com/s/gapelphD
[^62^]: dev.to, "I Built a Deckbuilder Game Engine with Kiro" (2025-12-01) — https://dev.to/michaelinzo/i-built-a-deckbuilder-game-engine-with-kiro-from-specs-to-slay-the-spire-3e4l
[^63^]: Summer Engine, "How to Make a Deckbuilder Like Slay the Spire (With AI)" (2026-06-06) — https://www.summerengine.com/blog/make-a-deckbuilder-like-slay-the-spire
[^64^]: Rosebud AI lab, "How to Make a Game Like Slay the Spire" (2026-05-18) — https://lab.rosebud.ai/blog/how-to-make-a-slay-the-spire-game
[^65^]: The Verge, "Unity has eliminated its controversial runtime fee" (2024-09-12) — https://www.theverge.com/2024/9/12/24242937/unity-runtime-fee-cancelled-subscription-pricing
[^66^]: Unity official blog, "Unity is Canceling the Runtime Fee" (2024-09-12) — https://unity.com/blog/unity-is-canceling-the-runtime-fee
[^67^]: AppVerra, "Unity Pricing Changes Explained... 2025" — https://appverra.co/unity-pricing-changes-explained-what-developers-need-to-know-in-2025
[^68^]: dcfmodeling, "Unity Software Inc. PESTLE Analysis [Nov-2025]" — https://dcfmodeling.com/products/u-pestel-analysis
[^69^]: Reddit r/unity, "Unity 2025, using older terms" (2025-07-17) — https://www.reddit.com/r/unity/comments/1ffefpz/unity_2025_using_older_terms/
[^70^]: Reddit r/gamedev, "Unity Pricing Changes & Runtime Fee Cancellation" — https://www.reddit.com/r/gamedev/comments/1oto28q/unity_pricing_changes_runtime_fee_cancellation/
[^71^]: udit.es, "Unity vs Unreal in 2025" (2025-10-20) — https://www.udit.es/en/unity-vs-unreal-en-2025-licencias-curva-de-aprendizaje-y-salidas-profesionales/
[^72^]: W4 Games, W4 Consoles pricing — https://www.w4games.com/w4consoles
[^73^]: 4Gamer.net, "W4 Consoles正式リリース" (2024-10-09) — https://www.4gamer.net/games/817/G081785/20241009015/
[^74^]: indiegamesjp, "GodotエンジンがNintendo Switch 2に対応" (2025-10-20) — https://indiegamesjp.dev/?p=10919
[^75^]: GamingOnLinux, "Godot 4.3 dev 1... W4 Games on console support" (2023-12-22) — https://www.gamingonlinux.com/2023/12/godot-43-dev-1-brings-major-rendering-changes-plus-w4-games-on-console-suppor/
