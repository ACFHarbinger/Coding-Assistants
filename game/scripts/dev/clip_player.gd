extends Control

## Dev clip playback scene for Roadmap P2-7 (T158, --crossfade N T169, FX overlay T179,
## idle -> fx_attack -> idle sequence T189, frame-step scrubber <-/-> + counter T199).
## Loads an .ogv clip by manifest ID (falling back to a local dev fixture path),
## loops playback with a loop-seam crossfade preview, plays a key-triggered or
## sequenced FX attack overlay stack, and supports <-/-> frame-step scrubbing.

const Manifest := preload("res://scripts/ui/asset_manifest.gd")

const DEFAULT_CLIP_ID := "clip.measured-cut.idle-alert"
const DEFAULT_DEV_FIXTURE := (
	"temp/renders/clips/measured-cut/" + "measured-cut_blade-ready_idle-alert_seed7_fast.ogv"
)
const DEFAULT_FX_PATHS: Array[String] = [
	"res://art/concepts/cards/measured_cut-rig/fx/fx_smear_01.png",
	"res://art/concepts/cards/measured_cut-rig/fx/fx_smear_02.png",
	"res://art/concepts/cards/measured_cut-rig/fx/fx_smear_03.png",
	"res://art/concepts/cards/measured_cut-rig/fx/fx_impact_flash.png",
]
const DIFF_GAIN := 8
const DEFAULT_FPS := 16.0
const DEFAULT_SEQUENCE_CROSSFADE := 6

@export var clip_id: String = DEFAULT_CLIP_ID
@export var dev_fixture_rel: String = DEFAULT_DEV_FIXTURE
@export var auto_play: bool = true
@export var crossfade_frames: int = 0
@export var fx_paths: PackedStringArray = PackedStringArray(DEFAULT_FX_PATHS)
@export var fx_trigger_key: Key = KEY_SPACE
@export var sequence_trigger_key: Key = KEY_ENTER
@export var fx_fps: float = DEFAULT_FPS

var _loaded_path: String = ""
var _source_kind: String = "missing"
var _first_frame: Image = null
var _first_texture: ImageTexture = null
var _last_frame: Image = null
var _tail_frames: Array[Image] = []
var _last_pos: float = -1.0
var _clip_duration: float = 0.0
var _loop_count: int = 0
var _last_seam_diff: Dictionary = {}
var _last_crossfade_report: Dictionary = {}

var _fx_textures: Array[Texture2D] = []
var _fx_names: PackedStringArray = PackedStringArray()
var _fx_active: bool = false
var _fx_elapsed: float = 0.0
var _fx_index: int = -1
var _fx_trigger_count: int = 0

var _seq_active: bool = false
var _seq_phase: String = "idle"
var _seq_elapsed: float = 0.0
var _seq_pre_s: float = 0.25
var _seq_post_s: float = 0.25
var _seq_history: PackedStringArray = PackedStringArray()
var _seq_completed: int = 0

var _scrub_active: bool = false
var _scrub_frame: int = 0
var _updating_slider: bool = false

@onready var _player: VideoStreamPlayer = $Margin/Layout/MediaRow/PlayerBox/Player
@onready var _crossfade_overlay: TextureRect = $Margin/Layout/MediaRow/PlayerBox/CrossfadeOverlay
@onready var _fx_overlay: TextureRect = $Margin/Layout/MediaRow/PlayerBox/FxOverlay
@onready var _frame_counter: Label = $Margin/Layout/MediaRow/PlayerBox/FrameCounter
@onready var _status: Label = $Margin/Layout/Status
@onready var _seam_label: Label = $Margin/Layout/SeamLabel
@onready var _fx_label: Label = $Margin/Layout/FxLabel
@onready var _prev_btn: Button = $Margin/Layout/ScrubberRow/PrevBtn
@onready var _scrubber: HSlider = $Margin/Layout/ScrubberRow/Scrubber
@onready var _next_btn: Button = $Margin/Layout/ScrubberRow/NextBtn
@onready var _seam_diff_rect: TextureRect = $Margin/Layout/MediaRow/SeamPanel/SeamDiff
@onready var _crossfade_header: Label = $Margin/Layout/MediaRow/SeamPanel/CrossfadeHeader
@onready var _crossfade_diff_rect: TextureRect = $Margin/Layout/MediaRow/SeamPanel/CrossfadeDiff


