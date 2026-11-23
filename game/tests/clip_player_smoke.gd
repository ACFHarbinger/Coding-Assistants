extends SceneTree

## Headless smoke test for dev clip playback, loop-seam diff, --crossfade N, and FX overlay
## stack triggered by key (T158/T169/T179).

const ClipPlayerScript := preload("res://scripts/dev/clip_player.gd")
const _SCENE_PATH := "res://scenes/dev/clip_player.tscn"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	_assert_cli_arg_parsing(failures)
	_assert_frame_diff_math(failures)
	_assert_crossfade_math(failures)
	_assert_missing_clip_fallback(failures)
	_assert_fx_overlay_stack(failures)
	await _assert_scene_and_keeper_clip(failures)
	_finish(failures)


func _assert_cli_arg_parsing(failures: Array[String]) -> void:
	var parsed_space := (
		ClipPlayerScript
		. parse_cli_args(
			PackedStringArray(
				[
					"--crossfade",
					"6",
					"--clip",
					"clip.demo",
					"--fx",
					"res://a.png,res://b.png",
					"/tmp/demo.ogv",
				]
			)
		)
	)
	if int(parsed_space.get("crossfade", -1)) != 6:
		failures.append("parse_cli_args --crossfade 6 failed: %s" % str(parsed_space))
	if str(parsed_space.get("clip_id", "")) != "clip.demo":
		failures.append("parse_cli_args --clip failed: %s" % str(parsed_space))
	if str(parsed_space.get("fixture_path", "")) != "/tmp/demo.ogv":
		failures.append("parse_cli_args positional path failed: %s" % str(parsed_space))
	var fx_list: PackedStringArray = parsed_space.get("fx_paths", PackedStringArray())
	if fx_list.size() != 2 or fx_list[0] != "res://a.png" or fx_list[1] != "res://b.png":
		failures.append("parse_cli_args --fx failed: %s" % str(fx_list))

	var parsed_eq := ClipPlayerScript.parse_cli_args(PackedStringArray(["--crossfade=4"]))
	if int(parsed_eq.get("crossfade", -1)) != 4:
		failures.append("parse_cli_args --crossfade=4 failed: %s" % str(parsed_eq))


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


