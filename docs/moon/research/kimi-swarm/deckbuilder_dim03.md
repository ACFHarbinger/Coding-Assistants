# Dimension 03 — Mobile & Console Distribution + Age Ratings
## Research dossier for: anime-style roguelike deckbuilder (PC-first → mobile), SFW base game + optional adult cosmetics, 1–3 person team
**Compiled: October 2026. 26 independent English-language searches executed. All evidence entries below carry Claim / Source / URL / Date / Verbatim excerpt / Context / Confidence.**

---

## 1. Google Play & Apple App Store — sexual content policy state (2025–2026)

### E1. Google Play bans all sexually gratifying content outright (no "adult tier" exists)
- **Claim:** Google Play's Inappropriate Content policy prohibits any app that contains or promotes sexual content or is "intended to be sexually gratifying"; non-gratuitous artistic/educational nudity is the only carve-out.
- **Source:** Google Play Console Help — Inappropriate Content policy (official, current)
- **URL:** https://support.google.com/googleplay/android-developer/answer/9878810?hl=en [^1^]
- **Date:** current as of Oct 2026 (policy language stable since 2020 revision)
- **Excerpt:** "We don't allow apps that contain or promote sexual content or profanity, including pornography, or any content or services intended to be sexually gratifying… Depictions, animations or illustrations of sex acts or sexually suggestive poses. Content that depicts sexual aids and fetishes. Content that is lewd or profane."
- **Context:** "Sexually suggestive poses" in *illustrations* (i.e., anime art) are explicitly named violations. There is no 18+ adult-content lane on Google Play analogous to Steam's adult section. Regional variation exists ("an app may be available to users in that region" where content is deemed appropriate), but there is no adult-games category.
- **Confidence:** High (official policy text).

### E2. Apple Guideline 1.1.4 bans "overtly sexual or pornographic material"; enforcement is real but inconsistent
- **Claim:** Apple rejects apps with overtly sexual material under guideline 1.1.4; Apple itself reported 360 rejections/removals citing 1.1.4 in its transparency reporting.
- **Source:** Apple App Review Guidelines (official) + Apple App Store Transparency Report 2025
- **URL:** https://developer.apple.com/app-store/review/guidelines/ ; https://www.apple.com/legal/app-store/transparency/2025/ [^2^]
- **Date:** Guidelines accessed Oct 2026; transparency report covers 2025
- **Excerpt:** "1.1.4 Overtly sexual or pornographic material, defined as 'explicit descriptions or displays of sexual organs or activities intended to stimulate erotic rather than aesthetic or emotional feelings.'" / Transparency report line item: "Guideline 1.1.4 - Sexual and pornographic content, 360."
- **Context:** Apple metadata rules (2.3.8) additionally require that icons/screenshots/previews be appropriate to a **4+ rating even if the app itself is rated higher** — i.e., store-page marketing must be fully SFW regardless of in-game content.
- **Confidence:** High (official).

