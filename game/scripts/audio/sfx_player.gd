## SfxPlayer: small SFX playback helper over the Rogue Play bus layout (#151).
##
## Usage:
##   var sfx := SfxPlayer.new()
##   add_child(sfx)
##   sfx.play("card_play")      # routes to the SFX bus
##   sfx.play_ui("click")       # routes to the UI bus
##
## Streams are cached per name; a missing file logs an error and returns
## false so a scene never crashes on a sound. One-shot players free
## themselves when finished.

class_name SfxPlayer
extends Node

const SFX_DIR := "res://assets/audio/sfx/"
const BUS_SFX := "SFX"
const BUS_UI := "UI"
const BUS_MUSIC := "Music"

static var _cache: Dictionary = {}


## Drop every cached stream. The audio smoke calls this before quit: without
## it the static cache holds one AudioStreamWAV per kit sound and Godot maps
## "N resources still in use at exit" to exit code 1 (Mistral's smoke-all
## diagnosis, 2026-11-24).
static func clear_cache() -> void:
	_cache.clear()


func _exit_tree() -> void:
	for player in get_children():
		if player is AudioStreamPlayer:
			player.stream = null
	clear_cache()


func play(name: String) -> bool:
	return _play(name, BUS_SFX)


func play_ui(name: String) -> bool:
	return _play(name, BUS_UI)


func play_music(name: String) -> bool:
	return _play(name, BUS_MUSIC)


func _play(name: String, bus: String) -> bool:
	var stream: AudioStream = _cache.get(name)
	if stream == null:
		var path := SFX_DIR + name + ".wav"
		if not ResourceLoader.exists(path):
			# a warning, not an error: a missing SFX is a content bug, and an
			# error here fails headless smoke runs on the expected-missing path
			push_warning("SfxPlayer: missing sound %s" % path)
			return false
		stream = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		_cache[name] = stream
	var player := AudioStreamPlayer.new()
	player.stream = stream
	player.bus = bus
	player.finished.connect(player.queue_free)
	add_child(player)
	player.play()
	return true


static func has(name: String) -> bool:
	return ResourceLoader.exists(SFX_DIR + name + ".wav")
