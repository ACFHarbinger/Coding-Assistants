extends Control

## Grey-box fight. Presentation only: every mutation is `RulesCore.step`.

const EVENT_CARD_PLAYED := 5
const FEEDBACK_SCRIPT := preload("res://scripts/battle/combat_feedback.gd")
const LOG_SCRIPT := preload("res://scripts/ui/combat_log.gd")
const PILE_SCRIPT := preload("res://scripts/ui/pile_viewer.gd")
const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const ENEMY_SCENE := preload("res://scenes/ui/enemy_card.tscn")
const BROWSER_SCENE := preload("res://scenes/ui/card_browser.tscn")
const SETTINGS_SCENE := preload("res://scenes/ui/settings.tscn")
const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")
const FocusOrder := preload("res://scripts/ui/focus_order.gd")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")

## Hub content applied to every run start (#184). Placeholder numbers only.
const HUB_DIR := "res://data/hub"

const Sfx := preload("res://scripts/audio/sfx_player.gd")

@onready var _audio := Sfx.new()
var _rules: Object
var _state: Dictionary = {}
var _fight_seed: int = 1
var _armed_index := -1
var _hovered_enemy := -1
var _enemy_hover_locked := false
var _any_playable := false
var _exhausted: Array = []
## #189: run-end payout is applied exactly once per run, from the replay log.
var _payout_done := false
## #194: last applied run-end payout {won, scrip, seals} for the result panel.
var _last_payout: Dictionary = {}


func _ready() -> void:
	add_child(_audio)
	GameI18n.install_csv()
	CrashNote.install(self)
	_bind_backdrop()
	_ensure_feedback()
	_ensure_log()
	$Root/EndTurn.mouse_entered.connect(_audio.play_ui.bind("hover"))
	$Root/EndTurn.pressed.connect(_audio.play_ui.bind("click"))
	$Root/EndTurn.text = tr("battle.end_turn")
	$Root/EndTurn.pressed.connect(_on_end_turn_pressed)
	$Root/HandLabel.text = tr("battle.hand")
	$Root/EnemiesLabel.text = tr("battle.enemies")
	$Root/Result/Restart.text = tr("battle.restart")
	$Root/Result/Restart.pressed.connect(restart)
	$Root/Result/NextFight.text = tr("battle.next_fight")
	$Root/Result/NextFight.pressed.connect(next_fight)
	$Root/Result/ReturnMenu.text = tr("ui.menu.return_menu")
	$Root/Result/ReturnMenu.pressed.connect(_return_to_menu)
	$Root/Header/Settings.text = tr("ui.menu.settings")
	$Root/Header/Settings.pressed.connect(_open_settings)
	$Root/Piles.pressed.connect(_open_piles)
	start_fight(1)


func _bind_backdrop() -> void:
	if not has_node("Backdrop"):
		return
	var bg_tex := AssetManifest.load_texture("background.fight_arena.art")
	if bg_tex != null:
		if $Backdrop is TextureRect:
			$Backdrop.texture = bg_tex
		if $Backdrop.has_node("Fallback"):
			$Backdrop/Fallback.visible = false
	else:
		if $Backdrop is TextureRect:
			$Backdrop.texture = null
		if $Backdrop.has_node("Fallback"):
			$Backdrop/Fallback.visible = true


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		_release_rules()


func _exit_tree() -> void:
	_release_rules()


func _release_rules() -> void:
	if _rules != null:
		_rules.free()
		_rules = null


func fight_seed() -> int:
	return _fight_seed


func restart() -> void:
	start_fight(_fight_seed + 1)


