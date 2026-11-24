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
	Settings.set_reduced_motion(false)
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
	var feedback := fight.get_node_or_null("Feedback")
	if feedback == null:
		failures.append("fight has no feedback layer")
		fight.free()
		_finish(failures)
		return
	if int(feedback.present_count) < 1:
		failures.append("start_fight did not present the snapshot diff")
	await _pump(feedback, 4)
	if int(feedback.live_count()) != 0:
		failures.append("startup feedback nodes did not free")
	await _assert_motion(failures, fight, feedback)
	await _assert_reduced_motion(failures, fight, feedback)
	_assert_setting_persists(failures)
	var label := tr("ui.settings.reduced_motion")
	if label.is_empty() or label == "ui.settings.reduced_motion":
		failures.append("reduced motion string is missing")
	fight.free()
	_finish(failures)


func _assert_motion(failures: Array[String], fight: Node, feedback: Node) -> void:
	Settings.set_reduced_motion(false)
	feedback.shake_started = false
	feedback.shake_peak = 0.0
	var root_panel := fight.get_node("Root") as Control
	var base_left := root_panel.offset_left
	feedback.present(_sample_before(), _sample_after())
	var texts: PackedStringArray = feedback.float_texts()
	if texts.find(tr("battle.feedback.damage") % 4) < 0:
		failures.append("enemy damage number did not spawn")
	if texts.find(tr("battle.feedback.damage") % 3) < 0:
		failures.append("player damage number did not spawn")
	if texts.find(tr("battle.feedback.block_gain") % 5) < 0:
		failures.append("block number did not spawn")
	if int(feedback.flash_count()) < 2:
		failures.append("hit flash did not spawn on the player and the enemy")
	await _pump(feedback, 8)
	if not bool(feedback.shake_started) or float(feedback.shake_peak) <= 1.0:
		failures.append("Climax/Break did not shake")
	await _pump(feedback, 60)
	if int(feedback.live_count()) != 0:
		failures.append("feedback nodes did not free")
	if not is_equal_approx(root_panel.offset_left, base_left):
		failures.append("shake did not restore the board")


func _assert_reduced_motion(failures: Array[String], fight: Node, feedback: Node) -> void:
	Settings.set_reduced_motion(true)
	feedback.shake_started = false
	feedback.shake_peak = 0.0
	var root_panel := fight.get_node("Root") as Control
	var base_left := root_panel.offset_left
	var before_count := int(feedback.present_count)
	feedback.present(_sample_before(), _sample_after())
	if int(feedback.present_count) != before_count + 1:
		failures.append("reduced motion skipped the snapshot present")
	if int(feedback.flash_count()) != 0:
		failures.append("reduced motion still flashed")
	if feedback.float_texts().find(tr("battle.feedback.damage") % 4) < 0:
		failures.append("reduced motion hid the damage number")
	await _pump(feedback, 8)
	if bool(feedback.shake_started) or float(feedback.shake_peak) > 0.0:
		failures.append("reduced motion still shook the board")
	if not is_equal_approx(root_panel.offset_left, base_left):
		failures.append("reduced motion moved the board")
	await _pump(feedback, 60)
	if int(feedback.live_count()) != 0:
		failures.append("reduced-motion numbers did not free")


func _assert_setting_persists(failures: Array[String]) -> void:
	Settings.set_reduced_motion(true)
	Settings.load_persisted()
	if not Settings.is_reduced_motion():
		failures.append("reduced motion did not persist")
	Settings.set_reduced_motion(false)
	Settings.load_persisted()
	if Settings.is_reduced_motion():
		failures.append("reduced motion default did not clear")


func _pump(feedback: Node, frames: int) -> void:
	for _i in frames:
		if int(feedback.live_count()) == 0 and frames > 8:
			return
		await process_frame


func _sample_before() -> Dictionary:
	return {"climax_fired": false, "events": []}


func _sample_after() -> Dictionary:
	return {
		"climax_fired": true,
		"events":
		[
			{"kind": 14, "a": 0, "b": 4, "c": 0},
			{"kind": 14, "a": -1, "b": 3, "c": 0},
			{"kind": 15, "a": 5, "b": 5, "c": -1},
			{"kind": 12, "a": 1, "b": 5, "c": 0},
		],
	}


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
		print("combat_feedback_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
