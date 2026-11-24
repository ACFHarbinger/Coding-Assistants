extends SceneTree

## Headless smoke test: enemy_card shows intent glyph chips and keeps the text label as fallback.
## Also pins the cycle-step shapes: snapshot arrays, encounter-JSON single objects, string intents.


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	GameI18n.install_csv()
	var packed: PackedScene = load("res://scenes/ui/enemy_card.tscn")
	var card: Control = packed.instantiate()
	root.add_child(card)
	var box := card.get_node("Layout/IntentRow")
	var intent := card.get_node("Layout/Intent") as Label

	card.bind(0, {"intent": 1, "intent_amount": 5, "intent_times": 2})
	if box.get_child_count() != 1 or _chip_text(box, 0) != "5x2":
		failures.append("multi-hit chip text: '%s'" % _chip_text(box, 0))
	if str(box.get_child(0).get_meta("icon_id")) != "ui.icon.multi_hit":
		failures.append("multi-hit chip icon id")
	if intent.visible or intent.text != "%s 5 ×2" % tr("battle.intent.attack"):
		failures.append("intent text broken or still shown with icon: '%s'" % intent.text)

	# Snapshot shape: step is an array of actions.
	card.bind(
		0,
		{
			"intent_index": 1,
			"intent_cycle":
			[[], [{"intent": 2, "amount": 10, "times": 1}, {"intent": 1, "amount": 6, "times": 1}]],
		}
	)
	if box.get_child_count() != 2 or _chip_text(box, 0) != "10" or _chip_text(box, 1) != "6":
		failures.append("compound chips wrong (count %d)" % box.get_child_count())
	if intent.text != "%s 10 + %s 6" % [tr("battle.intent.block"), tr("battle.intent.attack")]:
		failures.append("compound text: '%s'" % intent.text)

	# Encounter-JSON shape: each step is a single object with a string intent.
	card.bind(
		0,
		{
			"intent_index": 1,
			"intent_cycle": [{"intent": "attack", "amount": 6}, {"intent": "block", "amount": 5}],
		}
	)
	if box.get_child_count() != 1 or _chip_text(box, 0) != "5":
		failures.append("object step chip wrong")
	if intent.text != "%s 5" % tr("battle.intent.block"):
		failures.append("object step text: '%s'" % intent.text)

	# Unknown intent: text label stays visible.
	card.bind(0, {"intent": 99, "intent_amount": 0})
	if not intent.visible:
		failures.append("text label hidden for an unknown intent")

	# Rebinding does not pile up chips.
	card.bind(0, {"intent": 1, "intent_amount": 3})
	card.bind(0, {"intent": 1, "intent_amount": 4})
	if box.get_child_count() != 1:
		failures.append("rebind left %d chips" % box.get_child_count())
	card.free()
	if failures.is_empty():
		print("enemy_card_glyphs_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)


func _chip_text(box: Node, index: int) -> String:
	if index >= box.get_child_count():
		return ""
	return str((box.get_child(index).get_node("Value") as Label).text)