func _return_to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func start_fight(fight_seed: int) -> void:
	_fight_seed = fight_seed
	_armed_index = -1
	_payout_done = false
	_last_payout = {}
	_reset_fight_presentation()
	_release_rules()
	if not ClassDB.class_exists("RulesCore"):
		$Root/Readout.text = tr("battle.error")
		return
	_rules = ClassDB.instantiate("RulesCore")
	var cards_dir := SessionSettings.cards_dir()
	var deck_path := SessionSettings.deck_path()
	var run_path := SessionSettings.run_path()
	if not bool(_rules.call("load_catalog_dir", cards_dir, deck_path)):
		$Root/Readout.text = tr("battle.error")
		return
	# #184: attach the profile saved under user://profile.json (safe default when
	# missing/invalid) plus the hub content, so the run start applies the capped
	# power ceiling and the wins-keyed ascension entry.
	var profile := ProfileStore.load_profile()
	var applied: Variant = _rules.call("apply_profile", ProfileStore.serialize_profile(profile), HUB_DIR)
	if typeof(applied) != TYPE_DICTIONARY or not bool(applied.get("ok", false)):
		push_warning("grey_box_fight: apply_profile failed; retrying with the empty default profile")
		applied = _rules.call("apply_profile", ProfileStore.serialize_profile(ProfileStore.default_profile()), HUB_DIR)
		if typeof(applied) != TYPE_DICTIONARY or not bool(applied.get("ok", false)):
			push_warning("grey_box_fight: hub content unavailable; running without profile effects")
	# #194: feed the Annex Command Table ascension dial into the run start
	# through the same core call; the bridge clamps it to the unlocked levels.
	if typeof(applied) == TYPE_DICTIONARY and bool(applied.get("ok", false)):
		var dial: Variant = _rules.call("set_ascension_wins", SessionSettings.get_ascension_wins())
		if typeof(dial) == TYPE_DICTIONARY and bool(dial.get("ok", false)):
			print(
				"ascension_dial: wins=%d entry=%s enemy_stat_pct=%d"
				% [int(dial.get("wins", 0)), str(dial.get("ascension_id", "")), int(dial.get("enemy_stat_pct", 100))]
			)
	var loaded: Variant = _rules.call("load_run", run_path, fight_seed)
	if typeof(loaded) != TYPE_DICTIONARY:
		$Root/Readout.text = tr("battle.error")
		return
	var snapshot: Dictionary = loaded
	if snapshot.get("ok", true) == false:
		$Root/Readout.text = tr("battle.error")
		return
	_state = snapshot
	# Debug line only (#184): the replay header pins seed, content version and
	# the frozen profile snapshot hash for this run.
	print("replay_header: ", str(_state.get("replay_header", "")))
	TelemetryLog.begin_run(fight_seed, deck_path, str(_rules.call("version")), run_path, _state)
	_commit(_rules.call("step", _state, {"kind": "start_turn"}), {"kind": "start_turn"})


func snapshot() -> Dictionary:
	return _state.duplicate(true)


## #194: the last run-end payout applied through ProfileStore ({} while running).
func last_payout() -> Dictionary:
	return _last_payout.duplicate(true)


func replace_snapshot(state: Dictionary) -> void:
	_state = state.duplicate(true)
	_refresh()


func play_card(hand_index: int, target_index: int = 0) -> void:
	if _rules == null or _fight_over():
		return
	var action := {
		"kind": "play_card",
		"hand_index": hand_index,
		"target_index": target_index,
	}
	_commit(_rules.call("step", _state, action), action)
	_armed_index = -1


func next_fight() -> void:
	if _rules == null:
		return
	var loaded: Variant = _rules.call("next_fight")
	if typeof(loaded) != TYPE_DICTIONARY:
		return
	var snapshot: Dictionary = loaded
	if snapshot.get("ok", true) == false:
		return
	_armed_index = -1
	_reset_fight_presentation()
	_state = snapshot
	TelemetryLog.begin_fight(_state)
	_commit(_rules.call("step", _state, {"kind": "start_turn"}), {"kind": "start_turn"})


func end_turn() -> void:
	if _rules == null or _fight_over():
		return
	_armed_index = -1
	if _commit(_rules.call("step", _state, {"kind": "end_turn"}), {"kind": "end_turn"}):
		if not _fight_over():
			_commit(_rules.call("step", _state, {"kind": "start_turn"}), {"kind": "start_turn"})


func _on_end_turn_pressed() -> void:
	if _rules == null or _fight_over():
		return
	if _should_confirm_end_turn():
		_open_end_turn_confirm()
		return
	end_turn()


func _should_confirm_end_turn() -> bool:
	if not SessionSettings.is_confirm_end_turn():
		return false
	if int(_state.get("energy", 0)) <= 0:
		return false
	return _any_playable


