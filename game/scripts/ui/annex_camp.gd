extends Control

## T0 Annex camp screen (issues #176, #182, #185, #190, #195; slice-sized hub piece).
## Reads the persisted `rp-profile@1` under `user://` (safe default when missing
## or invalid), shows the two persistent currencies, the Charlotte-Scarlett pair
## meter with its locked hint, a still-based gallery stub, the wings, residents
## and services from `game/data/hub/annex_wings.json` with lock states derived
## from `meta_unlocks`, deterministic T0 resident barks (with bond-gated lines
## hidden until the pair meter allows them), per-wing level-up purchases spending
## Scrip and Seals via `ProfileStore` (no refunds), a Back button, and the
## first-run age gate.
## T0 only: still placeholders for scenes, no explicit assets, no refunds.

const AnnexBarksHelper := preload("res://scripts/ui/annex_barks.gd")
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
const SLOT_DATA_PATH := "res://data/hub/scene_slots.json"

var profile_path: String = DEFAULT_PROFILE_PATH
var wings_path: String = DEFAULT_WINGS_PATH
var ascension_path: String = AnnexWingsHelper.DEFAULT_ASCENSION_PATH
var _scene_slots: Array = []
var _profile: Dictionary = {}
var _wings_data: Dictionary = {}
var _ascension_data: Dictionary = {}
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


static func slot_unlocked(
	slot: Dictionary, wing_levels: Dictionary, unlocks: Array, relationships: Dictionary
) -> bool:
	var rule: Dictionary = slot["unlock"]
	if int(wing_levels.get(rule["wing_id"], 0)) < int(rule["min_wing_level"]):
		return false
	for key in rule["required_unlocks"]:
		if not unlocks.has(key):
			return false
	for meter in rule["pair_meters"]:
		if int(relationships.get(meter["pair_id"], 0)) < int(meter["min_level"]):
			return false
	return true


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)
	GameI18n.install_csv()
	if has_node("Root/Back"):
		$Root/Back.text = tr("ui.back")
		$Root/Back.pressed.connect(_back)
	_wings_data = AnnexWingsHelper.load_wings_data(wings_path)
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(SLOT_DATA_PATH))
	if (
		data is Dictionary
		and data.get("schema") == "rp-scene-slots@1"
		and data.get("slots") is Array
	):
		_scene_slots = data["slots"]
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
	if _ascension_data.is_empty():
		_ascension_data = AnnexWingsHelper.load_ascension_data(ascension_path)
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
	if has_node("Root/WingsLabel"):
		$Root/WingsLabel.text = tr("ui.annex.wings")
	_rebuild_wings(profile)
	_rebuild_gallery(profile)
	if _first_run_gated:
		_set_annex_usable(false)
	_wire_focus()


func _rebuild_gallery(profile: Dictionary) -> void:
	var grid := $Root/GalleryScroll/Gallery as GridContainer
	for child in grid.get_children():
		grid.remove_child(child)
		child.free()
	var wing_levels := {}
	for wing in _wing_states:
		wing_levels[wing["id"]] = wing["level"]
	var unlocks: Array = profile.get("meta_unlocks", []).duplicate()
	# Older presets may only store the highest purchased level of each wing.
	for wing in _wings_data.get("wings", []):
		for level in wing["levels"]:
			if int(level["level"]) <= int(wing_levels.get(wing["id"], 0)):
				unlocks.append(level["profile_unlock_key"])
	for slot in _scene_slots:
		var unlocked := slot_unlocked(slot, wing_levels, unlocks, profile.get("relationships", {}))
		var id := str(slot["id"])
		var button := Button.new()
		button.name = id.replace(":", "_")
		button.custom_minimum_size = Vector2(220, 72)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.disabled = _first_run_gated or not unlocked
		var title := tr("ui.annex." + id.replace(":", "."))
		var status := tr("ui.annex.slot_available") if unlocked else tr("ui.annex.wing.locked")
		button.text = "%s · %s\n%s" % [title, status, tr("ui.annex.slot_fallback")]
		button.set_meta("slot_id", id)
		button.set_meta("tier", slot["t1_fallback"]["tier"])
		button.set_meta("fallback_manifest_id", slot["t1_fallback"]["manifest_id"])
		button.set_meta("unlocked", unlocked)
		grid.add_child(button)


