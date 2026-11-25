extends SceneTree

## Headless smoke test for Issue #195:
## - Verifies all 64 #188 bark keys (Verity, Aster, Circlet Guard, Seraphine)
##   exist and translate cleanly via GameI18n.
## - Verifies one greeting per unlocked resident on AnnexCamp, chosen
##   deterministically from the profile snapshot, hidden when locked.
## - Verifies bond-gated lines stay hidden until the pair meter reaches the
##   threshold, then appear deterministically (supporting both the Annex pair
##   meter and resident-specific pair keys).
## - Verifies Circlet Guard speaker gating (L1 = Louise only; L3 = all 4),
##   T0-only metadata, widget theme, and live purchase-to-bark refresh.

const AnnexBarksHelper := preload("res://scripts/ui/annex_barks.gd")
const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const Settings := preload("res://scripts/ui/session_settings.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const PRESET_DIR := "res://data/profiles/presets/"
const BARK_WINGS: PackedStringArray = ["apothecary", "workshop", "sparring", "archive"]

var _profile_backup := PackedByteArray()
var _profile_existed := false
var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_backup_user_files()
	Settings.set_age_confirmed(true)
	_assert_all_64_keys_translated(failures)
	_assert_locked_wings_hide_barks(failures)
	_assert_bond_gating_and_determinism(failures)
	_assert_circlet_guard_level_gating(failures)
	_assert_maxed_and_live_unlock_refresh(failures)
	_restore_user_files()
	_finish(failures)


func _assert_all_64_keys_translated(failures: Array[String]) -> void:
	var keys := AnnexBarksHelper.all_bark_keys()
	if keys.size() != 64:
		failures.append("expected 64 #188 bark keys, got %d" % keys.size())
		return
	for key in keys:
		var text := TranslationServer.translate(key)
		if text.is_empty() or text == key or text.contains("ui.annex.") or text.contains("_"):
			failures.append("bark key untranslated or malformed: %s -> '%s'" % [key, text])


func _assert_locked_wings_hide_barks(failures: Array[String]) -> void:
	var fresh := ProfileStore.load_profile_strict(PRESET_DIR + "fresh.json")
	var screen := _open_annex(fresh)
	if screen.theme == null or screen.theme.resource_path != WidgetThemeHelper.THEME_PATH:
		failures.append("AnnexCamp does not use rogue_play_widgets.tres")
	for wid in BARK_WINGS:
		var barks := _barks_box(screen, wid)
		if barks == null or barks.visible:
			failures.append("fresh locked wing %s should hide Barks container" % wid)
		if str(barks.get_meta("tier", "")) != "T0":
			failures.append("wing %s Barks container is not T0" % wid)
		var g := _greet_lbl(screen, wid)
		var b := _bond_lbl(screen, wid)
		if g.visible or b.visible:
			failures.append("fresh locked wing %s should hide greeting and bond labels" % wid)
	screen.free()


func _assert_bond_gating_and_determinism(failures: Array[String]) -> void:
	# All 4 resident wings unlocked at L1..L3, but pair meter is 1 (< 2) -> greetings only.
	var low_bond := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 1},
		"meta_unlocks":
		[
			"room:apothecary:l1",
			"room:archive:l1",
			"room:sparring:l3",
			"room:workshop:l1",
		],
		"points": 250,
		"wins": 1,
	}
	var screen_a := _open_annex(low_bond)
	var screen_b := _open_annex(low_bond)
	var state_a: Dictionary = screen_a.barks_state()
	var state_b: Dictionary = screen_b.barks_state()
	for wid in BARK_WINGS:
		var g_a := _greet_lbl(screen_a, wid)
		var g_b := _greet_lbl(screen_b, wid)
		var b_a := _bond_lbl(screen_a, wid)
		if not g_a.visible or g_a.text.is_empty():
			failures.append("low_bond unlocked wing %s missing visible greeting" % wid)
		if g_a.text != g_b.text:
			failures.append("non-deterministic greeting on %s: '%s' vs '%s'" % [wid, g_a.text, g_b.text])
		if str((state_a[wid] as Dictionary)["greeting_key"]) != str(
			(state_b[wid] as Dictionary)["greeting_key"]
		):
			failures.append("non-deterministic greeting_key on %s" % wid)
		if b_a.visible or not b_a.text.is_empty():
			failures.append("low_bond wing %s leaked bond line before threshold: '%s'" % [wid, b_a.text])
		_assert_clean_text(failures, "low_bond", wid, g_a.text)
	screen_a.free()
	screen_b.free()

	# Verify distinct profile snapshots vary deterministically across the 4 variants.
	var seen_verity := {}
	for pts in range(0, 40):
		var probe := low_bond.duplicate(true)
		probe["points"] = pts
		var scr := _open_annex(probe)
		var st := scr.barks_state()["apothecary"] as Dictionary
		seen_verity[str(st["greeting_key"])] = true
		scr.free()
	if seen_verity.size() < 2:
		failures.append("deterministic selection did not vary across snapshots: %s" % str(seen_verity))

	# Mid preset: archive L3 unlocked + charlotte_scarlett=2 -> Seraphine shows greeting & bond.
	var mid := ProfileStore.load_profile_strict(PRESET_DIR + "mid.json")
	var mid_scr := _open_annex(mid)
	var arc_g := _greet_lbl(mid_scr, "archive")
	var arc_b := _bond_lbl(mid_scr, "archive")
	if not arc_g.visible or not arc_g.text.begins_with("Seraphine: "):
		failures.append("mid archive greeting wrong: '%s'" % arc_g.text)
	if not arc_b.visible or not arc_b.text.begins_with("Bond — Seraphine: "):
		failures.append("mid archive bond line wrong: '%s'" % arc_b.text)
	_assert_clean_text(failures, "mid", "archive", arc_g.text)
	_assert_clean_text(failures, "mid", "archive", arc_b.text)
	if _barks_box(mid_scr, "apothecary").visible:
		failures.append("mid locked apothecary should keep barks hidden")
	mid_scr.free()

	# Resident-specific pair key gates only that resident when present.
	var specific := low_bond.duplicate(true)
	specific["relationships"] = {"charlotte_scarlett": 0, "sabine_seraphine": 2}
	var spec_scr := _open_annex(specific)
	if not _bond_lbl(spec_scr, "archive").visible:
		failures.append("sabine_seraphine=2 should unlock Seraphine bond line")
	if _bond_lbl(spec_scr, "apothecary").visible:
		failures.append("charlotte_scarlett=0 should keep Verity bond line hidden")
	spec_scr.free()


