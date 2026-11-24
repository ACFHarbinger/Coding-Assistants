extends SceneTree

## Headless smoke test for Issue #185:
## - Loads all 11 wings and 11 residents from game/data/hub/annex_wings.json
## - Renders wings, level/locked states, translated residents and services on AnnexCamp
## - Verifies fresh, mid, maxed, and custom partial meta_unlocks profiles
## - Verifies T0-only cards, widget theme hydration, and the first-run age gate

const AnnexWingsHelper := preload("res://scripts/ui/annex_wings.gd")
const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const Settings := preload("res://scripts/ui/session_settings.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const PRESET_DIR := "res://data/profiles/presets/"

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_backup_settings()
	_assert_wings_data_loader(failures)
	Settings.set_age_confirmed(true)
	_assert_preset_fresh(failures)
	_assert_preset_mid(failures)
	_assert_preset_maxed(failures)
	_assert_partial_unlocks(failures)
	_assert_first_run_gate(failures)
	_restore_settings()
	_finish(failures)


func _assert_wings_data_loader(failures: Array[String]) -> void:
	if not AnnexWingsHelper.parse_wings_data("not json").is_empty():
		failures.append("invalid wings JSON should return empty dict")
	if not AnnexWingsHelper.parse_wings_data('{"schema":"other@1","schema_version":1}').is_empty():
		failures.append("wrong wings schema should return empty dict")
	var data := AnnexWingsHelper.load_wings_data()
	if data.is_empty():
		failures.append("annex_wings.json did not load")
		return
	var wings: Array = data.get("wings", [])
	var residents: Dictionary = data.get("residents", {})
	if wings.size() != 11:
		failures.append("expected 11 wings in annex_wings.json, got %d" % wings.size())
	if residents.size() != 11:
		failures.append("expected 11 residents in annex_wings.json, got %d" % residents.size())


func _assert_preset_fresh(failures: Array[String]) -> void:
	var profile := ProfileStore.load_profile_strict(PRESET_DIR + "fresh.json")
	var screen := _open_annex(profile)
	_assert_theme_and_t0(failures, screen, "fresh")
	var state: Dictionary = screen.wings_state()
	if state.size() != 11:
		failures.append("fresh expected 11 wing cards, got %d" % state.size())
	for wid in state.keys():
		var row := state[wid] as Dictionary
		if bool(row["unlocked"]) or int(row["level"]) != 0:
			failures.append("fresh wing %s should be locked at level 0" % wid)
	var cmd_card := screen.get_node_or_null("Root/WingsScroll/Wings/Wing_command")
	if cmd_card == null:
		failures.append("fresh missing Wing_command card")
	else:
		if cmd_card.get_node("Body/Header/Name").text != "Command Table":
			failures.append(
				"fresh Command Table name wrong: %s"
				% cmd_card.get_node("Body/Header/Name").text
			)
		if cmd_card.get_node("Body/Header/Status").text != "Locked":
			failures.append(
				"fresh Command Table status wrong: %s"
				% cmd_card.get_node("Body/Header/Status").text
			)
		if cmd_card.get_node("Body/Residents").text != "Residents: Charlotte":
			failures.append(
				"fresh Command Table residents wrong: %s" % cmd_card.get_node("Body/Residents").text
			)
		if not str(cmd_card.get_node("Body/Services").text).contains("Run Launch"):
			failures.append(
				"fresh Command Table services missing Run Launch: %s"
				% cmd_card.get_node("Body/Services").text
			)
	_assert_no_untranslated_text(failures, screen, "fresh")
	screen.free()


func _assert_preset_mid(failures: Array[String]) -> void:
	var profile := ProfileStore.load_profile_strict(PRESET_DIR + "mid.json")
	var screen := _open_annex(profile)
	var state: Dictionary = screen.wings_state()
	for unlocked_id in ["parlour", "archive"]:
		var row := state.get(unlocked_id, {}) as Dictionary
		if not bool(row.get("unlocked", false)) or int(row.get("level", 0)) != 3:
			failures.append("mid wing %s should be unlocked at level 3" % unlocked_id)
	for locked_id in ["command", "fixer", "infirmary", "apothecary", "workshop", "sparring"]:
		var row := state.get(locked_id, {}) as Dictionary
		if bool(row.get("unlocked", true)):
			failures.append("mid wing %s should be locked" % locked_id)
	var arc_card := screen.get_node("Root/WingsScroll/Wings/Wing_archive")
	if arc_card.get_node("Body/Header/Status").text != "Level 3 / 3":
		failures.append("mid archive status wrong: %s" % arc_card.get_node("Body/Header/Status").text)
	if arc_card.get_node("Body/Residents").text != "Residents: Seraphine":
		failures.append(
			"mid archive residents wrong: %s" % arc_card.get_node("Body/Residents").text
		)
	var parlour_card := screen.get_node("Root/WingsScroll/Wings/Wing_parlour")
	if parlour_card.get_node("Body/Residents").text != "Residents: None":
		failures.append(
			"mid parlour residents wrong: %s" % parlour_card.get_node("Body/Residents").text
		)
	_assert_no_untranslated_text(failures, screen, "mid")
	screen.free()


func _assert_preset_maxed(failures: Array[String]) -> void:
	var profile := ProfileStore.load_profile_strict(PRESET_DIR + "maxed.json")
	var screen := _open_annex(profile)
	var state: Dictionary = screen.wings_state()
	var unlocked_count := 0
	for wid in state.keys():
		if bool((state[wid] as Dictionary).get("unlocked", false)):
			unlocked_count += 1
	if unlocked_count != 8:
		failures.append("maxed expected 8 unlocked wings, got %d" % unlocked_count)
	for roster_id in ["wing_barracks", "wing_salon", "wing_sanctum"]:
		if bool((state.get(roster_id, {}) as Dictionary).get("unlocked", true)):
			failures.append("maxed roster wing %s should still be locked" % roster_id)
	var sparring_card := screen.get_node("Root/WingsScroll/Wings/Wing_sparring")
	var sparring_res: String = sparring_card.get_node("Body/Residents").text
	if sparring_res != "Residents: Louise Chevallier, Maelis, Kestra, Lady Victoria":
		failures.append("maxed sparring residents wrong: %s" % sparring_res)
	var fixer_card := screen.get_node("Root/WingsScroll/Wings/Wing_fixer")
	if fixer_card.get_node("Body/Residents").text != "Residents: Scarlett, Cord-Bound Bailiff":
		failures.append(
			"maxed fixer residents wrong: %s" % fixer_card.get_node("Body/Residents").text
		)
	_assert_no_untranslated_text(failures, screen, "maxed")
	screen.free()


func _assert_partial_unlocks(failures: Array[String]) -> void:
	var profile := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 1},
		"meta_unlocks": ["room:command:l1", "room:sparring:l2"],
		"points": 200,
		"wins": 1,
	}
	var screen := _open_annex(profile)
	var state: Dictionary = screen.wings_state()
	var cmd := state.get("command", {}) as Dictionary
	if not bool(cmd.get("unlocked", false)) or int(cmd.get("level", 0)) != 1:
		failures.append("partial command should be unlocked at level 1")
	var sp := state.get("sparring", {}) as Dictionary
	if not bool(sp.get("unlocked", false)) or int(sp.get("level", 0)) != 2:
		failures.append("partial sparring should be unlocked at level 2")
	var sp_card := screen.get_node("Root/WingsScroll/Wings/Wing_sparring")
	if sp_card.get_node("Body/Header/Status").text != "Level 2 / 3":
		failures.append("partial sparring status wrong: %s" % sp_card.get_node("Body/Header/Status").text)
	if sp_card.get_node("Body/Residents").text != "Residents: Louise Chevallier, Maelis, Kestra":
		failures.append(
			"partial sparring L2 residents wrong: %s" % sp_card.get_node("Body/Residents").text
		)
	var sp_services: String = sp_card.get_node("Body/Services").text
	if not sp_services.contains("Practice Fights") or sp_services.contains("Ascension Exam Board"):
		failures.append("partial sparring L2 services mismatch: %s" % sp_services)
	screen.free()


