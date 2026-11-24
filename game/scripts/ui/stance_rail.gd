extends PanelContainer

## Stance rail for P-B. Snapshot presentation only; passives come from the deck JSON.

const HudIcons := preload("res://scripts/ui/hud_icons.gd")
const IconsHelper := preload("res://scripts/ui/icons.gd")

const MARK_INK := Color(0.0705882, 0.0745098, 0.109804, 1)
const MARK_PAPER := Color(0.964706, 0.956863, 0.933333, 1)


func bind(state: Dictionary) -> void:
	var stance := int(state.get("stance", 0))
	var stance_mark := "battle.stance.mark.composure"
	var stance_name := "battle.stance.composure"
	var color := Color(0.305882, 0.533333, 0.901961, 1)
	if stance != 0:
		stance_mark = "battle.stance.mark.abandon"
		stance_name = "battle.stance.abandon"
		color = Color(0.878431, 0.32549, 0.32549, 1)
	$Layout/Stance.text = ("%s %s %s" % [tr("battle.stance"), tr(stance_mark), tr(stance_name)])
	$Layout/Stance.add_theme_color_override("font_color", color)
	IconsHelper.apply_to(_ensure_side_icon($Layout/Stance, "StanceIcon"), HudIcons.stance_icon_id(stance))
	$Layout/Passive.text = _passive_text(stance)
	$Layout/Passive.add_theme_color_override("font_color", color)
	$Layout/ComposureTick.color = (color if stance == 0 else Color(0.305882, 0.32549, 0.415686, 1))
	$Layout/AbandonTick.color = (color if stance != 0 else Color(0.305882, 0.32549, 0.415686, 1))
	var composure_mark := tr("battle.stance.mark.composure")
	var abandon_mark := tr("battle.stance.mark.abandon")
	var composure_label := _ensure_mark($Layout/ComposureTick)
	var abandon_label := _ensure_mark($Layout/AbandonTick)
	if stance == 0:
		composure_label.text = tr("battle.tick.active") % composure_mark
		abandon_label.text = abandon_mark
	else:
		composure_label.text = composure_mark
		abandon_label.text = tr("battle.tick.active") % abandon_mark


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
	mark.add_theme_font_size_override("font_size", 14)
	mark.add_theme_color_override("font_color", MARK_PAPER)
	mark.add_theme_color_override("font_outline_color", MARK_INK)
	mark.add_theme_constant_override("outline_size", 3)
	tick.add_child(mark)
	return mark


func _passive_text(stance: int) -> String:
	var table := SessionSettings.stance_passives()
	var key := "abandon" if stance != 0 else "composure"
	var row: Variant = table.get(key, {})
	if typeof(row) != TYPE_DICTIONARY:
		return ""
	var passive: Dictionary = row
	if stance == 0:
		return tr("battle.stance.passive.composure") % int(passive.get("block_bonus", 0))
	return tr("battle.stance.passive.abandon") % int(passive.get("damage_bonus", 0))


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
