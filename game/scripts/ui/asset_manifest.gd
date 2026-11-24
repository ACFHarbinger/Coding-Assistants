class_name AssetManifest
extends RefCounted

## Loads assets from the manifest (game/data/assets/manifest.json) by ID (RP-8A).

const MANIFEST_PATH := "res://data/assets/manifest.json"

static var _entries: Dictionary = {}
static var _tiers: Dictionary = {}
static var _statuses: Dictionary = {}
static var _kinds: Dictionary = {}
static var _meta: Dictionary = {}
static var _textures: Dictionary = {}
static var _loaded: bool = false


static func get_asset_path(asset_id: String) -> String:
	_ensure_manifest()
	return str(_entries.get(asset_id, ""))


static func get_tier(asset_id: String) -> String:
	_ensure_manifest()
	return str(_tiers.get(asset_id, ""))


static func get_status(asset_id: String) -> String:
	_ensure_manifest()
	return str(_statuses.get(asset_id, ""))


static func get_kind(asset_id: String) -> String:
	_ensure_manifest()
	return str(_kinds.get(asset_id, ""))


static func get_asset_meta(asset_id: String) -> Dictionary:
	_ensure_manifest()
	var meta_val: Variant = _meta.get(asset_id, {})
	if typeof(meta_val) == TYPE_DICTIONARY:
		return (meta_val as Dictionary).duplicate()
	return {}


static func list_ids_by_kind(kind: String, required_status: String = "") -> PackedStringArray:
	_ensure_manifest()
	var ids: Array[String] = []
	for id_val: Variant in _kinds.keys():
		var id := str(id_val)
		if str(_kinds.get(id, "")) != kind:
			continue
		if not required_status.is_empty() and str(_statuses.get(id, "")) != required_status:
			continue
		ids.append(id)
	ids.sort()
	return PackedStringArray(ids)


static func load_video_stream(asset_id: String, require_locked: bool = false) -> VideoStreamTheora:
	_ensure_manifest()
	if not _entries.has(asset_id):
		return null
	if require_locked and str(_statuses.get(asset_id, "")) != "locked":
		return null
	var path := str(_entries[asset_id])
	if path.is_empty() or not FileAccess.file_exists(path):
		printerr("Warning: Manifest clip path '%s' does not exist for '%s'" % [path, asset_id])
		return null
	var stream := VideoStreamTheora.new()
	stream.file = path
	return stream


static func load_texture(asset_id: String) -> Texture2D:
	if _textures.has(asset_id):
		return _textures[asset_id]
	_ensure_manifest()
	if not _entries.has(asset_id):
		printerr("Warning: Missing manifest entry for '%s'" % asset_id)
		return null
	var path := str(_entries[asset_id])
	if not FileAccess.file_exists(path) and not ResourceLoader.exists(path):
		printerr("Warning: Manifest asset path '%s' does not exist for '%s'" % [path, asset_id])
		return null
	var tex: Texture2D = null
	if ResourceLoader.exists(path):
		var res: Resource = load(path)
		if res is Texture2D:
			tex = res
	if tex == null and FileAccess.file_exists(path):
		var img := Image.load_from_file(path)
		if img != null:
			tex = ImageTexture.create_from_image(img)
	if tex != null:
		_textures[asset_id] = tex
		return tex
	printerr("Warning: Could not load texture from '%s' for '%s'" % [path, asset_id])
	return null


static func _ensure_manifest() -> void:
	if _loaded:
		return
	_loaded = true
	var file := FileAccess.open(MANIFEST_PATH, FileAccess.READ)
	if file == null:
		printerr("Warning: AssetManifest could not open %s" % MANIFEST_PATH)
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		printerr("Warning: AssetManifest JSON root is not an object: %s" % MANIFEST_PATH)
		return
	var assets_val: Variant = parsed.get("assets", [])
	if typeof(assets_val) != TYPE_ARRAY:
		return
	for entry_val: Variant in assets_val:
		if typeof(entry_val) == TYPE_DICTIONARY:
			var id := str(entry_val.get("id", ""))
			# v2 rows (#111): import_path is what the engine loads; v1 rows have only path.
			var path := str(entry_val.get("import_path", ""))
			if path.is_empty():
				path = str(entry_val.get("path", ""))
			if not id.is_empty() and not path.is_empty():
				_entries[id] = path
				var tier_val: Variant = entry_val.get("tier", "")
				if typeof(tier_val) == TYPE_STRING and not tier_val.is_empty():
					_tiers[id] = tier_val
				else:
					_tiers.erase(id)
				var status_val: Variant = entry_val.get("status", "")
				if typeof(status_val) == TYPE_STRING and not status_val.is_empty():
					_statuses[id] = status_val
				else:
					_statuses.erase(id)
				var kind_val: Variant = entry_val.get("kind", "")
				if typeof(kind_val) == TYPE_STRING and not kind_val.is_empty():
					_kinds[id] = kind_val
				else:
					_kinds.erase(id)
				var meta := {}
				for field in ["width", "height", "fps", "frames", "duration_s", "loop", "sha256", "provenance_id"]:
					if entry_val.has(field):
						meta[field] = entry_val[field]
				_meta[id] = meta