func _ready() -> void:
	if _prev_btn != null:
		_prev_btn.pressed.connect(func() -> void: scrub_sequence_frame(-1))
	if _next_btn != null:
		_next_btn.pressed.connect(func() -> void: scrub_sequence_frame(1))
	if _scrubber != null:
		_scrubber.value_changed.connect(_on_scrubber_changed)

	var parsed := parse_cli_args(OS.get_cmdline_user_args())
	if int(parsed.get("crossfade", 0)) > 0:
		crossfade_frames = int(parsed["crossfade"])
	if not str(parsed.get("clip_id", "")).is_empty():
		clip_id = str(parsed["clip_id"])
	if not str(parsed.get("fixture_path", "")).is_empty():
		dev_fixture_rel = str(parsed["fixture_path"])
	var cli_fx: PackedStringArray = parsed.get("fx_paths", PackedStringArray())
	if not cli_fx.is_empty():
		fx_paths = cli_fx
	var run_seq := bool(parsed.get("sequence", false))
	if run_seq and crossfade_frames <= 0:
		crossfade_frames = DEFAULT_SEQUENCE_CROSSFADE
	load_fx_stack(fx_paths)
	if auto_play:
		load_clip(clip_id, dev_fixture_rel)
	if run_seq:
		start_attack_sequence(0.25, 0.25, crossfade_frames)
	_sync_scrubber_ui()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		if handle_key_event(event as InputEventKey):
			get_viewport().set_input_as_handled()


func _process(delta: float) -> void:
	if not _scrub_active:
		if _seq_active:
			step_sequence(delta)
		elif _fx_active:
			step_fx_overlay(delta)
	if _player == null or not _player.is_playing():
		return
	var img := sample_current_frame()
	if img == null or img.is_empty():
		return
	var pos := _player.stream_position
	if not _scrub_active:
		_sync_scrubber_ui()
	if _first_frame == null:
		_first_frame = img.duplicate()
		_first_texture = ImageTexture.create_from_image(_first_frame)
		_last_frame = img.duplicate()
		_tail_frames = [img.duplicate()]
		_last_pos = pos
		_seam_label.text = (
			"Loop seam diff: captured first frame (%dx%d), waiting for loop wrap..."
			% [img.get_width(), img.get_height()]
		)
		return

	if _last_pos >= 0.0 and pos + 0.05 < _last_pos and _last_frame != null:
		_clip_duration = maxf(_clip_duration, _last_pos)
		_loop_count += 1
		if crossfade_frames > 0 and _tail_frames.size() >= 1:
			var seq: Array[Image] = [_first_frame]
			seq.append_array(_tail_frames)
			apply_crossfade_preview(seq, crossfade_frames)
		else:
			_update_seam_diff(_first_frame, _last_frame)
		_tail_frames.clear()

	_last_frame = img.duplicate()
	_last_pos = pos
	_push_tail_frame(img)
	_update_live_crossfade_overlay(pos)


func _on_scrubber_changed(value: float) -> void:
	if _updating_slider:
		return
	scrub_sequence_frame(int(round(value)), true)


func _push_tail_frame(img: Image) -> void:
	var cap := maxi(crossfade_frames + 2, 2)
	_tail_frames.append(img.duplicate())
	while _tail_frames.size() > cap:
		_tail_frames.remove_at(0)