func _commit(result: Variant, action: Dictionary = {}) -> bool:
	if typeof(result) != TYPE_DICTIONARY:
		return false
	var nxt: Dictionary = result
	if nxt.get("ok", true) == false:
		return false
	var before := _state
	_state = nxt
	# #184: the replay header is run metadata, not step output — keep it on the
	# live snapshot across commits.
	if str(before.get("replay_header", "")) != "":
		_state["replay_header"] = before["replay_header"]
	_maybe_pay_run_end()
	_play_step_audio(before, _state)
	TelemetryLog.observe(before, _state, action)
	_refresh()
	if has_node("Feedback"):
		$Feedback.present(before, _state)
	record_presentation(before, _state)
	return true


func _play_step_audio(before: Dictionary, after: Dictionary) -> void:
	# A turn can draw a whole hand or hit several targets in a single step.
	var cues := {}
	for event in after.get("events", []):
		match int(event.get("kind", 0)):
			LOG_SCRIPT.KIND_DRAWN:
				cues["card_draw"] = true
			LOG_SCRIPT.KIND_PLAYED:
				cues["card_play"] = true
			LOG_SCRIPT.KIND_DAMAGE:
				if int(event.get("b", 0)) > 0:
					cues["hit"] = true
			LOG_SCRIPT.KIND_BLOCK_GAINED:
				if int(event.get("a", 0)) > 0:
					cues["block"] = true
			LOG_SCRIPT.KIND_HEALED:
				if int(event.get("a", 0)) > 0:
					cues["heal"] = true
	for cue in cues:
		_audio.play(cue)
	if after.get("outcome") != before.get("outcome"):
		match after.get("outcome"):
			"win":
				_audio.play_music("victory")
			"loss":
				_audio.play_music("defeat")


## #189: when the replay log says the run is finished, pay Annex Scrip and
## Exam Seals exactly once. The payout is computed in the core from the replay
## (never from a client report) plus the frozen profile snapshot, and is
## persisted through ProfileStore so the Annex screen shows it.
func _maybe_pay_run_end() -> void:
	if _payout_done or _rules == null:
		return
	if not bool(_state.get("run_finished", false)):
		return
	_payout_done = true
	var profile := ProfileStore.load_profile()
	var paid: Variant = _rules.call("apply_run_payout", ProfileStore.serialize_profile(profile))
	if typeof(paid) != TYPE_DICTIONARY or not bool(paid.get("ok", false)):
		push_warning("grey_box_fight: run payout failed; profile not updated")
		return
	var updated := ProfileStore.parse_profile(str(paid.get("profile_json", "")))
	if updated.is_empty():
		push_warning("grey_box_fight: payout returned an unparsable profile; not saving")
		return
	if ProfileStore.save_profile(updated) != OK:
		push_warning("grey_box_fight: could not persist the run payout")
		return
	_last_payout = {
		"won": bool(paid.get("won", false)),
		"scrip": int(paid.get("scrip", 0)),
		"seals": int(paid.get("seals", 0)),
	}
	if int(_last_payout.scrip) > 0 or int(_last_payout.seals) > 0:
		_audio.play("coin")
	print(
		"run_payout: won=%s scrip=%d seals=%d points=%d wins=%d"
		% [
			str(paid.get("won", false)),
			int(paid.get("scrip", 0)),
			int(paid.get("seals", 0)),
			int(updated.get("points", 0)),
			int(updated.get("wins", 0)),
		]
	)


func _bridge_says_playable(hand_index: int) -> bool:
	if _rules == null:
		return false
	var targets := _living_enemy_indexes()
	var action := {
		"kind": "play_card",
		"hand_index": hand_index,
		"target_index": targets[0] if not targets.is_empty() else 0,
	}
	var probe: Variant = _rules.call("preview_step", _state, action)
	if typeof(probe) != TYPE_DICTIONARY:
		return false
	var nxt: Dictionary = probe
	if nxt.get("ok", true) == false:
		return false
	for event in nxt.get("events", []):
		if typeof(event) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = event
		if int(row.get("kind", 0)) == EVENT_CARD_PLAYED:
			return true
	return false


func _fight_over() -> bool:
	var outcome := str(_state.get("outcome", "ongoing"))
	return outcome == "win" or outcome == "loss"


func _allure_band_key() -> String:
	var band := int(_state.get("allure_band", 0))
	if band == 2:
		return "battle.allure.band.abandon"
	if band == 1:
		return "battle.allure.band.neutral"
	return "battle.allure.band.composure"


