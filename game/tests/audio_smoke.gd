extends SceneTree

## Headless smoke test for the audio bus layout and the SFX kit (#151).
##
## Verifies: the four buses exist (Master/Music/SFX/UI), all ten kit WAVs
## load as AudioStreamWAV, and each one plays through the SfxPlayer helper
## on its documented bus. Real audio output is not available headless, so
## playback state and bus routing are asserted structurally.

const SfxPlayerHelper := preload("res://scripts/audio/sfx_player.gd")

const KIT: Array[Dictionary] = [
	{"name": "click", "bus": "UI"},
	{"name": "hover", "bus": "UI"},
	{"name": "card_draw", "bus": "SFX"},
	{"name": "card_play", "bus": "SFX"},
	{"name": "hit", "bus": "SFX"},
	{"name": "block", "bus": "SFX"},
	{"name": "heal", "bus": "SFX"},
	{"name": "coin", "bus": "SFX"},
	{"name": "victory", "bus": "Music"},
	{"name": "defeat", "bus": "Music"},
]


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	_assert_buses(failures)
	_assert_kit(failures)
	_assert_playback(failures)
	_finish(failures)


func _assert_buses(failures: Array[String]) -> void:
	var expected := ["Master", "Music", "SFX", "UI"]
	if AudioServer.bus_count != expected.size():
		failures.append("bus count %d != %d" % [AudioServer.bus_count, expected.size()])
		return
	for i in expected.size():
		var name := AudioServer.get_bus_name(i)
		if name != expected[i]:
			failures.append("bus %d is %s, expected %s" % [i, name, expected[i]])


func _assert_kit(failures: Array[String]) -> void:
	for entry in KIT:
		var sound_name: String = entry["name"]
		if not SfxPlayerHelper.has(sound_name):
			failures.append("missing sfx %s.wav" % sound_name)
			continue
		var stream: AudioStream = ResourceLoader.load(
			"res://assets/audio/sfx/%s.wav" % sound_name, "", ResourceLoader.CACHE_MODE_IGNORE
		)
		if stream == null:
			failures.append("%s.wav did not load as AudioStream" % sound_name)
		elif stream is AudioStreamWAV and stream.mix_rate != 22050:
			failures.append("%s.wav mix rate %d != 22050" % [sound_name, stream.mix_rate])


func _assert_playback(failures: Array[String]) -> void:
	var player := SfxPlayerHelper.new()
	root.add_child(player)
	for entry in KIT:
		var sound_name: String = entry["name"]
		var expected_bus: String = entry["bus"]
		var use_ui := expected_bus == "UI"
		var use_music := expected_bus == "Music"
		var ok := false
		if use_ui:
			ok = player.play_ui(sound_name)
		elif use_music:
			ok = player.play_music(sound_name)
		else:
			ok = player.play(sound_name)
		if not ok:
			failures.append("play(%s) returned false" % sound_name)
			continue
		var kids := player.get_children()
		if kids.is_empty() or not (kids[kids.size() - 1] is AudioStreamPlayer):
			failures.append("play(%s) did not spawn an AudioStreamPlayer" % sound_name)
		elif kids[kids.size() - 1].bus != expected_bus:
			failures.append("play(%s) not routed to %s" % [sound_name, expected_bus])
		# releasing the stream retires the playback synchronously; a plain
		# stop() leaves it in the audio server's list, which headless never
		# drains (10 AudioStreamPlaybackWAV leaked at exit -> exit code 1)
		kids[kids.size() - 1].stream = null
	var missing_ok := not player.play("does_not_exist")
	if not missing_ok:
		failures.append("missing sound should return false, got true")
	for child in player.get_children():
		child.free()
	player.free()
	SfxPlayerHelper.clear_cache()
	_cache_check_cleared(failures)


func _cache_check_cleared(failures: Array[String]) -> void:
	if not SfxPlayerHelper._cache.is_empty():
		failures.append("clear_cache left %d streams" % SfxPlayerHelper._cache.size())


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("audio smoke OK (%d sounds on %d buses)" % [KIT.size(), AudioServer.bus_count])
		quit(0)
		return
	for failure in failures:
		printerr("audio smoke FAIL: %s" % failure)
	quit(1)
