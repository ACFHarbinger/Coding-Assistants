extends PanelContainer

## Player HUD: HP, block, energy, Allure band, stance. Snapshot presentation only.
## Icons (HudIcons) sit before the labels; when an icon PNG is missing the label keeps its
## text prefix, so the numbers stay readable.

const HudIcons := preload("res://scripts/ui/hud_icons.gd")
const IconsHelper := preload("res://scripts/ui/icons.gd")


func bind(state: Dictionary) -> void:
	var hp := int(state.get("player_hp", 0))
	var hp_max := int(state.get("player_hp_max", hp))
	var hp_text := "%d/%d" % [hp, hp_max]
	var block_text := "%d" % int(state.get("block", 0))
	var energy_text := "%d" % int(state.get("energy", 0))
	_set_with_icon($Layout/Row/Hp, "HpIcon", HudIcons.HP, tr("battle.hp"), hp_text)
	_set_with_icon($Layout/Row/Block, "BlockIcon", HudIcons.BLOCK, tr("battle.block"), block_text)
	_set_with_icon(
		$Layout/Row/Energy, "EnergyIcon", HudIcons.ENERGY, tr("battle.energy"), energy_text
	)
	var stance := int(state.get("stance", 0))
	var stance_mark := "battle.stance.mark.composure"
	var stance_name := "battle.stance.composure"
	if stance != 0:
		stance_mark = "battle.stance.mark.abandon"
		stance_name = "battle.stance.abandon"
	$Layout/Row/Stance.visible = SessionSettings.is_stance()
	var stance_icon := _ensure_icon($Layout/Row/Stance, "StanceIcon")
	$Layout/Row/Stance.text = (
		"%s %s" % [tr(stance_mark), tr(stance_name)]
		if IconsHelper.apply_to(stance_icon, HudIcons.stance_icon_id(stance))
		else "%s %s %s" % [tr("battle.stance"), tr(stance_mark), tr(stance_name)]
	)
	stance_icon.visible = stance_icon.visible and $Layout/Row/Stance.visible
	var band := int(state.get("allure_band", 0))
	var band_mark := "battle.allure.band.mark.composure"
	var band_name := "battle.allure.band.composure"
	if band == 1:
		band_mark = "battle.allure.band.mark.neutral"
		band_name = "battle.allure.band.neutral"
	elif band == 2:
		band_mark = "battle.allure.band.mark.abandon"
		band_name = "battle.allure.band.abandon"
	$Layout/Allure.visible = not SessionSettings.is_stance()
	$Layout/Allure.text = (
		"%s %d %s %s"
		% [
			tr("battle.allure"),
			int(state.get("allure", 0)),
			tr(band_mark),
			tr(band_name),
		]
	)
	$Layout/Climax.visible = (
		not SessionSettings.is_stance() and bool(state.get("climax_fired", false))
	)
	$Layout/Climax.text = tr("battle.climax")


## Sets the label to "text" when the icon loaded, else "prefix text".
func _set_with_icon(label: Label, icon_name: String, icon_id: String, prefix: String, text: String) -> void:
	var rect := _ensure_icon(label, icon_name)
	var has_icon := IconsHelper.apply_to(rect, icon_id)
	label.text = text if has_icon else "%s %s" % [prefix, text]


## Returns the TextureRect sibling "icon_name" placed just before the label, creating it once.
func _ensure_icon(label: Control, icon_name: String) -> TextureRect:
	var parent := label.get_parent()
	var existing := parent.get_node_or_null(icon_name)
	if existing is TextureRect:
		return existing as TextureRect
	var rect := TextureRect.new()
	rect.name = icon_name
	rect.custom_minimum_size = Vector2(20, 20)
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rect.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	parent.add_child(rect)
	parent.move_child(rect, label.get_index())
	return rect
