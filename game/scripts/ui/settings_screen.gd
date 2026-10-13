extends Control


func _ready() -> void:
	_install_csv_translations()
	$Root/Header/Back.text = tr("ui.back")
	$Root/Header/Back.pressed.connect(_back)
	$Root/Header/Title.text = tr("ui.settings.title")
	$Root/DisplayLabel.text = tr("ui.settings.display")
	$Root/AudioLabel.text = tr("ui.settings.audio")
	$Root/TierLabel.text = tr("ui.settings.content_tier")
	$Root/TierBody.text = tr("ui.tier.m")


func _back() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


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
