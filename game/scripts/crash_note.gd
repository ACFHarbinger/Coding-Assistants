class_name CrashNote
extends Node

## Best-effort crash note next to telemetry. Godot may not deliver CRASH to scripts.

const NOTE_NAME := "crash_note.txt"
const ENGINE_LOG := "user://logs/godot.log"
const CRASH_NOTIFICATION := 2012


static func install(host: Node) -> void:
	BuildStamp.record_runtime()
	if host == null or host.has_node("CrashNote"):
		return
	var note := CrashNote.new()
	note.name = "CrashNote"
	host.add_child(note)


static func note_path() -> String:
	return TelemetryLog.folder_path().path_join(NOTE_NAME)


static func engine_log_path() -> String:
	var configured := _configured_log_path()
	var latest := _newest_file(configured.get_base_dir(), "log")
	if latest.is_empty():
		return configured
	return latest


static func _configured_log_path() -> String:
	var configured := str(ProjectSettings.get_setting("debug/file_logging/log_path", ENGINE_LOG))
	if configured.begins_with("user://") or configured.begins_with("res://"):
		return ProjectSettings.globalize_path(configured)
	return configured


static func _newest_file(folder: String, extension: String) -> String:
	var dir := DirAccess.open(folder)
	if dir == null:
		return ""
	var latest := ""
	var latest_time := -1
	for name in dir.get_files():
		if name.get_extension() != extension:
			continue
		var full := folder.path_join(name)
		var modified := int(FileAccess.get_modified_time(full))
		if modified < latest_time:
			continue
		latest = full
		latest_time = modified
	return latest


static func write_note() -> void:
	var dest := note_path()
	var file := FileAccess.open(dest, FileAccess.WRITE)
	if file == null:
		return
	file.store_string("\n".join(_last_log_lines(200)))
	file.flush()


func _ready() -> void:
	_enable_file_logging()


func _notification(what: int) -> void:
	if what == CRASH_NOTIFICATION:
		write_note()


func _enable_file_logging() -> void:
	ProjectSettings.set_setting("debug/file_logging/enable_file_logging", true)
	ProjectSettings.set_setting("debug/file_logging/log_path", ENGINE_LOG)


static func _last_log_lines(limit: int) -> PackedStringArray:
	var lines := PackedStringArray()
	var path := ProjectSettings.globalize_path(ENGINE_LOG)
	if not FileAccess.file_exists(path):
		lines.append("Engine log not found at %s" % path)
		lines.append("Collect this file if a later session writes it.")
		return lines
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		lines.append("Engine log could not be opened: %s" % path)
		return lines
	var all := file.get_as_text().split("\n")
	var start := maxi(0, all.size() - limit)
	for i in range(start, all.size()):
		lines.append(all[i])
	return lines
