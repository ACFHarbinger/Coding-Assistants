extends SceneTree

const Settings := preload("res://scripts/ui/session_settings.gd")

var _settings_backup := PackedByteArray()
var _settings_existed := false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_backup_settings()
	_assert_allure_shapes(failures)
	_assert_stance_shapes(failures)
	_assert_reduced_motion(failures)
	await _assert_scales(failures)
	_finish(failures)


func _assert_allure_shapes(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/allure_rail.tscn")
	var rail := packed.instantiate()
	root.add_child(rail)
	rail.bind({"allure": 2, "allure_band": 0, "climax_fired": false})
	var ticks: Node = rail.get_node("Layout/Ticks")
	if ticks.get_child_count() < 11:
		failures.append("allure rail is missing ticks")
		rail.free()
		return
	var filled := str(ticks.get_child(2).get_node("Mark").text)
	var empty := str(ticks.get_child(3).get_node("Mark").text)
	if filled != tr("battle.tick.filled") or empty != tr("battle.tick.empty"):
		failures.append("allure ticks do not change shape with the meter")
	if filled == empty:
		failures.append("filled and empty allure ticks share a shape")
	var readout := str(rail.get_node("Layout/Readout").text)
	if not readout.contains(tr("battle.allure.band.mark.composure")):
		failures.append("composure band is missing its mark")
	if not readout.contains(tr("battle.allure.band.composure")):
		failures.append("composure band is missing its name")
	rail.bind({"allure": 9, "allure_band": 2, "climax_fired": false})
	readout = str(rail.get_node("Layout/Readout").text)
	if not readout.contains(tr("battle.allure.band.mark.abandon")):
		failures.append("abandon band is missing its mark")
	if str(ticks.get_child(9).get_node("Mark").text) != tr("battle.tick.filled"):
		failures.append("a filled abandon tick lost its shape")
	if str(ticks.get_child(10).get_node("Mark").text) != tr("battle.tick.empty"):
		failures.append("an empty allure tick lost its shape")
	rail.free()


func _assert_stance_shapes(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/stance_rail.tscn")
	var rail := packed.instantiate()
	root.add_child(rail)
	rail.bind({"stance": 0})
	var composure := str(rail.get_node("Layout/ComposureTick/Mark").text)
	var abandon := str(rail.get_node("Layout/AbandonTick/Mark").text)
	var composure_mark := tr("battle.stance.mark.composure")
	var abandon_mark := tr("battle.stance.mark.abandon")
	if composure != tr("battle.tick.active") % composure_mark:
		failures.append("active composure tick is missing its mark")
	if abandon != abandon_mark:
		failures.append("inactive abandon tick is missing its mark")
	if composure == abandon:
		failures.append("stance ticks rely on colour alone")
	var line := str(rail.get_node("Layout/Stance").text)
	if not line.contains(composure_mark) or not line.contains(tr("battle.stance.composure")):
		failures.append("stance readout dropped its composure label")
	rail.bind({"stance": 1})
	abandon = str(rail.get_node("Layout/AbandonTick/Mark").text)
	composure = str(rail.get_node("Layout/ComposureTick/Mark").text)
	if abandon != tr("battle.tick.active") % abandon_mark or composure != composure_mark:
		failures.append("abandon stance lost its shape mark")
	rail.free()


func _assert_reduced_motion(failures: Array[String]) -> void:
	Settings.set_reduced_motion(false)
	var packed: PackedScene = load("res://scenes/ui/settings.tscn")
	var settings := packed.instantiate()
	root.add_child(settings)
	if not settings.is_node_ready():
		settings._ready()
	settings._show_page("Gameplay")
	var toggle := settings.get_node("Root/Pages/Gameplay/ReducedMotion") as CheckButton
	if toggle == null:
		failures.append("reduced motion toggle is missing")
		settings.free()
		return
	if toggle.text != tr("ui.settings.reduced_motion"):
		failures.append("reduced motion label is missing")
	toggle.button_pressed = true
	if not Settings.is_reduced_motion():
		failures.append("reduced motion toggle did not enable the setting")
	Settings.load_persisted()
	if not Settings.is_reduced_motion():
		failures.append("reduced motion did not persist")
	settings._restore()
	if Settings.is_reduced_motion() or toggle.button_pressed:
		failures.append("restore defaults left reduced motion on")
	settings.free()


func _assert_scales(failures: Array[String]) -> void:
	var hosts: Array[Node] = []
	for path in [
		"res://scenes/battle/grey_box_fight.tscn",
		"res://scenes/ui/card_browser.tscn",
		"res://scenes/ui/settings.tscn",
	]:
		var packed: PackedScene = load(path)
		if packed == null:
			failures.append("scene did not load: %s" % path)
			continue
		var host := packed.instantiate()
		root.add_child(host)
		if not host.is_node_ready():
			host._ready()
		hosts.append(host)
	var offscreen: PackedStringArray = []
	for scale in [1.0, 1.25, 1.5]:
		root.content_scale_factor = scale
		await _settle()
		for key in _clip_keys(hosts):
			if key.ends_with(":overflow"):
				failures.append("text clips at %s: %s" % [str(scale), key])
			elif scale > 1.0 and key.ends_with(":offscreen"):
				offscreen.append("%s %s" % [str(scale), key])
	if not offscreen.is_empty():
		print("accessibility_smoke: BLOCKED scale crops the 1280x720 layout")
		for line in offscreen:
			print("  %s" % line)
	root.content_scale_factor = 1.0
	for host in hosts:
		host.free()


func _settle() -> void:
	await process_frame
	await process_frame


func _clip_keys(hosts: Array[Node]) -> PackedStringArray:
	var found := PackedStringArray()
	for host in hosts:
		_collect_clips(host, host, found)
	return found


func _collect_clips(host: Node, node: Node, found: PackedStringArray) -> void:
	if node is Control and not _designed_card_clip(node):
		var reason := _clip_reason(node as Control)
		if not reason.is_empty():
			var path := str(host.get_path_to(node))
			found.append("%s:%s:%s" % [host.name, path, reason])
	for child in node.get_children():
		_collect_clips(host, child, found)


func _designed_card_clip(node: Node) -> bool:
	var card_script: Script = load("res://scripts/ui/card_frame.gd")
	var current := node
	while current != null:
		if current.name == "CardFrame" or current.name == "Preview":
			return true
		if current.get_script() == card_script:
			return true
		current = current.get_parent()
	return false


func _clip_reason(control: Control) -> String:
	if not control.is_visible_in_tree() or control.size.x < 2.0 or control.size.y < 2.0:
		return ""
	var text := ""
	var clip_text := false
	var wraps := false
	if control is Label:
		var label := control as Label
		text = label.text
		clip_text = label.clip_text
		wraps = label.autowrap_mode != TextServer.AUTOWRAP_OFF
	elif control is Button:
		var button := control as Button
		text = button.text
		clip_text = (
			button.clip_text or button.text_overrun_behavior != TextServer.OVERRUN_NO_TRIMMING
		)
	else:
		return ""
	if text.is_empty():
		return ""
	var minimum := control.get_combined_minimum_size()
	var overflow := minimum.x > control.size.x + 1.0 or minimum.y > control.size.y + 1.0
	if wraps:
		overflow = minimum.y > control.size.y + 1.0
	if overflow and clip_text:
		return "overflow"
	var view := control.get_viewport_rect()
	if not view.intersects(control.get_global_rect()):
		return "offscreen"
	return ""


func _backup_settings() -> void:
	_settings_existed = FileAccess.file_exists(Settings.SETTINGS_PATH)
	if _settings_existed:
		_settings_backup = FileAccess.get_file_as_bytes(Settings.SETTINGS_PATH)


func _restore_settings() -> void:
	if _settings_existed:
		var out := FileAccess.open(Settings.SETTINGS_PATH, FileAccess.WRITE)
		if out == null:
			return
		out.store_buffer(_settings_backup)
		out.close()
		return
	if FileAccess.file_exists(Settings.SETTINGS_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(Settings.SETTINGS_PATH))


func _finish(failures: Array[String]) -> void:
	_restore_settings()
	Settings.load_persisted()
	root.content_scale_factor = 1.0
	if failures.is_empty():
		print("accessibility_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
