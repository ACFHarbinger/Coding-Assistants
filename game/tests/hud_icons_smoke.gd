extends SceneTree

## Headless smoke test for the HUD icon helper (additive, not wired into scenes yet).

const HudIcons := preload("res://scripts/ui/hud_icons.gd")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	for icon_id in HudIcons.ALL_IDS:
		var tex := HudIcons.texture(icon_id)
		if tex == null or tex.get_width() <= 0:
			failures.append("hud icon did not load: %s" % icon_id)
	if HudIcons.stance_icon_id(0) != HudIcons.FACE_COMPOSURE or HudIcons.stance_icon_id(1) != HudIcons.FACE_ABANDON:
		failures.append("stance_icon_id mapping broken")
	if HudIcons.band_icon_id(1) != HudIcons.FACE_NEUTRAL or HudIcons.band_icon_id(2) != HudIcons.FACE_ABANDON:
		failures.append("band_icon_id mapping broken")
	var chip := HudIcons.make_chip(HudIcons.HP, "20/40", "HP")
	var icon_rect := chip.get_node("Icon") as TextureRect
	var label := chip.get_node("Value") as Label
	if not icon_rect.visible or icon_rect.texture == null:
		failures.append("hp chip icon missing")
	if label.text != "20/40":
		failures.append("hp chip text with icon: '%s'" % label.text)
	HudIcons.update_chip(chip, "18/40", "HP")
	if label.text != "18/40":
		failures.append("update_chip text: '%s'" % label.text)
	var missing := HudIcons.make_chip("ui.icon.does_not_exist", "3", "Energy")
	if (missing.get_node("Icon") as TextureRect).visible:
		failures.append("missing icon should hide TextureRect")
	if (missing.get_node("Value") as Label).text != "Energy 3":
		failures.append("missing icon text fallback: '%s'" % (missing.get_node("Value") as Label).text)
	chip.free()
	missing.free()
	_finish(failures)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("hud_icons_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
