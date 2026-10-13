extends PanelContainer

## Enemy combat card. Intent labels map snapshot enums; no rules.


func bind(index: int, row: Dictionary) -> void:
	$Layout/Title.text = "%s %d" % [tr("battle.enemy"), index]
	$Layout/Hp.text = "%s %d" % [tr("battle.hp"), int(row.get("hp", 0))]
	$Layout/Block.text = "%s %d" % [tr("battle.block"), int(row.get("block", 0))]
	var intent := int(row.get("intent", 0))
	var intent_key := "battle.intent.none"
	if intent == 1:
		intent_key = "battle.intent.attack"
	elif intent == 2:
		intent_key = "battle.intent.block"
	elif intent == 3:
		intent_key = "battle.intent.weak"
	elif intent == 4:
		intent_key = "battle.intent.charge"
	$Layout/Intent.text = "%s %d" % [tr(intent_key), int(row.get("intent_amount", 0))]
