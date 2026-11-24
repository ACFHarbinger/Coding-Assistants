class_name TelemetryLog
extends RefCounted

## Local JSONL telemetry (schema 1). Rows copy bridge snapshots and step results.
## This script does not apply combat rules, derive fight seeds, or score outcomes.

const SCHEMA_VERSION := 1
const ENABLED := true
const EVENT_CARD_PLAYED := 5
const EVENT_METER_CHANGED := 10
const EVENT_THRESHOLD := 11
const EVENT_STANCE_FLIPPED := 13

static var smoke_on := false
static var _logging := false
static var _seq := 1
static var _run_id := ""
static var _deck_id := ""
static var _run_closed := false
static var _run_file_id := ""
static var _path := ""
static var _file: FileAccess


static func global_path() -> String:
	return _path


static func folder_path() -> String:
	var dir := ProjectSettings.globalize_path("user://telemetry")
	DirAccess.make_dir_recursive_absolute(dir)
	return dir


static func display_path() -> String:
	var dir_path := ProjectSettings.globalize_path("user://telemetry")
	var latest := _newest_file(dir_path, "jsonl")
	if latest.is_empty():
		return folder_path()
	return latest


static func begin_run(
	run_seed: int, deck_path: String, rules_build: String, run_path: String, snapshot: Dictionary
) -> void:
	_close_file()
	_logging = false
	_path = ""
	if not _active():
		return
	_read_run_file(run_path)
	_deck_id = deck_path.get_file().get_basename()
	_seq = 1
	_run_closed = false
	_run_id = (
		"%s-%d-%s" % [_run_label(), run_seed, Crypto.new().generate_random_bytes(16).hex_encode()]
	)
	var dir := ProjectSettings.globalize_path("user://telemetry")
	DirAccess.make_dir_recursive_absolute(dir)
	_path = dir.path_join("%s.jsonl" % _run_id)
	_file = FileAccess.open(_path, FileAccess.WRITE)
	if _file == null:
		_path = ""
		return
	_logging = true
	_emit(
		"run_start",
		snapshot,
		{
			"run_seed": run_seed,
			"deck_id": _deck_id,
			"rules_build": rules_build,
			"started_at": _started_at(),
			# #184: rp-replay-header@1 JSON from the run-start snapshot (empty
			# when the extension did not attach a profile).
			"replay_header": str(snapshot.get("replay_header", "")),
		}
	)
	_emit_fight_start(snapshot)


static func begin_fight(snapshot: Dictionary) -> void:
	if not _logging:
		return
	_emit_fight_start(snapshot)


static func observe(before: Dictionary, after: Dictionary, action: Dictionary) -> void:
	if not _logging:
		return
	var band := int(before.get("allure_band", 0))
	var events: Array = after.get("events", [])
	var logged_card := false
	for i in events.size():
		if typeof(events[i]) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = events[i]
		var kind := int(row.get("kind", 0))
		if kind == EVENT_CARD_PLAYED and not logged_card:
			_emit_card(before, after, action, row)
			logged_card = true
		elif kind == EVENT_METER_CHANGED:
			var next_band := _band_after(events, i, band)
			_emit(
				"meter_changed",
				after,
				{
					"allure_before": int(row.get("a", 0)),
					"allure_after": int(row.get("b", 0)),
					"band": next_band,
				}
			)
			band = next_band
		elif kind == EVENT_STANCE_FLIPPED:
			_emit(
				"stance_changed",
				after,
				{
					"stance_from": int(row.get("a", 0)),
					"stance_to": int(row.get("b", 0)),
				}
			)
	var outcome := str(after.get("outcome", ""))
	var was_over := (
		str(before.get("outcome", "")) == "win" or str(before.get("outcome", "")) == "loss"
	)
	if not was_over and (outcome == "win" or outcome == "loss"):
		_emit(
			"fight_end",
			after,
			{
				"outcome": outcome,
				"turns": int(after.get("turn", 0)),
				"player_hp": int(after.get("player_hp", 0)),
			}
		)
		if bool(after.get("run_finished", false)) and not _run_closed:
			var won := bool(after.get("run_won", false))
			var completed := _fights_completed(after, won)
			_emit(
				"run_end",
				after,
				{
					"won": won,
					"fights_completed": completed,
				}
			)
			_run_closed = true


static func _active() -> bool:
	if not ENABLED:
		return false
	# smoke_on is the headless override used by telemetry_smoke.gd.
	if smoke_on:
		return true
	return SessionSettings.is_telemetry_enabled()


static func _run_label() -> String:
	if _run_file_id.is_empty():
		return "run"
	return _run_file_id


static func _fights_completed(snapshot: Dictionary, won: bool) -> int:
	if won:
		return int(snapshot.get("fight_count", 0))
	return int(snapshot.get("fight_index", 0))


static func _read_run_file(run_path: String) -> void:
	_run_file_id = ""
	var file := FileAccess.open(run_path, FileAccess.READ)
	if file == null:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var root: Dictionary = parsed
	_run_file_id = str(root.get("id", ""))


static func _emit_fight_start(snapshot: Dictionary) -> void:
	_emit(
		"fight_start",
		snapshot,
		{
			"encounter_id": str(snapshot.get("encounter_id", "")),
			"fight_seed": str(snapshot.get("fight_seed", "")),
		}
	)


static func _emit_card(
	before: Dictionary, after: Dictionary, action: Dictionary, event_row: Dictionary
) -> void:
	var hand_index := int(action.get("hand_index", -1))
	var hand: Array = before.get("hand", [])
	if hand_index < 0 or hand_index >= hand.size():
		return
	if typeof(hand[hand_index]) != TYPE_DICTIONARY:
		return
	var card: Dictionary = hand[hand_index]
	_emit(
		"card_played",
		after,
		{
			"card_id": str(card.get("id", "")),
			"target_index": int(event_row.get("b", 0)),
			"energy_before": int(before.get("energy", 0)),
			"energy_after": int(after.get("energy", 0)),
		}
	)


static func _band_after(events: Array, meter_index: int, band: int) -> int:
	var next := band
	for j in range(meter_index + 1, events.size()):
		if typeof(events[j]) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = events[j]
		var kind := int(row.get("kind", 0))
		if kind == EVENT_METER_CHANGED:
			break
		if kind == EVENT_THRESHOLD:
			next = int(row.get("b", next))
	return next


static func _emit(event_name: String, snapshot: Dictionary, fields: Dictionary) -> void:
	if not _active():
		_logging = false
		_close_file()
		return
	if _file == null:
		return
	var row := {
		"schema_version": SCHEMA_VERSION,
		"event": event_name,
		"run_id": _run_id,
		"seq": _seq,
		"fight_index": int(snapshot.get("fight_index", 0)),
		"turn": int(snapshot.get("turn", 0)),
	}
	for key in fields:
		row[key] = fields[key]
	_seq += 1
	_file.store_line(JSON.stringify(row))
	_file.flush()


static func _started_at() -> String:
	var stamp := Time.get_datetime_string_from_system(true)
	if not stamp.ends_with("Z"):
		stamp += "Z"
	return stamp


static func _close_file() -> void:
	if _file != null:
		_file.flush()
		_file.close()
		_file = null


static func _newest_file(folder: String, extension: String) -> String:
	var dir := DirAccess.open(folder)
	if dir == null:
		return ""
	var latest := ""
	var latest_time := -1
	for name in dir.get_files():
		if name.get_extension() != extension:
			continue
		var full := folder.path_join(name)
		var modified := int(FileAccess.get_modified_time(full))
		if modified < latest_time:
			continue
		latest = full
		latest_time = modified
	return latest
