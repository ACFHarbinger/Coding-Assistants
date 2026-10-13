extends SceneTree

const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")

## Plays one P-A fight with telemetry forced on, then checks the JSONL file.


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	TelemetryLog.smoke_on = true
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
	await process_frame
	await process_frame
	_drive_one_fight(failures, fight)
	var log_path := TelemetryLog.global_path()
	if log_path.is_empty() or not FileAccess.file_exists(log_path):
		failures.append("telemetry file was not written")
		_finish(failures)
		return
	var copy_path := "/tmp/rp_telemetry_smoke.jsonl"
	var source := FileAccess.get_file_as_bytes(log_path)
	var copy := FileAccess.open(copy_path, FileAccess.WRITE)
	if copy == null:
		failures.append("could not copy telemetry file")
	else:
		copy.store_buffer(source)
		copy.close()
	var script := ProjectSettings.globalize_path("res://tools/telemetry/check_telemetry.py")
	var output: Array = []
	var code := OS.execute("python3", [script, log_path], output, true)
	if code != 0:
		failures.append("check_telemetry.py exit %d" % code)
		for line in output:
			failures.append(str(line))
	if not _has_events(log_path, ["run_start", "fight_start", "card_played", "fight_end"]):
		failures.append("fight log is missing a required event")
	fight.free()
	await process_frame
	_finish(failures)


func _drive_one_fight(failures: Array[String], fight: Node) -> void:
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 50:
		steps += 1
		if not _play_first_enabled(fight):
			fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append("expected one fight win, got '%s'" % str(fight.snapshot().get("outcome")))


func _play_first_enabled(fight: Node) -> bool:
	var host: Node = fight.get_node("Root/Hand")
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if not button.disabled:
			fight.play_card(i)
			return true
	return false


func _has_events(path: String, names: Array) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return false
	var seen := {}
	while not file.eof_reached():
		var line := file.get_line()
		if line.is_empty():
			continue
		var parsed: Variant = JSON.parse_string(line)
		if typeof(parsed) == TYPE_DICTIONARY:
			seen[str(parsed.get("event", ""))] = true
	for name in names:
		if not seen.has(name):
			return false
	return true


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("telemetry_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
