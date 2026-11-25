class_name SessionSettings
extends RefCounted

## In-session settings stored in `user://settings.cfg`.
## The 18+ confirmation is `[first_run]`, not `[telemetry]`.

const BUS_MASTER := "Master"
const BUS_BGM := "BGM"
const BUS_SFX := "SFX"
const SETTINGS_PATH := "user://settings.cfg"

const DEFAULT_MASTER := 0.8
const DEFAULT_BGM := 0.7
const DEFAULT_SFX := 0.9
const DEFAULT_SIZE := Vector2i(1280, 720)
const DEFAULT_WINDOW_MODE := DisplayServer.WINDOW_MODE_WINDOWED
const DEFAULT_SCALE := 1.0
const DEFAULT_LOCALE := "en"
const DEFAULT_TELEMETRY := false
const DEFAULT_AGE_CONFIRMED := false
const DEFAULT_REDUCED_MOTION := false
const DEFAULT_CONFIRM_END_TURN := true
## #194: Command Table ascension dial; -1 = highest level unlocked by profile wins.
const DEFAULT_ASCENSION_WINS := -1
const AGE_SECTION := "first_run"
const AGE_KEY := "age_confirmed"
const PROTO_PA := "p_a"
const PROTO_PB := "p_b"

static var master: float = DEFAULT_MASTER
static var bgm: float = DEFAULT_BGM
static var sfx: float = DEFAULT_SFX
static var window_size: Vector2i = DEFAULT_SIZE
static var window_mode: int = DEFAULT_WINDOW_MODE
static var ui_scale: float = DEFAULT_SCALE
static var locale: String = DEFAULT_LOCALE
static var prototype_id: String = PROTO_PA
static var telemetry_enabled: bool = DEFAULT_TELEMETRY
static var age_confirmed: bool = DEFAULT_AGE_CONFIRMED
static var reduced_motion: bool = DEFAULT_REDUCED_MOTION
static var confirm_end_turn: bool = DEFAULT_CONFIRM_END_TURN
static var ascension_wins: int = DEFAULT_ASCENSION_WINS
static var _stance_passives: Dictionary = {}
static var _telemetry_loaded := false
static var _age_loaded := false
static var _reduced_motion_loaded := false
static var _confirm_end_turn_loaded := false
static var _ascension_wins_loaded := false


static func _static_init() -> void:
	load_persisted()


static func set_prototype(id: String) -> void:
	if id == PROTO_PB:
		prototype_id = PROTO_PB
	else:
		prototype_id = PROTO_PA
	_stance_passives = {}


static func is_stance() -> bool:
	return prototype_id == PROTO_PB


static func cards_dir() -> String:
	if is_stance():
		return "res://data/cards/p_b"
	return "res://data/cards/p_a"


static func shared_cards_dir() -> String:
	return "res://data/cards/p_a"


static func deck_path() -> String:
	if is_stance():
		return "res://data/decks/p_b_full.json"
	return "res://data/decks/p_a_full.json"


static func start_deck_path() -> String:
	if is_stance():
		return "res://data/decks/p_b_start.json"
	return "res://data/decks/p_a_start.json"


static func run_path() -> String:
	if is_stance():
		return "res://data/runs/p_b_run.json"
	return "res://data/runs/p_a_run.json"


