extends SceneTree

## Headless smoke test for ui.icon.* keyword chips wired into card_frame (T190).

const IconsHelper := preload("res://scripts/ui/icons.gd")
const KeywordChipsHelper := preload("res://scripts/ui/keyword_chips.gd")
const CardFrameScene := preload("res://scenes/ui/card_frame.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_all_keyword_icons_load(failures)
	_assert_card_frame_keyword_chips(failures)
	_assert_empty_and_fallback_chips(failures)
	_assert_card_browser_chips(failures)
	_finish(failures)


func _assert_all_keyword_icons_load(failures: Array[String]) -> void:
	IconsHelper.clear_cache()
	var keywords := [
		"damage",
		"block",
		"draw",
		"allure",
		"energy",
		"heal",
		"discard",
		"remove_block",
		"flip_stance",
		"focus_next_attack",
		"gain_energy_next_turn",
		"weak",
		"buff",
		"retain",
		"exhaust",
	]
	for kw in keywords:
		var icon_id := KeywordChipsHelper.icon_id_for_keyword(kw)
		var tex := IconsHelper.load_icon(icon_id)
		if tex == null:
			failures.append("keyword icon did not load for '%s' (%s)" % [kw, icon_id])
		elif tex.get_width() <= 0 or tex.get_height() <= 0:
			failures.append("keyword icon has non-positive size: %s" % icon_id)


func _assert_card_frame_keyword_chips(failures: Array[String]) -> void:
	var frame: Button = CardFrameScene.instantiate()
	root.add_child(frame)
	var chips_row := frame.get_node("Layout/KeywordChips") as HBoxContainer
	if chips_row == null:
		failures.append("Layout/KeywordChips container missing from card_frame.tscn")
		frame.free()
		return

	# Shared combat primitives: strike (damage 6), block (block 5), draw (draw 2).
	var strike := CardCatalogView.load_card("strike")
	frame.bind(strike, true, 0)
	var strike_ids: PackedStringArray = frame.keyword_chip_ids()
	if (
		not chips_row.visible
		or not strike_ids.has(KeywordChipsHelper.icon_id_for_keyword("damage"))
	):
		failures.append("strike did not render damage keyword chip: %s" % str(strike_ids))
	var first_chip := chips_row.get_child(0)
	var first_icon := first_chip.get_node("Icon") as TextureRect
	var first_val := first_chip.get_node("Value") as Label
	if first_icon == null or not first_icon.visible or first_icon.texture == null:
		failures.append("strike damage chip icon missing texture")
	if first_val == null or first_val.text != "6":
		failures.append("strike damage chip value expected '6', got '%s'" % str(first_val))

	var block_card := CardCatalogView.load_card("block")
	frame.bind(block_card, true, 0)
	if not frame.keyword_chip_ids().has(KeywordChipsHelper.icon_id_for_keyword("block")):
		failures.append("block card did not render block keyword chip")

	var draw_card := CardCatalogView.load_card("draw")
	frame.bind(draw_card, true, 0)
	if not frame.keyword_chip_ids().has(KeywordChipsHelper.icon_id_for_keyword("draw")):
		failures.append("draw card did not render draw keyword chip")

	# Two-faced stance card switches keyword chips per active face.
	var two_faced := {
		"id": "anchor",
		"cost": 1,
		"faces":
		{
			"composure":
			{
				"cost": 1,
				"retain": true,
				"text": "Gain 5 block. Retain.",
				"effects": [{"type": "block", "target": "self", "amount": 5}],
			},
			"abandon":
			{
				"cost": 1,
				"retain": false,
				"text": "Deal 5. Flip.",
				"effects":
				[
					{"type": "damage", "target": "single_enemy", "amount": 5},
					{"type": "flip_stance", "stance": "composure"},
				],
			},
		},
	}
	frame.bind(two_faced, true, 0)
	var comp_ids: PackedStringArray = frame.keyword_chip_ids()
	if (
		not comp_ids.has(KeywordChipsHelper.icon_id_for_keyword("block"))
		or not comp_ids.has(KeywordChipsHelper.icon_id_for_keyword("retain"))
	):
		failures.append("composure face expected block+retain chips, got %s" % str(comp_ids))
	frame.bind(two_faced, true, 1)
	var aban_ids: PackedStringArray = frame.keyword_chip_ids()
	if (
		not aban_ids.has(KeywordChipsHelper.icon_id_for_keyword("damage"))
		or not aban_ids.has(KeywordChipsHelper.icon_id_for_keyword("flip_stance"))
	):
		failures.append("abandon face expected damage+stance_flip chips, got %s" % str(aban_ids))
	frame.free()


func _assert_empty_and_fallback_chips(failures: Array[String]) -> void:
	var frame: Button = CardFrameScene.instantiate()
	root.add_child(frame)
	var chips_row := frame.get_node("Layout/KeywordChips") as HBoxContainer

	# Card with no keyword effects hides the row cleanly.
	frame.bind({"id": "strike", "cost": 1, "effects": []}, true, 0)
	if chips_row.visible or chips_row.get_child_count() != 0:
		failures.append("empty-effects card did not hide KeywordChips row")

	# Unknown keyword falls back cleanly to text-only chip without crashing.
	frame.bind({"id": "strike", "cost": 1, "keywords": ["unknown_missing_kw"]}, true, 0)
	if not chips_row.visible or chips_row.get_child_count() != 1:
		failures.append("fallback keyword chip was not created")
	else:
		var fb := chips_row.get_child(0)
		var fb_icon := fb.get_node("Icon") as TextureRect
		var fb_val := fb.get_node("Value") as Label
		if fb_icon.visible or fb_icon.texture != null:
			failures.append("missing keyword icon did not hide Icon TextureRect")
		if fb_val == null or fb_val.text != "unknown_missing_kw":
			failures.append("missing keyword fallback label unexpected")
	frame.free()


func _assert_card_browser_chips(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_browser.tscn")
	if packed == null:
		failures.append("card_browser.tscn did not load")
		return
	var browser := packed.instantiate()
	root.add_child(browser)
	if not browser.is_node_ready():
		browser._ready()
	if browser.visible_ids().size() != 20:
		failures.append("card_browser expected 20 cards, got %d" % browser.visible_ids().size())
	var preview := browser.get_node("Root/Body/Inspector/Preview") as Button
	if preview == null or preview.keyword_chip_ids().is_empty():
		failures.append("card_browser inspector preview card has no keyword chips")
	browser.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("keyword_chips_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
