extends Button

## Presentation card. Cost and body come from card JSON / i18n, not rules.

signal drag_released(global_pos)

const IconsHelper := preload("res://scripts/ui/icons.gd")
const CardFramesHelper := preload("res://scripts/ui/card_frames.gd")
const KeywordChipsHelper := preload("res://scripts/ui/keyword_chips.gd")
const DISABLED_MODULATE := Color(0.305882, 0.32549, 0.415686, 0.65)
const ARMED_BORDER := Color(0.960784, 0.65098, 0.137255, 1)
const IDLE_BORDER := Color(0.0705882, 0.0745098, 0.109804, 1)
const HOVER_COMPOSURE := Color(0.305882, 0.533333, 0.901961, 1)
const HOVER_ABANDON := Color(0.878431, 0.32549, 0.32549, 1)
const INSUFFICIENT_COST := Color(0.878431, 0.32549, 0.32549, 1)
const FOCUS_RING := Color(0.960784, 0.65098, 0.137255, 1)

var _armed := false
var _hovered := false
var _stance := 0
var _drag_origin := Vector2.ZERO
var _dragging := false
var _active_key := ""
var _rarity := "common"
var _face_down := false
var _keyword_chip_ids: PackedStringArray = PackedStringArray()
var _cost_font := Color(0.960784, 0.65098, 0.137255, 1)
var _cost_font_saved := false


func bind(card: Dictionary, playable: bool, stance: int = 0, energy: int = -1) -> void:
	_stance = stance
	var data := card
	var card_id := str(card.get("id", ""))
	if not card.has("cost"):
		var loaded: Dictionary = CardCatalogView.load_card(card_id)
		if not loaded.is_empty():
			data = loaded
	card_id = str(data.get("id", card_id))
	var face: Dictionary = CardFace.active_face(data, stance)
	_active_key = CardFace.active_key(data, stance)
	$Layout/Top/Title.text = tr("card." + card_id)
	tooltip_text = tr("card." + card_id)
	disabled = not playable
	modulate = Color.WHITE if playable else DISABLED_MODULATE
	var cost_label: Label = $Layout/Top/Cost
	# Scene amber lives in this same override. A bare remove falls through to paper-on-paper.
	if (
		not _cost_font_saved
		and cost_label.has_theme_color_override("font_color")
		and cost_label.get_theme_color("font_color") != INSUFFICIENT_COST
	):
		_cost_font = cost_label.get_theme_color("font_color")
	_cost_font_saved = true
	var cost_digits := str(face.get("cost", data.get("cost", "")))
	if playable:
		cost_label.text = cost_digits
		mouse_default_cursor_shape = CURSOR_ARROW
	else:
		cost_label.text = tr("battle.card.unplayable") + " " + cost_digits
		mouse_default_cursor_shape = CURSOR_FORBIDDEN
	if energy >= 0 and energy < int(cost_digits):
		cost_label.add_theme_color_override("font_color", INSUFFICIENT_COST)
	else:
		cost_label.remove_theme_color_override("font_color")
		cost_label.add_theme_color_override("font_color", _cost_font)
	var two_faced := CardFace.has_faces(data)
	$Layout/Top/FaceMark.visible = two_faced
	$Layout/OtherFace.visible = two_faced
	if two_faced:
		$Layout/Top/FaceMark.text = tr(CardFace.mark_key(_active_key))
		$Layout/Body.text = CardFace.face_text(data, _active_key)
		$Layout/OtherFace.text = CardFace.face_text(data, CardFace.other_key(_active_key))
	else:
		$Layout/Top/FaceMark.text = ""
		$Layout/Body.text = tr("card." + card_id + ".text")
		$Layout/OtherFace.text = ""
	_bind_icons(data, two_faced)
	_bind_keyword_chips(data)
	_bind_rarity_frame(data)
	_bind_rarity_pip()
	_bind_art(card_id)
	_apply_face_down()
	set_armed(_armed)


func active_face_key() -> String:
	return _active_key


func keyword_chip_ids() -> PackedStringArray:
	return _keyword_chip_ids


func card_rarity() -> String:
	return _rarity


func has_rarity_frame() -> bool:
	if not has_node("RarityFrame"):
		return false
	var patch := get_node("RarityFrame") as NinePatchRect
	return patch != null and patch.visible and patch.texture != null


func has_rarity_pip() -> bool:
	if not has_node("Layout/Top/RarityPip"):
		return false
	var pip := get_node("Layout/Top/RarityPip") as TextureRect
	return pip != null and pip.visible and pip.texture != null


func set_face_down(face_down: bool) -> void:
	_face_down = face_down
	_apply_face_down()


func is_face_down() -> bool:
	return _face_down


func has_card_back() -> bool:
	if not has_node("CardBack"):
		return false
	var back := get_node("CardBack") as TextureRect
	return back != null and back.visible and back.texture != null


func face_mark_text() -> String:
	return $Layout/Top/FaceMark.text


