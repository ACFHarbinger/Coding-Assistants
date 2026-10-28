extends SceneTree


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	_assert_preview_isolation(failures)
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
	_assert_run_header(failures, fight, 1, 3)
	_drive_to_fight_win(failures, fight, "fight 1")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.win"):
		failures.append("mid-run win label '%s'" % fight.get_node("Root/Result/Outcome").text)
	if not bool(fight.get_node("Root/Result/NextFight").visible):
		failures.append("Next fight hidden after fight 1")
	fight.next_fight()
	await process_frame
	_assert_run_header(failures, fight, 2, 3)
	_drive_to_fight_win(failures, fight, "fight 2")
	fight.next_fight()
	await process_frame
	_assert_run_header(failures, fight, 3, 3)
	_drive_to_fight_win(failures, fight, "fight 3")
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append("run did not end on a won fight")
	if not bool(fight.snapshot().get("run_finished", false)):
		failures.append("run_finished false after last win")
	if not bool(fight.snapshot().get("run_won", false)):
		failures.append("run_won false after last win")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.run_win"):
		failures.append("run victory label '%s'" % fight.get_node("Root/Result/Outcome").text)
	if bool(fight.get_node("Root/Result/NextFight").visible):
		failures.append("Next fight still visible after run win")

	fight.start_fight(2)
	var snap: Dictionary = fight.snapshot()
	snap["player_hp"] = 1
	fight.replace_snapshot(snap)
	fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) != "loss":
		failures.append("expected run loss, got '%s'" % str(fight.snapshot().get("outcome")))
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.loss"):
		failures.append("loss label '%s'" % fight.get_node("Root/Result/Outcome").text)
	if bool(fight.snapshot().get("run_won", true)):
		failures.append("run_won true after a loss")

	fight.free()
	await process_frame
	_finish(failures)


func _assert_preview_isolation(failures: Array[String]) -> void:
	var rules: Object = ClassDB.instantiate("RulesCore")
	rules.call("load_catalog_dir", "res://data/cards/p_a", "res://data/decks/p_a_full.json")
	var state: Dictionary = rules.call("load_run", "res://data/runs/p_a_run.json", 1)
	state = rules.call("step", state, {"kind": "start_turn"})
	var hypothetical := state.duplicate(true)
	for enemy: Dictionary in hypothetical["enemies"]:
		enemy["hp"] = 0
	var preview: Dictionary = rules.call("preview_step", hypothetical, {"kind": "end_turn"})
	if preview.get("outcome") != "win":
		failures.append("preview did not evaluate the hypothetical win")
	if rules.call("next_fight").get("ok", true):
		failures.append("preview committed the hypothetical win to the live run")
	hypothetical["player_hp"] = 0
	rules.call("preview_step", hypothetical, {"kind": "end_turn"})
	if rules.call("run_state").get("finished", true):
		failures.append("preview loss finished the live run")
	rules.free()


func _assert_run_header(failures: Array[String], fight: Node, n: int, total: int) -> void:
	var ids := ["e1_sparring_partner", "e2_street_duelist", "e3_twin_blades"]
	var sprite: TextureRect = fight.get_node("Root/Enemies").get_child(0).get_node("Layout/Sprite")
	if sprite.texture != AssetManifest.load_texture("enemy.%s.sprite" % ids[n - 1]):
		failures.append("enemy art does not match the run encounter")
	var label := str(fight.get_node("Root/Header/FightIndex").text)
	var expected := tr("battle.fight_index") % [n, total]
	if label != expected:
		failures.append("HUD '%s' != '%s'" % [label, expected])
	var names := [
		tr("battle.encounter.name"),
		tr("battle.encounter.e2"),
		tr("battle.encounter.e3"),
	]
	var encounter := str(fight.get_node("Root/Header/Encounter").text)
	if encounter != names[n - 1]:
		failures.append("encounter header '%s' != '%s'" % [encounter, names[n - 1]])


func _drive_to_fight_win(failures: Array[String], fight: Node, label: String) -> void:
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 50:
		steps += 1
		if not _play_first_enabled(fight):
			fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append(
			(
				"%s: expected win, got '%s' after %d steps"
				% [label, str(fight.snapshot().get("outcome")), steps]
			)
		)


func _play_first_enabled(fight: Node) -> bool:
	var host: Node = fight.get_node("Root/Hand")
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if not button.disabled:
			fight.play_card(i)
			return true
	return false


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("run_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
