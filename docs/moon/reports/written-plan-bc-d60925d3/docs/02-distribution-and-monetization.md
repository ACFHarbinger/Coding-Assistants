# 02 — Distribution, monetization and the SFW/adult split

Data date: 2026-10-10. Sources: [08](08-sources.md). This is planning research, not legal advice;
have a lawyer review the adult-content and entity structure before launch.

## 1. Platform matrix

### 1.1 PC storefronts

| Platform | Cut | Adult policy (Oct 2026) | Role in plan |
| --- | --- | --- | --- |
| **Steam** | 30% (25% above $10M, 20% above $50M) + $100/app | Adult Only sexual content allowed with content survey + age gate, **except** "content that may violate the rules of payment processors/card networks/banks" (rule added July 2025; delistings followed, concentrated on incest/non-consent/apparent-minor themes). Live-generated AI adult content is prohibited. | Primary. SFW build; adult layer via off-site patch or separate AO app (see §3) |
| **itch.io** | Creator-chosen (default 10%) | Deindexed all adult content July 2025; free adult games partially reindexed; paid adult via Stripe suspended; seeking an adult-friendly processor | Demo hosting, dev-log community, jam builds. Not an adult revenue channel today |
| **GOG** | 30% | Hosts adult games and ran the "FreedomToBuy" campaign; Kagura ships adult patches as free DLC there | Secondary PC channel at 1.0; DRM-free audience overlaps with this genre |
| **Epic Games Store** | 12% | Allows mature content; no AO sexual content | Optional at 1.0; low discovery for indies |
| **DLsite** (Japan, international storefront) | ~30–40% depending on tier; monthly payouts; overseas remittance via approved service + withholding tax | No Visa/Mastercard/Amex since Apr 2024 (JCB, points, konbini, Minna no Ginko — JP only). AI use must be declared: "AI-generated" works go to a segregated AI floor (off the main new-release/ranking surfaces); "partial AI use" (e.g. backgrounds) stays on the normal floor | Secondary adult channel for the full edition; also the Japanese market door. Your art pipeline must qualify as "partial AI use" at most — another reason the artist-directed approach matters |
| **FANZA** (DMM) | Similar | Japan-centric; larger top-100 spikes during festivals | Optional; requires Japanese entity/partner in practice |
| **Nutaku / Johren / Kagura / JAST / MangaGamer** | Publisher or platform deals | Adult-native | Options for the adult edition if you want a partner who handles patches, payments and JP/EN localisation. Kagura's model: SFW Steam build + free patch from their site; full content on their own store |
| **Own store** (e.g. itch-style self-host, Paddle/FastSpring are *not* adult-friendly; use an adult-tolerant PSP: CCBill, Epoch, Segpay, Verotel; crypto as fallback) | PSP fees 8–15% | You set policy; you carry age-assurance obligations | Hosts the adult patch; sells the full edition; owns the mailing list |

### 1.2 Mobile

| Channel | Adult | Notes |
| --- | --- | --- |
| Apple App Store ($99/yr) | No. 1.1.4 bans "overtly sexual or pornographic material"; non-explicit sexual content/nudity only at 17+/18+; metadata must be 4+ clean | Premium $9.99 port of the SFW build; controller + touch; iOS uploads require Xcode 26 / iOS 26 SDK since Apr 28 2026 (Mac or cloud build service) |
| Google Play ($25 once) | No. Prohibits sexually suggestive poses, nudity, sex acts | Same SFW port |
| Apple Arcade / Google Play Pass | No | Pitch after PC traction; Balatro's Arcade deal is the template |
| Netflix Games | No | Pivoting to TV/cloud party games; low fit |
| Nutaku Android store / direct APK | Yes | Only path for adult cosmetics on mobile; small; post-1.0 if ever |

### 1.3 Consoles (post-1.0, via porting partner)

Switch 2, PlayStation and Xbox are proven for this genre (StS, Balatro, Monster Train). Nintendo
and Sony allow M/CERO Z content but not AO; consoles are SFW-only. Budget a porting house or
publisher; Godot console exports go through W4 Games or similar partners.

