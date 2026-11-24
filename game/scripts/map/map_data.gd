class_name MapData
extends RefCounted

## Loads run-map node graphs from JSON under game/data/map/ (#39).
## Supplies validated nodes, directed edges, and state transitions for run_map.tscn.

const DEFAULT_PATH := "res://data/map/act_1_map.json"


static func load_map(path: String = DEFAULT_PATH) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	var raw := parsed as Dictionary
	var nodes_in: Variant = raw.get("nodes", [])
	var edges_in: Variant = raw.get("edges", [])
	if typeof(nodes_in) != TYPE_ARRAY or typeof(edges_in) != TYPE_ARRAY:
		return {}
	var nodes: Array[Dictionary] = []
	var known_ids := {}
	for entry in nodes_in as Array:
		if typeof(entry) != TYPE_DICTIONARY:
			continue
		var row := (entry as Dictionary).duplicate(true)
		var nid := str(row.get("id", "")).strip_edges()
		var kind := str(row.get("kind", "")).strip_edges().to_lower()
		if nid.is_empty() or kind.is_empty():
			continue
		row["id"] = nid
		row["kind"] = kind
		row["row"] = int(row.get("row", 0))
		row["col"] = int(row.get("col", 0))
		row["state"] = str(row.get("state", "locked")).strip_edges().to_lower()
		nodes.append(row)
		known_ids[nid] = true
	var edges: Array = []
	for edge in edges_in as Array:
		if typeof(edge) != TYPE_ARRAY or (edge as Array).size() < 2:
			continue
		var from_id := str((edge as Array)[0]).strip_edges()
		var to_id := str((edge as Array)[1]).strip_edges()
		if known_ids.has(from_id) and known_ids.has(to_id) and from_id != to_id:
			edges.append([from_id, to_id])
	return {
		"id": str(raw.get("id", "")),
		"run_id": str(raw.get("run_id", "")),
		"title": str(raw.get("title", "")),
		"nodes": nodes,
		"edges": edges,
	}


static func outgoing_targets(map_dict: Dictionary, node_id: String) -> PackedStringArray:
	var targets := PackedStringArray()
	var edges: Variant = map_dict.get("edges", [])
	if typeof(edges) != TYPE_ARRAY:
		return targets
	for edge in edges as Array:
		if typeof(edge) == TYPE_ARRAY and (edge as Array).size() >= 2:
			if str((edge as Array)[0]) == node_id:
				targets.append(str((edge as Array)[1]))
	return targets


static func select_node(map_dict: Dictionary, target_id: String) -> Dictionary:
	var updated := map_dict.duplicate(true)
	var nodes: Array = updated.get("nodes", [])
	var can_enter := false
	for row in nodes:
		if typeof(row) == TYPE_DICTIONARY and str(row.get("id", "")) == target_id:
			var st := str(row.get("state", ""))
			can_enter = st == "available" or st == "current"
			break
	if not can_enter:
		return updated
	var next_targets := outgoing_targets(updated, target_id)
	for row in nodes:
		if typeof(row) != TYPE_DICTIONARY:
			continue
		var nid := str(row.get("id", ""))
		var st := str(row.get("state", ""))
		if nid == target_id:
			row["state"] = "current"
		elif st == "current":
			row["state"] = "visited"
		elif next_targets.has(nid):
			row["state"] = "available"
		elif st == "available":
			row["state"] = "locked"
	return updated
