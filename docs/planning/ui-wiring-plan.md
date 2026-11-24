# UI art wiring plan (battle HUD, enemy intent, rails)

**Status: sections 1 to 3 WIRED (owner approved); section 4 is the allure rail, also wired in the
same pass.** Every step keeps the existing text, so a missing PNG leaves the old behaviour.

Wired, with tests (`hud_strip_icons_smoke.gd`, `enemy_card_glyphs_smoke.gd`, `rails_icons_smoke.gd`,
registered in CI and `local_run.sh`):

- `hud_strip`: `HpIcon`, `BlockIcon`, `EnergyIcon`, `StanceIcon` (TextureRect siblings placed
  before each label in `Layout/Row`, created once). With the icon the label shows only the number
  (`31/40`, `7`, `3`); without it the old `tr()` prefix returns. Stance keeps mark and name.
  Not done: Allure line icons (the label sits in a VBox, an icon would need a new HBox and change
  the `Layout/Allure` path; the allure rail carries the band icon instead) and the pile row.
- `enemy_card`: new `Layout/IntentRow` holds one `HudIcons.make_chip` per action via
  `IntentGlyphs.glyphs_for_row`. The `Intent` label is hidden only when every chip has an icon and
  a known intent. Bug check: the native bridge normalises cycle steps to arrays with int intents,
  so snapshots were fine, but encounter JSON uses a single object per step with string intents and
  `bind()` would have failed on such a row (Dictionary assigned to an Array, string intent read as
  0). Fixed minimally: a Dictionary step is wrapped in an array and string intent names map to codes.
- `stance_rail`: `StanceIcon` (face composure/abandon) anchored at the left edge of
  `Layout/Stance`. `allure_rail`: `BandIcon` (face by band) at the left edge of `Layout/Readout`.
  Icons are children of the labels, so node paths, text, ticks and marks are unchanged. The tick
  glyphs and `ALLURE_DOWN` ideas below are not done.

Icon ids all resolve through `Icons.load_icon` (PNG at `art/ui/icons/png/<short>_128.png`).
`hp`, `deck`, `face_neutral` have PNGs but no manifest entry; the loader finds them by path.

## 1. hud_strip (`scenes/ui/hud_strip.tscn`, `scripts/ui/hud_strip.gd`)

Current paths: `Layout/Row/Hp`, `Layout/Row/Block`, `Layout/Row/Energy`, `Layout/Row/Stance`
(all Labels in HBox `Layout/Row`), `Layout/Allure`, `Layout/Climax` (Labels in `Layout`).

1. In `hud_strip.gd` add `const HudIcons := preload("res://scripts/ui/hud_icons.gd")`.
2. Add `var _chips := {}` and a helper `_chip(key, icon_id, parent, before_label)`: on first call
   `HudIcons.make_chip(icon_id, "", "")`, `parent.add_child(chip)`, `parent.move_child(chip, before_label.get_index())`,
   store in `_chips[key]`.
3. Smallest change, keep the Labels as the text source: for Hp, Block, Energy insert only an icon
   (`TextureRect`) before each Label with `Icons.apply_to(rect, HudIcons.HP / BLOCK / ENERGY)`;
   when `apply_to` returns false keep the label as is. When it returns true, strip the prefix by
   setting `$Layout/Row/Hp.text = "%d/%d" % [hp, hp_max]` (drop `tr("battle.hp")`), likewise Block
   and Energy (`"%d"`).
4. Stance label (`Layout/Row/Stance`, line `$Layout/Row/Stance.text = ...`): add icon
   `HudIcons.stance_icon_id(stance)` before it; keep `tr(stance_name)` text, drop `tr("battle.stance")` and the mark when the icon loaded.
5. Allure label (`Layout/Allure`): icon `HudIcons.ALLURE`, band icon `HudIcons.band_icon_id(band)`.
6. Optional new row for piles (deck, discard, draw, energy_next) only if `state` carries counts;
   check `game/scripts/battle` snapshot keys first, do not invent them.
7. Test: extend an existing HUD smoke (find with `grep -l hud_strip game/tests`) to assert the icon
   rect is visible and the text still contains the number.

