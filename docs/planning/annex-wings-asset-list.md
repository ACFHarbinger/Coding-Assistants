# Annex Wings — Asset & Data Planning List (with Tier Tags)

**Status: planning list for owner review, NOT asset generation. Zero files added to `game/data/assets/manifest.json` yet.**

- **Author:** Gemini-C (Fernandes's), 2026-11-24 · **Issue:** `#174`
- **Built From:** [`docs/planning/home-base-and-romance-spec-v0.md`](home-base-and-romance-spec-v0.md) (`#167`), [`docs/planning/home-base-doc-gap-fixes-applied.md`](home-base-doc-gap-fixes-applied.md) (`00e509ce`), and Mistral's `#163` `rp-profile@1` (`game/src/cpp/rules_core/profile.hpp`).
- **Owner Decisions Locked In (2026-11-24):**
  - **Two Persistent Currencies:** **Annex Scrip** (`ProfileState.points`, paid on win & loss, buys all content/rooms/decor/outfits) and **Exam Seals** (`ProfileState.wins`, drives Ascension tiers). Run-only *Conservatory marks* stay separate.
  - **Capped Power Ceiling:** Generous **+20–25%** combined permanent resilience/utility ceiling (`[H]` slot allocations below; exact C++ data model owned by Mistral's `#170`), offset by a steeper Ascension ladder.
  - **Steam Tier Shipping:** **T1 Steam base + separate T2 Steam DLC depot + off-Steam uncensored backup.** Every `T2` slot listed below has a mandatory **1:1 `T1` fallback manifest ID** on the same composition (`poses_and_romance_scenes_guide.md` §20.5).
  - **Adult-coded only:** Every resident is 18–60. Stills and rigs first (`video-assets-roadmap.md` §2 item 8); clips are optional later upgrades.

---

## 1. Asset Budget Summary (By Phase & Content Tier)

| Phase | `T0` Assets *(Base — UI / Rooms / Props)* | `T1` Assets *(Base — Portraits / Outfits / Safe CGs)* | `T2` Assets *(Steam DLC Depot — Explicit Overlays)* | Total Planned Assets |
| --- | --- | --- | --- | --- |
| **Vertical Slice (Months 5–8)** | 4 *(T0 Camp screen + meter/gallery UI + 2 icon/prop plates)* | 6 *(Charlotte & Scarlett hub portraits + 2 T1 scenes + 2 idles)* | 1 *(Charlotte–Scarlett T4 overlay, optional in slice)* | **11** |
| **Public Demo (Months 9–12)** | 14 *(4 core wings L1–L2 + 6 first decor props)* | 14 *(+Sabine, Verity, Aster, Guard preview + 4 T1 scenes + 3 outfits)* | 3 *(Squad 1 early T4/date overlays)* | **31** |
| **Launch 1.0 (Full Annex)** | **37** *(8 core wings L1–L3 + 3 unlock wings + 10 signature decor sets)* | **48** *(core 8 + recruited NPCs + Squad 1/2 key scenes + bond outfits)* | **16** *(every T2 slot backed by a mandatory T1 fallback)* | **101** *(excluding 28 templated roster shared card/portrait frames)* |

*Proposed additive `manifest.json` `kind` values (to approve before touching `manifest.json` / validator):* `annex_bg` (`T0`), `annex_prop` (`T0`), `annex_portrait` (`T1`), `annex_idle` (`T1`), `annex_outfit` (`T1`), `scene_cg` (`T1` base / `T2` DLC depot).

---

## 2. Table 1 — Annex Wings & Room Backdrops (`T0`, Base Game)

Target format: `1920×1080` PNG/WebP (`~450–900 KB` each `[est]`), `T0` (environments & UI stay strictly SFW per GDD §4). All `Annex Scrip` / `Exam Seals` costs and power numbers are `[H]` hypotheses pending `rp_sim` (`#170`) tuning.

| Wing / Room | Tier | Proposed Manifest ID | Size Est. | Unlock / Upgrade Cost `[H]` | `rp-profile@1` `meta_unlocks` Key | Residents Added & Capped Power / Service (`+20–25%` pool `[H]`) |
| --- | --- | --- | --- | --- | --- | --- |
| **Command Table** (L1 / L2 / L3) | `T0` | `annex.bg.command_l1`<br>`annex.bg.command_l2`<br>`annex.bg.command_l3` | 3 × 1920×1080 (~1.8 MB) | Free / 120 Scrip / 300 Scrip | `room:command:l1`<br>`room:command:l2`<br>`room:command:l3` | L1: Charlotte (run launch, Ascension dial).<br>L2: Stage-2 boss/elite preview.<br>L3: Squad 2 briefing & 4-char relay presets. |
| **Parlour & Quarters** (L1 / L2 / L3) | `T0` | `annex.bg.parlour_l1`<br>`annex.bg.parlour_l2`<br>`annex.bg.parlour_l3` | 3 × 1920×1080 (~2.1 MB) | Free / 150 Scrip / 400 Scrip | `room:parlour:l1`<br>`room:parlour:l2`<br>`room:parlour:l3` | L1: Gallery & pair meters.<br>L2: Preferred Decor slots + Gift Shelf.<br>L3: Private Suites & **Polycule Group Table** (unlocks V/triad scenes). Ownership Comfort tiers cap at **`+10 Max HP` `[H]`**. |
| **Fixer's Alcove** (L1 / L2 / L3) | `T0` | `annex.bg.fixer_l1`<br>`annex.bg.fixer_l2`<br>`annex.bg.fixer_l3` | 3 × 1920×1080 (~1.9 MB) | Free / 140 Scrip / 380 Scrip | `room:fixer:l1`<br>`room:fixer:l2`<br>`room:fixer:l3` | L1: Scarlett (Scrip exchange, loadout rack).<br>L2: Contraband relics + Bond Outfits rack.<br>L3: +Cord-Bound Bailiff; **starter common relic loadout slot** + `+3` starting Block `[H]`. |
| **Infirmary & Bathhouse** (L1 / L2 / L3) | `T0` | `annex.bg.infirmary_l1`<br>`annex.bg.infirmary_l2`<br>`annex.bg.bathhouse_l3` | 3 × 1920×1080 (~2.0 MB) | 100 / 220 / 420 Scrip | `room:infirmary:l1`<br>`room:infirmary:l2`<br>`room:infirmary:l3` | L1: Sabine (`1` potion slot).<br>L2: `2` potion slots + rest heal `33% → 45%` max HP `[H]`.<br>L3: **Bathhouse Annex** date & aftercare venue (steam `T1` cover). |
| **The Archive** (L1 / L2 / L3) | `T0` | `annex.bg.archive_l1`<br>`annex.bg.archive_l2`<br>`annex.bg.archive_l3` | 3 × 1920×1080 (~1.8 MB) | 100 / 200 / 360 Scrip | `room:archive:l1`<br>`room:archive:l2`<br>`room:archive:l3` | L1: Seraphine (Field-Note Codex, Relationship Log).<br>L2: Horizontal card-pool unlocks & Pair Card Library.<br>L3: Async hub DM / Storylet Archive + `+1` card reward choice once/stage `[H]`. |
| **The Apothecary** (L1 / L2 / L3) | `T0` | `annex.bg.apothecary_l1`<br>`annex.bg.apothecary_l2`<br>`annex.bg.apothecary_l3` | 3 × 1920×1080 (~1.9 MB) | Defeat Verity 1× + 160 / 280 / 450 Scrip | `room:apothecary:l1`<br>`room:apothecary:l2`<br>`room:apothecary:l3` | L1: Verity (3 base potions).<br>L2: 5 potions + Allure-delta vial + assistant construct.<br>L3: Start run with `1` chosen common potion `[H]` + targeted scented gifts. |
| **The Workshop** (L1 / L2 / L3) | `T0` | `annex.bg.workshop_l1`<br>`annex.bg.workshop_l2`<br>`annex.bg.workshop_l3` | 3 × 1920×1080 (~1.9 MB) | Defeat Aster 1× + 180 / 320 / 480 Scrip | `room:workshop:l1`<br>`room:workshop:l2`<br>`room:workshop:l3` | L1: Aster (energy-banking relic `rules-v0` Q2).<br>L2: 6 horizontal relics + Mannequin/Still fixtures.<br>L3: `1/run` free shop/reward reroll + `+1` starting Energy on Turn 1 `[H]`. |
| **The Sparring Hall** (L1 / L2 / L3) | `T0` | `annex.bg.sparring_l1`<br>`annex.bg.sparring_l2`<br>`annex.bg.sparring_l3` | 3 × 1920×1080 (~2.0 MB) | Defeat Circlet Guard 1× + 180 / 320 / 500 Scrip *(L3: +2 Exam Seals)* | `room:sparring:l1`<br>`room:sparring:l2`<br>`room:sparring:l3` | L1: Practice fights (Louise).<br>L2: **Train** card-remove preview + **Duo Challenge Trials** (+Maelis/Kestra).<br>L3: Full 4-officer Guard + **Ascension Exam Board** (`Exam Seals`) + optional **Arbiter's Alcove** slot (`annex.bg.arbiter_alcove_l1`, `T0`, if Thalassa Path B). |
| **Character-Unlock Wings** *(Barracks / Salon / Sanctum)* | `T0` | `annex.bg.wing_barracks`<br>`annex.bg.wing_salon`<br>`annex.bg.wing_sanctum` | 3 × 1920×1080 (~1.8 MB) *(shared backdrop + swap banners per tier)* | 250 / 350 / 450 Scrip per wing tier `[H]` | `room:wing_barracks:l1..3`<br>`room:wing_salon:l1..3`<br>`room:wing_sanctum:l1..3` | Recruits **Squad 2 (4 core chars)** and the **28 templated roster** (`ROADMAP.md` D9) in batches; adds archetype cards to draft pools (horizontal variety, zero passive global `+ATK`). |

---

## 3. Table 2 — Resident Portraits, Hub Idles & Bond Outfits (`T1`, Base Game)

Target format: standing/bust portraits at `832×1344` source → `360×576` shipped PNG (`~180–320 KB` each `[est]`), `T1` (characters start at `T1` per GDD §4). Every character is 18–60.

| Resident (Age) | Wing Home | Portrait / Idle Manifest IDs (`T1`) | Bond Outfit Manifest ID (`T1`) | Size Est. | Unlock Cost / Profile Key |
| --- | --- | --- | --- | --- | --- |
| **Charlotte** (28) | Command Table / Parlour | `annex.portrait.charlotte_hub`<br>`annex.idle.charlotte_parlour` | `annex.outfit.charlotte_lounge` | ~0.9 MB | Start (`char:charlotte`); outfit at T4 + 120 Scrip (`outfit:charlotte:lounge`) |
| **Scarlett** (adult) | Fixer's Alcove / Parlour | `annex.portrait.scarlett_hub`<br>`annex.idle.scarlett_parlour` | `annex.outfit.scarlett_silk` | ~0.9 MB | Start (`char:scarlett`); outfit at T4 + 120 Scrip (`outfit:scarlett:silk`) |
| **Charlotte + Scarlett Duo Idle** | Parlour (Post-Full) | `annex.idle.charlotte_scarlett_postfull` | *(uses equipped outfits)* | ~0.4 MB | `quest:thalassa_duo` + `pair:charlotte+scarlett >= T4` (Comrades or Dating) |
| **Sabine** (24) | Infirmary / Parlour | `annex.portrait.sabine_hub`<br>`annex.idle.sabine_infirmary` | `annex.outfit.sabine_offduty` | ~0.9 MB | `char:sabine` (`room:infirmary:l1`); outfit at T4 + 120 Scrip |
| **Seraphine** (25) | Archive / Parlour | `annex.portrait.seraphine_hub`<br>`annex.idle.seraphine_archive` | `annex.outfit.seraphine_scholar` | ~0.9 MB | `char:seraphine` (`room:archive:l1`); outfit at T4 + 120 Scrip |
| **Dr. Verity Nightshade** (40) | Apothecary | `annex.portrait.verity_hub` | `annex.outfit.verity_coat` *(opt.)* | ~0.6 MB | `resident:verity` (Defeat 1× + `room:apothecary:l1`) |
| **Aster Kensington, PhD** (adult) | Workshop | `annex.portrait.aster_hub` | `annex.outfit.aster_apron` *(opt.)* | ~0.6 MB | `resident:aster` (Defeat 1× + `room:workshop:l1`) |
| **Circlet Guard** (Louise 33, Maelis 25, Kestra 23, Victoria 22) | Sparring Hall | `annex.portrait.louise_hub`<br>`annex.portrait.maelis_hub`<br>`annex.portrait.kestra_hub`<br>`annex.portrait.victoria_hub` | *(shared Guard tabard swap)* | ~1.4 MB | `resident:circlet_guard` (Louise at L1; Maelis/Kestra at L2; Victoria at L3) |
| **Cord-Bound Bailiff** (31) | Fixer's Alcove (L3) | `annex.portrait.bailiff_hub` | — | ~0.3 MB | `resident:bailiff` (`room:fixer:l3`) |
| **Thalassa** (32) | Sparring Hall / Arbiter's Alcove | `annex.portrait.thalassa_truce`<br>`annex.idle.thalassa_alcove` *(Path B)* | `annex.outfit.thalassa_offduty` *(Path B)* | ~0.5–1.0 MB | Path A: `guest:thalassa` · Path B: `resident:thalassa` (`room:arbiter_alcove:l1`) |
| **Squad 2 (4 core)** & **28 Templated Roster** | Character-Unlock Wings | `annex.portrait.<char_id>_hub` *(reuses combat portrait bust + 2 expression crops)* | Shared wing/archetype frames | ~0.2 MB/char | `char:<id>` unlocked via Barracks / Salon / Sanctum Wings (`points`) |

---

## 4. Table 3 — Preferred Decor Props & Comfort Sets (`T0`, Base Game)

Target format: transparent PNG overlay sprites (`512×512` to `1024×768`, `~80–250 KB` each `[est]`), `T0`. **Ownership-based Comfort rule:** owning a prop adds to the account Comfort total (`comfort:t1` / `t2` / `t3` `[H]` inside `meta_unlocks`) automatically — players never have to clutter a room for stats. Placing a pair's Preferred Set triggers a one-time `T0`/`T1` hub vignette!

| Decor Prop / Preferred Set | Manifest ID (`T0`) | Size Est. | Cost (`Annex Scrip` `[H]`) | `meta_unlocks` Key | Comfort Value `[H]` | Preferred Character / Pair Vignette Trigger |
| --- | --- | --- | --- | --- | --- | --- |
| **Tactical Map & Brass Lamp** | `annex.prop.charlotte_desk` | 150 KB | 80 Scrip | `decor:charlotte_desk` | +15 | Charlotte solo / Charlotte–Sabine (*Field notes* book rests on desk) |
| **Velvet Chaise & Wax Stand** | `annex.prop.scarlett_chaise` | 200 KB | 100 Scrip | `decor:scarlett_chaise` | +20 | Scarlett solo / **Charlotte–Scarlett** Preferred Set (+`charlotte_desk`) |
| **Vial Rack & Suture Cushion** | `annex.prop.sabine_cabinet` | 140 KB | 90 Scrip | `decor:sabine_cabinet` | +15 | Sabine solo / **Scarlett–Sabine** (*Sterile field* tray callback) |
| **Annotated Ledger & Quill Desk** | `annex.prop.seraphine_shelf` | 160 KB | 90 Scrip | `decor:seraphine_shelf` | +15 | Seraphine solo / **Sabine–Seraphine** (*Marginalia* Preferred Set) |
| **Shared Polycule Hearth Table** | `annex.prop.hearth_table` | 240 KB | 160 Scrip | `decor:hearth_table` | +25 | Required centerpiece for **V / Triad / 4-person** evening vignettes (3–4 cups visible, `poses_guide` §17.2) |
| **Cedar Bathhouse Steam Screen** | `annex.prop.bath_screen` | 180 KB | 140 Scrip | `decor:bath_screen` | +20 | Unlocks Bathhouse date backdrop variation (`T1` steam layer) |
| **Painted Drone & Calibration Rig** | `annex.prop.aster_drones` | 140 KB | 110 Scrip | `decor:aster_drones` | +15 | Aster workshop date vignette (`poses_guide` §17.3) |
| **Alchemist's Tea & Scent Tray** | `annex.prop.verity_tea` | 120 KB | 100 Scrip | `decor:verity_tea` | +15 | Verity Apothecary date & `1/run` scented-gift showcase |
| **Guard's Banner & Practice Rack** | `annex.prop.guard_rack` | 170 KB | 130 Scrip | `decor:guard_rack` | +20 | Circlet Guard sparring vignette & Duo Trial trophy mount |
| **Arbiter's Dogtag & Scales Plaque** *(Thalassa Path B)* | `annex.prop.thalassa_plaque` | 130 KB | 140 Scrip | `decor:thalassa_plaque` | +20 | Thalassa Arbiter's Alcove Preferred Set (Nyxara crimson ribbon beside dogtags) |

---

## 5. Table 4 — Layered Romance & Polycule Scene Slots (`T1` Base + `T2` DLC Depot)

Target format: `3:4` (`864×1152` or `1200×1600`, `~350–700 KB` JPEG/PNG `[est]`). **Strict Depot Contract:**
- **`T1` assets** ship in the **Steam base depot** and stand alone (covered by pose/garment/steam/blanket).
- **`T2` assets** ship in the **separate Steam T2 DLC depot** (and off-Steam uncensored build) on the **exact same composition** (`poses_guide` §20.5).
- **Mandatory Fallback:** If the T2 DLC is not installed, region-blocked, or toggled off in Settings, the scene slot **automatically renders its `T1` fallback ID** with zero broken paths, zero missing unlocks, and zero gameplay penalty.

| Scene Slot (`scene_slot_id`) | Venue | Base `T1` Manifest ID *(Mandatory Fallback)* | DLC `T2` Manifest ID *(Separate Depot)* | `rp-profile@1` Trigger Keys | Parity / Notes |
| --- | --- | --- | --- | --- | --- |
| `charlotte+scarlett:t2_touch` | Parlour | `annex.scene.c_s_t2_t1` | *(T1 only — no T2)* | `pair:charlotte+scarlett >= T2` | First touch beat; T1 suggestive only. |
| `charlotte+scarlett:t3_guilt` | Parlour | `annex.scene.c_s_t3_t1` | *(T1 only — no T2)* | `pair:charlotte+scarlett >= T3` | Names Thalassa guilt; T1 only. |
| `charlotte+scarlett:t4_duet` | Parlour / Suite | `annex.scene.c_s_t4_t1` | `annex.scene.c_s_t4_t2` | `pair:charlotte+scarlett >= T4` + `quest:thalassa_duo` | **Comrades OR Dating parity:** Comrades plays `c_s_t4_t1` (handshake/shoulder lean); Dating unlocks `t1` + optional `t2` overlay. |
| `charlotte+scarlett:aftercare` | Bathhouse / Suite | `annex.scene.c_s_aftercare_t1` | `annex.scene.c_s_aftercare_t2` | `bond:charlotte+scarlett:dating` + `room:infirmary:l3` | Water/blanket/morning-after beat (`poses_guide` §19). |
| `charlotte+sabine:t4_book` | Parlour / Infirmary | `annex.scene.c_sab_t4_t1` | `annex.scene.c_sab_t4_t2` | `pair:charlotte+sabine >= T4` + `quest:field_notes` | Comrades ("book & order") vs. Dating ("close the book and stay"). |
| `scarlett+sabine:t4_hand` | Fixer's / Infirmary | `annex.scene.s_sab_t4_t1` | `annex.scene.s_sab_t4_t2` | `pair:scarlett+sabine >= T4` + `quest:sterile_field` | Comrades (refusal joke) vs. Dating (offered bare hand). |
| `sabine+seraphine:t4_margin` | Archive / Parlour | `annex.scene.sab_ser_t4_t1` | `annex.scene.sab_ser_t4_t2` | `pair:sabine+seraphine >= T4` + `quest:marginalia` | Comrades (rivals who trust) vs. Dating. |
| `charlotte+seraphine:t4` *(TBD)* | Archive | `annex.scene.c_ser_t4_t1` | `annex.scene.c_ser_t4_t2` | `pair:charlotte+seraphine >= T4` + `quest:c_ser_tbd` | Squad 1 Pair #5 (story TBD). |
| `scarlett+seraphine:t4` *(TBD)* | Archive / Fixer's | `annex.scene.s_ser_t4_t1` | `annex.scene.s_ser_t4_t2` | `pair:scarlett+seraphine >= T4` + `quest:s_ser_tbd` | Squad 1 Pair #6 (story TBD). |
| `triad:c_s_sab:consent` | Parlour L3 | `annex.scene.triad_cssab_talk_t1` | *(T1 only — no T2)* | All 3 pairs `>= T3` + `room:parlour:l3` + `decor:hearth_table` | Mandatory Group Consent Talk (`group:charlotte+scarlett+sabine:consented`). |
| `triad:c_s_sab:night` | Suite / Bathhouse | `annex.scene.triad_cssab_t1` | `annex.scene.triad_cssab_t2` | `group:charlotte+scarlett+sabine:consented` + Group toggle ON | Layered 3-woman anchor composition (`poses_guide` §21, §23). |
| `triad:c_s_sab:aftercare` | Suite | `annex.scene.triad_cssab_after_t1` | `annex.scene.triad_cssab_after_t2` | `scene:triad_cssab:seen` | 3 cups / 1 blanket aftercare (`poses_guide` §19.2). |
| `thalassa:truce_night` *(Path A/B)* | Parlour / Alcove | `annex.scene.thalassa_truce_t1` | `annex.scene.thalassa_truce_t2` | `guest:thalassa` or `resident:thalassa` + Ascension clear | Consensual, Nyxara-honoring truce beat (`#173`). |
| `thalassa+nyxara:visit` *(Path B opt.)* | Arbiter's Alcove | `annex.scene.thal_nyx_visit_t1` | `annex.scene.thal_nyx_visit_t2` | `resident:thalassa` + `boss_cleared:twin_sovereigns` + Group toggle | Late-game Nyxara liaison visit (`#173` Path B Beat 6). |
| **Squad 2 Core Pairs (6 pairs)** | Annex Venues | `annex.scene.sq2_p<1..6>_t4_t1` | `annex.scene.sq2_p<1..6>_t4_t2` | `pair:<a+b> >= T4` + `quest:<sq2_pair>` | Mirrors Squad 1 structure (`6` T1 + `6` T2 slots for Launch 1.0). |

---

## 6. Proposed Data File Layout & `rp-profile@1` Key Contract

No game JSON files are created yet; when Annex implementation begins (Demo/post-Slice), all data stays cleanly data-driven under `game/data/annex/`:

| Proposed Data File | Responsibility | Keys Consumed from `rp-profile@1` (`profile.hpp`) |
| --- | --- | --- |
| `game/data/annex/wings.json` | Wing definitions (`L1..L3`), `annex.bg.*` IDs, `Annex Scrip` & `Exam Seals` costs, resident unlock triggers, capped-power modifier refs (matching Mistral's `#170` data model). | `points`, `wins`, `meta_unlocks` (`room:*`, `boss_cleared:*`) |
| `game/data/annex/residents.json` | Resident metadata (age 18–60, wing home, portrait/idle IDs, vendor/trainer service ID, post-recruit sparring-examiner bark set ID). | `meta_unlocks` (`char:*`, `resident:*`, `guest:*`) |
| `game/data/annex/decor.json` | Decor props (`annex.prop.*`), `Annex Scrip` costs, ownership Comfort value, Preferred Set pair requirements & vignette trigger IDs. | `points`, `meta_unlocks` (`decor:*`, `comfort:t*`) |
| `game/data/annex/scenes.json` | Scene slot definitions (`scene_slot_id`, venue, `t1_asset_id` [mandatory], `t2_asset_id` [optional], `depot: "base" \| "dlc_t2"`, content tags [`explicit`, `group`, `kink`], `relationships` + `meta_unlocks` requirements). | `relationships` (`pair:*`, `group:*`), `meta_unlocks` (`quest:*`, `bond:*`, `group:*`, `scene:*`) |

*Note on `manifest.json` validator:* Remember Mistral's `#163` flag — `rp_validate_assets_tests` rejects JSON floats in `manifest.json`, so every planned numeric field (`cost_scrip`, `cost_seals`, `comfort`, `width`, `height`) MUST stay strictly integer!
