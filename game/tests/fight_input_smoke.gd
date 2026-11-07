extends SceneTree

const Settings := preload("res://scripts/ui/session_settings.gd")

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_backup_settings()
	Settings.set_confirm_end_turn(true)
	_assert_bindings(failures)
	_assert_theme_ring(failures)
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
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
	_assert_focus_chain(failures, fight)
	await _assert_actions(failures, fight)
	fight.free()
	_finish(failures)


func _assert_bindings(failures: Array[String]) -> void:
	var keys: Array[Array] = [
		["rp_card_1", KEY_1, JOY_BUTTON_DPAD_UP],
		["rp_card_2", KEY_2, JOY_BUTTON_DPAD_RIGHT],
		["rp_card_3", KEY_3, JOY_BUTTON_DPAD_DOWN],
		["rp_card_4", KEY_4, JOY_BUTTON_DPAD_LEFT],
		["rp_card_5", KEY_5, JOY_BUTTON_LEFT_SHOULDER],
		["rp_target_cycle", KEY_TAB, JOY_BUTTON_RIGHT_SHOULDER],
		["rp_play", KEY_ENTER, JOY_BUTTON_A],
		["rp_end_turn", KEY_E, JOY_BUTTON_Y],
		["rp_open_piles", KEY_P, JOY_BUTTON_BACK],
		["rp_back", KEY_BACKSPACE, JOY_BUTTON_B],
	]
	for row in keys:
		var action_name := str(row[0])
		if not InputMap.has_action(action_name):
			failures.append("missing input action %s" % action_name)
			continue
		if not InputMap.event_is_action(_key_event(row[1]), action_name):
			failures.append("key is not bound to %s" % action_name)
		if not InputMap.event_is_action(_joy_event(row[2]), action_name):
			failures.append("gamepad button is not bound to %s" % action_name)
	var space := _key_event(KEY_SPACE)
	if not InputMap.event_is_action(space, "rp_play"):
		failures.append("space is not bound to rp_play")
	var escape := _key_event(KEY_ESCAPE)
	if not InputMap.event_is_action(escape, "rp_back"):
		failures.append("escape is not bound to rp_back")


func _assert_theme_ring(failures: Array[String]) -> void:
	var theme := load("res://themes/rogue_play.tres") as Theme
	if theme == null:
		failures.append("theme did not load")
		return
	for type_name in ["Button", "CheckButton", "OptionButton", "HSlider"]:
		var box := theme.get_stylebox("focus", type_name) as StyleBoxFlat
		if box == null or box.draw_center or box.border_width_left < 3:
			failures.append("%s focus ring is missing" % type_name)


func _assert_focus_chain(failures: Array[String], fight: Node) -> void:
	var settings_btn := fight.get_node("Root/Header/Settings") as Control
	var enemy := fight.get_node("Root/Enemies").get_child(0) as Control
	if enemy == null or settings_btn.get_node_or_null(settings_btn.focus_neighbor_right) != enemy:
		failures.append("fight focus does not move from settings to the first enemy")
	var hand: Node = fight.get_node("Root/Hand")
	if hand.get_child_count() < 1:
		failures.append("fight started with an empty hand")
		return
	var card := hand.get_child(0) as Button
	var ring := card.get_theme_stylebox("focus") as StyleBoxFlat
	if ring == null or ring.draw_center or ring.border_width_left < 3:
		failures.append("card focus ring is missing")
	enemy.grab_focus()
	if not enemy.has_focus():
		failures.append("enemy card did not take focus")
		return
	var panel := enemy.get_theme_stylebox("panel") as StyleBoxFlat
	if panel == null or panel.border_width_left < 3:
		failures.append("enemy focus ring is missing")


func _assert_actions(failures: Array[String], fight: Node) -> void:
	var turn := int(fight.snapshot().get("turn", -1))
	_parse(_key_event(KEY_E))
	await process_frame
	if fight.get_node_or_null("EndTurnConfirm") == null:
		failures.append("end-turn action did not ask to confirm")
		return
	if int(fight.snapshot().get("turn", -1)) != turn:
		failures.append("end-turn confirm stepped the turn")
	_parse(_key_event(KEY_BACKSPACE))
	await process_frame
	await process_frame
	if fight.get_node_or_null("EndTurnConfirm") != null:
		failures.append("back left the end-turn confirm open")
	if int(fight.snapshot().get("turn", -1)) != turn:
		failures.append("back stepped the turn")
	if not await _play_with_keys(failures, fight):
		return
	_parse(_key_event(KEY_P))
	await process_frame
	if fight.get_node_or_null("PileViewer") == null:
		failures.append("open-piles action did not open the viewer")
		return
	var close := fight.get_node("PileViewer").find_child("Close", true, false) as Control
	if close == null or not close.has_focus():
		failures.append("pile close button is not focused")
	_parse(_joy_event(JOY_BUTTON_B))
	await process_frame
	await process_frame
	if fight.get_node_or_null("PileViewer") != null:
		failures.append("gamepad back left the pile viewer open")
	_parse(_key_event(KEY_ESCAPE))
	await process_frame
	var browser := fight.get_node_or_null("CardBrowserOverlay")
	if browser == null:
		failures.append("back did not open the card browser")
		return
	_assert_browser_focus(failures, browser)
	_parse(_action_event("rp_back"))
	await process_frame
	await process_frame
	fight.get_node("Root/Header/Settings").emit_signal("pressed")
	await process_frame
	var settings := fight.get_node_or_null("SettingsOverlay")
	if settings == null:
		failures.append("settings button did not open settings")
		return
	_assert_settings_focus(failures, settings)