## 2. Pricing & revenue model

- **Core game:** premium, no IAP in the core. $14.99–$19.99 at EA, $19.99–$24.99 at 1.0.
  Launch discount 10%; participate in Steam seasonal sales from the second one onward.
- **Supporter / cosmetic DLC (SFW):** $2.99–$4.99 outfit packs, soundtrack, artbook (the artbook
  doubles as proof-of-process for the AI-assisted narrative). StS2's two-game bundle shows the
  power of bundling; plan a soundtrack+artbook+game bundle.
- **Adult layer:** either (a) free patch to drive goodwill and DLsite/own-store sales of the full
  edition, or (b) paid "18+ Cosmetic Pack" sold only on adult-tolerant channels. Recommended:
  free patch at EA (audience building), paid pack with new content at 1.0 on own store/DLsite.
- **Expansion:** one paid expansion ~9–12 months after 1.0 (new character + act), Monster Train
  2's playbook. Expansions re-spike the base game.
- **Mobile:** $9.99 premium, no IAP; cosmetic DLC via IAP only if it is trivial to maintain.
- **No gacha, no loot boxes.** Cosmetic unlocks come from play (see [04](04-ml-and-optimization-opportunities.md) §6 for pacing optimisation). This avoids gambling classification (Belgium, Netherlands, Japan's kompu gacha rules, UK loot-box guidance, several US state bills) and keeps subscriptions/Arcade possible.

## 3. The SFW/adult split: how to actually ship it

### 3.1 Content policy (write it down before producing any asset)

- Adult content is **cosmetic only**: alternate outfits with "coverage levels", gallery CGs
  unlocked by achievements, optional voice lines. No gameplay advantage, no gating of
  progression. If every adult channel vanished tomorrow, the game is unchanged.
- **Excluded themes** (these are what triggered the 2025–2026 purges and are on the processors'
  prohibited lists): non-consent, incest/step-family framing, characters who could be read as
  minors (design all characters as unambiguously adult in body proportion, face and in-fiction
  age — "she's 1,000 years old" does not pass processor review), bestiality/animal-like
  characters in sexual contexts, hypnosis/mind-control, violence combined with sex, real-person
  likenesses. Also avoid tags/metadata with those words anywhere, since enforcement is
  increasingly metadata-driven (pixivFANBOX, SubscribeStar).
- **Three tiers of assets**: `sfw` (ships everywhere, mobile-safe, store-page-safe),
  `suggestive` (ships on PC SFW build; swimsuit/fan-service level; still passes Steam's
  "Some Nudity or Sexual Content" survey without the AO flag; kept out of mobile builds),
  `adult` (patch/full edition only; never on Steam servers; never in screenshots or trailers).

### 3.2 Technical delivery

- `content_rating` is a **build flag and a runtime entitlement**: the asset pipeline exports
  three packs; the game loads the highest pack present and licensed. Mobile builds are compiled
  without `suggestive`/`adult` directories at all.
- Steam SFW build looks for an `adult_pack.pck` in the user data directory (installed by the
  patch); the patch is downloaded from your site behind an age gate. Do not link, mention or
  screenshot the patch on the Steam page or in Steam community posts (this is where developers
  get burned). GOG allows it as free DLC.
- DLsite/own-store "Complete Edition" bundles the pack.
- Keep Steam achievements/cloud saves identical across builds so players can move between them.

### 3.3 Entity, banking and payments

- **Separate legal entity and bank account for adult revenue**, distinct from the Steam/mobile
  entity. 2026 Japanese cases show banks freezing *all* payouts (including all-ages Steam revenue)
  once an account is flagged. Choose a bank known to accept adult-adjacent merchants; expect
  automated AML screening to be the trigger, not a moral review.
- Payment service providers for the own store: adult-tolerant PSPs (CCBill, Epoch, Segpay,
  Verotel); keep crypto as a fallback; expect 8–15% fees and chargeback discipline requirements.
  Stripe, PayPal, Paddle and most "indie-friendly" processors prohibit adult content.
- Community funding: Patreon is restrictive; SubscribeStar tightened fictional-content rules in
  March 2026 and partially reversed; pixivFANBOX is enforcing via tags. Use these for **SFW
  dev-log and early-access perks**, never as the adult distribution channel.

### 3.4 Age assurance and regulation

- **UK Online Safety Act**: children's safety duties in force since 25 July 2025; services that
  allow pornographic content must use "highly effective age assurance" (self-declaration does
  not count). Ofcom lists photo-ID matching, facial age estimation and reusable digital ID as
  acceptable; payment-card checks alone are not. Under-16 restrictions for social features
  expected spring 2027. Practical options for your own store: integrate an age-assurance vendor
  (Yoti, VerifyMy, k-ID, Persona) for UK/EU/Australia visitors, or geo-block the adult patch in
  those regions. Steam handles its own age gate for Steam-hosted content.
- **US**: 27 states have age-verification laws aimed at adult content sites (e.g. Ohio requires
  ID or transactional-data verification; Wyoming similar). If your own store hosts adult material,
  it is in scope in those states. Same vendor/geo approach.
- **EU DSA** and the **EU AI Act Art. 50** (transparency, applicable 2 Aug 2026 with deferrals
  to Dec 2026/Feb 2027 for existing systems): marking of AI-generated content. Your generation
  tooling should embed machine-readable markers (Krita AI Diffusion's cloud service already does
  for EU users; for local use, add C2PA/IPTC metadata in your export step) and your store page
  carries the Steam disclosure. See [05](05-ai-assisted-art-pipeline.md) §8.
- **Steam content survey**: disclose "Some Nudity or Sexual Content" for the suggestive tier;
  the SFW build must not be AO. Fill the AI section accurately: pre-generated AI assistance,
  described in one paragraph; no live generation.

## 4. Marketing & launch sequence (platform view)

1. **Steam page live** the day you have 10 screenshots and a 30-second loop you are proud of
   (expect this at the end of the vertical slice). Tags: Roguelike Deckbuilder, Card Battler,
   Anime, Singleplayer, Female Protagonist (if applicable), Deckbuilding, Turn-Based, 2D.
2. **Dev-log cadence**: weekly short video (sketch → render → in-game) on YouTube Shorts/TikTok/
   Bilibili + X/Bluesky; monthly long-form. Your process *is* the content: the public learning
   journey from programmer to artist is a story people follow.
3. **Demo** on Steam before Next Fest; shadow-dropping a demo during the fest underperforms.
   Enter Next Fest with ≥5k wishlists (median gain for the 1k–10k band: ~1,000; for 10k–99k:
   ~5,200).
4. **Streamers/press**: send keys to deckbuilder-genre streamers (they are the discovery engine
   for this genre) 2 weeks pre-EA; Keymailer/Lurkit; Chinese Bilibili creators matter as much as
   Twitch.
5. **Early Access** at ≥15k wishlists with 3 characters, 3 acts, daily seed, Workshop. EA has a
   slightly better success rate in this genre than full release.
6. **1.0** with 4–5 characters, ascension system, localisation complete, mod docs, soundtrack.
7. **Mobile** 3–9 months after 1.0 if PC ≥ ~50k units; pitch Apple Arcade with PC metrics.
8. **Consoles** via partner if 1.0 ≥ ~100k units.

## 5. Decision summary

- **Primary:** Steam (SFW + off-site adult patch), own store (adult full edition), GOG at 1.0.
- **Secondary adult:** DLsite (ensure "partial AI use" classification), optionally a Kagura/JAST/
  Nutaku partnership for the complete edition if you do not want to run payments yourself.
- **Mobile:** SFW premium, iOS + Android, post-1.0; Apple Arcade pitch.
- **Avoid:** adult content on any Patreon-class platform; gacha; F2P.
