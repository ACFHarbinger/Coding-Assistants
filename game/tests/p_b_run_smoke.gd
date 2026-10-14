extends SceneTree

const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const EVENT_STANCE_FLIPPED := 13


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	SessionSettings.set_prototype(SessionSettings.PROTO_PB)
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	_assert_two_faced_card(failures)
	_assert_browser_faces(failures)
	var packed: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed == null:
		failures.append("grey-box fight scene did not load")
		_finish(failures)
		return
	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(1)
	await process_frame
	await process_frame
	if bool(fight.get_node("Root/AllureRail").visible):
		failures.append("P-B fight still shows the Allure rail")
	if not bool(fight.get_node("Root/StanceRail").visible):
		failures.append("P-B fight hid the stance rail")
	_assert_run_header(failures, fight, 1, 3)
	var flipped := _drive_to_fight_win(failures, fight, "fight 1")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.win"):
		failures.append("mid-run win label '%s'" % fight.get_node("Root/Result/Outcome").text)
	fight.next_fight()
	await process_frame
	_assert_run_header(failures, fight, 2, 3)
	flipped = _drive_to_fight_win(failures, fight, "fight 2") or flipped
	fight.next_fight()
	await process_frame
	_assert_run_header(failures, fight, 3, 3)
	flipped = _drive_to_fight_win(failures, fight, "fight 3") or flipped
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append("run did not end on a won fight")
	if not bool(fight.snapshot().get("run_finished", false)):
		failures.append("run_finished false after last win")
	if not bool(fight.snapshot().get("run_won", false)):
		failures.append("run_won false after last win")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.run_win"):
		failures.append("run victory label '%s'" % fight.get_node("Root/Result/Outcome").text)
	if not flipped:
		failures.append("no stance flip observed while driving the P-B run")
	fight.free()
	await process_frame
	_finish(failures)


func _assert_two_faced_card(failures: Array[String]) -> void:
	var card: Dictionary = CardCatalogView.load_card("weave_strike")
	if card.is_empty():
		failures.append("weave_strike did not load from the P-B catalog")
		return
	var faces: Variant = card.get("faces", {})
	if typeof(faces) != TYPE_DICTIONARY:
		failures.append("weave_strike has no faces table")
		return
	var table: Dictionary = faces
	if not table.has("composure") or not table.has("abandon"):
		failures.append("weave_strike is missing a face")
		return
	var frame: Button = CARD_SCENE.instantiate()
	root.add_child(frame)
	frame.bind(card, true, 0)
	var art: TextureRect = frame.get_node("Layout/Art")
	if art.texture == null:
		failures.append("weave_strike art texture is null")
	if frame.active_face_key() != "composure":
		failures.append("composure bind key '%s'" % frame.active_face_key())
	if not frame.other_face_visible():
		failures.append("inactive face is hidden without hover")
	if frame.face_mark_text() != tr("battle.stance.mark.composure"):
		failures.append("composure mark '%s'" % frame.face_mark_text())
	var composure_mark: String = frame.face_mark_text()
	frame.bind(card, true, 1)
	if frame.active_face_key() != "abandon":
		failures.append("abandon bind key '%s'" % frame.active_face_key())
	if frame.face_mark_text() == composure_mark:
		failures.append("flip did not change the face mark")
	if frame.face_mark_text() != tr("battle.stance.mark.abandon"):
		failures.append("abandon mark '%s'" % frame.face_mark_text())
	frame.free()


func _assert_browser_faces(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_browser.tscn")
	if packed == null:
		failures.append("card browser scene did not load")
		return
	var browser := packed.instantiate()
	root.add_child(browser)
	if not browser.is_node_ready():
		browser._ready()
	if "weave_strike" not in browser.visible_ids():
		failures.append("P-B browser missing weave_strike")
	browser.focus_card("weave_strike")
	if browser.inspector_face_composure().find(tr("ui.card_browser.face.composure")) < 0:
		failures.append("inspector missing composure face")
	if browser.inspector_face_abandon().find(tr("ui.card_browser.face.abandon")) < 0:
		failures.append("inspector missing abandon face")
	browser.free()


func _assert_run_header(failures: Array[String], fight: Node, n: int, total: int) -> void:
	var label := str(fight.get_node("Root/Header/FightIndex").text)
	var expected := tr("battle.fight_index") % [n, total]
	if label != expected:
		failures.append("HUD '%s' != '%s'" % [label, expected])


func _drive_to_fight_win(failures: Array[String], fight: Node, label: String) -> bool:
	var flipped := false
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 50:
		steps += 1
		var before_stance := int(fight.snapshot().get("stance", 0))
		if not _play_first_enabled(fight):
			fight.end_turn()
		if _saw_flip(fight.snapshot()) or int(fight.snapshot().get("stance", 0)) != before_stance:
			flipped = true
			_assert_active_face_matches_stance(failures, fight)
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append(
			(
				"%s: expected win, got '%s' after %d steps"
				% [label, str(fight.snapshot().get("outcome")), steps]
			)
		)
	return flipped


func _assert_active_face_matches_stance(failures: Array[String], fight: Node) -> void:
	var stance := int(fight.snapshot().get("stance", 0))
	var expected := "abandon" if stance != 0 else "composure"
	for card in fight.snapshot().get("hand", []):
		if typeof(card) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = card
		if not row.has("faces"):
			continue
		if str(row.get("active_face", "")) != expected:
			failures.append(
				"active_face '%s' != stance %s" % [str(row.get("active_face", "")), expected]
			)
		return


func _saw_flip(snapshot: Dictionary) -> bool:
	for event in snapshot.get("events", []):
		if typeof(event) != TYPE_DICTIONARY:
			continue
		if int(event.get("kind", 0)) == EVENT_STANCE_FLIPPED:
			return true
	return false


func _play_first_enabled(fight: Node) -> bool:
	var host: Node = fight.get_node("Root/Hand")
	var cards: Array = fight.snapshot().get("hand", [])
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if button.disabled:
			continue
		if i < cards.size() and typeof(cards[i]) == TYPE_DICTIONARY:
			if (cards[i] as Dictionary).has("faces"):
				fight.play_card(i)
				return true
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if not button.disabled:
			fight.play_card(i)
			return true
	return false


func _finish(failures: Array[String]) -> void:
	SessionSettings.restore_defaults()
	if failures.is_empty():
		print("p_b_run_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
