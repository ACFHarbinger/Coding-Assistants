extends SceneTree

## Headless smoke test for the T0 Annex camp screen (#176, #182).

const CampScript := preload("res://scripts/ui/annex_camp.gd")
const CampScene := preload("res://scenes/ui/annex_camp.tscn")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const PRESET_DIR := "res://data/profiles/presets/"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_assert_pure(failures)
	_assert_screen(failures, "fresh", 0, 0, 0, "Fight together to reach level 1.")
	_assert_screen(failures, "mid", 1200, 3, 2, "Fight together to reach level 3.")
	_assert_screen(failures, "maxed", -1, -1, 4, "Bond complete for now.")
	_finish(failures)


func _assert_pure(failures: Array[String]) -> void:
	if not CampScript.parse_profile("not json").is_empty():
		failures.append("invalid JSON should parse to an empty profile")
	if not CampScript.parse_profile('{"schema":"other@1"}').is_empty():
		failures.append("wrong schema should parse to an empty profile")
	if not CampScript.parse_profile('{"schema":"rp-profile@1"}').is_empty():
		failures.append("incomplete rp-profile@1 should parse to an empty profile")
	var valid_json := (
		'{"schema":"rp-profile@1","schema_version":1,'
		+ '"relationships":{"charlotte_scarlett":2},"meta_unlocks":[],"points":5,"wins":1}'
	)
	var p: Dictionary = CampScript.parse_profile(valid_json)
	if CampScript.pair_level(p) != 2:
		failures.append("pair_level expected 2")
	if CampScript.pair_level({}) != 0:
		failures.append("empty profile pair_level expected 0")
	if (
		CampScript.next_threshold(0) != 1
		or CampScript.next_threshold(3) != 4
		or CampScript.next_threshold(4) != -1
	):
		failures.append("next_threshold wrong")


func _assert_screen(
	failures: Array[String], preset: String, scrip: int, seals: int, level: int, hint: String
) -> void:
	var profile: Dictionary = CampScript.load_profile(PRESET_DIR + preset + ".json")
	if profile.is_empty():
		failures.append("preset %s did not load" % preset)
		return
	var screen: Control = CampScene.instantiate()
	root.add_child(screen)
	screen.show_profile(profile)
	var scrip_text: String = screen.get_node("Root/Currencies/Scrip").text
	if scrip >= 0 and scrip_text != "Annex Scrip: %d" % scrip:
		failures.append("%s scrip label: %s" % [preset, scrip_text])
	var seals_text: String = screen.get_node("Root/Currencies/Seals").text
	if seals >= 0 and seals_text != "Exam Seals: %d" % seals:
		failures.append("%s seals label: %s" % [preset, seals_text])
	if screen.get_node("Root/MeterHint").text != hint:
		failures.append("%s hint: %s" % [preset, screen.get_node("Root/MeterHint").text])
	var back_btn := screen.get_node_or_null("Root/Back") as Button
	if back_btn == null or back_btn.text != tr("ui.back"):
		failures.append("%s missing translated Back button" % preset)
	else:
		var returned := [false]
		screen.set_return_action(func() -> void: returned[0] = true)
		back_btn.emit_signal("pressed")
		if not bool(returned[0]):
			failures.append("%s Back button did not fire return action" % preset)
	var state: Dictionary = screen.gallery_state()
	var slots: Array = (
		JSON.parse_string(FileAccess.get_file_as_string(CampScript.SLOT_DATA_PATH))["slots"]
	)
	if slots.is_empty() or state.size() != slots.size():
		failures.append("Expected one tile per data slot")
	var grid := screen.get_node("Root/GalleryScroll/Gallery")
	for slot in slots:
		var id := str(slot["id"])
		var tile := grid.get_node_or_null(id.replace(":", "_")) as Button
		if tile == null:
			failures.append("Missing tile " + id)
			continue
		if tile.get_meta("fallback_manifest_id") != slot["t1_fallback"]["manifest_id"]:
			failures.append("Wrong fallback for " + id)
		if not tile.text.contains(tr("ui.annex.slot_fallback")) or tile.text.contains("ui.annex."):
			failures.append("Missing translated tile or fallback for " + id)
	if state.get("scene:charlotte_scarlett:t2_touch") != (level >= 2):
		failures.append("Unexpected pair/room lock for " + preset)
	if state.get("scene:charlotte_scarlett:t4_duet") != false:
		failures.append("Missing quest should lock the duet")
	if preset == "maxed":
		var earned := profile.duplicate(true)
		earned["meta_unlocks"].append("quest:thalassa_duo")
		screen.show_profile(earned)
		if not screen.gallery_state()["scene:charlotte_scarlett:t4_duet"]:
			failures.append("Duet should unlock with its quest, room and pair level")
		var triad: Dictionary = (
			slots
			. filter(
				func(slot: Dictionary) -> bool: return slot["id"] == "scene:triad_c_s_sab:consent"
			)[0]
			. duplicate(true)
		)
		var keys := ["room:parlour:l3", "decor:hearth_table"]
		var bonds := {"charlotte_scarlett": 3, "scarlett_sabine": 3, "charlotte_sabine": 2}
		if CampScript.slot_unlocked(triad, {"parlour": 3}, keys, bonds):
			failures.append("Triad should require every pair")
		bonds["charlotte_sabine"] = 3
		if CampScript.slot_unlocked(triad, {"parlour": 2}, keys, bonds):
			failures.append("Triad should require wing level 3")
		for available in [false, true]:
			triad["t2_optional"]["available"] = available
			if not CampScript.slot_unlocked(triad, {"parlour": 3}, keys, bonds):
				failures.append("Optional overlay availability affected unlock")
	screen.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("annex_camp_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		printerr("annex_camp_smoke FAIL: %s" % failure)
	quit(1)
