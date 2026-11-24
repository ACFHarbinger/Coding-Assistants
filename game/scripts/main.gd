extends Control

const PlaytestSmoke := preload("res://scripts/playtest_smoke.gd")


func _ready() -> void:
	# Export templates ignore --script and start this scene. Defer so add_child
	# is not called while the tree is still setting up its children.
	if PlaytestSmoke.should_delegate():
		PlaytestSmoke.run.call_deferred(get_tree())
		return
	GameI18n.install_csv()
	CrashNote.install(self)
	_bind_backdrop()
	$Title.text = tr("ui.title")
	$Menu/OpenFight.text = tr("battle.open_fight")
	$Menu/OpenFight.pressed.connect(_open_fight)
	$Menu/OpenPa.text = tr("ui.menu.prototype_pa")
	$Menu/OpenPa.pressed.connect(_open_pa)
	$Menu/OpenPb.text = tr("ui.menu.prototype_pb")
	$Menu/OpenPb.pressed.connect(_open_pb)
	$Menu/Annex.text = tr("ui.menu.annex")
	$Menu/Annex.pressed.connect(_open_annex)
	$Menu/CardBrowser.text = tr("ui.menu.card_browser")
	$Menu/CardBrowser.pressed.connect(_open_browser)
	$Menu/Settings.text = tr("ui.menu.settings")
	$Menu/Settings.pressed.connect(_open_settings)
	$Menu/Quit.text = tr("ui.menu.quit")
	$Menu/Quit.pressed.connect(_quit)
	if ClassDB.class_exists("RulesCore"):
		var rules: Object = ClassDB.instantiate("RulesCore")
		var stamp := tr("ui.format.version") % [str(rules.call("version")), BuildStamp.line()]
		$Version.text = tr("ui.version") % stamp
		rules.free()
	else:
		$Version.text = tr("ui.version") % BuildStamp.line()
	$Tier.text = tr("ui.tier.m")
	_gate_first_run_notice()


func _gate_first_run_notice() -> void:
	if SessionSettings.is_age_confirmed():
		return
	_set_menu_usable(false)
	var packed: PackedScene = load("res://scenes/ui/first_run_notice.tscn")
	if packed == null:
		return
	var notice := packed.instantiate()
	notice.name = "FirstRunNotice"
	add_child(notice)
	notice.connect("menu_released", _set_menu_usable.bind(true))


func _set_menu_usable(usable: bool) -> void:
	for node in $Menu.get_children():
		if node is BaseButton:
			(node as BaseButton).disabled = not usable


func _bind_backdrop() -> void:
	if not has_node("Backdrop"):
		return
	var bg_tex := AssetManifest.load_texture("background.main_menu.art")
	if bg_tex != null:
		if $Backdrop is TextureRect:
			$Backdrop.texture = bg_tex
		if $Backdrop.has_node("Fallback"):
			$Backdrop/Fallback.visible = false
	else:
		if $Backdrop is TextureRect:
			$Backdrop.texture = null
		if $Backdrop.has_node("Fallback"):
			$Backdrop/Fallback.visible = true


func _open_fight() -> void:
	SessionSettings.set_prototype(SessionSettings.PROTO_PA)
	get_tree().change_scene_to_file("res://scenes/battle/grey_box_fight.tscn")


func _open_pa() -> void:
	SessionSettings.set_prototype(SessionSettings.PROTO_PA)
	get_tree().change_scene_to_file("res://scenes/battle/grey_box_fight.tscn")


func _open_pb() -> void:
	SessionSettings.set_prototype(SessionSettings.PROTO_PB)
	get_tree().change_scene_to_file("res://scenes/battle/grey_box_fight.tscn")


func _open_annex() -> void:
	get_tree().change_scene_to_file("res://scenes/ui/annex_camp.tscn")


func _open_browser() -> void:
	get_tree().change_scene_to_file("res://scenes/ui/card_browser.tscn")


func _open_settings() -> void:
	get_tree().change_scene_to_file("res://scenes/ui/settings.tscn")


func _quit() -> void:
	get_tree().quit()