func _encounter_header_key(encounter_id: String, fight_index: int) -> String:
	match encounter_id:
		"e1_sparring_partner":
			return "battle.encounter.name"
		"e2_street_duelist":
			return "battle.encounter.e2"
		"e3_twin_blades":
			return "battle.encounter.e3"
	if fight_index == 1:
		return "battle.encounter.e2"
	if fight_index == 2:
		return "battle.encounter.e3"
	return "battle.encounter.name"


func _refresh() -> void:
	var stance_key := "battle.stance.composure"
	if int(_state.get("stance", 0)) != 0:
		stance_key = "battle.stance.abandon"
	$Root/Readout.text = (
		tr("battle.format.game_state")
		% [
			tr("battle.energy"),
			int(_state.get("energy", 0)),
			tr("battle.hp"),
			int(_state.get("player_hp", 0)),
			tr("battle.block"),
			int(_state.get("block", 0)),
			tr("battle.allure"),
			int(_state.get("allure", 0)),
			tr(_allure_band_key()),
			tr("battle.stance"),
			tr(stance_key),
		]
	)
	$Root/Header/Turn.text = tr("battle.turn") % int(_state.get("turn", 0))
	var fight_index := int(_state.get("fight_index", 0))
	var fight_count := int(_state.get("fight_count", 1))
	if fight_count < 1:
		fight_count = 1
	$Root/Header/FightIndex.text = tr("battle.fight_index") % [fight_index + 1, fight_count]
	var encounter_key := _encounter_header_key(str(_state.get("encounter_id", "")), fight_index)
	$Root/Header/Encounter.text = tr(encounter_key)
	$Root/Piles.text = (
		tr("battle.format.pile_counts")
		% [
			tr("battle.draw_pile"),
			(_state.get("draw_pile", []) as Array).size(),
			tr("battle.discard_pile"),
			(_state.get("discard_pile", []) as Array).size(),
		]
	)
	$Root/HudStrip.bind(_state)
	var stance_mode := SessionSettings.is_stance()
	$Root/AllureRail.visible = not stance_mode
	$Root/StanceRail.visible = stance_mode
	if stance_mode:
		$Root/StanceRail.bind(_state)
	else:
		$Root/AllureRail.bind(_state)
	var over := _fight_over()
	$Root/EndTurn.disabled = over
	$Root/Hand.visible = not over
	$Root/HandLabel.visible = not over
	$Root/EndTurn.visible = not over
	$Root/Result.bind(_state)
	_refresh_enemies()
	_refresh_hand()
	_sync_piles()


func _refresh_enemies() -> void:
	var host: HBoxContainer = $Root/Enemies
	# Freed cards emit mouse_exited. Keep the hovered index until a real hover.
	_enemy_hover_locked = true
	_free_children(host)
	var rows: Array = _state.get("enemies", [])
	for i in rows.size():
		var enemy: Control = ENEMY_SCENE.instantiate()
		enemy.bind(i, rows[i], str(_state.get("encounter_id", "")))
		if enemy.has_signal("target_chosen"):
			enemy.target_chosen.connect(_on_enemy_chosen)
		enemy.mouse_entered.connect(_on_enemy_mouse_entered.bind(i))
		enemy.mouse_exited.connect(_on_enemy_mouse_exited.bind(i))
		host.add_child(enemy)
	_enemy_hover_locked = false


func _refresh_hand() -> void:
	var host: Control = $Root/Hand
	_free_children(host)
	var cards: Array = _state.get("hand", [])
	var stance := int(_state.get("stance", 0))
	var any_playable := false
	for i in cards.size():
		var card: Dictionary = cards[i]
		var playable := not _fight_over() and _bridge_says_playable(i)
		any_playable = any_playable or playable
		var frame: Button = CARD_SCENE.instantiate()
		frame.bind(card, playable, stance, int(_state.get("energy", 0)))
		frame.set_armed(i == _armed_index)
		var hand_index := i
		frame.pressed.connect(func() -> void: _on_card_pressed(hand_index))
		if frame.has_signal("drag_released"):
			frame.drag_released.connect(
				func(pos: Vector2) -> void: _on_card_drag_released(hand_index, pos)
			)
		host.add_child(frame)
	if host.has_method("layout_cards"):
		host.layout_cards.call_deferred()
	_any_playable = any_playable
	_update_target_marks()
	_wire_fight_focus()


