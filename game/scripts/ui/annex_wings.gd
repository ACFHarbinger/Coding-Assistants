class_name AnnexWings
extends RefCounted

## Loads `game/data/hub/annex_wings.json` (`rp-annex-wings@1`), evaluates
## per-wing unlock state, level, residents, services, and next-level costs
## against a profile's `meta_unlocks` and currencies, and applies T0 wing
## level-up purchases (#185, #190; no refunds).

const ProfileStore := preload("res://scripts/ui/profile_store.gd")

const SCHEMA := "rp-annex-wings@1"
const SCHEMA_VERSION := 1
const DEFAULT_PATH := "res://data/hub/annex_wings.json"

## #194: the ascension ladder lives in its own hub file.
const ASCENSION_SCHEMA := "rp-ascension@1"
const DEFAULT_ASCENSION_PATH := "res://data/hub/ascension.json"

const _WING_KEY_PREFIX := "ui.annex.wing."
const _CATEGORY_KEY_PREFIX := "ui.annex.wing.category."
const _RESIDENT_KEY_PREFIX := "ui.annex.resident."
const _SERVICE_KEY_PREFIX := "ui.annex.service."


static func parse_wings_data(text: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(text) != OK:
		return {}
	return validate_wings_data(json.data)


static func validate_wings_data(raw: Variant) -> Dictionary:
	if typeof(raw) != TYPE_DICTIONARY:
		return {}
	var dict := raw as Dictionary
	if str(dict.get("schema", "")) != SCHEMA:
		return {}
	if int(dict.get("schema_version", 0)) != SCHEMA_VERSION:
		return {}
	var raw_wings: Variant = dict.get("wings", null)
	if typeof(raw_wings) != TYPE_ARRAY:
		return {}
	var raw_residents: Variant = dict.get("residents", [])
	if typeof(raw_residents) != TYPE_ARRAY:
		return {}

	var residents_by_id := {}
	for entry in raw_residents as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var rdict := entry as Dictionary
		var rid := str(rdict.get("id", "")).strip_edges()
		if rid.is_empty():
			continue
		residents_by_id[rid] = {
			"id": rid,
			"name": str(rdict.get("name", rid)),
			"wing_id": str(rdict.get("wing_id", "")),
			"unlock_key": str(rdict.get("unlock_key", "")),
		}

	var wings: Array[Dictionary] = []
	for entry in raw_wings as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var wdict := entry as Dictionary
		var wid := str(wdict.get("id", "")).strip_edges()
		if wid.is_empty():
			continue
		var raw_levels: Variant = wdict.get("levels", [])
		if typeof(raw_levels) != TYPE_ARRAY:
			continue
		var levels: Array[Dictionary] = []
		for lv_raw in raw_levels as Array:
			if typeof(lv_raw) != TYPE_DICTIONARY:
				continue
			var lv := lv_raw as Dictionary
			levels.append(
				{
					"level": int(lv.get("level", 0)),
					"room_id": str(lv.get("room_id", "")),
					"cost_points": maxi(0, int(lv.get("cost_points", 0))),
					"cost_wins": maxi(0, int(lv.get("cost_wins", 0))),
					"profile_unlock_key": str(lv.get("profile_unlock_key", "")),
					"residents_added": _string_array(lv.get("residents_added", [])),
					"services_added": _string_array(lv.get("services_added", [])),
				}
			)
		levels.sort_custom(
			func(a: Dictionary, b: Dictionary) -> bool: return int(a["level"]) < int(b["level"])
		)
		wings.append(
			{
				"id": wid,
				"name": str(wdict.get("name", wid)),
				"category": str(wdict.get("category", "core")),
				"unlock_prereq": str(wdict.get("unlock_prereq", "")),
				"levels": levels,
			}
		)

	return {
		"schema": SCHEMA,
		"schema_version": SCHEMA_VERSION,
		"wings": wings,
		"residents": residents_by_id,
	}


static func load_wings_data(path: String = DEFAULT_PATH) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var text := file.get_as_text()
	file.close()
	return parse_wings_data(text)


## #194: load the rp-ascension@1 ladder (integer-only), {} when missing/invalid.
static func load_ascension_data(path: String = DEFAULT_ASCENSION_PATH) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var text := file.get_as_text()
	file.close()
	return parse_ascension_data(text)


static func parse_ascension_data(text: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(text) != OK:
		return {}
	return validate_ascension_data(json.data)


static func validate_ascension_data(raw: Variant) -> Dictionary:
	if typeof(raw) != TYPE_DICTIONARY:
		return {}
	var data := raw as Dictionary
	if str(data.get("schema", "")) != ASCENSION_SCHEMA:
		return {}
	if int(data.get("schema_version", 0)) != 1:
		return {}
	var ladder_raw: Variant = data.get("ladder", [])
	if typeof(ladder_raw) != TYPE_ARRAY or (ladder_raw as Array).is_empty():
		return {}
	var ladder: Array[Dictionary] = []
	for entry in ladder_raw as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			return {}
		var row := entry as Dictionary
		var wins := int(row.get("wins", -1))
		var id := str(row.get("id", ""))
		var step := int(row.get("difficulty_step", 0))
		var pct := int(row.get("enemy_stat_pct", 100))
		if wins < 0 or id.is_empty() or step < 0 or pct <= 0:
			return {}
		ladder.append({"wins": wins, "id": id, "difficulty_step": step, "enemy_stat_pct": pct})
	ladder.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a["wins"]) < int(b["wins"]))
	data["ladder"] = ladder
	return data


