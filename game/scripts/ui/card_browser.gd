extends Control

const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const CARDS_DIR := "res://data/cards/p_a"


func _ready() -> void:
	_install_csv_translations()
	$Root/Header/Back.text = tr("ui.back")
	$Root/Header/Back.pressed.connect(_back)
	$Root/Header/Title.text = tr("ui.card_browser.title")
	_populate()


func _back() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func _populate() -> void:
	var dir := DirAccess.open(CARDS_DIR)
	if dir == null:
		return
	var names: PackedStringArray = dir.get_files()
	names.sort()
	var grid: GridContainer = $Root/Scroll/Grid
	var count := 0
	for file_name in names:
		if not file_name.ends_with(".json"):
			continue
		var card_id := file_name.get_basename()
		var frame: Button = CARD_SCENE.instantiate()
		frame.bind({"id": card_id}, true)
		grid.add_child(frame)
		count += 1
	$Root/Header/Count.text = tr("ui.card_browser.count") % count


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
