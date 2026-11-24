extends PanelContainer

## Horizontal Allure rail (owner §6 option A). Snapshot presentation only.

const MAX_ALLURE := 10
const HudIcons := preload("res://scripts/ui/hud_icons.gd")
const IconsHelper := preload("res://scripts/ui/icons.gd")

const MARK_INK := Color(0.0705882, 0.0745098, 0.109804, 1)
const MARK_PAPER := Color(0.964706, 0.956863, 0.933333, 1)


func bind(state: Dictionary) -> void:
	var value := clampi(int(state.get("allure", 0)), 0, MAX_ALLURE)
	var band := int(state.get("allure_band", 0))
	var band_name := "battle.allure.band.composure"
	var band_mark := "battle.allure.band.mark.composure"
	var color := Color(0.305882, 0.533333, 0.901961, 1)
	if band == 1:
		band_name = "battle.allure.band.neutral"
		band_mark = "battle.allure.band.mark.neutral"
		color = Color(0.898039, 0.752941, 0.482353, 1)
	elif band == 2:
		band_name = "battle.allure.band.abandon"
		band_mark = "battle.allure.band.mark.abandon"
		color = Color(0.878431, 0.32549, 0.32549, 1)
	$Layout/Readout.text = (
		"%s %d · %s %s" % [tr("battle.allure"), value, tr(band_mark), tr(band_name)]
	)
	IconsHelper.apply_to(_ensure_side_icon($Layout/Readout, "BandIcon"), HudIcons.band_icon_id(band))
	$Layout/Readout.add_theme_color_override("font_color", color)
	var ticks: HBoxContainer = $Layout/Ticks
	for i in ticks.get_child_count():
		var tick: ColorRect = ticks.get_child(i)
		var filled := i <= value
		if filled:
			tick.color = color
		else:
			tick.color = Color(0.305882, 0.32549, 0.415686, 1)
		var mark := _ensure_mark(tick)
		mark.text = tr("battle.tick.filled") if filled else tr("battle.tick.empty")
	$Layout/Climax.visible = bool(state.get("climax_fired", false)) or value >= MAX_ALLURE
	$Layout/Climax.text = tr("battle.climax")


func _ensure_mark(tick: Control) -> Label:
	var existing := tick.get_node_or_null("Mark")
	if existing is Label:
		return existing as Label
	var mark := Label.new()
	mark.name = "Mark"
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mark.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	mark.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mark.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mark.add_theme_font_size_override("font_size", 12)
	mark.add_theme_color_override("font_color", MARK_PAPER)
	mark.add_theme_color_override("font_outline_color", MARK_INK)
	mark.add_theme_constant_override("outline_size", 3)
	tick.add_child(mark)
	return mark


## Adds (once) a small icon at the left edge of a label, so the label text and size are untouched.
func _ensure_side_icon(label: Label, icon_name: String) -> TextureRect:
	var existing := label.get_node_or_null(icon_name)
	if existing is TextureRect:
		return existing as TextureRect
	var rect := TextureRect.new()
	rect.name = icon_name
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rect.set_anchors_preset(Control.PRESET_CENTER_LEFT)
	rect.custom_minimum_size = Vector2(20, 20)
	rect.offset_left = 4.0
	rect.offset_right = 24.0
	rect.offset_top = -10.0
	rect.offset_bottom = 10.0
	label.add_child(rect)
	return rect
