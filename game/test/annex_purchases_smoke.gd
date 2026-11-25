extends SceneTree

## Headless smoke test for Issue #190:
## - Pure AnnexWings.purchase_next_level validation, cost_points & cost_wins checks,
##   meta_unlocks recording, no mutation of caller dict, and no-refund / maxed guard
## - Live AnnexCamp per-wing level-up button, disabled state + translated reason
##   when unaffordable or maxed, ProfileStore disk persistence + fresh reload,
##   dual-currency spend (Sparring Hall L3), widget theme & T0 checks, and
##   FirstRunNotice gating of purchases.

const AnnexWingsHelper := preload("res://scripts/ui/annex_wings.gd")
const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const Settings := preload("res://scripts/ui/session_settings.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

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
	_assert_pure_purchases(failures)
	Settings.set_age_confirmed(true)
	_assert_ui_purchases_and_persistence(failures)
	_assert_dual_currency_sparring_l3(failures)
	_assert_first_run_blocks_purchases(failures)
	_restore_user_files()
	_finish(failures)


func _assert_pure_purchases(failures: Array[String]) -> void:
	var data := AnnexWingsHelper.load_wings_data()
	if data.is_empty():
		failures.append("annex_wings.json failed to load")
		return

	var bad_res := AnnexWingsHelper.purchase_next_level(data, {"schema": "bad@1"}, "command")
	if bool(bad_res.get("ok", true)) or str(bad_res.get("reason", "")) != "invalid_profile":
		failures.append("invalid profile should fail with invalid_profile")

	var fresh := ProfileStore.default_profile()
	var unk_res := AnnexWingsHelper.purchase_next_level(data, fresh, "no_such_wing")
	if bool(unk_res.get("ok", true)) or str(unk_res.get("reason", "")) != "unknown_wing":
		failures.append("unknown wing should fail with unknown_wing")

	# Free L1 unlock on Command Table (0 Scrip, 0 Seals) does not mutate caller dict.
	var free_res := AnnexWingsHelper.purchase_next_level(data, fresh, "command")
	if not bool(free_res.get("ok", false)):
		failures.append("free command L1 purchase failed: %s" % str(free_res))
		return
	if not (fresh["meta_unlocks"] as Array).is_empty():
		failures.append("purchase_next_level mutated caller profile in place")
	var p1 := free_res["profile"] as Dictionary
	if int(p1["points"]) != 0 or int(p1["wins"]) != 0:
		failures.append("free L1 purchase changed currencies")
	if not (p1["meta_unlocks"] as Array).has("room:command:l1"):
		failures.append("free L1 purchase missing room:command:l1")

	# Command L2 requires 120 Scrip.
	var short_scrip := AnnexWingsHelper.purchase_next_level(data, p1, "command")
	if bool(short_scrip.get("ok", true)) or str(short_scrip.get("reason", "")) != "need_scrip":
		failures.append("short-scrip L2 should fail with need_scrip: %s" % str(short_scrip))
	if int(short_scrip.get("missing_points", 0)) != 120:
		failures.append("short-scrip missing_points expected 120")

	# Sparring L3 requires 500 Scrip and 2 Exam Seals.
	var sp_base := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {},
		"meta_unlocks": ["room:sparring:l2"],
		"points": 300,
		"wins": 1,
	}
	var short_both := AnnexWingsHelper.purchase_next_level(data, sp_base, "sparring")
	if bool(short_both.get("ok", true)) or str(short_both.get("reason", "")) != "need_both":
		failures.append("sparring L3 short both should fail need_both: %s" % str(short_both))
	if int(short_both.get("missing_points", 0)) != 200 or int(short_both.get("missing_wins", 0)) != 1:
		failures.append("sparring L3 missing counts wrong: %s" % str(short_both))

	var sp_short_seals := sp_base.duplicate(true)
	sp_short_seals["points"] = 600
	var short_seals := AnnexWingsHelper.purchase_next_level(data, sp_short_seals, "sparring")
	if bool(short_seals.get("ok", true)) or str(short_seals.get("reason", "")) != "need_seals":
		failures.append("sparring L3 short seals should fail need_seals: %s" % str(short_seals))

	var sp_ready := sp_base.duplicate(true)
	sp_ready["points"] = 550
	sp_ready["wins"] = 3
	var sp_buy := AnnexWingsHelper.purchase_next_level(data, sp_ready, "sparring")
	if not bool(sp_buy.get("ok", false)):
		failures.append("sparring L3 ready purchase failed: %s" % str(sp_buy))
		return
	var p_sp := sp_buy["profile"] as Dictionary
	if int(p_sp["points"]) != 50 or int(p_sp["wins"]) != 1:
		failures.append("sparring L3 deduction wrong: %s" % str(p_sp))
	if not (p_sp["meta_unlocks"] as Array).has("room:sparring:l3"):
		failures.append("sparring L3 did not record room:sparring:l3")

	# Re-buying maxed wing is rejected with maxed (no refund / no double charge).
	var rebuy := AnnexWingsHelper.purchase_next_level(data, p_sp, "sparring")
	if bool(rebuy.get("ok", true)) or str(rebuy.get("reason", "")) != "maxed":
		failures.append("maxed wing rebuy should fail with maxed: %s" % str(rebuy))