func _on_enemy_mouse_entered(index: int) -> void:
	if _enemy_hover_locked:
		return
	_hovered_enemy = index
	_update_target_marks()


func _on_enemy_mouse_exited(index: int) -> void:
	if _enemy_hover_locked:
		return
	if _hovered_enemy == index:
		_hovered_enemy = -1
	_update_target_marks()


func _armed_target_mode() -> String:
	var hand: Array = _state.get("hand", [])
	if _armed_index < 0 or _armed_index >= hand.size():
		return ""
	var row: Variant = hand[_armed_index]
	if typeof(row) != TYPE_DICTIONARY:
		return ""
	var card_id := str((row as Dictionary).get("id", ""))
	if card_id.is_empty():
		return ""
	return CardCatalogView.target_mode(CardCatalogView.load_card(card_id))


func _update_target_marks() -> void:
	if not has_node("Root/Enemies"):
		return
	var host: Node = $Root/Enemies
	var rows: Array = _state.get("enemies", [])
	var mode := _armed_target_mode()
	for i in host.get_child_count():
		var enemy: Node = host.get_child(i)
		if not enemy.has_method("set_target_mark"):
			continue
		var hp := 0
		if i < rows.size() and typeof(rows[i]) == TYPE_DICTIONARY:
			hp = int((rows[i] as Dictionary).get("hp", 0))
		var mark := ""
		if mode == "all_enemies" and hp > 0:
			mark = "living"
		elif mode == "single_enemy" and i == _hovered_enemy:
			mark = "living" if hp > 0 else "invalid"
		enemy.call("set_target_mark", mark)


func _on_card_pressed(hand_index: int) -> void:
	var targets := _living_enemy_indexes()
	if targets.size() <= 1:
		play_card(hand_index, targets[0] if targets.size() == 1 else 0)
		return
	_armed_index = hand_index
	_refresh_hand()


func _on_card_drag_released(hand_index: int, global_pos: Vector2) -> void:
	var idx := _enemy_index_at(global_pos)
	if not _enemy_accepts_play(idx):
		return
	play_card(hand_index, idx)


func _on_enemy_chosen(index: int) -> void:
	if _armed_index < 0 or not _enemy_accepts_play(index):
		return
	play_card(_armed_index, index)


func _enemy_accepts_play(index: int) -> bool:
	var rows: Array = _state.get("enemies", [])
	if index < 0 or index >= rows.size():
		return false
	return int(rows[index].get("hp", 0)) > 0


func _living_enemy_indexes() -> PackedInt32Array:
	var living := PackedInt32Array()
	var rows: Array = _state.get("enemies", [])
	for i in rows.size():
		if int(rows[i].get("hp", 0)) > 0:
			living.append(i)
	return living


func _enemy_index_at(global_pos: Vector2) -> int:
	var host: Node = $Root/Enemies
	for i in host.get_child_count():
		var node: Control = host.get_child(i)
		if node.get_global_rect().has_point(global_pos):
			return i
	return -1


func _open_browser() -> void:
	_open_overlay("CardBrowserOverlay", BROWSER_SCENE)


func _open_piles() -> void:
	if has_node("PileViewer"):
		_sync_piles()
		return
	var viewer: Control = PILE_SCRIPT.new()
	viewer.name = "PileViewer"
	viewer.z_index = 30
	viewer.connect("closed", _on_piles_closed)
	add_child(viewer)
	_sync_piles()
	_wire_fight_focus()


func _on_piles_closed() -> void:
	if has_node("PileViewer"):
		$PileViewer.queue_free()
	_wire_fight_focus.call_deferred()


func _open_settings() -> void:
	_open_overlay("SettingsOverlay", SETTINGS_SCENE)


func _open_overlay(node_name: String, packed: PackedScene) -> void:
	if has_node(node_name):
		return
	var overlay: Control = packed.instantiate()
	overlay.name = node_name
	overlay.set_return_action(func() -> void: overlay.queue_free())
	add_child(overlay)


