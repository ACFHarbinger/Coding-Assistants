# UI Layout Brief v0: Prototype Screens

> **Status:** APPROVED by the owner on 2026-10-14 (answers in §6). Amendments need a new dated decision in §6.
> **Source of Truth:** [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §1 & §4, [`docs/design/bibles/art_bible.md`](bibles/art_bible.md), and approved rules decisions in [`game/docs/rules-v0.md`](../../game/docs/rules-v0.md) §7 and §8.
> **Target Display:** Desktop first (Steam), 16:9 baseline at 1920×1080, responsive scaling down to 1280×720 windowed. No rules logic in UI code (presentation only via `RulesCore` bridge).

---

## 1. Visual Direction & Palette Roles

The aesthetic follows the **anime style** duelist aesthetic established in [`docs/design/bibles/art_bible.md`](bibles/art_bible.md):
- **Clean anime line-art framing:** Crisp, high-contrast borders and readable silhouettes over painterly noise.
- **Duelist tension & composure:** Visual clarity prioritizes combat state comprehension at a glance. Duelist composure, stance shifts, and Allure tension are foregrounded.
- **Presentation:** Elegant M-rated base game presentation (T1, with T0-tagged neutral UI assets; no clean cut, ROADMAP D8) with duelist aesthetics, complying with roadmap §3 and the art bible.

### 1.1 Proposed Palette Roles

All hex values below are **proposals** subject to owner calibration in RP-7C:

| Role Name | Proposed Hex | Semantic Meaning & Usage | Contrast Context |
|---|---|---|---|
| **Ink** *(Primary Dark)* | `#12131C` | Deep indigo-black; card typography, panel borders, high-contrast outlines. | Dominant text color on Paper fills; shadow framing. |
| **Paper** *(Primary Light)* | `#F6F4EE` | Warm washi/parchment; card faces, text banner fills, dialog surfaces. | High readability against dark arena backdrops. |
| **Surface Dark** | `#1A1B26` | Deep slate night; main viewport background, arena floor, letterbox canvas. | Low-fatigue background surface for desktop play. |
| **Surface Mid** | `#24283B` | Muted navy-charcoal; HUD bar containers, card slots, modal scrims. | Structural grouping layer between canvas and text. |
| **Accent Composure** | `#4E88E6` | Sapphire blue; Stance A (Composure), Composure Allure band (0–3), block highlights. | Cool, disciplined, defensive aesthetic. |
| **Accent Abandon** | `#E05353` | Crimson red; Stance B (Abandon), Abandon Allure band (7–10), offensive strike highlights. | Warm, intense, aggressive aesthetic. |
| **Accent Neutral** | `#E5C07B` | Muted amber-gold; Neutral Allure band (4–6), focus status, turn banner notices. | Balanced, tense mid-band indicator. |
| **HP / Vitality** | `#50C878` | Emerald green; player health bar fill, heal effect cues (`rules-v0` §8). | High-visibility status indicator. |
| **Block / Guard** | `#4A90E2` | Steel-cyan; expiring and retained block pools, guard shield badges. | Clearly distinguished from HP and Energy. |
| **Energy** | `#F5A623` | Solar amber; energy pool crystals, card cost badge fills, play arming. | High-draw focal accent in the player HUD. |
| **Allure / Climax** | `#D45D9E` | Radiant rose-magenta; duel Allure meter fill, Break/Climax surge highlights. | Central tension accent for Hook (f). |
| **Disabled / Subdued** | `#4E536A` | Desaturated slate gray; unplayable cards, inactive controls, exhausted slots. | Low visual weight; indicates non-interactivity. |

---

## 2. Screen Layouts & Wireframes

The prototype UI consists of five primary screens:
1. **Main Menu (`scenes/main.tscn`)**
2. **Fight Screen (`scenes/battle/grey_box_fight.tscn`)**
3. **Result Panel (Modal overlay within Fight Screen)**
4. **Card Browser (`scenes/ui/card_browser.tscn`)**
5. **Settings Screen (`scenes/ui/settings.tscn`)**

---

### 2.1 Screen 1: Main Menu

#### 2.1.1 ASCII Wireframe (1920×1080 Native)

```text
+---------------------------------------------------------------------------------------------------+
|  [LOGO / TITLE BANNER]                                                          [BUILD WATERMARK] |
|  Rogue Play (tr: ui.title)                                                         v0.1.0-proto   |
|                                                                                                   |
|  +----------------------------------+  +-------------------------------------------------------+  |
|  | MENU NAVIGATION                  |  | HERO / DUELIST HERO ART REGION                        |  |
|  |                                  |  |                                                       |  |
|  |  +----------------------------+  |  |  [T0/T1 Anime Duelist Character Silhouette / Art]    |  |
|  |  | [>] OPEN FIGHT             |  |  |                                                       |  |
|  |  |     (battle.open_fight)    |  |  |  Stance: Composure (Idle)                             |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |                                  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |  | [o] CARD BROWSER           |  |  |                                                       |  |
|  |  |     (ui.menu.card_browser) |  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |                                  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |  | [*] SETTINGS               |  |  |                                                       |  |
|  |  |     (ui.menu.settings)     |  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |                                  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |  | [X] QUIT                   |  |  |                                                       |  |
|  |  |     (ui.menu.quit)         |  |  |                                                       |  |
|  |  +----------------------------+  |  |                                                       |  |
|  |                                  |  |                                                       |  |
|  +----------------------------------+  +-------------------------------------------------------+  |
|                                                                                                   |
|  [STATUS / PROMPT: tr: ui.menu.prompt]                          [TIER DISCLOSURE: tr: ui.tier.m]  |
+---------------------------------------------------------------------------------------------------+
```

#### 2.1.2 Regions & Hierarchy
- **Header:** Title banner (`ui.title`) positioned top-left; engine version and build tag (`RulesCore.version()`) top-right.
- **Left Column — Navigation Panel:** VBoxContainer housing primary call-to-action buttons styled with clean anime borders (`Ink` border, `Paper` text, hover amber fill).
- **Right Column — Duelist Presentation Area:** Dedicated illustration frame displaying the player character (T0/T1 compliant duelist).
- **Footer Bar:** System prompt and Steam M-rated base game tier disclosure tag.

#### 2.1.3 Data Bindings & Bridge Interfaces
- Static scene orchestration; queries `RulesCore.version()` on `_ready()`.
- Navigation actions call `get_tree().change_scene_to_file()`.

#### 2.1.4 Visible Translation Keys
- `ui.title`: "Rogue Play"
- `battle.open_fight`: "Grey-box fight" / "Start Combat"
- `ui.menu.card_browser`: "Card Browser"
- `ui.menu.settings`: "Settings"
- `ui.menu.quit`: "Quit"
- `ui.version`: "Version: %s"
- `ui.tier.m`: "M-Rated Prototype"

---

### 2.2 Screen 2: Fight Screen

#### 2.2.1 ASCII Wireframe (1920×1080 Native)

```text
+---------------------------------------------------------------------------------------------------+
| [TOP BAR: ENCOUNTER HEADER]                                                 [MENU BUTTON: ui.esc] |
| Turn: 1 (tr: battle.turn) | Encounter: Sparring Partner (tr: battle.encounter.name)               |
+---------------------------------------------------------------------------------------------------+
|                                                                                                   |
|                                 +-------------------------------+                                 |
|                                 | ENEMY COMBAT ZONE             |                                 |
|                                 |                               |                                 |
|                                 |  [ENEMY 0: SPARRING PARTNER]  |                                 |
|                                 |  HP: 22/22 (tr: battle.hp)    |                                 |
|                                 |  Block: 0  (tr: battle.block) |                                 |
|                                 |  Intent: [!] ATTACK 6         |                                 |
|                                 |    (tr: battle.intent.attack) |                                 |
|                                 |  Cycle: [6 ATK -> 8 ATK -> 5] |                                 |
|                                 +-------------------------------+                                 |
|                                                                                                   |
| ------------------------------------------------------------------------------------------------- |
| [CENTRAL DUEL METER: ALLURE TRACK]                                                                |
|  Composure (0-3) [◆]        |    Neutral (4-6) [●]        |   Abandon (7-10) [▲]       [CLIMAX!] |
|  [ 0 ][ 1 ][ 2 ][ 3 ]       |    [ 4 ][ 5 ][ 6 ]          |   [ 7 ][ 8 ][ 9 ][ 10 ]    (Drop: 5) |
|  Current: 0 (Composure) -- (tr: battle.allure, battle.allure.band.composure)                      |
| ------------------------------------------------------------------------------------------------- |
|                                                                                                   |
| [PLAYER HUD STRIP]                                                                                |
|  Stance: [◆ COMPOSURE] (tr: battle.stance.composure) | HP: 40/40 (tr: battle.hp)                 |
|  Block: 0 (tr: battle.block)                        | Energy: (3/3) (tr: battle.energy)          |
|  Status: None (tr: battle.status)                   | Focus: +0 (rules-v0 §8)                    |
|                                                                                                   |
| +-----------------------------------------------------------------------+  +--------------------+ |
| | HAND TRAY (tr: battle.hand)                                           |  | TURN CONTROLS      | |
| |                                                                       |  |                    | |
| | +-----------+ +-----------+ +-----------+ +-----------+ +-----------+ |  | +----------------+ | |
| | | (1) Strike| | (1) Block | | (0) Draw  | | (1) Feint | | (1) Tempt | |  | | END TURN       | | |
| | | ATK: 6    | | BLK: 5    | | DRAW: 2   | | 4 DMG+DRW1| | 5 DMG+2ALR| |  | | (battle.end_   | | |
| | | [SINGLE]  | | [SELF]    | | [SELF]    | | [SINGLE]  | | [SINGLE]  | |  | |  turn)          | | |
| | +-----------+ +-----------+ +-----------+ +-----------+ +-----------+ |  | +----------------+ | |
| |                                                                       |  | Draw: 19 | Disc: 0 | |
| +-----------------------------------------------------------------------+  +--------------------+ |
+---------------------------------------------------------------------------------------------------+
```

#### 2.2.2 Regions & Hierarchy
- **Top Bar:** Encounter header displaying current turn count (`state.turn`), encounter title, and escape/settings access button.
- **Enemy Combat Arena (Upper Center):**
  - Displays enemy units horizontally (1 to 3 units).
  - Each enemy slot features:
    - Silhouette / Portrait frame.
    - Health bar with numerical overlay (`hp / max_hp`).
    - Block indicator with shield icon and numerical badge (`block`).
    - Intent badge: visual icon + text amount + multi-hit multiplier (`intent`, `intent_amount`, `intent_times`), plus intent cycle preview.
    - Status badges: Weak percentage and remaining turns (`damage_percent`, `damage_percent_turns`), Climax skip indicator (`skip_next_intent`).
- **Duel / Allure Tension Meter (Center Horizontal Rail):**
  - Mutual tension rail (0 to 10 scale) dividing player and enemy space.
  - Divided into 3 explicit bands via vertical tick notches and distinct accent colors:
    - **Composure Band (0–3):** Sapphire Blue `#4E88E6`, marked with `[◆]`.
    - **Neutral Band (4–6):** Amber Gold `#E5C07B`, marked with `[●]`.
    - **Abandon Band (7–10):** Crimson Red `#E05353`, marked with `[▲]`.
  - Position marker showing current Allure integer.
  - Climax/Break threshold at 10 highlighted with warning styling (indicates enemy skip + drop to 5 upon trigger).
- **Player Status HUD (Lower-Mid Strip):**
  - **Stance Badge:** Dual-element indicator showing active stance (`Composure` vs `Abandon`) using color, shape, and text.
  - **Player Health Bar:** Emerald green bar with numerical display (`player_hp / player_hp_max`).
  - **Player Block Pool:** Blue badge with shield icon (`block`), highlighting retained vs expiring block.
  - **Energy Orb Container:** Amber crystals representing available turn energy (`energy / energy_per_turn`).
  - **Status & Focus Tray:** Displays temporary damage modifiers (e.g., Weak, `focus_next_attack`, `pending_energy`).
- **Card Hand Tray (Bottom Left & Center):**
  - Horizontal card row displaying cards currently in `state.hand`.
  - Each card component features:
    - Top-left: Energy cost badge (`card.cost`).
    - Top-center/right: Card title translation (`tr("card." + card.id)`).
    - Center: Card illustration art frame (T0/T1 placeholder).
    - Bottom: Effect description text box with bold numbers and target indicators.
    - Stance indicator: For P-B dual-faced cards, top and bottom face tabs visible simultaneously.
- **Turn Control & Piles (Bottom Right):**
  - **End Turn Button:** Prominent actionable button (`battle.end_turn`).
  - **Pile Counters:** Draw pile count (`state.draw_pile.size()`) and Discard pile count (`state.discard_pile.size()`).

#### 2.2.3 Data Bindings & Bridge Interfaces
- **Setup:** `RulesCore.load_catalog_dir("res://data/cards/p_a", "res://data/decks/p_a_full.json")` followed by `RulesCore.load_encounter("res://data/encounters/p_a/e1_sparring_partner.json", seed)`.
- **Combat Loop:** Every interaction calls `RulesCore.step(state, action)`.
  - Action dicts: `{"kind": "play_card", "hand_index": i, "target_index": j}`, `{"kind": "end_turn"}`, `{"kind": "start_turn"}`.
- **State Snapshot Mapping (`_state`):**
  - `energy` -> Energy orb display.
  - `player_hp`, `player_hp_max` -> Player health bar and numerical label.
  - `block` -> Player shield badge.
  - `allure`, `allure_band` -> Central Allure rail position and active band styling.
  - `stance` -> Stance badge (0 = Composure, 1 = Abandon).
  - `enemies` array -> Instantiates and populates enemy UI elements.
  - `hand` array -> Instantiates card components; cards probed via dry-run step to determine playable state.
  - `outcome` -> When `"win"` or `"loss"`, triggers Result Modal.

#### 2.2.4 Visible Translation Keys
- `battle.turn`: "Turn %d"
- `battle.encounter.name`: "Sparring Partner"
- `battle.hp`: "HP"
- `battle.block`: "Block"
- `battle.energy`: "Energy"
- `battle.allure`: "Allure"
- `battle.allure.band.composure`: "Composure"
- `battle.allure.band.neutral`: "Neutral"
- `battle.allure.band.abandon`: "Abandon"
- `battle.stance`: "Stance"
- `battle.stance.composure`: "Composure"
- `battle.stance.abandon`: "Abandon"
- `battle.end_turn`: "End turn"
- `battle.hand`: "Hand"
- `battle.enemies`: "Enemies"
- `battle.enemy`: "Enemy %d"
- `battle.intent.none`: "Intent none"
- `battle.intent.attack`: "Attack"
- `battle.intent.block`: "Block"
- `battle.intent.weak`: "Weak"
- `battle.intent.charge`: "Charge"
- `card.<id>`: Card title translation for all 20 cards (`card.strike`, `card.block`, etc.).

---

### 2.3 Screen 3: Result Panel (Combat Outcome Modal)

#### 2.3.1 ASCII Wireframe (1920×1080 Overlay)

```text
+---------------------------------------------------------------------------------------------------+
|  [DIMMED & BLURRED COMBAT VIEWPORT IN BACKGROUND]                                                 |
|                                                                                                   |
|                       +---------------------------------------------------+                       |
|                       |  MODAL CONTAINER (Ink Border, Surface Mid Fill)   |                       |
|                       |                                                   |                       |
|                       |            =============================          |                       |
|                       |            ** VICTORY ** / ** DEFEAT **           |                       |
|                       |            (battle.outcome.win / loss)            |                       |
|                       |            =============================          |                       |
|                       |                                                   |                       |
|                       |   Encounter: Sparring Partner                     |                       |
|                       |   Turns Elapsed: 4 (tr: battle.result.turns)      |                       |
|                       |   Final Allure: 8  (tr: battle.result.allure)     |                       |
|                       |   Climaxes Triggered: 1                           |                       |
|                       |                                                   |                       |
|                       |   +-------------------------------------------+   |                       |
|                       |   | [ RESTART FIGHT ]                         |   |                       |
|                       |   | (tr: battle.restart)                      |   |                       |
|                       |   +-------------------------------------------+   |                       |
|                       |                                                   |                       |
|                       |   +-------------------------------------------+   |                       |
|                       |   | [ RETURN TO MENU ]                        |   |                       |
|                       |   | (tr: ui.menu.return_menu)                 |   |                       |
|                       |   +-------------------------------------------+   |                       |
|                       |                                                   |                       |
|                       +---------------------------------------------------+                       |
|                                                                                                   |
+---------------------------------------------------------------------------------------------------+
```

#### 2.3.2 Regions & Hierarchy
- **Backdrop Scrim:** Semi-transparent dark overlay (`#12131C` at 70% opacity) blocking interaction with the combat arena.
- **Outcome Banner:** High-contrast anime banner typography across the modal header:
  - Victory: Emerald / Gold styling (`#50C878` / `#E5C07B`).
  - Defeat: Crimson styling (`#E05353`).
- **Combat Summary Metrics:** Readout of fight telemetry (turns elapsed, climax events, ending Allure).
- **Action Buttons:** Centered vertical stack featuring primary `Restart` button and secondary `Return to Menu` button.

#### 2.3.3 Data Bindings & Bridge Interfaces
- Activates when `_state.outcome == "win"` or `_state.outcome == "loss"`.
- Board interactions (hand card clicks, end turn button) are hard disabled.
- `Restart` triggers `start_fight(fight_seed + 1)`.
- `Return to Menu` loads `res://scenes/main.tscn`.

#### 2.3.4 Visible Translation Keys
- `battle.outcome.win`: "Victory"
- `battle.outcome.loss`: "Defeat"
- `battle.restart`: "Restart"
- `ui.menu.return_menu`: "Return to Menu"
- `battle.result.turns`: "Turns elapsed: %d"
- `battle.result.allure`: "Final Allure: %d"

---

### 2.4 Screen 4: Card Browser

#### 2.4.1 ASCII Wireframe (1920×1080 Native)

```text
+---------------------------------------------------------------------------------------------------+
| [<- BACK: ui.back]   CARD BROWSER (tr: ui.card_browser.title)             [COUNT: 20 Cards Loaded] |
+---------------------------------------------------------------------------------------------------+
| FILTER TABS: [ALL (20)]  [SHARED PRIMITIVES (12)]  [ALLURE HOOK (8)]  [COST: ALL | 0 | 1 | 2]     |
+---------------------------------------------------------------------------------------------------+
| SCROLLABLE CARD GRID (4 Columns x Rows)            | SELECTED CARD INSPECTION PANE                |
|                                                    |                                              |
| +-----------+ +-----------+ +-----------+          | +------------------------------------------+ |
| | (1) Strike| | (1) Block | | (0) Draw  | ...      | | [ENLARGED CARD ART WORK]                 | |
| | Deal 6.   | | Gain 5 blk| | Draw 2.   |          | |                                          | |
| +-----------+ +-----------+ +-----------+          | | Title: Advance (card.advance)            | |
|                                                    | | Cost: 2 Energy (Energy Pool)             | |
| +-----------+ +-----------+ +-----------+          | | Target Mode: Single Enemy                | |
| | (0) Energy| | (1) Weak  | | (1) Feint | ...      | | Primary Effect: Deal 9 Damage            | |
| | +1 Energy | | -25% DMG  | | 4 DMG+DRW1|          | | Secondary Effect: +1 Allure              | |
| +-----------+ +-----------+ +-----------+          | | Condition: None                          | |
|                                                    | | Stance Flip: None (Shared primitive)     | |
| +-----------+ +-----------+ +-----------+          | | Content Tier: T0 (Clean Base)            | |
| | (1) Parry | | (2)Advance| | (1) Wthdrw| ...      | | Manifest ID: card.advance.art            | |
| | 4 Blk (+2)| | 9 DMG+1ALR| | 6 Blk-1Dsc|          | +------------------------------------------+ |
+---------------------------------------------------------------------------------------------------+
```

#### 2.4.2 Regions & Hierarchy
- **Header & Filter Bar:** Top navigation with Back button (`ui.back`), title, total count, and filter chips (All, Shared Primitives, P-A Allure, Cost filter).
- **Left Panel — Scrollable Card Grid:** ScrollContainer housing a GridContainer (4–5 cards wide). Cards render using the standard card frame component.
- **Right Panel — Card Inspector Sidebar:** Detailed breakdown of the focused card:
  - Enlarged card visual frame.
  - Rules grammar breakdown (cost, target mode, effects sequence, conditions, trigger).
  - Deck presence indicators (Starting Deck vs Full Deck copies).
  - Asset manifest & content tier metadata (T0 Clean vs T1 Suggestive).

#### 2.4.3 Data Bindings & Bridge Interfaces
- Populated by scanning card definitions from catalog parts (`game/data/cards/p_a/*.json`) or loaded via `RulesCore.load_catalog_dir`.
- Displays deck multiset quantities cross-referenced with `game/data/decks/p_a_full.json` and `p_a_start.json`.

#### 2.4.4 Visible Translation Keys
- `ui.card_browser.title`: "Card Browser"
- `ui.card_browser.filter.all`: "All Cards"
- `ui.card_browser.filter.shared`: "Shared Primitives"
- `ui.card_browser.filter.allure`: "Allure Hook Cards"
- `ui.card_browser.target_mode`: "Target: %s"
- `ui.card_browser.tier`: "Content Tier: %s"
- `ui.back`: "Back"

---

### 2.5 Screen 5: Settings Screen

#### 2.5.1 ASCII Wireframe (1920×1080 Native)

```text
+---------------------------------------------------------------------------------------------------+
| [<- BACK: ui.back]   SETTINGS (tr: ui.settings.title)                                             |
+---------------------------------------------------------------------------------------------------+
| CATEGORY TABS: [DISPLAY]               [AUDIO]               [GAMEPLAY]               [ABOUT/TIER] |
+---------------------------------------------------------------------------------------------------+
|                                                                                                   |
|  DISPLAY SETTINGS (tr: ui.settings.display)                                                       |
|                                                                                                   |
|  Resolution (tr: ui.settings.resolution)           [ 1920 x 1080 (16:9 Native)           |v]     |
|                                                                                                   |
|  Display Mode (tr: ui.settings.fullscreen)         [ Exclusive Fullscreen                 |v]     |
|                                                                                                   |
|  UI Scaling                                        [ 100% (Default)                       |v]     |
|                                                                                                   |
| ------------------------------------------------------------------------------------------------- |
|                                                                                                   |
|  AUDIO VOLUMES (tr: ui.settings.audio)                                                            |
|                                                                                                   |
|  Master Volume                                     [======|-------------]  80%                    |
|  BGM / Music                                       [=======|------------]  70%                    |
|  SFX / Combat Cues                                 [=========|----------]  90%                    |
|                                                                                                   |
| ------------------------------------------------------------------------------------------------- |
|                                                                                                   |
|  CONTENT TIERS (Roadmap §3 & Art Bible §4, owner 2026-11-12)                                       |
|  T0 is a tag only. T1 and T2 may both appear in the Steam/PC base game.                           |
|  Explicit content may affect play. The shipped settings string was not rewritten here.            |
|                                                                                                   |
+---------------------------------------------------------------------------------------------------+
| [RESTORE DEFAULTS: ui.settings.defaults]                               [SAVE & APPLY: ui.apply]   |
+---------------------------------------------------------------------------------------------------+
```

#### 2.5.2 Regions & Hierarchy
- **Header:** Back button (`ui.back`) and Settings title (`ui.settings.title`).
- **Category Tabs:** Horizontal tab bar switching between Display, Audio, Gameplay, and Content Tier Information.
- **Option Controls Form:** Grid of setting labels alongside OptionButton dropdowns and HSlider controls.
- **Content Tier Disclosure Box:** States the content tiers from GDD §4. *(Historical 2026-11-12 wording: T1 and T2 may both appear in the Steam/PC base game. **Superseded for Steam by owner decision 2026-11-24**, fix 4: on Steam, T1 ships in the base game, T2 ships as a separate Steam DLC depot with an off-Steam uncensored backup, and every scene is a layered T1/T2 slot; see [`game_design_document.md`](game_design_document.md) §4.)*
- **Footer:** Restore Defaults button and Save & Apply button.

#### 2.5.3 Data Bindings & Bridge Interfaces
- Queries Godot engine subsystems: `DisplayServer.window_get_size()`, `DisplayServer.window_set_mode()`, `AudioServer.set_bus_volume_db()`, `TranslationServer.set_locale()`.
- Does not invoke `RulesCore` rules logic.

#### 2.5.4 Visible Translation Keys
- `ui.settings.title`: "Settings"
- `ui.settings.display`: "Display"
- `ui.settings.resolution`: "Resolution"
- `ui.settings.fullscreen`: "Window Mode"
- `ui.settings.audio`: "Audio"
- `ui.settings.language`: "Language"
- `ui.settings.content_tier`: "Content Tiers"
- `ui.settings.defaults`: "Restore Defaults"
- `ui.apply`: "Apply"
- `ui.back`: "Back"

---

## 3. Interaction States & Control Affordances

All interactive UI elements must provide clear state feedback across the desktop input cycle:

### 3.1 Card Component Interaction States

```text
[NORMAL / IDLE]           [HOVER / FOCUSED]         [DISABLED / UNPLAYABLE]   [ARMING / SELECTED]
+---------------+         +---------------+         +---------------+         +---------------+
| (1) Strike    |         | (1) Strike    |         | (X) Strike    |         |*(1) Strike    |
|               |         |    [GLOW]     |         |    (DIMMED)   |         |   [TARGETING] |
| Deal 6 damage |         | Deal 6 damage |         | Deal 6 damage |         | Deal 6 damage |
+---------------+         +---------------+         +---------------+         +---------------+
Paper Fill                Elevated +40px            Desaturated `#4E536A`     Raised +80px
Default Border            Accent Outline            Cost Badge Red Tint       Amber Border `#F5A623`
```

1. **Normal / Idle:** Card rests in the hand tray. Full legibility; energy cost and card name clearly visible.
2. **Hover / Focused:**
   - Card elevates vertically by 40px above the hand plane.
   - Outline glows with current stance/band accent color (`Accent Composure` `#4E88E6` or `Accent Abandon` `#E05353`).
   - Card effect text expands to show full keyword tooltips (e.g., Weak definition, Climax mechanics).
3. **Disabled / Unplayable:**
   - Evaluated via dry-run probe: `_bridge_says_playable(hand_index)`.
   - Card is desaturated and dimmed to 50% opacity using `#4E536A`.
   - Energy cost badge tints red if player energy is insufficient (`state.energy < card.cost`).
   - Mouse cursor displays prohibited icon; click events are discarded without bridge submission.
4. **Arming / Selected:**
   - Triggered by clicking or dragging an active playable card.
   - Card elevates 80px; hand tray slightly dims.
   - Distinct amber targeting border (`#F5A623`) activates.

### 3.2 Targeting Modes & States

- **Single Enemy Targeting (`TargetMode::SingleEnemy`):**
  - When card is selected, an anime targeting reticle or bezier curve links the card to the mouse cursor.
  - Hovering a living enemy displays targeting brackets `[TARGET]` around the enemy frame.
  - Hovering a dead or invalid target displays a red crossed-out indicator (rejects action).
  - Clicking confirms `PlayCard` with `target_index`.
- **All Enemies Targeting (`TargetMode::AllEnemies`):**
  - Selecting the card highlights all living enemy frames simultaneously with a warning pulse.
  - Releasing or clicking in the arena confirms the play.
- **Self Targeting (`TargetMode::Self`):**
  - Selecting the card highlights the player HUD avatar with a defensive aura.
  - Clicking confirms the play.

### 3.3 Combat Phase & Lifecycle States

- **Player Phase Active:** Hand cards interactive; End Turn button enabled; arena allows targeting.
- **Enemy Phase Resolving:** Hand cards locked; End Turn button shows "Resolving..."; enemy intent badges pulse as actions execute sequentially (`rules-v0` §7 item 5).
- **Result State:**
  - Game loop halted on `outcome == "win"` or `"loss"`.
  - Arena inputs locked; modal Result Panel fades in over dimmed arena.
- **Restarting:** Clicking Restart instantiates encounter with `seed + 1`, resets HUD pools, clears results, and transitions cleanly into Turn 1 start.

---

## 4. Accessibility Specifications

Desktop usability across screen sizes and visual preferences requires strict multi-channel communication:

### 4.1 Typography & Sizing Standards

All layouts must scale proportionally between 1920×1080 (native) and 1280×720 (minimum supported windowed size):

| Element Type | Minimum Size at 1920×1080 | Minimum Size at 1280×720 | Line Height | Contrast Ratio |
|---|---|---|---|---|
| **Screen Headers** | 36px / 27pt | 26px / 20pt | 1.2 | ≥ 7:1 (AAA) against Dark |
| **Section Titles** | 28px / 21pt | 20px / 15pt | 1.25 | ≥ 7:1 (AAA) against Dark |
| **Card Names** | 22px / 16.5pt | 16px / 12pt | 1.2 | ≥ 7:1 (AAA) against Paper |
| **Card Effect Text** | 18px / 13.5pt | 13px / 10pt | 1.3 | ≥ 7:1 (AAA) against Paper |
| **Body & Readout Text** | 20px / 15pt | 14px / 10.5pt | 1.35 | ≥ 7:1 (AAA) against Surface |
| **HUD Numeric Badges** | 24px / 18pt | 17px / 13pt | 1.0 | ≥ 7:1 (AAA) against Fill |
| **Micro Labels & Subtext**| 14px / 10.5pt | 11px / 8pt | 1.2 | ≥ 4.5:1 (AA) against Surface |

*Rule:* No gameplay-critical text may render below 11px at 1280×720.

### 4.2 Multi-Channel Signaling (Color is Never the Sole Indicator)

Every state shift in combat must be communicated through **at least two independent channels** (Color + Shape/Icon + Text):

1. **Duelist Stance:**
   - **Channel 1 (Color):** Composure uses Blue `#4E88E6`; Abandon uses Red `#E05353`.
   - **Channel 2 (Shape/Icon):** Composure displays a Diamond/Shield icon `◆`; Abandon displays a Flame/Blade icon `▲`.
   - **Channel 3 (Text):** Explicit textual label `"Composure"` / `"Abandon"`.
2. **Allure Bands & Meter:**
   - **Channel 1 (Color):** Band colors transition from Blue (0–3) -> Gold (4–6) -> Crimson (7–10).
   - **Channel 2 (Tick Segments & Icons):** Discrete segmented ticks with Roman numerals (`I`, `II`, `III`) and bracket markers.
   - **Channel 3 (Text Readout):** Dedicated readout displaying numeric value and translated band name (`"Allure 5 · Neutral"`).
3. **Climax / Break Threshold (10):**
   - **Visual:** Flashing warning frame on the Allure track + "BREAK" / "CLIMAX" badge.
   - **Auditory:** Distinct threshold crossing sound effect.
   - **Functional Text:** Tooltip explicitly explains: "Enemy skips next intent; Allure drops to 5".
4. **Card Playability:**
   - Playable: Full color + standard elevation + active cursor.
   - Unplayable: 50% opacity dimming + red tint on cost badge + padlock icon on cost badge.

---

## 5. Open Questions for the Owner

The following items are open design choices reserved for owner decision before UI implementation in RP-7C:

1. **Card Frame Aspect Ratio & Hand Geometry**
   - **TBD (owner):**
     - Option A: Standard physical card ratio (2.5" × 3.5" / 1:1.4 aspect ratio) in a flat horizontal row.
     - Option B: Taller anime/tarot framing (1:1.6 aspect ratio) in a slight curved fan.

2. **Card Targeting Interaction Model**
   - **TBD (owner):**
     - Option A: Click-to-select card, then click enemy target (best for touch/accessibility).
     - Option B: Drag-and-drop / drag-to-aim targeting arrow (standard desktop deckbuilder feel).
     - Option C: Both supported interchangeably.

3. **Enemy Visual Form Factor in Prototype v0**
   - **TBD (owner):**
     - Option A: Standing anime chibi / combat sprite standing on arena stage.
     - Option B: Anime combat bust portrait inside a tactical frame.
     - Option C: Enemy presented as a tarot/card frame with intent badges on top.

4. **Dual-Faced Card Presentation for P-B Stance**
   - **TBD (owner):**
     - Option A: Vertically split card face (Composure upper half, Abandon lower half; active stance highlighted).
     - Option B: Single face that dynamically flips / morphs when stance changes (active face only).
     - Option C: Dual tabs showing both titles and effects side-by-side.

5. **Allure Meter Visual Form Factor**
   - **TBD (owner):**
     - Option A: Horizontal central rail across the middle of the screen (separating duelist and opponent).
     - Option B: Circular tension dial / compass gauge positioned next to player avatar.

6. **Combat Card Browser Access**
   - **TBD (owner):**
     - Option A: Standalone browser accessible only from the Main Menu.
     - Option B: Card browser also accessible during combat via clicking the Draw/Discard pile counters or Escape menu.

7. **Audio Channels & Feedback Placeholder Cues**
   - **TBD (owner):**
     - Option A: Three standard channels (Master, BGM, SFX) in Settings.
     - Option B: Four channels (Master, BGM, SFX, Voice/Dialogue) anticipating anime character lines.

---

## 6. Owner Decisions (2026-10-14)

These answers replace the options in §5. Where an answer says "architect for switching", the code must keep the choice behind one swappable component so it can change later without rewriting the screen.

1. **Card frame and hand geometry:** Option B. Taller anime framing at **1:1.6**, in a slight curved fan. Card art assets must be regenerated at 1:1.6.
2. **Targeting:** Option C. Click-to-select then click the target, and drag-to-aim, both supported.
3. **Enemy form:** Both. A standing combat sprite on the arena (Option A), with a **character art card below the sprite**. The character art card is a separate asset in the manifest.
4. **P-B dual-faced card presentation:** Option B (single face that flips with the stance). Architect the face presentation so it can switch to Option A (split face) or Option C (dual tabs) later without changing the card's data or the bridge calls.
5. **Allure meter form:** Option A. Horizontal central rail across the middle of the screen.
6. **Card browser access:** Option B. Available from the main menu and during combat (pile counters or the Escape menu).
7. **Audio channels:** Option A for now. Master, BGM, SFX.

**Consequences for the tasks:**
- Card art and enemy art must be regenerated at the new frame ratio (1:1.6 for cards). Character art cards are new assets.
- The card frame, the hand fan, targeting, the browser (from combat as well) and the P-B face presentation are all in scope for the implementation issue.