func _rebuild_wings(profile: Dictionary) -> void:
	if not has_node("Root/WingsScroll/Wings"):
		_wing_states = []
		return
	var grid := $Root/WingsScroll/Wings as GridContainer
	_wing_states = AnnexWingsHelper.evaluate_wings(_wings_data, profile)
	var residents_map := _wings_data.get("residents", {}) as Dictionary
	var expected_names := {}
	for entry in _wing_states:
		var wid := str(entry["id"])
		var card_name := "Wing_%s" % wid
		expected_names[card_name] = true
		var card := grid.get_node_or_null(card_name) as PanelContainer
		if card == null:
			card = _create_wing_card(wid)
			grid.add_child(card)
		_update_wing_card(card, entry, residents_map, profile)
	for child in grid.get_children():
		if not expected_names.has(str(child.name)):
			grid.remove_child(child)
			child.queue_free()


func _create_wing_card(wid: String) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "Wing_%s" % wid
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.set_meta("tier", "T0")
	card.set_meta("wing_id", wid)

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
	header.add_child(name_label)

	var cat_label := Label.new()
	cat_label.name = "Category"
	header.add_child(cat_label)

	var status_label := Label.new()
	status_label.name = "Status"
	header.add_child(status_label)

	var res_label := Label.new()
	res_label.name = "Residents"
	res_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_child(res_label)

	var svc_label := Label.new()
	svc_label.name = "Services"
	svc_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_child(svc_label)

	var barks := VBoxContainer.new()
	barks.name = "Barks"
	barks.add_theme_constant_override("separation", 2)
	barks.visible = false
	barks.set_meta("tier", "T0")
	body.add_child(barks)

	var greet_label := Label.new()
	greet_label.name = "Greeting"
	greet_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	greet_label.visible = false
	greet_label.set_meta("tier", "T0")
	barks.add_child(greet_label)

	var bond_label := Label.new()
	bond_label.name = "Bond"
	bond_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bond_label.visible = false
	bond_label.set_meta("tier", "T0")
	barks.add_child(bond_label)
	# #194: the Command Table wing carries the ascension dial. Hidden on every
	# other wing; the choice is persisted via SessionSettings and feeds the next
	# run start through the core call in grey_box_fight.
	var ascension := HBoxContainer.new()
	ascension.name = "Ascension"
	ascension.add_theme_constant_override("separation", 8)
	body.add_child(ascension)

	var asc_label := Label.new()
	asc_label.name = "AscensionLabel"
	asc_label.text = tr("ui.annex.ascension")
	ascension.add_child(asc_label)

	var dial := OptionButton.new()
	dial.name = "AscensionDial"
	dial.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	dial.set_meta("tier", "T0")
	dial.set_meta("wing_id", wid)
	dial.item_selected.connect(_on_ascension_selected.bind(wid))
	ascension.add_child(dial)

	var actions := VBoxContainer.new()
	actions.name = "Actions"
	actions.add_theme_constant_override("separation", 4)
	body.add_child(actions)

	var upgrade_btn := Button.new()
	upgrade_btn.name = "Upgrade"
	upgrade_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	upgrade_btn.custom_minimum_size = Vector2(0, 36)
	upgrade_btn.set_meta("tier", "T0")
	upgrade_btn.set_meta("wing_id", wid)
	upgrade_btn.pressed.connect(_on_upgrade_pressed.bind(wid))
	actions.add_child(upgrade_btn)

	var reason_label := Label.new()
	reason_label.name = "Reason"
	reason_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	actions.add_child(reason_label)

	return card