func _update_live_crossfade_overlay(pos: float) -> void:
	if _crossfade_overlay == null:
		return
	if crossfade_frames <= 0 or _clip_duration <= 0.0 or _first_texture == null:
		_crossfade_overlay.visible = false
		return
	var window_s := float(crossfade_frames) / DEFAULT_FPS
	var fade_start := maxf(0.0, _clip_duration - window_s)
	if pos >= fade_start and window_s > 0.0:
		var weight := clampf((pos - fade_start) / window_s, 0.0, 1.0)
		_crossfade_overlay.texture = _first_texture
		_crossfade_overlay.modulate = Color(1.0, 1.0, 1.0, weight)
		_crossfade_overlay.visible = true
	else:
		_crossfade_overlay.visible = false


static func parse_cli_args(args: PackedStringArray) -> Dictionary:
	var out := {
		"crossfade": 0,
		"clip_id": "",
		"fixture_path": "",
		"fx_paths": PackedStringArray(),
		"sequence": false,
	}
	var i := 0
	while i < args.size():
		var arg := args[i]
		if arg == "--sequence":
			out["sequence"] = true
			i += 1
			continue
		if arg == "--crossfade" and i + 1 < args.size():
			out["crossfade"] = maxi(0, int(args[i + 1]))
			i += 2
			continue
		if arg.begins_with("--crossfade="):
			out["crossfade"] = maxi(0, int(arg.trim_prefix("--crossfade=")))
			i += 1
			continue
		if arg == "--clip" and i + 1 < args.size():
			out["clip_id"] = args[i + 1]
			i += 2
			continue
		if arg.begins_with("--clip="):
			out["clip_id"] = arg.trim_prefix("--clip=")
			i += 1
			continue
		if arg == "--fx" and i + 1 < args.size():
			out["fx_paths"] = _split_fx_arg(args[i + 1])
			i += 2
			continue
		if arg.begins_with("--fx="):
			out["fx_paths"] = _split_fx_arg(arg.trim_prefix("--fx="))
			i += 1
			continue
		if not arg.begins_with("-") and str(out["fixture_path"]).is_empty():
			out["fixture_path"] = arg
		i += 1
	return out


static func _split_fx_arg(raw: String) -> PackedStringArray:
	var out := PackedStringArray()
	for part in raw.split(","):
		var trimmed := part.strip_edges()
		if not trimmed.is_empty():
			out.append(trimmed)
	return out


static func _load_image_texture(path: String) -> Texture2D:
	if path.is_empty():
		return null
	if ResourceLoader.exists(path):
		var res: Resource = load(path)
		if res is Texture2D:
			return res as Texture2D
	var resolved := _resolve_dev_fixture_path(path)
	if not resolved.is_empty() and FileAccess.file_exists(resolved):
		var abs_path := ProjectSettings.globalize_path(resolved)
		var img := Image.load_from_file(abs_path)
		if img != null and not img.is_empty():
			return ImageTexture.create_from_image(img)
	return null


func load_fx_stack(paths: PackedStringArray = fx_paths) -> int:
	fx_paths = paths
	_fx_textures.clear()
	_fx_names = PackedStringArray()
	_fx_active = false
	_fx_elapsed = 0.0
	_fx_index = -1
	if _fx_overlay != null:
		_fx_overlay.texture = null
		_fx_overlay.visible = false
	for path in paths:
		var tex := _load_image_texture(path)
		if tex != null:
			_fx_textures.append(tex)
			_fx_names.append(path.get_file())
	_update_fx_label()
	_sync_scrubber_ui()
	return _fx_textures.size()


func handle_key_event(event: InputEventKey) -> bool:
	if event == null or not event.pressed or event.echo:
		return false
	if event.keycode == KEY_LEFT:
		scrub_sequence_frame(-1)
		return true
	if event.keycode == KEY_RIGHT:
		scrub_sequence_frame(1)
		return true
	if event.keycode == fx_trigger_key:
		_exit_scrub_mode()
		return trigger_fx_overlay()
	if event.keycode == sequence_trigger_key:
		_exit_scrub_mode()
		return start_attack_sequence(0.25, 0.25, maxi(crossfade_frames, DEFAULT_SEQUENCE_CROSSFADE))
	return false


