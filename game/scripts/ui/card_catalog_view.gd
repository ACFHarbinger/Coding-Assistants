class_name CardCatalogView
extends RefCounted

## Presentation catalog: card JSON plus deck counts. No rules evaluation.

const CARDS_DIR := "res://data/cards/p_a"
const START_DECK := "res://data/decks/p_a_start.json"
const FULL_DECK := "res://data/decks/p_a_full.json"

## The 12 shared primitives from the paper deck. Advance stays in this set.
const SHARED_PRIMITIVES: Array[String] = [
	"strike",
	"block",
	"draw",
	"energy",
	"weak",
	"feint",
	"parry",
	"advance",
	"withdraw",
	"focus",
	"pressure",
	"recover",
]


static func load_all() -> Array[Dictionary]:
	if SessionSettings.is_stance():
		return _load_deck_unique(SessionSettings.deck_path())
	return _load_dir(SessionSettings.cards_dir())


static func load_card(card_id: String) -> Dictionary:
	if card_id.is_empty():
		return {}
	var card := _load_from(SessionSettings.cards_dir(), card_id)
	if card.is_empty() and SessionSettings.cards_dir() != SessionSettings.shared_cards_dir():
		card = _load_from(SessionSettings.shared_cards_dir(), card_id)
	if card.is_empty():
		card = _load_from(CARDS_DIR, card_id)
	return card


static func is_shared_primitive(card: Dictionary) -> bool:
	return SHARED_PRIMITIVES.has(str(card.get("id", "")))


## The eight P-A hook cards. An Allure clause on a shared primitive is not a hook.
static func is_allure_hook(card: Dictionary) -> bool:
	return not is_shared_primitive(card) and not is_stance_card(card)


static func is_stance_card(card: Dictionary) -> bool:
	return CardFace.has_faces(card)


static func flips_stance(card: Dictionary) -> bool:
	return _has_effect_type(card, "flip_stance")


static func target_mode(card: Dictionary) -> String:
	var mode := _target_in(_effect_rows(card))
	if not mode.is_empty():
		return mode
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
	if CardFace.has_faces(card):
		for key in [CardFace.FACE_COMPOSURE, CardFace.FACE_ABANDON]:
			var face := CardFace.face_dict(card, key)
			if face.is_empty():
				continue
			var prefix := TranslationServer.translate("ui.card_browser.face." + key)
			var parts := PackedStringArray()
			for row in _effect_rows(face):
				parts.append(_effect_line(row))
			if parts.is_empty():
				lines.append("%s %s" % [prefix, CardFace.face_text(card, key)])
			else:
				lines.append(
					(
						"%s %s"
						% [prefix, TranslationServer.translate("ui.format.separator").join(parts)]
					)
				)
		return lines
	for row in _effect_rows(card):
		lines.append(_effect_line(row))
	return lines


static func condition_text(card: Dictionary) -> String:
	var lines := PackedStringArray()
	var card_id := str(card.get("id", ""))
	for row in _effect_rows(card):
		var cond: Variant = row.get("condition", {})
		if typeof(cond) != TYPE_DICTIONARY or (cond as Dictionary).is_empty():
			continue
		for part in _format_condition(cond as Dictionary, card_id):
			if lines.has(part):
				continue
			lines.append(part)
	if lines.is_empty():
		return TranslationServer.translate("ui.card_browser.condition.none")
	return " · ".join(lines)


static func _load_dir(cards_dir: String) -> Array[Dictionary]:
	var cards: Array[Dictionary] = []
	var dir := DirAccess.open(cards_dir)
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


static func _load_deck_unique(deck_path: String) -> Array[Dictionary]:
	var cards: Array[Dictionary] = []
	var file := FileAccess.open(deck_path, FileAccess.READ)
	if file == null:
		return cards
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return cards
	var seen := {}
	for entry in parsed.get("deck", []):
		var card_id := str(entry)
		if seen.has(card_id):
			continue
		seen[card_id] = true
		var card := load_card(card_id)
		if not card.is_empty():
			cards.append(card)
	return cards


static func _load_from(cards_dir: String, card_id: String) -> Dictionary:
	var file := FileAccess.open("%s/%s.json" % [cards_dir, card_id], FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


static func _effect_rows(card: Dictionary) -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	if CardFace.has_faces(card) and not card.has("effects"):
		for key in [CardFace.FACE_COMPOSURE, CardFace.FACE_ABANDON]:
			rows.append_array(_effect_rows(CardFace.face_dict(card, key)))
		return rows
	for effect in card.get("effects", []):
		if typeof(effect) == TYPE_DICTIONARY:
			rows.append(effect)
	return rows


static func _has_effect_type(card: Dictionary, kind: String) -> bool:
	for row in _effect_rows(card):
		if str(row.get("type", "")) == kind:
			return true
	return false


static func _target_in(rows: Array[Dictionary]) -> String:
	for row in rows:
		if row.has("target"):
			return str(row.get("target"))
	return ""


static func _effect_line(row: Dictionary) -> String:
	var kind := str(row.get("type", ""))
	var label := TranslationServer.translate("card.effect." + kind)
	if row.has("amount"):
		return (
			TranslationServer.translate("ui.format.effect_line") % [label, str(row.get("amount"))]
		)
	return label


static func _format_condition(cond: Dictionary, card_id: String) -> PackedStringArray:
	var lines := PackedStringArray()
	var allure := TranslationServer.translate("battle.allure")
	var rules := TranslationServer.translate("card." + card_id + ".text")
	var used_rules := false
	if cond.has("allure_min"):
		lines.append(allure + " ≥ " + str(int(cond["allure_min"])))
	if cond.has("allure_max"):
		lines.append(allure + " ≤ " + str(int(cond["allure_max"])))
	if cond.has("band"):
		var band := str(cond["band"])
		if band == "composure" or band == "neutral" or band == "abandon":
			lines.append(TranslationServer.translate("battle.allure.band." + band))
		else:
			used_rules = _use_rules_line(lines, rules, used_rules)
	if cond.has("climax_fired"):
		var fired: Variant = cond["climax_fired"]
		var climax := TranslationServer.translate("battle.climax")
		if typeof(fired) != TYPE_BOOL:
			used_rules = _use_rules_line(lines, rules, used_rules)
		elif fired:
			lines.append(climax)
		else:
			lines.append(climax + " 0")
	if cond.has("no_hit_last_enemy_phase"):
		var flag: Variant = cond["no_hit_last_enemy_phase"]
		if typeof(flag) != TYPE_BOOL:
			used_rules = _use_rules_line(lines, rules, used_rules)
		elif flag:
			used_rules = _use_rules_line(lines, rules, used_rules)
		else:
			lines.append(rules + " 0")
	if _has_other_condition_field(cond):
		_use_rules_line(lines, rules, used_rules)
	return lines


static func _use_rules_line(lines: PackedStringArray, rules: String, used: bool) -> bool:
	if not used:
		lines.append(rules)
	return true


static func _has_other_condition_field(cond: Dictionary) -> bool:
	for key in cond:
		var name := str(key)
		if name == "allure_min" or name == "allure_max" or name == "band":
			continue
		if name == "climax_fired" or name == "no_hit_last_enemy_phase":
			continue
		return true
	return false