### E3. Precedent — Apple removed SpicyChat (AI companion app) for 1.1.4 violation, Aug 2025
- **Claim:** Apple removed SpicyChat from the App Store in August 2025 for unfiltered NSFW content; updates stopped and new downloads became impossible; the Android APK and web/PWA versions were unaffected.
- **Source:** Scribe How — SpicyChat AI Review 2026
- **URL:** https://scribehow.com/o/lraXhcTeQmOT1f8ec4GFHQ/page/Spicychat_AI_Review_2026_Latest_Updates_and_Alternatives__-Q0m15gTTdu8lu4LSSlK0w [^3^]
- **Date:** June 2026 (describing Aug 2025 event)
- **Excerpt:** "Apple removed SpicyChat from the App Store in August 2025 because it violated guideline 1.1.4… Apple's enforcement is inconsistent, but apps that allow uncensored sexual content rarely survive long-term."
- **Context:** Demonstrates that once flagged, removal is effectively permanent ("Apple rarely reverses these decisions unless the app drastically changes its content policy"). Relevant as a model of the adult-content risk ceiling on iOS.
- **Confidence:** Medium-High (secondary coverage, consistent with Apple's published transparency data).

### E4. Precedent — anime art specifically scrutinized: Twinkle Star Knights silhouette incident (2025)
- **Claim:** Japanese gacha RPG Twinkle Star Knights had an update rejected by Apple in Aug 2025 over character artwork; after >2 months of back-and-forth and multiple rejected revisions (including art unchanged since 2023 launch), the dev shipped with un-cleared character art replaced by black silhouettes to stay on the store.
- **Source:** The Express Tribune (citing Automaton)
- **URL:** https://tribune.com.pk/story/2577583/anime-game-hides-characters-after-apple-flags-artwork-as-potentially-offensive [^4^]
- **Date:** November 15, 2025
- **Excerpt:** "Apple highlighted concerns related to several character illustrations and animations. A revised version was also rejected, with reviewers indicating that artwork dating back to the game's 2023 launch might need to be altered… any artwork cleared internally appears as normal, while all remaining assets still under review have been replaced with silhouette placeholders."
- **Context:** Direct evidence that anime-style female character art receives heightened, retroactive scrutiny on iOS — even previously approved art can be re-flagged at update review. This is the single most relevant precedent for an anime-style deckbuilder with any suggestive cosmetic content. The game remained on Google Play without the same level of interference.
- **Confidence:** High.

### E5. Precedent — Google Play removed Doki Doki Literature Club (Apr 2026) for "depiction of sensitive themes" despite Mature 17+ IARC rating
- **Claim:** Google removed DDLC from Google Play on ~April 8–9, 2026, four months after the Android launch (Dec 2025), citing "depiction of sensitive themes"; the game remains on iOS, Switch, PlayStation, Xbox, and Steam. The Play listing was rated Mature 17+ with explicit content warnings.
- **Source:** Game Informer / The Verge / GamesIndustry.biz / Siliconera
- **URL:** https://gameinformer.com/2026/04/10/google-play-store-removes-doki-doki-literature-club-four-months-after-launch ; https://www.gamesindustry.biz/google-removes-doki-doki-literature-club-from-play-store [^5^]
- **Date:** April 10, 2026
- **Excerpt:** "Google chose to remove Doki Doki Literature Club from the Google Play Store. Their explanation is that the game's content violates their Terms of Service in its depiction of sensitive themes… Meanwhile, we're also looking into potential options for alternate methods of distribution on Android devices." (Serenity Forge statement)
- **Context:** Critical risk signal: (a) Google Play enforcement can strike *after* approval and months of sale; (b) a correct IARC rating and in-game content warnings did **not** protect the listing; (c) the same content was acceptable to Apple, Nintendo, Sony, Microsoft — Google Play was the strictest storefront here; (d) publisher's fallback was "alternate methods of distribution on Android" (sideloading). Community reporting attributes the trigger to a foreign government warning (Jordan PSD, March 2026) and possibly mass-reporting campaigns.
- **Confidence:** High (multiple tier-1 outlets).

### E6. IARC questionnaire on Google Play — free, instant, drives all regional ratings
- **Claim:** Google Play age ratings come from the IARC questionnaire: one questionnaire → simultaneous ESRB/PEGI/USK/ClassInd/ACB ratings, issued instantly, at zero cost. Suggestive content pushes ratings up (suggestive themes → E10+/PEGI 12; partial nudity → T/PEGI 16; sexual content → M/PEGI 18); pornographic content is a store rejection regardless of rating.
- **Source:** Capgo App Store Age Ratings Guide; ESRB IARC page
- **URL:** https://capgo.app/blog/app-store-age-ratings-guide/ ; https://esrb-wp.azurewebsites.net/blog/esrb-ratings-expand-to-mobile-via-new-global-rating-system/ [^6^]
- **Date:** Aug 2026 / ESRB IARC explainer
- **Excerpt:** "Single Questionnaire… Multiple Ratings… Instant Results… Free Process: There are no fees for obtaining IARC ratings." / ESRB: "There is no cost for developers to use the system, which features a single questionnaire that once completed immediately assigns different ratings for various territories around the world."
- **Context:** Also covers gambling/loot-box sections of IARC: randomized paid rewards must be disclosed; real-money gambling → AO/18+ and legal restrictions. IARC accuracy is monitored by rating authorities — false answers risk corrective re-rating or removal (see E12, Australia IARC RC events).
- **Confidence:** High.

### E7. Gacha/loot-box rules — both stores mandate pre-purchase odds disclosure
- **Claim:** Apple (guideline 3.1.1, since Dec 2017) and Google Play (Monetization/Payments policy, since May 2019) both require disclosure of odds for any paid randomized virtual items before purchase, enforced at app review worldwide; Korea's Game Industry Promotion Act adds legal force (triple-damages exposure) for probability-type items.
- **Source:** shattered.io Loot Box Odds Laws 2026; OHS Gaming compliance guide
- **URL:** https://shattered.io/loot-box-odds-disclosure-laws-2026/ ; https://www.ohsgaming.com/knowledge-base/social-casino-monetization-guide [^7^]
- **Date:** Sept 2026
- **Excerpt:** "Apple's App Store Review Guideline 3.1.1 (added December 2017) and Google Play's Monetization and Ads policy (added May 2019) both apply to every app distributed through their respective stores worldwide. Apps that fail to disclose odds for randomized paid items can be rejected during review or removed after the fact."
- **Context:** If the deckbuilder monetizes adult cosmetics via randomized pulls on any platform, odds disclosure is mandatory; Belgium treats paid loot boxes as gambling (banned), Netherlands regulates via consumer law; no EU-wide law as of Sept 2026. A premium (non-gacha) SKU sidesteps all of this.
- **Confidence:** High.

---

## 2. SFW-mobile / adult-PC dual-SKU precedents

### E8. Dual-build precedent — Horizon Walker / Last Origin pattern: censored Play/App Store builds, uncensored Steam or Korean OneStore builds, shared account server
- **Claim:** Korean gacha RPGs with adult content ship censored versions on Google Play/App Store while the Steam PC version (and Android via Korea's OneStore) carry uncensored content, with the same account working across versions.
- **Source:** 4chan /vmg/ Horizon Walker thread; /atg/ thread (community-sourced)
- **URL:** https://boards.4chan.org/vmg/thread/1883443/horizon-walker [^8^]
- **Date:** December 2025
- **Excerpt:** "Steam version for PC is uncensored. For phones, Apple and Google versions are censored. OneStore version (android only) is uncensored." / "They should do like last origin or horizon walker. Censored version for googleplay and ios. Uncensored for Steam or their own launcher. Both use same server so your account work in any version." — with the caveat: "Too much effort for a small indie studio… You have to run quality checks each time you push a build to make sure nothing from SFW slips into the NSFW one" (and vice versa).
- **Context:** Confirms the dual-SKU model is industry-standard practice for Asian adult-leaning gacha titles, and confirms the operational burden (per-build content QA) that a 1–3 person team must weigh. Note "even that is no longer enough for Apple" — costume censorship on store builds is escalating.
- **Confidence:** Medium (community sources, but internally consistent and matches E4's Apple scrutiny evidence).

### E9. Ecosystem pressure — 2025 payment-processor crackdown (Steam/itch.io) shapes the whole adult-content landscape
- **Claim:** In July 2025, after Collective Shout's open letter to Visa/Mastercard/PayPal, Steam delisted hundreds of adult games and added a rule banning content that "may violate the rules and standards set forth by Steam's payment processors"; itch.io deindexed ~20,000 NSFW titles. Some SFW/LGBTQ+ titles were caught in the sweep. By 2026, the US FTC chairman had warned payment providers against "debanking" lawful businesses (Aug 2025 executive order context).
- **Source:** PC Gamer; IGN; GameDeveloper (IGDA statement); gamesmarket.global
- **URL:** https://www.pcgamer.com/gaming-industry/itch-io-latest-in-platforms-pressured-by-credit-card-companies-as-well-as-activist-group-collective-shout-which-has-successfully-caught-an-award-winning-indie-and-more-in-the-crossfire/ ; https://www.gamedeveloper.com/business/the-igda-calls-wave-of-adult-game-delistings-a-form-of-creative-suppression- ; https://www.gamesmarket.global/adult-games-ftc-chairman-ferguson-writes-warning-letter-to-payment-providers/ [^9^]
- **Date:** July 2025 – March 2026
- **Excerpt:** "Our ability to process payments is critical for every creator on our platform… we must prioritise our relationship with our payment partners and take immediate steps towards compliance." (itch.io) / IGDA: "vague or overly cautious moderation of adult content could impact titles and developers that aren't in violation of any restrictions."
- **Context:** Even on PC (the adult-friendly home base), payment-processor risk now flows through storefronts. An indie with adult cosmetics should expect tagging/moderation scrutiny on Steam too, and should keep payment diversity (e.g., GOG, direct sales, JCB-friendly channels) in mind. Mobile stores are stricter still — Steam's "adult only" tier has no mobile equivalent.
- **Confidence:** High.

---

## 3. Alternative Android channels for adult content

### E10. DLsite — mobile via cloud-streaming web app (not native store); payments still crippled internationally
- **Claim:** DLsite (EISYS/viviON) runs "DLsite GamePlay," a browser-based cloud-streaming service (revamped "DL Play Box") that plays purchased PC doujin games — SFW and adult — on iOS/Android without installation; a Nov 2025 campaign covered 20,000+ titles. Separately, DLsite ADV distributes Android APKs directly. Visa/Mastercard/Amex have been suspended on DLsite since April 2024; JCB, viviON Points, the new viviON JCB Card (Jan 2026), and Japan-only Minna no Ginko bank payments are the workarounds.
- **Source:** Automaton West (x2); DLsite help center; doujinbuyer payment guide
- **URL:** https://automaton-media.com/en/news/dlsite-launches-experimental-service-for-playing-sfw-and-adult-doujin-pc-games-on-mobile-devices/ ; https://automaton-media.com/en/news/japanese-content-platform-dlsite-gets-its-own-official-credit-card-amidst-visa-and-mastercard-suspensions/ ; https://doujinbuyer.com/dlsite-payment-guide/ [^10^]
- **Date:** Nov 2025 / Dec 2025 / June 2026
- **Excerpt:** "More than 20,000 titles, representing over half of all PC doujin games sold on DLsite, are included in the campaign, with both SFW and adult games included." / "In April 2024, the platform ran into trouble with international payment processors (after refusing to do away with its 18+ content), leading to payments via VISA, Mastercard and American Express being suspended on the platform. To this day, the domestic JCB is the only credit card brand supported on the site."
- **Context:** DLsite is a viable *Japan-leaning* adult channel and its cloud-play model shows where adult mobile distribution is heading (browser/streaming to bypass app-store review). But for a Western indie, DLsite's broken international card rails are a serious monetization handicap; DLsite takes a significant revenue share (publisher splits on DLsite are famously steep, typically ~45%+ list-price deductions for doujin — not verified in this research pass).
- **Confidence:** High for policy/payment facts; Medium for rev-share magnitude (unverified this pass).

### E11. Nutaku — evidence gap
- **Claim attempted:** Nutaku's Android APK store economics/revenue share for developers.
- **Result:** Four distinct query formulations returned **zero usable sources** in the available search index as of Oct 2026. Nutaku remains the best-known adult Android channel (direct APK distribution, adult gacha catalog, studio program), but no citable figures on revenue share, fee structure, or 2025–2026 developer terms were obtainable.
- **Context:** Treat Nutaku economics as UNVERIFIED. Known qualitatively: it is the default Western adult-game storefront for Android sideloading and browser play. Recommend a targeted follow-up (Nutaku developer/partner portal directly, or adult-game dev communities) before committing to it as a channel.
- **Confidence:** Low (absence of evidence documented).

### E12. Sideloading economics & friction
- **Claim:** Google is adding friction to Android sideloading (multi-day "cooling off" per sideloaded app reported in community discussion), while EU alternative iOS marketplaces exist but Apple's notarization for them checks only malware, not content (Reuters, Feb 2025) — meaning adult content could theoretically ship via EU alternative iOS stores, though Apple retains notarization/revocation power.
- **Source:** ResetEra DDLC thread (sideloading friction claim); Gadget Hacks (Apple notarization, citing Reuters)
- **URL:** https://www.resetera.com/threads/google-has-removed-doki-doki-literature-club-from-the-google-play-store-due-to-its-depiction-of-sensitive-themes.1487383/ ; https://apple.gadgethacks.com/news/ai-porn-startup-sues-apple-over-app-store-rules-enforcement-gap/ [^11^]
- **Date:** April 2026
- **Excerpt:** "Google… plans to make sideloading exponentially more complex by adding in several days of a cooling off period per app you want to sideload" / "Apple's notarization process for apps distributed through EU alternative marketplaces checks only for malware and cybersecurity threats, not content, according to Reuters (February 2025)."
- **Context:** Sideloading is a legal adult-content path on Android (and a content-unreviewed path on EU iOS via alt marketplaces), but rising friction + no store discovery + self-handled payments make it a supplementary channel, not a primary business. Sideloaded adult APKs also inherit the payment-processor risk (E9) if you sell direct.
- **Confidence:** Medium (sideload-friction claim is single-source community report; Apple notarization fact is Reuters-backed).

---

## 4. Console prospects

### E13. Sony's anime-content censorship history (2017–present)
- **Claim:** Since ~2017–2018 Sony has applied extra-platform censorship to sexual content in (mostly Japanese/anime) games: Omega Labyrinth Z blocked from Western PS4/Vita release (2018) after PEGI 18 + UK VSC refusal; Senran Kagura Burst Re:Newal forced to remove "Intimacy Mode" in the West (2018–19); Seifuku Kanojo 2 received heavier censorship on PlayStation than Switch in Japan (Dec 2024), reportedly after PlayStation tightened adult-content regulations in 2024 — "causing something of an eroge boom on Switch."
- **Source:** Business Insider; Automaton West; Melonfarmers archive
- **URL:** https://www.businessinsider.com/sony-metoo-censorship-playstation-games-2019-4 ; https://automaton-media.com/en/news/upcoming-bishoujo-game-gets-particularly-heavy-censorship-in-japanese-playstation-release/ [^12^]
- **Date:** Apr 2019 / Dec 2024
- **Excerpt:** "Sony made the publishers of 'Senran Kagura Burst Re:Newal' remove Intimacy Mode before the game was released in Western markets." / "Earlier this year, PlayStation strengthened its regulations on adult content, causing something of an eroge boom on Switch, which is rather ironic when you consider its reputation as a family-friendly console."
- **Context:** Sony applies standards *beyond* the rating boards, with no published guidelines ("Sony PR said, 'Guidelines do not exist'"). An anime-style game with suggestive cosmetics faces real risk of platform-mandated cuts or rejection on PlayStation even at CERO D / PEGI 16-equivalent levels.
- **Confidence:** High.

### E14. Nintendo's stance — more permissive than reputation suggests, but "no uncensored boobs" line reported
- **Claim:** Nintendo's eShop hosts far more risqué anime content than PlayStation post-2018 (including DDLC, which remains on Switch after Google's removal), but publisher Gamuzumi reported in Oct 2022 that Nintendo changed submission rules: "Nintendo do not allow uncensored boobs on their consoles now… obscene content could damage the brand and infringe its policies," rejecting Hot Tentacles Shoot and Elves Christmas Hentai Puzzle.
- **Source:** Rice Digital
- **URL:** https://ricedigital.co.uk/adult-content-on-switch-is-risky/ [^13^]
- **Date:** October 2022
- **Excerpt:** "Nintendo do not allow uncensored boobs on their consoles now… 'obscene content could damage the brand and infringe its policies'… this was a recent change to submission rules for the Switch's eShop."
- **Context:** Practical read: Switch allows suggestive/fanservice content up to exposed-but-not-explicit levels (toplessness = rejection); explicit adult content is impossible on all consoles. An "adult cosmetics" tier with nudity would have to be PC-only regardless of console choice.
- **Confidence:** Medium-High (single publisher report, widely corroborated by eShop catalog behavior since).

### E15. Console certification costs & timelines for a small team (2026 state)
- **Claim:** Nintendo developer registration is free; dev kits cost a few hundred dollars each; Lotcheck typically runs 2–4 weeks plus 1–2 weeks per revision cycle. Sony PlayStation Partners requires a legal entity, loans PS5 dev/test kits free for up to 2 years, and certifies against the TRC in ~2–6 weeks first submission. All three console storefronts accept free IARC ratings for digital releases. Failed cert resets the queue: 4–8 weeks delay + ~15% rework cost per failed cycle. Porting-service route for Godot/custom engines: $10k–$50k+ per platform; total $30k–$150k for all three consoles.
- **Source:** generalistprogrammer.com Switch guide; gamedo.live porting guide; ipweb.pro; zebonastic substack; nepa-ai learning
- **URL:** https://generalistprogrammer.com/tutorials/nintendo-switch-game-development-complete-guide ; https://gamedo.live/news/how-to-port-indie-game-consoles-2026 ; https://zebonastic.substack.com/p/how-game-patches-are-created [^14^]
- **Date:** Oct 2025 – Jul 2026
- **Excerpt:** "Registration is free… eShop revenue share, which follows the industry-standard 30% platform cut… Lotcheck typically runs 2 to 4 weeks depending on complexity." / "Age ratings: free via IARC for digital… Total timeline: 6 to 12 months for all three platforms (with some overlap)" / "a single rejected requirement resets the entire testing queue, adding four to eight weeks of delay and an estimated 15 percent increase in rework cost for that cycle."
- **Context:** Console is feasible for a 1–3 person team on Unity/Godot(W4 Games)/custom, but budget 6–12 months elapsed and expect cert friction; age ratings themselves are free (IARC) for digital SKUs.
- **Confidence:** High (multiple convergent sources).

---

## 5. Age ratings — costs, process, AO/RC consequences, anime precedents

### E16. IARC is free and covers ESRB/PEGI/USK/ClassInd/ACB for digital; physical ESRB Long Form costs $3,000 (value tier, budget <$1M)
- **Claim:** Digital releases on Google Play, App Store (Apple's own questionnaire, not IARC, but equivalent), Nintendo eShop, PlayStation Store, Microsoft Store, and Epic use IARC at $0. Physical/boxed ESRB ratings require the Long Form: $3,000 for sub-$1M-budget titles, $10k+ above; 10–15 business days. Console-specific non-IARC ratings were historically $300–$1k+ per platform per board (PEGI €260–€2,100 tiers; USK ~€1,200; Australia AUD 430–2,040; NZ ~$1,430) — a major indie complaint pre-IARC; CERO charges ~¥70,000 review + ¥20,000 per additional platform for members (¥200,000/¥60,000 non-members) plus membership fees (¥200k enrollment + ¥100k/yr).
- **Source:** Wikipedia ESRB; Ocean Media 2026 guide; TIGA; Automaton CERO report; juegostudio Australia; IGEA NZ paper
- **URL:** https://en.wikipedia.org/wiki/Entertainment_Software_Rating_Board ; https://blog.oceanmedia.hr/post/how-to-get-an-esrb-rating-2026-console-guide ; https://automaton-media.com/en/news/getting-a-japanese-cero-age-rating-for-your-game-is-not-only-expensive-but-costs-extra-per-platform-giving-small-creators-a-very-hard-time/ ; https://www.juegostudio.com/blog/video-games-banned-in-australia [^15^]
- **Date:** 2014–2026 (CERO report Oct 2024; Australia guide Mar 2026)
- **Excerpt:** "a 'value tier' for the Long Form review process for games developed at lower budgets (under $1 million), with a cost of $3000" / CERO: "Review fee: 70,000 yen, porting fee: 20,000 yen… For non-members: Review fee: 200,000 yen, porting fee: 60,000 yen" / Australia: "Fees range from AUD 470 to AUD 2,040 per title for initial classification… Appeals cost AUD 10,000."
- **Context:** For a digital-only indie, ratings cost $0 everywhere IARC reaches. Japan physical/multiplatform (CERO) and any physical console release are the expensive paths. Australia accepts IARC for digital storefronts.
- **Confidence:** High.

### E17. ESRB AO = commercial death on console/retail/streaming
- **Claim:** An Adults Only rating bars release on Sony/Nintendo/Microsoft platforms by platform policy; most retailers refuse AO stock; Twitch prohibits streaming AO games. Publishers therefore edit content down to M.
- **Source:** Particlebit AO analysis; ESRB FAQ; Manhunt 2 case record
- **URL:** https://particlebit.wordpress.com/2016/04/13/esrb-ratings-ao-games/ ; https://www.esrb.org/faqs/ [^16^]
- **Date:** 2016 (policies unchanged as of 2026 per ESRB FAQ and platform behavior)
- **Excerpt:** "games rated AO are not allowed to be published on Sony, Nintendo, or Microsoft platforms… most retailers will refuse to stock games rated AO… Twitch has stated that streaming of AO games will not be allowed… if a game receives an AO rating, they are precluded from any console release, physical distribution at most retailers, and cannot be streamed."
- **Context:** ~26 games have ever received AO (as of 2023 per namu.wiki). If the adult cosmetics push the PC build into AO territory, keep that build Steam/itch/direct-only and never let AO content touch the console/mobile SKUs — including shared store metadata, since Apple's 4+-safe metadata rule (E2) applies regardless of app rating.
- **Confidence:** High.

### E18. Australia — R18+ ceiling, RC = total ban; IARC auto-RCs happen and are appealable
- **Claim:** Australia's highest game rating is R18+; X18+ does not exist for games, so content exceeding R18+ (explicit sexual content, sexual violence, drug-use-as-reward, sexualized child-like characters) is Refused Classification — a full legal ban on sale/hire/advertising, fines up to AUD 825k / 10 years for distribution breaches. IARC's automated tool issues RCs that are often stricter than the human Board (Silent Hill f, March 2025, and Halloween: The Game, July 2026, were RC'd via IARC; Silent Hill f was remedied to MA15+ on re-submission/appeal; Alice: Madness Returns was IARC-RC'd then restored to MA15+ on appeal). Anime precedents RC'd: Omega Labyrinth Z, MeiQ: Labyrinth of Death, Valkyrie Drive Bhikkhuni, Song of Memories.
- **Source:** Wikipedia ACB; refused-classification.com; famiboards Silent Hill f thread; Whirlpool archive
- **URL:** https://en.wikipedia.org/wiki/Australian_Classification_Board ; https://www.refused-classification.com/ ; https://famiboards.com/threads/silent-hill-f-banned-in-australia-due-to-being-refused-classification-by-acb-through-iarc.12963/ [^17^]
- **Date:** March 2025 – August 2026
- **Excerpt:** "X 18+ is limited only to films, and the highest rating for video games remains R 18+. Should a game contain content not suitable for or exceeding the boundaries of an R 18+ rating (often explicit sexual content or nudity), that game is usually either modified (censored) or, rarely, refused classification (banned)." / "its system is notoriously stricter than going through the Classification Board because a simple questionnaire form is going to miss the nuance and context."
- **Context:** Actionable: answer IARC's Australia-relevant questions conservatively and accurately; if an IARC RC appears, appeal/re-submit rather than accepting loss of the AU market. Sexualized young-looking anime characters are a documented Australian trigger (matching Omega Labyrinth Z precedent).
- **Confidence:** High.

### E19. Anime art style rating precedents — suggestive anime content lands T/M or PEGI 12–16; young-looking characters escalate to platform bans
- **Claim:** IARC guidance: suggestive themes → E10+/PEGI 12; partial nudity → Teen/PEGI 16; sexual content → M/PEGI 18. Omega Labyrinth Z received PEGI 18 for sexual content yet was still banned by the UK VSC and blocked by Sony in the West — the "young-looking characters in a school setting" problem ("characters themselves are of indistinguishable age, but cues from the setting within a 'school' environment cause issues"). Australian RC precedents for anime titles (E18) follow the same logic.
- **Source:** Capgo IARC guide; Melonfarmers (Omega Labyrinth Z)
- **URL:** https://capgo.app/blog/app-store-age-ratings-guide/ ; http://www.melonfarmers.co.uk/thread00450_western_censorship_of_japanese_games.htm [^18^]
- **Date:** Aug 2026 / June 2018
- **Excerpt:** "The contentious issue was the young-looking female characters. The characters themselves are of indistinguishable age, but cues from the setting within a 'school' environment rather causes issues."
- **Context:** Design implication: keep all characters unambiguously adult in both stated age and visual design; avoid school settings/uniforms in any cosmetic with suggestive framing; this single decision drives outcomes at Apple review (E4), Sony cert (E13), Australia (E18), and payment-processor review (E9).
- **Confidence:** High.

---

## 6. Mobile porting benchmarks — premium indie

### E20. Balatro mobile — the genre-defining benchmark
- **Claim:** Balatro (roguelike deckbuilder, premium $9.99, no IAP/ads): ~$1M gross in its first week on App Store + Google Play (launched Sept 26, 2024); $535,900 net in first five days (~71k downloads); $4.4M gross in two months (440k+ paid downloads, plus Apple Arcade availability); ~$21.3M cumulative mobile revenue and 3.1M+ downloads by mid-2026. PC/Steam gross was ~$17M at mobile launch (Oct 2024).
- **Source:** PocketGamer.biz (x2, AppMagic data); WNHub; Eurogamer; gamedev.net (AppMagic 2026 report)
- **URL:** https://www.pocketgamer.biz/balatro-nears-44m-on-mobile-amid-a-sudden-spending-surge/ ; https://www.pocketgamer.biz/unreal-engines-royalty-fee-reduction-balatro-makes-it-on-mobile-and-zenless-zone-zeros-revenue-week-in-views/ ; https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/ [^19^]
- **Date:** Oct–Nov 2024; Jul 2026
- **Excerpt:** "The game has generated almost $1 million from its first seven days on the App Store and Google Play… costing $9.99." / "Balatro has been the standout, with an estimated $21.3 million in mobile revenue and more than 3.1 million downloads." / "as the top-paid card game on the Google Play Store and number-one strategy game on the App Store."
- **Context:** Note: the lead's brief mentioned "$9M+ IAP" — verified figures are better: $1M week 1, $4.4M at 2 months, $21.3M lifetime mobile (all premium purchase revenue, not IAP; Apple Arcade deal revenue excluded/unknown). Mobile lifetime (~$21.3M) is in the same ballpark as — possibly exceeding — Steam gross (~$17M+ at Sep 2024, grown since): an exceptional ~1:1 mobile:PC ratio, driven by Game Awards virality. This is the ceiling case, not the median.
- **Confidence:** High.

### E21. Premium mobile is a real but small lane; ports growing fast off a tiny base
- **Claim:** Premium mobile releases rose 77% in 2025 to ~750 titles; PC/console→mobile ports went from 7 (2024) to 23 (2025) with port revenue up 44.6% YoY (~$7M in 2022 → ~$15M in 2025; ~$10.2M Jan–May 2026). Notable premium port earners besides Balatro: Slay the Spire ($9.99), Human Fall Flat, Dead Cells ($8.99), Ultimate Custom Night. Playdigious reports rising demand for premium ports.
- **Source:** gamedev.net / AppMagic premium-mobile report; cdkeyprices; papafa-jepe (AppMagic data + Playdigious quotes)
- **URL:** https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/ ; https://cdkeyprices.com/news/balatro-drives-77-surge-in-premium-mobile-game-releases [^20^]
- **Date:** July 2026
- **Excerpt:** "releases jumped 77% in 2025, reaching just under 750 titles… ports rose from 7 in 2024 to 23 in 2025… Other notable earners include Slay the Spire, Human Fall Flat, Dead Cells, and Ultimate Custom Night." / "revenue from mobile ports rose from around $7 million in 2022 to around $15 million in 2025."
- **Context:** Even at $15M/yr for the entire premium-port segment, Balatro is an extreme outlier. The realistic role of mobile for a premium indie deckbuilder: a secondary revenue tail (typically a small fraction of PC revenue absent a viral moment) that extends commercial life after PC/console success. Industry heuristic (GameDiscoverCo): "you really can't be charging more than $9.99 for a premium iOS/Android game, and anything over $4.99 needs to be a super impressive-looking game"; premium mobile makes sense as "a post-PC and console step for bigger hits."
- **Confidence:** High.

### E22. Store economics for a small developer (2026)
- **Claim:** Google Play: $25 one-time developer fee; 15% service fee on first $1M/yr (auto), 30% above; 2026 restructure adds a 5% billing fee in US/EEA/UK/JP/AU with 10%+5% for subscriptions and 20–25%+5% for other purchases above $1M (rollout June–Sept 2026). Apple: $99/yr; 15% under the Small Business Program (<$1M prior-year earnings), 30% standard. Alternative billing allowed on Google Play in some regions (−4 pts; and post-2026-settlement ability to skip Play Billing and the 5% billing fee); Apple external purchase links are US-storefront-only carve-outs (May 2025), with rejections reported when the same link UI ships to other regions.
- **Source:** dudelemon fee analysis; tms-outsource; splitmetrics; app-store-compliance GitHub
- **URL:** https://dudelemon.com/blog/app-store-vs-google-play-fees ; https://tms-outsource.com/blog/posts/google-play-store-fees/ [^21^]
- **Date:** Sept–Oct 2026
- **Excerpt:** "Google's Play Console service fees page now splits the fee in two… a service fee, plus '5% billing fee'… The rollout date is 30 June 2026 for the EEA, the UK and the US, and 30 September 2026 for Australia and Japan." / "Google charges $25 once. Apple charges $99 every year."
- **Context:** For a 1–3 person team under $1M/yr, effective take is ~85% on both stores. External-payment routing is legally possible in more places post-2025/2026 rulings but adds review risk (Apple per-region link rules) — relevant if adult cosmetics are sold via web shop rather than IAP.
- **Confidence:** High.

### E23. Mobile market context (2025–2026)
- **Claim:** Sensor Tower State of Gaming 2026: mobile IAP revenue $82B in 2025 (+1% — flat), 52B downloads across platforms; Steam premium revenue ~$11.7–12B (+13%, record year); PC/console grew double digits while mobile matured. Strategy was the only mobile genre growing in IAP, downloads, and playtime. Median indie Steam release: $1.5k–$5k lifetime revenue; top 10%: $50k–$5M first year. Staggered PC→PlayStation ports capture far fewer players (11% of total first-3-month players vs 39% when simultaneous).
- **Source:** Sensor Tower / PRNewswire; makeanapplike; InvestGame/Newzoo Global Games Market Report 2025
- **URL:** https://www.prnewswire.com/news-releases/sensor-tower-state-of-gaming-gaming-drove-94-billion-in-revenue-in-2025-downloads-reached-52-billion-302696303.html ; https://investgame.net/news/pdf/global-games-market-report-2025/ [^22^]
- **Date:** Feb 2026 / Sept 2025
- **Excerpt:** "Mobile game revenue rose 1% to $82 billion… For PC and Console games, revenue performance has seen double digit growth (+13%)." / "When indie and AA titles launch first on PC, and later PlayStation, they see significantly lower engagement on console (just 11% of total players recorded for the first 3 months across initial platform and port)."
- **Context:** Supports the PC-first plan. Caveat for later ports: staggered ports underperform simultaneous launches — schedule mobile/console ports while PC marketing momentum persists rather than years later.
- **Confidence:** High.

---

## SYNTHESIS

### A. Realistic mobile strategy options for SFW base + adult cosmetics

**Hard constraints established by evidence:**
- Neither Google Play nor the Apple App Store has any adult-content tier: "sexually gratifying" content (Google) and "overtly sexual" content (Apple 1.1.4) are banned outright; even *illustrated sexually suggestive poses* are named violations on Play (E1, E2).
- Anime art receives heightened, sometimes retroactive, scrutiny on iOS (Twinkle Star Knights, E4); Google Play can delist post-launch despite correct ratings and content warnings (DDLC, E5).
- Store metadata must be 4+-safe on Apple regardless of app rating (E2).
- Payment-processor pressure now reaches even Steam/itch.io adult content (E9) — adult cosmetics revenue needs processor-safe rails.

**Option 1 — SFW-only mobile SKU, adult cosmetics PC-only (RECOMMENDED, lowest risk).**
Ship a fully SFW premium app ($4.99–$9.99, the Balatro/Slay the Spire lane, E20–E21) on Google Play + App Store via free IARC ratings (E6, E16). Keep adult cosmetics exclusively in the PC build (Steam adult content settings / itch.io / direct). This is the Horizon Walker/Last Origin dual-build pattern (E8) minus its riskiest element (they still push suggestive art into store builds; you wouldn't). Costs: per-build content QA to guarantee zero NSFW leakage into store builds (E8), and self-discipline to keep store screenshots 4+-clean. Consider a free demo SKU with a full-unlock IAP, as Balatro planned.

**Option 2 — SFW store SKU + off-store unlock path (medium risk).**
Ship the SFW app on stores, sell the adult cosmetic pack via your own website/PWA, unlocked by account link rather than in-app code. Post-2025/2026 this is more legally feasible (Apple US external-link carve-out, Google alternative billing/post-settlement flexibility, E22), but Apple rejects per-region link mistakes and reviewers can treat hidden adult unlocks as 2.3.1 "hidden features" violations — a permanent-ban risk category. If attempted: no adult content or even references inside the app binary; unlock purely server-side. **Do not** market the unlock in-store. This option's risk profile worsened with Google's retroactive enforcement (E5) and Apple's retroactive art review (E4).

**Option 3 — Skip official mobile stores for the adult version: sideload/alt channels (supplementary only).**
Adult Android APK via your own site, itch.io, Nutaku (economics unverified, E11), or DLsite (broken international card rails since Apr 2024, E10). EU alternative iOS marketplaces don't content-review (only malware notarization, E12) but reach is tiny and revocation risk remains. Google's reported sideloading "cooling off" friction (E12) shrinks this further. Treat as a niche supplement, never the plan.

**Option 4 — No mobile adult content at all; mobile = marketing funnel (safest growth play).**
Mobile SFW premium app exists to widen the funnel for the PC version (where adult cosmetics monetize). Given the premium-port segment is ~$15M/yr total excluding outliers (E21), mobile's realistic role for a non-viral 1–3 person deckbuilder is tail revenue + wishlist funnel, not primary income.

**Cross-cutting design rule:** all characters unambiguously adult (stated and visual), no school settings/uniforms on any suggestive content, no gacha for adult cosmetics (odds-disclosure burden + gambling-regime exposure in Belgium/Netherlands/Korea + heightened "sexualized gacha" optics, E7). Sell cosmetics as direct-purchase DLC/IAP on PC.

### B. Ratings roadmap

**Phase 1 — PC launch (Steam/itch.io/GOG):**
- Steam: complete the Steam content survey honestly; flag adult content if cosmetics include nudity (keeps you in Steam's adult tier; note payment-processor rule risk, E9). No formal ESRB needed for Steam digital. Cost: $0 (beyond $100 Steam Direct).
- Decide early whether the adult build crosses into AO-equivalent territory (explicit sexual content). AO kills console/retail/Twitch forever (E17) — the evidence strongly suggests capping adult cosmetics at "partial nudity/suggestive" (M/PEGI 16–18 range) rather than explicit.

**Phase 2 — Mobile (Google Play + App Store):**
- Google Play: IARC questionnaire → instant free ESRB/PEGI/USK/ClassInd/ACB ratings (E6). With a genuinely SFW build plus fantasy violence, expect E10+–T / PEGI 7–12. Answer the Australia-relevant questions carefully; if the automated tool issues an Australian RC, appeal immediately — IARC auto-RCs are frequently reversed (Silent Hill f, Alice: Madness Returns; E18).
- Apple: Apple's own age-rating questionnaire in App Store Connect (12+/17+ tiers; new granular ratings since 2024). Keep metadata 4+-safe (E2). Budget review time for anime-art scrutiny (E4): submit with conservative key art, expect questions on character art.
- Cost: $0 ratings; $25 Google + $99/yr Apple accounts (E22).

**Phase 3 — Console (Switch first, PlayStation with caution):**
- Digital-only: IARC ratings accepted by Nintendo eShop, PlayStation Store, Microsoft Store — $0 (E15, E16). Physical would trigger ESRB Long Form $3,000 value tier + PEGI/CERO per-platform fees — skip physical (E16).
- Nintendo: free dev registration, dev kits few hundred $, Lotcheck 2–4 weeks + revision cycles; content ceiling: no topless/explicit (E14). Feasible for a SFW anime deckbuilder; Switch is demonstrably the friendliest console to anime fanservice (eroge migration from PlayStation, E13).
- PlayStation: legal entity required; free loaner dev kits; TRC cert 2–6 weeks; **content risk is the real gate** — Sony's unpublished anime-content standards have forced cuts even below rating-board thresholds (E13). Submit only if the game is fully SFW by Sony's de facto line.
- Timeline: 6–12 months for all three consoles with engine-native export; 4–8 weeks delay + ~15% rework per failed cert cycle (E15).
- Japan: digital console releases in Japan lean on IARC where accepted, but any Japanese physical/multiplatform release hits CERO's fee stack (~¥70k + ¥20k/platform for members, E16) — digital-only for Japan too.
- Australia/NZ: ride IARC; never seek AO-equivalent content anywhere, since Australia caps games at R18+ and RC is a total sales ban (E18).

**Sequencing rationale:** PC-first is validated by market data (PC/console growing +13% vs mobile +1%, E23) and by content freedom (Steam is the only mainstream storefront with an adult tier). Mobile 6–12 months post-PC (while marketing momentum persists — staggered ports capture only ~11% of launch-window engagement, E23). Console last, Switch-first, only with a locked SFW build that has already survived Apple/Google review — that review survival is itself the cheapest available stress test of console content compliance.

### C. Evidence gaps / unresolved
1. **Nutaku developer economics** — no citable sources found in 5 query attempts (E11). Follow up via Nutaku's partner portal or adult-dev communities.
2. **DLsite rev-share magnitude** — qualitative only; payment-rail damage is verified, fee percentage is not.
3. **Apple's exact internal anime-art standard** — knowable only through rejection precedents (E4); no public rubric exists.
4. **Google sideloading "cooling off" period** — single community source (E12); verify against official Google announcements before relying on the sideload channel.

---

## Citation index

[^1^]: https://support.google.com/googleplay/android-developer/answer/9878810?hl=en
[^2^]: https://developer.apple.com/app-store/review/guidelines/ ; https://www.apple.com/legal/app-store/transparency/2025/
[^3^]: https://scribehow.com/o/lraXhcTeQmOT1f8ec4GFHQ/page/Spicychat_AI_Review_2026_Latest_Updates_and_Alternatives__-Q0m15gTTdu8lu4LSSlK0w
[^4^]: https://tribune.com.pk/story/2577583/anime-game-hides-characters-after-apple-flags-artwork-as-potentially-offensive
[^5^]: https://gameinformer.com/2026/04/10/google-play-store-removes-doki-doki-literature-club-four-months-after-launch ; https://www.gamesindustry.biz/google-removes-doki-doki-literature-club-from-play-store
[^6^]: https://capgo.app/blog/app-store-age-ratings-guide/ ; https://esrb-wp.azurewebsites.net/blog/esrb-ratings-expand-to-mobile-via-new-global-rating-system/
[^7^]: https://shattered.io/loot-box-odds-disclosure-laws-2026/ ; https://www.ohsgaming.com/knowledge-base/social-casino-monetization-guide
[^8^]: https://boards.4chan.org/vmg/thread/1883443/horizon-walker
[^9^]: https://www.pcgamer.com/gaming-industry/itch-io-latest-in-platforms-pressured-by-credit-card-companies-as-well-as-activist-group-collective-shout-which-has-successfully-caught-an-award-winning-indie-and-more-in-the-crossfire/ ; https://www.gamedeveloper.com/business/the-igda-calls-wave-of-adult-game-delistings-a-form-of-creative-suppression- ; https://www.gamesmarket.global/adult-games-ftc-chairman-ferguson-writes-warning-letter-to-payment-providers/
[^10^]: https://automaton-media.com/en/news/dlsite-launches-experimental-service-for-playing-sfw-and-adult-doujin-pc-games-on-mobile-devices/ ; https://automaton-media.com/en/news/japanese-content-platform-dlsite-gets-its-own-official-credit-card-amidst-visa-and-mastercard-suspensions/ ; https://doujinbuyer.com/dlsite-payment-guide/
[^11^]: https://www.resetera.com/threads/google-has-removed-doki-doki-literature-club-from-the-google-play-store-due-to-its-depiction-of-sensitive-themes.1487383/ ; https://apple.gadgethacks.com/news/ai-porn-startup-sues-apple-over-app-store-rules-enforcement-gap/
[^12^]: https://www.businessinsider.com/sony-metoo-censorship-playstation-games-2019-4 ; https://automaton-media.com/en/news/upcoming-bishoujo-game-gets-particularly-heavy-censorship-in-japanese-playstation-release/
[^13^]: https://ricedigital.co.uk/adult-content-on-switch-is-risky/
[^14^]: https://generalistprogrammer.com/tutorials/nintendo-switch-game-development-complete-guide ; https://gamedo.live/news/how-to-port-indie-game-consoles-2026 ; https://zebonastic.substack.com/p/how-game-patches-are-created
[^15^]: https://en.wikipedia.org/wiki/Entertainment_Software_Rating_Board ; https://blog.oceanmedia.hr/post/how-to-get-an-esrb-rating-2026-console-guide ; https://automaton-media.com/en/news/getting-a-japanese-cero-age-rating-for-your-game-is-not-only-expensive-but-costs-extra-per-platform-giving-small-creators-a-very-hard-time/ ; https://www.juegostudio.com/blog/video-games-banned-in-australia
[^16^]: https://particlebit.wordpress.com/2016/04/13/esrb-ratings-ao-games/ ; https://www.esrb.org/faqs/
[^17^]: https://en.wikipedia.org/wiki/Australian_Classification_Board ; https://www.refused-classification.com/ ; https://famiboards.com/threads/silent-hill-f-banned-in-australia-due-to-being-refused-classification-by-acb-through-iarc.12963/
[^18^]: https://capgo.app/blog/app-store-age-ratings-guide/ ; http://www.melonfarmers.co.uk/thread00450_western_censorship_of_japanese_games.htm
[^19^]: https://www.pocketgamer.biz/balatro-nears-44m-on-mobile-amid-a-sudden-spending-surge/ ; https://www.pocketgamer.biz/unreal-engines-royalty-fee-reduction-balatro-makes-it-on-mobile-and-zenless-zone-zeros-revenue-week-in-views/ ; https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/
[^20^]: https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/ ; https://cdkeyprices.com/news/balatro-drives-77-surge-in-premium-mobile-game-releases
[^21^]: https://dudelemon.com/blog/app-store-vs-google-play-fees ; https://tms-outsource.com/blog/posts/google-play-store-fees/
[^22^]: https://www.prnewswire.com/news-releases/sensor-tower-state-of-gaming-gaming-drove-94-billion-in-revenue-in-2025-downloads-reached-52-billion-302696303.html ; https://investgame.net/news/pdf/global-games-market-report-2025/
