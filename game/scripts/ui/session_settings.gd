class_name SessionSettings
extends RefCounted

## In-session settings. Nothing is written to disk yet (RP-8B).

const BUS_MASTER := "Master"
const BUS_BGM := "BGM"
const BUS_SFX := "SFX"

const DEFAULT_MASTER := 0.8
const DEFAULT_BGM := 0.7
const DEFAULT_SFX := 0.9
const DEFAULT_SIZE := Vector2i(1280, 720)
const DEFAULT_WINDOW_MODE := DisplayServer.WINDOW_MODE_WINDOWED
const DEFAULT_SCALE := 1.0
const DEFAULT_LOCALE := "en"

static var master: float = DEFAULT_MASTER
static var bgm: float = DEFAULT_BGM
static var sfx: float = DEFAULT_SFX
static var window_size: Vector2i = DEFAULT_SIZE
static var window_mode: int = DEFAULT_WINDOW_MODE
static var ui_scale: float = DEFAULT_SCALE
static var locale: String = DEFAULT_LOCALE


static func restore_defaults() -> void:
	master = DEFAULT_MASTER
	bgm = DEFAULT_BGM
	sfx = DEFAULT_SFX
	window_size = DEFAULT_SIZE
	window_mode = DEFAULT_WINDOW_MODE
	ui_scale = DEFAULT_SCALE
	locale = DEFAULT_LOCALE
	apply()


static func apply() -> void:
	_ensure_bus(BUS_BGM)
	_ensure_bus(BUS_SFX)
	_set_bus_linear(BUS_MASTER, master)
	_set_bus_linear(BUS_BGM, bgm)
	_set_bus_linear(BUS_SFX, sfx)
	TranslationServer.set_locale(locale)
	if DisplayServer.get_name() == "headless":
		return
	DisplayServer.window_set_size(window_size)
	DisplayServer.window_set_mode(window_mode as DisplayServer.WindowMode)
	var tree := Engine.get_main_loop()
	if tree is SceneTree:
		(tree as SceneTree).root.content_scale_factor = ui_scale


static func _ensure_bus(bus_name: String) -> void:
	if AudioServer.get_bus_index(bus_name) >= 0:
		return
	AudioServer.add_bus()
	AudioServer.set_bus_name(AudioServer.bus_count - 1, bus_name)


static func _set_bus_linear(bus_name: String, linear: float) -> void:
	var index := AudioServer.get_bus_index(bus_name)
	if index < 0:
		return
	var clamped := clampf(linear, 0.0, 1.0)
	if clamped <= 0.0001:
		AudioServer.set_bus_volume_db(index, -80.0)
		return
	AudioServer.set_bus_volume_db(index, linear_to_db(clamped))
