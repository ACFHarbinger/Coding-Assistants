extends Control

## Data-driven run map wiring MapData JSON -> map_node.tscn + RouteLines + RelicStrip (#39).

signal node_chosen(node_id: String, node_kind: String)

const MapDataHelper := preload("res://scripts/map/map_data.gd")
const MapNodeScene := preload("res://scenes/map/map_node.tscn")
const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

const _CELL_X := 160.0
const _CELL_Y := 112.0
const _ORIGIN := Vector2(96.0, 24.0)
const _NODE_SIZE := Vector2(88.0, 96.0)

var _map_data: Dictionary = {}
var _node_views: Dictionary = {}

@onready var _title: Label = $Header/Title
@onready var _relic_strip: PanelContainer = $Header/RelicStrip
@onready var _routes: Control = $Board/Routes
@onready var _nodes_host: Control = $Board/Nodes


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)


func load_map_file(path: String = MapDataHelper.DEFAULT_PATH) -> int:
	var loaded := MapDataHelper.load_map(path)
	return bind_map(loaded)


func bind_map(map_dict: Dictionary) -> int:
	_map_data = map_dict.duplicate(true)
	_node_views.clear()
	if _nodes_host == null:
		return 0
	for child in _nodes_host.get_children():
		_nodes_host.remove_child(child)
		child.free()

	if _title != null:
		_title.text = str(_map_data.get("title", ""))
	if _relic_strip != null and _relic_strip.has_method("load_run_relics"):
		var run_id := str(_map_data.get("run_id", ""))
		if not run_id.is_empty():
			_relic_strip.call("load_run_relics", run_id)

	var raw_nodes: Array = _map_data.get("nodes", [])
	var created: Array = []
	for entry in raw_nodes:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = entry
		var nid := str(row.get("id", ""))
		var kind := str(row.get("kind", "battle"))
		var state := str(row.get("state", "locked"))
		var grid_row := int(row.get("row", 0))
		var grid_col := int(row.get("col", 0))

		var btn: Button = MapNodeScene.instantiate()
		btn.name = "MapNode_" + nid
		btn.position = _ORIGIN + Vector2(grid_col * _CELL_X, grid_row * _CELL_Y)
		btn.size = _NODE_SIZE
		btn.node_kind = kind
		btn.node_id = nid
		btn.node_state = state
		_nodes_host.add_child(btn)
		btn.bind(kind, nid, state)
		btn.node_selected.connect(_on_node_selected)
		_node_views[nid] = btn
		created.append(btn)

	if _routes != null and _routes.has_method("set_routes_from_nodes"):
		_routes.call("set_routes_from_nodes", created, _map_data.get("edges", []))
	return created.size()


func node_count() -> int:
	return _node_views.size()


func loaded_node_icon_count() -> int:
	var count := 0
	for view in _node_views.values():
		if view != null and view.has_method("has_icon") and bool(view.call("has_icon")):
			count += 1
	return count


func drawable_edge_count() -> int:
	if _routes != null and _routes.has_method("drawable_edge_count"):
		return int(_routes.call("drawable_edge_count"))
	return 0


func get_node_view(node_id: String) -> Button:
	return _node_views.get(node_id, null) as Button


func get_relic_strip() -> PanelContainer:
	return _relic_strip


func select_node(node_id: String) -> void:
	var before := get_node_view(node_id)
	if before == null:
		return
	var kind := str(before.get("node_kind"))
	_map_data = MapDataHelper.select_node(_map_data, node_id)
	var nodes: Array = _map_data.get("nodes", [])
	var all_views: Array = []
	for entry in nodes:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = entry
		var nid := str(row.get("id", ""))
		var st := str(row.get("state", "locked"))
		var view := get_node_view(nid)
		if view != null:
			view.call("set_state", st)
			all_views.append(view)
	if _routes != null and _routes.has_method("set_routes_from_nodes"):
		_routes.call("set_routes_from_nodes", all_views, _map_data.get("edges", []))
	node_chosen.emit(node_id, kind)


func _on_node_selected(node_id: String, _node_kind: String) -> void:
	select_node(node_id)
