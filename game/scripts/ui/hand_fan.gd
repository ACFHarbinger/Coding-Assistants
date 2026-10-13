extends Control

## Slight curved fan for 1:1.6 cards (owner §6 option B).


func _ready() -> void:
	resized.connect(layout_cards)


func layout_cards() -> void:
	var n := get_child_count()
	if n == 0:
		return
	var card_w := 140.0
	var card_h := 224.0
	if get_child(0) is Control:
		card_w = maxf((get_child(0) as Control).size.x, 140.0)
		card_h = maxf((get_child(0) as Control).size.y, 196.0)
	var span := 0.0
	if n > 1:
		span = minf(size.x - card_w, (n - 1) * card_w * 0.72)
	var start_x := (size.x - span - card_w) * 0.5
	for i in n:
		var t := 0.0 if n == 1 else float(i) / float(n - 1)
		var child: Control = get_child(i)
		var x := start_x + span * t
		var lift := sin(t * PI) * 24.0
		var y := maxf(0.0, size.y - card_h - 8.0 - lift)
		child.position = Vector2(x, y)
		child.rotation = lerpf(-0.12, 0.12, t)
		child.z_index = i
