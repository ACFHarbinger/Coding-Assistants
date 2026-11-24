# UI screens inventory: what each scene uses and what it still lacks (T206, Claude)

**Date:** 2026-11-24. Method: read `game/scenes/**` and `game/scripts/ui/**` and grep which scripts call the icon helpers (`Icons`, `KeywordChips`, `RelicIcons`, `CardFrames`) or load the widget theme. Guidelines only; the owner ranks.

## What the art set offers today

48 icon SVGs (cost, hp, energy, energy_next, deck, discard, draw, block, damage, attack_block, stance/allure/face icons, status icons, keyword icons and so on), 3 card frames (common, uncommon, rare), 5 widgets (buttons x3, panel, tooltip) applied as `themes/rogue_play_widgets.tres`, a card back and 4 rarity pips, 6 map-node icons, 6 relic icons. Draft/locked state: `just assets-status`.

## Per scene

| scene | script | uses the new assets? | what it still lacks |
| --- | --- | --- | --- |
| `battle/grey_box_fight.tscn` | `battle/grey_box_fight.gd`, `ui/hand_fan.gd` | base theme only; no icon helper in `hand_fan.gd` | player HP/energy readout icons, draw/discard pile icons, end-turn button on the widget theme, card back for the draw pile |
| `ui/hud_strip.tscn` | `hud_strip.gd` (49 lines, no icon calls) | no | `hp`, `energy`, `energy_next` icons exist and are unused here: the most visible gap |
| `ui/enemy_card.tscn` | `enemy_card.gd` (reads `intent`, `intent_amount`, `intent_times`) | no icon helper | intent glyphs (attack, block, buff, debuff) with amount badge; `damage`, `block`, `multi_hit` icons exist but are not wired |
| `ui/card_frame.tscn` | `card_frame.gd`, `keyword_chips.gd` | **yes**: rarity 9-slice frames and keyword chips | card-type emblem (attack/skill/power), rarity pip, card back in hand/pile |
| `ui/card_browser.tscn` | `card_browser.gd` | **yes**: widget theme and icons | none obvious |
| `ui/allure_rail.tscn` | `allure_rail.gd` (labels only) | no | `allure`/`allure_down` icons and a meter frame |
| `ui/stance_rail.tscn` | `stance_rail.gd` (labels only) | no | `stance_flip` and face icons (`face_abandon`, `face_composure`, `face_neutral`) beside the stance label |
| `ui/relic_strip.tscn` | `relic_strip.gd` | **yes**: relic icons, widget theme | only 6 relic icons; no relic data live yet |
| `map/map_node.tscn` | `map/map_node.gd` | **yes**: map node icons | route lines, node states (visited/locked) |
| `ui/result_panel.tscn` | `result_panel.gd` (no icon calls) | no | victory/defeat banner art, reward icons; panel widget not applied |
| `ui/settings.tscn` | `settings_screen.gd` (353 lines, 18 buttons) | base theme | checkbox, slider, toggle widgets (planned set) |
| `ui/first_run_notice.tscn` | `first_run_notice.gd` | base theme | panel widget |
| `ui/pile_viewer` (script only) | `pile_viewer.gd` | no | `deck`/`discard` icons in headers |
| `dev/clip_player.tscn`, `dev/clip_viewer.tscn` | dev tools | n/a | none (developer only) |

## Ranked by what a player sees most

1. **Battle HUD** (`hud_strip`, `hand_fan`): HP, energy and pile icons are drawn but not wired. Highest visibility, cheapest fix.
2. **Enemy intent** (`enemy_card`): the most important combat information is numbers; intent glyphs are the main missing art.
3. **Stance and allure rails**: core mechanic readouts without icons.
4. **Result panel**: end-of-fight screen, no art.
5. **Settings and notices**: widget theme not applied everywhere; checkbox/slider set still to draw.
6. **Map**: icons wired; connectors and node states missing.

## Suggested next tasks (for the owner to approve)

- Wire existing `hp`, `energy`, `energy_next`, `deck`, `discard`, `draw` icons into `hud_strip` and `pile_viewer` (no new art).
- Draw intent glyphs and wire them into `enemy_card`.
- Wire stance/allure icons into the two rails.
- Apply the widget theme to `result_panel`, `first_run_notice` and `settings`.
