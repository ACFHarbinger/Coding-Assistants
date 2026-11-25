extends Control

## Win/loss modal. Outcome string comes from the bridge snapshot.

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")
const COLOR_WIN := Color(0.313725, 0.784314, 0.470588, 1)
const COLOR_LOSS := Color(0.878431, 0.32549, 0.32549, 1)


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)


func bind(state: Dictionary) -> void:
	var outcome := str(state.get("outcome", "ongoing"))
	visible = outcome == "win" or outcome == "loss"
	mouse_filter = MOUSE_FILTER_STOP if visible else MOUSE_FILTER_IGNORE
	if not visible:
		$Encounter.text = ""
		$Payout.text = ""
		$Payout.visible = false
		$Outcome.remove_theme_color_override("font_color")
		return
	var fight_index := int(state.get("fight_index", 0))
	var fight_count := int(state.get("fight_count", 1))
	if fight_count < 1:
		fight_count = 1
	var last_fight := fight_index + 1 >= fight_count
	var outcome_key := "battle.outcome.win"
	var outcome_color := COLOR_WIN
	if outcome == "loss":
		outcome_key = "battle.outcome.loss"
		outcome_color = COLOR_LOSS
	elif outcome == "win" and last_fight:
		outcome_key = "battle.outcome.run_win"
	$Outcome.text = tr(outcome_key)
	$Outcome.add_theme_color_override("font_color", outcome_color)
	var encounter_id := str(state.get("encounter_id", ""))
	$Encounter.text = tr(_encounter_name_key(encounter_id, fight_index))
	$Turns.text = tr("battle.result.turns") % int(state.get("turn", 0))
	$Allure.text = tr("battle.result.allure") % int(state.get("allure", 0))
	# #194: run-end summary — the payout computed from the replay log by the
	# core (never a client report), shown only when the run is finished.
	if bool(state.get("run_finished", false)) and state.has("payout_scrip"):
		var scrip := int(state.get("payout_scrip", 0))
		var seals := int(state.get("payout_seals", 0))
		if bool(state.get("run_won", false)):
			$Payout.text = tr("battle.result.payout_win") % [scrip, seals]
		else:
			$Payout.text = tr("battle.result.payout_loss") % scrip
		$Payout.visible = true
	else:
		$Payout.text = ""
		$Payout.visible = false
	$NextFight.visible = outcome == "win" and not last_fight
	$NextFight.text = tr("battle.next_fight")
	$Restart.text = tr("battle.restart")
	$ReturnMenu.text = tr("ui.menu.return_menu")


func _encounter_name_key(encounter_id: String, fight_index: int) -> String:
	match encounter_id:
		"e1_sparring_partner":
			return "battle.encounter.name"
		"e2_street_duelist":
			return "battle.encounter.e2"
		"e3_twin_blades":
			return "battle.encounter.e3"
	if fight_index == 1:
		return "battle.encounter.e2"
	if fight_index == 2:
		return "battle.encounter.e3"
	return "battle.encounter.name"
