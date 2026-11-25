extends SceneTree

## Headless smoke test for #182:
## - atomic save & schema-validated load of rp-profile@1 under user://
## - safe default fallback when missing or invalid
## - Annex camp screen reads real user://profile.json instead of a fixed preset
## - Main menu Annex button opens Annex camp and Back returns to Main menu

const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")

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
	_assert_store_validation(failures)
	_assert_store_round_trip(failures)
	_assert_annex_reads_real_profile(failures)
	await _assert_menu_annex_navigation(failures)
	_restore_user_files()
	_finish(failures)


func _assert_store_validation(failures: Array[String]) -> void:
	var def_p := ProfileStore.default_profile()
	if str(def_p.get("schema", "")) != ProfileStore.PROFILE_SCHEMA:
		failures.append("default_profile schema mismatch")
	if int(def_p.get("schema_version", 0)) != 1:
		failures.append("default_profile schema_version != 1")
	if int(def_p.get("points", -1)) != 0 or int(def_p.get("wins", -1)) != 0:
		failures.append("default_profile currencies not zero")

	var base := '"relationships":{},"meta_unlocks":[],"points":0,"wins":0'
	var bad_cases: Array[String] = [
		"not json",
		"[]",
		'{"schema":"wrong@1","schema_version":1,' + base + "}",
		'{"schema":"rp-profile@1","schema_version":2,' + base + "}",
		'{"schema":"rp-profile@1","schema_version":1.5,' + base + "}",
		(
			'{"schema":"rp-profile@1","schema_version":1,"relationships":[],'
			+ '"meta_unlocks":[],"points":0,"wins":0}'
		),
		(
			'{"schema":"rp-profile@1","schema_version":1,"relationships":{"a":1.5},'
			+ '"meta_unlocks":[],"points":0,"wins":0}'
		),
		(
			'{"schema":"rp-profile@1","schema_version":1,"relationships":{},'
			+ '"meta_unlocks":[1],"points":0,"wins":0}'
		),
		(
			'{"schema":"rp-profile@1","schema_version":1,"relationships":{},'
			+ '"meta_unlocks":[],"points":-1,"wins":0}'
		),
		(
			'{"schema":"rp-profile@1","schema_version":1,"relationships":{},'
			+ '"meta_unlocks":[],"points":0,"wins":2.5}'
		),
	]
	for bad in bad_cases:
		if not ProfileStore.parse_profile(bad).is_empty():
			failures.append("bad profile accepted: %s" % bad)


func _assert_store_round_trip(failures: Array[String]) -> void:
	var path := ProfileStore.DEFAULT_PATH
	_remove_file(path)

	# Missing file -> safe default.
	var missing_loaded := ProfileStore.load_profile(path)
	if int(missing_loaded.get("points", -1)) != 0 or int(missing_loaded.get("wins", -1)) != 0:
		failures.append("missing profile did not return safe default")

	# Corrupt file -> safe default.
	var corrupt := FileAccess.open(path, FileAccess.WRITE)
	if corrupt != null:
		corrupt.store_string("{corrupt")
		corrupt.close()
	var corrupt_loaded := ProfileStore.load_profile(path)
	if str(corrupt_loaded.get("schema", "")) != ProfileStore.PROFILE_SCHEMA:
		failures.append("corrupt profile did not fall back to safe default")

	# Atomic save & round-trip with canonical integer-only JSON.
	var sample := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"scarlett_sabine": 1, "charlotte_scarlett": 3},
		"meta_unlocks": ["room:parlour:l2", "room:command:l1"],
		"points": 777,
		"wins": 5,
	}
	var err := ProfileStore.save_profile(sample, path)
	if err != OK:
		failures.append("save_profile failed with err %d" % err)
		return

	var raw_text := FileAccess.get_file_as_string(path).strip_edges()
	var expected_raw := (
		'{"schema":"rp-profile@1","schema_version":1,'
		+ '"relationships":{"charlotte_scarlett":3,"scarlett_sabine":1},'
		+ '"meta_unlocks":["room:command:l1","room:parlour:l2"],"points":777,"wins":5}'
	)
	if raw_text != expected_raw:
		failures.append("canonical profile JSON mismatch: %s" % raw_text)

	var loaded := ProfileStore.load_profile(path)
	if int(loaded.get("points", 0)) != 777 or int(loaded.get("wins", 0)) != 5:
		failures.append("loaded currencies mismatch")
	var rel := loaded.get("relationships", {}) as Dictionary
	if int(rel.get("charlotte_scarlett", 0)) != 3:
		failures.append("loaded relationship mismatch")

	# Invalid save must fail and leave existing valid file untouched.
	var bad_save_err := ProfileStore.save_profile({"schema": "bad@1"}, path)
	if bad_save_err != ERR_INVALID_DATA:
		failures.append("invalid save should return ERR_INVALID_DATA, got %d" % bad_save_err)
	if int(ProfileStore.load_profile(path).get("points", 0)) != 777:
		failures.append("invalid save clobbered existing valid profile")

	# Ensure no leftover .tmp files in user://.
	var user_dir := DirAccess.open("user://")
	if user_dir != null:
		for fname in user_dir.get_files():
			if fname.begins_with("profile.json.") and fname.ends_with(".tmp"):
				failures.append("atomic save left temporary file: %s" % fname)


