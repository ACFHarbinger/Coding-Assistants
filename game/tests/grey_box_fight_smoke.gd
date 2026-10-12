extends SceneTree


func _init() -> void:
	var failures: Array[String] = []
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
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog", "res://data/cards/sample_valid.json")):
		failures.append("independent RulesCore catalog load failed")
		rules.free()
		fight.free()
		_finish(failures)
		return
	var before_play: Dictionary = fight.snapshot()
	var play_action := {"kind": "play_card", "hand_index": 0, "target_index": 0}
	var expected_play: Dictionary = rules.call("step", before_play, play_action) as Dictionary
	fight.play_card(0)
	_assert_energy_and_hp(failures, "after play", fight.snapshot(), expected_play)
	var before_end: Dictionary = fight.snapshot()
	var expected_end: Dictionary = (
		rules.call("step", before_end, {"kind": "end_turn"}) as Dictionary
	)
	fight.end_turn()
	_assert_energy_and_hp(failures, "after end turn", fight.snapshot(), expected_end)
	rules.free()
	fight.free()
	_finish(failures)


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
