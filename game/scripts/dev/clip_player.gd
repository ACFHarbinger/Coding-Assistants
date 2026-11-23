extends Control

## Dev clip playback scene for Roadmap P2-7 (T158).
## Loads an .ogv clip by manifest ID (falling back to a local dev fixture path),
## loops playback, and computes/displays the first-vs-last frame diff for the loop seam.

const Manifest := preload("res://scripts/ui/asset_manifest.gd")

const DEFAULT_CLIP_ID := "clip.measured-cut.idle-alert"
const DEFAULT_DEV_FIXTURE := (
	"temp/renders/clips/measured-cut/" + "measured-cut_blade-ready_idle-alert_seed7_fast.ogv"
)
const DIFF_GAIN := 8

@export var clip_id: String = DEFAULT_CLIP_ID
@export var dev_fixture_rel: String = DEFAULT_DEV_FIXTURE
@export var auto_play: bool = true

var _loaded_path: String = ""
var _source_kind: String = "missing"
var _first_frame: Image = null
var _last_frame: Image = null
var _last_pos: float = -1.0
var _loop_count: int = 0
var _last_seam_diff: Dictionary = {}

@onready var _player: VideoStreamPlayer = $Margin/Layout/MediaRow/Player
@onready var _status: Label = $Margin/Layout/Status
@onready var _seam_label: Label = $Margin/Layout/SeamLabel
@onready var _seam_diff_rect: TextureRect = $Margin/Layout/MediaRow/SeamPanel/SeamDiff


func _ready() -> void:
	if auto_play:
		load_clip(clip_id, dev_fixture_rel)


func _process(_delta: float) -> void:
	if _player == null or not _player.is_playing():
		return
	var img := sample_current_frame()
	if img == null or img.is_empty():
		return
	var pos := _player.stream_position
	if _first_frame == null:
		_first_frame = img.duplicate()
		_last_frame = img.duplicate()
		_last_pos = pos
		_seam_label.text = (
			"Loop seam diff: captured first frame (%dx%d), waiting for loop wrap..."
			% [img.get_width(), img.get_height()]
		)
		return
	if _last_pos >= 0.0 and pos + 0.05 < _last_pos and _last_frame != null:
		_loop_count += 1
		update_seam_diff(_first_frame, _last_frame)
	_last_frame = img.duplicate()
	_last_pos = pos


static func resolve_dev_fixture_path(rel_path: String) -> String:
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
	var dev_path := resolve_dev_fixture_path(fallback_rel)
	if not dev_path.is_empty() and FileAccess.file_exists(dev_path):
		return {"path": dev_path, "source": "dev_fixture"}
	return {"path": "", "source": "missing"}


func load_clip(asset_id: String = clip_id, fallback_rel: String = dev_fixture_rel) -> bool:
	clip_id = asset_id
	dev_fixture_rel = fallback_rel
	_first_frame = null
	_last_frame = null
	_last_pos = -1.0
	_loop_count = 0
	_last_seam_diff = {}
	if _seam_diff_rect != null:
		_seam_diff_rect.texture = null

	var resolved := resolve_clip_path(asset_id, fallback_rel)
	_loaded_path = str(resolved.get("path", ""))
	_source_kind = str(resolved.get("source", "missing"))
	if _loaded_path.is_empty():
		_player.stop()
		_player.stream = null
		_status.text = ("Clip not found: %s (not in manifest and dev fixture absent)" % asset_id)
		_seam_label.text = "Loop seam diff: unavailable"
		return false

	var stream := VideoStreamTheora.new()
	stream.file = _loaded_path
	_player.stream = stream
	_player.loop = true
	_status.text = (
		"Playing %s [%s]: %s (loop=on)" % [asset_id, _source_kind, _loaded_path.get_file()]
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


static func compute_frame_diff(first_img: Image, last_img: Image) -> Dictionary:
	if first_img == null or last_img == null or first_img.is_empty() or last_img.is_empty():
		return {"valid": false, "mean_abs": 0.0, "max_abs": 0, "width": 0, "height": 0}
	var a: Image = first_img.duplicate()
	var b: Image = last_img.duplicate()
	if a.get_size() != b.get_size():
		b.resize(a.get_width(), a.get_height(), Image.INTERPOLATE_BILINEAR)
	if a.get_format() != Image.FORMAT_RGB8:
		a.convert(Image.FORMAT_RGB8)
	if b.get_format() != Image.FORMAT_RGB8:
		b.convert(Image.FORMAT_RGB8)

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


func update_seam_diff(first_img: Image, last_img: Image) -> Dictionary:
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


func is_playing() -> bool:
	return _player != null and _player.is_playing()


func is_looping() -> bool:
	return _player != null and _player.loop


func get_loaded_path() -> String:
	return _loaded_path


func get_source_kind() -> String:
	return _source_kind


func get_loop_count() -> int:
	return _loop_count


func get_last_seam_diff() -> Dictionary:
	return _last_seam_diff


func get_status_text() -> String:
	return _status.text if _status != null else ""


func get_seam_text() -> String:
	return _seam_label.text if _seam_label != null else ""
