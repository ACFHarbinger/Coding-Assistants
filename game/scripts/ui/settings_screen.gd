extends Control

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")
const FocusOrder := preload("res://scripts/ui/focus_order.gd")

var _tab_group := ButtonGroup.new()
var _return_action: Callable = func() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)
	GameI18n.install_csv()
	$Root/Header/Back.text = tr("ui.back")
	$Root/Header/Back.pressed.connect(_back)
	$Root/Header/Title.text = tr("ui.settings.title")
	_bind_tabs()
	$Root/Pages/Display/ResolutionLabel.text = tr("ui.settings.resolution")
	$Root/Pages/Display/ModeLabel.text = tr("ui.settings.fullscreen")
	$Root/Pages/Display/ScaleLabel.text = tr("ui.settings.scale")
	$Root/Pages/Audio/MasterLabel.text = tr("ui.settings.master")
	$Root/Pages/Audio/BgmLabel.text = tr("ui.settings.bgm")
	$Root/Pages/Audio/SfxLabel.text = tr("ui.settings.sfx")
	$Root/Pages/Gameplay/LanguageLabel.text = tr("ui.settings.language")
	_bind_telemetry()
	_bind_tier_disclosure()
	_bind_about_paths()
	$Root/Footer/Defaults.text = tr("ui.settings.defaults")
	$Root/Footer/Apply.text = tr("ui.apply")
	_fill_options()
	_load_from_session()
	$Root/Pages/Audio/MasterSlider.value_changed.connect(_on_master_changed)
	$Root/Pages/Audio/BgmSlider.value_changed.connect(_on_bgm_changed)
	$Root/Pages/Audio/SfxSlider.value_changed.connect(_on_sfx_changed)
	$Root/Footer/Defaults.pressed.connect(_restore)
	$Root/Footer/Apply.pressed.connect(apply_settings)
	_show_page("Display")
	($Root/Header/Back as Control).grab_focus()


func set_return_action(action: Callable) -> void:
	_return_action = action


func apply_settings() -> void:
	_read_display()
	if has_node("Root/Pages/Gameplay/TelemetryToggle"):
		var toggle := $Root/Pages/Gameplay/TelemetryToggle as CheckButton
		SessionSettings.set_telemetry_enabled(toggle.button_pressed)
	if has_node("Root/Pages/Gameplay/ConfirmEndTurn"):
		var confirm := $Root/Pages/Gameplay/ConfirmEndTurn as CheckButton
		SessionSettings.set_confirm_end_turn(confirm.button_pressed)
	if has_node("Root/Pages/Gameplay/ReducedMotion"):
		var motion := $Root/Pages/Gameplay/ReducedMotion as CheckButton
		SessionSettings.set_reduced_motion(motion.button_pressed)
	SessionSettings.apply()
	_load_from_session()
	_refresh_about_paths()


func change_master(value: float) -> void:
	$Root/Pages/Audio/MasterSlider.value = value
	SessionSettings.master = clampf(value, 0.0, 1.0)
	SessionSettings.apply()
	_refresh_percents()


func session_master() -> float:
	return SessionSettings.master


func telemetry_path_text() -> String:
	if has_node("Root/Pages/Gameplay/TelemetryPath"):
		return $Root/Pages/Gameplay/TelemetryPath.text
	return ""


func _back() -> void:
	_return_action.call()


func _wire_focus() -> void:
	var chain: Array[Control] = []
	FocusOrder.collect($Root/Header/Back, chain)
	for tab_name in ["DisplayTab", "AudioTab", "GameplayTab", "AboutTab"]:
		FocusOrder.collect($Root/Tabs.get_node(tab_name) as Control, chain)
	for page in $Root/Pages.get_children():
		if page is Control and (page as Control).visible:
			_collect_interactive(page, chain)
	FocusOrder.collect($Root/Footer/Defaults, chain)
	FocusOrder.collect($Root/Footer/Apply, chain)
	FocusOrder.link(chain)


func _collect_interactive(node: Node, chain: Array[Control]) -> void:
	for child in node.get_children():
		if not child is Control:
			continue
		var control := child as Control
		if not control.visible:
			continue
		if control is BaseButton or control is Slider:
			FocusOrder.collect(control, chain)
		_collect_interactive(control, chain)


func _bind_tabs() -> void:
	_tab_group.allow_unpress = false
	_bind_tab($Root/Tabs/DisplayTab, "Display")
	_bind_tab($Root/Tabs/AudioTab, "Audio")
	_bind_tab($Root/Tabs/GameplayTab, "Gameplay")
	_bind_tab($Root/Tabs/AboutTab, "About")


func _bind_tab(button: Button, page: String) -> void:
	button.toggle_mode = true
	button.button_group = _tab_group
	button.pressed.connect(func() -> void: _show_page(page))


