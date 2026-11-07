extends SceneTree

const Settings := preload("res://scripts/ui/session_settings.gd")

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_backup_settings()
	Settings.set_confirm_end_turn(true)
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
	_assert_log_and_piles(failures, fight)
	_assert_exhaust(failures, fight)
	await _assert_confirm(failures, fight)
	await _assert_setting(failures, fight)
	fight.free()
	_finish(failures)


func _assert_log_and_piles(failures: Array[String], fight: Node) -> void:
	var log := fight.get_node_or_null("Root/CombatLog")
	if log == null or int(log.line_count()) < 1:
		failures.append("combat log did not record the opening step")
		return
	var prefix := tr("battle.log.turn_started").split("%d")[0]
	if not _log_contains(log, prefix):
		failures.append("combat log is missing the turn line")
	var state: Dictionary = fight.snapshot()
	fight.get_node("Root/Piles").emit_signal("pressed")
	var viewer := fight.get_node_or_null("PileViewer")
	if viewer == null:
		failures.append("piles button did not open the viewer")
		return
	if int(viewer.column_count("Draw")) != (state.get("draw_pile", []) as Array).size():
		failures.append("draw pile count does not match the snapshot")
	if int(viewer.column_count("Discard")) != (state.get("discard_pile", []) as Array).size():
		failures.append("discard pile count does not match the snapshot")
	if int(viewer.column_count("Exhaust")) != 0:
		failures.append("exhaust pile was not empty")
	if not bool(viewer.column_has("Exhaust", tr("battle.pile.empty"))):
		failures.append("empty exhaust pile has no empty label")


func _assert_exhaust(failures: Array[String], fight: Node) -> void:
	var before := {"hand": [{"id": "strike", "def": 3}], "draw_pile": [], "discard_pile": []}
	var after := {"events": [{"kind": 23, "a": 3, "b": 0, "c": 0}]}
	fight.record_presentation(before, after)
	var viewer := fight.get_node_or_null("PileViewer")
	if viewer == null:
		failures.append("pile viewer closed before the exhaust check")
		return
	if int(viewer.column_count("Exhaust")) != 1:
		failures.append("exhausted card was not listed")
	if not bool(viewer.column_has("Exhaust", tr("card.strike"))):
		failures.append("exhaust list is missing Strike")
	var log := fight.get_node("Root/CombatLog")
	var expected := tr("battle.log.exhausted") % tr("card.strike")
	if str(log.line_text(int(log.line_count()) - 1)) != expected:
		failures.append("combat log did not record the exhaust")


func _assert_confirm(failures: Array[String], fight: Node) -> void:
	Settings.set_confirm_end_turn(true)
	var turn := int(fight.snapshot().get("turn", -1))
	var energy := int(fight.snapshot().get("energy", -1))
	fight.get_node("Root/EndTurn").emit_signal("pressed")
	if not fight.has_node("EndTurnConfirm"):
		failures.append("end turn did not ask (energy %d)" % energy)
		return
	if int(fight.snapshot().get("turn", -1)) != turn:
		failures.append("the confirm dialog ended the turn")
	var no := fight.find_child("EndTurnNo", true, false)
	if no == null:
		failures.append("end turn confirm has no keep-playing button")
		return
	no.emit_signal("pressed")
	await process_frame
	if fight.has_node("EndTurnConfirm"):
		failures.append("keep playing left the confirm dialog open")
	if int(fight.snapshot().get("turn", -1)) != turn:
		failures.append("keep playing changed the turn")
	fight.get_node("Root/EndTurn").emit_signal("pressed")
	var yes := fight.find_child("EndTurnYes", true, false)
	if yes == null:
		failures.append("end turn confirm has no accept button")
		return
	yes.emit_signal("pressed")
	await process_frame
	if int(fight.snapshot().get("turn", -1)) == turn:
		failures.append("accepting the confirm did not end the turn")


func _assert_setting(failures: Array[String], fight: Node) -> void:
	Settings.set_confirm_end_turn(false)
	var turn := int(fight.snapshot().get("turn", -1))
	fight.get_node("Root/EndTurn").emit_signal("pressed")
	await process_frame
	if fight.has_node("EndTurnConfirm"):
		failures.append("disabled confirm still asked")
	elif int(fight.snapshot().get("turn", -1)) == turn:
		failures.append("disabled confirm did not end the turn")
	Settings.set_confirm_end_turn(true)
	var quiet: Dictionary = fight.snapshot()
	quiet["energy"] = 0
	fight.replace_snapshot(quiet)
	var quiet_turn := int(fight.snapshot().get("turn", -1))
	fight.get_node("Root/EndTurn").emit_signal("pressed")
	await process_frame
	if fight.has_node("EndTurnConfirm"):
		failures.append("zero energy still asked to confirm")
	elif (
		int(fight.snapshot().get("turn", -1)) == quiet_turn
		and str(fight.snapshot().get("outcome", "")) == "ongoing"
	):
		failures.append("zero energy did not end the turn")
	Settings.set_confirm_end_turn(false)
	Settings.load_persisted()
	if Settings.is_confirm_end_turn():
		failures.append("confirm setting did not persist off")
	Settings.set_confirm_end_turn(true)
	Settings.load_persisted()
	if not Settings.is_confirm_end_turn():
		failures.append("confirm setting did not persist on")
	var label := tr("ui.settings.confirm_end_turn")
	if label.is_empty() or label == "ui.settings.confirm_end_turn":
		failures.append("confirm setting string is missing")


func _log_contains(log: Node, fragment: String) -> bool:
	for index in int(log.line_count()):
		if str(log.line_text(index)).find(fragment) >= 0:
			return true
	return false


func _backup_settings() -> void:
	_settings_existed = FileAccess.file_exists(Settings.SETTINGS_PATH)
	if _settings_existed:
		_settings_backup = FileAccess.get_file_as_bytes(Settings.SETTINGS_PATH)


func _restore_settings() -> void:
	if _settings_existed:
		var out := FileAccess.open(Settings.SETTINGS_PATH, FileAccess.WRITE)
		if out == null:
			return
		out.store_buffer(_settings_backup)
		out.close()
		return
	if FileAccess.file_exists(Settings.SETTINGS_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))


func _finish(failures: Array[String]) -> void:
	_restore_settings()
	Settings.load_persisted()
	if failures.is_empty():
		print("pile_log_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