func _update_wing_card(
	card: PanelContainer, entry: Dictionary, residents_map: Dictionary, profile: Dictionary
) -> void:
	var wid := str(entry["id"])
	var category := str(entry["category"])
	var unlocked := bool(entry["unlocked"])
	var cur_level := int(entry["level"])
	var max_level := int(entry["max_level"])
	var next_level := int(entry["next_level"])
	var cost_points := int(entry["cost_points"])
	var cost_wins := int(entry["cost_wins"])
	var missing_points := int(entry["missing_points"])
	var missing_wins := int(entry["missing_wins"])
	var purchase_reason := str(entry["purchase_reason"])
	var can_purchase := bool(entry["can_purchase"])

	card.modulate = Color.WHITE if unlocked else LOCKED_WING_MODULATE
	card.set_meta("category", category)
	card.set_meta("unlocked", unlocked)
	card.set_meta("level", cur_level)
	card.set_meta("max_level", max_level)
	card.set_meta("next_level", next_level)
	card.set_meta("cost_points", cost_points)
	card.set_meta("cost_wins", cost_wins)
	card.set_meta("missing_points", missing_points)
	card.set_meta("missing_wins", missing_wins)
	card.set_meta("purchase_reason", purchase_reason)
	card.set_meta("can_purchase", can_purchase)
	card.set_meta("residents", entry["display_residents"])
	card.set_meta("active_residents", entry["active_residents"])
	card.set_meta("services", entry["display_services"])
	card.set_meta("active_services", entry["active_services"])

	var name_label := card.get_node("Body/Header/Name") as Label
	name_label.text = AnnexWingsHelper.translate_or_fallback(
		AnnexWingsHelper.wing_name_key(wid), str(entry["name"])
	)
	var cat_label := card.get_node("Body/Header/Category") as Label
	cat_label.text = AnnexWingsHelper.translate_or_fallback(
		AnnexWingsHelper.category_key(category), category.capitalize()
	)
	var status_label := card.get_node("Body/Header/Status") as Label
	if unlocked:
		status_label.text = tr("ui.annex.wing.level") % [cur_level, max_level]
	else:
		status_label.text = tr("ui.annex.wing.locked")
	var res_label := card.get_node("Body/Residents") as Label
	res_label.text = (
		tr("ui.annex.wing.residents")
		% _format_residents(entry["display_residents"] as PackedStringArray, residents_map)
	)
	var svc_label := card.get_node("Body/Services") as Label
	svc_label.text = (
		tr("ui.annex.wing.services")
		% _format_services(entry["display_services"] as PackedStringArray)
	)
	_update_wing_barks(card, entry, residents_map, profile)
	_update_ascension_dial(card, wid, unlocked)
	var upgrade_btn := card.get_node("Body/Actions/Upgrade") as Button
	upgrade_btn.text = _format_upgrade_button(cur_level, next_level, cost_points, cost_wins)
	upgrade_btn.disabled = _first_run_gated or not can_purchase
	upgrade_btn.set_meta("can_purchase", can_purchase)
	upgrade_btn.set_meta("purchase_reason", purchase_reason)
	upgrade_btn.set_meta("next_level", next_level)
	upgrade_btn.set_meta("cost_points", cost_points)
	upgrade_btn.set_meta("cost_wins", cost_wins)
	var reason_label := card.get_node("Body/Actions/Reason") as Label
	var reason_text := _format_purchase_reason(purchase_reason, missing_points, missing_wins)
	reason_label.text = reason_text
	reason_label.visible = not reason_text.is_empty()


## #194: populate the Command Table ascension dial with the ladder levels
## unlocked by the profile's career wins (Exam Seals). The persisted choice is
## re-selected when still unlocked, otherwise the highest unlocked level.
func _update_ascension_dial(card: PanelContainer, wid: String, unlocked: bool) -> void:
	var asc_row := card.get_node("Body/Ascension") as HBoxContainer
	if wid != "command":
		asc_row.visible = false
		return
	asc_row.visible = true
	var dial := asc_row.get_node("AscensionDial") as OptionButton
	var wins := maxi(0, int(_profile.get("wins", 0)))
	var levels := AnnexWingsHelper.unlocked_ascension_levels(_ascension_data, wins)
	dial.clear()
	for entry in levels:
		dial.add_item(
			(
				tr("ui.annex.ascension.entry")
				% [int(entry["difficulty_step"]), int(entry["enemy_stat_pct"])]
			)
		)
		dial.set_item_metadata(dial.item_count - 1, int(entry["wins"]))
	if dial.item_count == 0:
		dial.disabled = true
		card.set_meta("ascension_wins", -1)
		return
	var chosen := SessionSettings.get_ascension_wins()
	var sel := dial.item_count - 1
	if chosen >= 0:
		for i in dial.item_count:
			var entry_wins := int(dial.get_item_metadata(i))
			var next_wins := (
				int(dial.get_item_metadata(i + 1)) if i + 1 < dial.item_count else 1 << 60
			)
			if entry_wins <= chosen and chosen < next_wins:
				sel = i
				break
	dial.select(sel)
	dial.disabled = _first_run_gated or not unlocked
	card.set_meta("ascension_wins", int(dial.get_item_metadata(sel)))


