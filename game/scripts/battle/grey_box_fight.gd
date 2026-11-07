extends Control

## Grey-box fight. Presentation only: every mutation is `RulesCore.step`.

const EVENT_CARD_PLAYED := 5
const FEEDBACK_SCRIPT := preload("res://scripts/battle/combat_feedback.gd")
const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const ENEMY_SCENE := preload("res://scenes/ui/enemy_card.tscn")
const BROWSER_SCENE := preload("res://scenes/ui/card_browser.tscn")
const SETTINGS_SCENE := preload("res://scenes/ui/settings.tscn")
const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")

var _rules: Object
var _state: Dictionary = {}
var _fight_seed: int = 1
var _armed_index := -1
var _hovered_enemy := -1
var _enemy_hover_locked := false


func _ready() -> void:
	GameI18n.install_csv()
	CrashNote.install(self)
	_bind_backdrop()
	_ensure_feedback()
	$Root/EndTurn.text = tr("battle.end_turn")
	$Root/EndTurn.pressed.connect(end_turn)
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
	$Root/Piles.pressed.connect(_open_browser)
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
	var loaded: Variant = _rules.call("load_run", run_path, fight_seed)
	if typeof(loaded) != TYPE_DICTIONARY:
		$Root/Readout.text = tr("battle.error")
		return
	var snapshot: Dictionary = loaded
	if snapshot.get("ok", true) == false:
		$Root/Readout.text = tr("battle.error")
		return
	_state = snapshot
	TelemetryLog.begin_run(fight_seed, deck_path, str(_rules.call("version")), run_path, _state)
	_commit(_rules.call("step", _state, {"kind": "start_turn"}), {"kind": "start_turn"})


func snapshot() -> Dictionary:
	return _state.duplicate(true)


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


func _commit(result: Variant, action: Dictionary = {}) -> bool:
	if typeof(result) != TYPE_DICTIONARY:
		return false
	var nxt: Dictionary = result
	if nxt.get("ok", true) == false:
		return false
	var before := _state
	_state = nxt
	TelemetryLog.observe(before, _state, action)
	_refresh()
	if has_node("Feedback"):
		$Feedback.present(before, _state)
	return true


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
	for i in cards.size():
		var card: Dictionary = cards[i]
		var frame: Button = CARD_SCENE.instantiate()
		frame.bind(
			card,
			not _fight_over() and _bridge_says_playable(i),
			stance,
			int(_state.get("energy", 0))
		)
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
	_update_target_marks()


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
		var child: Control = host.get_child(i)
		if child.get_global_rect().has_point(global_pos):
			return i
	return -1


func _open_browser() -> void:
	_open_overlay("CardBrowserOverlay", BROWSER_SCENE)


func _open_settings() -> void:
	_open_overlay("SettingsOverlay", SETTINGS_SCENE)


func _open_overlay(node_name: String, packed: PackedScene) -> void:
	if has_node(node_name):
		return
	var overlay: Control = packed.instantiate()
	overlay.name = node_name
	overlay.set_return_action(func() -> void: overlay.queue_free())
	add_child(overlay)


func _unhandled_input(event: InputEvent) -> void:
	if not event.is_action_pressed("ui_cancel"):
		return
	if has_node("CardBrowserOverlay"):
		get_node("CardBrowserOverlay").queue_free()
		get_viewport().set_input_as_handled()
		return
	if has_node("SettingsOverlay"):
		get_node("SettingsOverlay").queue_free()
		get_viewport().set_input_as_handled()
		return
	_open_browser()
	get_viewport().set_input_as_handled()


func _free_children(host: Node) -> void:
	for child in host.get_children():
		host.remove_child(child)
		child.queue_free()


func _ensure_feedback() -> void:
	if has_node("Feedback"):
		return
	var layer: Control = FEEDBACK_SCRIPT.new()
	layer.name = "Feedback"
	add_child(layer)
