extends Control

## Grey-box fight. Presentation only: every mutation is `RulesCore.step`.

const EVENT_CARD_PLAYED := 5
const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const ENCOUNTER_PATH := "res://data/encounters/p_a/e1_sparring_partner.json"
const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const ENEMY_SCENE := preload("res://scenes/ui/enemy_card.tscn")

var _rules: Object
var _state: Dictionary = {}
var _fight_seed: int = 1


func _ready() -> void:
	_install_csv_translations()
	_bind_backdrop()
	$Root/EndTurn.text = tr("battle.end_turn")
	$Root/EndTurn.pressed.connect(end_turn)
	$Root/HandLabel.text = tr("battle.hand")
	$Root/EnemiesLabel.text = tr("battle.enemies")
	$Root/Result/Restart.text = tr("battle.restart")
	$Root/Result/Restart.pressed.connect(restart)
	$Root/Result/ReturnMenu.text = tr("ui.menu.return_menu")
	$Root/Result/ReturnMenu.pressed.connect(_return_to_menu)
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
	_release_rules()
	if not ClassDB.class_exists("RulesCore"):
		$Root/Readout.text = tr("battle.error")
		return
	_rules = ClassDB.instantiate("RulesCore")
	if not bool(_rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		$Root/Readout.text = tr("battle.error")
		return
	var loaded: Variant = _rules.call("load_encounter", ENCOUNTER_PATH, fight_seed)
	if typeof(loaded) != TYPE_DICTIONARY:
		$Root/Readout.text = tr("battle.error")
		return
	var snapshot: Dictionary = loaded
	if snapshot.get("ok", true) == false:
		$Root/Readout.text = tr("battle.error")
		return
	_state = snapshot
	_commit(_rules.call("step", _state, {"kind": "start_turn"}))


func snapshot() -> Dictionary:
	return _state.duplicate(true)


func replace_snapshot(state: Dictionary) -> void:
	_state = state.duplicate(true)
	_refresh()


func play_card(hand_index: int) -> void:
	if _rules == null or _fight_over():
		return
	var action := {
		"kind": "play_card",
		"hand_index": hand_index,
		"target_index": 0,
	}
	_commit(_rules.call("step", _state, action))


func end_turn() -> void:
	if _rules == null or _fight_over():
		return
	if _commit(_rules.call("step", _state, {"kind": "end_turn"})):
		if not _fight_over():
			_commit(_rules.call("step", _state, {"kind": "start_turn"}))


func _commit(result: Variant) -> bool:
	if typeof(result) != TYPE_DICTIONARY:
		return false
	var nxt: Dictionary = result
	if nxt.get("ok", true) == false:
		return false
	_state = nxt
	_refresh()
	return true


func _bridge_says_playable(hand_index: int) -> bool:
	if _rules == null:
		return false
	var action := {
		"kind": "play_card",
		"hand_index": hand_index,
		"target_index": 0,
	}
	var probe: Variant = _rules.call("step", _state, action)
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


func _refresh() -> void:
	var stance_key := "battle.stance.composure"
	if int(_state.get("stance", 0)) != 0:
		stance_key = "battle.stance.abandon"
	$Root/Readout.text = (
		"%s %d · %s %d · %s %d · %s %d %s · %s %s"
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
	$Root/Header/Encounter.text = tr("battle.encounter.name")
	$Root/Piles.text = (
		"%s %d · %s %d"
		% [
			tr("battle.draw_pile"),
			(_state.get("draw_pile", []) as Array).size(),
			tr("battle.discard_pile"),
			(_state.get("discard_pile", []) as Array).size(),
		]
	)
	$Root/HudStrip.bind(_state)
	var over := _fight_over()
	$Root/EndTurn.disabled = over
	# Make room for the result and its actions at the minimum viewport size.
	$Root/Hand.visible = not over
	$Root/HandLabel.visible = not over
	$Root/EndTurn.visible = not over
	$Root/Result.bind(_state)
	_refresh_enemies()
	_refresh_hand()


func _refresh_enemies() -> void:
	var host: HBoxContainer = $Root/Enemies
	_free_children(host)
	var rows: Array = _state.get("enemies", [])
	for i in rows.size():
		var enemy: Control = ENEMY_SCENE.instantiate()
		enemy.bind(i, rows[i])
		host.add_child(enemy)


func _refresh_hand() -> void:
	var host: HBoxContainer = $Root/Hand
	_free_children(host)
	var cards: Array = _state.get("hand", [])
	for i in cards.size():
		var card: Dictionary = cards[i]
		var frame: Button = CARD_SCENE.instantiate()
		frame.bind(card, not _fight_over() and _bridge_says_playable(i))
		var hand_index := i
		frame.pressed.connect(func() -> void: play_card(hand_index))
		host.add_child(frame)


func _free_children(host: Node) -> void:
	for child in host.get_children():
		host.remove_child(child)
		child.queue_free()


func _install_csv_translations() -> void:
	var file := FileAccess.open("res://i18n/strings.csv", FileAccess.READ)
	if file == null:
		return
	var header := file.get_csv_line()
	if header.size() < 2:
		return
	var translation := Translation.new()
	translation.locale = header[1]
	while not file.eof_reached():
		var row := file.get_csv_line()
		if row.size() < 2 or row[0].is_empty():
			continue
		translation.add_message(row[0], row[1])
	TranslationServer.add_translation(translation)