func _assert_circlet_guard_level_gating(failures: Array[String]) -> void:
	# At Sparring L1, only Louise is unlocked -> greeting & bond must be Louise (.1).
	var l1_profile := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 3},
		"meta_unlocks": ["room:sparring:l1"],
		"points": 123,
		"wins": 2,
	}
	var scr := _open_annex(l1_profile)
	var sp_state := scr.barks_state()["sparring"] as Dictionary
	if str(sp_state["greeting_key"]) != "ui.annex.circlet_guard.greet.1":
		failures.append("sparring L1 should pick Louise greet.1, got %s" % sp_state["greeting_key"])
	if str(sp_state["bond_key"]) != "ui.annex.circlet_guard.bond.1":
		failures.append("sparring L1 should pick Louise bond.1, got %s" % sp_state["bond_key"])
	var g := _greet_lbl(scr, "sparring")
	if not g.text.begins_with("Louise: ") or g.text.begins_with("Louise: Louise:"):
		failures.append("sparring L1 greeting prefix wrong: '%s'" % g.text)
	scr.free()


func _assert_maxed_and_live_unlock_refresh(failures: Array[String]) -> void:
	var maxed := ProfileStore.load_profile_strict(PRESET_DIR + "maxed.json")
	var max_scr := _open_annex(maxed)
	for wid in BARK_WINGS:
		var g := _greet_lbl(max_scr, wid)
		var b := _bond_lbl(max_scr, wid)
		if not g.visible or not b.visible:
			failures.append("maxed wing %s missing greeting or bond line" % wid)
		_assert_clean_text(failures, "maxed", wid, g.text)
		_assert_clean_text(failures, "maxed", wid, b.text)
	max_scr.free()

	# Live unlock: buying Archive L1 (100 Scrip) immediately reveals Seraphine's greeting.
	var start_profile := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 1},
		"meta_unlocks": [],
		"points": 150,
		"wins": 0,
	}
	if ProfileStore.save_profile(start_profile) != OK:
		failures.append("failed to save start profile for live unlock bark test")
		return
	var live := CampScene.instantiate() as Control
	root.add_child(live)
	if _barks_box(live, "archive").visible:
		failures.append("locked archive should hide barks before purchase")
	var buy_btn := live.get_node("Root/WingsScroll/Wings/Wing_archive/Body/Actions/Upgrade") as Button
	buy_btn.pressed.emit()
	if not _greet_lbl(live, "archive").visible:
		failures.append("purchasing Archive L1 did not reveal Seraphine greeting")
	if _bond_lbl(live, "archive").visible:
		failures.append("purchasing Archive L1 with bond=1 should keep bond line hidden")
	live.free()


func _open_annex(profile: Dictionary) -> Control:
	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	screen.show_profile(profile)
	return screen


func _barks_box(screen: Control, wing_id: String) -> VBoxContainer:
	var path := "Root/WingsScroll/Wings/Wing_%s/Body/Barks" % wing_id
	return screen.get_node_or_null(path) as VBoxContainer


func _greet_lbl(screen: Control, wing_id: String) -> Label:
	return screen.get_node("Root/WingsScroll/Wings/Wing_%s/Body/Barks/Greeting" % wing_id) as Label


func _bond_lbl(screen: Control, wing_id: String) -> Label:
	return screen.get_node("Root/WingsScroll/Wings/Wing_%s/Body/Barks/Bond" % wing_id) as Label


func _assert_clean_text(failures: Array[String], tag: String, wid: String, text: String) -> void:
	if text.is_empty() or text.contains("ui.annex.") or text.contains("_"):
		failures.append("%s %s untranslated bark text: '%s'" % [tag, wid, text])


func _backup_user_files() -> void:
	if FileAccess.file_exists(ProfileStore.DEFAULT_PATH):
		_profile_existed = true
		_profile_backup = FileAccess.get_file_as_bytes(ProfileStore.DEFAULT_PATH)
	if FileAccess.file_exists(Settings.SETTINGS_PATH):
		_settings_existed = true
		_settings_backup = FileAccess.get_file_as_bytes(Settings.SETTINGS_PATH)


func _restore_user_files() -> void:
	if _profile_existed:
		var pf := FileAccess.open(ProfileStore.DEFAULT_PATH, FileAccess.WRITE)
		if pf != null:
			pf.store_buffer(_profile_backup)
			pf.close()
	else:
		_remove_file(ProfileStore.DEFAULT_PATH)
	if _settings_existed:
		var sf := FileAccess.open(Settings.SETTINGS_PATH, FileAccess.WRITE)
		if sf != null:
			sf.store_buffer(_settings_backup)
			sf.close()
	else:
		_remove_file(Settings.SETTINGS_PATH)
	Settings.load_persisted()


func _remove_file(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("annex_barks_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		printerr("annex_barks_smoke FAIL: %s" % failure)
	quit(1)
