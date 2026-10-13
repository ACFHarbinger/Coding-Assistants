extends VBoxContainer

## Win/loss overlay. Outcome string comes from the bridge snapshot.


func bind(state: Dictionary) -> void:
	var outcome := str(state.get("outcome", "ongoing"))
	visible = outcome == "win" or outcome == "loss"
	if not visible:
		return
	var outcome_key := "battle.outcome.win"
	if outcome == "loss":
		outcome_key = "battle.outcome.loss"
	$Outcome.text = tr(outcome_key)
	$Turns.text = tr("battle.result.turns") % int(state.get("turn", 0))
	$Allure.text = tr("battle.result.allure") % int(state.get("allure", 0))
	$Restart.text = tr("battle.restart")
	$ReturnMenu.text = tr("ui.menu.return_menu")
