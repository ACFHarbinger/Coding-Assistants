extends SceneTree

## Headless smoke for #194:
## - Run end shows the translated payout summary in the Result panel (Scrip and
##   Seals earned from the replay log, win or loss) and the updated profile is
##   saved through ProfileStore.
## - The Annex Command Table ascension dial lists the ladder levels unlocked by
##   the profile's wins from ascension.json, persists the choice via
##   SessionSettings, and the bridge clamps it (set_ascension_wins) so the next
##   run starts at the chosen level through the #184 core call.
## All numbers are placeholders from game/data/hub/payouts.json + ascension.json.

const AnnexWingsHelper := preload("res://scripts/ui/annex_wings.gd")
const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const FightScene := preload("res://scenes/battle/grey_box_fight.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const Settings := preload("res://scripts/ui/session_settings.gd")

const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const RUN_PATH := "res://data/runs/p_a_run.json"
const HUB_DIR := "res://data/hub"
const PRESET_MAXED := "res://data/profiles/presets/maxed.json"

const SCRIP_LOSS := 33

var _settings_backup := PackedByteArray()
var _settings_existed := false
var _enemy_hp_base := -1


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_backup_settings()
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	Settings.set_age_confirmed(true)
	_assert_ascension_helpers(failures)
	_assert_dial(failures)
	_assert_bridge_dial(failures)
	_assert_run_summary(failures)
	_restore_settings()
	_finish(failures)


func _assert_ascension_helpers(failures: Array[String]) -> void:
	if not AnnexWingsHelper.parse_ascension_data("not json").is_empty():
		failures.append("invalid ascension JSON should return empty dict")
	if not AnnexWingsHelper.parse_ascension_data('{"schema":"other@1","schema_version":1}').is_empty():
		failures.append("wrong ascension schema should return empty dict")
	var data := AnnexWingsHelper.load_ascension_data()
	if data.is_empty():
		failures.append("ascension.json did not load")
		return
	var ladder: Array = data.get("ladder", [])
	if ladder.size() != 7:
		failures.append("expected 7 ladder entries, got %d" % ladder.size())
	if AnnexWingsHelper.unlocked_ascension_levels(data, 0).size() != 1:
		failures.append("wins 0 should unlock exactly the baseline entry")
	if AnnexWingsHelper.unlocked_ascension_levels(data, 5).size() != 4:
		failures.append("wins 5 should unlock 4 entries (0/1/3/5), got %d"
			% AnnexWingsHelper.unlocked_ascension_levels(data, 5).size())
	if AnnexWingsHelper.unlocked_ascension_levels(data, 40).size() != 7:
		failures.append("wins 40 should unlock all 7 entries")


func _assert_dial(failures: Array[String]) -> void:
	# Maxed profile (wins 40): all 7 levels on the Command Table dial.
	var maxed := ProfileStore.load_profile_strict(PRESET_MAXED)
	if maxed.is_empty():
		failures.append("maxed preset did not load")
		return
	Settings.set_ascension_wins(-1)
	var screen := CampScene.instantiate() as Control
	root.add_child(screen)
	screen.show_profile(maxed)
	var card := screen.get_node_or_null("Root/WingsScroll/Wings/Wing_command") as PanelContainer
	if card == null:
		failures.append("missing Wing_command card")
		screen.free()
		return
	var row := card.get_node("Body/Ascension") as HBoxContainer
	if not row.visible:
		failures.append("ascension row hidden on the Command Table card")
	var dial := row.get_node("AscensionDial") as OptionButton
	if dial.item_count != 7:
		failures.append("maxed dial should list 7 levels, got %d" % dial.item_count)
	if dial.disabled:
		failures.append("maxed dial should be enabled on the unlocked Command Table")
	if int(dial.get_item_metadata(dial.selected)) != 40:
		failures.append("default dial selection should be the highest unlocked (40), got %d"
			% int(dial.get_item_metadata(dial.selected)))
	# Picking a lower level persists through SessionSettings.
	var idx3 := -1
	for i in dial.item_count:
		if int(dial.get_item_metadata(i)) == 3:
			idx3 = i
	if idx3 < 0:
		failures.append("dial has no entry with wins 3")
	else:
		dial.item_selected.emit(idx3)
		if Settings.get_ascension_wins() != 3:
			failures.append("dial choice not persisted: %d != 3" % Settings.get_ascension_wins())
		if int(card.get_meta("ascension_wins", -1)) != 3:
			failures.append("card meta ascension_wins not updated")
	# A low-wins profile clamps the persisted choice to the highest unlocked.
	var low := ProfileStore.default_profile()
	low["wins"] = 1
	low["meta_unlocks"] = ["room:command:l1"]
	screen.show_profile(low)
	if dial.item_count != 2:
		failures.append("wins 1 dial should list 2 levels (0/1), got %d" % dial.item_count)
	if int(dial.get_item_metadata(dial.selected)) != 1:
		failures.append("wins 1 dial should clamp to entry wins 1, got %d"
			% int(dial.get_item_metadata(dial.selected)))
	# Other wings never show the dial.
	var parlour := screen.get_node_or_null("Root/WingsScroll/Wings/Wing_parlour")
	if parlour != null:
		var other_row := parlour.get_node_or_null("Body/Ascension") as HBoxContainer
		if other_row != null and other_row.visible:
			failures.append("ascension row visible on a non-command wing")
	screen.free()
	await process_frame
	Settings.set_ascension_wins(-1)


func _assert_bridge_dial(failures: Array[String]) -> void:
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		failures.append("bridge load_catalog_dir failed")
		rules.free()
		return
	var maxed := ProfileStore.load_profile_strict(PRESET_MAXED)
	var applied: Variant = rules.call("apply_profile", ProfileStore.serialize_profile(maxed), HUB_DIR)
	if typeof(applied) != TYPE_DICTIONARY or not bool(applied.get("ok", false)):
		failures.append("bridge apply_profile failed")
	else:
		# Dial choice 3 on a wins-40 profile: ascension.3 at 120% enemy stats.
		var dial: Variant = rules.call("set_ascension_wins", 3)
		if typeof(dial) != TYPE_DICTIONARY or not bool(dial.get("ok", false)):
			failures.append("set_ascension_wins(3) failed")
		elif str(dial.get("ascension_id", "")) != "ascension.3" or int(dial.get("enemy_stat_pct", 0)) != 120:
			failures.append("set_ascension_wins(3) gave %s @%d%%" % [str(dial.get("ascension_id", "")), int(dial.get("enemy_stat_pct", 0))])
		# A choice above the profile's wins clamps down to the highest unlocked.
		var fresh := ProfileStore.default_profile()
		rules.call("apply_profile", ProfileStore.serialize_profile(fresh), HUB_DIR)
		var clamped: Variant = rules.call("set_ascension_wins", 40)
		if typeof(clamped) == TYPE_DICTIONARY and bool(clamped.get("ok", false)):
			if int(clamped.get("wins", -1)) != 0 or str(clamped.get("ascension_id", "")) != "ascension.0":
				failures.append("fresh profile must clamp dial 40 to ascension.0, got wins=%d id=%s"
					% [int(clamped.get("wins", -1)), str(clamped.get("ascension_id", ""))])
		else:
			failures.append("set_ascension_wins(40) on fresh profile failed")
		# The chosen level feeds the run state: enemy HP scales with the dial.
		rules.call("apply_profile", ProfileStore.serialize_profile(maxed), HUB_DIR)
		rules.call("set_ascension_wins", -1) # highest unlocked = ascension.40 @160%
		var run_hi: Variant = rules.call("load_run", RUN_PATH, 7)
		rules.call("apply_profile", ProfileStore.serialize_profile(maxed), HUB_DIR)
		rules.call("set_ascension_wins", 3) # ascension.3 @120%
		var run_lo: Variant = rules.call("load_run", RUN_PATH, 7)
		rules.call("apply_profile", ProfileStore.serialize_profile(fresh), HUB_DIR)
		var run_base: Variant = rules.call("load_run", RUN_PATH, 7) # wins 0 @100%
		var hp_hi := _first_enemy_hp(run_hi)
		var hp_lo := _first_enemy_hp(run_lo)
		var hp_base := _first_enemy_hp(run_base)
		if hp_base <= 0 or hp_lo <= 0 or hp_hi <= 0:
			failures.append("enemy hp missing from run snapshots (%d/%d/%d)" % [hp_base, hp_lo, hp_hi])
		else:
			_enemy_hp_base = hp_base
			if hp_lo != hp_base * 120 / 100:
				failures.append("dial 3 enemy hp %d != base %d * 120%%" % [hp_lo, hp_base])
			if hp_hi != hp_base * 160 / 100:
				failures.append("default dial enemy hp %d != base %d * 160%%" % [hp_hi, hp_base])
	rules.free()


func _first_enemy_hp(run_snapshot: Variant) -> int:
	if typeof(run_snapshot) != TYPE_DICTIONARY:
		return -1
	var enemies: Array = (run_snapshot as Dictionary).get("enemies", [])
	if enemies.is_empty():
		return -1
	return int((enemies[0] as Dictionary).get("hp", -1))


func _assert_run_summary(failures: Array[String]) -> void:
	# The dial feeds the grey-box run start: wins-40 profile + dial 3 -> 120%.
	var maxed := ProfileStore.load_profile_strict(PRESET_MAXED)
	var profile_path := ProjectSettings.globalize_path(ProfileStore.DEFAULT_PATH)
	DirAccess.remove_absolute(profile_path)
	if ProfileStore.save_profile(maxed) != OK:
		failures.append("could not save the maxed profile")
		_finish(failures)
		return
	Settings.set_ascension_wins(3)
	var fight := FightScene.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(31)
	var snap: Dictionary = fight.snapshot()
	var hp_dial := _first_enemy_hp(snap)
	if _enemy_hp_base > 0 and hp_dial != _enemy_hp_base * 120 / 100:
		failures.append("fight with dial 3: enemy hp %d != base %d * 120%%" % [hp_dial, _enemy_hp_base])
	var payout_label := fight.get_node("Root/Result/Payout") as Label
	if payout_label.visible:
		failures.append("payout summary visible mid-run")

	# Run end (forced loss on the first fight): translated summary + saved profile.
	Settings.set_ascension_wins(-1)
	var fresh := ProfileStore.default_profile()
	fresh["points"] = 0
	fresh["wins"] = 0
	if ProfileStore.save_profile(fresh) != OK:
		failures.append("could not save the fresh profile")
		_finish(failures)
		return
	fight.start_fight(32)
	var weakened: Dictionary = fight.snapshot()
	weakened["player_hp"] = 1
	fight.replace_snapshot(weakened)
	fight.end_turn()
	snap = fight.snapshot()
	if not bool(snap.get("run_finished", false)):
		failures.append("run did not finish after the forced loss")
	elif bool(snap.get("run_won", true)):
		failures.append("run should be a loss")
	if int(snap.get("payout_scrip", -1)) != SCRIP_LOSS or int(snap.get("payout_seals", -1)) != 0:
		failures.append("snapshot payout wrong: scrip=%d seals=%d"
			% [int(snap.get("payout_scrip", -1)), int(snap.get("payout_seals", -1))])
	var last: Dictionary = fight.last_payout()
	if bool(last.get("won", true)) or int(last.get("scrip", -1)) != SCRIP_LOSS or int(last.get("seals", -1)) != 0:
		failures.append("last_payout wrong: %s" % str(last))
	if not payout_label.visible:
		failures.append("payout summary hidden after run end")
	else:
		var expected := tr("battle.result.payout_loss") % SCRIP_LOSS
		if payout_label.text != expected:
			failures.append("payout summary text '%s' != '%s'" % [payout_label.text, expected])
	var saved := ProfileStore.load_profile()
	if int(saved.get("points", -1)) != SCRIP_LOSS or int(saved.get("wins", -1)) != 0:
		failures.append("saved profile wrong after loss: points=%d wins=%d"
			% [int(saved.get("points", -1)), int(saved.get("wins", -1))])
	fight.free()
	await process_frame
	DirAccess.remove_absolute(profile_path)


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
		if FileAccess.file_exists(Settings.SETTINGS_PATH):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))
	Settings.load_persisted()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("run_summary_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
