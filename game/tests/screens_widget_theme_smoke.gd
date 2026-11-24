extends SceneTree

## Headless smoke test: result panel, settings screen and first-run notice use
## the cel widget theme and keep their node names and translated text.

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const SCENES := {
	"res://scenes/ui/result_panel.tscn": ["Scrim", "Outcome", "Encounter"],
	"res://scenes/ui/settings.tscn": ["Root/Header/Back", "Root/Header/Title", "Root/Pages"],
	"res://scenes/ui/first_run_notice.tscn": ["Root/Title", "Root/Age", "Root/Actions/Confirm"],
}


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	for path in SCENES:
		var packed: PackedScene = load(path)
		if packed == null:
			failures.append("%s did not load" % path)
			continue
		var scene := packed.instantiate() as Control
		root.add_child(scene)
		if scene.theme == null or scene.theme.resource_path != WidgetThemeHelper.THEME_PATH:
			failures.append("%s does not use rogue_play_widgets.tres" % path)
		else:
			var normal := scene.theme.get_stylebox("normal", "Button") as StyleBoxTexture
			if normal == null or normal.texture == null:
				failures.append("%s widget theme Button/normal not hydrated" % path)
		for node_path in SCENES[path]:
			if scene.get_node_or_null(node_path) == null:
				failures.append("%s lost node %s" % [path, node_path])
		if path.ends_with("first_run_notice.tscn"):
			var confirm := scene.get_node("Root/Actions/Confirm") as Button
			if confirm.text.is_empty() or confirm.text == "ui.first_run.confirm":
				failures.append("first_run_notice Confirm text not translated")
		scene.free()
	_finish(failures)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("screens_widget_theme_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
