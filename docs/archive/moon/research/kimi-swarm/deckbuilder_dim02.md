# Dimension 02 — PC Distribution Platforms & Adult Content Policy (2025–2026)

**Research date:** October 2026
**Target project:** Anime-style roguelike deckbuilder, desktop-first, dual SFW + NSFW cosmetic content, 1–3 person team
**Scope:** Steam, itch.io, adult-specialist storefronts (Nutaku, DLsite, JAST USA, MangaGamer, FAKKU, Denpasoft), GOG/Epic/Humble, payment-processor risk landscape, dual-build (SFW + external adult patch/DLC) strategy.
**Method note:** 20+ independent English web searches (July 2025 – October 2026 sources). Direct Nutaku queries were repeatedly suppressed by search filtering (0 results); Nutaku findings rely on indirect/industry sources and are marked accordingly.

---

## EVIDENCE

### 1. Steam — Adult Content Rules (2025–2026 state)

**E1. Claim:** In mid-July 2025 Valve added "Rule 15" to the Steamworks "What you shouldn't publish on Steam" list, prohibiting content that violates payment-processor standards, explicitly targeting "certain kinds of adult only content."
- **Source:** Dexerto — "Steam quietly begins removing adult games over new rule"
- **URL:** https://www.dexerto.com/gaming/steam-quietly-begins-removing-adult-games-over-new-rule-3227358/
- **Date:** 2025-07-17
- **Excerpt (verbatim):** "The updated Steamworks documentation now states that developers may not publish: 'Content that may violate the rules and standards set forth by Steam's payment processors and related card networks and banks, or internet network providers. In particular, certain kinds of adult-only content.' … After the change, Polygon reported that at least 22 titles were removed from the storefront."
- **Context:** Change was spotted by SteamDB, not announced by Valve. Removed titles skewed toward incest/coercion-themed sex simulators; enforcement criteria remain unpublished.
- **Confidence:** High (multiple corroborating outlets: Automaton via ResetEra, GameRant, Delisted Games — "over 150 games & DLC delisted")[^1^][^2^][^3^]