func _assert_ui_purchases_and_persistence(failures: Array[String]) -> void:
	var seed_profile := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {"charlotte_scarlett": 1},
		"meta_unlocks": ["room:sparring:l2"],
		"points": 1000,
		"wins": 1,
	}
	if ProfileStore.save_profile(seed_profile) != OK:
		failures.append("failed to seed default profile")
		return

	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	_assert_theme_and_t0(failures, screen)

	# Sparring L3 needs 500 Scrip + 2 Seals -> disabled with Seals reason.
	var sp_btn := _upgrade_btn(screen, "sparring")
	var sp_reason := _reason_lbl(screen, "sparring")
	if not sp_btn.disabled:
		failures.append("sparring L3 button should be disabled with only 1 Seal")
	if not sp_reason.visible or sp_reason.text != "Need 1 more Seals.":
		failures.append("sparring L3 disabled reason wrong: '%s'" % sp_reason.text)

	# Command Table L1 is free -> click button -> unlocked at L1.
	var cmd_btn := _upgrade_btn(screen, "command")
	if cmd_btn.disabled or cmd_btn.text != "Unlock Lv. 1 (Free)":
		failures.append(
			"command L1 button wrong: disabled=%s text='%s'" % [cmd_btn.disabled, cmd_btn.text]
		)
	cmd_btn.pressed.emit()

	var cmd_card := screen.get_node("Root/WingsScroll/Wings/Wing_command")
	if cmd_card.get_node("Body/Header/Status").text != "Level 1 / 3":
		failures.append(
			"command status after L1 wrong: %s" % cmd_card.get_node("Body/Header/Status").text
		)
	cmd_btn = cmd_card.get_node("Body/Actions/Upgrade") as Button
	if cmd_btn.disabled or cmd_btn.text != "Level Up to Lv. 2 (120 Scrip)":
		failures.append("command L2 button text wrong: '%s'" % cmd_btn.text)

	# Buy Command Table L2 (120 Scrip -> 880 remaining).
	cmd_btn.pressed.emit()
	if screen.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 880":
		failures.append(
			"Scrip label did not deduct 120: %s" % screen.get_node("Root/Currencies/Scrip").text
		)
	var disk_after_l2 := ProfileStore.load_profile_strict()
	if int(disk_after_l2.get("points", -1)) != 880:
		failures.append("ProfileStore disk points after L2 != 880: %s" % str(disk_after_l2))
	var unlocks_l2: Array = disk_after_l2.get("meta_unlocks", [])
	if not unlocks_l2.has("room:command:l1") or not unlocks_l2.has("room:command:l2"):
		failures.append("ProfileStore disk missing command L1/L2 unlocks: %s" % str(unlocks_l2))
	_assert_no_untranslated_buttons(failures, screen, "after_l2")
	screen.free()

	# Fresh AnnexCamp reload from ProfileStore sees persisted state and buys L3 (300 -> 580).
	var reloaded := CampScene.instantiate() as Control
	root.add_child(reloaded)
	if reloaded.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 880":
		failures.append("reloaded AnnexCamp lost persisted Scrip")
	var rel_cmd := reloaded.get_node("Root/WingsScroll/Wings/Wing_command")
	if rel_cmd.get_node("Body/Header/Status").text != "Level 2 / 3":
		failures.append("reloaded AnnexCamp lost command L2 status")
	var l3_btn := rel_cmd.get_node("Body/Actions/Upgrade") as Button
	l3_btn.pressed.emit()

	if reloaded.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 580":
		failures.append(
			"Scrip after L3 expected 580: %s" % reloaded.get_node("Root/Currencies/Scrip").text
		)
	var cmd_max := reloaded.get_node("Root/WingsScroll/Wings/Wing_command")
	var max_btn := cmd_max.get_node("Body/Actions/Upgrade") as Button
	var max_reason := cmd_max.get_node("Body/Actions/Reason") as Label
	if not max_btn.disabled or max_btn.text != "Max Level":
		failures.append(
			"maxed command button wrong: disabled=%s text='%s'" % [max_btn.disabled, max_btn.text]
		)
	if not max_reason.visible or max_reason.text != "Max level reached.":
		failures.append("maxed command reason wrong: '%s'" % max_reason.text)
	var no_rebuy: Dictionary = reloaded.purchase_wing("command")
	if bool(no_rebuy.get("ok", true)) or int(reloaded.current_profile().get("points", 0)) != 580:
		failures.append("maxed command allowed second purchase or altered Scrip")
	reloaded.free()


