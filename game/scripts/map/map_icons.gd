class_name MapIcons
extends RefCounted

## Loads run-map node icon PNGs by kind or manifest ID (T200, assets from T188).
## Falls back cleanly to null (hidden TextureRect) when a map icon is missing.

const Manifest := preload("res://scripts/ui/asset_manifest.gd")

const MAP_PREFIX := "ui.map."
const _PNG_DIR := "res://art/ui/map/png"

const BATTLE := MAP_PREFIX + "battle"
const ELITE := MAP_PREFIX + "elite"
const REST := MAP_PREFIX + "rest"
const SHOP := MAP_PREFIX + "shop"
const EVENT := MAP_PREFIX + "event"
const BOSS := MAP_PREFIX + "boss"

const ALL_KINDS: Array[String] = [
	"battle",
	"elite",
	"rest",
	"shop",
	"event",
	"boss",
]

static var _cache: Dictionary = {}


static func icon_id_for_kind(kind_or_id: String) -> String:
	var clean := kind_or_id.strip_edges().to_lower()
	if clean.is_empty():
		return ""
	if clean.begins_with(MAP_PREFIX):
		return clean
	return MAP_PREFIX + clean


static func load_icon(kind_or_id: String) -> Texture2D:
	var icon_id := icon_id_for_kind(kind_or_id)
	if icon_id.is_empty():
		return null
	if _cache.has(icon_id):
		return _cache[icon_id]
	for path in _candidate_paths(icon_id):
		var tex := _load_texture_path(path)
		if tex != null:
			_cache[icon_id] = tex
			return tex
	return null


static func apply_to(rect: TextureRect, kind_or_id: String) -> bool:
	if rect == null:
		return false
	var tex := load_icon(kind_or_id)
	if tex != null:
		rect.texture = tex
		rect.visible = true
		return true
	rect.texture = null
	rect.visible = false
	return false


static func clear_cache() -> void:
	_cache.clear()


static func _candidate_paths(icon_id: String) -> PackedStringArray:
	var paths := PackedStringArray()
	var manifest_path := Manifest.get_asset_path(icon_id)
	if not manifest_path.is_empty():
		if manifest_path.ends_with(".svg"):
			var stem := manifest_path.get_file().get_basename()
			paths.append("%s/%s_128.png" % [_PNG_DIR, stem])
		paths.append(manifest_path)
	if icon_id.begins_with(MAP_PREFIX):
		var short := icon_id.trim_prefix(MAP_PREFIX)
		var png_128 := "%s/%s_128.png" % [_PNG_DIR, short]
		if not paths.has(png_128):
			paths.append(png_128)
		var png_32 := "%s/%s_32.png" % [_PNG_DIR, short]
		if not paths.has(png_32):
			paths.append(png_32)
	return paths


static func _load_texture_path(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		var res: Resource = load(path)
		if res is Texture2D:
			return res as Texture2D
	if FileAccess.file_exists(path):
		var abs_path := ProjectSettings.globalize_path(path)
		var img := Image.load_from_file(abs_path)
		if img != null and not img.is_empty():
			return ImageTexture.create_from_image(img)
	return null
