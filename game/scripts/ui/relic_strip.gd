extends PanelContainer

## Presentation stub for the run HUD relic strip (T200).
## Populates relic slots from game/art/ui/relics/png/ via RelicIcons with clean text fallback.

const RelicIconsHelper := preload("res://scripts/ui/relic_icons.gd")
const RelicCatalogHelper := preload("res://scripts/ui/relic_catalog.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

var _relic_ids: PackedStringArray = PackedStringArray()
var _loaded_icons: int = 0

@onready var _slots: HBoxContainer = $Slots


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)


func set_relics(relics: Array) -> int:
	_relic_ids = PackedStringArray()
	_loaded_icons = 0
	if _slots == null:
		return 0
	for child in _slots.get_children():
		_slots.remove_child(child)
		child.free()

	for i in range(relics.size()):
		var entry: Variant = relics[i]
		var relic_id := ""
		var title := ""
		var summary := ""
		if typeof(entry) == TYPE_DICTIONARY:
			var dict := entry as Dictionary
			relic_id = str(dict.get("id", "")).strip_edges().to_lower()
			title = str(dict.get("name", ""))
			summary = str(dict.get("summary", ""))
		else:
			relic_id = str(entry).strip_edges().to_lower()
		if relic_id.is_empty():
			continue
		var short_id := relic_id.trim_prefix(RelicIconsHelper.RELIC_PREFIX)
		if title.is_empty() or summary.is_empty():
			var meta := RelicCatalogHelper.get_relic(short_id)
			if title.is_empty():
				title = str(meta.get("name", ""))
			if summary.is_empty():
				summary = str(meta.get("summary", ""))
		if title.is_empty():
			title = short_id.replace("_", " ").capitalize()

		var slot := HBoxContainer.new()
		slot.name = "Relic_%d_%s" % [i, short_id]
		slot.tooltip_text = title if summary.is_empty() else "%s — %s" % [title, summary]
		slot.add_theme_constant_override("separation", 4)

		var icon_rect := TextureRect.new()
		icon_rect.name = "Icon"
		icon_rect.custom_minimum_size = Vector2(32, 32)
		icon_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var has_icon := RelicIconsHelper.apply_to(icon_rect, relic_id)
		slot.add_child(icon_rect)

		if not has_icon:
			var fallback := Label.new()
			fallback.name = "Fallback"
			fallback.text = title
			fallback.mouse_filter = Control.MOUSE_FILTER_IGNORE
			fallback.add_theme_font_size_override("font_size", 12)
			slot.add_child(fallback)
		else:
			_loaded_icons += 1

		_slots.add_child(slot)
		_relic_ids.append(RelicIconsHelper.icon_id_for_relic(relic_id))

	visible = not _relic_ids.is_empty()
	return _relic_ids.size()


func load_run_relics(run_id: String, catalog_path: String = RelicCatalogHelper.DEFAULT_PATH) -> int:
	return set_relics(RelicCatalogHelper.starting_relics(run_id, catalog_path))


func load_all_catalog_relics(catalog_path: String = RelicCatalogHelper.DEFAULT_PATH) -> int:
	return set_relics(RelicCatalogHelper.all_relics(catalog_path))


func relic_count() -> int:
	return _relic_ids.size()


func loaded_icon_count() -> int:
	return _loaded_icons


func relic_ids() -> PackedStringArray:
	return _relic_ids
