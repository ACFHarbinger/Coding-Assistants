# Steam adult DLC and patch research

Research date: 2026-11-18 (Europe/Lisbon).

This document records findings on how adult DLC and off-Steam 18+ patches work on Steam, written for Project-Rogue-Play planning. The project is an adult anime roguelike deckbuilder planned as a T1 Steam release with T2 unlocked later. Findings are based on official Steamworks documentation fetched on 18 November 2026, Valve and itch.io statements from 2025, SteamDB records for live titles, and publisher patch sites. Every factual claim is sourced. Inferences are labelled as such.

The recommended path below is a planning guideline, not a project requirement. Chat decisions can supersede it.

## Contents

- [Summary](#summary)
- [Headline findings](#headline-findings)
- [Steam documentation on adult content and DLC](#steam-documentation-on-adult-content-and-dlc)
- [Outside patches and store-page linking](#outside-patches-and-store-page-linking)
- [Example games](#example-games)
- [Payment-processor risk](#payment-processor-risk)
- [Options compared](#options-compared)
- [Recommendation](#recommendation)
- [Uncertainties and gaps](#uncertainties-and-gaps)
- [Sources](#sources)

## Summary

A T1 Steam base with a separate T2 Steam DLC is a proven, still-working model, including for titles released after the July 2025 payment-processor removals. Adult DLC does not appear to change the base game's own content descriptors, but the DLC itself is often unavailable in China, Germany, and Saudi Arabia. An off-Steam uncensored build is still the practical backup. Payment-processor pressure is a standing risk, not a fully resolved, temporary episode.

## Headline findings

Steam still accepts adult-only sexual content when it is accurately disclosed, age-gated, and reviewed. Steam's official onboarding documentation, last confirmed on this research date, also forbids content that may violate the standards of Steam's payment processors, card networks, banks, or internet providers, "in particular, certain kinds of adult only content." That clause was added in mid-July 2025 and remains in the public docs.

A less explicit base game can sell a separate Adult Only Sexual Content DLC. Crush Crush and Zerowake GATES show the pattern in SteamDB: the base app is tagged with some nudity or sexual content and general mature content, while the DLC carries the Adult Only Sexual Content descriptor. Zerowake's free 18+ DLC shipped on 12 January 2026, after the 2025 removals, so the model is not only a pre-2025 leftover.

The DLC does not appear to rewrite the base game's own descriptors. It does, however, have its own store page, review path, and region limits. In SteamDB, the Adult Only DLC for Crush Crush, House Party, Sabbat of the Witch, Zerowake GATES, and Monstrous Lovers is marked unavailable in China, Germany, and Saudi Arabia. The matching base games did not show that same country restriction in the records reviewed here.

An external 18+ patch is still common among anime visual-novel publishers, especially Kagura Games and, for older titles, NekoNyan. Steam's public documentation does not spell out a dedicated "external patch" policy. In practice, official store descriptions cannot contain arbitrary website links, games cannot send players to a non-Steam Wallet store, and a 2017 Valve communication told developers not to post uncensored-patch information or links on Steam itself.

## Steam documentation on adult content and DLC

Before a store page and build can be reviewed, the developer completes Steam's Content Survey. The Mature Content section determines how the product appears against each customer's store preferences, including Adult Only Sexual Content. Valve requires honest disclosure of all adult content uploaded in the builds, even if that content is locked or not presented in the product. Completing the survey does not by itself make a product allowable; it still has to meet Steam's published content standards.

That disclosure requirement matters for a T1-plus-patch plan. If T2 assets are packed into the base-game depot and merely hidden until an external file or unlock flag is applied, the survey still requires those assets to be declared. The safer technical split, supported by Steam's DLC depot docs, is to keep T2 files in a DLC depot that only owners of the DLC download.

For titles that mark Adult Only Sexual Content, both the store page and the product build must be finished and submitted before the store page can be marked ready for release. Adult-content reviews can take longer than the typical 3 to 5 business days. Valve also evaluates pre-generated AI content that ships with the game, and it currently will not ship live-generated Adult Only Sexual Content during gameplay. Pre-generated AI art is allowed if it otherwise meets Steam's published standards, but it must be described in the survey.

DLC is a separate application with its own App ID, linked to the base game, and it can be free or paid. It gets its own store presence. Official Steamworks pages reviewed for this research do not include a one-line FAQ that says "DLC has its own Content Survey," but that is the strong inference from DLC being its own app with its own store page, from the adult-content review process applying to any title marked Adult Only Sexual Content, and from live examples where the DLC carries Adult Only descriptors that the base game does not.

Customers who have not enabled Adult Only Sexual Content in Store Preferences will not see those products in normal browsing and recommendations. Visiting a direct link can still show a content-preference warning. Regional rating boards and age-gates can add another interstitial. Germany has required a valid age rating, from USK or from Valve's self-rating process, for store visibility since 15 November 2024. That Germany requirement is about missing ratings, not a published list of banned sexual content. The CN, DE, and SA blocks on Adult Only DLC are observed in SteamDB, not in a public Steamworks country table.

The public review-process guide still says that once a game is approved, the developer can update it at any time without another review. That general statement sits next to more recent reviewer guidance reported by adult-game developers. In September 2025, PC Gamer reported that Crimson Delight was told during review that new adult content could no longer be added in ordinary post-launch updates and had to ship as DLC. In October 2025, TheGamer reported a Steam representative saying there is no blanket ban on adult games in Early Access, while other developers said they had been refused. A cautious reading is to treat Early Access and post-launch adult updates as case-by-case, rather than assuming an ordinary depot update can quietly add T2 material.

**Guideline: keep T2 files out of the base build.** The Content Survey requires disclosure of all adult content uploaded in the builds, even if it is inaccessible. A T1 store page with T2 already sitting in the main depot is a review risk. The recommended approach is to put T2 in a separate DLC depot, or keep it entirely off Steam.

## Outside patches and store-page linking

Steam store descriptions cannot include links to other websites, including social pages. Developers are supposed to use the dedicated website and social-media fields in the store editor instead. The review-process docs also say a product must use Steam Wallet for in-game transactions and cannot link to other store pages that do not offer Steam Wallet. The practical implication is that a Steam build is a poor place to sell or deep-link an off-platform paid patch from inside the game.

On 31 October 2017, Polygon reported that Valve had told Galaxy Girls developer Dharker Studio it no longer allowed any information or links to uncensored patches on Steam, including official discussions. Lupiesoft gave players a similar answer for Mutiny!! Both studios moved install instructions to their own websites. No later public Steamworks page found in this research restates that 2017 instruction in so many words, but publisher practice has not really changed: patch instructions live on the official site, not on the Steam store page.

That is still a widely used path in the anime visual-novel market. Kagura Games maintains a large official patch catalog at [kaguragames.com/patch](https://www.kaguragames.com/patch/), including The Imperial Gatekeeper. NekoNyan runs [patches.nekonyansoft.com](https://patches.nekonyansoft.com/) for Steam-version 18+ patches and also sells complete uncensored editions through other storefronts such as JAST. More recently, NekoNyan has also put many of those 18+ patches on Steam as DLC, while still offering a site download of the same patch. JAST documents how to apply an extra-content patch to a Steam install, which is the usual "buy cheaper on Steam, restore content from the publisher" path.

Comparable hosts for off-Steam adult builds or patches include the publisher's own site, specialist stores such as JAST, MangaGamer, and DLsite, and, with more friction since 2025, itch.io. Patreon, SubscribeStar, and Pixiv Fanbox are used by some creators, but each has its own adult-content and payments policy; they should be checked at the time of use rather than treated as equivalent to a storefront sale.

## Example games

The table below is a sample of comparable adult or adult-optional games, not a complete market survey. Steam store pages for Adult Only products may be hidden until the Adult Only Sexual Content preference is enabled. SteamDB links are included because they expose descriptors and country restrictions without that store filter.

| Game | Model | Notes | Links |
| --- | --- | --- | --- |
| Crush Crush | Paid Steam DLC | Base game descriptors are some nudity or sexual content and general mature content, not Adult Only. The $6.99 18+ Naughty DLC, released 26 September 2018, adds Adult Only Sexual Content. SteamDB lists the DLC as restricted in China, Germany, and Saudi Arabia. The DLC and base game were still listed as of November 2026. | [DLC store](https://store.steampowered.com/app/948680/Crush_Crush_18_Naughty_DLC/); [SteamDB base (459820)](https://steamdb.info/app/459820/); [SteamDB DLC (948680)](https://steamdb.info/app/948680/) |
| House Party | Paid Steam DLC | 3D, not anime, but the structure is the same. Eek! Games split a Mature base game from an Adult Only Explicit Content Add-On, now $4.99, and said in 2021 that more explicit material would live in the DLC. SteamDB lists the DLC as restricted in China, Germany, and Saudi Arabia. | [DLC store](https://store.steampowered.com/app/944540/House_Party__Explicit_Content_AddOn/); [SteamDB DLC (944540)](https://steamdb.info/app/944540/); [2021 Steam news post](https://store.steampowered.com/news/posts/?feed=steam_community_announcements&appids=611790&enddate=1636398206) |
| Sabbat of the Witch | Free Steam DLC, also offered off-Steam | NekoNyan's free 18+ Adult Only Patch, released 26 October 2018, restores cut scenes and dialogue. SteamDB lists Adult Only descriptors and the same CN, DE, and SA restriction. NekoNyan also lists the patch on its own patch portal. | [DLC store](https://store.steampowered.com/app/967420/Sabbat_of_the_Witch__18_Adult_Only_Patch/); [SteamDB DLC (967420)](https://steamdb.info/app/967420/); [NekoNyan patch portal](https://patches.nekonyansoft.com/) |
| Zerowake GATES | Free Steam DLC, after the 2025 removals | Base game released 26 November 2025 with some nudity or sexual content and general mature content, not Adult Only. Free 18+ Adult Only Content DLC released 12 January 2026. SteamDB lists the DLC as restricted in China, Germany, and Saudi Arabia. Useful evidence that the T1-base-plus-T2-DLC model still ships after July 2025. | [DLC store](https://store.steampowered.com/app/4261200/); [SteamDB base (3709790)](https://steamdb.info/app/3709790/); [SteamDB DLC (4261200)](https://steamdb.info/app/4261200/) |
| Monstrous Lovers | Free Steam DLC | Late Night Adult DLC, released 24 February 2023, is a free Adult Only add-on. SteamDB again lists CN, DE, and SA as restricted countries. The developer has also posted an NSFW patch page on itch.io, which is a hybrid backup rather than the primary Steam path. | Store app [1596820](https://store.steampowered.com/app/1596820/Monstrous_Lovers); [SteamDB DLC (2317970)](https://steamdb.info/app/2317970/) |
| The Imperial Gatekeeper and the Kagura catalog | External publisher patch | The Steam version ships without the explicit scenes. Kagura Games hosts the uncensored patch on its own site, with a large catalog of similar Steam-version patches. This is the standard Kagura approach rather than a one-off. | [Kagura patch index](https://www.kaguragames.com/patch/) (Imperial Gatekeeper is listed there) |
| Aokana and other NekoNyan titles | External patch, with many later titles also on Steam DLC | NekoNyan's portal still offers Steam-only 18+ downloads, including Aokana Perfect Edition. The same portal now also points many newer patches, such as Making*Lovers: First Blush, to Steam DLC pages, while keeping a site download. That is a useful hybrid: official Steam DLC plus an off-store copy of the patch. | [patches.nekonyansoft.com](https://patches.nekonyansoft.com/) |
| Being a DIK Season 1 | Adult content in the Steam base game | Secondary reviews and patch databases describe the Steam release as already including the adult content, with no separate uncensor patch required. This is the other established Steam path: ship T2 as the base product, accept Adult Only visibility, and complete the adult review up front. | Store app [1126320](https://store.steampowered.com/app/1126320/Being_a_DIK__Season_1/) |

No evidence was found, in the sources reviewed here, that these specific titles were among the mid-July 2025 retirements. The titles that were removed were described in contemporary reporting as a subset of adult games that payment processors flagged, not as all adult games on Steam.

## Payment-processor risk

On 16 July 2025, Valve added a fifteenth item to the public "What you shouldn't publish on Steam" list: content that may violate the standards of Steam's payment processors and related card networks and banks, or internet network providers, in particular certain kinds of adult only content. That wording is still on the official onboarding page as of 18 November 2026.

> We were recently notified that certain games on Steam may violate the rules and standards set forth by our payment processors and their related card networks and banks. As a result, we are retiring those games from being sold on the Steam Store, because loss of payment methods would prevent customers from being able to purchase other titles and game content on Steam. We are directly notifying developers of these games, and issuing app credits should they have another game they'd like to distribute on Steam in the future.
>
> — Valve statement, reported 18 July 2025 by GamesRadar, citing GamingOnLinux and Rock Paper Shotgun

GamesRadar, on 18 July 2025, said SteamDB already showed more than 100 games marked retired in two days, many of them adult-only, and that the process was still ongoing. Later coverage used higher counts. This research did not independently recount the retired catalog, so the precise total should be treated as reported rather than audited here. The important point is narrower: Valve retired a subset of titles to protect payment methods for the rest of the store. General adult games were not removed as a class, and many remain for sale.

itch.io's response was broader because it is an open upload platform. On 24 July 2025 it deindexed all adult NSFW content from browse and search after payment-processor scrutiny. On 31 July 2025 it began reindexing free adult NSFW pages that had payments disabled, and said paid content would return slowly. In the same post, itch.io published Stripe's explanation: Stripe could not support sexually explicit content, defined as content designed for sexual gratification, because of restrictions from its banking partners, even though card networks generally support adult content with the appropriate registrations. itch.io also suspended Stripe checkout on adult NSFW pages. PayPal remained a partner under discussion at that time. As of mid-October 2026, itch.io's public indexing update did not announce a full return of paid adult discovery, and later community comments still described paid NSFW pages as hard to find. The conservative reading is that free adult pages can be discovered again, while paid adult discovery on itch.io was still limited in late 2026.

Mastercard, in a July 2025 statement reported by CBC Radio, said it had not evaluated any game or required restrictions on game-creator sites, that its network allows lawful purchases, and that merchants must have controls so cards cannot be used for unlawful purchases, including illegal adult content. Visa did not, in the sources reviewed here, issue a comparably detailed public game-by-game statement. The practical constraint sits with processors and acquiring banks as well as with the card networks.

Adult games remain visible on Steam for customers who enable the relevant preference, and they still go on sale. The August 2026 "Steamy NSFW Event" (reported as running 11 to 25 August 2026) was a curator-run promotion, not clearly a Valve-branded official festival. Publisher-run events such as Adult Games Week have also featured adult catalogs. Those events support the observation that adult games are still sellable on Steam; they do not mean the July 2025 onboarding clause has been withdrawn.

For direct sales off Steam, specialist adult storefronts already have payment relationships that general indie tools often lack. DLsite and similar Japanese stores process cards and local methods through their own payment agencies. JAST and MangaGamer sell complete uncensored builds from their own sites. High-risk adult merchant processors commonly cited in industry guides include CCBill, Epoch, and Segpay; crypto gateways such as NOWPayments are sometimes used as a supplement. Stripe, by its July 2025 statement to itch.io, is not a fit for sexually explicit product pages. PayPal's adult policies are also restrictive and should be read in their current form before use. Any direct-sales plan needs a processor that will accept the actual product, plus a refund and chargeback process, rather than a general-purpose SaaS payments account.

## Options compared

| Option | How it works | Visibility | Player experience | Main trade-offs |
| --- | --- | --- | --- | --- |
| T2 as the Steam base game | The Steam build and store page are Adult Only Sexual Content from day one. | Hidden from customers who have not enabled the Adult Only preference. May be unavailable in some regions. | One purchase, no patch, Steam updates and refunds work normally. | Simplest technically, but the whole product lives behind the Adult Only filter and is fully exposed to Steam and payment-processor review. |
| T1 Steam base plus T2 Steam DLC | Base game stays within a non-Adult-Only mature disclosure. T2 files live in a separate DLC depot, free or paid. The DLC gets its own survey, store page, and review. | The base game can stay visible to a wider audience. The DLC is preference-gated and, in current SteamDB examples, blocked in China, Germany, and Saudi Arabia. | Players who want T2 buy or claim the DLC in Steam. Updates and ownership checks are native. | Best official Steam path for the stated plan. Extra review time for the DLC. New adult material may need further DLC rather than ordinary updates. Steam takes its normal cut. |
| T1 Steam base plus a free external patch | Steam ships the T1 or censored build. The 18+ patch is hosted on the studio site or another store. | The Steam page can stay more visible, provided T2 assets are not sitting in the base depot. | Players must find and install the patch themselves. Steam updates can break it. No Steam refund or official support path for the patch. | Common in anime visual novels. Store descriptions cannot link out, and the game cannot send users to a non-Steam Wallet store. A 2017 Valve message told devs not to advertise the patch on Steam. Future T2 additions may also collide with the 2025 reviewer guidance that new adult content should ship as DLC, if those files later need to live on Steam. |
| Hybrid: Steam DLC plus a complete off-Steam uncensored build | Ship the official T2 DLC on Steam, and also sell or give a full uncensored build on the studio site or a specialist storefront. | Steam customers get the convenient path. Players in blocked regions, or players who want a DRM-free copy, can buy off-store. | Two products to maintain, with version-matching between the Steam DLC and the standalone build. | Most resilient against store or payment-policy changes. NekoNyan already offers Steam DLC and a site download of the same patch. A recommended practice is not to deep-link the off-store purchase from the Steam client or store description. |

## Recommendation

For this project, the strongest default guideline is a T1 Steam base game plus a separate T2 Steam DLC, with T2 assets kept out of the base depot. That matches how Crush Crush, House Party, Sabbat of the Witch, Monstrous Lovers, and the post-2025 Zerowake GATES release are set up. It also matches the reviewer guidance reported in 2025 that new adult content should ship as DLC. The DLC can be free, which is how several anime and visual-novel patches work, or paid, which is how Crush Crush and House Party work.

In parallel, a complete uncensored build can be kept for the official site and, if useful, a specialist storefront such as DLsite, JAST, or another adult-capable store. That is the recommended backup if a region blocks the DLC, if Steam review of a later T2 update is delayed, or if payment-processor policies tighten again. A practical guideline is to point the Steam website field at the official site, and keep patch or off-store purchase instructions on that site, rather than in the Steam description, official Steam discussions, or in-game store links.

The July 2025 removals are better treated as unfinished business than as a closed episode. Adult games are still sold and promoted on Steam, which supports the view that a well-labelled adult title can remain listed. The payment-processor clause is still in Steam's official onboarding documentation, itch.io's paid adult market was still constrained in late 2026, and Valve has already shown it will retire titles rather than lose card processing for the rest of the store. Accurate labelling, a clean T1 and T2 split, and an off-Steam copy of the full game are the practical protections available to a small studio.

**Why this path fits the plan**

- A T1 base can stay visible to more Steam customers while T2 remains optional and age-gated.
- Steam DLC gives players a one-click, auto-updating, refundable T2 path, and ownership can be checked with the Steamworks API.
- The model is documented by live games, including at least one released after July 2025.
- An off-Steam uncensored build covers regions where Adult Only DLC is blocked and reduces single-storefront risk.

**What to budget for**

- Adult DLC review can take longer than a normal update, and later T2 additions may need more DLC rather than a quiet patch.
- Adult Only DLC is often unavailable in China, Germany, and Saudi Arabia, so some owners of the base game will not see the official T2 add-on.
- Steam store pages and the game client are the wrong place to promote an off-store patch or paid upgrade.
- Payment-processor policies can still reach both the base game and the DLC; an off-Steam copy is a backup, not a shield for the Steam listing.

## Uncertainties and gaps

The following points were not established by a single official FAQ sentence, or have changed recently enough that they may move again.

| Question | Best current reading | Confidence |
| --- | --- | --- |
| Does adult DLC change the base game's rating? | In SteamDB, the base game keeps its own descriptors; the DLC has a separate Adult Only tag. SteamDB also shows a combined "including DLC" descriptor list, which should not be confused with the base game's own tags. | High, from live data; not a Valve FAQ line |
| Must new post-launch T2 content be DLC? | Public docs still say approved games can be updated freely. Adult-game developers and at least one reported Steam reply in 2025 said new adult content must be DLC. Plan for DLC, and confirm with the reviewer. | Medium |
| Can Early Access be used for an adult or T1-plus-T2 title? | Valve has said there is no blanket ban and that reviews are case by case. Other developers reported refusals in 2025. Early Access is uncertain for this product until Steam gives a direct answer. | Low to medium |
| Can the Steam page mention an external 18+ patch? | Descriptions cannot contain website links. A 2017 Valve message told developers not to post patch info or links on Steam. No 2026 Steamworks page found here restates that wording. | Medium |
| Is the $100 Steam Direct fee also charged for DLC? | Official docs say the fee is for each new app you wish to distribute. They do not clearly exempt linked DLC. Community reports say DLC does not need a second fee. Confirm in Steamworks before budgeting. | Low |
| Are China, Germany, and Saudi Arabia official Adult Only DLC blocks? | The same three-country restriction appears on multiple Adult Only DLC apps in SteamDB. It is not documented in the Steamworks pages reviewed here. | High as an observation; medium as policy |
| Has itch.io fully restored paid adult sales discovery? | Free adult pages were reindexed on 31 July 2025. Paid content was promised to return slowly. No official "paid NSFW is fully indexed again" notice was found through mid-November 2026. | Medium, and still in flux |

## Sources

Dates below are publication or last-checked dates. Steamworks and SteamDB pages were fetched on 18 November 2026, Europe/Lisbon.

1. [Steamworks Onboarding, including the current onboarding standards and the payment-processor clause](https://partner.steamgames.com/doc/gettingstarted/onboarding) — partner.steamgames.com, fetched 18 Nov 2026
2. [Steamworks Content Survey, including locked-content disclosure and live-generated AI adult content](https://partner.steamgames.com/doc/gettingstarted/contentsurvey) — partner.steamgames.com, fetched 18 Nov 2026
3. [Steamworks Review Process, including adult-content store page and build review](https://partner.steamgames.com/doc/store/review_process) — partner.steamgames.com, fetched 18 Nov 2026
4. [Steamworks Store Page, including the no-links-in-description requirement](https://partner.steamgames.com/doc/store/page) — partner.steamgames.com, fetched 18 Nov 2026
5. [Steamworks Downloadable Content, including separate depots for owned content](https://partner.steamgames.com/doc/store/application/dlc) — partner.steamgames.com, fetched 18 Nov 2026
6. [Steamworks Applications, on DLC as a linked app with its own App ID](https://partner.steamgames.com/doc/store/application) — partner.steamgames.com, fetched 18 Nov 2026
7. [Steamworks Content Warning Screens / age-gates](https://partner.steamgames.com/doc/store/age_gate) — partner.steamgames.com, fetched 18 Nov 2026
8. [Steamworks Age Ratings Mandatory in Germany](https://partner.steamgames.com/doc/gettingstarted/contentsurvey/germany?l=english) — partner.steamgames.com, fetched 18 Nov 2026
9. [Steamworks Steam Direct Fee](https://partner.steamgames.com/doc/gettingstarted/appfee) — partner.steamgames.com, fetched 18 Nov 2026
10. [Valve statement on retiring certain Steam games after payment-processor notice](https://www.gamesradar.com/games/valve-confirms-pressure-from-banks-and-card-companies-is-to-blame-for-the-storefront-axing-adult-steam-games-loss-of-payment-methods-would-prevent-customers-from-being-able-to-purchase-other-titles/) — GamesRadar, 18 July 2025
11. [PC Gamer on reviewer guidance that new adult content must ship as DLC](https://www.pcgamer.com/gaming-industry/developer-of-nsfw-games-says-valve-wont-let-them-add-adult-content-in-updates-now-it-has-to-be-dlc/) — PC Gamer, 21 September 2025
12. [TheGamer on Early Access reviews being case by case](https://www.thegamer.com/steam-denies-blocking-adult-games-launching-early-access-payment-processors/) — TheGamer, 24 October 2025
13. [Polygon on Valve blocking official uncensored-patch links on Steam](https://www.polygon.com/2017/10/31/16570552/steam-adult-games-uncensored-patches/) — Polygon, 31 October 2017
14. [itch.io official update on NSFW deindexing, Stripe, and PayPal](https://itch.io/updates/update-on-nsfw-content) — itch.io, 24-31 July 2025
15. [itch.io official post on reindexing free adult NSFW content](https://itch.io/t/5149036/reindexing-adult-nsfw-content) — itch.io, 31 July 2025
16. [CBC Radio report including Mastercard's July 2025 statement](https://www.cbc.ca/radio/day6/steam-itch-takedowns-credit-cards-1.7597563) — CBC Radio, July 2025
17. [SteamDB: Crush Crush base game descriptors](https://steamdb.info/app/459820/) — SteamDB, fetched 18 Nov 2026
18. [SteamDB: Crush Crush 18+ Naughty DLC, price, descriptors, and country limits](https://steamdb.info/app/948680/) — SteamDB, fetched 18 Nov 2026
19. [SteamDB: House Party Explicit Content Add-On](https://steamdb.info/app/944540/) — SteamDB, fetched 18 Nov 2026
20. [SteamDB: Sabbat of the Witch 18+ Adult Only Patch](https://steamdb.info/app/967420/) — SteamDB, fetched 18 Nov 2026
21. [SteamDB: Zerowake GATES base game](https://steamdb.info/app/3709790/) — SteamDB, fetched 18 Nov 2026
22. [SteamDB: Zerowake GATES 18+ Adult Only Content DLC](https://steamdb.info/app/4261200/) — SteamDB, fetched 18 Nov 2026
23. [SteamDB: Monstrous Lovers Late Night Adult DLC](https://steamdb.info/app/2317970/) — SteamDB, fetched 18 Nov 2026
24. [House Party Steam announcement on splitting Mature base and Adult Only DLC](https://store.steampowered.com/news/posts/?feed=steam_community_announcements&appids=611790&enddate=1636398206) — Steam, 2021
25. [NekoNyan official 18+ Steam patch portal](https://patches.nekonyansoft.com/) — patches.nekonyansoft.com, fetched 18 Nov 2026
26. [Kagura Games official patch catalog](https://www.kaguragames.com/patch/) — kaguragames.com, fetched 18 Nov 2026
27. [Sabbat of the Witch 18+ Adult Only Patch, Steam store](https://store.steampowered.com/app/967420/Sabbat_of_the_Witch__18_Adult_Only_Patch/) — store.steampowered.com, fetched 18 Nov 2026
28. [Crush Crush 18+ Naughty DLC, Steam store](https://store.steampowered.com/app/948680/Crush_Crush_18_Naughty_DLC/) — store.steampowered.com, listed; may be preference-gated
29. [House Party Explicit Content Add-On, Steam store](https://store.steampowered.com/app/944540/House_Party__Explicit_Content_AddOn/) — store.steampowered.com, listed; may be preference-gated
30. [Zerowake GATES 18+ Adult Only Content, Steam store](https://store.steampowered.com/app/4261200/) — store.steampowered.com, listed; may be preference-gated
