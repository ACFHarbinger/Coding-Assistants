extends SceneTree

## Headless smoke test for the enemy intent glyph mapper (additive, not wired yet).

const IntentGlyphs := preload("res://scripts/ui/intent_glyphs.gd")
const IconsHelper := preload("res://scripts/ui/icons.gd")


func _init() -> void:
	_run.call_deferred()


func _expect(failures: Array[String], action: Dictionary, icon: String, text: String) -> void:
	var g := IntentGlyphs.glyph_for(action)
	if g["icon_id"] != icon or g["amount_text"] != text:
		failures.append("%s -> %s '%s' (want %s '%s')" % [action, g["icon_id"], g["amount_text"], icon, text])
	if IconsHelper.load_icon(str(g["icon_id"])) == null:
		failures.append("icon not loadable: %s" % g["icon_id"])


func _run() -> void:
	var failures: Array[String] = []
	_expect(failures, {"intent": 1, "amount": 6}, "ui.icon.damage", "6")
	_expect(failures, {"intent": "attack", "amount": 5, "times": 2}, "ui.icon.multi_hit", "5x2")
	_expect(failures, {"intent": 2, "amount": 8}, "ui.icon.block", "8")
	_expect(failures, {"intent": "weak", "amount": 1}, "ui.icon.debuff", "1")
	_expect(failures, {"intent": 3, "amount": 2}, "ui.icon.debuff", "2")
	_expect(failures, {"intent": "buff", "amount": 2}, "ui.icon.buff", "2")
	_expect(failures, {"intent": "attack_block", "amount": 4}, "ui.icon.attack_block", "4")
	_expect(failures, {"intent": 4, "amount": 0}, "ui.icon.charge", "")
	_expect(failures, {"intent": "mystery", "amount": 9}, IntentGlyphs.FALLBACK_ICON, "")
	_expect(failures, {}, IntentGlyphs.FALLBACK_ICON, "")
	var row := {
		"intent_cycle": [{"intent": "attack", "amount": 5, "times": 2}, {"intent": "block", "amount": 8}],
		"intent_index": 1,
	}
	var list := IntentGlyphs.glyphs_for_row(row)
	if list.size() != 1 or list[0]["icon_id"] != "ui.icon.block":
		failures.append("cycle step 1 should be block: %s" % [list])
	list = IntentGlyphs.glyphs_for_row({"intent": 1, "intent_amount": 6})
	if list.size() != 1 or list[0]["amount_text"] != "6":
		failures.append("single intent row broken: %s" % [list])
	if failures.is_empty():
		print("intent_glyphs_smoke: PASS")
		quit(0)
		return
	for f in failures:
		push_error(f)
	quit(1)
