extends Control


func _ready() -> void:
	_install_csv_translations()
	_bind_backdrop()
	$Title.text = tr("ui.title")
	$Menu/OpenFight.text = tr("battle.open_fight")
	$Menu/OpenFight.pressed.connect(_open_fight)
	$Menu/CardBrowser.text = tr("ui.menu.card_browser")
	$Menu/CardBrowser.pressed.connect(_open_browser)
	$Menu/Settings.text = tr("ui.menu.settings")
	$Menu/Settings.pressed.connect(_open_settings)
	$Menu/Quit.text = tr("ui.menu.quit")
	$Menu/Quit.pressed.connect(_quit)
	if ClassDB.class_exists("RulesCore"):
		var rules: Object = ClassDB.instantiate("RulesCore")
		$Version.text = tr("ui.version") % str(rules.call("version"))
		rules.free()
	$Tier.text = tr("ui.tier.m")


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
	get_tree().change_scene_to_file("res://scenes/battle/grey_box_fight.tscn")


func _open_browser() -> void:
	get_tree().change_scene_to_file("res://scenes/ui/card_browser.tscn")


func _open_settings() -> void:
	get_tree().change_scene_to_file("res://scenes/ui/settings.tscn")


func _quit() -> void:
	get_tree().quit()


func _install_csv_translations() -> void:
	var file := FileAccess.open("res://i18n/strings.csv", FileAccess.READ)
	if file == null:
		return
	var header := file.get_csv_line()
	if header.size() < 2:
		return
	var translation := Translation.new()
	translation.locale = header[1]
	while not file.eof_reached():
		var row := file.get_csv_line()
		if row.size() < 2 or row[0].is_empty():
			continue
		translation.add_message(row[0], row[1])
	TranslationServer.add_translation(translation)
