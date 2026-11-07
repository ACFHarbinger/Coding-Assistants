extends Control

## Floating combat numbers, a hit flash, and the Climax/Break shake.
## Presentation only. Amounts and targets come from the step snapshot's events.

const KIND_BLOCK_EXPIRED := 2
const KIND_CLIMAX := 12
const KIND_DAMAGE := 14
const KIND_BLOCK_GAINED := 15
const KIND_BLOCK_REMOVED := 24

const FLOAT_SECONDS := 0.4
const FLASH_SECONDS := 0.16
const DAMAGE_COLOR := Color(0.878431, 0.32549, 0.32549, 1)
const BLOCK_COLOR := Color(0.290196, 0.564706, 0.886275, 1)

var present_count := 0
var shake_started := false
var shake_peak := 0.0
var _shake_tween: Tween
var _shake_root: Control
var _shake_base := Vector4.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	z_index = 20


func present(before: Dictionary, after: Dictionary) -> void:
	present_count += 1
	var motion := not SessionSettings.is_reduced_motion()
	var events: Array = after.get("events", [])
	for raw in events:
		if typeof(raw) != TYPE_DICTIONARY:
			continue
		_present_event(raw, motion)
	var rising := (
		not bool(before.get("climax_fired", false)) and bool(after.get("climax_fired", false))
	)
	if rising or _has_kind(events, KIND_CLIMAX):
		_play_shake(motion)


func live_count() -> int:
	var count := 0
	for child in get_children():
		if not child.is_queued_for_deletion():
			count += 1
	return count


func flash_count() -> int:
	return _count_role("flash")


func float_texts() -> PackedStringArray:
	var texts := PackedStringArray()
	for child in get_children():
		if child.is_queued_for_deletion() or not (child is Label):
			continue
		if str(child.get_meta("feedback_role", "")) != "float":
			continue
		texts.append((child as Label).text)
	return texts


func _present_event(event: Dictionary, motion: bool) -> void:
	var kind := int(event.get("kind", 0))
	var amount := 0
	var target := -1
	var text := ""
	var color := BLOCK_COLOR
	var flash := false
	if kind == KIND_DAMAGE:
		amount = int(event.get("b", 0))
		target = int(event.get("a", -1))
		text = tr("battle.feedback.damage") % amount
		color = DAMAGE_COLOR
		flash = true
	elif kind == KIND_BLOCK_GAINED:
		amount = int(event.get("a", 0))
		target = int(event.get("c", -1))
		text = tr("battle.feedback.block_gain") % amount
	elif kind == KIND_BLOCK_REMOVED:
		amount = int(event.get("a", 0))
		target = int(event.get("b", -1))
		text = tr("battle.feedback.block_loss") % amount
	elif kind == KIND_BLOCK_EXPIRED:
		amount = int(event.get("a", 0))
		if int(event.get("c", 0)) == 1:
			target = int(event.get("b", 0))
		text = tr("battle.feedback.block_loss") % amount
	if amount <= 0 or text.is_empty():
		return
	_spawn_float(text, target, color, motion)
	if flash and motion:
		_spawn_flash(target)


func _spawn_float(text: String, target: int, color: Color, motion: bool) -> void:
	var label := Label.new()
	label.text = text
	label.position = _point_for(target)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_color_override("font_color", color)
	label.add_theme_font_size_override("font_size", 22)
	label.set_meta("feedback_role", "float")
	add_child(label)
	var tween := get_tree().create_tween()
	if motion:
		tween.set_parallel(true)
		tween.tween_property(label, "position:y", label.position.y - 36.0, FLOAT_SECONDS)
		tween.tween_property(label, "modulate:a", 0.0, FLOAT_SECONDS)
		tween.chain().tween_callback(label.queue_free)
		return
	tween.tween_interval(FLOAT_SECONDS)
	tween.tween_callback(label.queue_free)


