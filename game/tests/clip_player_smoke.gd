extends SceneTree

## Headless smoke test for dev clip playback and loop-seam diff (T158, Roadmap P2-7).

const ClipPlayerScript := preload("res://scripts/dev/clip_player.gd")
const _SCENE_PATH := "res://scenes/dev/clip_player.tscn"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_assert_frame_diff_math(failures)
	_assert_missing_clip_fallback(failures)
	await _assert_scene_and_optional_fixture(failures)
	_finish(failures)


func _assert_frame_diff_math(failures: Array[String]) -> void:
	var img_a := Image.create(4, 4, false, Image.FORMAT_RGB8)
	img_a.fill(Color8(10, 20, 30))
	var img_same := Image.create(4, 4, false, Image.FORMAT_RGB8)
	img_same.fill(Color8(10, 20, 30))
	var zero_diff := ClipPlayerScript.compute_frame_diff(img_a, img_same)
	if not bool(zero_diff.get("valid", false)):
		failures.append("identical frame diff was marked invalid")
	elif (
		absf(float(zero_diff.get("mean_abs", -1.0))) > 0.001
		or int(zero_diff.get("max_abs", -1)) != 0
	):
		failures.append("identical frame diff expected 0.0/0, got %s" % str(zero_diff))

	var img_b := Image.create(4, 4, false, Image.FORMAT_RGB8)
	img_b.fill(Color8(20, 30, 50))
	var known := ClipPlayerScript.compute_frame_diff(img_a, img_b)
	# Channel deltas per pixel: (10, 10, 20) -> mean = 40/3 = 13.333..., max = 20.
	var expected_mean := 40.0 / 3.0
	if not bool(known.get("valid", false)):
		failures.append("known frame diff was marked invalid")
	elif absf(float(known.get("mean_abs", 0.0)) - expected_mean) > 0.05:
		failures.append(
			(
				"known frame diff mean_abs expected %.2f, got %.2f"
				% [expected_mean, float(known.get("mean_abs", 0.0))]
			)
		)
	elif int(known.get("max_abs", 0)) != 20:
		failures.append(
			"known frame diff max_abs expected 20, got %d" % int(known.get("max_abs", 0))
		)


func _assert_missing_clip_fallback(failures: Array[String]) -> void:
	var packed: PackedScene = load(_SCENE_PATH)
	if packed == null:
		failures.append("clip_player scene did not load")
		return
	var player := packed.instantiate()
	player.auto_play = false
	root.add_child(player)
	var ok: bool = player.load_clip("clip.does-not-exist", "temp/renders/clips/does-not-exist.ogv")
	if ok:
		failures.append("missing clip unexpectedly returned true")
	if player.get_source_kind() != "missing":
		failures.append(
			"missing clip source_kind expected 'missing', got '%s'" % player.get_source_kind()
		)
	if player.get_status_text().find("Clip not found") < 0:
		failures.append("missing clip status text unexpected: '%s'" % player.get_status_text())
	player.free()


func _assert_scene_and_optional_fixture(failures: Array[String]) -> void:
	var packed: PackedScene = load(_SCENE_PATH)
	if packed == null:
		failures.append("clip_player scene did not load for fixture test")
		return
	var player := packed.instantiate()
	player.auto_play = false
	root.add_child(player)

	# Verify update_seam_diff populates the UI texture and label cleanly.
	var img_a := Image.create(8, 8, false, Image.FORMAT_RGB8)
	img_a.fill(Color8(40, 40, 40))
	var img_b := Image.create(8, 8, false, Image.FORMAT_RGB8)
	img_b.fill(Color8(46, 40, 40))
	var ui_diff: Dictionary = player.update_seam_diff(img_a, img_b)
	if not bool(ui_diff.get("valid", false)):
		failures.append("update_seam_diff did not produce a valid diff")
	if player.get_seam_text().find("mean_abs=2.00") < 0:
		failures.append("update_seam_diff label unexpected: '%s'" % player.get_seam_text())

	# If the local keeper dev fixture exists on disk (gitignored on CI), verify real Theora playback.
	var user_args := OS.get_cmdline_user_args()
	var fixture_arg := (
		user_args[0] if not user_args.is_empty() else ClipPlayerScript.DEFAULT_DEV_FIXTURE
	)
	var resolved := ClipPlayerScript.resolve_clip_path(
		ClipPlayerScript.DEFAULT_CLIP_ID, fixture_arg
	)
	var path := str(resolved.get("path", ""))
	if not path.is_empty():
		var loaded: bool = player.load_clip(ClipPlayerScript.DEFAULT_CLIP_ID, fixture_arg)
		if not loaded:
			failures.append("dev fixture clip failed to load: %s" % path)
		else:
			await process_frame
			await process_frame
			await process_frame
			if not player.is_looping():
				failures.append("clip_player did not enable loop=true")
			if not player.is_playing():
				failures.append("clip_player did not enter playing state on %s" % path)
			var frame_img: Image = player.sample_current_frame()
			if frame_img == null or frame_img.is_empty():
				failures.append("clip_player did not decode a video frame from %s" % path)
			else:
				var self_diff: Dictionary = player.update_seam_diff(frame_img, frame_img)
				if (
					not bool(self_diff.get("valid", false))
					or int(self_diff.get("max_abs", -1)) != 0
				):
					failures.append("decoded frame self-diff failed: %s" % str(self_diff))
				print(
					(
						"clip_player_smoke: decoded %dx%d from %s (%s)"
						% [
							frame_img.get_width(),
							frame_img.get_height(),
							player.get_source_kind(),
							path.get_file(),
						]
					)
				)
	else:
		print(
			(
				"clip_player_smoke: dev fixture .ogv not present on disk (expected on CI); "
				+ "math + UI checks passed"
			)
		)

	player.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("clip_player_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