static func stance_passives() -> Dictionary:
	if not _stance_passives.is_empty():
		return _stance_passives
	var file := FileAccess.open(deck_path(), FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	var table: Variant = (parsed as Dictionary).get("stance_passives", {})
	if typeof(table) != TYPE_DICTIONARY:
		return {}
	_stance_passives = table
	return _stance_passives


static func is_telemetry_enabled() -> bool:
	if not _telemetry_loaded:
		load_persisted()
	return telemetry_enabled


static func set_telemetry_enabled(enabled: bool) -> void:
	telemetry_enabled = enabled
	_telemetry_loaded = true
	_save_telemetry()


static func is_age_confirmed() -> bool:
	if not _age_loaded:
		load_persisted()
	return age_confirmed


static func set_age_confirmed(confirmed: bool) -> void:
	age_confirmed = confirmed
	_age_loaded = true
	_save_age_confirmed()


static func is_reduced_motion() -> bool:
	if not _reduced_motion_loaded:
		load_persisted()
	return reduced_motion


static func set_reduced_motion(enabled: bool) -> void:
	reduced_motion = enabled
	_reduced_motion_loaded = true
	_save_reduced_motion()


static func is_confirm_end_turn() -> bool:
	if not _confirm_end_turn_loaded:
		load_persisted()
	return confirm_end_turn


static func get_ascension_wins() -> int:
	if not _ascension_wins_loaded:
		load_persisted()
	return ascension_wins


static func set_ascension_wins(wins: int) -> void:
	ascension_wins = wins
	_ascension_wins_loaded = true
	_save_ascension_wins()


static func set_confirm_end_turn(enabled: bool) -> void:
	confirm_end_turn = enabled
	_confirm_end_turn_loaded = true
	_save_confirm_end_turn()


static func load_persisted() -> void:
	_telemetry_loaded = true
	telemetry_enabled = DEFAULT_TELEMETRY
	_age_loaded = true
	age_confirmed = DEFAULT_AGE_CONFIRMED
	_reduced_motion_loaded = true
	reduced_motion = DEFAULT_REDUCED_MOTION
	_confirm_end_turn_loaded = true
	confirm_end_turn = DEFAULT_CONFIRM_END_TURN
	_ascension_wins_loaded = true
	ascension_wins = DEFAULT_ASCENSION_WINS
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) != OK:
		return
	var value: Variant = cfg.get_value("telemetry", "enabled", DEFAULT_TELEMETRY)
	if typeof(value) == TYPE_BOOL:
		telemetry_enabled = value
	var age_value: Variant = cfg.get_value(AGE_SECTION, AGE_KEY, DEFAULT_AGE_CONFIRMED)
	if typeof(age_value) == TYPE_BOOL:
		age_confirmed = age_value
	var motion_value: Variant = cfg.get_value(
		"accessibility", "reduced_motion", DEFAULT_REDUCED_MOTION
	)
	if typeof(motion_value) == TYPE_BOOL:
		reduced_motion = motion_value
	var confirm_value: Variant = cfg.get_value(
		"gameplay", "confirm_end_turn", DEFAULT_CONFIRM_END_TURN
	)
	if typeof(confirm_value) == TYPE_BOOL:
		confirm_end_turn = confirm_value
	var ascension_value: Variant = cfg.get_value(
		"gameplay", "ascension_wins", DEFAULT_ASCENSION_WINS
	)
	if typeof(ascension_value) == TYPE_INT:
		ascension_wins = int(ascension_value)


static func restore_defaults() -> void:
	master = DEFAULT_MASTER
	bgm = DEFAULT_BGM
	sfx = DEFAULT_SFX
	window_size = DEFAULT_SIZE
	window_mode = DEFAULT_WINDOW_MODE
	ui_scale = DEFAULT_SCALE
	locale = DEFAULT_LOCALE
	set_prototype(PROTO_PA)
	set_telemetry_enabled(DEFAULT_TELEMETRY)
	set_reduced_motion(DEFAULT_REDUCED_MOTION)
	set_confirm_end_turn(DEFAULT_CONFIRM_END_TURN)
	set_ascension_wins(DEFAULT_ASCENSION_WINS)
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


static func _save_telemetry() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("telemetry", "enabled", telemetry_enabled)
	cfg.save(SETTINGS_PATH)


static func _save_age_confirmed() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value(AGE_SECTION, AGE_KEY, age_confirmed)
	cfg.save(SETTINGS_PATH)


static func _save_reduced_motion() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("accessibility", "reduced_motion", reduced_motion)
	cfg.save(SETTINGS_PATH)


static func _save_confirm_end_turn() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("gameplay", "confirm_end_turn", confirm_end_turn)
	cfg.save(SETTINGS_PATH)


static func _save_ascension_wins() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("gameplay", "ascension_wins", ascension_wins)
	cfg.save(SETTINGS_PATH)