func trigger_fx_overlay() -> bool:
	if _fx_textures.is_empty():
		load_fx_stack(fx_paths)
	if _fx_textures.is_empty():
		_update_fx_label()
		return false
	_fx_active = true
	_fx_elapsed = 0.0
	_fx_index = 0
	_fx_trigger_count += 1
	if _fx_overlay != null:
		_fx_overlay.texture = _fx_textures[0]
		_fx_overlay.visible = true
	_update_fx_label()
	_sync_scrubber_ui()
	return true


func step_fx_overlay(delta: float) -> void:
	if not _fx_active or _fx_textures.is_empty():
		return
	var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
	_fx_elapsed += maxf(delta, 0.0)
	var next_idx := int(floor(_fx_elapsed * rate))
	if next_idx >= _fx_textures.size():
		_fx_active = false
		_fx_index = -1
		if _fx_overlay != null:
			_fx_overlay.texture = null
			_fx_overlay.visible = false
		_update_fx_label()
		_sync_scrubber_ui()
		return
	if next_idx != _fx_index:
		_fx_index = next_idx
		if _fx_overlay != null:
			_fx_overlay.texture = _fx_textures[_fx_index]
			_fx_overlay.visible = true
		_update_fx_label()
		_sync_scrubber_ui()


func start_attack_sequence(
	idle_pre_s: float = 0.25,
	idle_post_s: float = 0.25,
	crossfade_n: int = DEFAULT_SEQUENCE_CROSSFADE
) -> bool:
	if _fx_textures.is_empty():
		load_fx_stack(fx_paths)
	if _fx_textures.is_empty():
		return false
	if crossfade_n > 0:
		crossfade_frames = crossfade_n
	_exit_scrub_mode()
	_seq_active = true
	_seq_phase = "idle"
	_seq_elapsed = 0.0
	_seq_pre_s = maxf(idle_pre_s, 0.0)
	_seq_post_s = maxf(idle_post_s, 0.0)
	_seq_history = PackedStringArray(["idle"])
	_scrub_frame = 0
	_fx_active = false
	_fx_index = -1
	if _fx_overlay != null:
		_fx_overlay.texture = null
		_fx_overlay.visible = false
	_update_fx_label()
	_sync_scrubber_ui()
	return true


func step_sequence(delta: float) -> Dictionary:
	if not _seq_active:
		return get_sequence_state()
	var dt := maxf(delta, 0.0)
	if _seq_phase == "idle":
		_seq_elapsed += dt
		if _seq_elapsed >= _seq_pre_s:
			_seq_phase = "fx_attack"
			_seq_elapsed = 0.0
			_seq_history.append("fx_attack")
			trigger_fx_overlay()
	elif _seq_phase == "fx_attack":
		step_fx_overlay(dt)
		if not _fx_active:
			_seq_phase = "idle_return"
			_seq_elapsed = 0.0
			_seq_history.append("idle")
	elif _seq_phase == "idle_return":
		_seq_elapsed += dt
		if _seq_elapsed >= _seq_post_s:
			_seq_active = false
			_seq_phase = "idle"
			_seq_elapsed = 0.0
			_seq_completed += 1
	_scrub_frame = _live_sequence_frame()
	_update_fx_label()
	_sync_scrubber_ui()
	return get_sequence_state()


func scrub_sequence_frame(delta_or_index: int, absolute: bool = false) -> Dictionary:
	if _fx_textures.is_empty():
		load_fx_stack(fx_paths)
	var total := _sequence_total_frames()
	var max_idx := maxi(0, total - 1)
	if not _scrub_active:
		_scrub_frame = _live_sequence_frame()
		_scrub_active = true
	var target := delta_or_index if absolute else (_scrub_frame + delta_or_index)
	_scrub_frame = clampi(target, 0, max_idx)
	_seq_active = false

	var pre_n := _sequence_pre_frames()
	var fx_n := _fx_textures.size()
	if _scrub_frame < pre_n:
		_seq_phase = "idle"
		_fx_active = false
		_fx_index = -1
		if _fx_overlay != null:
			_fx_overlay.texture = null
			_fx_overlay.visible = false
	elif _scrub_frame < pre_n + fx_n:
		var idx := _scrub_frame - pre_n
		_seq_phase = "fx_attack"
		_fx_active = true
		_fx_index = idx
		if _fx_overlay != null:
			_fx_overlay.texture = _fx_textures[idx]
			_fx_overlay.visible = true
	else:
		_seq_phase = "idle_return"
		_fx_active = false
		_fx_index = -1
		if _fx_overlay != null:
			_fx_overlay.texture = null
			_fx_overlay.visible = false

	if _player != null:
		_player.paused = true
		if _player.stream != null:
			var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
			_player.stream_position = float(_scrub_frame) / rate

	_update_fx_label()
	_sync_scrubber_ui()
	return get_sequence_state()