## #194: ladder entries unlocked by `wins` career Exam Seals, ascending by wins.
static func unlocked_ascension_levels(ascension_data: Dictionary, wins: int) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for entry in ascension_data.get("ladder", []):
		if typeof(entry) == TYPE_DICTIONARY and int((entry as Dictionary).get("wins", 0)) <= wins:
			out.append(entry as Dictionary)
	return out


static func evaluate_wings(wings_data: Dictionary, profile: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var wings_raw: Variant = wings_data.get("wings", [])
	if typeof(wings_raw) != TYPE_ARRAY:
		return out
	var unlock_set := _unlock_set(profile)
	var points := maxi(0, int(profile.get("points", 0)))
	var wins := maxi(0, int(profile.get("wins", 0)))
	for entry in wings_raw as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var wing := entry as Dictionary
		var levels: Array = wing.get("levels", [])
		var max_level := 0
		var current_level := 0
		for lv_raw in levels:
			var lv := lv_raw as Dictionary
			var lv_num := int(lv.get("level", 0))
			if lv_num > max_level:
				max_level = lv_num
			var key := str(lv.get("profile_unlock_key", ""))
			if not key.is_empty() and unlock_set.has(key) and lv_num > current_level:
				current_level = lv_num

		var next_entry: Dictionary = {}
		var active_residents: PackedStringArray = PackedStringArray()
		var planned_residents: PackedStringArray = PackedStringArray()
		var active_services: PackedStringArray = PackedStringArray()
		var planned_services: PackedStringArray = PackedStringArray()
		for lv_raw in levels:
			var lv := lv_raw as Dictionary
			var lv_num := int(lv.get("level", 0))
			if next_entry.is_empty() and lv_num > current_level:
				next_entry = lv
			for rid in lv.get("residents_added", PackedStringArray()):
				_append_unique(planned_residents, str(rid))
				if current_level > 0 and lv_num <= current_level:
					_append_unique(active_residents, str(rid))
			for sid in lv.get("services_added", PackedStringArray()):
				_append_unique(planned_services, str(sid))
				if current_level > 0 and lv_num <= current_level:
					_append_unique(active_services, str(sid))

		var next_level := int(next_entry.get("level", 0))
		var next_unlock_key := str(next_entry.get("profile_unlock_key", ""))
		var cost_points := int(next_entry.get("cost_points", 0))
		var cost_wins := int(next_entry.get("cost_wins", 0))
		var missing_points := 0
		var missing_wins := 0
		var purchase_reason := ""
		if next_level <= 0:
			purchase_reason = "maxed"
		else:
			missing_points = maxi(0, cost_points - points)
			missing_wins = maxi(0, cost_wins - wins)
			if missing_points > 0 and missing_wins > 0:
				purchase_reason = "need_both"
			elif missing_points > 0:
				purchase_reason = "need_scrip"
			elif missing_wins > 0:
				purchase_reason = "need_seals"
		var can_purchase := purchase_reason.is_empty() and not next_unlock_key.is_empty()

		var unlocked := current_level > 0
		out.append(
			{
				"id": str(wing.get("id", "")),
				"name": str(wing.get("name", "")),
				"category": str(wing.get("category", "core")),
				"unlock_prereq": str(wing.get("unlock_prereq", "")),
				"unlocked": unlocked,
				"level": current_level,
				"max_level": max_level,
				"next_level": next_level,
				"next_unlock_key": next_unlock_key,
				"cost_points": cost_points,
				"cost_wins": cost_wins,
				"missing_points": missing_points,
				"missing_wins": missing_wins,
				"purchase_reason": purchase_reason,
				"can_purchase": can_purchase,
				"active_residents": active_residents,
				"planned_residents": planned_residents,
				"display_residents": active_residents if unlocked else planned_residents,
				"active_services": active_services,
				"planned_services": planned_services,
				"display_services": active_services if unlocked else planned_services,
			}
		)
	return out


static func purchase_next_level(
	wings_data: Dictionary, profile: Dictionary, wing_id: String
) -> Dictionary:
	var clean := ProfileStore.validate_profile(profile)
	if clean.is_empty():
		return {"ok": false, "reason": "invalid_profile"}
	var evaluated := evaluate_wings(wings_data, clean)
	var target: Dictionary = {}
	for row in evaluated:
		if str(row.get("id", "")) == wing_id:
			target = row
			break
	if target.is_empty():
		return {"ok": false, "reason": "unknown_wing", "wing_id": wing_id}
	if not bool(target.get("can_purchase", false)):
		return {
			"ok": false,
			"reason": str(target.get("purchase_reason", "unavailable")),
			"wing_id": wing_id,
			"level": int(target.get("level", 0)),
			"next_level": int(target.get("next_level", 0)),
			"cost_points": int(target.get("cost_points", 0)),
			"cost_wins": int(target.get("cost_wins", 0)),
			"missing_points": int(target.get("missing_points", 0)),
			"missing_wins": int(target.get("missing_wins", 0)),
		}

	var unlock_key := str(target.get("next_unlock_key", ""))
	if unlock_key.is_empty():
		return {"ok": false, "reason": "invalid_wing_data", "wing_id": wing_id}
	var cost_points := int(target.get("cost_points", 0))
	var cost_wins := int(target.get("cost_wins", 0))
	var next_unlocks: Array[String] = []
	for item in clean["meta_unlocks"] as Array:
		var token := str(item)
		if not next_unlocks.has(token):
			next_unlocks.append(token)
	if not next_unlocks.has(unlock_key):
		next_unlocks.append(unlock_key)
	next_unlocks.sort()

	var rel_copy := (clean["relationships"] as Dictionary).duplicate()
	var updated := ProfileStore.validate_profile(
		{
			"schema": ProfileStore.PROFILE_SCHEMA,
			"schema_version": ProfileStore.SCHEMA_VERSION,
			"relationships": rel_copy,
			"meta_unlocks": next_unlocks,
			"points": int(clean["points"]) - cost_points,
			"wins": int(clean["wins"]) - cost_wins,
		}
	)
	if updated.is_empty():
		return {"ok": false, "reason": "invalid_profile", "wing_id": wing_id}
	return {
		"ok": true,
		"reason": "",
		"profile": updated,
		"wing_id": wing_id,
		"level": int(target.get("next_level", 0)),
		"profile_unlock_key": unlock_key,
		"cost_points": cost_points,
		"cost_wins": cost_wins,
	}


static func wing_name_key(wing_id: String) -> String:
	return _WING_KEY_PREFIX + wing_id


static func category_key(category_id: String) -> String:
	return _CATEGORY_KEY_PREFIX + category_id


static func resident_name_key(resident_id: String) -> String:
	return _RESIDENT_KEY_PREFIX + resident_id


static func service_name_key(service_id: String) -> String:
	return _SERVICE_KEY_PREFIX + service_id


static func translate_or_fallback(key: String, fallback: String) -> String:
	var translated := TranslationServer.translate(key)
	if translated.is_empty() or translated == key:
		return fallback
	return translated


static func _unlock_set(profile: Dictionary) -> Dictionary:
	var out := {}
	var raw: Variant = profile.get("meta_unlocks", [])
	if typeof(raw) != TYPE_ARRAY:
		return out
	for item in raw as Array:
		if typeof(item) == TYPE_STRING:
			out[str(item)] = true
	return out


static func _string_array(raw: Variant) -> PackedStringArray:
	var out := PackedStringArray()
	if typeof(raw) != TYPE_ARRAY:
		return out
	for item in raw as Array:
		var text := str(item).strip_edges()
		if not text.is_empty():
			out.append(text)
	return out


static func _append_unique(arr: PackedStringArray, value: String) -> void:
	if not value.is_empty() and not arr.has(value):
		arr.append(value)
