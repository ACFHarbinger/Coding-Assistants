extends Button

## Presentation card. Cost and body come from card JSON / i18n, not rules.

signal drag_released(global_pos)

const DISABLED_MODULATE := Color(0.305882, 0.32549, 0.415686, 0.65)
const ARMED_BORDER := Color(0.960784, 0.65098, 0.137255, 1)
const IDLE_BORDER := Color(0.0705882, 0.0745098, 0.109804, 1)

var _armed := false
var _drag_origin := Vector2.ZERO
var _dragging := false


func bind(card: Dictionary, playable: bool, stance: int = 0) -> void:
	var data := card
	var card_id := str(card.get("id", ""))
	if not card.has("cost"):
		var loaded: Dictionary = CardCatalogView.load_card(card_id)
		if not loaded.is_empty():
			data = loaded
	var face: Dictionary = CardFace.active_face(data, stance)
	card_id = str(face.get("id", card_id))
	$Layout/Top/Title.text = tr("card." + card_id)
	tooltip_text = tr("card." + card_id)
	disabled = not playable
	modulate = Color.WHITE if playable else DISABLED_MODULATE
	$Layout/Top/Cost.text = str(face.get("cost", data.get("cost", "")))
	$Layout/Body.text = tr("card." + card_id + ".text")
	_bind_art(card_id)
	set_armed(_armed)


func set_armed(armed: bool) -> void:
	_armed = armed
	var box := StyleBoxFlat.new()
	box.bg_color = Color(0.964706, 0.956863, 0.933333, 1)
	box.set_border_width_all(3 if armed else 2)
	box.border_color = ARMED_BORDER if armed else IDLE_BORDER
	box.set_corner_radius_all(6)
	box.content_margin_left = 8
	box.content_margin_top = 8
	box.content_margin_right = 8
	box.content_margin_bottom = 8
	add_theme_stylebox_override("normal", box)
	add_theme_stylebox_override("hover", box)
	add_theme_stylebox_override("pressed", box)
	add_theme_stylebox_override("disabled", box)
	add_theme_stylebox_override("focus", box)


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
