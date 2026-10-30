extends SceneTree

const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const RUN_PATH := "res://data/runs/p_a_run.json"
const ENCOUNTER_PATH := "res://data/encounters/p_a/e1_sparring_partner.json"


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

	_assert_allure_band(failures, fight)
	_assert_p_a_deck(failures, fight)
	_drive_to_win(failures, fight)
	await process_frame
	await process_frame
	var result: Control = fight.get_node("Root/Result")
	if not Rect2(Vector2.ZERO, Vector2(root.size)).encloses(result.get_global_rect()):
		failures.append("result actions extend outside the viewport")
	_assert_restart(failures, fight, "after win")

	fight.start_fight(2)
	_drive_to_loss(failures, fight)
	_assert_restart(failures, fight, "after loss")
	_assert_encounter_binds(failures, fight.get_node("Root/Result"))

	fight.free()
	await process_frame
	_finish(failures)


func _assert_allure_band(failures: Array[String], fight: Node) -> void:
	var snap: Dictionary = fight.snapshot()
	var bridge := _independent_run_start(fight.fight_seed())
	if bridge.is_empty():
		failures.append("allure band: independent run start failed")
		return
	var band := int(bridge.get("allure_band", -1))
	if int(snap.get("allure_band", -2)) != band:
		failures.append(
			"starting allure_band %s != bridge %s" % [str(snap.get("allure_band")), str(band)]
		)
	var band_name := tr(_band_name_key(band))
	var readout := str(fight.get_node("Root/Readout").text)
	if readout.find(band_name) < 0:
		failures.append("readout missing Allure band '%s'" % band_name)
	if not bool(fight.get_node("Root/AllureRail").visible):
		failures.append("Allure rail hidden at fight start")
	var rail_text := str(fight.get_node("Root/AllureRail/Layout/Readout").text)
	if rail_text.find(band_name) < 0:
		failures.append("Allure readout missing band '%s': '%s'" % [band_name, rail_text])


func _band_name_key(band: int) -> String:
	if band == 1:
		return "battle.allure.band.neutral"
	if band == 2:
		return "battle.allure.band.abandon"
	return "battle.allure.band.composure"


func _independent_run_start(seed: int) -> Dictionary:
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		rules.free()
		return {}
	var loaded: Dictionary = rules.call("load_run", RUN_PATH, seed)
	if loaded.get("ok", true) == false:
		rules.free()
		return {}
	var started: Dictionary = rules.call("step", loaded, {"kind": "start_turn"})
	rules.free()
	if started.get("ok", true) == false:
		return {}
	return started


func _assert_p_a_deck(failures: Array[String], fight: Node) -> void:
	# The fight loads the P-A card directory and the full 24-card deck through
	# the bridge: after the initial start_turn the piles must hold all 24 cards.
	var snap: Dictionary = fight.snapshot()
	var total := 0
	for key in ["hand", "draw_pile", "discard_pile"]:
		total += (snap.get(key, []) as Array).size()
	if total != 24:
		failures.append("P-A fight holds %d cards, expected 24" % total)
	var hand: Array = snap.get("hand", [])
	for card in hand:
		if str((card as Dictionary).get("id", "")).is_empty():
			failures.append("hand card has no card id: %s" % str(card))
	var host: Node = fight.get_node("Root/Hand")
	if hand.size() > 0 and host.get_child_count() == hand.size():
		var first_id := str((hand[0] as Dictionary).get("id", ""))
		var button: Button = host.get_child(0)
		if button.get_node("Layout/Top/Title").text != tr("card." + first_id):
			failures.append(
				(
					"card button '%s' does not show its translation key text"
					% button.get_node("Layout/Top/Title").text
				)
			)


func _drive_to_win(failures: Array[String], fight: Node) -> void:
	fight.start_fight(1)
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 40:
		steps += 1
		if not _play_first_enabled(fight):
			fight.end_turn()
	var snap: Dictionary = fight.snapshot()
	if str(snap.get("outcome", "")) != "win":
		failures.append("expected win, got '%s' after %d steps" % [str(snap.get("outcome")), steps])
		return
	if not bool(fight.get_node("Root/Result").visible):
		failures.append("result panel hidden after win")
	if not bool(fight.get_node("Root/EndTurn").disabled):
		failures.append("End turn still enabled after win")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.win"):
		failures.append("win label '%s'" % fight.get_node("Root/Result/Outcome").text)
	_assert_result_encounter(failures, fight, "win", Color(0.313725, 0.784314, 0.470588, 1))
	fight.play_card(0)
	fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append("input after win changed outcome")


