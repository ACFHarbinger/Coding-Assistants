extends Control

## Draft-status viewer for the VC16-2 courtyard clip (#124). Playback and packaging test only.
## The clip is a draft: model, licence and seed are unknown. It is not a shipping candidate and
## art/concepts is excluded from the export presets, so this scene only works from the editor.

const CLIP_PATH := "res://art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv"

@onready var _player: VideoStreamPlayer = $Player
@onready var _status: Label = $Status


func _ready() -> void:
	if not FileAccess.file_exists(CLIP_PATH):
		_status.text = "DRAFT clip test: file not found (art/concepts is not in exports)"
		return
	var stream := VideoStreamTheora.new()
	stream.file = CLIP_PATH
	_player.stream = stream
	_player.loop = true
	_status.text = "DRAFT clip test (VC16-2): not a shipping candidate. Model, licence, seed unknown."
	# play() in the same frame as add_child leaves is_playing false (Godot 4.7.2); wait one frame.
	await get_tree().process_frame
	_player.play()


func is_playing() -> bool:
	return _player.is_playing()
