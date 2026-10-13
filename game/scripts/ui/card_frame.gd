extends Button

## Presentation card (RP-7C). Cost and body come from card JSON / i18n, not rules.

const DISABLED_MODULATE := Color(0.305882, 0.32549, 0.415686, 0.65)


func bind(card: Dictionary, playable: bool) -> void:
	var card_id := str(card.get("id", ""))
	$Layout/Top/Title.text = tr("card." + card_id)
	tooltip_text = tr("card." + card_id)
	disabled = not playable
	modulate = Color.WHITE if playable else DISABLED_MODULATE
	var view := _view(card_id)
	$Layout/Top/Cost.text = str(view.get("cost", ""))
	$Layout/Body.text = tr("card." + card_id + ".text")
	_bind_art(card_id)


func _bind_art(card_id: String) -> void:
	var art_node: Control = $Layout/Art
	var fallback_node: Control = $Layout/Art/Fallback if $Layout/Art.has_node("Fallback") else null
	var tex := AssetManifest.load_texture("card." + card_id + ".art")
	if tex != null:
		if art_node is TextureRect:
			(art_node as TextureRect).texture = tex
		if fallback_node != null:
			fallback_node.visible = false
	else:
		if art_node is TextureRect:
			(art_node as TextureRect).texture = null
		if fallback_node != null:
			fallback_node.visible = true


func _view(card_id: String) -> Dictionary:
	if card_id.is_empty():
		return {}
	var file := FileAccess.open("res://data/cards/p_a/%s.json" % card_id, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed
