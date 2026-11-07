extends PanelContainer

## Last few combat events. Presentation only; the lines come from snapshot events.

const LIMIT := 8
const KIND_BLOCK_EXPIRED := 2
const KIND_DRAWN := 4
const KIND_PLAYED := 5
const KIND_DISCARDED := 7
const KIND_TURN_ENDED := 8
const KIND_CLIMAX := 12
const KIND_DAMAGE := 14
const KIND_BLOCK_GAINED := 15
const KIND_TICK := 17
const KIND_HEALED := 22
const KIND_EXHAUSTED := 23
const KIND_BLOCK_REMOVED := 24
const KIND_SKIPPED := 26
const KIND_TURN_STARTED := 1

var _lines: Array[String] = []


func _ready() -> void:
	var box := VBoxContainer.new()
	box.name = "Box"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(box)
	var title := Label.new()
	title.name = "Title"
	title.text = tr("battle.log.title")
	box.add_child(title)
	var scroll := ScrollContainer.new()
	scroll.name = "Scroll"
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.custom_minimum_size = Vector2(0, 220)
	box.add_child(scroll)
	var list := VBoxContainer.new()
	list.name = "List"
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)


func clear_log() -> void:
	_lines.clear()
	_rebuild()


func line_count() -> int:
	return _lines.size()


func line_text(index: int) -> String:
	if index < 0 or index >= _lines.size():
		return ""
	return _lines[index]


func record(before: Dictionary, after: Dictionary) -> void:
	var events: Array = after.get("events", [])
	for raw in events:
		if typeof(raw) != TYPE_DICTIONARY:
			continue
		var line := _line(before, after, raw)
		if line.is_empty():
			continue
		_lines.append(line)
	while _lines.size() > LIMIT:
		_lines.remove_at(0)
	_rebuild()


func _line(before: Dictionary, after: Dictionary, event: Dictionary) -> String:
	var kind := int(event.get("kind", 0))
	var text := ""
	if kind == KIND_TURN_STARTED:
		text = tr("battle.log.turn_started") % int(event.get("a", 0))
	elif kind == KIND_DRAWN:
		text = tr("battle.log.drawn") % _name(before, after, int(event.get("a", -1)))
	elif kind == KIND_PLAYED:
		text = tr("battle.log.played") % _name(before, after, int(event.get("a", -1)))
	elif kind == KIND_DISCARDED:
		text = tr("battle.log.discarded") % _name(before, after, int(event.get("a", -1)))
	elif kind == KIND_EXHAUSTED:
		text = tr("battle.log.exhausted") % _name(before, after, int(event.get("a", -1)))
	elif kind == KIND_TURN_ENDED:
		text = tr("battle.log.ended")
	elif kind == KIND_CLIMAX:
		text = tr("battle.log.climax")
	elif kind == KIND_HEALED:
		var healed := int(event.get("a", 0))
		if healed > 0:
			text = tr("battle.log.healed") % healed
	elif kind == KIND_SKIPPED:
		text = tr("battle.log.skipped") % (int(event.get("a", 0)) + 1)
	elif kind == KIND_DAMAGE or kind == KIND_TICK:
		var amount := int(event.get("b", 0))
		if amount > 0:
			text = tr("battle.log.damage") % [_actor(int(event.get("a", -1))), amount]
	elif kind == KIND_BLOCK_GAINED:
		var gained := int(event.get("a", 0))
		if gained > 0:
			text = tr("battle.log.block") % [_actor(int(event.get("c", -1))), gained]
	elif kind == KIND_BLOCK_REMOVED:
		var removed := int(event.get("a", 0))
		if removed > 0:
			text = tr("battle.log.block_lost") % [_actor(int(event.get("b", -1))), removed]
	elif kind == KIND_BLOCK_EXPIRED:
		var expired := int(event.get("a", 0))
		if expired > 0:
			var target := -1
			if int(event.get("c", 0)) == 1:
				target = int(event.get("b", 0))
			text = tr("battle.log.block_lost") % [_actor(target), expired]
	return text


func _actor(target: int) -> String:
	if target < 0:
		return tr("battle.actor.you")
	return tr("battle.actor.enemy") % (target + 1)


func _name(before: Dictionary, after: Dictionary, def_index: int) -> String:
	var card_id := _id_in(after, def_index)
	if card_id.is_empty():
		card_id = _id_in(before, def_index)
	if card_id.is_empty():
		return tr("battle.pile.unknown")
	var key := "card." + card_id
	var translated := tr(key)
	if translated == key:
		return tr("battle.pile.unknown")
	return translated


func _id_in(state: Dictionary, def_index: int) -> String:
	for pile_name in ["hand", "draw_pile", "discard_pile"]:
		for raw in state.get(pile_name, []):
			if typeof(raw) != TYPE_DICTIONARY:
				continue
			var card: Dictionary = raw
			if int(card.get("def", -2)) == def_index:
				return str(card.get("id", ""))
	return ""


func _rebuild() -> void:
	if not has_node("Box/Scroll/List"):
		return
	var list: VBoxContainer = $Box/Scroll/List
	for child in list.get_children():
		list.remove_child(child)
		child.queue_free()
	for line in _lines:
		var label := Label.new()
		label.text = line
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		list.add_child(label)
	call_deferred("_scroll_to_end")


func _scroll_to_end() -> void:
	if not has_node("Box/Scroll"):
		return
	var scroll := $Box/Scroll as ScrollContainer
	var bar := scroll.get_v_scroll_bar()
	bar.value = bar.max_value
