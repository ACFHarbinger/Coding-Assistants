class_name RelicIcons
extends RefCounted

## Loads relic icon PNGs by relic ID or manifest ID (T200, assets from T192).
## Falls back cleanly to null (hidden TextureRect) when a relic icon is missing.

const Manifest := preload("res://scripts/ui/asset_manifest.gd")

const RELIC_PREFIX := "ui.relic."
const _PNG_DIR := "res://art/ui/relics/png"

const ENERGY_BANK := RELIC_PREFIX + "energy_bank"
const ALLURE_CHARM := RELIC_PREFIX + "allure_charm"
const CLIMAX_SURGE := RELIC_PREFIX + "climax_surge"
const STANCE_CORE := RELIC_PREFIX + "stance_core"
const GOLD_CACHE := RELIC_PREFIX + "gold_cache"
const VIGOR_HEART := RELIC_PREFIX + "vigor_heart"
const DRAW_ORB := RELIC_PREFIX + "draw_orb"
const RETAIN_CLASP := RELIC_PREFIX + "retain_clasp"
const AEGIS_PLATE := RELIC_PREFIX + "aegis_plate"
const TRIGGER_GEAR := RELIC_PREFIX + "trigger_gear"
const HEX_WARD := RELIC_PREFIX + "hex_ward"
const DUELIST_MEDAL := RELIC_PREFIX + "duelist_medal"

const ALL_KINDS: Array[String] = [
	"energy_bank",
	"allure_charm",
	"climax_surge",
	"stance_core",
	"gold_cache",
	"vigor_heart",
	"draw_orb",
	"retain_clasp",
	"aegis_plate",
	"trigger_gear",
	"hex_ward",
	"duelist_medal",
]

static var _cache: Dictionary = {}


static func icon_id_for_relic(relic_or_id: String) -> String:
	var clean := relic_or_id.strip_edges().to_lower()
	if clean.is_empty():
		return ""
	if clean.begins_with(RELIC_PREFIX):
		return clean
	return RELIC_PREFIX + clean


static func load_icon(relic_or_id: String) -> Texture2D:
	var icon_id := icon_id_for_relic(relic_or_id)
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


static func apply_to(rect: TextureRect, relic_or_id: String) -> bool:
	if rect == null:
		return false
	var tex := load_icon(relic_or_id)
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
	if icon_id.begins_with(RELIC_PREFIX):
		var short := icon_id.trim_prefix(RELIC_PREFIX)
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