func _assert_crossfade_math(failures: Array[String]) -> void:
	# 6-frame synthetic clip ramping from RGB(0,0,0) to RGB(60,60,60): raw seam jump is 60/255.
	var seq: Array[Image] = []
	for step in range(6):
		var frame := Image.create(4, 4, false, Image.FORMAT_RGB8)
		var level := step * 12
		frame.fill(Color8(level, level, level))
		seq.append(frame)

	var report := ClipPlayerScript.evaluate_crossfade_seam(seq, 3)
	if not bool(report.get("valid", false)):
		failures.append("crossfade seam report was marked invalid")
		return
	var before: Dictionary = report["before"]
	var after: Dictionary = report["after"]
	var tail_step: Dictionary = report["max_tail_step"]
	var before_mean := float(before.get("mean_abs", 0.0))
	var after_mean := float(after.get("mean_abs", -1.0))
	var step_mean := float(tail_step.get("mean_abs", 999.0))
	if absf(before_mean - 60.0) > 0.05:
		failures.append("crossfade before mean_abs expected 60.0, got %.2f" % before_mean)
	if after_mean > 0.01:
		failures.append("crossfade after mean_abs expected 0.0, got %.2f" % after_mean)
	if step_mean >= before_mean:
		failures.append(
			(
				"crossfade peak tail step %.2f did not improve over raw seam %.2f"
				% [step_mean, before_mean]
			)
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


func _assert_fx_overlay_stack(failures: Array[String]) -> void:
	var packed: PackedScene = load(_SCENE_PATH)
	if packed == null:
		failures.append("clip_player scene did not load for FX overlay test")
		return
	var player := packed.instantiate()
	player.auto_play = false
	root.add_child(player)

	var fx_rect := player.get_node("Margin/Layout/MediaRow/PlayerBox/FxOverlay") as TextureRect
	if fx_rect == null:
		failures.append("FxOverlay TextureRect missing from clip_player.tscn")
		player.free()
		return
	var fx0: Dictionary = player.get_fx_state()
	if int(fx0.get("frame_count", 0)) != 4:
		failures.append("expected 4 default FX frames, got %d" % int(fx0.get("frame_count", 0)))
	if bool(fx0.get("active", false)) or fx_rect.visible:
		failures.append("FX overlay should be idle and hidden before key trigger")

	# Unrelated key must not trigger the FX overlay.
	var other_key := InputEventKey.new()
	other_key.keycode = KEY_A
	other_key.pressed = true
	if player.handle_key_event(other_key) or bool(player.get_fx_state().get("active", false)):
		failures.append("unrelated key unexpectedly triggered FX overlay")

	# Space key triggers the 4-frame smear + impact flash stack.
	var trigger_key := InputEventKey.new()
	trigger_key.keycode = KEY_SPACE
	trigger_key.pressed = true
	if not player.handle_key_event(trigger_key):
		failures.append("Space key failed to trigger FX overlay stack")
	var fx_start: Dictionary = player.get_fx_state()
	if (
		not bool(fx_start.get("active", false))
		or int(fx_start.get("index", -1)) != 0
		or not fx_rect.visible
	):
		failures.append("FX overlay did not activate frame 0 on Space trigger")
	if fx_rect.texture == null or int(fx_start.get("trigger_count", 0)) != 1:
		failures.append("FX overlay texture or trigger count unexpected after trigger")

	var seen_textures: Array[Texture2D] = [fx_rect.texture]
	var step_s: float = 1.0 / float(player.fx_fps)
	for expected_idx in range(1, 4):
		player.step_fx_overlay(step_s)
		var fx_step: Dictionary = player.get_fx_state()
		if not bool(fx_step.get("active", false)) or int(fx_step.get("index", -1)) != expected_idx:
			(
				failures
				. append(
					(
						"FX overlay expected frame %d, got active=%s idx=%d"
						% [
							expected_idx,
							str(fx_step.get("active", false)),
							int(fx_step.get("index", -1)),
						]
					)
				)
			)
		elif fx_rect.texture == null:
			failures.append("FX overlay texture became null on frame %d" % expected_idx)
		else:
			seen_textures.append(fx_rect.texture)
	if seen_textures.size() == 4 and seen_textures[0] == seen_textures[3]:
		failures.append("FX overlay frames 0 and 3 unexpectedly share the same texture")

	# One more frame step completes the FX burst and hides the overlay cleanly.
	player.step_fx_overlay(step_s)
	if (
		bool(player.get_fx_state().get("active", false))
		or fx_rect.visible
		or fx_rect.texture != null
	):
		failures.append("FX overlay did not hide cleanly after finishing all 4 frames")

	# Missing FX paths fall back cleanly without crashing.
	var missing_count: int = player.load_fx_stack(
		PackedStringArray(["res://art/concepts/cards/measured_cut-rig/fx/missing_fx.png"])
	)
	if missing_count != 0 or player.trigger_fx_overlay():
		failures.append("missing FX stack unexpectedly loaded or triggered")
	player.free()


func _assert_scene_and_keeper_clip(failures: Array[String]) -> void:
	var packed: PackedScene = load(_SCENE_PATH)
	if packed == null:
		failures.append("clip_player scene did not load for fixture test")
		return
	var player := packed.instantiate()
	player.auto_play = false
	root.add_child(player)

	# Verify apply_crossfade_preview populates both before/after UI previews and label.
	var seq: Array[Image] = []
	for step in range(5):
		var frame := Image.create(8, 8, false, Image.FORMAT_RGB8)
		var v := 40 + step * 15
		frame.fill(Color8(v, 40, 40))
		seq.append(frame)
	var preview: Dictionary = player.apply_crossfade_preview(seq, 3)
	if not bool(preview.get("valid", false)):
		failures.append("apply_crossfade_preview returned invalid report")
	var seam_text: String = player.get_seam_text()
	if seam_text.find("before=20.00") < 0 or seam_text.find("after --crossfade 3: 0.00") < 0:
		failures.append("crossfade seam label unexpected: '%s'" % seam_text)
	var before_rect := player.get_node("Margin/Layout/MediaRow/SeamPanel/SeamDiff") as TextureRect
	var after_rect := (
		player.get_node("Margin/Layout/MediaRow/SeamPanel/CrossfadeDiff") as TextureRect
	)
	if before_rect.texture == null or after_rect.texture == null:
		failures.append("before/after crossfade TextureRects were not populated")

	# Verify live playback of the promoted manifest keeper .ogv + concurrent FX overlay trigger.
	var parsed := ClipPlayerScript.parse_cli_args(OS.get_cmdline_user_args())
	var fixture_arg := str(parsed.get("fixture_path", ""))
	if fixture_arg.is_empty():
		fixture_arg = ClipPlayerScript.DEFAULT_DEV_FIXTURE
	var resolved := ClipPlayerScript.resolve_clip_path(
		ClipPlayerScript.DEFAULT_CLIP_ID, fixture_arg
	)
	var path := str(resolved.get("path", ""))
	if not path.is_empty():
		player.crossfade_frames = 6
		var loaded: bool = player.load_clip(ClipPlayerScript.DEFAULT_CLIP_ID, fixture_arg)
		if not loaded:
			failures.append("keeper clip failed to load: %s" % path)
		else:
			await process_frame
			await process_frame
			await process_frame
			if not player.is_looping():
				failures.append("clip_player did not enable loop=true")
			if not player.is_playing():
				failures.append("clip_player did not enter playing state on %s" % path)
			var trigger_key := InputEventKey.new()
			trigger_key.keycode = KEY_SPACE
			trigger_key.pressed = true
			if (
				not player.handle_key_event(trigger_key)
				or not bool(player.get_fx_state().get("active", false))
			):
				failures.append("FX overlay did not trigger over live playing idle clip")
			var frame_img: Image = player.sample_current_frame()
			if frame_img == null or frame_img.is_empty():
				failures.append("clip_player did not decode a video frame from %s" % path)
			else:
				var shifted := Image.create(
					frame_img.get_width(), frame_img.get_height(), false, Image.FORMAT_RGB8
				)
				shifted.fill(Color8(120, 100, 90))
				var live_seq: Array[Image] = [frame_img, shifted, shifted, shifted]
				var live_cf: Dictionary = player.apply_crossfade_preview(live_seq, 2)
				if not bool(live_cf.get("valid", false)):
					failures.append("crossfade preview failed on decoded keeper frame")
				var before_val := float(live_cf["before"].get("mean_abs", 0.0))
				var after_val := float(live_cf["after"].get("mean_abs", 999.0))
				if after_val >= before_val:
					failures.append(
						(
							"keeper crossfade did not reduce seam diff: %.2f -> %.2f"
							% [before_val, after_val]
						)
					)
				print(
					(
						"clip_player_smoke: decoded %dx%d from %s (%s) crossfade %.2f -> %.2f fx=%d"
						% [
							frame_img.get_width(),
							frame_img.get_height(),
							player.get_source_kind(),
							path.get_file(),
							before_val,
							after_val,
							int(player.get_fx_state().get("frame_count", 0)),
						]
					)
				)
	else:
		print(
			(
				"clip_player_smoke: keeper clip not present on disk; "
				+ "math + crossfade + FX + UI checks passed"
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
