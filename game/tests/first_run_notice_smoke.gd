extends SceneTree

const Settings := preload("res://scripts/ui/session_settings.gd")

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	if _load_only():
		_check_load_only()
		return
	if OS.get_environment("RP_FIRST_RUN_DEPTH") == "1":
		push_error("nested first-run smoke did not enter load-only")
		quit(1)
		return
	var failures: Array[String] = []
	_backup_settings()
	_remove_settings()
	Settings.load_persisted()
	GameI18n.install_csv()
	_assert_not_stored(failures, "absence")
	var menu := _show_menu(failures)
	if menu == null:
		_finish(failures)
		return
	var notice := menu.get_node_or_null("FirstRunNotice")
	if notice == null or not notice.visible:
		failures.append("notice was not up without a confirmation")
		_finish(failures)
		return
	if not _fights_unusable(menu):
		failures.append("fight buttons were usable without a confirmation")
	if not _menu_unusable(menu):
		failures.append("menu was usable without a confirmation")
	_assert_copy(failures, notice)
	_assert_locked_actions(failures, notice)
	notice.open_settings()
	notice.continue_to_menu()
	if menu.get_node_or_null("FirstRunNotice") == null:
		failures.append("a close reached the menu without confirming")
	elif not _fights_unusable(menu):
		failures.append("fight buttons became usable without confirming")
	if not notice.decline_age():
		failures.append("decline treated the player as confirmed")
	_assert_not_stored(failures, "decline")
	if not _fights_unusable(menu) or menu.get_node_or_null("FirstRunNotice") == null:
		failures.append("decline dismissed the notice")
	Settings.set_telemetry_enabled(true)
	_assert_not_stored(failures, "telemetry-before-confirm")
	if not _telemetry_is_on():
		failures.append("telemetry writer did not store enabled")
	var confirm := notice.get_node_or_null("Root/Actions/Confirm") as Button
	if confirm == null:
		failures.append("confirm control missing")
		_finish(failures)
		return
	confirm.pressed.emit()
	if _confirmation_state() != "true":
		failures.append("confirm did not store the bool")
	if not _telemetry_is_on():
		failures.append("confirm wiped telemetry enabled")
	var settings_button := notice.get_node_or_null("Root/Actions/Settings") as Button
	if settings_button == null or settings_button.disabled:
		failures.append("settings control did not open after confirm")
	elif not settings_button.pressed.is_connected(notice.open_settings):
		failures.append("settings control is not wired")
	if not _fights_unusable(menu):
		failures.append("fight buttons became usable before continue")
	_assert_reload_round_trip(failures)
	notice.continue_to_menu()
	if notice.visible or not notice.is_queued_for_deletion():
		failures.append("continue did not dismiss the notice")
	if not _fights_open(menu):
		failures.append("continue left the fight buttons unusable")
	_assert_new_process(failures)
	menu.free()
	_finish(failures)


func _load_only() -> bool:
	if OS.get_environment("RP_FIRST_RUN_LOAD_ONLY") == "1":
		return true
	return OS.get_cmdline_user_args().has("load-only")


func _check_load_only() -> void:
	Settings.load_persisted()
	if not Settings.is_age_confirmed():
		push_error("confirmation was missing in the new process")
		quit(1)
		return
	var packed := _main_scene()
	if packed == null:
		push_error("main scene did not load")
		quit(1)
		return
	var menu := packed.instantiate()
	root.add_child(menu)
	if not menu.is_node_ready():
		menu._ready()
	if menu.get_node_or_null("FirstRunNotice") != null:
		push_error("notice showed after confirmation")
		quit(1)
		return
	if not _fights_open(menu):
		push_error("fight buttons stayed unusable after confirmation")
		quit(1)
		return
	print("first_run_notice_load: HIDDEN")
	quit(0)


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


func _remove_settings() -> void:
	if not FileAccess.file_exists(Settings.SETTINGS_PATH):
		return
	DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))


func _main_scene() -> PackedScene:
	return load("res://scenes/main.tscn")


func _show_menu(failures: Array[String]) -> Node:
	var packed := _main_scene()
	if packed == null:
		failures.append("main scene did not load")
		return null
	var menu := packed.instantiate()
	root.add_child(menu)
	if not menu.is_node_ready():
		menu._ready()
	return menu


func _fights_unusable(menu: Node) -> bool:
	for node_name in ["OpenFight", "OpenPa", "OpenPb"]:
		var button := _fight_button(menu, node_name)
		if button == null or not button.disabled:
			return false
	return true


func _fights_open(menu: Node) -> bool:
	for node_name in ["OpenFight", "OpenPa", "OpenPb"]:
		var button := _fight_button(menu, node_name)
		if button == null or button.disabled:
			return false
	return true


func _fight_button(menu: Node, node_name: String) -> Button:
	return menu.get_node_or_null("Menu".path_join(node_name)) as Button


