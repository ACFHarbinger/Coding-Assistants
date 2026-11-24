class_name HudIcons
extends RefCounted

## Icon lookup and labelled chips for the battle HUD, stance and Allure rails.
## Additive helper (not wired into scenes yet). Falls back to text when a PNG is missing.

const IconsHelper := preload("res://scripts/ui/icons.gd")

const HP := "ui.icon.hp"
const ENERGY := "ui.icon.energy"
const ENERGY_NEXT := "ui.icon.energy_next"
const DECK := "ui.icon.deck"
const DISCARD := "ui.icon.discard"
const DRAW := "ui.icon.draw"
const BLOCK := "ui.icon.block"
const STANCE_FLIP := "ui.icon.stance_flip"
const FACE_ABANDON := "ui.icon.face_abandon"
const FACE_COMPOSURE := "ui.icon.face_composure"
const FACE_NEUTRAL := "ui.icon.face_neutral"
const ALLURE := "ui.icon.allure"
const ALLURE_DOWN := "ui.icon.allure_down"

const ALL_IDS: Array[String] = [
	HP,
	ENERGY,
	ENERGY_NEXT,
	DECK,
	DISCARD,
	DRAW,
	BLOCK,
	STANCE_FLIP,
	FACE_ABANDON,
	FACE_COMPOSURE,
	FACE_NEUTRAL,
	ALLURE,
	ALLURE_DOWN,
]

const _ICON_SIZE := Vector2(20, 20)


static func texture(icon_id: String) -> Texture2D:
	return IconsHelper.load_icon(icon_id)


## Stance int from the snapshot (0 = composure, otherwise abandon).
static func stance_icon_id(stance: int) -> String:
	return FACE_COMPOSURE if stance == 0 else FACE_ABANDON


## Allure band from the snapshot (0 composure, 1 neutral, 2 abandon).
static func band_icon_id(band: int) -> String:
	if band == 1:
		return FACE_NEUTRAL
	if band == 2:
		return FACE_ABANDON
	return FACE_COMPOSURE


## Builds an HBox with an icon (when available) and a label. Without the icon the
## label reads "fallback_label text" so the number is never lost.
static func make_chip(
	icon_id: String, text: String, fallback_label: String = "", color: Color = Color(1, 1, 1, 1)
) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.name = "HudChip"
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_theme_constant_override("separation", 4)
	var rect := TextureRect.new()
	rect.name = "Icon"
	rect.custom_minimum_size = _ICON_SIZE
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var has_icon := IconsHelper.apply_to(rect, icon_id)
	row.add_child(rect)
	var label := Label.new()
	label.name = "Value"
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_color_override("font_color", color)
	label.text = text if (has_icon or fallback_label.is_empty()) else "%s %s" % [fallback_label, text]
	row.add_child(label)
	row.set_meta("icon_id", icon_id)
	row.set_meta("has_icon", has_icon)
	return row


## Updates an existing chip in place (same fallback rule as make_chip).
static func update_chip(row: HBoxContainer, text: String, fallback_label: String = "") -> void:
	if row == null:
		return
	var has_icon := bool(row.get_meta("has_icon", false))
	var label := row.get_node_or_null("Value") as Label
	if label != null:
		label.text = text if (has_icon or fallback_label.is_empty()) else "%s %s" % [fallback_label, text]
