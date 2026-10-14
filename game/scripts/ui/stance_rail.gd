extends PanelContainer

## Stance rail for P-B. Snapshot presentation only; passives come from the deck JSON.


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
	$Layout/Passive.text = _passive_text(stance)
	$Layout/Passive.add_theme_color_override("font_color", color)
	$Layout/ComposureTick.color = (color if stance == 0 else Color(0.305882, 0.32549, 0.415686, 1))
	$Layout/AbandonTick.color = (color if stance != 0 else Color(0.305882, 0.32549, 0.415686, 1))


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
