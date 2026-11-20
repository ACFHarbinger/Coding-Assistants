class_name GameI18n
extends RefCounted

## Loads `res://i18n/strings.csv` into TranslationServer.


static func install_csv() -> void:
	var file := FileAccess.open("res://i18n/strings.csv", FileAccess.READ)
	if file == null:
		# The exporter packs the imported translation, not the raw CSV.
		var packed: Variant = load("res://i18n/strings.en.translation")
		if packed is Translation:
			var translation := packed as Translation
			TranslationServer.add_translation(translation)
			TranslationServer.set_locale(translation.locale)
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
	TranslationServer.set_locale(header[1])
