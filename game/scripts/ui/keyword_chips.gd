class_name KeywordChips
extends RefCounted

## Builds compact icon+value keyword chips for card_frame from card JSON effects/flags (T190).
## Uses ui.icon.* PNG exports via Icons; falls back cleanly to text if an icon is missing.

const IconsHelper := preload("res://scripts/ui/icons.gd")
const FaceHelper := preload("res://scripts/ui/card_face.gd")

const ICON_PREFIX := "ui.icon."
const MAX_CHIPS := 4
const _INK_COLOR := Color(0.0705882, 0.0745098, 0.109804, 1)

const _EFFECT_ICON_SHORT := {
	"damage": "damage",
	"block": "block",
	"draw": "draw",
	"allure": "allure",
	"energy": "energy",
	"heal": "heal",
	"discard": "discard",
	"remove_block": "remove_block",
	"flip_stance": "stance_flip",
	"focus_next_attack": "focus",
	"gain_energy_next_turn": "energy_next",
	"weak": "weak",
	"buff": "buff",
	"debuff": "debuff",
	"retain": "retain",
	"exhaust": "exhaust",
}


static func icon_id_for_keyword(keyword: String) -> String:
	var key := keyword.strip_edges().to_lower()
	if key.is_empty():
		return ""
	var short := str(_EFFECT_ICON_SHORT.get(key, key))
	return ICON_PREFIX + short


static func extract_chips(data: Dictionary, active_face_key: String = "") -> Array[Dictionary]:
	var source := data
	if FaceHelper.has_faces(data):
		var face_key := active_face_key
		if face_key.is_empty():
			face_key = FaceHelper.FACE_COMPOSURE
		var face := FaceHelper.face_dict(data, face_key)
		if not face.is_empty():
			source = face

	var chips: Array[Dictionary] = []
	var seen := {}
	for effect_val in source.get("effects", []):
		if typeof(effect_val) != TYPE_DICTIONARY:
			continue
		var effect := effect_val as Dictionary
		var kind := str(effect.get("type", "")).strip_edges().to_lower()
		var mapped := _effect_keyword(kind, effect)
		if mapped.is_empty():
			continue
		var value := _effect_value(kind, effect)
		_append_unique(chips, seen, mapped, value)

	if bool(source.get("retain", false)) or bool(data.get("retain", false)):
		_append_unique(chips, seen, "retain", "")
	if bool(source.get("exhaust", false)) or bool(data.get("exhaust", false)):
		_append_unique(chips, seen, "exhaust", "")

	for kw_val in source.get("keywords", []):
		var kw := str(kw_val).strip_edges().to_lower()
		if not kw.is_empty():
			_append_unique(chips, seen, kw, "")

	return chips


static func populate(
	container: Container, data: Dictionary, active_face_key: String = ""
) -> PackedStringArray:
	var loaded_ids := PackedStringArray()
	if container == null:
		return loaded_ids
	for child in container.get_children():
		container.remove_child(child)
		child.free()

	var chips := extract_chips(data, active_face_key)
	for i in range(chips.size()):
		var chip := chips[i]
		var kw := str(chip.get("keyword", ""))
		var icon_id := str(chip.get("icon_id", ""))
		var value := str(chip.get("value", ""))
		var row := HBoxContainer.new()
		row.name = "Chip_%d_%s" % [i, kw]
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_theme_constant_override("separation", 2)

		var icon_rect := TextureRect.new()
		icon_rect.name = "Icon"
		icon_rect.custom_minimum_size = Vector2(14, 14)
		icon_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var has_icon := IconsHelper.apply_to(icon_rect, icon_id)
		row.add_child(icon_rect)

		var text := value if has_icon else (kw if value.is_empty() else "%s %s" % [kw, value])
		if not text.is_empty():
			var lbl := Label.new()
			lbl.name = "Value"
			lbl.text = text
			lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
			lbl.add_theme_color_override("font_color", _INK_COLOR)
			lbl.add_theme_font_size_override("font_size", 11)
			row.add_child(lbl)

		container.add_child(row)
		if has_icon:
			loaded_ids.append(icon_id)

	container.visible = not chips.is_empty()
	return loaded_ids


static func _effect_keyword(kind: String, effect: Dictionary) -> String:
	if kind == "status_damage_mod":
		var amount := int(effect.get("amount", 0))
		if amount < 0 or str(effect.get("status", "")).to_lower() == "weak":
			return "weak"
		if amount > 0:
			return "buff"
		return "debuff"
	if _EFFECT_ICON_SHORT.has(kind):
		return kind
	return ""


static func _effect_value(kind: String, effect: Dictionary) -> String:
	if not effect.has("amount"):
		return ""
	var amount := int(effect.get("amount", 0))
	if kind == "energy" or kind == "gain_energy_next_turn" or kind == "allure":
		return ("+%d" % amount) if amount > 0 else str(amount)
	if kind == "status_damage_mod":
		return str(absi(amount))
	return str(amount)


static func _append_unique(
	chips: Array[Dictionary], seen: Dictionary, keyword: String, value: String
) -> void:
	if chips.size() >= MAX_CHIPS:
		return
	var dedupe_key := "%s:%s" % [keyword, value]
	if seen.has(dedupe_key):
		return
	seen[dedupe_key] = true
	(
		chips
		. append(
			{
				"keyword": keyword,
				"icon_id": icon_id_for_keyword(keyword),
				"value": value,
			}
		)
	)