func _exit_scrub_mode() -> void:
	_scrub_active = false
	if _player != null:
		_player.paused = false


func _sequence_pre_frames() -> int:
	var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
	return maxi(1, int(round(_seq_pre_s * rate)))


func _sequence_post_frames() -> int:
	var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
	return maxi(1, int(round(_seq_post_s * rate)))


func _sequence_total_frames() -> int:
	return _sequence_pre_frames() + _fx_textures.size() + _sequence_post_frames()


func _live_sequence_frame() -> int:
	var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
	var pre_n := _sequence_pre_frames()
	var fx_n := _fx_textures.size()
	var total := _sequence_total_frames()
	if _seq_phase == "fx_attack" and _fx_index >= 0:
		return clampi(pre_n + _fx_index, 0, maxi(0, total - 1))
	if _seq_phase == "idle_return":
		var post_offset := int(floor(_seq_elapsed * rate))
		return clampi(pre_n + fx_n + post_offset, 0, maxi(0, total - 1))
	if _seq_active:
		return clampi(int(floor(_seq_elapsed * rate)), 0, maxi(0, pre_n - 1))
	return clampi(_scrub_frame, 0, maxi(0, total - 1))


func _sync_scrubber_ui() -> void:
	var total := _sequence_total_frames()
	var max_idx := maxi(0, total - 1)
	var cur := clampi(_scrub_frame if _scrub_active else _live_sequence_frame(), 0, max_idx)
	var rate := fx_fps if fx_fps > 0.0 else DEFAULT_FPS
	var sec := float(cur) / rate
	var detail := _seq_phase
	if _seq_phase == "fx_attack" and _fx_index >= 0 and _fx_index < _fx_names.size():
		detail = "fx_attack: %s" % _fx_names[_fx_index]
	var mode_tag := "SCRUB" if _scrub_active else "LIVE"
	if _frame_counter != null:
		_frame_counter.text = (
			"Frame %02d / %02d [%s] (%.2fs · %s)" % [cur, max_idx, detail, sec, mode_tag]
		)
	if _scrubber != null:
		_updating_slider = true
		_scrubber.max_value = float(max_idx)
		_scrubber.tick_count = total
		_scrubber.value = float(cur)
		_updating_slider = false


func _update_fx_label() -> void:
	if _fx_label == null:
		return
	if _fx_textures.is_empty():
		_fx_label.text = "FX overlay: no FX textures loaded"
		return
	if _scrub_active:
		var total := _sequence_total_frames()
		_fx_label.text = (
			"Scrubber paused: frame %02d/%02d (%s) — Left/Right step, Space/Enter resume"
			% [_scrub_frame, maxi(0, total - 1), _seq_phase]
		)
		return
	if _seq_active:
		_fx_label.text = (
			"Sequence idle -> fx_attack -> idle: phase=%s (crossfade=%d, completed=%d)"
			% [_seq_phase, crossfade_frames, _seq_completed]
		)
		return
	var key_name := OS.get_keycode_string(fx_trigger_key)
	if _fx_active and _fx_index >= 0 and _fx_index < _fx_names.size():
		_fx_label.text = (
			"FX overlay: playing frame %d/%d (%s)"
			% [_fx_index + 1, _fx_textures.size(), _fx_names[_fx_index]]
		)
		return
	var suffix := (" (triggered %d×)" % _fx_trigger_count) if _fx_trigger_count > 0 else ""
	_fx_label.text = (
		"FX overlay: ready (%d frames) — %s=FX, Enter=sequence, Left/Right=step%s"
		% [_fx_textures.size(), key_name, suffix]
	)


static func _resolve_dev_fixture_path(rel_path: String) -> String:
	if rel_path.is_empty():
		return ""
	if rel_path.begins_with("res://") or rel_path.is_absolute_path():
		return rel_path
	var game_dir := ProjectSettings.globalize_path("res://")
	return game_dir.path_join("..").simplify_path().path_join(rel_path)


static func resolve_clip_path(
	asset_id: String, fallback_rel: String = DEFAULT_DEV_FIXTURE
) -> Dictionary:
	if not asset_id.is_empty():
		var manifest_path := Manifest.get_asset_path(asset_id)
		if not manifest_path.is_empty() and FileAccess.file_exists(manifest_path):
			return {"path": manifest_path, "source": "manifest"}
	var dev_path := _resolve_dev_fixture_path(fallback_rel)
	if not dev_path.is_empty() and FileAccess.file_exists(dev_path):
		return {"path": dev_path, "source": "dev_fixture"}
	return {"path": "", "source": "missing"}


func load_clip(asset_id: String = clip_id, fallback_rel: String = dev_fixture_rel) -> bool:
	clip_id = asset_id
	dev_fixture_rel = fallback_rel
	_first_frame = null
	_first_texture = null
	_last_frame = null
	_tail_frames.clear()
	_last_pos = -1.0
	_clip_duration = 0.0
	_loop_count = 0
	_last_seam_diff = {}
	_last_crossfade_report = {}
	if _seam_diff_rect != null:
		_seam_diff_rect.texture = null
	if _crossfade_diff_rect != null:
		_crossfade_diff_rect.texture = null
	if _crossfade_overlay != null:
		_crossfade_overlay.visible = false
	if _crossfade_header != null:
		_crossfade_header.text = (
			"After Crossfade (--crossfade %d): Seam Diff (x8)" % crossfade_frames
			if crossfade_frames > 0
			else "After Crossfade: disabled (pass --crossfade N)"
		)

	var resolved := resolve_clip_path(asset_id, fallback_rel)
	_loaded_path = str(resolved.get("path", ""))
	_source_kind = str(resolved.get("source", "missing"))
	if _loaded_path.is_empty():
		_player.stop()
		_player.stream = null
		_status.text = "Clip not found: %s (not in manifest and dev fixture absent)" % asset_id
		_seam_label.text = "Loop seam diff: unavailable"
		return false

	var stream := VideoStreamTheora.new()
	stream.file = _loaded_path
	_player.stream = stream
	_player.loop = true
	var cf_note := (" crossfade=%d" % crossfade_frames) if crossfade_frames > 0 else ""
	_status.text = (
		"Playing %s [%s]: %s (loop=on%s)"
		% [asset_id, _source_kind, _loaded_path.get_file(), cf_note]
	)
	_seam_label.text = "Loop seam diff: starting playback..."
	_start_playback.call_deferred()
	return true


func _start_playback() -> void:
	if _player == null or _player.stream == null:
		return
	if is_inside_tree():
		# play() in the same frame as add_child leaves is_playing false (Godot 4.7.2).
		await get_tree().process_frame
	if _player != null and _player.stream != null:
		_player.play()


func sample_current_frame() -> Image:
	if _player == null:
		return null
	var tex := _player.get_video_texture()
	if tex == null:
		return null
	return tex.get_image()


static func _as_rgb8(src: Image, target_size: Vector2i) -> Image:
	var copy: Image = src.duplicate()
	if copy.get_size() != target_size:
		copy.resize(target_size.x, target_size.y, Image.INTERPOLATE_BILINEAR)
	if copy.get_format() != Image.FORMAT_RGB8:
		copy.convert(Image.FORMAT_RGB8)
	return copy


