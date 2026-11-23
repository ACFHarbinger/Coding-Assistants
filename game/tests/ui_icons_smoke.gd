extends SceneTree

## Headless smoke test for UI icon loading and card browser / card frame wiring (T153).

const IconsHelper := preload("res://scripts/ui/icons.gd")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_all_icons_load(failures)
	_assert_missing_icon_fallback(failures)
	_assert_card_browser_icons(failures)
	_assert_card_frame_icons(failures)
	_finish(failures)


func _assert_all_icons_load(failures: Array[String]) -> void:
	IconsHelper.clear_cache()
	for icon_id in IconsHelper.ALL_IDS:
		var tex := IconsHelper.load_icon(icon_id)
		if tex == null:
			failures.append("icon did not load: %s" % icon_id)
			continue
		if tex.get_width() <= 0 or tex.get_height() <= 0:
			failures.append(
				"icon has non-positive size %dx%d: %s" % [tex.get_width(), tex.get_height(), icon_id]
			)


func _assert_missing_icon_fallback(failures: Array[String]) -> void:
	var rect := TextureRect.new()
	rect.visible = true
	var loaded := IconsHelper.apply_to(rect, "ui.icon.missing_does_not_exist")
	if loaded:
		failures.append("missing icon unexpectedly returned true")
	if rect.visible or rect.texture != null:
		failures.append("missing icon did not clear and hide TextureRect")
	rect.free()


func _assert_card_browser_icons(failures: Array[String]) -> void:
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
	browser.focus_card("advance")
	var cost_icon := browser.get_node("Root/Body/Inspector/CostRow/Icon") as TextureRect
	if cost_icon == null or not cost_icon.visible or cost_icon.texture == null:
		failures.append("inspector cost icon missing on advance")
	var target_icon := browser.get_node("Root/Body/Inspector/TargetRow/Icon") as TextureRect
	if target_icon == null or not target_icon.visible or target_icon.texture == null:
		failures.append("inspector target icon missing on advance")
	if str(browser.inspector_cost_text()) != tr("ui.card_browser.cost") % 2:
		failures.append("inspector cost text broken: '%s'" % browser.inspector_cost_text())
	if str(browser.inspector_target_text()).find(tr("card.target.single_enemy")) < 0:
		failures.append("inspector target text broken: '%s'" % browser.inspector_target_text())
	browser.free()


func _assert_card_frame_icons(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_frame.tscn")
	if packed == null:
		failures.append("card frame scene did not load")
		return
	var frame: Button = packed.instantiate()
	root.add_child(frame)
	var two_faced := {
		"id": "test_stance",
		"cost": 1,
		"faces":
		{
			"composure":
			{
				"cost": 1,
				"text": "Composure face",
				"effects": [{"type": "damage", "amount": 5, "target": "all_enemies"}],
			},
			"abandon":
			{
				"cost": 1,
				"text": "Abandon face",
				"effects": [{"type": "flip_stance"}],
			},
		},
	}
	frame.bind(two_faced, true, 0)
	var cost_icon := frame.get_node("Layout/Top/CostIcon") as TextureRect
	var face_icon := frame.get_node("Layout/Top/FaceIcon") as TextureRect
	var flip_icon := frame.get_node("Layout/Top/FlipIcon") as TextureRect
	var target_icon := frame.get_node("Layout/Top/TargetIcon") as TextureRect
	if not cost_icon.visible or cost_icon.texture == null:
		failures.append("card frame cost icon missing")
	if not face_icon.visible or face_icon.texture != IconsHelper.load_icon(IconsHelper.FACE_COMPOSURE):
		failures.append("card frame composure face icon missing")
	if not flip_icon.visible or flip_icon.texture != IconsHelper.load_icon(IconsHelper.STANCE_FLIP):
		failures.append("card frame stance flip icon missing")
	if not target_icon.visible or target_icon.texture != IconsHelper.load_icon(IconsHelper.TARGET_ALL):
		failures.append("card frame target_all icon missing")
	frame.bind(two_faced, true, 1)
	if face_icon.texture != IconsHelper.load_icon(IconsHelper.FACE_ABANDON):
		failures.append("card frame abandon face icon did not switch")
	frame.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("ui_icons_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
