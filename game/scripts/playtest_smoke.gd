extends SceneTree

## Packed with the Linux playtest export. Also runnable from the editor binary.


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	CrashNote.install(root)
	var packed_main: PackedScene = load("res://scenes/main.tscn")
	if packed_main == null:
		failures.append("main scene did not load")
		_finish(failures)
		return
	var main := packed_main.instantiate()
	root.add_child(main)
	if not main.is_node_ready():
		main._ready()
	await process_frame
	var version := str(main.get_node("Version").text)
	if version.find(BuildStamp.commit()) < 0:
		failures.append("main menu missing build stamp: '%s'" % version)
	if str(main.get_node("Title").text) != tr("ui.title"):
		failures.append("title '%s'" % main.get_node("Title").text)
	main.free()
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	SessionSettings.set_prototype(SessionSettings.PROTO_PA)
	var packed_fight: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed_fight == null:
		failures.append("fight scene did not load")
		_finish(failures)
		return
	var fight := packed_fight.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(1)
	await process_frame
	await process_frame
	if str(fight.snapshot().get("outcome", "")) != "ongoing":
		failures.append("fight did not start ongoing")
	if fight.snapshot().get("hand", []).is_empty():
		failures.append("started fight has no hand")
	else:
		var host: Node = fight.get_node("Root/Hand")
		var played := false
		for i in host.get_child_count():
			var button: Button = host.get_child(i)
			if not button.disabled:
				fight.play_card(i)
				played = true
				break
		if not played:
			fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) == "":
		failures.append("fight snapshot has no outcome after one action")
	fight.free()
	await process_frame
	_finish(failures)


func _finish(failures: Array[String]) -> void:
	SessionSettings.restore_defaults()
	if failures.is_empty():
		print("playtest_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