**E2. Claim:** Since ~September 2025, Steam does not allow new NSFW content to be added post-launch to an already-reviewed app; new explicit material must ship as separately reviewed DLC. Bug fixes to existing approved content remain allowed.
- **Source:** AUTOMATON WEST — "Games on Steam can no longer be updated with NSFW content post-launch, but 'Valve isn't the problem,' developer says"
- **URL:** https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/
- **Date:** 2025-09-19
- **Excerpt (verbatim):** "Valve doesn't allow NSFW content to be posted after release for a project that has already passed their review and been released in the store… violating it will result in the game being removed from Steam" (Crimson Delight Games, *Tales of Legendary Lust: Aphrodisia*). "Crimson Delight Games confirmed with Steam that regular updates to adult games, such as bug fixes and patches to existing content, are still allowed – the new rule seems to specifically apply to adding new mature content."
- **Context:** Critical constraint for a dual-build plan: the adult layer cannot be a free post-launch Steam update; it must be reviewed DLC or external.
- **Confidence:** High (developer's own account, corroborated by ixbt.games and The Kon Network analysis)[^4^][^5^]

**E3. Claim:** Steam began rejecting Adult Only games from Early Access entirely in September 2025.
- **Source:** SpicyGaming.net — "Steam's Secret Goldmine: How Adult Games Became a $250 Million Sector in 2025"
- **URL:** https://www.spicygaming.net/adult-industry-news/steams-secret-goldmine-how-adult-games-became-a-250-million-sector-in-2025/
- **Date:** 2026-08-24 (industry blog)
- **Excerpt (verbatim):** "developers like Dammitbird (developer of Heavy Hearts) reported that Steam began rejecting Adult Only games from the Early Access program entirely… Valve's rejection messages stated they were 'unable to support the Early Access model of development for a game with mature themes.'"
- **Context:** Also claims the Steam adult-games sector ≈ $250M in 2025. Also: "PC Gamer confirmed that Valve has been delisting titles because the 'loss of payment methods would prevent customers from being able to purchase other titles' on the store."
- **Confidence:** Medium-High (EA ban corroborated by GameSpot reporting per article; revenue estimate is single-source)

**E4. Claim:** Steam's Mature Content Survey requires disclosure of ALL adult content uploaded in builds — even if inaccessible in the product — and Adult Only Sexual Content receives additional review; the survey can't be freely edited after approval.
- **Source:** Steamworks Documentation — Content Survey
- **URL:** https://partner.steamgames.com/doc/gettingstarted/contentsurvey
- **Date:** undated (accessed 2026)
- **Excerpt (verbatim):** "You must disclose all the adult content you've uploaded in your builds, even if it's not accessible or presented in your product."
- **Context:** Per The Kon Network: "games containing Adult Only Sexual Content receive additional review. Once a build and store page have been approved, the survey cannot simply be edited; developers whose later changes affect it are instructed to contact Steam Support." Implication: do NOT ship a Steam build containing dormant NSFW assets to be unlocked by an external patch — the survey obliges disclosure, and undeclared content risks removal.
- **Confidence:** High (official documentation)[^5^][^6^]

### 2. Steam — Revenue Share & AI Disclosure

**E5. Claim:** Steam revenue share is tiered 70/30 up to $10M lifetime per game, 75/25 from $10M–$50M, 80/20 above $50M; tiers are per-game, not per-account, and apply only to incremental revenue above each threshold (unchanged since November 2018). $100 per-title publishing fee (Steam Direct).
- **Source:** Promise Legal blog — "Steam, Epic & Itch.io: What Your Distribution Contract Actually Says"; Immutable guide
- **URL:** https://blog.promise.legal/indie-game-studio-distribution-contracts-steam-epic/ ; https://www.immutable.com/guides/how-much-does-steam-take
- **Date:** 2026-06-03 / 2026-07-07
- **Excerpt (verbatim):** "70/30 split (developer/Valve) on the first $10M in lifetime net revenue per game; 75/25 on revenue from $10M to $50M; 80/20 on revenue above $50M… The tiers are calculated per game, not per developer account."
- **Context:** For a small indie deckbuilder, effectively a flat 30%. Steam ≈ 75% of PC distribution market (per Wolfire v. Valve litigation citation).
- **Confidence:** High[^7^][^8^]

**E6. Claim:** Steam requires generative-AI disclosure (since Jan 2024; rewritten Jan 17, 2026). Two categories: pre-generated content shipped in game/store/marketing, and live-generated runtime content (requires documented guardrails). Dev tools (e.g., GitHub Copilot) exempt. Live AI-generated Adult Only Sexual Content is an absolute prohibition.
- **Source:** Video Games Chronicle; Legal Moves Law Firm — "Steam AI Policy"
- **URL:** https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use/ ; https://legalmoveslawfirm.com/steam-ai-policy/
- **Date:** 2026-01-17 / 2026-03-05
- **Excerpt (verbatim):** "'AI-powered tools' such as code helpers do not require a disclosure… the focus is AI content 'consumed by players.'" And: "Live AI-generated Adult Only Sexual Content is an absolute prohibition with no exception."
- **Context:** If the deckbuilder's anime art (SFW or NSFW) uses AI generation, it must be disclosed publicly on the store page; ~1 in 5 new 2025 releases carries such disclosure, so stigma is lower but some users filter AI-tagged games.
- **Confidence:** High[^9^][^10^]

### 3. Steam — Regional Censorship

**E7. Claim:** Adult games are geolocked/blocked wholesale in Germany (Valve vs. German youth-protection regulators dispute; ~900 games blocked in one week per Reddit tracking) and in China; Japan is open (domestic adult market), Australia allows R18+ after classification but RC (Refused Classification) bans remain possible.
- **Sources:** The Spot Mediafilm (2025-07-18); Steam Community thread "Adult games geolocked in Germany and China" (2024–2026); ResetEra on SteamDB Germany age-rating requirement (Nov 15, 2024); Tech-Insider on Australia's 2026 R18+ credit-card age-verification rule; Glitched/NexusHub on *Silent Hill f* RC ban
- **URLs:** https://the-spot-mediafilm.com/pascal-wagner/payment-processor-demands-steams-new-adult-game-ban-apparently-not-implemented-in-germany-3c271f59f1d455363b1f8c7bd2184605 ; https://steamcommunity.com/discussions/forum/0/4423185135321563852/ ; https://tech-insider.org/steam-australia-age-verification-r18-credit-card-2026/
- **Excerpts (verbatim):** "Adult games are banned wholesale on the German market through Steam because of a dispute between Valve and the German minor protection agencies." / "when I check them on Steam DB the geolock is only Germany and China." / Australia: "R18+ games remain legal to sell… storefronts must now actively confirm the buyer is old enough" (2026 credit-card age verification layer). Australian classification costs AUD 470–2,040; appeals AUD 10,000.
- **Context:** A SFW-version strategy maximizes regional availability; an "Adult Only" flagged app loses Germany + China automatically on Steam.
- **Confidence:** High for Germany/China geolock; High for Australia classification regime[^11^][^12^][^13^][^14^]

### 4. itch.io — NSFW State & Economics

**E8. Claim:** itch.io deindexed all adult/NSFW content on July 24, 2025 under payment-processor pressure (Collective Shout → PayPal/Visa/Mastercard/Stripe); on July 31–Aug 1, 2025 it re-indexed FREE NSFW content only ("No Payments" option), with a forthcoming content-warnings system required for indexing.
- **Source:** PCMag — "Itch.io Begins Reindexing Adult Games, With One Major Catch"; Kotaku; itch.io official update
- **URL:** https://me.pcmag.com/en/games/31511/itchio-begins-reindexing-adult-games-with-one-major-catch ; https://itch.io/updates/update-on-nsfw-content ; https://itch.io/t/5149036/reindexing-adult-nsfw-content
- **Date:** 2025-08-04 / 2025-07-24 / 2025-07-31
- **Excerpt (verbatim):** "We are still in ongoing discussions with payment processors and will be re-introducing paid content slowly to ensure we can confidently support the widest range of creators in the long term" (Leaf Corcoran). Over 20,000 NSFW pages had been deindexed.
- **Context:** itch.io was collateral-damage aggressive — LGBTQ+ and non-explicit games were swept up.
- **Confidence:** High[^15^][^16^][^17^]

**E9. Claim:** Stripe (itch.io's 10-year processor) told itch.io it cannot support "content designed for sexual gratification" due to banking-partner restrictions; Stripe stated it "hopes to be able to support adult content in the future."
- **Source:** Kotaku — "Itch.io Is Returning Free NSFW Games To Its Store" (quoting itch.io/Stripe statements)
- **URL:** https://kotaku.com/itch-nsfw-adult-games-visa-mastercard-collective-shout-2000614199
- **Date:** 2025-08-01
- **Excerpt (verbatim):** "Stripe is currently unable to support sexually explicit content due to restrictions placed on them by their banking partners, despite card networks generally supporting adult content (with the appropriate registrations)."
- **Context:** The bottleneck is acquiring-bank/card-network requirements, not necessarily Stripe's own appetite.
- **Confidence:** High[^16^]

**E10. Claim:** As of mid-2026, paid NSFW re-indexing on itch.io was STILL unresolved — paid adult games remained deindexed or inconsistently indexed.
- **Source:** itch.io forum — "Indexing new paid NSFW games (this shouldn't happen)" (2026-06-16); Reddit r/itchio thread "Why has itch.io not reindexed paid NSFW games yet?"
- **URL:** https://itch.io/t/6491854/indexing-new-paid-nsfw-games-this-shouldnt-happen ; https://www.reddit.com/r/itchio/comments/1tcrtha/
- **Date:** 2026-06-16 / 2026
- **Excerpt (verbatim):** Reddit: "Thing is that alternate payment processor already exists. It's Paypal. If you have a link to a deindexed game, they removed Stripe as a payment…" Forum thread still quotes the July 2025 "re-introducing paid content slowly" language in June 2026.
- **Context:** Direct links to deindexed paid pages still function; discoverability is the casualty. itch.io remains viable as a free-demo/free-patch host and as a direct-link sales channel, but not as a discoverable paid NSFW storefront.
- **Confidence:** Medium-High (forum/reddit evidence, no official reversal announcement found)[^18^][^19^]

**E11. Claim:** itch.io uses "Open Revenue Sharing": creator sets the platform cut 0–100%, default 10%; no publishing fee; payment processing (~2.9% + $0.30 via Stripe/PayPal) is separate; ~30M monthly visits; most games earn <$100 lifetime.
- **Source:** Generalist Programmer — "How to Make Money on Itch.io (2026)"; itch.io docs (Accepting Payments)
- **URL:** https://generalistprogrammer.com/tutorials/how-to-make-money-on-itchio-indie-game-guide ; https://itch.io/docs/creators/payments
- **Date:** 2026-03-06
- **Excerpt (verbatim):** "The default is 10%, but you can set it anywhere from 0% to 100%… On Steam, the same $10 sale nets you around $7.00" (vs ~$8.41 on itch at default share).
- **Confidence:** High[^20^][^21^]

### 5. GOG / Epic / Humble

**E12. Claim:** GOG (~70/30 split, curated, DRM-free) publicly positioned itself pro-adult-content in 2025: launched the FreedomToBuy.games campaign (free NSFW games giveaway) in August 2025 with >1 million claims in 24h, and publicly championed *Horses* when Steam/Epic banned it.
- **Source:** GosuGamers — "GOG's FreedomToBuy campaign sees over a million claim free NSFW games"; GamesIndustry.biz; This Week in Videogames
- **URL:** https://www.gosugamers.net/entertainment/news/76554-... ; https://thisweekinvideogames.com/news/horses-banned-from-epic-games-store-hours-before-release/
- **Date:** 2025-08-05 / 2025-12-02
- **Excerpt (verbatim):** GOG: "Some games vanish. Not because they broke the law but because someone decided they shouldn't exist." / "GOG posted in support for the studio… 'We've always believed that players should be able to choose the experiences that speak to them.'"
- **Context:** GOG is curated (paid review, selective) and historically stricter than Steam on explicit titles (older community reports of rejections), but its 2025 anti-censorship stance + DRM-free model make it a plausible SFW-version and possibly M-rated channel. Split ≈70/30 (estimated).
- **Confidence:** High for campaign/stance; Medium for exact split[^22^][^23^][^24^]

**E13. Claim:** Epic Games Store prohibits AO-rated products and pornography outright (sole exception: AO solely due to blockchain/NFT). Demonstrated December 2025: *Horses* banned ~24h before launch; Epic self-assigned it an AO via IARC despite developer's PEGI 18/ESRB M.
- **Source:** Epic Games Store Content Guidelines (dev.epicgames.com); Game Developer / Game Informer — Horses ban coverage
- **URL:** https://dev.epicgames.com/docs/epic-games-store/requirements-guidelines/content-ratings/content-guidelines ; https://www.gamedeveloper.com/business/horses-banned-from-epic-games-store-just-24-hours-before-launch
- **Date:** 2025-12-02/03
- **Excerpt (verbatim):** "Products with Adults Only (AO) ratings cannot be distributed on the Epic Games Store… 'Inappropriate Content' policy prohibits content which 'contains explicit or frequent depictions of sexual behavior or not appropriately labeled, rated, or age-gated'… Pornography [is prohibited]."
- **Context:** Epic 88/12 split (+100% of first $1M per product per year since June 2025) is irrelevant for adult content — the store is a SFW-only channel. Humble temporarily delisted *Horses* "for further review" then reinstated it — Humble sells Steam/DRM-free keys and follows a case-by-case approach.
- **Confidence:** High[^25^][^26^][^27^]

### 6. Adult-Specialist Storefronts & Publishers

**E14. Claim:** JAST USA, MangaGamer, Denpasoft (Sekai Project's adult imprint), FAKKU Games, Kagura Games, Johren are publisher/storefront hybrids — they license/publish titles on their own stores (uncensored, DRM-free) AND ship censored all-ages versions to Steam with external patch restoration. They are NOT open self-serve marketplaces; access is via licensing/publishing deals.
- **Sources:** Wikipedia (JAST USA); MobyGames (Denpasoft); FAKKU's itch.io page; vnpaths.com Steam-vs-JAST-vs-MangaGamer guide; Anime News Network press releases (Shiravune on JAST/Kagura/MangaGamer; Kagura Genesis on Steam & Johren)
- **URLs:** https://en.wikipedia.org/wiki/JAST_USA ; https://www.mobygames.com/company/38548/denpasoft/ ; https://fakku.itch.io/ ; https://vnpaths.com/steam-vs-jast-vs-mangagamer/
- **Excerpts (verbatim):** "Denpasoft is the name under which Sekai Project, Inc. publishes adult versions of their products… sold on a variety of digital storefronts, including Steam, GOG, JAST, MangaGamer, and also on their own storefront." / FAKKU: "the largest English hentai publisher in the world… find our games on Steam, GOG, Kagura Games, JAST USA, and Denpasoft!" / vnpaths: "JAST also operates Denpasoft, a sister storefront specifically for adult patches and adult content releases, which includes patches that can restore adult content to some Steam versions of titles." *(Note: vnpaths conflates JAST/Denpasoft ownership — Denpasoft is Sekai Project's imprint; treat that specific clause cautiously.)*
- **Context:** Typical VN/eroge pricing $14.99–$39.99. MangaGamer/JAST direct sales are DRM-free with loyalty programs; Steam versions are all-ages edits.
- **Confidence:** High for structure; the JAST-Denpasoft ownership line is a source error — flagged[^28^][^29^][^30^][^31^]

**E15. Claim:** Adult anime games CAN generate real revenue on Steam: Kagura Games' catalog (200+ titles) shows top titles at ~$7.8M net (*Summer Memories*), $3.3M (*Winter Memories*), $2.4M (*Living With Sister*), with a long tail of $190k–$1M titles at $12.99–$24.99 price points.
- **Source:** games-stats.com publisher analytics (Steam marketing tool); Sensor Tower (Kagura Chinese version)
- **URL:** https://games-stats.com/steam/?publisher=kagura-games
- **Date:** accessed 2026 (data through ~2025)
- **Excerpt (verbatim):** "Summer Memories… $19.99… 96,095 [followers]… ~$7.8 million" / "This Company Made $65 MILLION Off Terrible Adult RPG…" (YouTube analysis of Kagura catalog).
- **Context:** These are censored-on-Steam + external-patch titles (mostly RPG Maker hentai JRPGs). Demonstrates the dual-build model's commercial ceiling for small-team anime adult games.
- **Confidence:** Medium-High (third-party estimates, not audited figures)[^32^]

**E16. Claim:** DLsite is Japan's largest doujin download store (500k+ titles, 45k+ circles, 1M+ items claimed on creator page), open self-serve registration (free, identity verification + bank account required), English/overseas creator program exists. Historical fee ≈30% of sale price plus ~10% tax withholding for overseas sellers (2011-era reports; current rates vary by category/exclusivity). CRITICALLY: as of 2026 Visa and Mastercard are suspended on DLsite — buyers use JCB, viviON Points (purchasable by card/PayPal), etc.
- **Sources:** jpgamemedia DLsite overview; DLsite creator registration page; note.com seller guides (2026); doujinbuyer.com DLsite sales guide; Lemma Soft forums (fee data, 2011 — dated)
- **URLs:** https://jpgamemedia.com/all-about-dlsite-japans-largest-doujin-download-store/ ; https://www.dlsite.com/modpub/lp/overseas/creator/index_en_us.html ; https://doujinbuyer.com/dlsite-sale-guide/
- **Date:** 2025-08-04 / undated / 2026-09-30
- **Excerpts (verbatim):** "over 500,000 titles… more than 45,000 registered creator circles." / "Free to register, free to use! There are no registration or yearly fees, featuring over 1,070,000 doujin…" / "Visa and Mastercard are suspended on DLsite — JCB works directly, or buy viviON Points by card or PayPal and pay with those." / Fee (2011, dated): "They take 30% from the game's price, and for DL site, they still cut again 10% of the price you get for tax."
- **Context:** DLsite is the clearest case study of payment-processor risk: it lost Visa/Mastercard entirely (since ~2024) and survives on points/JCB. AI content allowed with labeling (max 3/month per account). For a Western indie, DLsite English is a viable adult-build channel but with payment friction suppressing conversion.
- **Confidence:** High for scale/payment suspension; Medium-Low for exact current fee (dated source)[^33^][^34^][^35^][^36^]

**E17. Claim:** Nutaku operates both its own adult-games portal AND a "Nutaku Publishing" label that ships free-to-play adult titles (with IAP) on Steam — e.g., *Ark Re:Code* (Aug 26, 2025, ~106k units, 82% positive, tags: Sexual Content/Nudity/Hentai/Anime).
- **Source:** Raijin.gg player statistics for Ark Re:Code
- **URL:** https://raijin.gg/app/3587140/Ark_ReCode/player-count
- **Date:** 2026-02-04 (data snapshot)
- **Excerpt (verbatim):** "Publisher: Nutaku Publishing. Release date: Aug 26, 2025… Units Sold 106.28K… User tags: Sexual Content, Free to Play, Nudity, Hentai, Anime… The player base is most active in China."
- **Context:** Direct Nutaku searches were suppressed by the search backend (0 results across 4 query variants), so Nutaku's current revenue-share/submission terms could not be independently verified. Known industry pattern (medium confidence): Nutaku (Montreal, founded 2015) is the largest adult-games portal, historically F2P-gacha/browser focused, takes a publishing cut on its platform titles, and now uses Steam as a top-of-funnel for F2P adult titles. Verify terms directly before relying on them.
- **Confidence:** Medium (single indirect source + industry knowledge; primary-source gap flagged)[^37^]

### 7. Payment-Processor Risk Landscape (late 2025–2026)

**E18. Claim:** Mastercard publicly denied pressuring platforms ("we allow all lawful purchases") but Valve refuted this: Mastercard communicated through processors/acquiring banks citing **Rule 5.12.7 ("Illegal or Brand-damaging Transactions")**, which prohibits transactions "patently offensive and lacking serious artistic value" — a standard broader than illegality.
- **Source:** GamesIndustry.biz — "Valve refutes Mastercard's denial…"
- **URL:** https://www.gamesindustry.biz/valve-refutes-mastercards-denial-it-has-not-pressured-game-platforms-over-nsfw-content
- **Date:** 2025-08-04
- **Excerpt (verbatim):** Valve: "Mastercard communicated with payment processors and their acquiring banks… Payment processors rejected this, and specifically cited Mastercard's Rule 5.12.7 and risk to the Mastercard brand." Rule 5.12.7 bans content "patently offensive and lacks serious artistic value (such as… images of nonconsensual sexual behavior, sexual exploitation of a minor… bestiality), or any other material that the Corporation deems unacceptable to sell in connection with a Mark." Violations can mean audits, fees, termination.
- **Context:** The operative censorship standard is "brand damage," not law. IGDA and UKIE warned of self-censorship chilling effects, especially for LGBTQ+ creators.
- **Confidence:** High[^38^]

**E19. Claim:** The mechanism is deliberately opaque and indirect — platforms receive short-notice ultimatums relayed via acquirers/processors, never from Visa/Mastercard directly; this pattern hit Japanese platforms (DLsite etc.) from 2022 onward, predating the 2025 Steam/itch wave.
- **Source:** AUTOMATON WEST — interview with Japanese politician Zenko Kurishita
- **URL:** https://automaton-media.com/en/news/credit-card-companies-censorship-of-video-games-is-thriving-on-peoples-lack-of-awareness-japanese-politician-says/
- **Date:** 2025-09-11
- **Excerpt (verbatim):** "'Starting next week, you won't be able to use our [payment] services anymore.' And it's not even communicated by Visa or Mastercard directly, it's passed down indirectly through acquirers or payment processors… responsibility for censorship is deliberately spread out so it's difficult to pin down."
- **Confidence:** High[^39^]

**E20. Claim:** Stripe prohibits adult content outright ("pornography and other sexually explicit materials… designed for the purpose of sexual gratification"); PayPal requires pre-approval for "Mature Audience Content" including any digitally delivered adult content; both are known for sudden freezes (funds held up to 180 days). Adult merchants route to high-risk specialists: CCBill, Segpay, Epoch, Verotel, NetBilling, Vendo — with higher fees, rolling reserves, and 2257/age-verification compliance. Crypto (BTC/USDT/XMR) is a common backup rail, and DLsite-style proprietary point systems are a proven workaround.
- **Sources:** Stripe Restricted Businesses page & FAQ; PayPal Acceptable Use Policy; Scrile/PayKings/MyntPay industry guides; Pandablue monetization guide
- **URLs:** https://stripe.com/legal/restricted-businesses ; https://www.paypal.com/us/legalhub/paypal/acceptableuse-full ; https://www.scrile.com/blog/adult-payment-processing-2025 ; https://www.pandablue.com/blog/monetization-models-in-the-adult-content-industry-2024-2025
- **Date:** 2025–2026 (Stripe page updated 2026-09-22)
- **Excerpts (verbatim):** Stripe: "we can't currently work with businesses that sell or offer adult content or services." PayPal AUP §10: "Mature Audience Content: Any adult content delivered digitally including video on demand (VOD) and web-cam activities" requires pre-approval. Scrile: "Mainstream processors like Stripe and PayPal often block or ban adult-related platforms without notice."
- **Context:** A 1–3 person team selling an adult build directly must NOT use vanilla Stripe/PayPal for the NSFW product; use a high-risk processor, a specialist storefront (which absorbs this), or platform points/crypto.
- **Confidence:** High[^40^][^41^][^42^][^43^]

**E21. Claim:** Collective Shout's campaign explicitly targeted "rape, incest, and child sexual abuse" themed games; removals swept beyond that scope (LGBTQ+ and innocuous titles caught); Collective Shout itself said mass deindexing "was not the goal." Legal developments: no definitive 2025–26 statute found resolving this; advocacy groups (IGDA/UKIE) and Japanese politicians pressing for payment diversification; Wolfire v. Valve antitrust case continues to frame Steam's 30%/75% market share.
- **Source:** Wikipedia — "Financial censorship" (timeline); GamesIndustry.biz archive; fun-game.online summary
- **URL:** https://en.wikipedia.org/wiki/Financial_censorship
- **Date:** updated through 2025
- **Excerpt (verbatim):** "Itch.io deindexed all games labeled as adult, saying that they had to take this action to keep their contracts with the payment processors… By August 1, itch.io allowed adult games to be relisted but only if they were offered free of charge."
- **Confidence:** High for events; Medium for "no legal resolution" (absence-of-evidence caveat)[^44^]

### 8. Dual-Build Strategy (SFW Steam + external adult patch/DLC)

**E22. Claim:** The external-patch model is the established industry norm: Steam sells the censored build; the free or paid 18+ patch lives on the developer/publisher's own site (Shiravune, NekoNyan, Denpasoft, JAST, MangaGamer, Kagura, Kawaiinium, Love Lab, Saikey, Eroge Japan…). Patches are sometimes paid, balanced against a cheaper Steam base price. Some publishers also sell patches via DLsite.
- **Source:** Nook Gaming — "How to Find and Install 18+ Visual Novel Patches on Steam (Beginner's Guide)"
- **URL:** https://www.nookgaming.com/how-to-find-and-install-18-visual-novel-patches-on-steam-beginners-guide/
- **Date:** 2026-10-04
- **Excerpt (verbatim):** "Most notable publishers have a website where you can download patches for their titles. Generally, these are free, but sometimes there is a cost. When there is a charge, it's typically balanced by having the Steam version be cheaper than the full uncensored build and having the patch cost make up the difference."
- **Confidence:** High[^45^]

**E23. Claim:** Valve prohibits developers from officially advertising or linking external adult patches on Steam store pages, Community hubs, or guides (policy enforced since Oct 2017, per MangaGamer's public statement); users may discuss patches, and developers use oblique references ("visit our website"). Valve cannot control off-site distribution but can act against in-Steam promotion.
- **Sources:** ResetEra thread (2017) quoting MangaGamer PR director John Pickett; Polygon (2018); TechInBengali FAQ (2025)
- **URLs:** https://www.resetera.com/threads/steam-not-allowing-official-discussions-of-adult-patches-for-18-games.5214/ ; https://www.polygon.com/2018/5/18/17368814/steam-visual-novels-nsfw-takedown-valve/
- **Excerpts (verbatim):** Pickett: "Valve has sent out an e-mail informing us… that they will no longer allow official discussion of any uncensor or adult patches on Steam Pages and the Steam Community." Dharker Studios' practice: "you kinda just have to say 'go visit the developers webpage to find it'." 2025 FAQ: "While Valve cannot directly control external websites, they could potentially take action against games that promote or link to such patches."
- **Context:** Discovery of the patch must happen off-Steam: developer site, social media, Discord, adult-community word of mouth.
- **Confidence:** High[^46^][^47^][^48^]

**E24. Claim:** Post-Sept-2025, a paid adult DLC on Steam itself is the ONLY compliant way to add explicit content to a released Steam app — DLC goes through its own review. Alternatively the full uncensored version sells on adult-tolerant storefronts (publisher stores, DLsite, JAST/MangaGamer/Denpasoft/FAKKU catalogs, itch.io-if-reindexed).
- **Source:** The Kon Network analysis; ixbt.games; AUTOMATON (E2 above)
- **URL:** https://thekonnetwork.com/steam-payment-processor-censorship/
- **Date:** 2025-07-17, updated 2026-07-31
- **Excerpt (verbatim):** "newly added adult material could not be patched into an application that had already passed review and launched. Those additions would instead need to be released as DLC and reviewed separately."
- **Confidence:** High[^5^]

---

## SYNTHESIS

### Platform comparison (as of October 2026)

| Platform | Rev share (platform cut) | Adult policy | Audience/reach | Submission friction | Processor risk | Role for this project |
|---|---|---|---|---|---|---|
| **Steam** | 30% (25% >$10M, 20% >$50M, per game); $100/title fee | SFW & mature OK with survey + age gate; AO allowed but constrained by Rule 15 (processor standards); no post-launch NSFW updates (DLC only); no AO Early Access; no patch links on Steam | Largest (~75% PC market, ~130M+ users); adult sector ≈$250M/yr | Steamworks review; mature content survey; AI disclosure | Medium (Rule 15 vagueness, removal precedent) | **Primary SFW channel** — main revenue engine |
| **itch.io** | 0–100% creator-set (default 10%) + ~3% processing | NSFW deindexed Jul 2025; FREE NSFW reindexed; PAID NSFW still not reliably reindexed as of mid-2026 | ~30M monthly visits; indie/experimental community | None (instant publish) | **High** (Stripe won't process "sexual gratification" content; seeking new processors) | Free demo/host; patch mirror; direct-link sales only |
| **GOG** | ~30% (estimated) | Curated but publicly anti-censorship (FreedomToBuy, Horses support); DRM-free | Mid-size, DRM-free-loyal audience | Selective paid review | Low-Medium (publicly resisted pressure) | Secondary SFW channel; possible mature channel |
| **Epic** | 12% (+first $1M/yr free) | **No AO, no pornography** (blockchain exception only) | ~70M registered, smaller paid conversion | Curated + IARC; banned Horses at T-24h | N/A for adult (hard no) | SFW only, optional |
| **Humble** | ~25% store cut (keys) | Case-by-case (Horses delisted→reinstated) | Bundle/charity audience | Store curation | Medium | Optional key shop |
| **DLsite (EN/JP)** | ~30% + ~10% withholding for overseas (dated figure; verify) | Adult-native, R-18 category, AI allowed w/ labels | Largest doujin store (500k+ titles; huge JP traffic); EN smaller | Free circle registration + ID + review | **Severe**: Visa/MC suspended; JCB/viviON points only | Adult build channel, esp. JP audience |
| **Nutaku** | Publishing deal (terms unverified — see E17) | Adult-native; also publishes F2P adult titles on Steam | Largest adult-games portal (industry consensus) | Publisher pitch, not self-serve | Absorbed by platform | Partner for F2P/IAP variant if pursued |
| **JAST USA / MangaGamer / Denpasoft / FAKKU** | Publishing/licensing deals (they take publisher share) | Adult-native storefronts, uncensored, DRM-free; all run Steam-censored + patch playbook | Niche but high-intent eroge/VN audience; $14.99–$39.99 price norms | Licensing pitch; localization relationships | Absorbed by publisher | **Best-fit partners** for an indie adult anime title |
| **Kagura Games / Johren / Shiravune** | Publisher deals | Same playbook; Kagura proves Steam-scale adult-adjacent revenue (top title ~$7.8M net est.) | Kagura: 200+ Steam titles; Johren: adult storefront (points-based) | Pitch | Absorbed | Alternative publisher route |

### Recommendations (dual SFW/NSFW release strategy)

1. **Ship the Steam build genuinely SFW — no dormant NSFW assets in the package.** The Steamworks content survey obliges disclosure of all adult content in uploaded builds "even if not accessible," and post-launch NSFW injection via updates is now banned (E2, E4). A "decoy" build with hidden unlockable adult files is the highest-risk pattern in 2026.

2. **Structure adult content as either (a) a reviewed NSFW DLC on Steam, or (b) an external patch on your own site — never marketed on Steam surfaces.** External patches are the industry norm (HuniePop, Nekopara, Sekai Project/Denpasoft, Kagura catalog), but Valve bans official patch links/discussion on store pages, community hubs, and guides (E22, E23). Drive discovery via your own website, Discord, X/Bluesky, and adult-community channels.

3. **Sell the uncensored full build through adult-tolerant channels: your own site with a high-risk processor (CCBill/Segpay/Epoch), DLsite English, and/or a specialist publisher (MangaGamer, JAST USA/Denpasoft, FAKKU, Kagura).** Do not process NSFW sales through vanilla Stripe or PayPal — both prohibit/restrict digital adult content and freeze funds without notice (E20). Letting a specialist storefront absorb processor risk is the rational choice for a 1–3 person team.

4. **Use itch.io pragmatically: free SFW demo + free NSFW patch hosting (indexed), paid content only via direct links until paid re-indexing is resolved.** Its 0–100% revenue share is unbeatable, but paid NSFW discoverability remained broken as of mid-2026 (E10, E11).

5. **Plan regional availability around the SFW build.** An AO-flagged app is geolocked in Germany and China on Steam and needs R18+ classification handling in Australia; a clean base build preserves those markets, while the external patch inherits only your own site's jurisdiction/age-gate obligations (E7).

6. **If any art is AI-assisted, disclose it on Steam and label it on DLsite; never use live-generated AI adult content** (absolute Steam prohibition). Document human editing provenance (E6, E16).

7. **Build payment redundancy before you need it:** processor pressure arrives as unannounced ultimatums through intermediaries (E19). Maintain (a) at least one storefront that absorbs processing (DLsite/publisher), (b) your own high-risk merchant option, and (c) optionally crypto/points as backup rails — DLsite's survival on viviON points after losing Visa/MC is the working template (E16, E20).

8. **Track Rule 15 drift continuously.** "Certain kinds of adult only content" is undefined and enforcement is expanding (removals → Early Access ban → post-launch update ban across July–Sept 2025). Keep the Steam build comfortably inside mainstream "mature" norms (no content themes that triggered the 2025 sweeps: non-consent, incest, exploitation framing), so a further tightening hits the patch/DLC layer — which you control off-Steam — rather than the base game (E1, E3, E18).

---

## Citations

[^1^]: Dexerto, "Steam quietly begins removing adult games over new rule," 2025-07-17 — https://www.dexerto.com/gaming/steam-quietly-begins-removing-adult-games-over-new-rule-3227358/
[^2^]: ResetEra/Automaton, "Steam rules updated to prohibit content that violates rules set forth by payment processors," 2025-07-16 — https://www.resetera.com/threads/1244670/
[^3^]: Delisted Games, "Steam's updated content guidelines crack down on 'adult only content', over 150 games & DLC delisted," 2025-07-17 — https://delistedgames.com/steams-updated-content-guidelines-crack-down-on-adult-only-content-over-150-games-dlc-delisted/
[^4^]: AUTOMATON WEST, "Games on Steam can no longer be updated with NSFW content post-launch," 2025-09-19 — https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/
[^5^]: The Kon Network, "Steam Payment Processor Censorship And Adult Content Rules," 2025-07-17 (upd. 2026-07-31) — https://thekonnetwork.com/steam-payment-processor-censorship/
[^6^]: Steamworks Documentation, "Content Survey" — https://partner.steamgames.com/doc/gettingstarted/contentsurvey
[^7^]: Promise Legal, "Steam, Epic & Itch.io: What Your Distribution Contract Actually Says," 2026-06-03 — https://blog.promise.legal/indie-game-studio-distribution-contracts-steam-epic/
[^8^]: Immutable, "Steam's Cut: 30% of Sales," 2026-07-07 — https://www.immutable.com/guides/how-much-does-steam-take
[^9^]: Video Games Chronicle, "Valve has 'significantly' rewritten Steam's rules for AI disclosure," 2026-01-17 — https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use/
[^10^]: Legal Moves Law Firm, "Steam AI Policy: What Every Game Developer Needs to Know," 2026-03-05 — https://legalmoveslawfirm.com/steam-ai-policy/
[^11^]: The Spot Mediafilm, "Steam's New Adult Game Ban Apparently Not Implemented in Germany," 2025-07-18 — https://the-spot-mediafilm.com/pascal-wagner/payment-processor-demands-steams-new-adult-game-ban-apparently-not-implemented-in-germany-3c271f59f1d455363b1f8c7bd2184605
[^12^]: Steam Community, "Adult games geolocked in Germany and China," 2024–2026 — https://steamcommunity.com/discussions/forum/0/4423185135321563852/
[^13^]: ResetEra/SteamDB, "Steam will no longer display games with no Age Rating in Germany starting 15th November 2024" — https://www.resetera.com/threads/998304/
[^14^]: Tech-Insider, "Steam Australia Age Verification: R18+ Credit Card Rule," 2026-09-27 — https://tech-insider.org/steam-australia-age-verification-r18-credit-card-2026/
[^15^]: PCMag, "Itch.io Begins Reindexing Adult Games, With One Major Catch," 2025-08-04 — https://me.pcmag.com/en/games/31511/itchio-begins-reindexing-adult-games-with-one-major-catch
[^16^]: Kotaku, "Itch.io Is Returning Free NSFW Games To Its Store," 2025-08-01 — https://kotaku.com/itch-nsfw-adult-games-visa-mastercard-collective-shout-2000614199
[^17^]: itch.io, "Update on NSFW content," 2025-07-24 — https://itch.io/updates/update-on-nsfw-content
[^18^]: itch.io forum, "Indexing new paid NSFW games (this shouldn't happen)," 2026-06-16 — https://itch.io/t/6491854/indexing-new-paid-nsfw-games-this-shouldnt-happen
[^19^]: Reddit r/itchio, "Why has itch.io not reindexed paid NSFW games yet?" — https://www.reddit.com/r/itchio/comments/1tcrtha/
[^20^]: Generalist Programmer, "How to Make Money on Itch.io (2026)," 2026-03-06 — https://generalistprogrammer.com/tutorials/how-to-make-money-on-itchio-indie-game-guide
[^21^]: itch.io Docs, "Accepting Payments and Getting Paid" — https://itch.io/docs/creators/payments
[^22^]: GosuGamers, "GOG's FreedomToBuy campaign sees over a million claim free NSFW games," 2025-08-05 — https://www.gosugamers.net/entertainment/news/76554-gog-s-freedomtobuy-campaign-sees-over-a-million-claim-free-nsfw-games-in-censorship-protest
[^23^]: This Week in Videogames, "'Horses' Refused Distribution on Epic Games Store Hours Before Release," 2025-12-02 — https://thisweekinvideogames.com/news/horses-banned-from-epic-games-store-hours-before-release/
[^24^]: Tech-Insider, "itch.io vs GOG vs Epic Games Store 2026," 2026-06-19 — https://tech-insider.org/itchio-vs-gog-vs-epic-games-store-2026/
[^25^]: Epic Games Store Content Guidelines — https://dev.epicgames.com/docs/epic-games-store/requirements-guidelines/content-ratings/content-guidelines
[^26^]: Game Developer, "Horses banned from Epic Games Store just 24 hours before launch," 2025-12-03 — https://www.gamedeveloper.com/business/horses-banned-from-epic-games-store-just-24-hours-before-launch
[^27^]: Game Informer, "Steam And The Epic Games Store Refuse To Sell Indie Horror Game Horses," 2025-12-02 — https://gameinformer.com/2025/12/03/...
[^28^]: Wikipedia, "JAST USA" — https://en.wikipedia.org/wiki/JAST_USA
[^29^]: MobyGames, "Denpasoft" — https://www.mobygames.com/company/38548/denpasoft/
[^30^]: FAKKU Games on itch.io — https://fakku.itch.io/
[^31^]: vnpaths, "Steam vs JAST vs MangaGamer," 2026-08-27 — https://vnpaths.com/steam-vs-jast-vs-mangagamer/
[^32^]: games-stats.com, Kagura Games publisher analytics — https://games-stats.com/steam/?publisher=kagura-games
[^33^]: HENTAI Game Media, "All About DLsite," 2025-08-04 — https://jpgamemedia.com/all-about-dlsite-japans-largest-doujin-download-store/
[^34^]: DLsite, "Creator Registration (overseas)" — https://www.dlsite.com/modpub/lp/overseas/creator/index_en_us.html
[^35^]: DoujinBuyer, "DLsite Sales 2026," 2026-09-30 — https://doujinbuyer.com/dlsite-sale-guide/
[^36^]: Lemma Soft Forums, "where to sell your VNs?" (2011, fee data dated) — https://lemmasoft.renai.us/forums/viewtopic.php?t=12380
[^37^]: Raijin.gg, "Ark Re:Code player statistics (Publisher: Nutaku Publishing)," 2026-02-04 — https://raijin.gg/app/3587140/Ark_ReCode/player-count
[^38^]: GamesIndustry.biz, "Valve refutes Mastercard's denial it has not pressured game platforms over NSFW content," 2025-08-04 — https://www.gamesindustry.biz/valve-refutes-mastercards-denial-it-has-not-pressured-game-platforms-over-nsfw-content
[^39^]: AUTOMATON WEST, "Credit card companies' censorship of video games… Japanese politician says," 2025-09-11 — https://automaton-media.com/en/news/credit-card-companies-censorship-of-video-games-is-thriving-on-peoples-lack-of-awareness-japanese-politician-says/
[^40^]: Stripe, "Prohibited and Restricted Businesses" — https://stripe.com/legal/restricted-businesses
[^41^]: PayPal, "Acceptable Use Policy" — https://www.paypal.com/us/legalhub/paypal/acceptableuse-full
[^42^]: Scrile, "Adult Payment Processing 2025," 2025-11-06 — https://www.scrile.com/blog/adult-payment-processing-2025
[^43^]: Pandablue, "Monetization Models in the Adult Content Industry," 2024–2025 — https://www.pandablue.com/blog/monetization-models-in-the-adult-content-industry-2024-2025
[^44^]: Wikipedia, "Financial censorship" — https://en.wikipedia.org/wiki/Financial_censorship
[^45^]: Nook Gaming, "How to Find and Install 18+ Visual Novel Patches on Steam," 2026-10-04 — https://www.nookgaming.com/how-to-find-and-install-18-visual-novel-patches-on-steam-beginners-guide/
[^46^]: ResetEra, "Steam not allowing official discussions of adult patches for 18+ games" (MangaGamer statement), 2017 — https://www.resetera.com/threads/steam-not-allowing-official-discussions-of-adult-patches-for-18-games.5214/
[^47^]: Polygon, "Adult visual novels to be censored further or removed from Steam," 2018-05-18 — https://www.polygon.com/2018/5/18/17368814/steam-visual-novels-nsfw-takedown-valve/
[^48^]: TechInBengali, "Steam's New NSFW Policy: Valve Blocks Adult Content Updates," 2025-09-17 — https://en.techinbengali.com/steam-nsfw-policy-valve-blocks-adult-updates/
[^49^]: SpicyGaming, "Steam's Secret Goldmine: How Adult Games Became a $250 Million Sector in 2025," 2026-08-24 — https://www.spicygaming.net/adult-industry-news/steams-secret-goldmine-how-adult-games-became-a-250-million-sector-in-2025/
[^50^]: ixbt.games, "Steam Bans Adding Adult Content with Patches," 2025-09-19 — https://ixbt.games/en/news/2025/09/19/...