func other_face_visible() -> bool:
	return $Layout/OtherFace.visible


func is_armed() -> bool:
	return _armed


func wants_hover_lift() -> bool:
	return _hovered


func set_armed(armed: bool) -> void:
	_armed = armed
	_apply_border()


func _notification(what: int) -> void:
	if what == NOTIFICATION_MOUSE_ENTER:
		_hovered = true
		_apply_border()
	elif what == NOTIFICATION_MOUSE_EXIT:
		_hovered = false
		_apply_border()


func _apply_border() -> void:
	var box := _make_box(_border_color(), 3 if _armed else 2, true)
	add_theme_stylebox_override("normal", box)
	add_theme_stylebox_override("hover", box)
	add_theme_stylebox_override("pressed", box)
	add_theme_stylebox_override("disabled", box)
	add_theme_stylebox_override("focus", _make_box(FOCUS_RING, 3, false))
	var host := get_parent()
	if host != null and host.has_method("layout_cards"):
		host.layout_cards()


func _make_box(color: Color, width: int, fill: bool) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = Color(0.964706, 0.956863, 0.933333, 1)
	box.draw_center = fill
	box.set_border_width_all(width)
	box.border_color = color
	box.set_corner_radius_all(6)
	box.content_margin_left = 8
	box.content_margin_top = 8
	box.content_margin_right = 8
	box.content_margin_bottom = 8
	return box


func _border_color() -> Color:
	if _armed:
		return ARMED_BORDER
	if _hovered:
		return HOVER_COMPOSURE if _stance == 0 else HOVER_ABANDON
	return IDLE_BORDER


func _gui_input(event: InputEvent) -> void:
	if disabled:
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_drag_origin = event.global_position
			_dragging = false
		elif _dragging:
			drag_released.emit(event.global_position)
			_dragging = false
	elif event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		if _drag_origin.distance_to(event.global_position) > 12.0:
			_dragging = true


func _bind_icons(data: Dictionary, two_faced: bool) -> void:
	var top := $Layout/Top
	if top.has_node("CostIcon"):
		IconsHelper.apply_to(top.get_node("CostIcon") as TextureRect, IconsHelper.COST)
	if top.has_node("TargetIcon"):
		var mode := CardCatalogView.target_mode(data)
		IconsHelper.apply_to(
			top.get_node("TargetIcon") as TextureRect, IconsHelper.target_icon_id(mode)
		)
	if top.has_node("FlipIcon"):
		var flip_id := IconsHelper.STANCE_FLIP if CardCatalogView.flips_stance(data) else ""
		IconsHelper.apply_to(top.get_node("FlipIcon") as TextureRect, flip_id)
	if top.has_node("FaceIcon"):
		var face_id := IconsHelper.face_icon_id(_active_key) if two_faced else ""
		IconsHelper.apply_to(top.get_node("FaceIcon") as TextureRect, face_id)


func _bind_keyword_chips(data: Dictionary) -> void:
	if not has_node("Layout/KeywordChips"):
		_keyword_chip_ids = PackedStringArray()
		return
	var row := get_node("Layout/KeywordChips") as Container
	_keyword_chip_ids = KeywordChipsHelper.populate(row, data, _active_key)


func _bind_rarity_frame(data: Dictionary) -> void:
	_rarity = CardFramesHelper.card_rarity(data)
	if not has_node("RarityFrame"):
		return
	var frame_id := CardFramesHelper.frame_id_for_rarity(_rarity)
	CardFramesHelper.apply_to(get_node("RarityFrame") as NinePatchRect, frame_id)


func _bind_rarity_pip() -> void:
	if not has_node("Layout/Top/RarityPip"):
		return
	CardFramesHelper.apply_rarity_pip(get_node("Layout/Top/RarityPip") as TextureRect, _rarity)


func _apply_face_down() -> void:
	var back := get_node_or_null("CardBack") as TextureRect
	if not _face_down:
		if back != null:
			back.visible = false
		if has_node("Layout"):
			($Layout as Control).visible = true
		if has_node("RarityFrame"):
			var patch := get_node("RarityFrame") as NinePatchRect
			patch.visible = patch.texture != null
		return
	var loaded := CardFramesHelper.apply_card_back(back)
	if loaded:
		if has_node("Layout"):
			($Layout as Control).visible = false
		if has_node("RarityFrame"):
			(get_node("RarityFrame") as NinePatchRect).visible = false


func _bind_art(card_id: String) -> void:
	var art_node: Control = $Layout/Art
	var fallback_node: Control = $Layout/Art/Fallback if $Layout/Art.has_node("Fallback") else null
	var tex := AssetManifest.load_texture("card." + card_id + ".art")
	if tex != null:
		if art_node is TextureRect:
			(art_node as TextureRect).texture = tex
		if fallback_node != null:
			fallback_node.visible = false
	else:
		if art_node is TextureRect:
			(art_node as TextureRect).texture = null
		if fallback_node != null:
			fallback_node.visible = true