## 2. enemy_card (`scenes/ui/enemy_card.tscn`, `scripts/ui/enemy_card.gd`)

Current paths: `Layout/Sprite`, `Layout/Title`, `Layout/Target`, `Layout/Art`, `Layout/Hp`,
`Layout/Block`, `Layout/Intent` (Label). `bind()` builds `labels` via `_intent_label(action)` and sets
`$Layout/Intent.text = " + ".join(labels)`.

1. In the scene add `[node name="IntentRow" type="HBoxContainer" parent="Layout"]` after `Intent`
   (`layout_mode = 2`, `mouse_filter = 2`). Keep the `Intent` Label as text fallback.
2. In `enemy_card.gd` add `const IntentGlyphs := preload("res://scripts/ui/intent_glyphs.gd")` and
   `const HudIcons := preload("res://scripts/ui/hud_icons.gd")`.
3. In `bind()`, after `$Layout/Intent.text = ...`, add:
   `_bind_intent_glyphs(actions)`. NOTE `actions` may be a cycle step that is a Dictionary in encounter
   JSON; use `IntentGlyphs.glyphs_for_row(row)` instead of reusing `actions` (it handles both shapes).
4. `_bind_intent_glyphs(row)`: free children of `$Layout/IntentRow`; for each `g` in
   `IntentGlyphs.glyphs_for_row(row)` add `HudIcons.make_chip(g.icon_id, g.amount_text, tr(...label...))`.
   Hide `$Layout/Intent` only if every chip has `has_icon` meta true; else leave the text visible.
5. Unknown intents give `IntentGlyphs.FALLBACK_ICON` (charge) with empty amount; the text label stays
   the source of truth for those.
6. Test: bind a row with `intent_times = 2` and assert a `multi_hit` chip with text `5x2`.

## 3. stance_rail (`scenes/ui/stance_rail.tscn`, `scripts/ui/stance_rail.gd`)

Current paths: `Layout/Stance` (Label), `Layout/Passive` (Label), `Layout/ComposureTick`,
`Layout/AbandonTick` (ColorRect; a `Mark` Label child is added by `_ensure_mark`).

1. Add `const HudIcons` preload. In `_ensure_mark` nothing changes.
2. In `bind()` after the tick colors, for each tick add (once) a `TextureRect` child named `Glyph`
   (centered, 14px, mouse ignore) via `Icons.apply_to(glyph, HudIcons.FACE_COMPOSURE)` on
   `ComposureTick` and `HudIcons.FACE_ABANDON` on `AbandonTick`.
3. If the glyph loaded, set that tick's `Mark.text = ""` for the inactive tick and keep
   `tr("battle.tick.active")` text only for the active one, so state is still readable without color.
4. Optional: `Layout/Stance` gets a leading `HudIcons.STANCE_FLIP` icon when the stance just changed.

## 4. allure_rail (`scenes/ui/allure_rail.tscn`, `scripts/ui/allure_rail.gd`)

Current paths: `Layout/Readout` (Label), `Layout/Ticks/T0` .. `T10` (ColorRect, each with a `Mark`
Label), `Layout/Climax` (Label).

1. Add `const HudIcons` preload.
2. Insert a `TextureRect` named `BandIcon` into `Layout` before `Readout` (create in `bind()` when
   absent, like `_ensure_mark`), set with `Icons.apply_to(rect, HudIcons.band_icon_id(band))`.
3. For the leading tick `T0` use `HudIcons.ALLURE`; when allure dropped since the last bind, show
   `HudIcons.ALLURE_DOWN` next to `Readout` for one bind (needs the previous value stored in a member).
4. Keep `Readout.text` unchanged. Ticks keep their `battle.tick.filled/empty` marks.

## Checks after wiring

- `GODOT --path game --headless --script res://tests/hud_icons_smoke.gd` and `intent_glyphs_smoke.gd`
- the existing smoke tests for hud_strip, enemy_card and rails (`grep -l "hud_strip\|enemy_card\|stance_rail\|allure_rail" game/tests`)
- Remove the matching rows from `docs/planning/ui-screens-inventory.md` as each is wired.
