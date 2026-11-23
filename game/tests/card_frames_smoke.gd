extends SceneTree

## Headless smoke test for 9-slice card-frame borders by rarity and fallback (T170).

const CardFramesHelper := preload("res://scripts/ui/card_frames.gd")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_all_frames_load(failures)
	_assert_missing_frame_fallback(failures)
	_assert_card_frame_rarities(failures)
	_assert_card_browser_frames(failures)
	_finish(failures)


func _assert_all_frames_load(failures: Array[String]) -> void:
	CardFramesHelper.clear_cache()
	for frame_id in CardFramesHelper.ALL_IDS:
		var tex := CardFramesHelper.load_frame(frame_id)
		if tex == null:
			failures.append("rarity frame did not load: %s" % frame_id)
			continue
		if tex.get_width() != 250 or tex.get_height() != 400:
			failures.append(
				(
					"rarity frame expected 250x400, got %dx%d: %s"
					% [tex.get_width(), tex.get_height(), frame_id]
				)
			)


func _assert_missing_frame_fallback(failures: Array[String]) -> void:
	var patch := NinePatchRect.new()
	patch.visible = true
	var loaded := CardFramesHelper.apply_to(
		patch, CardFramesHelper.FRAME_PREFIX + "card_does_not_exist"
	)
	if loaded:
		failures.append("missing frame unexpectedly returned true")
	if patch.visible or patch.texture != null:
		failures.append("missing frame did not clear and hide NinePatchRect")
	patch.free()


func _assert_card_frame_rarities(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_frame.tscn")
	if packed == null:
		failures.append("card frame scene did not load")
		return
	var frame: Button = packed.instantiate()
	root.add_child(frame)
	var patch := frame.get_node("RarityFrame") as NinePatchRect
	if patch == null:
		failures.append("RarityFrame NinePatchRect missing from card_frame.tscn")
		frame.free()
		return

	var cases := [
		{"card": {"id": "strike", "cost": 1, "rarity": "common"}, "id": CardFramesHelper.COMMON},
		{
			"card": {"id": "tease", "cost": 1, "rarity": "uncommon"},
			"id": CardFramesHelper.UNCOMMON,
		},
		{"card": {"id": "advance", "cost": 2, "rarity": "rare"}, "id": CardFramesHelper.RARE},
	]
	for entry in cases:
		var card: Dictionary = entry["card"]
		var expected_id: String = entry["id"]
		frame.bind(card, true, 0)
		if not patch.visible or patch.texture != CardFramesHelper.load_frame(expected_id):
			failures.append("card_frame did not apply %s for %s" % [expected_id, card["id"]])
		if (
			patch.patch_margin_left != CardFramesHelper.PATCH_MARGIN_LEFT
			or patch.patch_margin_top != CardFramesHelper.PATCH_MARGIN_TOP
			or patch.patch_margin_right != CardFramesHelper.PATCH_MARGIN_RIGHT
			or patch.patch_margin_bottom != CardFramesHelper.PATCH_MARGIN_BOTTOM
		):
			failures.append("9-slice patch margins unexpected on %s" % expected_id)
		if patch.draw_center:
			failures.append("RarityFrame draw_center should be false for transparent cutout")

	# Derived rarity when no explicit rarity field is present:
	frame.bind({"id": "strike", "cost": 1}, true, 0)
	if frame.card_rarity() != "common" or not frame.has_rarity_frame():
		failures.append("shared primitive strike did not default to common frame")
	frame.bind({"id": "tease", "cost": 1}, true, 0)
	if frame.card_rarity() != "uncommon" or not frame.has_rarity_frame():
		failures.append("allure hook tease did not default to uncommon frame")
	var stance_card := {
		"id": "test_stance",
		"cost": 1,
		"faces":
		{
			"composure": {"cost": 1, "text": "Composure", "effects": []},
			"abandon": {"cost": 1, "text": "Abandon", "effects": []},
		},
	}
	frame.bind(stance_card, true, 0)
	if frame.card_rarity() != "rare" or not frame.has_rarity_frame():
		failures.append("two-faced stance card did not default to rare frame")

	# Unknown rarity falls back cleanly to StyleBoxFlat without hiding card text/borders.
	frame.bind({"id": "strike", "cost": 1, "rarity": "mythic"}, true, 0)
	if patch.visible or patch.texture != null or frame.has_rarity_frame():
		failures.append("unknown rarity did not fall back cleanly to hidden RarityFrame")
	if frame.get_theme_stylebox("normal") as StyleBoxFlat == null:
		failures.append("fallback StyleBoxFlat border missing on card_frame")
	if (frame.get_node("Layout/Top/Title") as Label).text != tr("card.strike"):
		failures.append("card title translation key broken after fallback bind")
	frame.free()


func _assert_card_browser_frames(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_browser.tscn")
	if packed == null:
		failures.append("card browser scene did not load")
		return
	var browser := packed.instantiate()
	root.add_child(browser)
	if not browser.is_node_ready():
		browser._ready()
	if browser.visible_ids().size() != 20:
		failures.append("card browser expected 20 cards, got %d" % browser.visible_ids().size())
	browser.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("card_frames_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
