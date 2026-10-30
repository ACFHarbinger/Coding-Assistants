class_name BuildStamp
extends RefCounted

## Version/commit shown on the playtest menu. Export writes scripts/build_stamp.json.

const PACKED_PATH := "res://scripts/build_stamp.json"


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
