extends SceneTree

## Headless smoke test for map_node.tscn (T188 map icons) and relic_strip.tscn (T192 relics) (T200).

const MapIconsHelper := preload("res://scripts/map/map_icons.gd")
const RelicIconsHelper := preload("res://scripts/ui/relic_icons.gd")
const MapNodeScene := preload("res://scenes/map/map_node.tscn")
const RelicStripScene := preload("res://scenes/ui/relic_strip.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_assert_all_map_icons_load(failures)
	_assert_map_node_scene(failures)
	_assert_all_relic_icons_load(failures)
	_assert_relic_strip_scene(failures)
	_finish(failures)


func _assert_all_map_icons_load(failures: Array[String]) -> void:
	MapIconsHelper.clear_cache()
	for kind in MapIconsHelper.ALL_KINDS:
		var tex := MapIconsHelper.load_icon(kind)
		if tex == null:
			failures.append("map icon did not load: %s" % kind)
		elif tex.get_width() != 128 or tex.get_height() != 128:
			failures.append(
				(
					"map icon expected 128x128, got %dx%d: %s"
					% [tex.get_width(), tex.get_height(), kind]
				)
			)


func _assert_map_node_scene(failures: Array[String]) -> void:
	var node: Button = MapNodeScene.instantiate()
	root.add_child(node)
	var fired := {"id": "", "kind": ""}
	node.node_selected.connect(
		func(id: String, kind: String) -> void:
			fired["id"] = id
			fired["kind"] = kind
	)

	for kind in MapIconsHelper.ALL_KINDS:
		var ok: bool = node.bind(kind, "node_" + kind, "available")
		if not ok or not node.has_icon():
			failures.append("map_node did not bind icon for kind '%s'" % kind)
		if node.disabled:
			failures.append("available map_node should not be disabled for '%s'" % kind)

	# State transitions and press signal.
	node.bind("boss", "act1_boss", "current")
	node.pressed.emit()
	if fired["id"] != "act1_boss" or fired["kind"] != "boss":
		failures.append("map_node node_selected signal unexpected: %s" % str(fired))

	node.bind("elite", "act1_elite", "locked")
	if not node.disabled or node.get_node_state() != "locked":
		failures.append("locked map_node should be disabled")

	# Missing kind falls back cleanly (hides icon, keeps label).
	var missing_ok: bool = node.bind("unknown_room", "x", "available")
	var icon_rect := node.get_node("Layout/Icon") as TextureRect
	var label := node.get_node("Layout/KindLabel") as Label
	if missing_ok or node.has_icon() or icon_rect.visible:
		failures.append("unknown map kind did not hide Icon cleanly")
	if label == null or label.text.is_empty():
		failures.append("unknown map kind lost fallback KindLabel text")
	node.free()


func _assert_all_relic_icons_load(failures: Array[String]) -> void:
	RelicIconsHelper.clear_cache()
	for kind in RelicIconsHelper.ALL_KINDS:
		var tex := RelicIconsHelper.load_icon(kind)
		if tex == null:
			failures.append("relic icon did not load: %s" % kind)
		elif tex.get_width() != 128 or tex.get_height() != 128:
			failures.append(
				(
					"relic icon expected 128x128, got %dx%d: %s"
					% [tex.get_width(), tex.get_height(), kind]
				)
			)


func _assert_relic_strip_scene(failures: Array[String]) -> void:
	var strip: PanelContainer = RelicStripScene.instantiate()
	root.add_child(strip)

	# Populate all 6 relics (mixing string IDs and dicts).
	var input_relics: Array = [
		"energy_bank",
		{"id": "allure_charm", "name": "Allure Charm"},
		"climax_surge",
		"stance_core",
		"gold_cache",
		"vigor_heart",
	]
	var count: int = strip.set_relics(input_relics)
	if count != 6 or strip.loaded_icon_count() != 6 or not strip.visible:
		failures.append(
			(
				"relic_strip expected 6/6 loaded relics, got count=%d loaded=%d visible=%s"
				% [count, strip.loaded_icon_count(), str(strip.visible)]
			)
		)

	# Missing relic falls back to text label without crashing.
	var fb_count: int = strip.set_relics([{"id": "mystery_relic", "name": "Mystery Relic"}])
	if fb_count != 1 or strip.loaded_icon_count() != 0:
		failures.append("relic_strip missing relic count unexpected")
	var slots := strip.get_node("Slots") as HBoxContainer
	var fb_slot := slots.get_child(0)
	var fb_icon := fb_slot.get_node("Icon") as TextureRect
	var fb_label := fb_slot.get_node("Fallback") as Label
	if fb_icon.visible or fb_label == null or fb_label.text != "Mystery Relic":
		failures.append("relic_strip missing relic fallback unexpected")

	# Empty list hides strip cleanly.
	strip.set_relics([])
	if strip.visible or strip.relic_count() != 0:
		failures.append("empty relic_strip did not hide cleanly")
	strip.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("map_and_relics_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
