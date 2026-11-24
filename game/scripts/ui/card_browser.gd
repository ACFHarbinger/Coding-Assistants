extends Control

const CARD_SCENE := preload("res://scenes/ui/card_frame.tscn")
const CardClipsHelper := preload("res://scripts/ui/card_clips.gd")
const FocusOrder := preload("res://scripts/ui/focus_order.gd")
const IconsHelper := preload("res://scripts/ui/icons.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

var _kind_filter := "all"
var _cost_filter := -1
var _selected_id := ""
var _cards: Array[Dictionary] = []
var _clip_ids: PackedStringArray = PackedStringArray()
var _clip_index := 0
var _active_clip_id := ""
var _clip_paused := false
var _clip_play_token := 0
var _kind_group := ButtonGroup.new()
var _cost_group := ButtonGroup.new()
var _return_action: Callable = func() -> void:
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func _ready() -> void:
	GameI18n.install_csv()
	WidgetThemeHelper.hydrate(theme)
	_kind_group.allow_unpress = false
	_cost_group.allow_unpress = false
	$Root/Header/Back.text = tr("ui.back")
	$Root/Header/Back.pressed.connect(_back)
	$Root/Header/Title.text = tr("ui.card_browser.title")
	_bind_clip_controls()
	_bind_filters()
	_cards = CardCatalogView.load_all()
	if not _cards.is_empty():
		_selected_id = str(_cards[0].get("id", ""))
	_populate()
	($Root/Header/Back as Control).grab_focus()


func set_return_action(action: Callable) -> void:
	_return_action = action


func selected_id() -> String:
	return _selected_id


func visible_ids() -> PackedStringArray:
	var ids := PackedStringArray()
	for card in _visible_cards():
		ids.append(str(card.get("id", "")))
	return ids


func set_kind_filter(kind: String) -> void:
	_kind_filter = kind
	_populate()


func set_cost_filter(cost: int) -> void:
	_cost_filter = cost
	_populate()


func focus_card(card_id: String) -> void:
	_selected_id = card_id
	_refresh_inspector()
	_highlight_grid()


func inspector_target_text() -> String:
	return $Root/Body/Inspector/TargetRow/TargetMode.text


func inspector_title_text() -> String:
	return $Root/Body/Inspector/CardTitle.text


func inspector_tier_text() -> String:
	return $Root/Body/Inspector/Tier.text


func inspector_cost_text() -> String:
	return $Root/Body/Inspector/CostRow/Cost.text


func inspector_effects_text() -> String:
	return $Root/Body/Inspector/Effects.text


func inspector_face_composure() -> String:
	return $Root/Body/Inspector/FaceComposureRow/FaceComposure.text


func inspector_face_abandon() -> String:
	return $Root/Body/Inspector/FaceAbandonRow/FaceAbandon.text


func active_clip_id() -> String:
	return _active_clip_id


func active_clip_variants() -> PackedStringArray:
	return _clip_ids


func clip_panel_visible() -> bool:
	return has_node("Root/Body/ClipPanel") and ($Root/Body/ClipPanel as Control).visible


func get_clip_player() -> VideoStreamPlayer:
	if not has_node("Root/Body/ClipPanel/ClipBox/Stage/Player"):
		return null
	return $Root/Body/ClipPanel/ClipBox/Stage/Player as VideoStreamPlayer


func is_clip_playing() -> bool:
	var player := get_clip_player()
	return player != null and player.is_playing() and not player.paused


func toggle_clip_playback() -> bool:
	var player := get_clip_player()
	if player == null or player.stream == null:
		return false
	_clip_paused = not _clip_paused
	player.paused = _clip_paused
	if not _clip_paused and not player.is_playing():
		player.play()
	_update_clip_buttons()
	return not _clip_paused


func cycle_clip_variant() -> String:
	if _clip_ids.size() <= 1:
		return _active_clip_id
	_clip_index = (_clip_index + 1) % _clip_ids.size()
	_load_active_clip()
	return _active_clip_id


func _back() -> void:
	_return_action.call()


func _wire_focus() -> void:
	var chain: Array[Control] = []
	FocusOrder.collect($Root/Header/Back, chain)
	for node_name in ["All", "Shared", "Allure", "CostAll", "Cost0", "Cost1", "Cost2"]:
		FocusOrder.collect($Root/Filters.get_node(node_name) as Control, chain)
	for node in $Root/Body/Scroll/Grid.get_children():
		FocusOrder.collect(node as Control, chain)
	FocusOrder.collect($Root/Body/Inspector/Preview as Control, chain)
	if clip_panel_visible():
		var play_btn := $Root/Body/ClipPanel/ClipBox/Controls/PlayToggle as Control
		var next_btn := $Root/Body/ClipPanel/ClipBox/Controls/VariantNext as Control
		FocusOrder.collect(play_btn, chain)
		if next_btn.visible:
			FocusOrder.collect(next_btn, chain)
	FocusOrder.link(chain)


func _bind_clip_controls() -> void:
	if not has_node("Root/Body/ClipPanel"):
		return
	$Root/Body/ClipPanel/ClipBox/ClipTitle.text = tr("ui.card_browser.clip.title")
	($Root/Body/ClipPanel/ClipBox/Controls/PlayToggle as Button).pressed.connect(
		toggle_clip_playback
	)
	($Root/Body/ClipPanel/ClipBox/Controls/VariantNext as Button).pressed.connect(
		cycle_clip_variant
	)


func _bind_filters() -> void:
	var bar: HBoxContainer = $Root/Filters
	_wire_filter(bar.get_node("All"), "all", -1, "ui.card_browser.filter.all")
	_wire_filter(bar.get_node("Shared"), "shared", -1, "ui.card_browser.filter.shared")
	var proto_filter := "ui.card_browser.filter.stance"
	var proto_kind := "stance"
	if not SessionSettings.is_stance():
		proto_filter = "ui.card_browser.filter.allure"
		proto_kind = "allure"
	_wire_filter(bar.get_node("Allure"), proto_kind, -1, proto_filter)
	_wire_filter(bar.get_node("CostAll"), "all", -1, "ui.card_browser.filter.cost_all")
	_wire_filter(bar.get_node("Cost0"), "", 0, "ui.card_browser.filter.cost_0")
	_wire_filter(bar.get_node("Cost1"), "", 1, "ui.card_browser.filter.cost_1")
	_wire_filter(bar.get_node("Cost2"), "", 2, "ui.card_browser.filter.cost_2")


func _wire_filter(button: Button, kind: String, cost: int, key: String) -> void:
	button.toggle_mode = true
	if (
		button == $Root/Filters/All
		or button == $Root/Filters/Shared
		or button == $Root/Filters/Allure
	):
		button.button_group = _kind_group
	else:
		button.button_group = _cost_group
	button.text = tr(key)
	button.pressed.connect(
		func() -> void:
			if (
				button == $Root/Filters/All
				or button == $Root/Filters/Shared
				or button == $Root/Filters/Allure
			):
				_kind_filter = kind
			if button == $Root/Filters/CostAll:
				_cost_filter = -1
			elif cost >= 0:
				_cost_filter = cost
			_populate()
	)


func _visible_cards() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for card in _cards:
		if not _matches_kind(card, _kind_filter):
			continue
		if _cost_filter >= 0 and int(card.get("cost", -1)) != _cost_filter:
			continue
		out.append(card)
	return out


func _matches_kind(card: Dictionary, kind: String) -> bool:
	if kind == "shared":
		return CardCatalogView.is_shared_primitive(card)
	if kind == "allure":
		return CardCatalogView.is_allure_hook(card)
	if kind == "stance":
		return CardCatalogView.is_stance_card(card)
	return true


func _kind_count(kind: String) -> int:
	var total := 0
	for card in _cards:
		if _matches_kind(card, kind):
			total += 1
	return total


func _refresh_filter_labels() -> void:
	var bar: HBoxContainer = $Root/Filters
	_set_kind_chip(bar.get_node("All"), "ui.card_browser.filter.all", "all")
	_set_kind_chip(bar.get_node("Shared"), "ui.card_browser.filter.shared", "shared")
	if SessionSettings.is_stance():
		_set_kind_chip(bar.get_node("Allure"), "ui.card_browser.filter.stance", "stance")
	else:
		_set_kind_chip(bar.get_node("Allure"), "ui.card_browser.filter.allure", "allure")
	_set_cost_chip(bar.get_node("CostAll"), "ui.card_browser.filter.cost_all", -1)
	_set_cost_chip(bar.get_node("Cost0"), "ui.card_browser.filter.cost_0", 0)
	_set_cost_chip(bar.get_node("Cost1"), "ui.card_browser.filter.cost_1", 1)
	_set_cost_chip(bar.get_node("Cost2"), "ui.card_browser.filter.cost_2", 2)


func _set_kind_chip(button: Button, key: String, kind: String) -> void:
	var caption: String = tr("ui.card_browser.filter.n") % [tr(key), _kind_count(kind)]
	button.text = _marked(caption, _kind_filter == kind)
	if _kind_filter == kind:
		button.button_pressed = true


func _set_cost_chip(button: Button, key: String, cost: int) -> void:
	var active := _cost_filter == cost
	if cost < 0:
		active = _cost_filter < 0
	button.text = _marked(tr(key), active)
	if active:
		button.button_pressed = true


func _marked(caption: String, active: bool) -> String:
	if active:
		return tr("ui.card_browser.filter.on") % caption
	return caption


func _populate() -> void:
	var grid: GridContainer = $Root/Body/Scroll/Grid
	_free_children(grid)
	var visible := _visible_cards()
	if visible.is_empty():
		_selected_id = ""
	elif _selected_id.is_empty() or not _id_in(visible, _selected_id):
		_selected_id = str(visible[0].get("id", ""))
	for card in visible:
		var frame: Button = CARD_SCENE.instantiate()
		var card_id := str(card.get("id", ""))
		frame.bind(card, true)
		frame.set_armed(card_id == _selected_id)
		frame.pressed.connect(func() -> void: focus_card(card_id))
		grid.add_child(frame)
	$Root/Header/Count.text = tr("ui.card_browser.count") % visible.size()
	_refresh_filter_labels()
	_refresh_inspector()
	_wire_focus()


func _highlight_grid() -> void:
	var grid: GridContainer = $Root/Body/Scroll/Grid
	var ids := visible_ids()
	for i in grid.get_child_count():
		var frame: Button = grid.get_child(i)
		if frame.has_method("set_armed"):
			frame.set_armed(i < ids.size() and ids[i] == _selected_id)


func _refresh_inspector() -> void:
	var inspector: Control = $Root/Body/Inspector
	if _selected_id.is_empty():
		inspector.get_node("CardTitle").text = ""
		inspector.get_node("FaceComposureRow").visible = false
		inspector.get_node("FaceAbandonRow").visible = false
		_refresh_clip_preview("")
		return
	var card: Dictionary = CardCatalogView.load_card(_selected_id)
	var preview: Button = inspector.get_node("Preview")
	if preview.has_method("bind"):
		preview.bind(card, true)
	inspector.get_node("CardTitle").text = tr("card." + _selected_id)
	IconsHelper.apply_to(inspector.get_node("CostRow/Icon") as TextureRect, IconsHelper.COST)
	inspector.get_node("CostRow/Cost").text = tr("ui.card_browser.cost") % int(card.get("cost", 0))
	var mode: String = CardCatalogView.target_mode(card)
	IconsHelper.apply_to(
		inspector.get_node("TargetRow/Icon") as TextureRect, IconsHelper.target_icon_id(mode)
	)
	inspector.get_node("TargetRow/TargetMode").text = (
		tr("ui.card_browser.target_mode") % tr("card.target." + mode)
	)
	inspector.get_node("Effects").text = _effect_text(card)
	inspector.get_node("Condition").text = (
		"%s %s" % [tr("ui.card_browser.condition"), CardCatalogView.condition_text(card)]
	)
	var flips: bool = CardCatalogView.flips_stance(card)
	var flip_value := "ui.card_browser.stance_flip.none"
	if flips:
		flip_value = "ui.card_browser.stance_flip.yes"
	(
		IconsHelper
		. apply_to(
			inspector.get_node("StanceFlipRow/Icon") as TextureRect,
			IconsHelper.STANCE_FLIP if flips else "",
		)
	)
	inspector.get_node("StanceFlipRow/StanceFlip").text = (
		"%s %s" % [tr("ui.card_browser.stance_flip"), tr(flip_value)]
	)
	var face_a_row: Control = inspector.get_node("FaceComposureRow")
	var face_b_row: Control = inspector.get_node("FaceAbandonRow")
	var face_a: Label = inspector.get_node("FaceComposureRow/FaceComposure")
	var face_b: Label = inspector.get_node("FaceAbandonRow/FaceAbandon")
	if CardFace.has_faces(card):
		face_a_row.visible = true
		face_b_row.visible = true
		IconsHelper.apply_to(
			inspector.get_node("FaceComposureRow/Icon") as TextureRect, IconsHelper.FACE_COMPOSURE
		)
		IconsHelper.apply_to(
			inspector.get_node("FaceAbandonRow/Icon") as TextureRect, IconsHelper.FACE_ABANDON
		)
		face_a.text = (
			"%s %s"
			% [
				tr("ui.card_browser.face.composure"),
				CardFace.face_text(card, CardFace.FACE_COMPOSURE),
			]
		)
		face_b.text = (
			"%s %s"
			% [
				tr("ui.card_browser.face.abandon"),
				CardFace.face_text(card, CardFace.FACE_ABANDON),
			]
		)
	else:
		face_a_row.visible = false
		face_b_row.visible = false
		face_a.text = ""
		face_b.text = ""
	var tier := AssetManifest.get_tier("card." + _selected_id + ".art")
	inspector.get_node("Tier").text = tr("ui.card_browser.tier") % _tier_phrase(tier)
	inspector.get_node("Manifest").text = (
		tr("ui.card_browser.manifest") % ("card." + _selected_id + ".art")
	)
	inspector.get_node("DeckStart").text = (
		tr("ui.card_browser.deck.start")
		% CardCatalogView.deck_count(SessionSettings.start_deck_path(), _selected_id)
	)
	inspector.get_node("DeckFull").text = (
		tr("ui.card_browser.deck.full")
		% CardCatalogView.deck_count(SessionSettings.deck_path(), _selected_id)
	)
	_refresh_clip_preview(_selected_id)


func _refresh_clip_preview(card_id: String) -> void:
	if not has_node("Root/Body/ClipPanel"):
		return
	var panel: Control = $Root/Body/ClipPanel
	_clip_ids = CardClipsHelper.locked_clip_ids_for_card(card_id)
	_clip_index = 0
	_clip_paused = false
	if _clip_ids.is_empty():
		_clip_play_token += 1
		_active_clip_id = ""
		var player := get_clip_player()
		if player != null:
			player.stop()
			player.paused = false
			player.stream = null
		panel.visible = false
		_wire_focus()
		return
	panel.visible = true
	_load_active_clip()
	_wire_focus()


func _load_active_clip() -> void:
	if _clip_ids.is_empty():
		return
	_clip_index = clampi(_clip_index, 0, _clip_ids.size() - 1)
	var clip_id := _clip_ids[_clip_index]
	var stream := AssetManifest.load_video_stream(clip_id, true)
	var player := get_clip_player()
	if stream == null or player == null:
		_active_clip_id = ""
		($Root/Body/ClipPanel as Control).visible = false
		return
	_active_clip_id = clip_id
	_clip_paused = false
	_clip_play_token += 1
	var token := _clip_play_token
	var stage := $Root/Body/ClipPanel/ClipBox/Stage as AspectRatioContainer
	stage.ratio = CardClipsHelper.clip_aspect_ratio(clip_id)
	player.stop()
	player.paused = false
	player.stream = stream
	player.loop = true
	$Root/Body/ClipPanel/ClipBox/ClipTitle.text = tr("ui.card_browser.clip.title")
	$Root/Body/ClipPanel/ClipBox/ClipId.text = tr("ui.card_browser.clip.id") % clip_id
	var meta := AssetManifest.get_asset_meta(clip_id)
	$Root/Body/ClipPanel/ClipBox/ClipMeta.text = (
		tr("ui.card_browser.clip.meta")
		% [
			int(meta.get("width", 480)),
			int(meta.get("height", 640)),
			int(meta.get("frames", 0)),
			int(meta.get("fps", 16)),
		]
	)
	_update_clip_buttons()
	_start_clip_playback.call_deferred(token)


func _update_clip_buttons() -> void:
	if not has_node("Root/Body/ClipPanel"):
		return
	var play_btn := $Root/Body/ClipPanel/ClipBox/Controls/PlayToggle as Button
	play_btn.text = tr("ui.card_browser.clip.play") if _clip_paused else tr("ui.card_browser.clip.pause")
	var next_btn := $Root/Body/ClipPanel/ClipBox/Controls/VariantNext as Button
	next_btn.visible = _clip_ids.size() > 1
	if next_btn.visible:
		next_btn.text = tr("ui.card_browser.clip.variant") % CardClipsHelper.variant_label(_active_clip_id)


func _start_clip_playback(token: int) -> void:
	if not is_inside_tree():
		return
	await get_tree().process_frame
	if not is_instance_valid(self) or not is_inside_tree():
		return
	if token != _clip_play_token:
		return
	var player := get_clip_player()
	if player != null and player.stream != null and not _clip_paused:
		player.play()


func _effect_text(card: Dictionary) -> String:
	var lines := CardCatalogView.effect_lines(card)
	if CardFace.has_faces(card):
		return "\n".join(lines)
	var labeled := PackedStringArray()
	for i in lines.size():
		var key := "ui.card_browser.effect.secondary"
		if i == 0:
			key = "ui.card_browser.effect.primary"
		labeled.append(tr(key) % lines[i])
	return "\n".join(labeled)


func _tier_phrase(tier: String) -> String:
	if tier == "T0":
		return tr("ui.card_browser.tier.t0")
	if tier == "T1":
		return tr("ui.card_browser.tier.t1")
	if tier == "T2":
		return tr("ui.card_browser.tier.t2")
	return tier


func _id_in(cards: Array[Dictionary], card_id: String) -> bool:
	for card in cards:
		if str(card.get("id", "")) == card_id:
			return true
	return false


func _free_children(host: Node) -> void:
	for node in host.get_children():
		host.remove_child(node)
		node.queue_free()
