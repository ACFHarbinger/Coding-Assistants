class_name IntentGlyphs
extends RefCounted

## Maps an enemy intent record to an icon id plus amount text (not wired yet).
## Accepts the int codes from enemy_card.gd (1 attack, 2 block, 3 weak, 4 charge) or the
## string names used in game/data/encounters. Unknown intents return a safe fallback.

const IconsHelper := preload("res://scripts/ui/icons.gd")

const FALLBACK_ICON := "ui.icon.charge"

const _BY_INT := {1: "attack", 2: "block", 3: "weak", 4: "charge"}

const _NAME_TO_ICON := {
	"attack": "ui.icon.damage",
	"damage": "ui.icon.damage",
	"block": "ui.icon.block",
	"defend": "ui.icon.block",
	"weak": "ui.icon.debuff",
	"debuff": "ui.icon.debuff",
	"buff": "ui.icon.buff",
	"charge": "ui.icon.charge",
	"attack_block": "ui.icon.attack_block",
}


## Returns {"icon_id", "amount_text", "amount", "times", "known"} for one action record.
## The record uses keys intent / amount / times (enemy_card) or intent_amount / intent_times.
static func glyph_for(action: Dictionary) -> Dictionary:
	var raw: Variant = action.get("intent", 0)
	var name := ""
	if typeof(raw) == TYPE_STRING or typeof(raw) == TYPE_STRING_NAME:
		name = str(raw).strip_edges().to_lower()
	elif typeof(raw) == TYPE_INT or typeof(raw) == TYPE_FLOAT:
		name = str(_BY_INT.get(int(raw), ""))
	var amount := int(action.get("amount", action.get("intent_amount", 0)))
	var times := maxi(1, int(action.get("times", action.get("intent_times", 1))))
	var known := _NAME_TO_ICON.has(name)
	var icon_id := str(_NAME_TO_ICON.get(name, FALLBACK_ICON))
	if known and icon_id == "ui.icon.damage" and times > 1:
		icon_id = "ui.icon.multi_hit"
	var text := ""
	if known and (amount != 0 or name != "charge"):
		text = str(amount)
		if times > 1:
			text += "x%d" % times
	return {
		"icon_id": icon_id,
		"amount_text": text,
		"amount": amount,
		"times": times,
		"known": known,
		"name": name,
	}


## Glyphs for every action the enemy will take (cycle step or single intent), like enemy_card.bind.
static func glyphs_for_row(row: Dictionary) -> Array[Dictionary]:
	var actions: Array = [
		{
			"intent": row.get("intent", 0),
			"amount": row.get("intent_amount", 0),
			"times": row.get("intent_times", 1),
		}
	]
	var cycle: Array = row.get("intent_cycle", [])
	var step := int(row.get("intent_index", 0))
	if step >= 0 and step < cycle.size():
		if typeof(cycle[step]) == TYPE_ARRAY:
			actions = cycle[step]
		elif typeof(cycle[step]) == TYPE_DICTIONARY:
			actions = [cycle[step]]
	var out: Array[Dictionary] = []
	for action in actions:
		if typeof(action) == TYPE_DICTIONARY:
			out.append(glyph_for(action))
	if out.is_empty():
		out.append(glyph_for({}))
	return out


static func texture_for(action: Dictionary) -> Texture2D:
	return IconsHelper.load_icon(str(glyph_for(action)["icon_id"]))
