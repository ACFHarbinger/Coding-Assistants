extends SceneTree

const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")

## Checks a full P-A run and preservation of earlier logs when replaying a seed.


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
	var first_path := TelemetryLog.global_path()
	var first_bytes := FileAccess.get_file_as_bytes(first_path)
	fight.start_fight(1)
	if TelemetryLog.global_path() == first_path:
		failures.append("repeated seed reused the telemetry file")
	if FileAccess.get_file_as_bytes(first_path) != first_bytes:
		failures.append("repeated seed overwrote the earlier telemetry")
	var expected_seeds: Array[String] = []
	for index in 3:
		expected_seeds.append(str(fight.snapshot().get("fight_seed", "")))
		_drive_one_fight(failures, fight)
		if index < 2:
			fight.next_fight()
	var log_path := TelemetryLog.global_path()
	var starts: Array[String] = []
	for line in FileAccess.get_file_as_string(log_path).split("\n", false):
		var row: Dictionary = JSON.parse_string(line)
		if row.get("event") == "fight_start":
			starts.append(str(row.get("fight_seed", "")))
	if starts != expected_seeds or starts.size() != 3:
		failures.append("logged fight seeds differ from bridge snapshots")
	if starts.size() == 3 and (starts[0] == starts[1] or starts[1] == starts[2]):
		failures.append("later fights repeat the run seed")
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
	if not _has_events(
		log_path, ["run_start", "fight_start", "card_played", "fight_end", "run_end"]
	):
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
