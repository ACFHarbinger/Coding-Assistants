extends SceneTree

## Headless smoke test for RouteLines and the map_node state markers.

const RouteLinesScript := preload("res://scripts/map/route_lines.gd")
const MapNodeScene := preload("res://scenes/map/map_node.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_assert_edge_states(failures)
	_assert_node_states(failures)
	_assert_route_lines(failures)
	_finish(failures)


func _assert_edge_states(failures: Array[String]) -> void:
	var cases := [
		["visited", "current", "travelled"],
		["visited", "visited", "travelled"],
		["current", "available", "open"],
		["current", "locked", "locked"],
		["available", "locked", "locked"],
		["locked", "locked", "locked"],
	]
	for c in cases:
		var got: String = RouteLinesScript.edge_state(c[0], c[1])
		if got != c[2]:
			failures.append("edge_state(%s,%s) expected %s, got %s" % [c[0], c[1], c[2], got])


func _assert_node_states(failures: Array[String]) -> void:
	var node: Button = MapNodeScene.instantiate()
	root.add_child(node)
	for state in node.ALL_STATES:
		node.bind("battle", "n_" + state, state)
		if node.get_node_state() != state or not node.is_known_state():
			failures.append("map_node state not kept: %s" % state)
		if node.disabled != (state == "locked"):
			failures.append("map_node disabled flag wrong for %s" % state)
		if not node.has_icon():
			failures.append("map_node lost icon in state %s" % state)
	node.set_state("visited")
	if node.get_node_state() != "visited" or node.disabled or not node.tooltip_text.contains("visited"):
		failures.append("set_state(visited) unexpected")
	node.set_state("locked")
	if not node.disabled:
		failures.append("set_state(locked) did not disable")
	node.set_state("available")
	if node.disabled or node.modulate != Color.WHITE:
		failures.append("set_state(available) did not restore")
	node.free()


func _assert_route_lines(failures: Array[String]) -> void:
	var lines: Control = RouteLinesScript.new()
	lines.size = Vector2(400, 300)
	root.add_child(lines)
	if lines.mouse_filter != Control.MOUSE_FILTER_IGNORE:
		failures.append("RouteLines must ignore mouse input")
	var centers := {"a": Vector2(20, 20), "b": Vector2(120, 80), "c": Vector2(220, 20)}
	var edges := [["a", "b"], ["b", "c"], ["b", "zzz"], ["a", "a"], ["bad"]]
	var states := {"a": "visited", "b": "current", "c": "available"}
	var n: int = lines.set_routes(centers, edges, states)
	if n != 2:
		failures.append("RouteLines expected 2 drawable edges, got %d" % n)
	if lines.edge_state_for("a", "b") != "travelled" or lines.edge_state_for("b", "c") != "open":
		failures.append("RouteLines edge states unexpected")
	lines.set_node_state("c", "locked")
	if lines.edge_state_for("b", "c") != "locked":
		failures.append("RouteLines set_node_state did not update edge")

	# From real map nodes sharing a parent.
	var holder := Control.new()
	holder.size = Vector2(400, 300)
	root.add_child(holder)
	holder.add_child(lines.duplicate())
	var routes := holder.get_child(0)
	var n1: Button = MapNodeScene.instantiate()
	var n2: Button = MapNodeScene.instantiate()
	holder.add_child(n1)
	holder.add_child(n2)
	n1.position = Vector2(0, 0)
	n2.position = Vector2(200, 100)
	n1.bind("battle", "n1", "current")
	n2.bind("elite", "n2", "available")
	var m: int = routes.set_routes_from_nodes([n1, n2], [["n1", "n2"]])
	if m != 1 or routes.edge_state_for("n1", "n2") != "open":
		failures.append("set_routes_from_nodes unexpected (count=%d)" % m)
	holder.free()
	lines.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("map_route_lines_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