func _menu_unusable(menu: Node) -> bool:
	var menu_box := menu.get_node_or_null("Menu")
	if menu_box == null:
		return false
	var saw_button := false
	for child in menu_box.get_children():
		if child is BaseButton:
			saw_button = true
			if not (child as BaseButton).disabled:
				return false
	return saw_button


func _assert_copy(failures: Array[String], notice: Node) -> void:
	_assert_label(failures, notice, "Root/Title", "ui.first_run.title")
	_assert_label(failures, notice, "Root/Age", "ui.first_run.age")
	_assert_label(failures, notice, "Root/Tier", "ui.first_run.tier")
	_assert_label(failures, notice, "Root/Telemetry", "ui.first_run.telemetry")
	_assert_button(failures, notice, "Root/Actions/Confirm", "ui.first_run.confirm")
	_assert_button(failures, notice, "Root/Actions/Decline", "ui.first_run.decline")
	_assert_button(failures, notice, "Root/Actions/Settings", "ui.first_run.settings")
	_assert_button(failures, notice, "Root/Actions/Continue", "ui.first_run.continue")


func _assert_label(failures: Array[String], notice: Node, path: String, key: String) -> void:
	var label := notice.get_node_or_null(path) as Label
	if label == null or label.text == key or label.text != tr(key):
		failures.append("copy mismatch for %s" % key)


func _assert_button(failures: Array[String], notice: Node, path: String, key: String) -> void:
	var button := notice.get_node_or_null(path) as Button
	if button == null or button.text == key or button.text != tr(key):
		failures.append("copy mismatch for %s" % key)


func _assert_locked_actions(failures: Array[String], notice: Node) -> void:
	var settings_button := notice.get_node_or_null("Root/Actions/Settings") as Button
	var continue_button := notice.get_node_or_null("Root/Actions/Continue") as Button
	if settings_button == null or not settings_button.disabled:
		failures.append("settings control was usable before confirm")
	if continue_button == null or not continue_button.disabled:
		failures.append("continue was usable before confirm")


func _assert_not_stored(failures: Array[String], step: String) -> void:
	if Settings.is_age_confirmed():
		failures.append("%s left the confirmation set" % step)
	if _confirmation_state() != "absent":
		failures.append("%s stored a confirmation (%s)" % [step, _confirmation_state()])


func _assert_reload_round_trip(failures: Array[String]) -> void:
	Settings.telemetry_enabled = false
	Settings.age_confirmed = false
	Settings.load_persisted()
	if not Settings.is_telemetry_enabled() or not Settings.is_age_confirmed():
		failures.append("load_persisted did not round-trip telemetry and confirmation")
	Settings.set_telemetry_enabled(true)
	Settings.telemetry_enabled = false
	Settings.age_confirmed = false
	Settings.load_persisted()
	if not Settings.telemetry_enabled or not Settings.is_age_confirmed():
		failures.append("telemetry writer did not keep the confirmation")
	if not _telemetry_is_on() or _confirmation_state() != "true":
		failures.append("settings file lost telemetry enabled or the confirmation")


func _confirmation_state() -> String:
	if not FileAccess.file_exists(Settings.SETTINGS_PATH):
		return "absent"
	var cfg := ConfigFile.new()
	if cfg.load(Settings.SETTINGS_PATH) != OK:
		return "unreadable"
	if not cfg.has_section_key(Settings.AGE_SECTION, Settings.AGE_KEY):
		return "absent"
	var value: Variant = cfg.get_value(Settings.AGE_SECTION, Settings.AGE_KEY)
	if typeof(value) != TYPE_BOOL:
		return "other"
	if value:
		return "true"
	return "false"


func _telemetry_is_on() -> bool:
	if not FileAccess.file_exists(Settings.SETTINGS_PATH):
		return false
	var cfg := ConfigFile.new()
	if cfg.load(Settings.SETTINGS_PATH) != OK:
		return false
	var value: Variant = cfg.get_value("telemetry", "enabled", false)
	return typeof(value) == TYPE_BOOL and value


func _assert_new_process(failures: Array[String]) -> void:
	OS.set_environment("RP_FIRST_RUN_DEPTH", "1")
	OS.set_environment("RP_FIRST_RUN_LOAD_ONLY", "1")
	var output: Array = []
	var code := (
		OS
		. execute(
			OS.get_executable_path(),
			[
				"--headless",
				"--path",
				ProjectSettings.globalize_path("res://"),
				"--script",
				"res://tests/first_run_notice_smoke.gd",
				"--",
				"load-only",
			],
			output,
			true,
		)
	)
	OS.set_environment("RP_FIRST_RUN_LOAD_ONLY", "")
	OS.set_environment("RP_FIRST_RUN_DEPTH", "")
	if code != 0:
		failures.append("new process load exit %d" % code)
		for line in output:
			failures.append(str(line))


func _finish(failures: Array[String]) -> void:
	_restore_settings()
	if failures.is_empty():
		print("first_run_notice_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
