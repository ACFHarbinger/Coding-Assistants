extends RefCounted

## Links keyboard and gamepad focus into one cycle. Presentation only.


static func collect(node: Control, chain: Array[Control]) -> void:
	if node == null or not is_instance_valid(node) or not node.visible:
		return
	if node is BaseButton and (node as BaseButton).disabled:
		return
	node.focus_mode = Control.FOCUS_ALL
	chain.append(node)


static func link(chain: Array[Control]) -> void:
	var count := chain.size()
	if count == 0:
		return
	for i in count:
		var node := chain[i]
		var prev := chain[posmod(i - 1, count)]
		var nxt := chain[posmod(i + 1, count)]
		var previous := node.get_path_to(prev)
		var following := node.get_path_to(nxt)
		node.focus_neighbor_left = previous
		node.focus_neighbor_right = following
		node.focus_neighbor_top = previous
		node.focus_neighbor_bottom = following
		node.focus_next = following
		node.focus_previous = previous
