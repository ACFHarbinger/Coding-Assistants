extends PanelContainer

## Player HUD: HP, block, energy, Allure band, stance. Snapshot presentation only.


func bind(state: Dictionary) -> void:
	var hp := int(state.get("player_hp", 0))
	var hp_max := int(state.get("player_hp_max", hp))
	$Layout/Row/Hp.text = "%s %d/%d" % [tr("battle.hp"), hp, hp_max]
	$Layout/Row/Block.text = "%s %d" % [tr("battle.block"), int(state.get("block", 0))]
	$Layout/Row/Energy.text = "%s %d" % [tr("battle.energy"), int(state.get("energy", 0))]
	var stance := int(state.get("stance", 0))
	var stance_mark := "battle.stance.mark.composure"
	var stance_name := "battle.stance.composure"
	if stance != 0:
		stance_mark = "battle.stance.mark.abandon"
		stance_name = "battle.stance.abandon"
	$Layout/Row/Stance.visible = SessionSettings.is_stance()
	$Layout/Row/Stance.text = (
		"%s %s %s"
		% [
			tr("battle.stance"),
			tr(stance_mark),
			tr(stance_name),
		]
	)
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