static func blend_images(img_a: Image, img_b: Image, weight: float) -> Image:
	if img_a == null or img_b == null or img_a.is_empty() or img_b.is_empty():
		return null
	var a := _as_rgb8(img_a, img_a.get_size())
	var b := _as_rgb8(img_b, a.get_size())
	var w := clampf(weight, 0.0, 1.0)
	var inv := 1.0 - w
	var data_a := a.get_data()
	var data_b := b.get_data()
	var count := data_a.size()
	var out_bytes := PackedByteArray()
	out_bytes.resize(count)
	for i in range(count):
		var mixed := int(roundf(float(data_a[i]) * inv + float(data_b[i]) * w))
		out_bytes[i] = clampi(mixed, 0, 255)
	return Image.create_from_data(
		a.get_width(), a.get_height(), false, Image.FORMAT_RGB8, out_bytes
	)


static func crossfade_sequence(frames: Array[Image], n: int) -> Array[Image]:
	var out: Array[Image] = []
	for frame in frames:
		out.append(frame.duplicate())
	var length := out.size()
	if length < 2 or n <= 0:
		return out
	var effective_n := mini(n, length - 1)
	var opening := out[0]
	for step in range(effective_n):
		var toward := float(step + 1) / float(effective_n)
		var idx := length - effective_n + step
		out[idx] = blend_images(frames[idx], opening, toward)
	return out


static func compute_frame_diff(first_img: Image, last_img: Image) -> Dictionary:
	if first_img == null or last_img == null or first_img.is_empty() or last_img.is_empty():
		return {"valid": false, "mean_abs": 0.0, "max_abs": 0, "width": 0, "height": 0}
	var a := _as_rgb8(first_img, first_img.get_size())
	var b := _as_rgb8(last_img, a.get_size())

	var width := a.get_width()
	var height := a.get_height()
	var data_a := a.get_data()
	var data_b := b.get_data()
	var count := data_a.size()
	if count == 0 or count != data_b.size():
		return {"valid": false, "mean_abs": 0.0, "max_abs": 0, "width": 0, "height": 0}

	var diff_bytes := PackedByteArray()
	diff_bytes.resize(count)
	var total_abs := 0
	var max_abs := 0
	for i in range(count):
		var delta := absi(data_a[i] - data_b[i])
		total_abs += delta
		if delta > max_abs:
			max_abs = delta
		diff_bytes[i] = mini(delta * DIFF_GAIN, 255)

	var diff_img := Image.create_from_data(width, height, false, Image.FORMAT_RGB8, diff_bytes)
	var mean_abs := float(total_abs) / float(count)
	return {
		"valid": true,
		"mean_abs": mean_abs,
		"max_abs": max_abs,
		"width": width,
		"height": height,
		"diff_image": diff_img,
	}


static func evaluate_crossfade_seam(frames: Array[Image], n: int) -> Dictionary:
	if frames.size() < 2:
		return {"valid": false, "crossfade_frames": 0}
	var effective_n := clampi(n, 0, frames.size() - 1)
	var before := compute_frame_diff(frames[0], frames[frames.size() - 1])
	var blended := crossfade_sequence(frames, effective_n)
	var after := compute_frame_diff(blended[0], blended[blended.size() - 1])
	var max_tail_step := after
	if effective_n > 0:
		var start_idx := maxi(0, blended.size() - effective_n - 1)
		var worst_mean := -1.0
		for idx in range(start_idx, blended.size() - 1):
			var step_diff := compute_frame_diff(blended[idx], blended[idx + 1])
			if float(step_diff.get("mean_abs", 0.0)) > worst_mean:
				worst_mean = float(step_diff.get("mean_abs", 0.0))
				max_tail_step = step_diff
	return {
		"valid": bool(before.get("valid", false)) and bool(after.get("valid", false)),
		"crossfade_frames": effective_n,
		"before": before,
		"after": after,
		"max_tail_step": max_tail_step,
		"blended_frames": blended,
	}


