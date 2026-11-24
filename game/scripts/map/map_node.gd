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


func get_node_kind() -> String:
	return node_kind


func get_node_state() -> String:
	return node_state


func has_icon() -> bool:
	return _icon != null and _icon.visible and _icon.texture != null


func _apply_state() -> void:
	disabled = node_state == "locked"
	if node_state == "locked":
		modulate = _LOCKED_MODULATE
	elif node_state == "visited":
		modulate = _VISITED_MODULATE
	elif node_state == "current":
		modulate = _CURRENT_MODULATE
	else:
		modulate = Color.WHITE


func _on_pressed() -> void:
	node_selected.emit(node_id, node_kind)
