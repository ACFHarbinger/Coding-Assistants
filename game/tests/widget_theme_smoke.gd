extends SceneTree

## Headless smoke test for the 9-slice cel UI widget Theme and card_browser wiring (T180).

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_widget_theme_resource(failures)
	_assert_card_browser_uses_widget_theme(failures)
	_finish(failures)


func _assert_widget_theme_resource(failures: Array[String]) -> void:
	WidgetThemeHelper.clear_cache()
	var theme := WidgetThemeHelper.load_theme()
	if theme == null:
		failures.append("rogue_play_widgets.tres did not load as Theme")
		return

	var expected_slots := [
		{
			"type": "Button",
			"style": "normal",
			"w": 192,
			"h": 64,
			"margin": 20.0,
		},
		{
			"type": "Button",
			"style": "hover",
			"w": 192,
			"h": 64,
			"margin": 20.0,
		},
		{
			"type": "Button",
			"style": "pressed",
			"w": 192,
			"h": 64,
			"margin": 20.0,
		},
		{
			"type": "Button",
			"style": "disabled",
			"w": 192,
			"h": 64,
			"margin": 20.0,
		},
		{
			"type": "Panel",
			"style": "panel",
			"w": 256,
			"h": 256,
			"margin": 32.0,
		},
		{
			"type": "PanelContainer",
			"style": "panel",
			"w": 256,
			"h": 256,
			"margin": 32.0,
		},
		{
			"type": "TooltipPanel",
			"style": "panel",
			"w": 192,
			"h": 96,
			"margin": 16.0,
		},
	]
	for spec in expected_slots:
		var theme_type: String = spec["type"]
		var style_name: String = spec["style"]
		var box := theme.get_stylebox(style_name, theme_type) as StyleBoxTexture
		if box == null:
			failures.append("%s/%s is not a StyleBoxTexture" % [theme_type, style_name])
			continue
		if box.texture == null:
			failures.append("%s/%s has null texture" % [theme_type, style_name])
			continue
		var exp_w: int = spec["w"]
		var exp_h: int = spec["h"]
		if box.texture.get_width() != exp_w or box.texture.get_height() != exp_h:
			failures.append(
				(
					"%s/%s expected %dx%d, got %dx%d"
					% [
						theme_type,
						style_name,
						exp_w,
						exp_h,
						box.texture.get_width(),
						box.texture.get_height()
					]
				)
			)
		var margin: float = spec["margin"]
		if (
			absf(box.texture_margin_left - margin) > 0.01
			or absf(box.texture_margin_top - margin) > 0.01
			or absf(box.texture_margin_right - margin) > 0.01
			or absf(box.texture_margin_bottom - margin) > 0.01
		):
			(
				failures
				. append(
					(
						"%s/%s 9-slice margins expected %.1f, got %.1f/%.1f/%.1f/%.1f"
						% [
							theme_type,
							style_name,
							margin,
							box.texture_margin_left,
							box.texture_margin_top,
							box.texture_margin_right,
							box.texture_margin_bottom,
						]
					)
				)
			)

	var btn_normal := theme.get_stylebox("normal", "Button") as StyleBoxTexture
	var btn_hover := theme.get_stylebox("hover", "Button") as StyleBoxTexture
	var btn_pressed := theme.get_stylebox("pressed", "Button") as StyleBoxTexture
	if btn_normal != null and btn_hover != null and btn_pressed != null:
		if btn_normal.texture == btn_hover.texture or btn_normal.texture == btn_pressed.texture:
			failures.append("Button normal/hover/pressed states must use distinct textures")
	if theme.get_stylebox("focus", "Button") as StyleBoxFlat == null:
		failures.append("Button/focus StyleBoxFlat ring missing from widget theme")


func _assert_card_browser_uses_widget_theme(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_browser.tscn")
	if packed == null:
		failures.append("card_browser.tscn did not load")
		return
	var browser := packed.instantiate() as Control
	root.add_child(browser)
	if not browser.is_node_ready():
		browser._ready()
	if browser.theme == null or browser.theme.resource_path != WidgetThemeHelper.THEME_PATH:
		(
			failures
			. append(
				(
					"card_browser.tscn theme expected %s, got %s"
					% [
						WidgetThemeHelper.THEME_PATH,
						browser.theme.resource_path if browser.theme != null else "null",
					]
				)
			)
		)
	var back_btn := browser.get_node("Root/Header/Back") as Button
	if back_btn == null or not (back_btn.get_theme_stylebox("normal") is StyleBoxTexture):
		failures.append("card_browser Back button did not inherit StyleBoxTexture normal style")
	if back_btn != null and not (back_btn.get_theme_stylebox("hover") is StyleBoxTexture):
		failures.append("card_browser Back button did not inherit StyleBoxTexture hover style")
	if back_btn != null and not (back_btn.get_theme_stylebox("pressed") is StyleBoxTexture):
		failures.append("card_browser Back button did not inherit StyleBoxTexture pressed style")
	var frame_panel := browser.get_node("FramePanel") as Panel
	if frame_panel == null or not (frame_panel.get_theme_stylebox("panel") is StyleBoxTexture):
		failures.append("card_browser FramePanel did not inherit StyleBoxTexture panel style")
	if browser.visible_ids().size() != 20:
		failures.append("card_browser expected 20 cards, got %d" % browser.visible_ids().size())
	browser.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("widget_theme_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