func _input(event: InputEvent) -> void:
	if event.is_echo() or _overlay_open() or _fight_over():
		return
	if event.is_action_pressed("rp_target_cycle"):
		_cycle_target()
		get_viewport().set_input_as_handled()
	elif _take_joypad_card(event):
		get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_echo():
		return
	var handled := false
	if event.is_action_pressed("rp_back") or event.is_action_pressed("ui_cancel"):
		_close_top_or_open_browser()
		handled = true
	elif not _overlay_open() and not _fight_over():
		handled = _handle_fight_shortcut(event)
	if handled:
		get_viewport().set_input_as_handled()


func _handle_fight_shortcut(event: InputEvent) -> bool:
	for i in 5:
		if event.is_action_pressed("rp_card_%d" % [i + 1]):
			_select_hand_card(i)
			return true
	if event.is_action_pressed("rp_play"):
		_play_armed()
		return true
	if event.is_action_pressed("rp_end_turn"):
		_on_end_turn_pressed()
		return true
	if event.is_action_pressed("rp_open_piles"):
		_open_piles()
		return true
	if event.is_action_pressed("rp_target_cycle"):
		_cycle_target()
		return true
	return false


func _take_joypad_card(event: InputEvent) -> bool:
	if not event is InputEventJoypadButton:
		return false
	for i in 5:
		if event.is_action_pressed("rp_card_%d" % [i + 1]):
			_select_hand_card(i)
			return true
	return false


func _select_hand_card(index: int) -> void:
	var hand: Array = _state.get("hand", [])
	if index < 0 or index >= hand.size():
		return
	_armed_index = index
	_refresh_hand()
	var host: Node = $Root/Hand
	if index >= host.get_child_count():
		return
	var card := host.get_child(index) as Control
	if card != null:
		card.grab_focus()


func _cycle_target() -> void:
	var living := _living_enemy_indexes()
	if living.is_empty():
		_hovered_enemy = -1
		_update_target_marks()
		return
	var next := 0
	for i in living.size():
		if living[i] == _hovered_enemy:
			next = (i + 1) % living.size()
			break
		if living[i] > _hovered_enemy:
			next = i
			break
	_hovered_enemy = living[next]
	_update_target_marks()
	var host: Node = $Root/Enemies
	if _hovered_enemy >= host.get_child_count():
		return
	var enemy := host.get_child(_hovered_enemy) as Control
	if enemy != null:
		enemy.grab_focus()


func _play_armed() -> void:
	if _armed_index < 0:
		return
	var living := _living_enemy_indexes()
	var target := 0
	if not living.is_empty():
		target = living[0]
		if living.has(_hovered_enemy):
			target = _hovered_enemy
	play_card(_armed_index, target)


func _overlay_open() -> bool:
	return (
		has_node("EndTurnConfirm")
		or has_node("PileViewer")
		or has_node("CardBrowserOverlay")
		or has_node("SettingsOverlay")
	)


func _close_top_or_open_browser() -> void:
	if has_node("EndTurnConfirm"):
		_dismiss_end_turn()
	elif has_node("PileViewer"):
		$PileViewer.queue_free()
	elif has_node("CardBrowserOverlay"):
		get_node("CardBrowserOverlay").queue_free()
	elif has_node("SettingsOverlay"):
		get_node("SettingsOverlay").queue_free()
	else:
		_open_browser()
	_wire_fight_focus.call_deferred()


func _wire_fight_focus() -> void:
	if has_node("EndTurnConfirm"):
		var dialog: Array[Control] = []
		FocusOrder.collect(find_child("EndTurnYes", true, false) as Control, dialog)
		FocusOrder.collect(find_child("EndTurnNo", true, false) as Control, dialog)
		FocusOrder.link(dialog)
		if not dialog.is_empty():
			dialog[0].grab_focus()
		return
	if has_node("PileViewer"):
		var piles: Array[Control] = []
		FocusOrder.collect($PileViewer.find_child("Close", true, false) as Control, piles)
		FocusOrder.link(piles)
		if not piles.is_empty():
			piles[0].grab_focus()
		return
	if has_node("CardBrowserOverlay") or has_node("SettingsOverlay"):
		return
	var chain: Array[Control] = []
	FocusOrder.collect($Root/Header/Settings, chain)
	for node in $Root/Enemies.get_children():
		FocusOrder.collect(node as Control, chain)
	for node in $Root/Hand.get_children():
		FocusOrder.collect(node as Control, chain)
	FocusOrder.collect($Root/EndTurn, chain)
	FocusOrder.collect($Root/Piles, chain)
	if $Root/Result.visible:
		for node_name in ["NextFight", "Restart", "ReturnMenu"]:
			FocusOrder.collect($Root/Result.get_node(node_name) as Control, chain)
	FocusOrder.link(chain)


