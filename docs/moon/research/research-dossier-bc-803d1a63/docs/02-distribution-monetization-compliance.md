# 02 — Distribution, Monetization and Compliance

Snapshot: 10 October 2026. Policies in this space changed repeatedly in 2025–26; re-verify each one at every gate in `07`.

## 1. The constraint that shapes everything: the SFW core vs. the adult layer

The product is really two SKUs sharing one codebase:

1. **Core game (SFW, "Mature 17+"-grade at most):** stylised violence, suggestive but non-explicit character art. This is the thing that can be on Steam with full visibility, Epic, GOG, Switch/PlayStation/Xbox, iOS/Android, Apple Arcade/Netflix, and in front of streamers and press.
2. **Adult cosmetic layer (18+/AO):** alternate card art, character skins, gallery/CG unlocks, voice lines. Purely cosmetic by design so that no gameplay is gated behind it and it can be removed/relocated without breaking the game.

Design constraints that follow directly from 2025–26 enforcement actions:

- **Characters must be unambiguously adult** in design, in-fiction (stated ages ≥ 18/20+, adult occupations), and in marketing. A Japanese developer had Steam payouts for an *all-ages* version of an anime deckbuilder blocked by their own bank in 2025 because "the characters appear to be minors". This is the single largest avoidable risk for an anime-styled adult product. Avoid moe/loli proportions entirely; design toward adult body types and faces.
- **No themes on the processors' prohibited lists** (non-consent framing, incest, bestiality, anything implying minors). itch.io published the card networks' prohibited-theme list in July 2025; Steam's rule 15 is deliberately vaguer but enforcement has targeted the same themes.
- **Cosmetic-only** also makes the Steam AO-DLC path viable: since autumn 2025 Valve has required post-launch NSFW content for AO games to ship as *separately reviewed DLC*, not as patches/updates.
- **Separable at the data level** (a content pack / PCK / asset bundle with its own manifest), so builds for each channel are produced by configuration, not by branching the project.

## 2. Storefront and channel map

### 2.1 PC storefronts

| Channel | SFW core | Adult layer | Economics | Notes (as of Oct 2026) |
| --- | --- | --- | --- | --- |
| **Steam** | Yes — primary | Conditionally. Adult content must be labelled and age-gated; rule 15 (Jul 2025) bans "content that may violate the rules of payment processors… in particular certain kinds of adult only content". Post-launch NSFW additions for AO apps must be DLC submitted for review. Off-site uncensor patches cannot be linked or promoted anywhere on Steam (store, community hub, in-game). | 30% (25% above $10M, 20% above $50M lifetime). $100/app fee, recouped after $1K gross. | The only channel that can deliver the Target band on its own. AO flag on the base app removes it from default discovery; AO *DLC* on an M-rated base app is the common compromise. Simplified Chinese share >50% of users. |
| **GOG** | Yes | Yes — GOG explicitly sells 18+ titles, ran the "FreedomToBuy.games" campaign (Aug 2025) against processor censorship, and sold *Horses* when Steam and Epic would not. Curated; acceptance not guaranteed. | 30% | Smaller audience (single-digit % of Steam for most indies) but currently the most adult-tolerant major PC store and DRM-free. Natural home for the "18+ Edition". |
| **Epic Games Store** | Yes | No — AO products are prohibited; storefront imagery capped at Teen. | 12% | Worth listing the SFW build; a small, mostly free-game-driven audience for indies. |
| **itch.io** | Yes | Paid adult content remains **deindexed** (not in search/browse) as of Aug 2026; free adult content indexed only with "No Payments". Stripe cannot process adult; PayPal sometimes can. | 0–100% (dev sets share; default 10%) | Useful as a demo/prototype host and for community builds; not a revenue channel for the adult layer right now. |
| **DLsite** (Japan) | Yes (all-ages category) | Yes — core business. Accepts non-Japanese creators. | Creator keeps ~60% at ¥1,000, rising to 77.6–80% at ¥4,400+. SWIFT payouts, Japanese withholding tax. | Visa/Mastercard/Amex suspended since Apr 2024 (JCB, points, bank transfers etc. remain) — hurts Western buyers, not Japanese ones. The template: *Hustle Battle: Card Gamers* shipped R18 on DLsite/Fanza first, then an all-ages Steam version via Kagura Games. |
| **Fanza (DMM) Games** | — | Yes | Similar to DLsite | Requires Japanese business presence or a publisher; realistic only via a JP publisher. |
| **Nutaku** | Yes (new "Steam SFW Initiative", 2026) | Yes — browser/download/mobile adult platform, 50M+ accounts (2020). | Negotiated; behaves like a publisher (funding, UA, live-ops). | Catalogue is F2P-heavy; a premium single-player deckbuilder fits their download store but they want a working build + Steam page first. |
| **Direct sales (own site)** | Yes | Yes — requires an adult-capable processor (CCBill, Segpay, Epoch, Verotel), merchant review, chargeback reserves, and *your* age-assurance compliance (UK OSA Part 5, EU DSA guidelines, US state laws). | ~85–90% after processor fees | Highest margin, highest compliance burden. Appropriate for the 18+ Edition once a community exists; not for launch. |
| **Humble / Fanatical / key resellers** | Yes | Mostly no | Varies | Steam-key based; useful for bundles post-launch. |