func _update_seam_diff(first_img: Image, last_img: Image) -> Dictionary:
	var result := compute_frame_diff(first_img, last_img)
	_last_seam_diff = result
	if not bool(result.get("valid", false)):
		_seam_label.text = "Loop seam diff: invalid frame pair"
		return result
	var mean_abs := float(result.get("mean_abs", 0.0))
	var max_abs := int(result.get("max_abs", 0))
	_seam_label.text = (
		"Loop seam diff (loop #%d): mean_abs=%.2f/255 max_abs=%d/255 (%dx%d)"
		% [
			_loop_count,
			mean_abs,
			max_abs,
			int(result.get("width", 0)),
			int(result.get("height", 0))
		]
	)
	var diff_img: Image = result.get("diff_image", null)
	if _seam_diff_rect != null and diff_img != null:
		_seam_diff_rect.texture = ImageTexture.create_from_image(diff_img)
	return result


func apply_crossfade_preview(frames: Array[Image], n: int = crossfade_frames) -> Dictionary:
	crossfade_frames = maxi(0, n)
	var report := evaluate_crossfade_seam(frames, crossfade_frames)
	_last_crossfade_report = report
	if not bool(report.get("valid", false)):
		_seam_label.text = "Loop seam diff: invalid crossfade sequence"
		return report
	var before: Dictionary = report["before"]
	var after: Dictionary = report["after"]
	var tail_step: Dictionary = report["max_tail_step"]
	_last_seam_diff = before
	var eff_n := int(report.get("crossfade_frames", 0))
	_seam_label.text = (
		"Seam diff before=%.2f (max %d) -> after --crossfade %d: %.2f (max %d, peak step %.2f)"
		% [
			float(before.get("mean_abs", 0.0)),
			int(before.get("max_abs", 0)),
			eff_n,
			float(after.get("mean_abs", 0.0)),
			int(after.get("max_abs", 0)),
			float(tail_step.get("mean_abs", 0.0)),
		]
	)
	if _crossfade_header != null:
		_crossfade_header.text = "After Crossfade (--crossfade %d): Seam Diff (x8)" % eff_n
	var before_img: Image = before.get("diff_image", null)
	if _seam_diff_rect != null and before_img != null:
		_seam_diff_rect.texture = ImageTexture.create_from_image(before_img)
	var after_img: Image = after.get("diff_image", null)
	if _crossfade_diff_rect != null and after_img != null:
		_crossfade_diff_rect.texture = ImageTexture.create_from_image(after_img)
	return report


func get_playback_state() -> Dictionary:
	return {
		"playing": _player != null and _player.is_playing(),
		"paused": _player != null and _player.paused,
		"looping": _player != null and _player.loop,
		"path": _loaded_path,
		"source": _source_kind,
		"loop_count": _loop_count,
		"crossfade_frames": crossfade_frames,
		"status": _status.text if _status != null else "",
		"seam_text": _seam_label.text if _seam_label != null else "",
	}


func get_fx_state() -> Dictionary:
	return {
		"active": _fx_active,
		"frame_count": _fx_textures.size(),
		"index": _fx_index,
		"trigger_count": _fx_trigger_count,
		"label": _fx_label.text if _fx_label != null else "",
	}


func get_sequence_state() -> Dictionary:
	var seam_before := -1.0
	var seam_after := -1.0
	if bool(_last_crossfade_report.get("valid", false)):
		seam_before = float(_last_crossfade_report["before"].get("mean_abs", -1.0))
		seam_after = float(_last_crossfade_report["after"].get("mean_abs", -1.0))
	return {
		"active": _seq_active,
		"phase": _seq_phase,
		"history": _seq_history,
		"completed": _seq_completed,
		"crossfade_frames": crossfade_frames,
		"seam_before": seam_before,
		"seam_after": seam_after,
		"scrubbing": _scrub_active,
		"frame": _scrub_frame,
		"total_frames": _sequence_total_frames(),
		"counter_text": _frame_counter.text if _frame_counter != null else "",
	}
