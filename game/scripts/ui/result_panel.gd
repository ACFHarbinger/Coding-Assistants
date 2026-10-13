extends Control

## Win/loss modal. Outcome string comes from the bridge snapshot.


func bind(state: Dictionary) -> void:
	var outcome := str(state.get("outcome", "ongoing"))
	visible = outcome == "win" or outcome == "loss"
	mouse_filter = MOUSE_FILTER_STOP if visible else MOUSE_FILTER_IGNORE
	if not visible:
		return
	var fight_index := int(state.get("fight_index", 0))
	var fight_count := int(state.get("fight_count", 1))
	if fight_count < 1:
		fight_count = 1
	var last_fight := fight_index + 1 >= fight_count
	var outcome_key := "battle.outcome.win"
	if outcome == "loss":
		outcome_key = "battle.outcome.loss"
	elif outcome == "win" and last_fight:
		outcome_key = "battle.outcome.run_win"
	$Outcome.text = tr(outcome_key)
	$Turns.text = tr("battle.result.turns") % int(state.get("turn", 0))
	$Allure.text = tr("battle.result.allure") % int(state.get("allure", 0))
	$NextFight.visible = outcome == "win" and not last_fight
	$NextFight.text = tr("battle.next_fight")
	$Restart.text = tr("battle.restart")
	$ReturnMenu.text = tr("ui.menu.return_menu")