### 2.2 Mobile

| Channel | Adult layer | Notes |
| --- | --- | --- |
| **App Store / Google Play** | **No.** Both ban sexually explicit content outright (App Store guideline 1.1.4; Play's "sexually gratifying" clause). | Premium $7.99–$9.99, no IAP, is the proven genre model. 15% commission under the small-business tiers (<$1M/yr). Design for touch from day one. |
| **Apple Arcade / Netflix Games / Play Pass** | No | Licensing deals (minimum guarantee + sometimes per-engagement); reachable after PC traction. |
| **EU alternative iOS marketplaces (AltStore PAL etc.)** | Possible in principle: notarised apps distributed in EU/Japan/Brazil; content review is narrower (security/fraud). Marketplace acceptance not guaranteed; Apple's Core Technology Commission applies. Oct 2026 DPLA update changed EU business terms again. | Niche; Nutaku already uses AltStore for sideloaded NSFW games. Treat as an experiment, not a plan. |
| **Android APK sideload (own site / Nutaku)** | Yes | Google's verified-developer requirement for sideloaded apps started 30 Sep 2026 in Brazil/Indonesia/Singapore/Thailand and rolls out worldwide after; you will need a verified developer identity. |
| **Mobile web (PWA/HTML5)** | Yes (browser) | Godot C# cannot export to web; GDScript or a separate web runtime would be required. Only relevant if the adult layer's mobile presence becomes a priority. |

### 2.3 Consoles

Switch/Switch 2, PlayStation and Xbox: SFW build only (platform holders do not license AO). Reach via W4 Games (Godot console ports; Switch, PS5, Xbox Series; C# in beta on Switch/Xbox; Godot 4.4–4.6 compatible) or a porting partner on revenue share. Only pursue after Steam launch data justifies it; Switch is the one most likely to pay back for this genre.

## 3. Funding and recurring revenue channels

| Channel | Adult-friendly? (Oct 2026) | Fit |
| --- | --- | --- |
| **Patreon** | Restrictive on fictional adult themes; has purged adult creators before (2018) under PayPal/Stripe pressure. | Fine for SFW dev-log support; do not route the adult layer through it. |
| **SubscribeStar / SubscribeStar Adult** | Tightened prohibited-content list in Mar 2026, then said it would revert the "overly ambiguous" changes. Volatile. | The adult-game community's default; usable with a backup plan. |
| **Kickstarter** | Announced stricter adult rules in May 2026 and reversed them within a week ("we botched it"); Stripe can still suspend campaigns mid-flight. | Use for the SFW core only; keep adult rewards off-platform. |
| **Steam Early Access** | Standard | The genre's proven funding path (Slay the Spire 1 and 2, Monster Train 2, Mewgenics all used EA/long demos). Krumit's Tale went from 1,400 wishlists at EA start to 18K at 1.0. |
| **Publishers** | Mango Party / Kagura Games / Shiravune (anime+adult specialists); Playstack/Hooded Horse/Big Fan-class for SFW genre titles; Nutaku (adult, publisher-like) | A specialist publisher solves DLsite/Fanza access, JP/CN localisation, and adult-channel compliance in exchange for 30–50% of net. Worth a conversation once a vertical slice exists. |
| **Grants / regional funds** | Depends on region; adult content frequently disqualifies | SFW core only. |

## 4. Compliance: what you actually have to do

### 4.1 Payment processor exposure

- Selling through storefronts shifts processor risk to the storefront, but **the storefront will shift it back onto you by delisting**. Keep the adult layer separable so a delisting removes a DLC, not the game.
- If you sell direct, you are a "high-risk merchant": adult processors charge 5–15%, hold rolling reserves, require 2257-style record keeping for *real* performers (not relevant for drawn art, but KYC on you is), and will audit content against the same prohibited lists.
- Watch the US FTC's 2026 "debanking" inquiry; it may loosen things, but nothing has been reversed yet.

### 4.2 Age assurance

- **Via Steam/GOG/DLsite:** the store's account-level age gate is accepted practice today. Steam's AO settings hide content from users who have not opted in.
- **Direct sales to the UK:** since 17 Jan 2025 a service publishing its own pornographic content (OSA Part 5) must use *highly effective age assurance* (photo-ID match, facial estimation, open banking, MNO checks; self-declaration is not enough). Vendors: Yoti, VerifyMy, k-ID, AgeChecked; cost is roughly $0.10–$0.50 per verification.
- **EU:** DSA Article 28 + the Commission's July 2025 minors-protection guidelines + Recommendation (EU) 2026/1035 push toward privacy-preserving "over-18" proofs via the EU Digital Identity Wallet (end-2026). Expect member-state laws (France already enforces for porn sites) to extend to any site selling explicit content.
- **US:** roughly half the states have age-verification laws for adult content; the Texas app-store law requires ID or card-based verification at the store level.
- **Australia:** Age-Restricted Material Codes apply from March 2026 to a broad set of services.
- Practical answer: do not operate your own adult storefront until the project can afford a verification vendor and a privacy policy/data-retention design. Use GOG/DLsite/Steam in the meantime.

### 4.3 Ratings

- IARC questionnaire (free, via each store) yields PEGI/ESRB/USK/CERO-equivalents; consoles require it. Answer honestly: *Horses* received an AO from IARC despite the developer expecting M, and lost Epic as a result.
- Keep the SFW build's content such that it rates M/PEGI 16–18, never AO.

### 4.4 Steam's generative-AI disclosure (clarified January 2026)

- You must disclose AI-generated content that **ships and is consumed by players** (art, audio, text, localisation, store assets). You do **not** disclose "efficiency tools" — coding assistants, agents operating your editor, MCP automation, AI used for *studies and reference* that never ships.
- **Pre-generated** content is reviewed like any other content. **Live-generated** content requires describing guardrails, and the content survey FAQ indicates AO sexual content games may not use live generation. Rule out runtime generative content for the adult layer entirely.
- Write the disclosure the way a sceptical player wants to read it: name the category, scope and the human step ("background textures were generated from the artist's own paintings with a personal model and hand-finished"). A vague "AI was used" reads as evasive and is treated as such (Vapor World, 2026).
- Market reality: an AI flag is a measurable sales headwind for games with an audience (estimated 40–60% for known studios); for unknowns the flag matters less than the visible quality of the art. Either way, the art the player stares at for 40 hours should be yours. See `05` for how to keep it that way while still using the tools.

## 5. Three release architectures (pick one at Gate 2 in `07`)

### Option A — "Steam-native": M-rated base game + AO cosmetic DLC on Steam

- Base app: SFW, full Steam visibility. DLC: "18+ Cosmetic Pack", flagged Adult Only, age-gated, submitted for review, priced $4.99–$9.99.
- Pros: one storefront, one build pipeline, Steam handles payments and age gate, DLC attach rates in the genre are high (Alinea measured Balatro/CloverPit-class pack attach >20%, and >8% even for weaker cases).
- Cons: the DLC is exposed to rule-15 enforcement; AO content survey answers are hard to change after approval; a future processor action could remove the DLC and its revenue overnight.
- Best when: the adult layer is "ecchi-to-nude cosmetic" rather than explicit; you want the lowest operational complexity.

### Option B — "Split edition": SFW on Steam/mobile/console; "18+ Edition" off-Steam

- Steam/mobile/console sell the SFW game. GOG and DLsite (and later direct) sell an 18+ Edition (full game + adult layer) at the same or slightly higher price; owners of the Steam version can buy the 18+ Edition at a discount via a GOG/DLsite key or your site (never advertised on Steam).
- Pros: zero AO content touches Steam, so the main revenue line is insulated; GOG and DLsite are the two stores most committed to adult content; DLsite gives you a Japanese audience that Steam under-serves.
- Cons: two storefront relationships, double the patching, cross-store ownership friction, smaller adult audience than Steam's own; you cannot mention the 18+ Edition anywhere on Steam.
- Best when: the adult layer is explicit, or when Option A's DLC gets rejected.

### Option C — "SFW-first, adult-later": ship SFW everywhere, add the adult layer post-launch via Option A or B based on data

- Pros: fastest path to a launchable product; adult layer decisions are made with real sales data and the then-current rules; keeps press/streamer coverage uncomplicated at launch.
- Cons: forfeits the adult community as a launch-day audience (a meaningful share of the Target band in `01`); the "adult later" promise can itself attract moderation attention if made on Steam.
- Best when: the team is 1 person and marketing bandwidth is the bottleneck.

Recommended default: build toward **Option A** with the data separation that makes **Option B** a configuration change, and keep **Option C** as the fallback if the Steam content review goes badly. Announce the adult layer on your own channels (site, X/Bluesky, Discord, F95-type communities), never on Steam.

## 6. Pricing and monetisation model

| Item | Recommendation | Rationale |
| --- | --- | --- |
| PC base price | $14.99 (regional pricing via Steam's suggestions; CN price ≈ ¥58–68) | Genre median list is $9.99 but the successful comparables cluster at $14.99–$24.99; >$25 is now a hard sell for new IP. |
| Early Access | Launch EA at $12.99–14.99, 1.0 at $14.99–17.99; never discount in the first 30 days; 10–15% launch discount is standard | EA is how this genre builds its wishlist runway. |
| Adult cosmetic DLC / 18+ Edition delta | $4.99–$9.99 | Mid-tier adult titles sit at $9.99–$14.99 total; a cosmetic pack above $9.99 reads as exploitative. |
| SFW cosmetic DLC / supporter pack | $2.99–$4.99 | High-attach, low-effort once the art pipeline exists; also the route to console/mobile DLC. |
| Mobile | $7.99–$9.99 premium, no IAP, no ads | Balatro/Slay the Spire model; attach a cosmetic IAP only if the PC DLC proved out. |
| Soundtrack DLC | $4.99 | Standard, near-zero cost. |
| Discount cadence | Seasonal Steam sales from month 3; 20% → 33% → 50% over 18 months | Standard for premium indies. |

Revenue model sketch for the Target band: 20K units PC year-1 at an average realised $11 → ~$220K gross; 20% adult-layer attach at $7 → ~$28K; SFW cosmetics/OST ~$10K; mobile year-1 (if shipped) 10–30K units at ~$7 realised → $70–210K. Net to the studio after store cuts, refunds and VAT is roughly 55–60% of gross.

## 7. Localisation priorities

1. Simplified Chinese (text + store page + a Bilibili/Heybox presence) — non-negotiable for this genre.
2. Japanese — required for DLsite and for the anime-audience credibility; also the adult-game market's largest paying base.
3. Korean, Traditional Chinese, German, French, Brazilian Portuguese, Russian, Spanish (LatAm) — the standard second tier.
4. Use professional human localisation for CN/JP at minimum (card text is dense and pun-prone); machine-assisted drafts for the rest are acceptable if disclosed and human-reviewed. Build string tables and card-text templating for localisation from day one (see `03`).
