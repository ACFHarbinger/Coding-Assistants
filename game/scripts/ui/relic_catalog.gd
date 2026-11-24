class_name RelicCatalog
extends RefCounted

## Loads relic metadata from game/data/relics/relics.json (#39).
## Presentation data only; gameplay rules stay in rules_core.

const DEFAULT_PATH := "res://data/relics/relics.json"

static var _cache: Dictionary = {}
static var _order: PackedStringArray = PackedStringArray()
static var _loaded_path: String = ""


static func load_catalog(path: String = DEFAULT_PATH) -> Dictionary:
	if _loaded_path == path and not _cache.is_empty():
		return _cache
	_cache.clear()
	_order = PackedStringArray()
	_loaded_path = path
	if not FileAccess.file_exists(path):
		return _cache
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return _cache
	var raw_list: Variant = (parsed as Dictionary).get("relics", [])
	if typeof(raw_list) != TYPE_ARRAY:
		return _cache
	for entry in raw_list as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var row := (entry as Dictionary).duplicate(true)
		var relic_id := str(row.get("id", "")).strip_edges().to_lower()
		if relic_id.is_empty():
			continue
		row["id"] = relic_id
		_cache[relic_id] = row
		_order.append(relic_id)
	return _cache


static func get_relic(relic_id: String, path: String = DEFAULT_PATH) -> Dictionary:
	load_catalog(path)
	var key := relic_id.strip_edges().to_lower().trim_prefix("ui.relic.")
	if _cache.has(key):
		return (_cache[key] as Dictionary).duplicate(true)
	return {}


static func all_relics(path: String = DEFAULT_PATH) -> Array[Dictionary]:
	load_catalog(path)
	var out: Array[Dictionary] = []
	for relic_id in _order:
		out.append((_cache[relic_id] as Dictionary).duplicate(true))
	return out


static func starting_relics(run_id: String, path: String = DEFAULT_PATH) -> Array[Dictionary]:
	load_catalog(path)
	var target := run_id.strip_edges().to_lower()
	var out: Array[Dictionary] = []
	for relic_id in _order:
		var row: Dictionary = _cache[relic_id]
		var runs: Variant = row.get("starting_runs", [])
		if typeof(runs) == TYPE_ARRAY and (runs as Array).has(target):
			out.append(row.duplicate(true))
	return out


static func clear_cache() -> void:
	_cache.clear()
	_order = PackedStringArray()
	_loaded_path = ""
