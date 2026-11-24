class_name RouteLines
extends Control

## Draws the route lines between run-map nodes (UI wiring plan, map step).
## Presentation only: callers hand in node centres, edges and node states.
## Lines are styled by how far the player has travelled along them, and the
## style also differs in width and dashing so state does not rely on colour alone.

const STATE_LOCKED := "locked"
const STATE_AVAILABLE := "available"
const STATE_VISITED := "visited"
const STATE_CURRENT := "current"

const EDGE_TRAVELLED := "travelled"  # both ends visited/current
const EDGE_OPEN := "open"  # leads from the player's position to a choice
const EDGE_LOCKED := "locked"  # everything else

const _COLORS := {
	EDGE_TRAVELLED: Color(0.96, 0.65, 0.14, 1.0),
	EDGE_OPEN: Color(0.96, 0.96, 0.93, 0.9),
	EDGE_LOCKED: Color(0.31, 0.33, 0.42, 0.7),
}
const _WIDTHS := {EDGE_TRAVELLED: 4.0, EDGE_OPEN: 3.0, EDGE_LOCKED: 2.0}
const _DASH := 10.0
const _GAP := 8.0

var _centers: Dictionary = {}
var _edges: Array = []
var _states: Dictionary = {}


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## centers: node_id -> Vector2 (in this control's local space).
## edges: Array of [from_id, to_id] pairs. states: node_id -> state string.
## Edges that name an unknown id are skipped. Returns the drawable edge count.
func set_routes(centers: Dictionary, edges: Array, states: Dictionary = {}) -> int:
	_centers = centers.duplicate()
	_edges = edges.duplicate(true)
	_states = states.duplicate()
	queue_redraw()
	return drawable_edge_count()


## Takes centres and states from map_node instances laid out under the same parent.
func set_routes_from_nodes(nodes: Array, edges: Array) -> int:
	var centers := {}
	var states := {}
	for node in nodes:
		if node is Control:
			var id := str(node.get("node_id"))
			centers[id] = _local_center(node as Control)
			states[id] = str(node.get("node_state"))
	return set_routes(centers, edges, states)


func set_node_state(node_id: String, state: String) -> void:
	_states[node_id] = state.strip_edges().to_lower()
	queue_redraw()


func drawable_edge_count() -> int:
	var count := 0
	for edge in _edges:
		if _edge_ends(edge).size() == 2:
			count += 1
	return count


func edge_state_for(from_id: String, to_id: String) -> String:
	return edge_state(str(_states.get(from_id, STATE_LOCKED)), str(_states.get(to_id, STATE_LOCKED)))


static func edge_state(from_state: String, to_state: String) -> String:
	var travelled := [STATE_VISITED, STATE_CURRENT]
	if from_state in travelled and to_state in travelled:
		return EDGE_TRAVELLED
	if from_state in travelled and to_state == STATE_AVAILABLE:
		return EDGE_OPEN
	return EDGE_LOCKED


func _local_center(node: Control) -> Vector2:
	var pos := node.position
	if node.get_parent() != get_parent():
		pos = node.get_global_rect().position - get_global_rect().position
	return pos + node.size * 0.5


func _edge_ends(edge: Variant) -> Array:
	if not (edge is Array) or (edge as Array).size() < 2:
		return []
	var a := str(edge[0])
	var b := str(edge[1])
	if not _centers.has(a) or not _centers.has(b) or a == b:
		return []
	return [_centers[a], _centers[b]]


func _draw() -> void:
	# Draw least-important edges first so travelled lines stay on top.
	for kind in [EDGE_LOCKED, EDGE_OPEN, EDGE_TRAVELLED]:
		for edge in _edges:
			var ends := _edge_ends(edge)
			if ends.is_empty():
				continue
			if edge_state_for(str(edge[0]), str(edge[1])) != kind:
				continue
			_draw_edge(ends[0], ends[1], kind)


func _draw_edge(from: Vector2, to: Vector2, kind: String) -> void:
	var color: Color = _COLORS[kind]
	var width: float = _WIDTHS[kind]
	if kind == EDGE_LOCKED:
		var length := from.distance_to(to)
		var dir := (to - from).normalized()
		var at := 0.0
		while at < length:
			var end := minf(at + _DASH, length)
			draw_line(from + dir * at, from + dir * end, color, width, true)
			at += _DASH + _GAP
	else:
		draw_line(from, to, color, width, true)
