extends Control

## T0 Annex camp screen (issues #176, #182; slice-sized hub piece).
## Reads the persisted `rp-profile@1` under `user://` (safe default when missing
## or invalid) and shows the two persistent currencies, the Charlotte-Scarlett
## pair meter with its locked hint, a still-based gallery stub, and a Back button.
## T0 only: no explicit assets, no shop, no base building. Numbers are placeholders.

const FocusOrder := preload("res://scripts/ui/focus_order.gd")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const PROFILE_SCHEMA := ProfileStore.PROFILE_SCHEMA
const DEFAULT_PROFILE_PATH := ProfileStore.DEFAULT_PATH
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

var profile_path: String = DEFAULT_PROFILE_PATH
var _profile: Dictionary = {}
var _return_action: Callable = func() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


static func parse_profile(text: String) -> Dictionary:
	return ProfileStore.parse_profile(text)


static func load_profile(path: String) -> Dictionary:
	return ProfileStore.load_profile_strict(path)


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
	if has_node("Root/Back"):
		$Root/Back.text = tr("ui.back")
		$Root/Back.pressed.connect(_back)
	reload_profile()
	if has_node("Root/Back"):
		($Root/Back as Control).grab_focus()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("rp_back"):
		_back()
		get_viewport().set_input_as_handled()


func set_return_action(action: Callable) -> void:
	_return_action = action


func reload_profile() -> void:
	show_profile(ProfileStore.load_profile(profile_path))


func current_profile() -> Dictionary:
	return _profile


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
	_wire_focus()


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


func _wire_focus() -> void:
	var chain: Array[Control] = []
	if has_node("Root/Back"):
		FocusOrder.collect($Root/Back as Control, chain)
	for child in $Root/Gallery.get_children():
		if child is Control:
			FocusOrder.collect(child as Control, chain)
	FocusOrder.link(chain)


func _back() -> void:
	_return_action.call()


func gallery_state() -> Dictionary:
	var out := {}
	for child in $Root/Gallery.get_children():
		out[str(child.name)] = bool(child.get_meta("unlocked", false))
	return out
