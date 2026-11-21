# Owner acceptance (#14, #40)

One editor session on Godot 4.7.2. Main scene: `res://scenes/main.tscn`.
The headless rows already pass. Do not re-prove them. Check only the manual list.

## Already covered headlessly

### P-A fight, dealt hand to a visible result (#14)

`game/tests/fight_outcome_smoke.gd`

- `start_fight` loads the P-A run through `RulesCore` and steps `start_turn`, so the hand is the dealt hand. Hand + draw + discard is 24. The first card title is its `card.<id>` line from `game/i18n/strings.csv`.
- Enabled cards, then End turn, run until the snapshot `outcome` is `win`. The result panel is visible, the label is `battle.outcome.win`, End turn is disabled, and a later play or end turn does not change the outcome.
- Player HP set to 1, then End turn: `outcome` is `loss`, the panel is visible, the label is `battle.outcome.loss`.
- Restart uses seed + 1, `outcome` is `ongoing`, and energy, player HP, and the first enemy's HP match an independent `load_encounter` + `start_turn`. The result panel hides.
- At that fight start, snapshot `allure_band` equals `allure_band` from a second `RulesCore` that loads `res://data/runs/p_a_run.json` with the same seed and steps `start_turn`. `Root/Readout` and the Allure rail readout (`Root/AllureRail/Layout/Readout`) both contain that band's name (`battle.allure.band.composure`, `battle.allure.band.neutral`, or `battle.allure.band.abandon`). The rail is visible.

`game/tests/grey_box_fight_smoke.gd` checks one `play_card` and one end turn against an independent `RulesCore.step` (energy and first enemy HP). A drag or armed click on an enemy at 0 HP does not submit a play.

`game/tests/run_smoke.gd` drives the three-fight P-A run to a run win, then a loss. That run is #19, not the #14 single-fight gate.

### Browser filters and in-session settings (#40)

`game/tests/screens_smoke.gd`. Not duplicated elsewhere in this pass.

- Filters: All shows 20 ids, Shared shows 12 (includes `advance`), Allure shows 8 (includes `tempt`; does not include `strike` or `advance`), cost 0 keeps a 0-cost card. Each chip's caption includes the count and the active mark.
- Inspector on `advance`: title `card.advance`, cost line includes energy, primary and secondary effect lines, tier line, preview texture `card.advance.art`.
- Settings labels for resolution, UI scale, and language; Display and Audio tab marks and pages; About tier lines. `change_master(0.4)` is still 0.4 on that screen and on a second settings screen in the same process.
- After a driven win, `Root/Result` is visible, the outcome text is `battle.outcome.win`, and Restart is visible.
- Hand fan positions, from mouse-enter notifications rather than a real cursor: hover lift 40px, armed lift 80px, armed opacity 0.72, hover and armed border colors.

## Manual

A headless smoke cannot see these. From the main menu, open the P-A fight (`ui.menu.prototype_pa` or the fight button). Both set prototype `p_a` and load `res://scenes/battle/grey_box_fight.tscn`.

- [ ] **Hover lift.** Hover a hand card. It should rise and take the accent outline. `game/scripts/ui/hand_fan.gd` also arcs the fan (`sin * 24` px) and rotates each card from -0.12 to 0.12 rad. The smoke does not check that arc, and it never moves a real mouse. E1 has one living enemy, so a click plays immediately (`grey_box_fight.gd` arms only when more than one living enemy remains). You will not see the armed raise on E1. The 80px armed raise is the headless measurement above.
- [ ] **Drag targeting.** Drag a playable card onto the living enemy and release. It should play on that enemy. `card_frame.gd` treats a left-button move past 12px as a drag and emits the release point. The fight plays the card when that point is inside a living enemy. No curve, reticle, or `Line2D` is drawn. The layout brief (`docs/design/ui_layout_v0.md` §3.2) describes a reticle or bezier curve; the fight does not draw one. Dead-enemy rejection is already in `grey_box_fight_smoke.gd`.
- [ ] **Window mode.** Settings, Display, Window Mode (`ui.settings.window.windowed` or `ui.settings.window.fullscreen`), then Apply (`ui.apply`). The window should change. The dropdown alone does not: only Apply calls `SessionSettings.apply`. That call skips `DisplayServer` when the server is headless, which is why no smoke covers it. Window mode is not written to disk (`game/scripts/ui/session_settings.gd`); the value lasts for the process. Only the telemetry choice is persisted to `user://settings.cfg`.
- [ ] **Art.** Look at the main-menu backdrop, the fight backdrop, a card, and the E1 sprite with the character card under it. The smokes only check that those nodes use the asset-manifest textures. #14 asks for T1 placeholders, not a finished art pass. This row is whether those placeholders are acceptable.
- [ ] **Sound.** No script under `game/scripts` plays an audio stream. Master, BGM, and SFX sliders store a volume; Apply pushes that volume to the buses. The layout brief §4.2 names a threshold-crossing sound. It is not played. Confirm the fight stays silent.

