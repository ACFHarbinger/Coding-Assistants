extends SceneTree


func _init() -> void:
	var failures: Array[String] = []
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	var rules: Object = ClassDB.instantiate("RulesCore")
	var version := str(rules.call("version"))
	if version.is_empty():
		failures.append("RulesCore.version() is empty")
	var state := {"turn": 0, "combat_rng": 1, "reward_rng": 2}
	var nxt: Dictionary = rules.call("step", state, {"kind": "end_turn"})
	if int(nxt.get("turn", -1)) != 1:
		failures.append("step end_turn did not advance the turn")
	rules.free()
	var packed: PackedScene = load("res://scenes/main.tscn")
	if packed == null:
		failures.append("main scene did not load")
		_finish(failures)
		return
	var main := packed.instantiate()
	root.add_child(main)
	if not main.is_node_ready():
		main._ready()
	var title := str(main.get_node("Title").text)
	if title != "Rogue Play":
		failures.append("ui.title translated to '%s'" % title)
	main.free()
	_finish(failures)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("rules_core_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
