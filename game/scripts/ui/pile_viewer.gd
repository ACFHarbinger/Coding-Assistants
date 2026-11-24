extends Control

## Draw, discard, and exhaust lists. Cards come from the snapshot the fight already has.

signal closed

const CardFramesHelper := preload("res://scripts/ui/card_frames.gd")


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0.05, 0.05, 0.08, 0.82)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(dim)
	var panel := PanelContainer.new()
	panel.name = "Panel"
	panel.set_anchors_preset(Control.PRESET_FULL_RECT)
	panel.offset_left = 48
	panel.offset_top = 48
	panel.offset_right = -48
	panel.offset_bottom = -48
	add_child(panel)
	var box := VBoxContainer.new()
	box.name = "Box"
	panel.add_child(box)
	var header := HBoxContainer.new()
	box.add_child(header)
	var title := Label.new()
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.text = tr("battle.pile.title")
	header.add_child(title)
	var close := Button.new()
	close.name = "Close"
	close.text = tr("battle.pile.close")
	close.pressed.connect(func() -> void: closed.emit())
	header.add_child(close)
	var columns := HBoxContainer.new()
	columns.name = "Columns"
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_child(columns)
	_add_column(columns, "Draw", tr("battle.pile.draw"))
	_add_column(columns, "Discard", tr("battle.pile.discard"))
	_add_column(columns, "Exhaust", tr("battle.pile.exhaust"))


func bind(draw: Array, discard: Array, exhaust: Array) -> void:
	_fill("Draw", draw)
	_fill("Discard", discard)
	_fill("Exhaust", exhaust)


func column_count(which: String) -> int:
	var list := _list(which)
	if list == null:
		return -1
	return int(list.get_meta("card_count", 0))


func column_has(which: String, text: String) -> bool:
	var list := _list(which)
	if list == null:
		return false
	for node in list.get_children():
		if node is Label and (node as Label).text == text:
			return true
	return false


func _add_column(host: HBoxContainer, node_name: String, caption: String) -> void:
	var column := VBoxContainer.new()
	column.name = node_name
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.size_flags_vertical = Control.SIZE_EXPAND_FILL
	host.add_child(column)
	var heading_row := HBoxContainer.new()
	heading_row.name = "Header"
	heading_row.add_theme_constant_override("separation", 8)
	column.add_child(heading_row)
	if node_name == "Draw":
		var back := TextureRect.new()
		back.name = "CardBackPreview"
		back.custom_minimum_size = Vector2(24, 38)
		back.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		back.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		back.mouse_filter = Control.MOUSE_FILTER_IGNORE
		CardFramesHelper.apply_card_back(back)
		heading_row.add_child(back)
	var heading := Label.new()
	heading.text = caption
	heading_row.add_child(heading)
	var scroll := ScrollContainer.new()
	scroll.name = "Scroll"
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.custom_minimum_size = Vector2(0, 360)
	column.add_child(scroll)
	var list := VBoxContainer.new()
	list.name = "List"
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)


func _fill(which: String, cards: Array) -> void:
	var list := _list(which)
	if list == null:
		return
	for node in list.get_children():
		list.remove_child(node)
		node.queue_free()
	list.set_meta("card_count", cards.size())
	if cards.is_empty():
		var empty := Label.new()
		empty.text = tr("battle.pile.empty")
		list.add_child(empty)
		return
	for raw in cards:
		var card_id := ""
		if typeof(raw) == TYPE_DICTIONARY:
			card_id = str((raw as Dictionary).get("id", ""))
		var label := Label.new()
		label.text = _card_name(card_id)
		list.add_child(label)


func _card_name(card_id: String) -> String:
	if card_id.is_empty():
		return tr("battle.pile.unknown")
	var key := "card." + card_id
	var translated := tr(key)
	if translated == key:
		return tr("battle.pile.unknown")
	return translated


func _list(which: String) -> VBoxContainer:
	var path := "Panel/Box/Columns/%s/Scroll/List" % which
	if not has_node(path):
		return null
	return get_node(path) as VBoxContainer
