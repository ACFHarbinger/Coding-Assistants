extends SceneTree

const BuildStamp := preload("res://scripts/build_stamp.gd")
const GameI18n := preload("res://scripts/ui/game_i18n.gd")
const SessionSettings := preload("res://scripts/ui/session_settings.gd")
const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")
const CrashNote := preload("res://scripts/crash_note.gd")
const PACKED := "res://scripts/build_stamp.json"
const RUNTIME := "user://build_stamp.json"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	if SessionSettings == null or TelemetryLog == null or CrashNote == null:
		failures.append("class scripts did not load")
		_finish(failures)
		return
	GameI18n.install_csv()
	var packed_existed := FileAccess.file_exists(PACKED)
	var runtime_existed := FileAccess.file_exists(RUNTIME)
	var packed_backup := _snapshot(PACKED)
	var runtime_backup := _snapshot(RUNTIME)
	_remove(PACKED)
	_remove(RUNTIME)
	BuildStamp.record_runtime()
	if FileAccess.file_exists(RUNTIME):
		failures.append("missing packed stamp wrote user://build_stamp.json")
	var unknown := TranslationServer.translate("ui.settings.build.unknown")
	var blank: String = (
		TranslationServer.translate("ui.settings.build.stamp")
		% [unknown, unknown, unknown, unknown, unknown]
	)
	if BuildStamp.runtime_line() != blank:
		failures.append("blank stamp line '%s'" % BuildStamp.runtime_line())
	_write_text(PACKED, JSON.stringify({"commit": "   ", "godot": "should-not-write"}))
	BuildStamp.record_runtime()
	if FileAccess.file_exists(RUNTIME):
		failures.append("blank commit wrote user://build_stamp.json")
	var full := "c0ffee1c0ffee1c0ffee1c0ffee1c0ffee1c0ffee1"
	var packed := {
		"version": "0.1.0-playtest",
		"commit": "c0ffee1",
		"commit_full": full,
		"godot": "4.7.2.stable.test",
		"os": "Linux test",
		"built_at": "2026-11-06T00:00:00Z",
		"configuration": "debug",
	}
	_write_text(PACKED, JSON.stringify(packed))
	BuildStamp.record_runtime()
	if not FileAccess.file_exists(RUNTIME):
		failures.append("packed commit did not write user://build_stamp.json")
	else:
		_assert_runtime(failures, full)
	var expected: String = (
		TranslationServer.translate("ui.settings.build.stamp")
		% ["c0ffee1", "4.7.2.stable.test", "Linux test", "2026-11-06T00:00:00Z", "debug"]
	)
	if BuildStamp.runtime_line() != expected:
		failures.append("runtime line '%s'" % BuildStamp.runtime_line())
	_assert_about(failures, expected)
	_remove(PACKED)
	if not FileAccess.file_exists(RUNTIME):
		failures.append("export leftover missing before development launch")
	BuildStamp.record_runtime()
	if FileAccess.file_exists(RUNTIME):
		failures.append("development launch left the exported user://build_stamp.json")
	_write_text(RUNTIME, JSON.stringify({"commit": "exported", "commit_full": full}))
	_write_text(PACKED, JSON.stringify({"commit": "   "}))
	BuildStamp.record_runtime()
	if FileAccess.file_exists(RUNTIME):
		failures.append("blank packed commit left the exported user://build_stamp.json")
	_restore(PACKED, packed_backup, packed_existed)
	_restore(RUNTIME, runtime_backup, runtime_existed)
	_finish(failures)


func _assert_runtime(failures: Array[String], full: String) -> void:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(RUNTIME))
	if typeof(parsed) != TYPE_DICTIONARY:
		failures.append("runtime stamp is not an object")
		return
	if str(parsed.get("commit", "")) != "c0ffee1":
		failures.append("runtime commit '%s'" % str(parsed.get("commit", "")))
	if str(parsed.get("commit_full", "")) != full:
		failures.append("runtime commit_full '%s'" % str(parsed.get("commit_full", "")))
	if str(parsed.get("godot", "")) != "4.7.2.stable.test":
		failures.append("runtime godot '%s'" % str(parsed.get("godot", "")))
	if str(parsed.get("os", "")) != "Linux test":
		failures.append("runtime os '%s'" % str(parsed.get("os", "")))
	if str(parsed.get("built_at", "")) != "2026-11-06T00:00:00Z":
		failures.append("runtime built_at '%s'" % str(parsed.get("built_at", "")))
	if str(parsed.get("configuration", "")) != "debug":
		failures.append("runtime configuration '%s'" % str(parsed.get("configuration", "")))
	if str(parsed.get("commit", "")) == "dev":
		failures.append("runtime stamp invented a dev commit")


func _assert_about(failures: Array[String], expected: String) -> void:
	var packed_scene: PackedScene = load("res://scenes/ui/settings.tscn")
	if packed_scene == null:
		failures.append("settings scene did not load")
		return
	var settings := packed_scene.instantiate()
	root.add_child(settings)
	if not settings.is_node_ready():
		settings._ready()
	var label := settings.get_node_or_null("Root/Pages/About/BuildStampLine") as Label
	if label == null:
		failures.append("about build line missing")
	elif label.text != expected:
		failures.append("about build line '%s'" % label.text)
	settings.free()


func _snapshot(path: String) -> PackedByteArray:
	if not FileAccess.file_exists(path):
		return PackedByteArray()
	return FileAccess.get_file_as_bytes(path)


func _write_text(path: String, text: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("could not write %s" % path)
		return
	file.store_string(text)


func _remove(path: String) -> void:
	if not FileAccess.file_exists(path):
		return
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _restore(path: String, data: PackedByteArray, existed: bool) -> void:
	if not existed:
		_remove(path)
		return
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return
	file.store_buffer(data)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("build_stamp_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
