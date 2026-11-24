extends PanelContainer

## Enemy combat card. Intent labels map snapshot enums; no rules.

signal target_chosen(index)

const DEFAULT_ENEMY_IDS: Array[String] = [
	"e1_sparring_partner",
	"e2_street_duelist",
	"e3_twin_blades",
	"elite_rival_adept",
]

const HudIcons := preload("res://scripts/ui/hud_icons.gd")
const IntentGlyphs := preload("res://scripts/ui/intent_glyphs.gd")

const TARGET_LIVING := Color(0.964706, 0.956863, 0.933333, 1)
const TARGET_INVALID := Color(0.878431, 0.32549, 0.32549, 1)
const FOCUS_RING := Color(0.960784, 0.65098, 0.137255, 1)

var _index := 0


func _ready() -> void:
	focus_mode = Control.FOCUS_ALL
	focus_entered.connect(_apply_focus_ring)
	focus_exited.connect(_apply_focus_ring)


func bind(index: int, row: Dictionary, explicit_id: String = "") -> void:
	_index = index
	$Layout/Title.text = "%s %d" % [tr("battle.enemy"), index + 1]
	$Layout/Hp.text = "%s %d" % [tr("battle.hp"), int(row.get("hp", 0))]
	$Layout/Block.text = "%s %d" % [tr("battle.block"), int(row.get("block", 0))]
	var actions: Array = [
		{
			"intent": row.get("intent", 0),
			"amount": row.get("intent_amount", 0),
			"times": row.get("intent_times", 1),
		}
	]
	var cycle: Array = row.get("intent_cycle", [])
	var step_index := int(row.get("intent_index", 0))
	if step_index >= 0 and step_index < cycle.size():
		# The snapshot always carries arrays, but encounter JSON uses a single object per step.
		var step: Variant = cycle[step_index]
		if typeof(step) == TYPE_DICTIONARY:
			actions = [step]
		elif typeof(step) == TYPE_ARRAY:
			actions = step
	var labels := PackedStringArray()
	for action: Dictionary in actions:
		labels.append(_intent_label(action))
	$Layout/Intent.text = " + ".join(labels)
	_bind_intent_glyphs(row)
	_bind_art(index, row, explicit_id)


## Icon chips (glyph + amount) under the text intent. The text label stays visible unless every
## chip got its icon and every action is a known intent.
func _bind_intent_glyphs(row: Dictionary) -> void:
	var box := get_node_or_null("Layout/IntentRow") as HBoxContainer
	if box == null:
		return
	for child in box.get_children():
		box.remove_child(child)
		child.queue_free()
	var all_icons := true
	for glyph in IntentGlyphs.glyphs_for_row(row):
		var chip := HudIcons.make_chip(str(glyph["icon_id"]), str(glyph["amount_text"]))
		chip.name = "IntentChip"
		box.add_child(chip)
		if not bool(chip.get_meta("has_icon", false)) or not bool(glyph["known"]):
			all_icons = false
	$Layout/Intent.visible = not all_icons


func set_target_mark(mark: String) -> void:
	var label: Label = $Layout/Target
	if mark == "living":
		label.text = tr("battle.target.living")
		label.add_theme_color_override("font_color", TARGET_LIVING)
		label.visible = true
	elif mark == "invalid":
		label.text = tr("battle.target.invalid")
		label.add_theme_color_override("font_color", TARGET_INVALID)
		label.visible = true
	else:
		label.text = ""
		label.visible = false


func _resolve_enemy_id(index: int, row: Dictionary, explicit_id: String) -> String:
	if not explicit_id.is_empty():
		return explicit_id
	var id_val := str(row.get("id", ""))
	if not id_val.is_empty():
		return id_val
	if index >= 0 and index < DEFAULT_ENEMY_IDS.size():
		return DEFAULT_ENEMY_IDS[index]
	return "e1_sparring_partner"


func _bind_art(index: int, row: Dictionary, explicit_id: String) -> void:
	var enemy_id := _resolve_enemy_id(index, row, explicit_id)

	if has_node("Layout/Sprite"):
		var sprite_node: Control = $Layout/Sprite
		var sprite_fallback: Control = (
			$Layout/Sprite/SpriteFallback if $Layout/Sprite.has_node("SpriteFallback") else null
		)
		var sprite_tex := AssetManifest.load_texture("enemy.%s.sprite" % enemy_id)
		if sprite_tex != null:
			if sprite_node is TextureRect:
				(sprite_node as TextureRect).texture = sprite_tex
			if sprite_fallback != null:
				sprite_fallback.visible = false
		else:
			if sprite_node is TextureRect:
				(sprite_node as TextureRect).texture = null
			if sprite_fallback != null:
				sprite_fallback.visible = true

	if has_node("Layout/Art"):
		var art_node: Control = $Layout/Art
		var art_fallback: Control = (
			$Layout/Art/Fallback if $Layout/Art.has_node("Fallback") else null
		)
		var art_tex := AssetManifest.load_texture("enemy.%s.character" % enemy_id)
		if art_tex == null:
			art_tex = AssetManifest.load_texture("enemy.%s.art" % enemy_id)
		if art_tex != null:
			if art_node is TextureRect:
				(art_node as TextureRect).texture = art_tex
			if art_fallback != null:
				art_fallback.visible = false
		else:
			if art_node is TextureRect:
				(art_node as TextureRect).texture = null
			if art_fallback != null:
				art_fallback.visible = true


func _apply_focus_ring() -> void:
	if not has_focus():
		remove_theme_stylebox_override("panel")
		return
	var box := StyleBoxFlat.new()
	var base := get_theme_stylebox("panel")
	if base is StyleBoxFlat:
		box = (base as StyleBoxFlat).duplicate() as StyleBoxFlat
	box.set_border_width_all(3)
	box.border_color = FOCUS_RING
	add_theme_stylebox_override("panel", box)


func _gui_input(event: InputEvent) -> void:
	var clicked := false
	if event is InputEventMouseButton:
		var mouse := event as InputEventMouseButton
		clicked = mouse.pressed and mouse.button_index == MOUSE_BUTTON_LEFT
	if clicked or event.is_action_pressed("ui_accept"):
		target_chosen.emit(_index)
		accept_event()


func _intent_label(action: Dictionary) -> String:
	var raw: Variant = action.get("intent", 0)
	var intent := int(raw) if typeof(raw) != TYPE_STRING else _intent_code(str(raw))
	var intent_key := "battle.intent.none"
	if intent == 1:
		intent_key = "battle.intent.attack"
	elif intent == 2:
		intent_key = "battle.intent.block"
	elif intent == 3:
		intent_key = "battle.intent.weak"
	elif intent == 4:
		intent_key = "battle.intent.charge"
	var label := "%s %d" % [tr(intent_key), int(action.get("amount", 0))]
	if int(action.get("times", 1)) > 1:
		label += " ×%d" % int(action["times"])
	return label


## Encounter JSON names intents ("attack"); the snapshot uses codes.
func _intent_code(name: String) -> int:
	match name.strip_edges().to_lower():
		"attack", "damage":
			return 1
		"block", "defend":
			return 2
		"weak", "debuff":
			return 3
		"charge":
			return 4
	return 0