func _spawn_flash(target: int) -> void:
	var rect := _rect_for(target)
	var plate := ColorRect.new()
	plate.position = rect.position
	plate.size = rect.size
	plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	plate.color = Color(DAMAGE_COLOR.r, DAMAGE_COLOR.g, DAMAGE_COLOR.b, 0.45)
	plate.set_meta("feedback_role", "flash")
	add_child(plate)
	var tween := get_tree().create_tween()
	tween.tween_property(plate, "modulate:a", 0.0, FLASH_SECONDS)
	tween.tween_callback(plate.queue_free)


func _play_shake(motion: bool) -> void:
	_restore_shake()
	if not motion:
		return
	var fight := get_parent()
	if fight == null or not fight.has_node("Root"):
		return
	var root := fight.get_node("Root") as Control
	_shake_root = root
	_shake_base = Vector4(root.offset_left, root.offset_top, root.offset_right, root.offset_bottom)
	shake_started = true
	var tween := get_tree().create_tween()
	_shake_tween = tween
	tween.tween_method(_set_shake, 0.0, 6.0, 0.045)
	tween.tween_method(_set_shake, 6.0, -5.0, 0.045)
	tween.tween_method(_set_shake, -5.0, 3.0, 0.045)
	tween.tween_method(_set_shake, 3.0, 0.0, 0.045)
	tween.finished.connect(_restore_shake, CONNECT_ONE_SHOT)


func _set_shake(dx: float) -> void:
	shake_peak = maxf(shake_peak, absf(dx))
	if _shake_root == null or not is_instance_valid(_shake_root):
		return
	_shake_root.offset_left = _shake_base.x + dx
	_shake_root.offset_right = _shake_base.z + dx


func _restore_shake() -> void:
	var tween := _shake_tween
	var root := _shake_root
	_shake_tween = null
	_shake_root = null
	if tween != null and is_instance_valid(tween):
		tween.kill()
	if root == null or not is_instance_valid(root):
		return
	root.offset_left = _shake_base.x
	root.offset_top = _shake_base.y
	root.offset_right = _shake_base.z
	root.offset_bottom = _shake_base.w


func _point_for(target: int) -> Vector2:
	var control := _anchor(target)
	if control == null:
		if target >= 0:
			return Vector2(96.0 + float(target) * 220.0, 120.0)
		return Vector2(48.0, 320.0)
	var rect := control.get_global_rect()
	if rect.size.x <= 1.0:
		if target >= 0:
			return Vector2(96.0 + float(target) * 220.0, 120.0)
		return Vector2(48.0, 320.0)
	return _to_local(rect.position + Vector2(rect.size.x * 0.35, 8.0))


func _rect_for(target: int) -> Rect2:
	var control := _anchor(target)
	var fallback := Rect2(_point_for(target), Vector2(72, 36))
	if control == null:
		return fallback
	var rect := control.get_global_rect()
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return fallback
	return Rect2(_to_local(rect.position), rect.size)


func _anchor(target: int) -> Control:
	var fight := get_parent()
	if fight == null:
		return null
	if target >= 0:
		var host := fight.get_node_or_null("Root/Enemies")
		if host != null and target < host.get_child_count() and host.get_child(target) is Control:
			return host.get_child(target) as Control
		return null
	var readout := fight.get_node_or_null("Root/Readout")
	if readout is Control:
		return readout as Control
	return null


func _to_local(global_point: Vector2) -> Vector2:
	return get_global_transform_with_canvas().affine_inverse() * global_point


func _has_kind(events: Array, kind: int) -> bool:
	for raw in events:
		if typeof(raw) != TYPE_DICTIONARY:
			continue
		if int((raw as Dictionary).get("kind", 0)) == kind:
			return true
	return false


func _count_role(role: String) -> int:
	var count := 0
	for child in get_children():
		if child.is_queued_for_deletion():
			continue
		if str(child.get_meta("feedback_role", "")) == role:
			count += 1
	return count