## P-B

Stance prototype (#15, #20). From the main menu, `ui.menu.prototype_pb` sets prototype `p_b` and loads `res://scenes/battle/grey_box_fight.tscn`.

### Already covered headlessly

`game/tests/p_b_run_smoke.gd`

- `_assert_two_faced_card`: `weave_strike` has composure and abandon faces. The frame art texture is not null. Binding at stance 0 sets the active face key to `composure`, shows the inactive face without hover, and sets the mark to `battle.stance.mark.composure`. Binding at stance 1 sets the key to `abandon` and changes the mark to `battle.stance.mark.abandon`.
- A P-B fight hides `Root/AllureRail` and shows `Root/StanceRail`.
- `_assert_browser_faces`: the P-B browser lists `weave_strike`. The inspector text includes `ui.card_browser.face.composure` and `ui.card_browser.face.abandon`.
- `_assert_run_header`: the HUD fight index is `battle.fight_index` for fights 1, 2, and 3 of 3.
- The driven three-fight run shows `battle.outcome.win` after the first fight, then `battle.outcome.run_win` after the third, with snapshot `run_finished` and `run_won`.
- That drive sees at least one stance flip (bridge event kind 13, or a changed `stance`). On that flip, a faced hand card's `active_face` is `abandon` when `stance` is not 0, and `composure` when it is.
- `_assert_stance_readout`: at that fight start, snapshot `stance` equals `stance` from a second `RulesCore` that loads `res://data/cards/p_b`, `res://data/decks/p_b_full.json`, and `res://data/runs/p_b_run.json` with the same seed and steps `start_turn`. The name is not a fixed 0. Non-zero uses `battle.stance.abandon`; otherwise `battle.stance.composure`. `Root/Readout` and the stance rail label `Root/StanceRail/Layout/Stance` both contain that name. The rail has no node named `Readout`; `Layout/Stance` is the name the player sees.
- `_assert_loss`: a new `start_fight` sets player HP to 1 and ends the turn. Snapshot `outcome` is `loss`, `Root/Result` is visible, and `Root/Result/Outcome` is `battle.outcome.loss`. This is not a second three-fight win.

### Manual

A headless smoke cannot see these. Open P-B from the main menu (`ui.menu.prototype_pb`).

- [ ] **Face arts.** Each card binds one texture, `card.<id>.art` (`card_frame.gd` `_bind_art`). There is no second face image. The two faces on screen are `Layout/Body` (active text) and `Layout/OtherFace` (inactive text), plus `Layout/Top/FaceMark` (`battle.stance.mark.composure` or `battle.stance.mark.abandon`). Both text faces stay visible without hover (`CardFace.STYLE` is `B`). Look at a two-faced card, such as Weave Strike, and decide whether those faces read as different stances. The smoke only checks that the one texture is non-null and that the mark strings match.
- [ ] **Flip.** Play a composure face that flips. Weave Strike's composure face deals damage, then `flip_stance`. The card, `Root/StanceRail/Layout/Stance`, and `Root/Readout` rebind on the next refresh. No `Tween` or `AnimationPlayer` is in `game/scenes` or `game/scripts`. Decide whether that change is understandable. The smoke checks the mark, `active_face`, and that a flip happened. It does not watch the screen.
- [ ] **Drag onto an enemy.** Drag a playable card onto the living enemy and release. `card_frame.gd` treats a left-button move past 12px as a drag and emits the release point. The fight plays the card when that point is inside a living enemy (`grey_box_fight.gd` `_on_card_drag_released`). No curve, reticle, or `Line2D` is drawn. E1 has one living enemy, so a click plays immediately.
- [ ] **Sound.** No script under `game/scripts` plays an audio stream, including `stance_rail.gd` and `card_face.gd`. Master, BGM, and SFX sliders store a volume; Apply pushes that volume to the buses (`session_settings.gd`). A stance flip does not play a sound. The layout brief §4.2 names a threshold-crossing sound. It is not played. Confirm the P-B fight stays silent.