func _on_ascension_selected(index: int, wing_id: String) -> void:
	if wing_id != "command" or _first_run_gated:
		return
	var card := get_node_or_null("Root/WingsScroll/Wings/Wing_command") as PanelContainer
	if card == null:
		return
	var dial := card.get_node("Body/Ascension/AscensionDial") as OptionButton
	if index < 0 or index >= dial.item_count:
		return
	var wins := int(dial.get_item_metadata(index))
	SessionSettings.set_ascension_wins(wins)
	card.set_meta("ascension_wins", wins)


func purchase_wing(wing_id: String) -> Dictionary:
	if _first_run_gated:
		return {"ok": false, "reason": "first_run_gated", "wing_id": wing_id}
	var result := AnnexWingsHelper.purchase_next_level(_wings_data, _profile, wing_id)
	if not bool(result.get("ok", false)):
		return result
	var updated := result["profile"] as Dictionary
	var save_err := ProfileStore.save_profile(updated, profile_path)
	if save_err != OK:
		return {"ok": false, "reason": "save_failed", "wing_id": wing_id, "error": save_err}
	show_profile(updated)
	_focus_after_purchase(wing_id)
	return result


func _on_upgrade_pressed(wing_id: String) -> void:
	purchase_wing(wing_id)


func _focus_after_purchase(wing_id: String) -> void:
	if _first_run_gated:
		return
	var btn_path := "Root/WingsScroll/Wings/Wing_%s/Body/Actions/Upgrade" % wing_id
	var btn := get_node_or_null(btn_path) as Button
	if btn != null and not btn.disabled:
		btn.grab_focus()
		return
	if has_node("Root/Back"):
		($Root/Back as Control).grab_focus()


func _format_upgrade_cost(cost_points: int, cost_wins: int) -> String:
	if cost_points > 0 and cost_wins > 0:
		return tr("ui.annex.purchase.cost_both") % [cost_points, cost_wins]
	if cost_points > 0:
		return tr("ui.annex.purchase.cost_scrip") % cost_points
	if cost_wins > 0:
		return tr("ui.annex.purchase.cost_seals") % cost_wins
	return tr("ui.annex.purchase.cost_free")


func _format_upgrade_button(
	cur_level: int, next_level: int, cost_points: int, cost_wins: int
) -> String:
	if next_level <= 0:
		return tr("ui.annex.purchase.max_button")
	var cost_text := _format_upgrade_cost(cost_points, cost_wins)
	if cur_level <= 0:
		return tr("ui.annex.purchase.unlock") % [next_level, cost_text]
	return tr("ui.annex.purchase.level_up") % [next_level, cost_text]


func _format_purchase_reason(reason: String, missing_points: int, missing_wins: int) -> String:
	match reason:
		"maxed":
			return tr("ui.annex.purchase.maxed")
		"need_both":
			return tr("ui.annex.purchase.need_both") % [missing_points, missing_wins]
		"need_scrip":
			return tr("ui.annex.purchase.need_scrip") % missing_points
		"need_seals":
			return tr("ui.annex.purchase.need_seals") % missing_wins
		_:
			return ""


