extends SceneTree

## Packed with the Linux playtest export. Also runnable from the editor binary.
## Export templates drop --script, so the main scene calls run() for this path.

static var _running := false


static func should_delegate() -> bool:
	if _running:
		return false
	if OS.get_cmdline_user_args().has("--packaged-smoke"):
		return true
	var args := OS.get_cmdline_args()
	for flag in ["--script", "-s"]:
		var idx := args.find(flag)
		if idx >= 0 and idx + 1 < args.size() and str(args[idx + 1]).ends_with("playtest_smoke.gd"):
			return true
	return false


static func run(tree: SceneTree) -> void:
	_running = true
	await _run(tree)


func _init() -> void:
	run.call_deferred(self)


static func _run(tree: SceneTree) -> void:
	var failures: Array[String] = []
	tree.root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	CrashNote.install(tree.root)
	var packed_main: PackedScene = load("res://scenes/main.tscn")
	if packed_main == null:
		failures.append("main scene did not load")
		_finish(tree, failures)
		return
	var main := packed_main.instantiate()
	tree.root.add_child(main)
	if not main.is_node_ready():
		main._ready()
	await tree.process_frame
	var version := str(main.get_node("Version").text)
	if version.find(BuildStamp.commit()) < 0:
		failures.append("main menu missing build stamp: '%s'" % version)
	if str(main.get_node("Title").text) != TranslationServer.translate("ui.title"):
		failures.append("title '%s'" % main.get_node("Title").text)
	if OS.get_cmdline_user_args().has("--packaged-smoke"):
		# Exercise the menu event loop before entering the fight smoke.
		await tree.create_timer(10.0, true, false, true).timeout
		if DirAccess.dir_exists_absolute("res://art/concepts"):
			failures.append("concept art directory present in the package")
		var imported := DirAccess.open("res://.godot/imported")
		if imported == null:
			failures.append("package has no imported resource cache")
		else:
			for filename in imported.get_files():
				print("PACK_IMPORT ", filename)
	main.free()
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(tree, failures)
		return
	SessionSettings.set_prototype(SessionSettings.PROTO_PA)
	var packed_fight: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed_fight == null:
		failures.append("fight scene did not load")
		_finish(tree, failures)
		return
	var fight := packed_fight.instantiate()
	tree.root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(1)
	await tree.process_frame
	await tree.process_frame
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
	await tree.process_frame
	_finish(tree, failures)


static func _finish(tree: SceneTree, failures: Array[String]) -> void:
	SessionSettings.restore_defaults()
	if failures.is_empty():
		print("playtest_smoke: PASS")
		tree.quit(0)
		return
	for failure in failures:
		push_error(failure)
	tree.quit(1)
