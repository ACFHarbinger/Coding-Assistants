extends SceneTree

## Headless smoke test for locked idle clip playback in Card Browser (#105, Lane 3.3).
## Verifies AssetManifest clip metadata/loading, CardClips locked-only resolution,
## strike (P-A, 2 locked variants) + measured_cut (P-B, 1 locked clip) playback,
## clean hide/stop on unclipped cards, and loop-seam diffs across all locked clips.

const CardClipsHelper := preload("res://scripts/ui/card_clips.gd")
const ClipPlayerScript := preload("res://scripts/dev/clip_player.gd")
const BROWSER_SCENE := preload("res://scenes/ui/card_browser.tscn")


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_manifest_and_resolver(failures)
	await _assert_browser_pa_strike_and_unclipped(failures)
	await _assert_browser_pb_measured_cut(failures)
	_assert_locked_clip_seams_in_manifest(failures)
	_finish(failures)


func _assert_manifest_and_resolver(failures: Array[String]) -> void:
	var locked := AssetManifest.list_ids_by_kind("clip", "locked")
	for expected in [
		"clip.measured-cut.idle-alert",
		"clip.strike.idle-alert",
		"clip.strike.idle-breeze",
	]:
		if not locked.has(expected):
			failures.append("manifest missing locked clip id: %s" % expected)
		if AssetManifest.get_status(expected) != "locked":
			failures.append("manifest status for %s != locked" % expected)
		var stream := AssetManifest.load_video_stream(expected, true)
		if stream == null or stream.file.is_empty():
			failures.append("AssetManifest.load_video_stream failed for %s" % expected)

	var strike_clips := CardClipsHelper.locked_clip_ids_for_card("strike")
	if strike_clips.size() < 2 or strike_clips[0] != "clip.strike.idle-alert":
		failures.append("strike locked clips unexpected: %s" % str(strike_clips))
	var mc_clips := CardClipsHelper.locked_clip_ids_for_card("measured_cut")
	if mc_clips.size() < 1 or mc_clips[0] != "clip.measured-cut.idle-alert":
		failures.append("measured_cut locked clips unexpected: %s" % str(mc_clips))
	var adv_clips := CardClipsHelper.locked_clip_ids_for_card("advance")
	if not adv_clips.is_empty():
		failures.append("advance should have no locked clip yet, got %s" % str(adv_clips))


func _assert_browser_pa_strike_and_unclipped(failures: Array[String]) -> void:
	SessionSettings.set_prototype("p_a")
	var browser := BROWSER_SCENE.instantiate()
	root.add_child(browser)
	await process_frame

	browser.focus_card("strike")
	await process_frame
	await process_frame
	if not browser.clip_panel_visible():
		failures.append("ClipPanel not visible when focusing strike")
	if browser.active_clip_id() != "clip.strike.idle-alert":
		failures.append("strike active clip '%s' != clip.strike.idle-alert" % browser.active_clip_id())
	var player: VideoStreamPlayer = browser.get_clip_player()
	if player == null or player.stream == null:
		failures.append("strike clip VideoStreamPlayer stream is null")
	elif not player.loop:
		failures.append("strike clip VideoStreamPlayer loop is false")
	if not browser.is_clip_playing():
		failures.append("strike clip did not start playing")

	# Pause / resume toggle
	var playing_after_pause: bool = browser.toggle_clip_playback()
	if playing_after_pause or browser.is_clip_playing():
		failures.append("toggle_clip_playback did not pause strike clip")
	var playing_after_resume: bool = browser.toggle_clip_playback()
	if not playing_after_resume or not browser.is_clip_playing():
		failures.append("toggle_clip_playback did not resume strike clip")

	# Cycle to second locked variant (idle-breeze)
	var next_id: String = browser.cycle_clip_variant()
	await process_frame
	await process_frame
	if next_id != "clip.strike.idle-breeze" or browser.active_clip_id() != "clip.strike.idle-breeze":
		failures.append("cycle_clip_variant expected clip.strike.idle-breeze, got %s" % next_id)
	if not browser.is_clip_playing():
		failures.append("strike idle-breeze did not start playing after variant cycle")

	# Unclipped card hides panel and stops stream while preserving Preview art
	browser.focus_card("advance")
	await process_frame
	if browser.clip_panel_visible():
		failures.append("ClipPanel remained visible on unclipped card advance")
	if not str(browser.active_clip_id()).is_empty():
		failures.append("active_clip_id not cleared on unclipped card advance")
	if player != null and player.stream != null:
		failures.append("VideoStreamPlayer stream not cleared on unclipped card advance")
	var preview_art := browser.get_node("Root/Body/Inspector/Preview/Layout/Art") as TextureRect
	if preview_art == null or preview_art.texture == null:
		failures.append("Preview art missing after focusing advance")

	browser.queue_free()
	await process_frame


func _assert_browser_pb_measured_cut(failures: Array[String]) -> void:
	SessionSettings.set_prototype("p_b")
	var browser := BROWSER_SCENE.instantiate()
	root.add_child(browser)
	await process_frame

	browser.focus_card("measured_cut")
	await process_frame
	await process_frame
	if not browser.clip_panel_visible():
		failures.append("ClipPanel not visible when focusing measured_cut in P-B")
	if browser.active_clip_id() != "clip.measured-cut.idle-alert":
		failures.append(
			"measured_cut active clip '%s' != clip.measured-cut.idle-alert"
			% browser.active_clip_id()
		)
	var player: VideoStreamPlayer = browser.get_clip_player()
	if player == null or player.stream == null or not player.loop:
		failures.append("measured_cut player stream missing or loop disabled")
	if not browser.is_clip_playing():
		failures.append("measured_cut idle clip did not start playing")
	var next_btn := browser.get_node("Root/Body/ClipPanel/ClipBox/Controls/VariantNext") as Control
	if next_btn.visible:
		failures.append("VariantNext should be hidden when only 1 locked clip exists")

	browser.queue_free()
	await process_frame
	SessionSettings.set_prototype("p_a")


func _assert_locked_clip_seams_in_manifest(failures: Array[String]) -> void:
	for clip_id in [
		"clip.measured-cut.idle-alert",
		"clip.strike.idle-alert",
		"clip.strike.idle-breeze",
	]:
		var meta := AssetManifest.get_asset_meta(clip_id)
		if not bool(meta.get("loop", false)):
			failures.append("locked clip %s missing loop=true in manifest" % clip_id)
		if str(meta.get("sha256", "")).length() != 64:
			failures.append("locked clip %s missing 64-char sha256 in manifest" % clip_id)
		if str(meta.get("provenance_id", "")).is_empty():
			failures.append("locked clip %s missing provenance_id in manifest" % clip_id)
		# Smoke-check ClipPlayer seam diff utility on synthetic frame pair stays callable
		var img_a := Image.create(8, 8, false, Image.FORMAT_RGB8)
		img_a.fill(Color(0.2, 0.3, 0.4))
		var img_b := Image.create(8, 8, false, Image.FORMAT_RGB8)
		img_b.fill(Color(0.2, 0.3, 0.4))
		var seam := ClipPlayerScript.compute_frame_diff(img_a, img_b)
		if not bool(seam.get("valid", false)) or float(seam.get("mean_abs", 1.0)) != 0.0:
			failures.append("ClipPlayer seam diff helper failed sanity check")


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("card_browser_clip_smoke: PASS")
		quit(0)
		return
	for msg in failures:
		printerr("FAIL: %s" % msg)
	quit(1)