func _show_page(page: String) -> void:
	for node in $Root/Pages.get_children():
		node.visible = node.name == page
	for tab_page in ["Display", "Audio", "Gameplay", "About"]:
		var button := _tab_button(tab_page)
		var caption: String = tr(_tab_key(tab_page))
		if tab_page == page:
			button.text = tr("ui.settings.tab.on") % caption
			button.button_pressed = true
		else:
			button.text = caption
	if page == "About":
		_refresh_about_paths()
	_wire_focus()


func _tab_button(page: String) -> Button:
	if page == "Audio":
		return $Root/Tabs/AudioTab
	if page == "Gameplay":
		return $Root/Tabs/GameplayTab
	if page == "About":
		return $Root/Tabs/AboutTab
	return $Root/Tabs/DisplayTab


func _tab_key(page: String) -> String:
	if page == "Audio":
		return "ui.settings.audio"
	if page == "Gameplay":
		return "ui.settings.gameplay"
	if page == "About":
		return "ui.settings.content_tier"
	return "ui.settings.display"


func _bind_tier_disclosure() -> void:
	var page: VBoxContainer = $Root/Pages/About
	page.get_node("TierLabel").text = tr("ui.settings.content_tier")
	page.get_node("TierBody").text = tr("ui.settings.tier.base")
	var explicit := Label.new()
	explicit.name = "TierExplicit"
	explicit.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	explicit.text = tr("ui.settings.tier.explicit")
	page.add_child(explicit)


func _bind_about_paths() -> void:
	var page: VBoxContainer = $Root/Pages/About
	var adults := Label.new()
	adults.name = "TierAdults"
	adults.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	adults.text = tr("ui.settings.tier.adults")
	page.add_child(adults)
	var log_label := Label.new()
	log_label.name = "EngineLogPath"
	log_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(log_label)
	var telemetry := Label.new()
	telemetry.name = "TelemetryFile"
	telemetry.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(telemetry)
	var stamp := Label.new()
	stamp.name = "BuildStampLine"
	stamp.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(stamp)
	_refresh_about_paths()


func _refresh_about_paths() -> void:
	var page := $Root/Pages/About
	if not page.has_node("EngineLogPath"):
		return
	var log_label := page.get_node("EngineLogPath") as Label
	log_label.text = tr("ui.settings.log.path") % CrashNote.engine_log_path()
	var telemetry := page.get_node("TelemetryFile") as Label
	telemetry.text = tr("ui.settings.telemetry.latest") % TelemetryLog.display_path()
	if page.has_node("BuildStampLine"):
		var stamp := page.get_node("BuildStampLine") as Label
		stamp.text = BuildStamp.runtime_line()


func _fill_options() -> void:
	var resolution: OptionButton = $Root/Pages/Display/Resolution
	resolution.clear()
	resolution.add_item(tr("ui.settings.resolution.1280"), 0)
	resolution.add_item(tr("ui.settings.resolution.1920"), 1)
	var mode: OptionButton = $Root/Pages/Display/Mode
	mode.clear()
	mode.add_item(tr("ui.settings.window.windowed"), 0)
	mode.add_item(tr("ui.settings.window.fullscreen"), 1)
	var scale: OptionButton = $Root/Pages/Display/Scale
	scale.clear()
	scale.add_item(tr("ui.settings.scale.100"), 0)
	scale.add_item(tr("ui.settings.scale.125"), 1)
	scale.add_item(tr("ui.settings.scale.150"), 2)
	var language: OptionButton = $Root/Pages/Gameplay/Language
	language.clear()
	language.add_item("en", 0)


func _load_from_session() -> void:
	$Root/Pages/Display/Resolution.selected = 1 if SessionSettings.window_size.x >= 1920 else 0
	$Root/Pages/Display/Mode.selected = (
		1 if SessionSettings.window_mode == DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN else 0
	)
	if is_equal_approx(SessionSettings.ui_scale, 1.5):
		$Root/Pages/Display/Scale.selected = 2
	elif is_equal_approx(SessionSettings.ui_scale, 1.25):
		$Root/Pages/Display/Scale.selected = 1
	else:
		$Root/Pages/Display/Scale.selected = 0
	$Root/Pages/Audio/MasterSlider.value = SessionSettings.master
	$Root/Pages/Audio/BgmSlider.value = SessionSettings.bgm
	$Root/Pages/Audio/SfxSlider.value = SessionSettings.sfx
	$Root/Pages/Gameplay/Language.selected = 0
	if has_node("Root/Pages/Gameplay/TelemetryToggle"):
		var toggle := $Root/Pages/Gameplay/TelemetryToggle as CheckButton
		toggle.set_pressed_no_signal(SessionSettings.is_telemetry_enabled())
	if has_node("Root/Pages/Gameplay/ConfirmEndTurn"):
		var confirm := $Root/Pages/Gameplay/ConfirmEndTurn as CheckButton
		confirm.set_pressed_no_signal(SessionSettings.is_confirm_end_turn())
	if has_node("Root/Pages/Gameplay/ReducedMotion"):
		var motion := $Root/Pages/Gameplay/ReducedMotion as CheckButton
		motion.set_pressed_no_signal(SessionSettings.is_reduced_motion())
	_refresh_percents()


