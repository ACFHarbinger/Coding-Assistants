extends SceneTree

## Headless smoke test: stance and allure rails carry a face icon beside the label and keep
## their text, marks and tick contracts.

const HudIcons := preload("res://scripts/ui/hud_icons.gd")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	GameI18n.install_csv()
	var stance_rail: Control = (load("res://scenes/ui/stance_rail.tscn") as PackedScene).instantiate()
	root.add_child(stance_rail)
	stance_rail.bind({"stance": 0})
	var stance_label := stance_rail.get_node("Layout/Stance") as Label
	var stance_icon := stance_label.get_node("StanceIcon") as TextureRect
	if not stance_icon.visible or stance_icon.texture != HudIcons.texture(HudIcons.FACE_COMPOSURE):
		failures.append("composure stance icon wrong")
	if not stance_label.text.contains(tr("battle.stance.composure")):
		failures.append("stance text lost: '%s'" % stance_label.text)
	stance_rail.bind({"stance": 1})
	if stance_icon.texture != HudIcons.texture(HudIcons.FACE_ABANDON):
		failures.append("abandon stance icon wrong")
	if stance_label.get_child_count() != 1:
		failures.append("stance icon duplicated")
	if stance_rail.get_node("Layout/ComposureTick/Mark") == null:
		failures.append("stance tick mark missing")
	stance_rail.free()

	var rail: Control = (load("res://scenes/ui/allure_rail.tscn") as PackedScene).instantiate()
	root.add_child(rail)
	var expected := [HudIcons.FACE_COMPOSURE, HudIcons.FACE_NEUTRAL, HudIcons.FACE_ABANDON]
	for band in 3:
		rail.bind({"allure": 3, "allure_band": band, "climax_fired": false})
		var readout := rail.get_node("Layout/Readout") as Label
		var icon := readout.get_node("BandIcon") as TextureRect
		if not icon.visible or icon.texture != HudIcons.texture(expected[band]):
			failures.append("band %d icon wrong" % band)
		if not readout.text.contains("3"):
			failures.append("allure readout lost its number: '%s'" % readout.text)
	if rail.get_node("Layout/Readout").get_child_count() != 1:
		failures.append("band icon duplicated")
	if rail.get_node("Layout/Ticks").get_child_count() != 11:
		failures.append("allure ticks changed")
	rail.free()
	if failures.is_empty():
		print("rails_icons_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