func _update_wing_barks(
	card: PanelContainer, entry: Dictionary, residents_map: Dictionary, profile: Dictionary
) -> void:
	var barks := card.get_node_or_null("Body/Barks") as VBoxContainer
	if barks == null:
		return
	var greet_label := barks.get_node("Greeting") as Label
	var bond_label := barks.get_node("Bond") as Label
	var selection := AnnexBarksHelper.select_for_wing(entry, profile, residents_map)
	if selection.is_empty():
		barks.visible = false
		greet_label.visible = false
		greet_label.text = ""
		bond_label.visible = false
		bond_label.text = ""
		card.set_meta("bark_state", {})
		return

	var greet_vis := bool(selection.get("greeting_visible", false))
	var greet_key := str(selection.get("greeting_key", ""))
	var bond_vis := bool(selection.get("bond_visible", false))
	var bond_key := str(selection.get("bond_key", ""))
	var has_prefix := bool(selection.get("has_speaker_prefix", false))
	var speaker := ""
	if not has_prefix:
		var rid := str(selection.get("resident_id", ""))
		speaker = AnnexWingsHelper.translate_or_fallback(
			AnnexWingsHelper.resident_name_key(rid), str(selection.get("speaker_fallback", ""))
		)

	if greet_vis and not greet_key.is_empty():
		var line: String = TranslationServer.translate(greet_key)
		if has_prefix:
			greet_label.text = line
		else:
			greet_label.text = tr("ui.annex.bark.speaker") % [speaker, line]
		greet_label.visible = true
	else:
		greet_label.text = ""
		greet_label.visible = false

	if bond_vis and not bond_key.is_empty():
		var bline: String = TranslationServer.translate(bond_key)
		var formatted: String = bline
		if not has_prefix:
			formatted = tr("ui.annex.bark.speaker") % [speaker, bline]
		bond_label.text = tr("ui.annex.bark.bond") % formatted
		bond_label.visible = true
	else:
		bond_label.text = ""
		bond_label.visible = false

	barks.visible = greet_label.visible or bond_label.visible
	card.set_meta("bark_state", selection)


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
	if has_node("Root/GalleryScroll/Gallery"):
		for child in $Root/GalleryScroll/Gallery.get_children():
			if child is Button:
				var btn := child as Button
				var unlocked := bool(btn.get_meta("unlocked", false))
				btn.disabled = (not usable) or (not unlocked)
	if has_node("Root/WingsScroll/Wings"):
		for card in $Root/WingsScroll/Wings.get_children():
			var upgrade := card.get_node_or_null("Body/Actions/Upgrade") as Button
			if upgrade != null:
				var can_buy := bool(upgrade.get_meta("can_purchase", false))
				upgrade.disabled = (not usable) or (not can_buy)


func _wire_focus() -> void:
	var chain: Array[Control] = []
	if has_node("Root/Back"):
		FocusOrder.collect($Root/Back as Control, chain)
	for child in $Root/GalleryScroll/Gallery.get_children():
		if child is Control:
			FocusOrder.collect(child as Control, chain)
	if has_node("Root/WingsScroll/Wings"):
		for card in $Root/WingsScroll/Wings.get_children():
			var upgrade := card.get_node_or_null("Body/Actions/Upgrade")
			if upgrade is Control:
				FocusOrder.collect(upgrade as Control, chain)
	FocusOrder.link(chain)


func _back() -> void:
	_return_action.call()


func gallery_state() -> Dictionary:
	var out := {}
	for child in $Root/GalleryScroll/Gallery.get_children():
		out[str(child.get_meta("slot_id"))] = bool(child.get_meta("unlocked", false))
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
			"next_level": int(child.get_meta("next_level", 0)),
			"cost_points": int(child.get_meta("cost_points", 0)),
			"cost_wins": int(child.get_meta("cost_wins", 0)),
			"missing_points": int(child.get_meta("missing_points", 0)),
			"missing_wins": int(child.get_meta("missing_wins", 0)),
			"purchase_reason": str(child.get_meta("purchase_reason", "")),
			"can_purchase": bool(child.get_meta("can_purchase", false)),
			"category": str(child.get_meta("category", "")),
			"residents": child.get_meta("residents", PackedStringArray()),
			"active_residents": child.get_meta("active_residents", PackedStringArray()),
			"services": child.get_meta("services", PackedStringArray()),
			"active_services": child.get_meta("active_services", PackedStringArray()),
		}
	return out


func barks_state() -> Dictionary:
	var out := {}
	if not has_node("Root/WingsScroll/Wings"):
		return out
	for child in $Root/WingsScroll/Wings.get_children():
		var wid := str(child.get_meta("wing_id", ""))
		if wid.is_empty():
			continue
		var st: Variant = child.get_meta("bark_state", {})
		if typeof(st) == TYPE_DICTIONARY and not (st as Dictionary).is_empty():
			out[wid] = st
	return out
