extends PanelContainer

## Horizontal Allure rail (owner §6 option A). Snapshot presentation only.

const MAX_ALLURE := 10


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
	$Layout/Readout.add_theme_color_override("font_color", color)
	var ticks: HBoxContainer = $Layout/Ticks
	for i in ticks.get_child_count():
		var tick: ColorRect = ticks.get_child(i)
		if i <= value:
			tick.color = color
		else:
			tick.color = Color(0.305882, 0.32549, 0.415686, 1)
	$Layout/Climax.visible = bool(state.get("climax_fired", false)) or value >= MAX_ALLURE
	$Layout/Climax.text = tr("battle.climax")
