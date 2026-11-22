class_name AssetManifest
extends RefCounted

## Loads assets from the manifest (game/data/assets/manifest.json) by ID (RP-8A).

const MANIFEST_PATH := "res://data/assets/manifest.json"

static var _entries: Dictionary = {}
static var _tiers: Dictionary = {}
static var _textures: Dictionary = {}
static var _loaded: bool = false


static func get_asset_path(asset_id: String) -> String:
	_ensure_manifest()
	return str(_entries.get(asset_id, ""))


static func get_tier(asset_id: String) -> String:
	_ensure_manifest()
	return str(_tiers.get(asset_id, ""))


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
