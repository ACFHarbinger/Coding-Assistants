class_name Icons
extends RefCounted

## Loads UI icon PNG exports by manifest ID (T153).
## Falls back cleanly to null (text-only) when an icon file is missing.

const _Manifest := preload("res://scripts/ui/asset_manifest.gd")
const _Face := preload("res://scripts/ui/card_face.gd")

const COST := "ui.icon.cost"
const STANCE_FLIP := "ui.icon.stance_flip"
const FACE_COMPOSURE := "ui.icon.face_composure"
const FACE_ABANDON := "ui.icon.face_abandon"
const TARGET_SINGLE := "ui.icon.target_single"
const TARGET_ALL := "ui.icon.target_all"

const ALL_IDS: Array[String] = [
	COST,
	STANCE_FLIP,
	FACE_COMPOSURE,
	FACE_ABANDON,
	TARGET_SINGLE,
	TARGET_ALL,
]

const _ICON_PREFIX := "ui.icon."
const _EXPORT_DIR := "res://art/ui/icons/exports"
const _PLACEHOLDER_DIR := "res://assets/icons"

static var _cache: Dictionary = {}


static func load_icon(icon_id: String) -> Texture2D:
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


static func apply_to(rect: TextureRect, icon_id: String) -> bool:
	if rect == null:
		return false
	var tex := load_icon(icon_id)
	if tex != null:
		rect.texture = tex
		rect.visible = true
		return true
	rect.texture = null
	rect.visible = false
	return false


static func target_icon_id(mode: String) -> String:
	if mode == "single_enemy" or mode == "single":
		return TARGET_SINGLE
	if mode == "all_enemies" or mode == "all":
		return TARGET_ALL
	return ""


static func face_icon_id(face_key: String) -> String:
	if face_key == _Face.FACE_COMPOSURE:
		return FACE_COMPOSURE
	if face_key == _Face.FACE_ABANDON:
		return FACE_ABANDON
	return ""


static func clear_cache() -> void:
	_cache.clear()


static func _candidate_paths(icon_id: String) -> PackedStringArray:
	var paths := PackedStringArray()
	var manifest_path := _Manifest.get_asset_path(icon_id)
	if not manifest_path.is_empty():
		if manifest_path.ends_with(".svg"):
			var stem := manifest_path.get_file().get_basename()
			paths.append("%s/%s_128.png" % [_EXPORT_DIR, stem])
		paths.append(manifest_path)
	if icon_id.begins_with(_ICON_PREFIX):
		var short := icon_id.trim_prefix(_ICON_PREFIX)
		var export_path := "%s/%s_128.png" % [_EXPORT_DIR, short]
		if not paths.has(export_path):
			paths.append(export_path)
		var placeholder_path := "%s/%s.png" % [_PLACEHOLDER_DIR, short]
		if not paths.has(placeholder_path):
			paths.append(placeholder_path)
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
