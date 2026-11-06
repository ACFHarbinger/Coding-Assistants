class_name BuildStamp
extends RefCounted

## Version/commit shown on the playtest menu. Export writes scripts/build_stamp.json.

const PACKED_PATH := "res://scripts/build_stamp.json"
const RUNTIME_PATH := "user://build_stamp.json"

static var _logged := false


static func commit() -> String:
	var packed := _load_packed()
	var value := str(packed.get("commit", ""))
	if not value.is_empty():
		return value
	return "dev"


static func version() -> String:
	var packed := _load_packed()
	var value := str(packed.get("version", ""))
	if not value.is_empty():
		return value
	return "dev"


static func line() -> String:
	if version() == commit():
		return commit()
	return TranslationServer.translate("ui.format.version") % [version(), commit()]


## Logs the packed stamp once. Copies it to user:// only when commit is set.
## An empty packed commit removes a previous runtime stamp and does not invent one.
static func record_runtime() -> void:
	var packed := _load_packed()
	if not _logged:
		_logged = true
		print(runtime_line())
	var commit_value := str(packed.get("commit", "")).strip_edges()
	if commit_value.is_empty():
		_remove_runtime()
		return
	_write_runtime(packed, commit_value)


static func runtime_line() -> String:
	var pattern := TranslationServer.translate("ui.settings.build.stamp")
	return (
		pattern
		% [
			_shown("commit"),
			_shown("godot"),
			_shown("os"),
			_shown("built_at"),
			_shown("configuration"),
		]
	)


static func _load_packed() -> Dictionary:
	if not FileAccess.file_exists(PACKED_PATH):
		return {}
	var file := FileAccess.open(PACKED_PATH, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


static func _shown(key: String) -> String:
	var value := str(_load_packed().get(key, "")).strip_edges()
	if value.is_empty():
		return TranslationServer.translate("ui.settings.build.unknown")
	return value


static func _write_runtime(packed: Dictionary, commit_value: String) -> void:
	var payload := {
		"commit": commit_value,
		"godot": _raw(packed, "godot"),
		"os": _raw(packed, "os"),
		"built_at": _raw(packed, "built_at"),
		"configuration": _raw(packed, "configuration"),
	}
	var full := _raw(packed, "commit_full")
	if not full.is_empty():
		payload["commit_full"] = full
	var file := FileAccess.open(RUNTIME_PATH, FileAccess.WRITE)
	if file == null:
		return
	file.store_string(JSON.stringify(payload))


static func _raw(packed: Dictionary, key: String) -> String:
	return str(packed.get(key, "")).strip_edges()


static func _remove_runtime() -> void:
	if not FileAccess.file_exists(RUNTIME_PATH):
		return
	DirAccess.remove_absolute(ProjectSettings.globalize_path(RUNTIME_PATH))
