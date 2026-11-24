class_name CardClips
extends RefCounted

## Resolves locked idle clips for cards via AssetManifest (#105, Lane 3.3).

const CLIP_KIND := "clip"
const LOCKED_STATUS := "locked"
const PREFERRED_TAKES: Array[String] = ["idle-alert", "idle-breeze"]


static func card_clip_prefix(card_id: String) -> String:
	if card_id.is_empty():
		return ""
	return "clip." + card_id.replace("_", "-") + "."


static func locked_clip_ids_for_card(card_id: String) -> PackedStringArray:
	var prefix := card_clip_prefix(card_id)
	if prefix.is_empty():
		return PackedStringArray()
	var matched: Array[String] = []
	for asset_id in AssetManifest.list_ids_by_kind(CLIP_KIND, LOCKED_STATUS):
		if not asset_id.begins_with(prefix):
			continue
		var path := AssetManifest.get_asset_path(asset_id)
		if path.is_empty() or not FileAccess.file_exists(path):
			continue
		matched.append(asset_id)
	if matched.is_empty():
		return PackedStringArray()
	var ordered: Array[String] = []
	for take in PREFERRED_TAKES:
		var preferred_id: String = prefix + take
		if matched.has(preferred_id):
			ordered.append(preferred_id)
	for asset_id in matched:
		if not ordered.has(asset_id):
			ordered.append(asset_id)
	return PackedStringArray(ordered)


static func primary_clip_id(card_id: String) -> String:
	var ids := locked_clip_ids_for_card(card_id)
	if ids.is_empty():
		return ""
	return ids[0]


static func variant_label(clip_id: String) -> String:
	var parts := clip_id.split(".")
	if parts.size() >= 3:
		return parts[parts.size() - 1]
	return clip_id


static func clip_aspect_ratio(clip_id: String) -> float:
	var meta := AssetManifest.get_asset_meta(clip_id)
	var width := float(meta.get("width", 480))
	var height := float(meta.get("height", 640))
	if width > 0.0 and height > 0.0:
		return width / height
	return 0.75