func _assert_annex_reads_real_profile(failures: Array[String]) -> void:
	var path := ProfileStore.DEFAULT_PATH
	var sample := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 3},
		"meta_unlocks": ["room:command:l1"],
		"points": 450,
		"wins": 2,
	}
	if ProfileStore.save_profile(sample, path) != OK:
		failures.append("failed to save profile for annex read test")
		return

	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	var scrip_text: String = screen.get_node("Root/Currencies/Scrip").text
	if scrip_text != "Annex Scrip: 450":
		failures.append("annex did not read real user:// points: %s" % scrip_text)
	var seals_text: String = screen.get_node("Root/Currencies/Seals").text
	if seals_text != "Exam Seals: 2":
		failures.append("annex did not read real user:// wins: %s" % seals_text)
	if screen.get_node("Root/MeterHint").text != "Fight together to reach level 4.":
		failures.append(
			"annex did not read real user:// bond: %s" % screen.get_node("Root/MeterHint").text
		)
	var state: Dictionary = screen.gallery_state()
	if (
		not bool(state.get("scene:command_table:briefing_checkin", false))
		or bool(state.get("scene:charlotte_scarlett:t3_guilt", true))
	):
		failures.append("annex gallery state did not match level 3: %s" % str(state))
	screen.free()

	# Missing profile -> Annex falls back to safe default (0/0/level 0, NOT mid preset).
	_remove_file(path)
	var fallback_screen := CampScene.instantiate() as Control
	root.add_child(fallback_screen)
	if fallback_screen.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 0":
		failures.append(
			(
				"annex missing-profile fallback wrong: %s"
				% fallback_screen.get_node("Root/Currencies/Scrip").text
			)
		)
	if fallback_screen.get_node("Root/MeterHint").text != "Fight together to reach level 1.":
		failures.append(
			"annex missing-profile hint wrong: %s" % fallback_screen.get_node("Root/MeterHint").text
		)
	fallback_screen.free()


func _assert_menu_annex_navigation(failures: Array[String]) -> void:
	SessionSettings.set_age_confirmed(true)
	var sample := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 1},
		"meta_unlocks": [],
		"points": 321,
		"wins": 4,
	}
	if ProfileStore.save_profile(sample) != OK:
		failures.append("failed to save profile before menu navigation test")
		return

	var err := change_scene_to_file("res://scenes/main.tscn")
	if err != OK:
		failures.append("change_scene_to_file main failed: %d" % err)
		return
	await process_frame
	await process_frame
	if current_scene == null or current_scene.name != "Main":
		failures.append("main scene did not become current_scene")
		return
	var annex_btn := current_scene.get_node_or_null("Menu/Annex") as Button
	if annex_btn == null:
		failures.append("main menu missing Menu/Annex button")
		return
	if annex_btn.text != tr("ui.menu.annex"):
		failures.append("Menu/Annex text mismatch: '%s'" % annex_btn.text)
	if annex_btn.disabled:
		failures.append("Menu/Annex should be enabled after age confirmation")

	annex_btn.emit_signal("pressed")
	await process_frame
	await process_frame
	if current_scene == null or current_scene.name != "AnnexCamp":
		failures.append("clicking Menu/Annex did not open AnnexCamp")
		return
	if current_scene.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 321":
		failures.append(
			(
				"AnnexCamp from menu did not show user:// scrip: %s"
				% current_scene.get_node("Root/Currencies/Scrip").text
			)
		)

	var back_btn := current_scene.get_node_or_null("Root/Back") as Button
	if back_btn == null:
		failures.append("AnnexCamp missing Root/Back button")
		return
	back_btn.emit_signal("pressed")
	await process_frame
	await process_frame
	if current_scene == null or current_scene.name != "Main":
		failures.append("clicking AnnexCamp Back did not return to Main")
	if current_scene != null:
		current_scene.free()


func _backup_user_files() -> void:
	if FileAccess.file_exists(ProfileStore.DEFAULT_PATH):
		_profile_existed = true
		_profile_backup = FileAccess.get_file_as_bytes(ProfileStore.DEFAULT_PATH)
	if FileAccess.file_exists(SessionSettings.SETTINGS_PATH):
		_settings_existed = true
		_settings_backup = FileAccess.get_file_as_bytes(SessionSettings.SETTINGS_PATH)


func _restore_user_files() -> void:
	if _profile_existed:
		var pf := FileAccess.open(ProfileStore.DEFAULT_PATH, FileAccess.WRITE)
		if pf != null:
			pf.store_buffer(_profile_backup)
			pf.close()
	else:
		_remove_file(ProfileStore.DEFAULT_PATH)
	if _settings_existed:
		var sf := FileAccess.open(SessionSettings.SETTINGS_PATH, FileAccess.WRITE)
		if sf != null:
			sf.store_buffer(_settings_backup)
			sf.close()
	else:
		_remove_file(SessionSettings.SETTINGS_PATH)
	SessionSettings.load_persisted()


func _remove_file(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("profile_persistence_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		printerr("profile_persistence_smoke FAIL: %s" % failure)
	quit(1)