func _read_display() -> void:
	SessionSettings.window_size = (
		Vector2i(1920, 1080)
		if $Root/Pages/Display/Resolution.selected == 1
		else Vector2i(1280, 720)
	)
	SessionSettings.window_mode = (
		DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN
		if $Root/Pages/Display/Mode.selected == 1
		else DisplayServer.WINDOW_MODE_WINDOWED
	)
	var scale_pick: int = $Root/Pages/Display/Scale.selected
	if scale_pick == 2:
		SessionSettings.ui_scale = 1.5
	elif scale_pick == 1:
		SessionSettings.ui_scale = 1.25
	else:
		SessionSettings.ui_scale = 1.0
	SessionSettings.master = $Root/Pages/Audio/MasterSlider.value
	SessionSettings.bgm = $Root/Pages/Audio/BgmSlider.value
	SessionSettings.sfx = $Root/Pages/Audio/SfxSlider.value


func _on_master_changed(value: float) -> void:
	SessionSettings.master = value
	_refresh_percents()


func _on_bgm_changed(value: float) -> void:
	SessionSettings.bgm = value
	_refresh_percents()


func _on_sfx_changed(value: float) -> void:
	SessionSettings.sfx = value
	_refresh_percents()


func _refresh_percents() -> void:
	var pattern := tr("ui.settings.percent")
	$Root/Pages/Audio/MasterPercent.text = pattern % _percent(SessionSettings.master)
	$Root/Pages/Audio/BgmPercent.text = pattern % _percent(SessionSettings.bgm)
	$Root/Pages/Audio/SfxPercent.text = pattern % _percent(SessionSettings.sfx)


func _percent(value: float) -> int:
	return int(round(value * 100.0))


func _bind_telemetry() -> void:
	var page: VBoxContainer = $Root/Pages/Gameplay
	var toggle := page.get_node("TelemetryToggle") as CheckButton
	toggle.text = tr("ui.settings.telemetry.toggle")
	toggle.set_pressed_no_signal(SessionSettings.is_telemetry_enabled())
	toggle.toggled.connect(_on_telemetry_toggled)
	if page.has_node("ConfirmEndTurn"):
		var confirm := page.get_node("ConfirmEndTurn") as CheckButton
		confirm.text = tr("ui.settings.confirm_end_turn")
		confirm.set_pressed_no_signal(SessionSettings.is_confirm_end_turn())
		confirm.toggled.connect(_on_confirm_end_turn_toggled)
	if page.has_node("ReducedMotion"):
		var motion := page.get_node("ReducedMotion") as CheckButton
		motion.text = tr("ui.settings.reduced_motion")
		motion.set_pressed_no_signal(SessionSettings.is_reduced_motion())
		motion.toggled.connect(_on_reduced_motion_toggled)
	var notice := Label.new()
	notice.name = "TelemetryNotice"
	notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice.text = tr("ui.settings.telemetry.notice")
	page.add_child(notice)
	var heading := Label.new()
	heading.name = "TelemetryLabel"
	heading.text = tr("ui.settings.telemetry")
	page.add_child(heading)
	var path := Label.new()
	path.name = "TelemetryPath"
	path.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	path.text = tr("ui.settings.telemetry.path") % TelemetryLog.folder_path()
	page.add_child(path)
	var open := Button.new()
	open.name = "TelemetryOpen"
	open.text = tr("ui.settings.telemetry.open")
	open.pressed.connect(_open_telemetry_folder)
	page.add_child(open)


func _on_telemetry_toggled(enabled: bool) -> void:
	SessionSettings.set_telemetry_enabled(enabled)
	_refresh_about_paths()


func _on_confirm_end_turn_toggled(enabled: bool) -> void:
	SessionSettings.set_confirm_end_turn(enabled)


func _on_reduced_motion_toggled(enabled: bool) -> void:
	SessionSettings.set_reduced_motion(enabled)


func _open_telemetry_folder() -> void:
	OS.shell_open(TelemetryLog.folder_path())


func _restore() -> void:
	SessionSettings.restore_defaults()
	_load_from_session()
	_refresh_about_paths()
