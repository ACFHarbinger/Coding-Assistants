extends Control

## Grey-box fight (#35). Presentation only: every mutation is `RulesCore.step`.

const EVENT_CARD_PLAYED := 5
const CATALOG_PATH := "res://data/cards/sample_valid.json"

var _rules: Object
var _state: Dictionary = {}


func _ready() -> void:
	_install_csv_translations()
	$Root/EndTurn.text = tr("battle.end_turn")
	$Root/EndTurn.pressed.connect(end_turn)
	$Root/HandLabel.text = tr("battle.hand")
	$Root/EnemiesLabel.text = tr("battle.enemies")
	start_fight(1)


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		_release_rules()


func _exit_tree() -> void:
	_release_rules()


func _release_rules() -> void:
	if _rules != null:
		_rules.free()
		_rules = null


func start_fight(fight_seed: int) -> void:
	_release_rules()
	if not ClassDB.class_exists("RulesCore"):
		$Root/Readout.text = tr("battle.error")
		return
	_rules = ClassDB.instantiate("RulesCore")
	if not bool(_rules.call("load_catalog", CATALOG_PATH)):
		$Root/Readout.text = tr("battle.error")
		return
	_state = _encounter(fight_seed)
	_commit(_rules.call("step", _state, {"kind": "start_turn"}))


func snapshot() -> Dictionary:
	return _state.duplicate(true)


func play_card(hand_index: int) -> void:
	if _rules == null:
		return
	var action := {
		"kind": "play_card",
		"hand_index": hand_index,
		"target_index": 0,
	}
	_commit(_rules.call("step", _state, action))


func end_turn() -> void:
	if _rules == null:
		return
	if _commit(_rules.call("step", _state, {"kind": "end_turn"})):
		_commit(_rules.call("step", _state, {"kind": "start_turn"}))


func _encounter(fight_seed: int) -> Dictionary:
	return {
		"turn": 0,
		"combat_rng": fight_seed,
		"reward_rng": fight_seed,
		"energy": 0,
		"block": 0,
		"retained_block": 0,
		"player_hp": 40,
		"allure": 0,
		"damage_mod": 0,
		"tick_amount": 0,
		"player_phase": false,
		"stance": 0,
		"hand": [],
		"draw_pile": [{"def": 0, "retain": false}, {"def": 1, "retain": false}],
		"discard_pile": [],
		"enemies":
		[
			{
				"hp": 20,
				"intent": 1,
				"intent_amount": 6,
				"block": 0,
				"retained_block": 0,
				"tick": 0,
				"damage_mod": 0,
			}
		],
	}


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


func _refresh() -> void:
	var stance_key := "battle.stance.composure"
	if int(_state.get("stance", 0)) != 0:
		stance_key = "battle.stance.abandon"
	$Root/Readout.text = (
		"%s %d · %s %d · %s %d · %s %d · %s %s"
		% [
			tr("battle.energy"),
			int(_state.get("energy", 0)),
			tr("battle.hp"),
			int(_state.get("player_hp", 0)),
			tr("battle.block"),
			int(_state.get("block", 0)),
			tr("battle.allure"),
			int(_state.get("allure", 0)),
			tr("battle.stance"),
			tr(stance_key),
		]
	)
	_refresh_enemies()
	_refresh_hand()


func _refresh_enemies() -> void:
	var host: VBoxContainer = $Root/Enemies
	_free_children(host)
	var rows: Array = _state.get("enemies", [])
	for i in rows.size():
		var row: Dictionary = rows[i]
		var label := Label.new()
		var intent := int(row.get("intent", 0))
		var intent_key := "battle.intent.none"
		if intent == 1:
			intent_key = "battle.intent.attack"
		elif intent == 2:
			intent_key = "battle.intent.block"
		label.text = (
			"%s %d · %s %d · %s %d · %s %d"
			% [
				tr("battle.enemy"),
				i,
				tr("battle.hp"),
				int(row.get("hp", 0)),
				tr("battle.block"),
				int(row.get("block", 0)),
				tr(intent_key),
				int(row.get("intent_amount", 0)),
			]
		)
		host.add_child(label)


func _refresh_hand() -> void:
	var host: HBoxContainer = $Root/Hand
	_free_children(host)
	var cards: Array = _state.get("hand", [])
	for i in cards.size():
		var card: Dictionary = cards[i]
		var button := Button.new()
		button.text = "%s %d" % [tr("battle.card"), int(card.get("def", i))]
		button.disabled = not _bridge_says_playable(i)
		var hand_index := i
		button.pressed.connect(func() -> void: play_card(hand_index))
		host.add_child(button)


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
