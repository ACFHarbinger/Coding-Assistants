extends Control

## T0 Annex camp screen (issue #176, slice-sized hub piece).
## Reads a frozen rp-profile@1 snapshot and shows the two persistent currencies, the
## Charlotte-Scarlett pair meter with its locked hint, and a still-based scene gallery stub.
## T0 only: no explicit assets, no shop, no base building. Numbers below are placeholders.

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const PROFILE_SCHEMA := "rp-profile@1"
const DEFAULT_PROFILE := "res://data/profiles/presets/mid.json"
const PAIR_KEY := "charlotte_scarlett"
## Placeholder meter thresholds (the spec names four thresholds, values not decided).
const PAIR_THRESHOLDS: Array[int] = [1, 2, 3, 4]
## Gallery stub: each slot opens at a pair-meter threshold. T1 fallback text stands in
## until a still exists; a T2 overlay is never required to open a slot.
const GALLERY_SLOTS: Array[Dictionary] = [
	{"id": "field_notes", "unlock_at": 1},
	{"id": "marginalia", "unlock_at": 2},
	{"id": "rest_hours", "unlock_at": 3},
	{"id": "duet", "unlock_at": 4},
]

var _profile: Dictionary = {}


static func parse_profile(text: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(text) != OK or typeof(json.data) != TYPE_DICTIONARY:
		return {}
	var dict := json.data as Dictionary
	if str(dict.get("schema", "")) != PROFILE_SCHEMA:
		return {}
	return dict


static func load_profile(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	return parse_profile(FileAccess.get_file_as_string(path))


static func pair_level(profile: Dictionary) -> int:
	var rel: Variant = profile.get("relationships", {})
	if typeof(rel) != TYPE_DICTIONARY:
		return 0
	return maxi(0, int((rel as Dictionary).get(PAIR_KEY, 0)))


static func next_threshold(level: int) -> int:
	for threshold in PAIR_THRESHOLDS:
		if level < threshold:
			return threshold
	return -1


static func slot_unlocked(slot: Dictionary, level: int) -> bool:
	return level >= int(slot.get("unlock_at", 99))


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)
	GameI18n.install_csv()
	show_profile(load_profile(DEFAULT_PROFILE))


func show_profile(profile: Dictionary) -> void:
	_profile = profile
	var level := pair_level(profile)
	var scrip := maxi(0, int(profile.get("points", 0)))
	var seals := maxi(0, int(profile.get("wins", 0)))
	$Root/Title.text = tr("ui.annex.title")
	$Root/Currencies/Scrip.text = tr("ui.annex.scrip") % scrip
	$Root/Currencies/Seals.text = tr("ui.annex.seals") % seals
	$Root/MeterLabel.text = tr("ui.annex.meter")
	var meter := $Root/Meter as ProgressBar
	meter.max_value = PAIR_THRESHOLDS[PAIR_THRESHOLDS.size() - 1]
	meter.value = mini(level, int(meter.max_value))
	var nxt := next_threshold(level)
	if nxt < 0:
		$Root/MeterHint.text = tr("ui.annex.meter_full")
	else:
		$Root/MeterHint.text = tr("ui.annex.meter_hint") % nxt
	$Root/GalleryLabel.text = tr("ui.annex.gallery")
	_rebuild_gallery(level)


func _rebuild_gallery(level: int) -> void:
	var grid := $Root/Gallery as GridContainer
	for child in grid.get_children():
		grid.remove_child(child)
		child.free()
	for slot in GALLERY_SLOTS:
		var unlocked := slot_unlocked(slot, level)
		var button := Button.new()
		button.name = "Slot_%s" % slot["id"]
		button.custom_minimum_size = Vector2(220, 72)
		button.disabled = not unlocked
		var title := tr("ui.annex.slot.%s" % slot["id"])
		if unlocked:
			button.text = "%s\n%s" % [title, tr("ui.annex.slot_fallback")]
		else:
			button.text = "%s\n%s" % [title, tr("ui.annex.slot_locked") % int(slot["unlock_at"])]
		button.set_meta("tier", "T1")
		button.set_meta("unlocked", unlocked)
		grid.add_child(button)


func gallery_state() -> Dictionary:
	var out := {}
	for child in $Root/Gallery.get_children():
		out[str(child.name)] = bool(child.get_meta("unlocked", false))
	return out
