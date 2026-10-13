class_name CardFace
extends RefCounted

## P-B face presentation. Style B now (single face that flips with stance).
## Switch STYLE to A (split) or C (tabs) without changing card data or bridge calls.

const STYLE_SPLIT := "A"
const STYLE_FLIP := "B"
const STYLE_TABS := "C"
const STYLE := STYLE_FLIP


static func active_face(card: Dictionary, stance: int) -> Dictionary:
	var faces: Variant = card.get("faces", {})
	if typeof(faces) != TYPE_DICTIONARY:
		return card
	var table: Dictionary = faces
	if table.is_empty():
		return card
	if STYLE == STYLE_FLIP:
		var key := "abandon" if stance != 0 else "composure"
		if table.has(key) and typeof(table[key]) == TYPE_DICTIONARY:
			return table[key]
	if STYLE == STYLE_SPLIT or STYLE == STYLE_TABS:
		var composure: Variant = table.get("composure", card)
		if typeof(composure) == TYPE_DICTIONARY:
			return composure
	return card


static func style_id() -> String:
	return STYLE
