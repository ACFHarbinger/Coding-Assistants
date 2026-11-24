extends SceneTree

## Headless smoke test for dev clip playback, loop-seam diff, --crossfade N, FX overlay
## stack, idle -> fx_attack -> idle sequence, and <-/-> frame scrubber (T158/T169/T179/T189/T199).

const ClipPlayerScript := preload("res://scripts/dev/clip_player.gd")
const ClipPlayerScene := preload("res://scenes/dev/clip_player.tscn")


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
	_assert_frame_scrubber(failures)
	await _assert_idle_fx_idle_sequence(failures)
	_finish(failures)


func _assert_cli_arg_parsing(failures: Array[String]) -> void:
	var parsed_space := (
		ClipPlayerScript
		. parse_cli_args(
			PackedStringArray(
				[
					"--sequence",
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
	if not bool(parsed_space.get("sequence", false)):
		failures.append("parse_cli_args --sequence failed: %s" % str(parsed_space))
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
	var before_mean := float(report["before"].get("mean_abs", 0.0))
	var after_mean := float(report["after"].get("mean_abs", -1.0))
	var step_mean := float(report["max_tail_step"].get("mean_abs", 999.0))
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
	var player := ClipPlayerScene.instantiate()
	player.auto_play = false
	root.add_child(player)
	var ok: bool = player.load_clip("clip.does-not-exist", "temp/renders/clips/does-not-exist.ogv")
	var pb: Dictionary = player.get_playback_state()
	if ok:
		failures.append("missing clip unexpectedly returned true")
	if str(pb.get("source", "")) != "missing":
		failures.append("missing clip source expected 'missing', got '%s'" % str(pb.get("source")))
	if str(pb.get("status", "")).find("Clip not found") < 0:
		failures.append("missing clip status text unexpected: '%s'" % str(pb.get("status")))
	player.free()


func _assert_fx_overlay_stack(failures: Array[String]) -> void:
	var player := ClipPlayerScene.instantiate()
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

	var other_key := InputEventKey.new()
	other_key.keycode = KEY_A
	other_key.pressed = true
	if player.handle_key_event(other_key) or bool(player.get_fx_state().get("active", false)):
		failures.append("unrelated key unexpectedly triggered FX overlay")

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

	var step_s: float = 1.0 / float(player.fx_fps)
	for expected_idx in range(1, 4):
		player.step_fx_overlay(step_s)
		var fx_step: Dictionary = player.get_fx_state()
		if not bool(fx_step.get("active", false)) or int(fx_step.get("index", -1)) != expected_idx:
			failures.append("FX overlay expected frame %d, got %s" % [expected_idx, str(fx_step)])
	player.step_fx_overlay(step_s)
	if bool(player.get_fx_state().get("active", false)) or fx_rect.visible:
		failures.append("FX overlay did not hide cleanly after finishing all 4 frames")

	var missing_count: int = player.load_fx_stack(
		PackedStringArray(["res://art/concepts/cards/measured_cut-rig/fx/missing_fx.png"])
	)
	if missing_count != 0 or player.trigger_fx_overlay():
		failures.append("missing FX stack unexpectedly loaded or triggered")
	player.free()


func _assert_frame_scrubber(failures: Array[String]) -> void:
	var player := ClipPlayerScene.instantiate()
	player.auto_play = false
	root.add_child(player)

	var counter := player.get_node("Margin/Layout/MediaRow/PlayerBox/FrameCounter") as Label
	var scrubber := player.get_node("Margin/Layout/ScrubberRow/Scrubber") as HSlider
	var fx_rect := player.get_node("Margin/Layout/MediaRow/PlayerBox/FxOverlay") as TextureRect
	if counter == null or scrubber == null:
		failures.append("FrameCounter or Scrubber missing from clip_player.tscn")
		player.free()
		return

	# Default sequence: 4 pre-idle (0..3) + 4 fx_attack (4..7) + 4 post-idle (8..11) = 12 frames.
	player.start_attack_sequence(0.25, 0.25, 6)
	var right_key := InputEventKey.new()
	right_key.keycode = KEY_RIGHT
	right_key.pressed = true
	var left_key := InputEventKey.new()
	left_key.keycode = KEY_LEFT
	left_key.pressed = true

	# Stepping right from 0 -> 1 activates scrub mode and updates on-screen frame counter.
	if not player.handle_key_event(right_key):
		failures.append("Right arrow key did not step scrubber")
	var st1: Dictionary = player.get_sequence_state()
	if not bool(st1.get("scrubbing", false)) or int(st1.get("frame", -1)) != 1:
		failures.append("scrubber expected frame 1 in scrub mode, got %s" % str(st1))
	if not bool(player.get_playback_state().get("paused", false)):
		failures.append("scrubber did not pause player on frame step")
	if counter.text.find("Frame 01 / 11") < 0 or counter.text.find("SCRUB") < 0:
		failures.append("on-screen FrameCounter unexpected at f01: '%s'" % counter.text)
	if fx_rect.visible:
		failures.append("FxOverlay should stay hidden on pre-idle frame 1")

	# Step forward into fx_attack window (frame 4 = fx_smear_01.png, frame 7 = fx_impact_flash.png).
	for _step in range(3):
		player.handle_key_event(right_key)
	var st4: Dictionary = player.get_sequence_state()
	if int(st4.get("frame", -1)) != 4 or str(st4.get("phase", "")) != "fx_attack":
		failures.append("scrubber expected fx_attack at frame 4, got %s" % str(st4))
	if not fx_rect.visible or fx_rect.texture == null:
		failures.append("FxOverlay did not show texture at scrubbed frame 4")
	if counter.text.find("Frame 04 / 11") < 0 or counter.text.find("fx_smear_01.png") < 0:
		failures.append("FrameCounter did not show fx_smear_01.png at f04: '%s'" % counter.text)

	# Jump to post-idle frame 8 -> FX hidden; step back with Left arrow -> frame 7 restores flash.
	player.scrub_sequence_frame(8, true)
	var st8: Dictionary = player.get_sequence_state()
	if str(st8.get("phase", "")) != "idle_return" or fx_rect.visible:
		failures.append("scrubber frame 8 should be idle_return with FX hidden: %s" % str(st8))
	player.handle_key_event(left_key)
	var st7: Dictionary = player.get_sequence_state()
	if int(st7.get("frame", -1)) != 7 or str(st7.get("phase", "")) != "fx_attack":
		failures.append("Left arrow from f08 expected f07 fx_attack, got %s" % str(st7))
	if not fx_rect.visible or counter.text.find("fx_impact_flash.png") < 0:
		failures.append("f07 did not restore fx_impact_flash.png: '%s'" % counter.text)

	# Boundary clamping: 0 and total_frames - 1.
	player.scrub_sequence_frame(0, true)
	player.handle_key_event(left_key)
	if int(player.get_sequence_state().get("frame", -1)) != 0:
		failures.append("Left arrow at frame 0 did not clamp at 0")
	player.scrub_sequence_frame(999, true)
	if int(player.get_sequence_state().get("frame", -1)) != 11 or int(scrubber.value) != 11:
		failures.append("scrubber did not clamp upper bound at 11")
	player.free()


func _assert_idle_fx_idle_sequence(failures: Array[String]) -> void:
	var player := ClipPlayerScene.instantiate()
	player.auto_play = false
	root.add_child(player)

	var fx_rect := player.get_node("Margin/Layout/MediaRow/PlayerBox/FxOverlay") as TextureRect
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
		if not player.load_clip(ClipPlayerScript.DEFAULT_CLIP_ID, fixture_arg):
			failures.append("keeper clip failed to load: %s" % path)
		else:
			await process_frame
			await process_frame
			await process_frame
			var pb: Dictionary = player.get_playback_state()
			if not bool(pb.get("looping", false)) or not bool(pb.get("playing", false)):
				failures.append("keeper idle clip did not enter looping playback: %s" % str(pb))

			if not player.start_attack_sequence(0.125, 0.125, 6):
				failures.append("start_attack_sequence returned false")
			player.step_sequence(0.125)
			if (
				str(player.get_sequence_state().get("phase", "")) != "fx_attack"
				or not fx_rect.visible
			):
				failures.append("sequence did not enter fx_attack phase")
			var step_s: float = 1.0 / float(player.fx_fps)
			for _i in range(4):
				player.step_sequence(step_s)
			player.step_sequence(0.125)
			var s_done: Dictionary = player.get_sequence_state()
			var expected_hist := PackedStringArray(["idle", "fx_attack", "idle"])
			if s_done.get("history", PackedStringArray()) != expected_hist:
				failures.append("sequence history unexpected: %s" % str(s_done))

			var frame_img: Image = player.sample_current_frame()
			if frame_img == null or frame_img.is_empty():
				failures.append("clip_player did not decode a video frame from %s" % path)
			else:
				var shifted := Image.create(
					frame_img.get_width(), frame_img.get_height(), false, Image.FORMAT_RGB8
				)
				shifted.fill(Color8(120, 100, 90))
				var live_seq: Array[Image] = [
					frame_img, shifted, shifted, shifted, shifted, shifted, shifted
				]
				var live_cf: Dictionary = player.apply_crossfade_preview(live_seq, 6)
				if not bool(live_cf.get("valid", false)):
					failures.append("crossfade preview failed on decoded keeper frame")
				var s_seam: Dictionary = player.get_sequence_state()
				var before_val := float(s_seam.get("seam_before", -1.0))
				var after_val := float(s_seam.get("seam_after", 999.0))
				if before_val <= 0.0 or after_val >= before_val:
					failures.append(
						(
							"idle loop-seam crossfade did not improve: %.2f -> %.2f"
							% [before_val, after_val]
						)
					)
				print(
					(
						"clip_player_smoke: sequence+scrubber OK (%dx%d %s, seam %.2f->%.2f)"
						% [
							frame_img.get_width(),
							frame_img.get_height(),
							str(player.get_playback_state().get("source", "")),
							before_val,
							after_val,
						]
					)
				)
	else:
		failures.append("manifest keeper clip missing: %s" % ClipPlayerScript.DEFAULT_CLIP_ID)

	player.free()


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("clip_player_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