func _free_children(host: Node) -> void:
	for node in host.get_children():
		host.remove_child(node)
		node.queue_free()


func _ensure_feedback() -> void:
	if has_node("Feedback"):
		return
	var layer: Control = FEEDBACK_SCRIPT.new()
	layer.name = "Feedback"
	add_child(layer)


func _ensure_log() -> void:
	if has_node("Root/CombatLog"):
		return
	for path in ["EnemiesLabel", "Enemies", "AllureRail", "StanceRail", "HudStrip"]:
		var panel := $Root.get_node(path) as Control
		panel.offset_right = -276.0
	var log: Control = LOG_SCRIPT.new()
	log.name = "CombatLog"
	log.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	log.offset_left = -268.0
	log.offset_top = 36.0
	log.offset_right = -8.0
	log.offset_bottom = 328.0
	$Root.add_child(log)


func _reset_fight_presentation() -> void:
	_exhausted.clear()
	_any_playable = false
	if has_node("Root/CombatLog"):
		$Root/CombatLog.clear_log()
	if has_node("PileViewer"):
		$PileViewer.queue_free()
	if has_node("EndTurnConfirm"):
		$EndTurnConfirm.queue_free()


func record_presentation(before: Dictionary, after: Dictionary) -> void:
	_remember_exhaust(before, after)
	if has_node("Root/CombatLog"):
		$Root/CombatLog.record(before, after)
	_sync_piles()


func _remember_exhaust(before: Dictionary, after: Dictionary) -> void:
	for raw in after.get("events", []):
		if typeof(raw) != TYPE_DICTIONARY:
			continue
		var event: Dictionary = raw
		if int(event.get("kind", 0)) != 23:
			continue
		var def_index := int(event.get("a", -1))
		var card_id := _id_for_def(before, def_index)
		if card_id.is_empty():
			card_id = _id_for_def(after, def_index)
		_exhausted.append({"def": def_index, "id": card_id})


func _id_for_def(state: Dictionary, def_index: int) -> String:
	for pile_name in ["hand", "draw_pile", "discard_pile"]:
		for raw in state.get(pile_name, []):
			if typeof(raw) != TYPE_DICTIONARY:
				continue
			var card: Dictionary = raw
			if int(card.get("def", -2)) == def_index:
				return str(card.get("id", ""))
	return ""


func _sync_piles() -> void:
	if not has_node("PileViewer"):
		return
	$PileViewer.bind(
		_state.get("draw_pile", []), _state.get("discard_pile", []), _exhausted.duplicate(true)
	)


func _open_end_turn_confirm() -> void:
	if has_node("EndTurnConfirm"):
		return
	var dim := ColorRect.new()
	dim.name = "EndTurnConfirm"
	dim.color = Color(0, 0, 0, 0.55)
	dim.z_index = 40
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.add_child(center)
	var panel := PanelContainer.new()
	center.add_child(panel)
	var box := VBoxContainer.new()
	panel.add_child(box)
	var label := Label.new()
	label.text = tr("battle.end_turn.confirm")
	box.add_child(label)
	var row := HBoxContainer.new()
	box.add_child(row)
	var yes := Button.new()
	yes.name = "EndTurnYes"
	yes.text = tr("battle.end_turn.confirm_yes")
	yes.pressed.connect(_accept_end_turn)
	row.add_child(yes)
	var no := Button.new()
	no.name = "EndTurnNo"
	no.text = tr("battle.end_turn.confirm_no")
	no.pressed.connect(_dismiss_end_turn)
	row.add_child(no)
	_wire_fight_focus()


func _accept_end_turn() -> void:
	_dismiss_end_turn()
	end_turn()


func _dismiss_end_turn() -> void:
	if has_node("EndTurnConfirm"):
		$EndTurnConfirm.queue_free()
	_wire_fight_focus.call_deferred()
