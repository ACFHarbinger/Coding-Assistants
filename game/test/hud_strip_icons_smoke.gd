extends SceneTree

## Headless smoke test: hud_strip shows HudIcons beside HP, block, energy and stance, and
## keeps readable text (with the old prefix) when an icon is missing.

const HudIcons := preload("res://scripts/ui/hud_icons.gd")
const STATE := {
	"player_hp": 31,
	"player_hp_max": 40,
	"block": 7,
	"energy": 3,
	"stance": 0,
	"allure": 4,
	"allure_band": 1,
}


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	GameI18n.install_csv()
	var packed: PackedScene = load("res://scenes/ui/hud_strip.tscn")
	var hud := packed.instantiate()
	root.add_child(hud)
	hud.bind(STATE)
	_check_row(failures, hud, "Hp", "HpIcon", "31/40", true)
	_check_row(failures, hud, "Block", "BlockIcon", "7", true)
	_check_row(failures, hud, "Energy", "EnergyIcon", "3", true)
	var row := hud.get_node("Layout/Row")
	if row.get_node("HpIcon").get_index() + 1 != row.get_node("Hp").get_index():
		failures.append("hp icon is not directly before the label")
	if not str(hud.get_node("Layout/Allure").text).contains("4"):
		failures.append("allure text lost its number")
	# Rebinding must not duplicate icons.
	hud.bind(STATE)
	var count := 0
	for child in row.get_children():
		if child.name == "HpIcon":
			count += 1
	if count != 1:
		failures.append("rebind duplicated the hp icon (%d)" % count)
	# Stance icon only while the stance mode is on, and the name is always readable.
	hud.bind(STATE)
	var stance_label := hud.get_node("Layout/Row/Stance") as Label
	var stance_icon := hud.get_node("Layout/Row/StanceIcon") as TextureRect
	if stance_icon.visible != stance_label.visible:
		failures.append("stance icon visibility differs from its label")
	if not stance_label.text.contains(tr("battle.stance.composure")):
		failures.append("stance text lost its name: '%s'" % stance_label.text)
	# Missing icon: hide the rect and restore the text prefix.
	_force_missing(hud, failures)
	hud.free()
	_finish(failures)


func _check_row(
	failures: Array[String], hud: Node, label_name: String, icon_name: String, number: String, expect_icon: bool
) -> void:
	var label := hud.get_node("Layout/Row/%s" % label_name) as Label
	var icon := hud.get_node("Layout/Row/%s" % icon_name) as TextureRect
	if icon.visible != expect_icon or (expect_icon and icon.texture == null):
		failures.append("%s: icon state wrong" % icon_name)
	if expect_icon and label.text != number:
		failures.append("%s text with icon: '%s'" % [label_name, label.text])
	if not label.text.contains(number):
		failures.append("%s text lost the number: '%s'" % [label_name, label.text])


## Simulates a missing PNG through the helper the HUD uses.
func _force_missing(hud: Node, failures: Array[String]) -> void:
	var label := hud.get_node("Layout/Row/Hp") as Label
	var rect := hud.get_node("Layout/Row/HpIcon") as TextureRect
	var has_icon: bool = hud.IconsHelper.apply_to(rect, "ui.icon.does_not_exist")
	hud._set_with_icon(label, "HpIcon", "ui.icon.does_not_exist", tr("battle.hp"), "31/40")
	if has_icon or rect.visible or not label.text.contains(tr("battle.hp")) or not label.text.contains("31/40"):
		failures.append("missing icon fallback broken: '%s'" % label.text)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("hud_strip_icons_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