func _drive_to_loss(failures: Array[String], fight: Node) -> void:
	var snap: Dictionary = fight.snapshot()
	snap["player_hp"] = 1
	fight.replace_snapshot(snap)
	fight.end_turn()
	var after: Dictionary = fight.snapshot()
	if str(after.get("outcome", "")) != "loss":
		failures.append("expected loss, got '%s'" % str(after.get("outcome")))
		return
	if not bool(fight.get_node("Root/Result").visible):
		failures.append("result panel hidden after loss")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.loss"):
		failures.append("loss label '%s'" % fight.get_node("Root/Result/Outcome").text)
	_assert_result_encounter(failures, fight, "loss", Color(0.878431, 0.32549, 0.32549, 1))


func _assert_result_encounter(
	failures: Array[String], fight: Node, label: String, color: Color
) -> void:
	var encounter := str(fight.get_node("Root/Result/Encounter").text)
	if encounter != tr("battle.encounter.name"):
		failures.append("%s encounter '%s'" % [label, encounter])
	var outcome_label: Label = fight.get_node("Root/Result/Outcome")
	if outcome_label.get_theme_color("font_color") != color:
		failures.append(
			"%s outcome color %s" % [label, str(outcome_label.get_theme_color("font_color"))]
		)


func _assert_encounter_binds(failures: Array[String], panel: Node) -> void:
	var cases := [
		["e2_street_duelist", 0, tr("battle.encounter.e2")],
		["e3_twin_blades", 0, tr("battle.encounter.e3")],
		["", 1, tr("battle.encounter.e2")],
	]
	for row in cases:
		(
			panel
			. bind(
				{
					"outcome": "win",
					"encounter_id": row[0],
					"fight_index": row[1],
					"fight_count": 1,
					"turn": 4,
					"allure": 2,
				}
			)
		)
		var got := str(panel.get_node("Encounter").text)
		if got != str(row[2]):
			failures.append("bound encounter '%s' != '%s'" % [got, str(row[2])])
	(
		panel
		. bind(
			{
				"outcome": "ongoing",
				"encounter_id": "e2_street_duelist",
				"fight_index": 0,
				"fight_count": 1,
				"turn": 1,
				"allure": 0,
			}
		)
	)
	if bool(panel.visible):
		failures.append("result panel visible for ongoing")
	if str(panel.get_node("Encounter").text) != "":
		failures.append("encounter text not cleared for ongoing")
	var outcome_label: Label = panel.get_node("Outcome")
	if outcome_label.has_theme_color_override("font_color"):
		failures.append("outcome color override left on for ongoing")


func _assert_restart(failures: Array[String], fight: Node, label: String) -> void:
	var previous_seed: int = fight.fight_seed()
	fight.restart()
	var got: Dictionary = fight.snapshot()
	if fight.fight_seed() != previous_seed + 1:
		failures.append(
			"%s: restart seed %s != %s" % [label, str(fight.fight_seed()), str(previous_seed + 1)]
		)
	if str(got.get("outcome", "")) != "ongoing":
		failures.append("%s: restart outcome '%s'" % [label, str(got.get("outcome"))])
	var expected := _independent_start(previous_seed + 1)
	if expected.is_empty():
		failures.append("%s: independent start failed" % label)
		return
	if int(got.get("energy", -1)) != int(expected.get("energy", -2)):
		failures.append(
			(
				"%s: restart energy %s != bridge %s"
				% [label, str(got.get("energy")), str(expected.get("energy"))]
			)
		)
	if int(got.get("player_hp", -1)) != int(expected.get("player_hp", -2)):
		failures.append(
			(
				"%s: restart player_hp %s != bridge %s"
				% [label, str(got.get("player_hp")), str(expected.get("player_hp"))]
			)
		)
	if _first_enemy_hp(got) != _first_enemy_hp(expected):
		failures.append(
			(
				"%s: restart enemy hp %s != bridge %s"
				% [label, str(_first_enemy_hp(got)), str(_first_enemy_hp(expected))]
			)
		)
	if bool(fight.get_node("Root/Result").visible):
		failures.append("%s: result panel still visible after restart" % label)
	if bool(fight.get_node("Root/EndTurn").disabled):
		failures.append("%s: End turn disabled after restart" % label)


func _play_first_enabled(fight: Node) -> bool:
	var host: Node = fight.get_node("Root/Hand")
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if not button.disabled:
			fight.play_card(i)
			return true
	return false


func _independent_start(seed: int) -> Dictionary:
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		rules.free()
		return {}
	var loaded: Dictionary = rules.call("load_encounter", ENCOUNTER_PATH, seed)
	if loaded.get("ok", true) == false:
		rules.free()
		return {}
	var started: Dictionary = rules.call("step", loaded, {"kind": "start_turn"})
	rules.free()
	return started


func _first_enemy_hp(state: Dictionary) -> int:
	var rows: Array = state.get("enemies", [])
	if rows.is_empty():
		return -1
	return int(rows[0].get("hp", -1))


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("fight_outcome_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
