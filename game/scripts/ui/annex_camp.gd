extends Control

## T0 Annex camp screen (issues #176, #182, #185; slice-sized hub piece).
## Reads the persisted `rp-profile@1` under `user://` (safe default when missing
## or invalid), shows the two persistent currencies, the Charlotte-Scarlett pair
## meter with its locked hint, a still-based gallery stub, the wings, residents
## and services from `game/data/hub/annex_wings.json` with lock states derived
## from `meta_unlocks`, a Back button, and the first-run age gate.
## T0 only: still placeholders for scenes, no shop, no building, no purchases.

const AnnexWingsHelper := preload("res://scripts/ui/annex_wings.gd")
const FocusOrder := preload("res://scripts/ui/focus_order.gd")
const ProfileStore := preload("res://scripts/ui/profile_store.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const PROFILE_SCHEMA := ProfileStore.PROFILE_SCHEMA
const DEFAULT_PROFILE_PATH := ProfileStore.DEFAULT_PATH
const DEFAULT_WINGS_PATH := AnnexWingsHelper.DEFAULT_PATH
const PAIR_KEY := "charlotte_scarlett"
const LOCKED_WING_MODULATE := Color(0.72, 0.74, 0.80, 0.88)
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
var wings_path: String = DEFAULT_WINGS_PATH
var _profile: Dictionary = {}
var _wings_data: Dictionary = {}
var _wing_states: Array[Dictionary] = []
var _first_run_gated: bool = false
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
	_wings_data = AnnexWingsHelper.load_wings_data(wings_path)
	reload_profile()
	_gate_first_run_notice()
	if not _first_run_gated and has_node("Root/Back"):
		($Root/Back as Control).grab_focus()


func _unhandled_input(event: InputEvent) -> void:
	if _first_run_gated:
		return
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
	if _wings_data.is_empty():
		_wings_data = AnnexWingsHelper.load_wings_data(wings_path)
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
	if has_node("Root/WingsLabel"):
		$Root/WingsLabel.text = tr("ui.annex.wings")
	_rebuild_wings(profile)
	if _first_run_gated:
		_set_annex_usable(false)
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
		button.disabled = _first_run_gated or not unlocked
		var title := tr("ui.annex.slot.%s" % slot["id"])
		if unlocked:
			button.text = "%s\n%s" % [title, tr("ui.annex.slot_fallback")]
		else:
			button.text = "%s\n%s" % [title, tr("ui.annex.slot_locked") % int(slot["unlock_at"])]
		button.set_meta("tier", "T1")
		button.set_meta("unlocked", unlocked)
		grid.add_child(button)


func _rebuild_wings(profile: Dictionary) -> void:
	if not has_node("Root/WingsScroll/Wings"):
		_wing_states = []
		return
	var grid := $Root/WingsScroll/Wings as GridContainer
	for child in grid.get_children():
		grid.remove_child(child)
		child.free()
	_wing_states = AnnexWingsHelper.evaluate_wings(_wings_data, profile)
	var residents_map := _wings_data.get("residents", {}) as Dictionary
	for entry in _wing_states:
		var wid := str(entry["id"])
		var category := str(entry["category"])
		var unlocked := bool(entry["unlocked"])
		var cur_level := int(entry["level"])
		var max_level := int(entry["max_level"])

		var card := PanelContainer.new()
		card.name = "Wing_%s" % wid
		card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		card.modulate = Color.WHITE if unlocked else LOCKED_WING_MODULATE
		card.set_meta("tier", "T0")
		card.set_meta("wing_id", wid)
		card.set_meta("category", category)
		card.set_meta("unlocked", unlocked)
		card.set_meta("level", cur_level)
		card.set_meta("max_level", max_level)
		card.set_meta("residents", entry["display_residents"])
		card.set_meta("active_residents", entry["active_residents"])
		card.set_meta("services", entry["display_services"])
		card.set_meta("active_services", entry["active_services"])

		var body := VBoxContainer.new()
		body.name = "Body"
		body.add_theme_constant_override("separation", 4)
		card.add_child(body)

		var header := HBoxContainer.new()
		header.name = "Header"
		header.add_theme_constant_override("separation", 8)
		body.add_child(header)

		var name_label := Label.new()
		name_label.name = "Name"
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		name_label.text = AnnexWingsHelper.translate_or_fallback(
			AnnexWingsHelper.wing_name_key(wid), str(entry["name"])
		)
		header.add_child(name_label)

		var cat_label := Label.new()
		cat_label.name = "Category"
		cat_label.text = AnnexWingsHelper.translate_or_fallback(
			AnnexWingsHelper.category_key(category), category.capitalize()
		)
		header.add_child(cat_label)

		var status_label := Label.new()
		status_label.name = "Status"
		if unlocked:
			status_label.text = tr("ui.annex.wing.level") % [cur_level, max_level]
		else:
			status_label.text = tr("ui.annex.wing.locked")
		header.add_child(status_label)

		var res_label := Label.new()
		res_label.name = "Residents"
		res_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		res_label.text = (
			tr("ui.annex.wing.residents")
			% _format_residents(entry["display_residents"] as PackedStringArray, residents_map)
		)
		body.add_child(res_label)

		var svc_label := Label.new()
		svc_label.name = "Services"
		svc_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		svc_label.text = (
			tr("ui.annex.wing.services")
			% _format_services(entry["display_services"] as PackedStringArray)
		)
		body.add_child(svc_label)

		grid.add_child(card)


func _format_residents(resident_ids: PackedStringArray, residents_map: Dictionary) -> String:
	if resident_ids.is_empty():
		return tr("ui.annex.wing.none")
	var names: PackedStringArray = PackedStringArray()
	for rid in resident_ids:
		var fallback := rid.capitalize()
		if residents_map.has(rid):
			fallback = str((residents_map[rid] as Dictionary).get("name", fallback))
		names.append(
			AnnexWingsHelper.translate_or_fallback(
				AnnexWingsHelper.resident_name_key(rid), fallback
			)
		)
	return ", ".join(names)


func _format_services(service_ids: PackedStringArray) -> String:
	if service_ids.is_empty():
		return tr("ui.annex.wing.none")
	var names: PackedStringArray = PackedStringArray()
	for sid in service_ids:
		var fallback := sid.replace("_", " ").capitalize()
		names.append(
			AnnexWingsHelper.translate_or_fallback(AnnexWingsHelper.service_name_key(sid), fallback)
		)
	return ", ".join(names)


func _gate_first_run_notice() -> void:
	if SessionSettings.is_age_confirmed():
		_first_run_gated = false
		return
	var packed: PackedScene = load("res://scenes/ui/first_run_notice.tscn")
	if packed == null:
		return
	_first_run_gated = true
	_set_annex_usable(false)
	var notice := packed.instantiate()
	notice.name = "FirstRunNotice"
	add_child(notice)
	notice.connect("menu_released", _on_first_run_released)


func _on_first_run_released() -> void:
	_first_run_gated = false
	_set_annex_usable(true)
	if has_node("Root/Back"):
		($Root/Back as Control).grab_focus()


func _set_annex_usable(usable: bool) -> void:
	if has_node("Root/Back"):
		($Root/Back as Button).disabled = not usable
	if has_node("Root/Gallery"):
		for child in $Root/Gallery.get_children():
			if child is Button:
				var btn := child as Button
				var unlocked := bool(btn.get_meta("unlocked", false))
				btn.disabled = (not usable) or (not unlocked)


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


func wings_state() -> Dictionary:
	var out := {}
	if not has_node("Root/WingsScroll/Wings"):
		return out
	for child in $Root/WingsScroll/Wings.get_children():
		var wid := str(child.get_meta("wing_id", ""))
		if wid.is_empty():
			continue
		out[wid] = {
			"unlocked": bool(child.get_meta("unlocked", false)),
			"level": int(child.get_meta("level", 0)),
			"max_level": int(child.get_meta("max_level", 0)),
			"category": str(child.get_meta("category", "")),
			"residents": child.get_meta("residents", PackedStringArray()),
			"active_residents": child.get_meta("active_residents", PackedStringArray()),
			"services": child.get_meta("services", PackedStringArray()),
			"active_services": child.get_meta("active_services", PackedStringArray()),
		}
	return out
