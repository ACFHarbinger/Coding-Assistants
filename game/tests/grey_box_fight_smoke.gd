extends SceneTree

const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const ENEMY_CARD := preload("res://scenes/ui/enemy_card.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	var packed: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed == null:
		failures.append("grey-box fight scene did not load")
		_finish(failures)
		return
	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(1)
	await process_frame
	await process_frame
	for path in ["Root/Header", "Root/Piles", "Root/Hand", "Root/EndTurn"]:
		var control: Control = fight.get_node(path)
		if not Rect2(Vector2.ZERO, Vector2(root.size)).encloses(control.get_global_rect()):
			failures.append("%s extends outside the viewport" % path)
	var frame: Control = fight.get_node("Root/Hand").get_child(0)
	var title: Control = frame.get_node("Layout/Top/Title")
	var art: Control = frame.get_node("Layout/Art")
	if title.get_global_rect().intersects(art.get_global_rect()):
		failures.append("card title overlaps art")
	if not (art is TextureRect) or (art as TextureRect).texture == null:
		failures.append("first card texture is null")
	var backdrop := fight.get_node("Backdrop") as TextureRect
	var fight_art := AssetManifest.load_texture("background.fight_arena.art")
	if backdrop == null or backdrop.texture != fight_art:
		failures.append("fight backdrop is not the manifest texture")
	if fight.get_node("Backdrop/Fallback").visible:
		failures.append("fight backdrop fallback visible")
	var enemies: Node = fight.get_node("Root/Enemies")
	if enemies.get_child_count() < 1:
		failures.append("fight has no enemy card")
	else:
		var foe: Node = enemies.get_child(0)
		var sprite := foe.get_node("Layout/Sprite") as TextureRect
		var character := foe.get_node("Layout/Art") as TextureRect
		var sprite_art := AssetManifest.load_texture("enemy.e1_sparring_partner.sprite")
		var character_art := AssetManifest.load_texture("enemy.e1_sparring_partner.character")
		if sprite == null or sprite.texture != sprite_art:
			failures.append("enemy sprite is not the manifest texture")
		if character == null or character.texture != character_art:
			failures.append("enemy character card is not the manifest texture")
	var enemy: Control = ENEMY_CARD.instantiate()
	enemy.bind(0, {"intent": 1, "intent_amount": 5, "intent_times": 2})
	if enemy.get_node("Layout/Title").text != tr("battle.enemy") + " 1":
		failures.append("first enemy title is not 1-based")
	if enemy.get_node("Layout/Intent").text != "%s 5 ×2" % tr("battle.intent.attack"):
		failures.append("multi-hit intent missing hit count")
	(
		enemy
		. bind(
			0,
			{
				"intent_index": 1,
				"intent_cycle":
				[
					[],
					[
						{"intent": 2, "amount": 10, "times": 1},
						{"intent": 1, "amount": 6, "times": 1},
					]
				]
			}
		)
	)
	if (
		enemy.get_node("Layout/Intent").text
		!= "%s 10 + %s 6" % [tr("battle.intent.block"), tr("battle.intent.attack")]
	):
		failures.append("compound intent missing an action")
	enemy.free()
	_assert_target_mark(failures)
	_assert_unplayable_cost(failures)
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		failures.append("independent RulesCore catalog dir load failed")
		rules.free()
		fight.free()
		_finish(failures)
		return
	_assert_dead_enemy_rejected(failures, fight)
	var before_play: Dictionary = fight.snapshot()
	var play_action := {"kind": "play_card", "hand_index": 0, "target_index": 0}
	var expected_play: Dictionary = rules.call("step", before_play, play_action) as Dictionary
	fight.get_node("Root/Hand").get_child(0).emit_signal("pressed")
	_assert_energy_and_hp(failures, "after play", fight.snapshot(), expected_play)
	var before_end: Dictionary = fight.snapshot()
	var expected_end: Dictionary = (
		rules.call("step", before_end, {"kind": "end_turn"}) as Dictionary
	)
	expected_end = rules.call("step", expected_end, {"kind": "start_turn"}) as Dictionary
	fight.get_node("Root/EndTurn").emit_signal("pressed")
	var end_yes := fight.find_child("EndTurnYes", true, false)
	if end_yes != null:
		end_yes.emit_signal("pressed")
	_assert_energy_and_hp(failures, "after end turn", fight.snapshot(), expected_end)
	var next_turn: Dictionary = fight.snapshot()
	if not bool(next_turn.get("player_phase", false)):
		failures.append("End turn did not start the next player turn")
	if next_turn.get("hand", []).is_empty():
		failures.append("Next player turn has no hand")
	else:
		var expected_second: Dictionary = rules.call("step", next_turn, play_action)
		fight.play_card(0)
		_assert_energy_and_hp(failures, "second turn play", fight.snapshot(), expected_second)
		if not fight.snapshot().get("events", []).any(
			func(event: Dictionary) -> bool: return int(event.get("kind", 0)) == 5
		):
			failures.append("Second player turn could not play a card")
	rules.free()
	fight.free()
	await process_frame
	_finish(failures)


func _assert_target_mark(failures: Array[String]) -> void:
	var enemy: Control = ENEMY_CARD.instantiate()
	enemy.bind(0, {"hp": 5})
	var target: Label = enemy.get_node("Layout/Target")
	var crimson := Color(0.878431, 0.32549, 0.32549, 1)
	enemy.set_target_mark("living")
	if target.text != tr("battle.target.living"):
		failures.append("living target mark is not the bracket label")
	enemy.set_target_mark("invalid")
	if target.text != tr("battle.target.invalid"):
		failures.append("invalid target mark is not the cross")
	if (
		not target.has_theme_color_override("font_color")
		or target.get_theme_color("font_color") != crimson
	):
		failures.append("invalid target mark is not crimson")
	enemy.set_target_mark("")
	if target.visible:
		failures.append("cleared target mark is still visible")
	enemy.free()


func _assert_unplayable_cost(failures: Array[String]) -> void:
	var frame: Control = load("res://scenes/ui/card_frame.tscn").instantiate()
	var cost: Label = frame.get_node("Layout/Top/Cost")
	var abandon_red := Color(0.878431, 0.32549, 0.32549, 1)
	frame.bind({"id": "strike", "cost": 2}, false, 0, 0)
	if cost.text != tr("battle.card.unplayable") + " 2":
		failures.append("unplayable cost is not the padlock plus the cost")
	if (
		not cost.has_theme_color_override("font_color")
		or cost.get_theme_color("font_color") != abandon_red
	):
		failures.append("unaffordable cost is not abandon red")
	if frame.mouse_default_cursor_shape != Control.CURSOR_FORBIDDEN:
		failures.append("unplayable card cursor is not forbidden")
	frame.bind({"id": "strike", "cost": 2}, true, 0, 5)
	if cost.text != "2":
		failures.append("playable cost is not digits only")
	if frame.mouse_default_cursor_shape != Control.CURSOR_ARROW:
		failures.append("playable card cursor is not arrow")
	if cost.get_theme_color("font_color") == abandon_red:
		failures.append("playable cost still has the red override")
	frame.bind({"id": "strike", "cost": 1}, false, 0, 3)
	if cost.text != tr("battle.card.unplayable") + " 1":
		failures.append("affordable unplayable cost is missing the padlock")
	if cost.get_theme_color("font_color") == abandon_red:
		failures.append("affordable unplayable cost is red")
	frame.free()


func _assert_dead_enemy_rejected(failures: Array[String], fight: Node) -> void:
	var two: Dictionary = fight.snapshot()
	var rows: Array = two.get("enemies", [])
	if rows.is_empty() or typeof(rows[0]) != TYPE_DICTIONARY:
		failures.append("dead-target setup has no enemy")
		return
	var extra: Dictionary = (rows[0] as Dictionary).duplicate(true)
	extra["hp"] = 8
	rows.append(extra)
	fight.replace_snapshot(two)
	var armed: Dictionary = fight.snapshot()
	fight.get_node("Root/Hand").get_child(0).emit_signal("pressed")
	_assert_energy_and_turn(failures, "two living enemies armed", fight.snapshot(), armed)
	var dead: Dictionary = fight.snapshot()
	var dead_rows: Array = dead.get("enemies", [])
	(dead_rows[0] as Dictionary)["hp"] = 0
	fight.replace_snapshot(dead)
	var before_reject: Dictionary = fight.snapshot()
	fight._on_enemy_chosen(0)
	fight._on_card_drag_released(
		0, fight.get_node("Root/Enemies").get_child(0).get_global_rect().get_center()
	)
	_assert_energy_and_turn(failures, "dead enemy rejected", fight.snapshot(), before_reject)
	fight.start_fight(1)


func _assert_energy_and_turn(
	failures: Array[String], label: String, got: Dictionary, expected: Dictionary
) -> void:
	if int(got.get("energy", -1)) != int(expected.get("energy", -2)):
		failures.append(
			"%s: energy %s != %s" % [label, str(got.get("energy")), str(expected.get("energy"))]
		)
	if int(got.get("turn", -1)) != int(expected.get("turn", -2)):
		failures.append(
			"%s: turn %s != %s" % [label, str(got.get("turn")), str(expected.get("turn"))]
		)


func _assert_energy_and_hp(
	failures: Array[String], label: String, got: Dictionary, expected: Dictionary
) -> void:
	if expected.get("ok", true) == false:
		failures.append("%s: bridge step failed (%s)" % [label, expected.get("error", "")])
		return
	if int(got.get("energy", -1)) != int(expected.get("energy", -2)):
		failures.append(
			(
				"%s: energy %s != bridge %s"
				% [label, str(got.get("energy")), str(expected.get("energy"))]
			)
		)
	var got_hp := _first_enemy_hp(got)
	var expected_hp := _first_enemy_hp(expected)
	if got_hp != expected_hp:
		failures.append("%s: enemy hp %s != bridge %s" % [label, str(got_hp), str(expected_hp)])


func _first_enemy_hp(state: Dictionary) -> int:
	var rows: Array = state.get("enemies", [])
	if rows.is_empty():
		return -1
	return int(rows[0].get("hp", -1))


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("grey_box_fight_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
