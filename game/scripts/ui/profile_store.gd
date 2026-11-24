extends RefCounted

## Persistence and schema check for `rp-profile@1` under `user://` (#182).
## Matches `game/src/cpp/rules_core/profile.cpp` (canonical sorted keys,
## integer-only numbers) so Godot saves stay readable by `rp_sim --profile`.

const PROFILE_SCHEMA := "rp-profile@1"
const SCHEMA_VERSION := 1
const DEFAULT_PATH := "user://profile.json"
const INT32_MIN := -2147483648
const INT32_MAX := 2147483647
const MAX_SAFE_FLOAT_INT := 9007199254740991.0


static func default_profile() -> Dictionary:
	return {
		"schema": PROFILE_SCHEMA,
		"schema_version": SCHEMA_VERSION,
		"relationships": {},
		"meta_unlocks": [],
		"points": 0,
		"wins": 0,
	}


static func validate_profile(raw: Variant) -> Dictionary:
	if typeof(raw) != TYPE_DICTIONARY:
		return {}
	var dict := raw as Dictionary
	var schema_val: Variant = dict.get("schema", null)
	if typeof(schema_val) != TYPE_STRING or str(schema_val) != PROFILE_SCHEMA:
		return {}
	var ver := _read_int(dict.get("schema_version", null), SCHEMA_VERSION, SCHEMA_VERSION)
	if not bool(ver["ok"]):
		return {}
	var rel_val: Variant = dict.get("relationships", null)
	if typeof(rel_val) != TYPE_DICTIONARY:
		return {}
	var rel_in := rel_val as Dictionary
	var rel_keys: Array[String] = []
	for key in rel_in.keys():
		if typeof(key) != TYPE_STRING:
			return {}
		rel_keys.append(str(key))
	rel_keys.sort()
	var relationships := {}
	for key in rel_keys:
		var meter := _read_int(rel_in[key], INT32_MIN, INT32_MAX)
		if not bool(meter["ok"]):
			return {}
		relationships[key] = int(meter["value"])
	var unlocks_val: Variant = dict.get("meta_unlocks", null)
	if typeof(unlocks_val) != TYPE_ARRAY:
		return {}
	var meta_unlocks: Array[String] = []
	for item in unlocks_val as Array:
		if typeof(item) != TYPE_STRING:
			return {}
		meta_unlocks.append(str(item))
	meta_unlocks.sort()
	var pts := _read_non_negative_int(dict.get("points", null))
	if not bool(pts["ok"]):
		return {}
	var wins := _read_non_negative_int(dict.get("wins", null))
	if not bool(wins["ok"]):
		return {}
	return {
		"schema": PROFILE_SCHEMA,
		"schema_version": SCHEMA_VERSION,
		"relationships": relationships,
		"meta_unlocks": meta_unlocks,
		"points": int(pts["value"]),
		"wins": int(wins["value"]),
	}


static func parse_profile(text: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(text) != OK:
		return {}
	return validate_profile(json.data)


static func serialize_profile(profile: Dictionary) -> String:
	var clean := validate_profile(profile)
	if clean.is_empty():
		return ""
	var rel := clean["relationships"] as Dictionary
	var rel_keys: Array[String] = []
	for key in rel.keys():
		rel_keys.append(str(key))
	rel_keys.sort()
	var rel_parts: PackedStringArray = PackedStringArray()
	for key in rel_keys:
		rel_parts.append("%s:%d" % [JSON.stringify(key), int(rel[key])])
	var unlock_parts: PackedStringArray = PackedStringArray()
	for item in clean["meta_unlocks"] as Array:
		unlock_parts.append(JSON.stringify(str(item)))
	var template := (
		'{"schema":%s,"schema_version":%d,"relationships":{%s},'
		+ '"meta_unlocks":[%s],"points":%d,"wins":%d}'
	)
	return (
		template
		% [
			JSON.stringify(PROFILE_SCHEMA),
			SCHEMA_VERSION,
			",".join(rel_parts),
			",".join(unlock_parts),
			int(clean["points"]),
			int(clean["wins"]),
		]
	)


static func load_profile_strict(path: String = DEFAULT_PATH) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var text := file.get_as_text()
	file.close()
	return parse_profile(text)


static func load_profile(path: String = DEFAULT_PATH) -> Dictionary:
	var loaded := load_profile_strict(path)
	if loaded.is_empty():
		return default_profile()
	return loaded


static func save_profile(profile: Dictionary, path: String = DEFAULT_PATH) -> Error:
	var payload := serialize_profile(profile)
	if payload.is_empty():
		return ERR_INVALID_DATA
	var abs_path := ProjectSettings.globalize_path(path)
	var dir_path := abs_path.get_base_dir()
	var mk_err := DirAccess.make_dir_recursive_absolute(dir_path)
	if mk_err != OK:
		return mk_err
	var tmp_path := "%s.%d.tmp" % [abs_path, Time.get_ticks_usec()]
	var file := FileAccess.open(tmp_path, FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	file.store_string(payload + "\n")
	file.flush()
	var write_err := file.get_error()
	file.close()
	if write_err != OK:
		DirAccess.remove_absolute(tmp_path)
		return write_err
	var rename_err := DirAccess.rename_absolute(tmp_path, abs_path)
	if rename_err != OK:
		DirAccess.remove_absolute(tmp_path)
		return rename_err
	return OK


static func _read_int(value: Variant, min_val: int, max_val: int) -> Dictionary:
	var vtype := typeof(value)
	if vtype == TYPE_INT:
		var iv := int(value)
		if iv >= min_val and iv <= max_val:
			return {"ok": true, "value": iv}
		return {"ok": false}
	if vtype == TYPE_FLOAT:
		var fv := float(value)
		if not is_finite(fv) or floor(fv) != fv or absf(fv) > MAX_SAFE_FLOAT_INT:
			return {"ok": false}
		var iv := int(fv)
		if iv >= min_val and iv <= max_val:
			return {"ok": true, "value": iv}
	return {"ok": false}


static func _read_non_negative_int(value: Variant) -> Dictionary:
	var vtype := typeof(value)
	if vtype == TYPE_INT:
		var iv := int(value)
		if iv >= 0:
			return {"ok": true, "value": iv}
		return {"ok": false}
	if vtype == TYPE_FLOAT:
		var fv := float(value)
		if not is_finite(fv) or floor(fv) != fv or fv < 0.0 or fv > MAX_SAFE_FLOAT_INT:
			return {"ok": false}
		return {"ok": true, "value": int(fv)}
	return {"ok": false}
