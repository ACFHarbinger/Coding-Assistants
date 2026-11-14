extends SceneTree

const Settings := preload("res://scripts/ui/session_settings.gd")
const TelemetryLog := preload("res://scripts/telemetry/telemetry_log.gd")
const CrashNote := preload("res://scripts/crash_note.gd")

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	if _load_only():
		_check_load_only()
		return
	if OS.get_environment("RP_TELEMETRY_DEPTH") == "1":
		push_error("nested telemetry smoke did not enter load-only")
		quit(1)
		return
	var failures: Array[String] = []
	_backup_settings()
	TelemetryLog.smoke_on = false
	Settings.set_telemetry_enabled(false)
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	var before := _jsonl_names()
	var fight := _start_fight(failures)
	if fight == null:
		_finish(failures)
		return
	if not TelemetryLog.global_path().is_empty() or _jsonl_names() != before:
		failures.append("toggle off wrote a telemetry file")
	Settings.set_telemetry_enabled(true)
	Settings.telemetry_enabled = false
	var again := Settings.new()
	again.load_persisted()
	if not again.telemetry_enabled:
		failures.append("choice was off after a new SessionSettings load")
	_assert_new_process(failures)
	fight.start_fight(2)
	var log_path := TelemetryLog.global_path()
	if log_path.is_empty() or not FileAccess.file_exists(log_path):
		failures.append("toggle on did not write a telemetry file")
	else:
		_assert_checker(failures, log_path)
	_assert_about(failures, log_path)
	var recorded := FileAccess.get_file_as_bytes(log_path)
	Settings.set_telemetry_enabled(false)
	TelemetryLog.begin_fight(fight.snapshot())
	if FileAccess.get_file_as_bytes(log_path) != recorded:
		failures.append("mid-run opt-out kept writing telemetry")
	Settings.set_telemetry_enabled(true)
	TelemetryLog.begin_fight(fight.snapshot())
	if FileAccess.get_file_as_bytes(log_path) != recorded:
		failures.append("opt-in resumed a partial telemetry run")
	fight.start_fight(3)
	var restarted := TelemetryLog.global_path()
	if restarted.is_empty() or restarted == log_path:
		failures.append("new opted-in run did not open a fresh telemetry file")
	else:
		_assert_checker(failures, restarted)
	fight.free()
	_finish(failures)


func _load_only() -> bool:
	if OS.get_environment("RP_TELEMETRY_LOAD_ONLY") == "1":
		return true
	return OS.get_cmdline_user_args().has("load-only")


func _check_load_only() -> void:
	Settings.load_persisted()
	if Settings.is_telemetry_enabled():
		print("telemetry_opt_in_load: ON")
		quit(0)
		return
	push_error("telemetry choice was off in the new process")
	quit(1)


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


func _start_fight(failures: Array[String]) -> Node:
	var packed: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed == null:
		failures.append("grey-box fight scene did not load")
		return null
	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	return fight


func _assert_new_process(failures: Array[String]) -> void:
	OS.set_environment("RP_TELEMETRY_DEPTH", "1")
	OS.set_environment("RP_TELEMETRY_LOAD_ONLY", "1")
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
				"res://tests/telemetry_opt_in_smoke.gd",
				"--",
				"load-only",
			],
			output,
			true,
		)
	)
	OS.set_environment("RP_TELEMETRY_LOAD_ONLY", "")
	OS.set_environment("RP_TELEMETRY_DEPTH", "")
	if code != 0:
		failures.append("new process load exit %d" % code)
		for line in output:
			failures.append(str(line))


func _assert_checker(failures: Array[String], log_path: String) -> void:
	var script := ProjectSettings.globalize_path("res://tools/telemetry/check_telemetry.py")
	var output: Array = []
	var code := OS.execute("python3", [script, log_path], output, true)
	if code != 0:
		failures.append("check_telemetry.py exit %d" % code)
		for line in output:
			failures.append(str(line))


func _assert_about(failures: Array[String], log_path: String) -> void:
	GameI18n.install_csv()
	var packed: PackedScene = load("res://scenes/ui/settings.tscn")
	if packed == null:
		failures.append("settings scene did not load")
		return
	var settings := packed.instantiate()
	root.add_child(settings)
	if not settings.is_node_ready():
		settings._ready()
	var toggle := settings.get_node("Root/Pages/Gameplay/TelemetryToggle") as CheckButton
	if toggle == null or toggle.text != tr("ui.settings.telemetry.toggle"):
		failures.append("telemetry toggle label missing")
	elif not toggle.button_pressed:
		failures.append("telemetry toggle was off after opt-in")
	var notice := settings.get_node("Root/Pages/Gameplay/TelemetryNotice") as Label
	if notice == null or notice.text != tr("ui.settings.telemetry.notice"):
		failures.append("telemetry notice missing")
	var adults := settings.get_node("Root/Pages/About/TierAdults") as Label
	if adults == null or adults.text != tr("ui.settings.tier.adults"):
		failures.append("adults notice missing")
	var tier_body := settings.get_node("Root/Pages/About/TierBody") as Label
	if tier_body.text != tr("ui.settings.tier.base"):
		failures.append("tier body changed")
	var explicit := settings.get_node("Root/Pages/About/TierExplicit") as Label
	if explicit == null or explicit.text != tr("ui.settings.tier.explicit"):
		failures.append("tier explicit missing")
	var engine_log := settings.get_node("Root/Pages/About/EngineLogPath") as Label
	var expected_log: String = tr("ui.settings.log.path") % CrashNote.engine_log_path()
	if engine_log == null or engine_log.text != expected_log or engine_log.text.is_empty():
		failures.append("engine log path missing")
	var telemetry := settings.get_node("Root/Pages/About/TelemetryFile") as Label
	var expected_telemetry: String = (
		tr("ui.settings.telemetry.latest") % TelemetryLog.display_path()
	)
	if telemetry == null or telemetry.text != expected_telemetry:
		failures.append("telemetry path missing")
	elif log_path not in telemetry.text and TelemetryLog.folder_path() not in telemetry.text:
		failures.append("telemetry path is neither the file nor the folder")
	settings.free()


func _jsonl_names() -> PackedStringArray:
	var names := PackedStringArray()
	var folder := ProjectSettings.globalize_path("user://telemetry")
	var dir := DirAccess.open(folder)
	if dir == null:
		return names
	for file_name in dir.get_files():
		if file_name.get_extension() == "jsonl":
			names.append(file_name)
	names.sort()
	return names


func _finish(failures: Array[String]) -> void:
	_restore_settings()
	if failures.is_empty():
		print("telemetry_opt_in_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