func _play_with_keys(failures: Array[String], fight: Node) -> bool:
	var hand: Array = fight.snapshot().get("hand", [])
	for i in mini(5, hand.size()):
		var before: Dictionary = fight.snapshot()
		_parse(_key_event(KEY_1 + i))
		await process_frame
		var host: Node = fight.get_node("Root/Hand")
		if i >= host.get_child_count():
			failures.append("hand shrank before card %d could be selected" % (i + 1))
			return false
		var card := host.get_child(i) as Button
		if card == null or not card.is_armed():
			failures.append("card %d did not arm" % (i + 1))
			return false
		_parse(_joy_event(JOY_BUTTON_RIGHT_SHOULDER))
		await process_frame
		if int(fight._hovered_enemy) < 0:
			failures.append("target cycle did not choose an enemy")
			return false
		_parse(_action_event("rp_play"))
		await process_frame
		await process_frame
		var after: Dictionary = fight.snapshot()
		var energy_changed := int(after.get("energy", -1)) != int(before.get("energy", -1))
		var hand_changed := str(after.get("hand", [])) != str(before.get("hand", []))
		if energy_changed or hand_changed:
			return true
		hand = after.get("hand", [])
	failures.append("play action did not change the fight")
	return false


func _assert_browser_focus(failures: Array[String], browser: Node) -> void:
	var back := browser.get_node("Root/Header/Back") as Control
	var all := browser.get_node("Root/Filters/All") as Control
	if back.get_node_or_null(back.focus_neighbor_right) != all:
		failures.append("browser focus does not move from back to the first filter")
	var grid: Node = browser.get_node("Root/Body/Scroll/Grid")
	if grid.get_child_count() < 1:
		failures.append("browser grid is empty")
		return
	var card := grid.get_child(0) as Button
	var ring := card.get_theme_stylebox("focus") as StyleBoxFlat
	if ring == null or ring.draw_center or ring.border_width_left < 3:
		failures.append("browser card focus ring is missing")


func _assert_settings_focus(failures: Array[String], settings: Node) -> void:
	var back := settings.get_node("Root/Header/Back") as Control
	var display := settings.get_node("Root/Tabs/DisplayTab") as Control
	if back.get_node_or_null(back.focus_neighbor_right) != display:
		failures.append("settings focus does not move from back to the display tab")
	settings._show_page("Audio")
	var slider := settings.get_node("Root/Pages/Audio/MasterSlider") as Control
	var ring := slider.get_theme_stylebox("focus") as StyleBoxFlat
	if ring == null or ring.draw_center or ring.border_width_left < 3:
		failures.append("slider focus ring is missing")
	var previous := slider.get_node_or_null(slider.focus_neighbor_left)
	if previous == null:
		failures.append("audio slider has no focus neighbor")


func _parse(event: InputEvent) -> void:
	Input.parse_input_event(event)


func _key_event(code: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = true
	return event


func _joy_event(button: JoyButton) -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.button_index = button
	event.pressed = true
	return event


func _action_event(action_name: String) -> InputEventAction:
	var event := InputEventAction.new()
	event.action = action_name
	event.pressed = true
	return event


func _backup_settings() -> void:
	_settings_existed = FileAccess.file_exists(Settings.SETTINGS_PATH)
	if _settings_existed:
		_settings_backup = FileAccess.get_file_as_bytes(Settings.SETTINGS_PATH)


func _restore_settings() -> void:
	if _settings_existed:
		var out := FileAccess.open(Settings.SETTINGS_PATH, FileAccess.WRITE)
		if out == null:
			return
		out.store_buffer(_settings_backup)
		out.close()
		return
	if FileAccess.file_exists(Settings.SETTINGS_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))


func _finish(failures: Array[String]) -> void:
	_restore_settings()
	Settings.load_persisted()
	if failures.is_empty():
		print("fight_input_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
