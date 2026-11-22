extends SceneTree

## Headless check that Godot loads one Theora .ogv (T129). Not a scene.


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		printerr("ogv-import: pass a .ogv path after --")
		quit(2)
		return
	_path = args[0]
	process_frame.connect(_start, CONNECT_ONE_SHOT)


func _start() -> void:
	if not FileAccess.file_exists(_path):
		printerr("ogv-import: missing %s" % _path)
		quit(2)
		return
	var stream := VideoStreamTheora.new()
	stream.file = _path
	_player = VideoStreamPlayer.new()
	root.add_child(_player)
	_player.stream = stream
	process_frame.connect(_play, CONNECT_ONE_SHOT)


func _play() -> void:
	_player.play()
	process_frame.connect(_report, CONNECT_ONE_SHOT)


func _report() -> void:
	var tex := _player.get_video_texture()
	if tex == null:
		printerr("ogv-import: Godot did not decode %s" % _path)
		quit(1)
		return
	print("ogv-import: ok %sx%s %s" % [tex.get_width(), tex.get_height(), _path])
	quit(0)


var _path := ""
var _player: VideoStreamPlayer
