extends SceneTree

const SfxPlayerHelper := preload("res://scripts/audio/sfx_player.gd")

func _init() -> void:
	_run.call_deferred()

func _run() -> void:
	var player := SfxPlayerHelper.new()
	root.add_child(player)
	var ok := player.play("click")
	print("PROBE play returned ", ok)
	SfxPlayerHelper.clear_cache()
	player.free()
	quit(0)
