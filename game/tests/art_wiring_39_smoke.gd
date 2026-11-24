extends SceneTree

## Headless smoke test for Issue #39 art wiring:
## - Card back (ui.card.back) on card_frame face-down toggle & pile_viewer Draw column
## - All 4 rarity pips (ui.pip.rarity_{common,uncommon,rare,legendary}) on card_frame
## - All 12 relic icons + JSON relic catalog wired into relic_strip
## - Act 1 map JSON wired into run_map.tscn (map_node icons + route_lines + relic_strip)

const CardFramesHelper := preload("res://scripts/ui/card_frames.gd")
const RelicIconsHelper := preload("res://scripts/ui/relic_icons.gd")
const RelicCatalogHelper := preload("res://scripts/ui/relic_catalog.gd")
const MapDataHelper := preload("res://scripts/map/map_data.gd")
const CardFrameScene := preload("res://scenes/ui/card_frame.tscn")
const PileViewerScript := preload("res://scripts/ui/pile_viewer.gd")
const RelicStripScene := preload("res://scenes/ui/relic_strip.tscn")
const RunMapScene := preload("res://scenes/map/run_map.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_card_back_and_rarity_pips(failures)
	_assert_pile_viewer_card_back(failures)
	_assert_relic_catalog_and_strip(failures)
	_assert_run_map_data(failures)
	_finish(failures)


func _assert_card_back_and_rarity_pips(failures: Array[String]) -> void:
	CardFramesHelper.clear_cache()
	var back_tex := CardFramesHelper.load_card_back()
	if back_tex == null:
		failures.append("ui.card.back did not load")
	elif back_tex.get_width() != 250 or back_tex.get_height() != 400:
		failures.append(
			"ui.card.back expected 250x400, got %dx%d" % [back_tex.get_width(), back_tex.get_height()]
		)

	for pip_id in CardFramesHelper.ALL_PIP_IDS:
		var pip_tex := CardFramesHelper.load_rarity_pip(pip_id)
		if pip_tex == null:
			failures.append("rarity pip did not load: %s" % pip_id)

	var frame: Button = CardFrameScene.instantiate()
	root.add_child(frame)
	for rarity in ["common", "uncommon", "rare", "legendary"]:
		frame.bind({"id": "strike", "cost": 1, "rarity": rarity}, true, 0)
		if not frame.has_rarity_pip():
			failures.append("card_frame missing visible RarityPip for rarity '%s'" % rarity)
	# Unknown rarity hides pip cleanly.
	frame.bind({"id": "strike", "cost": 1, "rarity": "mythic"}, true, 0)
	if frame.has_rarity_pip():
		failures.append("unknown rarity did not hide RarityPip")

	# Face-down card back toggle hides Layout and displays CardBack, then restores cleanly.
	frame.bind({"id": "strike", "cost": 1, "rarity": "rare"}, true, 0)
	frame.set_face_down(true)
	if not frame.is_face_down() or not frame.has_card_back():
		failures.append("card_frame set_face_down(true) did not show CardBack")
	if (frame.get_node("Layout") as Control).visible:
		failures.append("card_frame Layout stayed visible while face_down")
	frame.set_face_down(false)
	if frame.is_face_down() or frame.has_card_back():
		failures.append("card_frame set_face_down(false) did not hide CardBack")
	if not (frame.get_node("Layout") as Control).visible or not frame.has_rarity_frame():
		failures.append("card_frame did not restore Layout and RarityFrame on face-up")
	frame.free()


func _assert_pile_viewer_card_back(failures: Array[String]) -> void:
	var viewer: Control = PileViewerScript.new()
	root.add_child(viewer)
	viewer.bind([{"id": "strike"}], [], [])
	var preview := viewer.get_node_or_null("Panel/Box/Columns/Draw/Header/CardBackPreview") as TextureRect
	if preview == null or not preview.visible or preview.texture == null:
		failures.append("pile_viewer Draw column missing visible CardBackPreview")
	if viewer.column_count("Draw") != 1:
		failures.append("pile_viewer Draw count unexpected: %d" % viewer.column_count("Draw"))
	viewer.free()


func _assert_relic_catalog_and_strip(failures: Array[String]) -> void:
	RelicCatalogHelper.clear_cache()
	RelicIconsHelper.clear_cache()
	var all_rows := RelicCatalogHelper.all_relics()
	if all_rows.size() != 12:
		failures.append("expected 12 relics in relics.json, got %d" % all_rows.size())
	var strip: PanelContainer = RelicStripScene.instantiate()
	root.add_child(strip)
	var loaded_all: int = strip.load_all_catalog_relics()
	if loaded_all != 12 or strip.loaded_icon_count() != 12:
		failures.append(
			"relic_strip expected 12/12 catalog relics loaded, got %d/%d"
			% [strip.loaded_icon_count(), loaded_all]
		)
	var slots := strip.get_node("Slots") as HBoxContainer
	if slots.get_child_count() > 0:
		var first_tip := (slots.get_child(0) as Control).tooltip_text
		if not first_tip.contains("—"):
			failures.append("relic_strip catalog tooltip missing summary: %s" % first_tip)

	var stage1_count: int = strip.load_run_relics("stage_1_run")
	if stage1_count < 3 or strip.loaded_icon_count() != stage1_count:
		failures.append("stage_1_run relics did not load cleanly: %d" % stage1_count)
	strip.free()


func _assert_run_map_data(failures: Array[String]) -> void:
	var data := MapDataHelper.load_map()
	if data.is_empty():
		failures.append("act_1_map.json did not load")
		return
	var map_ui: Control = RunMapScene.instantiate()
	root.add_child(map_ui)
	var count: int = map_ui.bind_map(data)
	if count != 8:
		failures.append("run_map expected 8 nodes, got %d" % count)
	if map_ui.loaded_node_icon_count() != 8:
		failures.append(
			"run_map expected 8/8 loaded node icons, got %d" % map_ui.loaded_node_icon_count()
		)
	if map_ui.drawable_edge_count() != 10:
		failures.append("run_map expected 10 drawable edges, got %d" % map_ui.drawable_edge_count())
	var strip: PanelContainer = map_ui.get_relic_strip()
	if strip == null or strip.relic_count() < 3:
		failures.append("run_map did not hydrate RelicStrip for stage_1_run")

	var chosen := {"id": "", "kind": ""}
	map_ui.node_chosen.connect(
		func(nid: String, kind: String) -> void:
			chosen["id"] = nid
			chosen["kind"] = kind
	)
	var elite: Button = map_ui.get_node_view("n2_elite")
	if elite == null or elite.disabled:
		failures.append("n2_elite should be available and clickable")
	else:
		elite.pressed.emit()
		if chosen["id"] != "n2_elite" or chosen["kind"] != "elite":
			failures.append("run_map node_chosen unexpected: %s" % str(chosen))
		if elite.get_node_state() != "current":
			failures.append("n2_elite did not transition to current")
		var prev: Button = map_ui.get_node_view("n1_event")
		if prev == null or prev.get_node_state() != "visited":
			failures.append("n1_event did not transition to visited")
		var next_rest: Button = map_ui.get_node_view("n3_rest")
		if next_rest == null or next_rest.get_node_state() != "available":
			failures.append("n3_rest did not unlock to available")
	map_ui.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("art_wiring_39_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