func _assert_dual_currency_sparring_l3(failures: Array[String]) -> void:
	var profile := {
		"schema": ProfileStore.PROFILE_SCHEMA,
		"schema_version": 1,
		"relationships": {},
		"meta_unlocks": ["room:sparring:l2"],
		"points": 500,
		"wins": 2,
	}
	if ProfileStore.save_profile(profile) != OK:
		failures.append("failed to save sparring dual-currency profile")
		return
	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	var sp_btn := _upgrade_btn(screen, "sparring")
	if sp_btn.disabled or sp_btn.text != "Level Up to Lv. 3 (500 Scrip, 2 Seals)":
		failures.append(
			"sparring L3 ready button wrong: disabled=%s text='%s'" % [sp_btn.disabled, sp_btn.text]
		)
	sp_btn.pressed.emit()

	if screen.get_node("Root/Currencies/Scrip").text != "Annex Scrip: 0":
		failures.append("sparring L3 did not deduct 500 Scrip")
	if screen.get_node("Root/Currencies/Seals").text != "Exam Seals: 0":
		failures.append("sparring L3 did not deduct 2 Seals")
	var sp_card := screen.get_node("Root/WingsScroll/Wings/Wing_sparring")
	if not str(sp_card.get_node("Body/Residents").text).contains("Lady Victoria"):
		failures.append("sparring L3 refresh did not add Lady Victoria")
	if not str(sp_card.get_node("Body/Services").text).contains("Ascension Exam Board"):
		failures.append("sparring L3 refresh did not add Ascension Exam Board")

	# After spending all Scrip, Infirmary L1 (100 Scrip) must refresh to disabled with reason.
	var inf_btn := _upgrade_btn(screen, "infirmary")
	var inf_reason := _reason_lbl(screen, "infirmary")
	if not inf_btn.disabled or inf_reason.text != "Need 100 more Scrip.":
		failures.append(
			"infirmary L1 did not refresh unaffordable state: disabled=%s reason='%s'"
			% [inf_btn.disabled, inf_reason.text]
		)
	_assert_no_untranslated_buttons(failures, screen, "after_sparring_l3")
	screen.free()


func _assert_first_run_blocks_purchases(failures: Array[String]) -> void:
	_remove_file(Settings.SETTINGS_PATH)
	Settings.age_confirmed = false
	Settings.load_persisted()
	ProfileStore.save_profile(ProfileStore.default_profile())

	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	var cmd_btn := _upgrade_btn(screen, "command")
	if not cmd_btn.disabled:
		failures.append("command upgrade button stayed enabled behind FirstRunNotice")
	var blocked: Dictionary = screen.purchase_wing("command")
	if bool(blocked.get("ok", true)) or str(blocked.get("reason", "")) != "first_run_gated":
		failures.append("purchase_wing should be blocked while first-run gated: %s" % str(blocked))

	var notice := screen.get_node_or_null("FirstRunNotice")
	if notice != null:
		var confirm := notice.get_node("Root/Actions/Confirm") as Button
		confirm.pressed.emit()
		notice.continue_to_menu()
	if cmd_btn.disabled:
		failures.append("affordable command button stayed disabled after confirming FirstRunNotice")
	screen.free()


func _upgrade_btn(screen: Control, wing_id: String) -> Button:
	return screen.get_node("Root/WingsScroll/Wings/Wing_%s/Body/Actions/Upgrade" % wing_id) as Button


func _reason_lbl(screen: Control, wing_id: String) -> Label:
	return screen.get_node("Root/WingsScroll/Wings/Wing_%s/Body/Actions/Reason" % wing_id) as Label


func _assert_theme_and_t0(failures: Array[String], screen: Control) -> void:
	if screen.theme == null or screen.theme.resource_path != WidgetThemeHelper.THEME_PATH:
		failures.append("AnnexCamp does not use rogue_play_widgets.tres")
	else:
		var btn_box := screen.theme.get_stylebox("normal", "Button") as StyleBoxTexture
		if btn_box == null or btn_box.texture == null:
			failures.append("AnnexCamp widget theme Button/normal not hydrated")
	for card in screen.get_node("Root/WingsScroll/Wings").get_children():
		var btn := card.get_node_or_null("Body/Actions/Upgrade") as Button
		if btn == null or str(btn.get_meta("tier", "")) != "T0":
			failures.append("wing %s missing T0 upgrade button" % card.name)


func _assert_no_untranslated_buttons(failures: Array[String], screen: Control, tag: String) -> void:
	for card in screen.get_node("Root/WingsScroll/Wings").get_children():
		var btn := card.get_node("Body/Actions/Upgrade") as Button
		if btn.text.is_empty() or btn.text.contains("ui.annex.") or btn.text.contains("_"):
			failures.append("%s %s upgrade button untranslated: '%s'" % [tag, card.name, btn.text])
		var reason := card.get_node("Body/Actions/Reason") as Label
		if reason.visible and (
			reason.text.is_empty() or reason.text.contains("ui.annex.") or reason.text.contains("_")
		):
			failures.append("%s %s reason untranslated: '%s'" % [tag, card.name, reason.text])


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
		print("annex_purchases_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		printerr("annex_purchases_smoke FAIL: %s" % failure)
	quit(1)
