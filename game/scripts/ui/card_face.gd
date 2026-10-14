class_name CardFace
extends RefCounted

## P-B face presentation. Style B now (both faces visible; active face marked).
## Switch STYLE to A (split) or C (tabs) without changing card data or bridge calls.

const STYLE_SPLIT := "A"
const STYLE_FLIP := "B"
const STYLE_TABS := "C"
const STYLE := STYLE_FLIP
const FACE_COMPOSURE := "composure"
const FACE_ABANDON := "abandon"


static func has_faces(card: Dictionary) -> bool:
	return not faces_table(card).is_empty()


static func faces_table(card: Dictionary) -> Dictionary:
	var faces: Variant = card.get("faces", {})
	if typeof(faces) != TYPE_DICTIONARY:
		return {}
	return faces


static func active_key(card: Dictionary, stance: int) -> String:
	var table := faces_table(card)
	if table.is_empty():
		return ""
	var from_row := str(card.get("active_face", ""))
	if from_row == FACE_COMPOSURE or from_row == FACE_ABANDON:
		if table.has(from_row):
			return from_row
	if STYLE == STYLE_FLIP:
		var key := FACE_ABANDON if stance != 0 else FACE_COMPOSURE
		if table.has(key):
			return key
	if table.has(FACE_COMPOSURE):
		return FACE_COMPOSURE
	if table.has(FACE_ABANDON):
		return FACE_ABANDON
	return ""


static func other_key(key: String) -> String:
	if key == FACE_ABANDON:
		return FACE_COMPOSURE
	return FACE_ABANDON


static func mark_key(key: String) -> String:
	if key == FACE_ABANDON:
		return "battle.stance.mark.abandon"
	return "battle.stance.mark.composure"


static func face_dict(card: Dictionary, key: String) -> Dictionary:
	var table := faces_table(card)
	var face: Variant = table.get(key, {})
	if typeof(face) == TYPE_DICTIONARY:
		return face
	return {}


static func face_text(card: Dictionary, key: String) -> String:
	var card_id := str(card.get("id", ""))
	var trans_key := "card." + card_id + "_" + key + ".text"
	var translated := TranslationServer.translate(trans_key)
	if translated != trans_key:
		return translated
	var face := face_dict(card, key)
	if not face.is_empty():
		return str(face.get("text", ""))
	return TranslationServer.translate("card." + card_id + ".text")


static func active_face(card: Dictionary, stance: int) -> Dictionary:
	var table := faces_table(card)
	if table.is_empty():
		return card
	var key := active_key(card, stance)
	var face := face_dict(card, key)
	if face.is_empty():
		return card
	return face


static func style_id() -> String:
	return STYLE
