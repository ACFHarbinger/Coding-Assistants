extends Control


func _ready() -> void:
	_install_csv_translations()
	$Title.text = tr("ui.title")
	$OpenFight.text = tr("battle.open_fight")
	$OpenFight.pressed.connect(_open_fight)


func _open_fight() -> void:
	get_tree().change_scene_to_file("res://scenes/battle/grey_box_fight.tscn")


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
