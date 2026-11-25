class_name AnnexBarks
extends RefCounted

## Deterministic T0 resident bark selector for the Annex camp screen (#188, #195).
## Selects one greeting per unlocked resident group (Verity, Aster, Circlet Guard,
## Seraphine) deterministically from the canonical `rp-profile@1` snapshot, and
## gates bond lines behind the pair meter threshold.

const ProfileStore := preload("res://scripts/ui/profile_store.gd")

const BOND_UNLOCK_THRESHOLD := 2
const FALLBACK_PAIR_KEY := "charlotte_scarlett"
const _KEY_PREFIX := "ui.annex."

## Wing ID -> bark group configuration matching `docs/planning/annex-residents-barks-draft.md`.
const WING_BARK_GROUPS := {
	"apothecary":
	{
		"group": "verity",
		"resident_id": "verity",
		"has_speaker_prefix": false,
		"pair_tokens": ["verity"],
		"speaker_slots": [{"index": 1, "resident_id": "verity"}],
	},
	"workshop":
	{
		"group": "aster",
		"resident_id": "aster",
		"has_speaker_prefix": false,
		"pair_tokens": ["aster"],
		"speaker_slots": [{"index": 1, "resident_id": "aster"}],
	},
	"sparring":
	{
		"group": "circlet_guard",
		"resident_id": "",
		"has_speaker_prefix": true,
		"pair_tokens": ["circlet_guard", "louise", "maelis", "kestra", "victoria"],
		"speaker_slots":
		[
			{"index": 1, "resident_id": "louise"},
			{"index": 2, "resident_id": "maelis"},
			{"index": 3, "resident_id": "kestra"},
			{"index": 4, "resident_id": "victoria"},
		],
	},
	"archive":
	{
		"group": "seraphine",
		"resident_id": "seraphine",
		"has_speaker_prefix": false,
		"pair_tokens": ["seraphine"],
		"speaker_slots": [{"index": 1, "resident_id": "seraphine"}],
	},
}

const CATEGORIES: PackedStringArray = ["greet", "service", "upgrade", "bond"]
const VARIANT_COUNT := 4


static func bark_key(group: String, category: String, index: int) -> String:
	return "%s%s.%s.%d" % [_KEY_PREFIX, group, category, index]


static func all_bark_keys() -> PackedStringArray:
	var out := PackedStringArray()
	for group in ["verity", "aster", "circlet_guard", "seraphine"]:
		for cat in CATEGORIES:
			for idx in range(1, VARIANT_COUNT + 1):
				out.append(bark_key(group, cat, idx))
	return out


static func snapshot_seed_text(profile: Dictionary) -> String:
	var serialized := ProfileStore.serialize_profile(profile)
	if not serialized.is_empty():
		return serialized
	return ProfileStore.serialize_profile(ProfileStore.default_profile())


static func deterministic_pick(seed_text: String, salt: String, choices: Array[int]) -> int:
	if choices.is_empty():
		return 0
	var h := _fnv1a_31("%s|%s" % [seed_text, salt])
	return choices[h % choices.size()]


static func effective_bond_level(profile: Dictionary, wing_id: String) -> int:
	var rel_val: Variant = profile.get("relationships", {})
	if typeof(rel_val) != TYPE_DICTIONARY:
		return 0
	var rel := rel_val as Dictionary
	var cfg: Dictionary = WING_BARK_GROUPS.get(wing_id, {})
	var tokens: Array = cfg.get("pair_tokens", [])
	var found_specific := false
	var best_specific := 0
	for raw_key in rel.keys():
		var pair_key := str(raw_key).to_lower()
		for tok in tokens:
			if pair_key.contains(str(tok)):
				found_specific = true
				best_specific = maxi(best_specific, maxi(0, int(rel[raw_key])))
				break
	if found_specific:
		return best_specific
	return maxi(0, int(rel.get(FALLBACK_PAIR_KEY, 0)))


static func select_for_wing(
	wing_entry: Dictionary, profile: Dictionary, residents_map: Dictionary = {}
) -> Dictionary:
	var wing_id := str(wing_entry.get("id", ""))
	if not WING_BARK_GROUPS.has(wing_id):
		return {}
	var cfg := WING_BARK_GROUPS[wing_id] as Dictionary
	var group := str(cfg["group"])
	var unlocked := bool(wing_entry.get("unlocked", false))
	var active_residents: PackedStringArray = wing_entry.get(
		"active_residents", PackedStringArray()
	)
	var bond_level := effective_bond_level(profile, wing_id)
	var base_result := {
		"wing_id": wing_id,
		"resident_group": group,
		"resident_id": str(cfg["resident_id"]),
		"has_speaker_prefix": bool(cfg["has_speaker_prefix"]),
		"speaker_fallback": _speaker_fallback(str(cfg["resident_id"]), residents_map),
		"greeting_key": "",
		"greeting_visible": false,
		"bond_key": "",
		"bond_visible": false,
		"bond_level": bond_level,
		"bond_threshold": BOND_UNLOCK_THRESHOLD,
	}
	if not unlocked or active_residents.is_empty():
		return base_result

	var pool := _eligible_indices(cfg, active_residents)
	if pool.is_empty():
		return base_result

	var seed_text := snapshot_seed_text(profile)
	var greet_idx := deterministic_pick(seed_text, "%s|greet" % group, pool)
	base_result["greeting_key"] = bark_key(group, "greet", greet_idx)
	base_result["greeting_visible"] = true

	if bond_level >= BOND_UNLOCK_THRESHOLD:
		var bond_idx := deterministic_pick(seed_text, "%s|bond" % group, pool)
		base_result["bond_key"] = bark_key(group, "bond", bond_idx)
		base_result["bond_visible"] = true

	return base_result


static func _eligible_indices(cfg: Dictionary, active_residents: PackedStringArray) -> Array[int]:
	var slots: Array = cfg.get("speaker_slots", [])
	if slots.size() == 1:
		var single_id := str((slots[0] as Dictionary).get("resident_id", ""))
		if not active_residents.has(single_id):
			return []
		return [1, 2, 3, 4]
	var out: Array[int] = []
	for slot_raw in slots:
		var slot := slot_raw as Dictionary
		var rid := str(slot.get("resident_id", ""))
		if active_residents.has(rid):
			out.append(int(slot.get("index", 0)))
	return out


static func _speaker_fallback(resident_id: String, residents_map: Dictionary) -> String:
	if resident_id.is_empty():
		return ""
	if residents_map.has(resident_id):
		return str((residents_map[resident_id] as Dictionary).get("name", resident_id.capitalize()))
	return resident_id.capitalize()


static func _fnv1a_31(text: String) -> int:
	var h: int = 2166136261
	var bytes := text.to_utf8_buffer()
	for b in bytes:
		h = ((h ^ int(b)) * 16777619) & 0xFFFFFFFF
	return h & 0x7FFFFFFF
