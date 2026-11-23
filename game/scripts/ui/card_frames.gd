class_name CardFrames
extends RefCounted

## Loads 9-slice card-frame border PNGs by card rarity / manifest ID (T170).
## Falls back cleanly to null (hidden NinePatchRect) when a frame file is missing.

const Manifest := preload("res://scripts/ui/asset_manifest.gd")
const CatalogView := preload("res://scripts/ui/card_catalog_view.gd")

const FRAME_PREFIX := "ui.frame."
const _CARD_PREFIX := "card_"
const _PNG_DIR := "res://art/ui/frames/png"

const COMMON := FRAME_PREFIX + "card_common"
const UNCOMMON := FRAME_PREFIX + "card_uncommon"
const RARE := FRAME_PREFIX + "card_rare"

const ALL_IDS: Array[String] = [
	COMMON,
	UNCOMMON,
	RARE,
]

## Canonical 9-slice patch margins from game/art/ui/frames/README.md (250x400 1x export).
const PATCH_MARGIN_LEFT := 28
const PATCH_MARGIN_TOP := 36
const PATCH_MARGIN_RIGHT := 28
const PATCH_MARGIN_BOTTOM := 36

static var _cache: Dictionary = {}


static func card_rarity(data: Dictionary) -> String:
	var explicit := str(data.get("rarity", "")).strip_edges().to_lower()
	if not explicit.is_empty():
		return explicit
	if CatalogView.is_stance_card(data):
		return "rare"
	if CatalogView.is_allure_hook(data):
		return "uncommon"
	return "common"


static func frame_id_for_rarity(rarity: String) -> String:
	match rarity.strip_edges().to_lower():
		"common":
			return COMMON
		"uncommon":
			return UNCOMMON
		"rare":
			return RARE
	return ""


static func load_frame(frame_id: String) -> Texture2D:
	if frame_id.is_empty():
		return null
	if _cache.has(frame_id):
		return _cache[frame_id]
	for path in _candidate_paths(frame_id):
		var tex := _load_texture_path(path)
		if tex != null:
			_cache[frame_id] = tex
			return tex
	return null


static func apply_to(patch: NinePatchRect, frame_id: String) -> bool:
	if patch == null:
		return false
	var tex := load_frame(frame_id)
	if tex != null:
		var scale := 2 if tex.get_width() >= 500 else 1
		patch.texture = tex
		patch.draw_center = false
		patch.patch_margin_left = PATCH_MARGIN_LEFT * scale
		patch.patch_margin_top = PATCH_MARGIN_TOP * scale
		patch.patch_margin_right = PATCH_MARGIN_RIGHT * scale
		patch.patch_margin_bottom = PATCH_MARGIN_BOTTOM * scale
		patch.visible = true
		return true
	patch.texture = null
	patch.visible = false
	return false


static func clear_cache() -> void:
	_cache.clear()


static func _candidate_paths(frame_id: String) -> PackedStringArray:
	var paths := PackedStringArray()
	var manifest_path := Manifest.get_asset_path(frame_id)
	if not manifest_path.is_empty():
		if manifest_path.ends_with(".svg"):
			var stem := manifest_path.get_file().get_basename()
			paths.append("%s/%s_250x400.png" % [_PNG_DIR, stem])
		paths.append(manifest_path)
	var full_prefix := FRAME_PREFIX + _CARD_PREFIX
	if frame_id.begins_with(full_prefix):
		var short := frame_id.trim_prefix(full_prefix)
		var png_1x := "%s/%s_250x400.png" % [_PNG_DIR, short]
		if not paths.has(png_1x):
			paths.append(png_1x)
		var png_2x := "%s/%s_500x800.png" % [_PNG_DIR, short]
		if not paths.has(png_2x):
			paths.append(png_2x)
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
