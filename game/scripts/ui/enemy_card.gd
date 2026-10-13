extends PanelContainer

## Enemy combat card. Intent labels map snapshot enums; no rules.


func bind(index: int, row: Dictionary) -> void:
	$Layout/Title.text = "%s %d" % [tr("battle.enemy"), index]
	$Layout/Hp.text = "%s %d" % [tr("battle.hp"), int(row.get("hp", 0))]
	$Layout/Block.text = "%s %d" % [tr("battle.block"), int(row.get("block", 0))]
	var actions: Array = [
		{
			"intent": row.get("intent", 0),
			"amount": row.get("intent_amount", 0),
			"times": row.get("intent_times", 1),
		}
	]
	var cycle: Array = row.get("intent_cycle", [])
	var step_index := int(row.get("intent_index", 0))
	if step_index >= 0 and step_index < cycle.size():
		actions = cycle[step_index]
	var labels := PackedStringArray()
	for action: Dictionary in actions:
		labels.append(_intent_label(action))
	$Layout/Intent.text = " + ".join(labels)


func _intent_label(action: Dictionary) -> String:
	var intent := int(action.get("intent", 0))
	var intent_key := "battle.intent.none"
	if intent == 1:
		intent_key = "battle.intent.attack"
	elif intent == 2:
		intent_key = "battle.intent.block"
	elif intent == 3:
		intent_key = "battle.intent.weak"
	elif intent == 4:
		intent_key = "battle.intent.charge"
	var label := "%s %d" % [tr(intent_key), int(action.get("amount", 0))]
	if int(action.get("times", 1)) > 1:
		label += " ×%d" % int(action["times"])
	return label
