extends Button

## Presentation stub for one run-map node (T200).
## Loads its cel map icon from game/art/ui/map/png/ via MapIcons with clean fallback.

signal node_selected(node_id: String, node_kind: String)

const MapIconsHelper := preload("res://scripts/map/map_icons.gd")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const _VISITED_MODULATE := Color(0.62, 0.64, 0.72, 0.85)
const _LOCKED_MODULATE := Color(0.45, 0.47, 0.56, 0.65)
const _CURRENT_MODULATE := Color(1.0, 0.94, 0.76, 1.0)

@export var node_kind: String = "battle"
@export var node_id: String = ""
const STATE_LOCKED := "locked"
const STATE_AVAILABLE := "available"
const STATE_VISITED := "visited"
const STATE_CURRENT := "current"
const ALL_STATES: Array[String] = [STATE_LOCKED, STATE_AVAILABLE, STATE_VISITED, STATE_CURRENT]

const _MARK_COLOR := Color(0.96, 0.65, 0.14, 1.0)
const _MARK_DIM := Color(0.8, 0.82, 0.9, 1.0)

@export var node_state: String = "available"

@onready var _icon: TextureRect = $Layout/Icon
@onready var _label: Label = $Layout/KindLabel


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)
	pressed.connect(_on_pressed)
	bind(node_kind, node_id, node_state)


func bind(kind: String, id: String = "", state: String = "available") -> bool:
	node_kind = kind.strip_edges().to_lower()
	node_id = id if not id.is_empty() else node_kind
	node_state = state.strip_edges().to_lower()
	var caption := node_kind.capitalize()
	tooltip_text = caption
	if _label != null:
		_label.text = caption
	var loaded := false
	if _icon != null:
		loaded = MapIconsHelper.apply_to(_icon, node_kind)
	_apply_state()
	return loaded


func set_state(state: String) -> void:
	node_state = state.strip_edges().to_lower()
	_apply_state()


func is_known_state() -> bool:
	return node_state in ALL_STATES


func get_node_kind() -> String:
	return node_kind


func get_node_state() -> String:
	return node_state


func has_icon() -> bool:
	return _icon != null and _icon.visible and _icon.texture != null


func _apply_state() -> void:
	disabled = node_state == "locked"
	var caption := node_kind.capitalize()
	tooltip_text = caption
	if node_state in [STATE_LOCKED, STATE_VISITED, STATE_CURRENT]:
		tooltip_text = "%s (%s)" % [caption, node_state]
	queue_redraw()
	if node_state == "locked":
		modulate = _LOCKED_MODULATE
	elif node_state == "visited":
		modulate = _VISITED_MODULATE
	elif node_state == "current":
		modulate = _CURRENT_MODULATE
	else:
		modulate = Color.WHITE


## Shape markers so state is readable without colour: ring = current,
## tick = visited, bar = locked. Available nodes carry no marker.
func _draw() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	match node_state:
		STATE_CURRENT:
			draw_rect(rect.grow(-2.0), _MARK_COLOR, false, 3.0)
		STATE_VISITED:
			var o := Vector2(size.x - 18.0, 6.0)
			draw_polyline(
				PackedVector2Array([o + Vector2(0, 6), o + Vector2(4, 11), o + Vector2(12, 1)]),
				_MARK_DIM,
				2.5,
				true
			)
		STATE_LOCKED:
			var o := Vector2(size.x - 16.0, 8.0)
			draw_rect(Rect2(o + Vector2(0, 5), Vector2(10, 7)), _MARK_DIM, true)
			draw_arc(o + Vector2(5, 5), 3.5, PI, TAU, 8, _MARK_DIM, 2.0, true)


func _on_pressed() -> void:
	node_selected.emit(node_id, node_kind)
