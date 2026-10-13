class_name CardCatalogView
extends RefCounted

## Presentation catalog: card JSON plus deck counts. No rules evaluation.

const CARDS_DIR := "res://data/cards/p_a"
const START_DECK := "res://data/decks/p_a_start.json"
const FULL_DECK := "res://data/decks/p_a_full.json"


static func load_all() -> Array[Dictionary]:
	var cards: Array[Dictionary] = []
	var dir := DirAccess.open(CARDS_DIR)
	if dir == null:
		return cards
	var names: PackedStringArray = dir.get_files()
	names.sort()
	for file_name in names:
		if not file_name.ends_with(".json"):
			continue
		var card := load_card(file_name.get_basename())
		if not card.is_empty():
			cards.append(card)
	return cards


static func load_card(card_id: String) -> Dictionary:
	if card_id.is_empty():
		return {}
	var file := FileAccess.open("%s/%s.json" % [CARDS_DIR, card_id], FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


static func is_allure_hook(card: Dictionary) -> bool:
	for effect in card.get("effects", []):
		if typeof(effect) != TYPE_DICTIONARY:
			continue
		if str(effect.get("type", "")) == "allure":
			return true
	return false


static func target_mode(card: Dictionary) -> String:
	for effect in card.get("effects", []):
		if typeof(effect) != TYPE_DICTIONARY:
			continue
		if effect.has("target"):
			return str(effect.get("target"))
	return "self"


static func deck_count(deck_path: String, card_id: String) -> int:
	var file := FileAccess.open(deck_path, FileAccess.READ)
	if file == null:
		return 0
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return 0
	var count := 0
	for entry in parsed.get("deck", []):
		if str(entry) == card_id:
			count += 1
	return count


static func effect_lines(card: Dictionary) -> PackedStringArray:
	var lines := PackedStringArray()
	for effect in card.get("effects", []):
		if typeof(effect) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = effect
		var kind := str(row.get("type", ""))
		var amount := str(row.get("amount", ""))
		var label := TranslationServer.translate("card.effect." + kind)
		lines.append("%s %s" % [label, amount])
	return lines


static func condition_text(card: Dictionary) -> String:
	for effect in card.get("effects", []):
		if typeof(effect) != TYPE_DICTIONARY:
			continue
		var cond: Variant = effect.get("condition", {})
		if typeof(cond) == TYPE_DICTIONARY and not (cond as Dictionary).is_empty():
			return str(cond)
	return TranslationServer.translate("ui.card_browser.condition.none")