func _assert_first_run_gate(failures: Array[String]) -> void:
	_remove_settings()
	Settings.age_confirmed = false
	Settings.load_persisted()
	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	var notice := screen.get_node_or_null("FirstRunNotice")
	if notice == null or not notice.visible:
		failures.append("AnnexCamp did not show FirstRunNotice when unconfirmed")
		screen.free()
		return
	var back_btn := screen.get_node("Root/Back") as Button
	if not back_btn.disabled:
		failures.append("AnnexCamp Back button stayed enabled behind FirstRunNotice")
	var confirm := notice.get_node("Root/Actions/Confirm") as Button
	confirm.pressed.emit()
	notice.continue_to_menu()
	if back_btn.disabled:
		failures.append("AnnexCamp Back button stayed disabled after confirming FirstRunNotice")
	screen.free()


func _open_annex(profile: Dictionary) -> Control:
	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	screen.show_profile(profile)
	return screen


func _assert_theme_and_t0(failures: Array[String], screen: Control, tag: String) -> void:
	if screen.theme == null or screen.theme.resource_path != WidgetThemeHelper.THEME_PATH:
		failures.append("%s AnnexCamp does not use rogue_play_widgets.tres" % tag)
	else:
		var panel := screen.theme.get_stylebox("panel", "PanelContainer") as StyleBoxTexture
		if panel == null or panel.texture == null:
			failures.append("%s AnnexCamp widget theme PanelContainer not hydrated" % tag)
	if screen.get_node_or_null("Root/WingsLabel").text != "Annex Wings":
		failures.append("%s WingsLabel text wrong" % tag)
	for child in screen.get_node("Root/WingsScroll/Wings").get_children():
		if str(child.get_meta("tier", "")) != "T0":
			failures.append("%s wing card %s is not T0" % [tag, child.name])
		if child is BaseButton:
			failures.append("%s wing card %s should be read-only (no purchases)" % [tag, child.name])


func _assert_no_untranslated_text(failures: Array[String], screen: Control, tag: String) -> void:
	for card in screen.get_node("Root/WingsScroll/Wings").get_children():
		for path in [
			"Body/Header/Name",
			"Body/Header/Category",
			"Body/Header/Status",
			"Body/Residents",
			"Body/Services",
		]:
			var lbl := card.get_node(path) as Label
			if lbl.text.is_empty() or lbl.text.contains("ui.annex.") or lbl.text.contains("_"):
				failures.append("%s %s untranslated or raw id: '%s'" % [tag, card.name, lbl.text])


func _backup_settings() -> void:
	_settings_existed = FileAccess.file_exists(Settings.SETTINGS_PATH)
	if _settings_existed:
		_settings_backup = FileAccess.get_file_as_bytes(Settings.SETTINGS_PATH)


func _restore_settings() -> void:
	if _settings_existed:
		var out := FileAccess.open(Settings.SETTINGS_PATH, FileAccess.WRITE)
		if out != null:
			out.store_buffer(_settings_backup)
			out.close()
	else:
		_remove_settings()
	Settings.load_persisted()


func _remove_settings() -> void:
	if FileAccess.file_exists(Settings.SETTINGS_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("annex_wings_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		printerr("annex_wings_smoke FAIL: %s" % failure)
	quit(1)
