extends SceneTree

## Catalog JSON visible only inside a mounted .pck must load through load_catalog_dir.

const PACK_PREFIX := "res://rp12c_pack"
const PCK_PATH := "/tmp/rp12c_catalog.pck"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	if not _build_and_mount_pack(failures):
		_finish(failures)
		return
	var packed_card := "%s/cards/p_a/strike.json" % PACK_PREFIX
	if not FileAccess.file_exists(packed_card):
		failures.append("packed strike.json is not visible to FileAccess")
		_finish(failures)
		return
	var rules: Object = ClassDB.instantiate("RulesCore")
	var pa_ok: bool = bool(
		rules.call(
			"load_catalog_dir", "%s/cards/p_a" % PACK_PREFIX, "%s/decks/p_a_full.json" % PACK_PREFIX
		)
	)
	if not pa_ok:
		failures.append("packed P-A load_catalog_dir failed")
	var pa_state: Dictionary = rules.call(
		"load_encounter", "res://data/encounters/p_a/e1_sparring_partner.json", 1
	)
	if (
		pa_ok
		and int(pa_state.get("draw_pile", []).size()) + int(pa_state.get("hand", []).size()) == 0
	):
		failures.append("packed P-A catalog produced an empty deck")
	var pb_ok: bool = bool(
		rules.call(
			"load_catalog_dir", "%s/cards/p_b" % PACK_PREFIX, "%s/decks/p_b_full.json" % PACK_PREFIX
		)
	)
	if not pb_ok:
		failures.append("packed P-B load_catalog_dir failed (sibling p_a in the pack)")
	rules.free()
	_finish(failures)


func _build_and_mount_pack(failures: Array[String]) -> bool:
	var packer := PCKPacker.new()
	var start_err: Error = packer.pck_start(PCK_PATH)
	if start_err != OK:
		failures.append("pck_start failed: %s" % start_err)
		return false
	_add_json_dir(packer, "%s/cards/p_a" % PACK_PREFIX, "res://data/cards/p_a")
	_add_json_dir(packer, "%s/cards/p_b" % PACK_PREFIX, "res://data/cards/p_b")
	packer.add_file("%s/decks/p_a_full.json" % PACK_PREFIX, "res://data/decks/p_a_full.json")
	packer.add_file("%s/decks/p_b_full.json" % PACK_PREFIX, "res://data/decks/p_b_full.json")
	var flush_err: Error = packer.flush()
	if flush_err != OK:
		failures.append("pck flush failed: %s" % flush_err)
		return false
	if not ProjectSettings.load_resource_pack(PCK_PATH, false):
		failures.append("load_resource_pack failed for %s" % PCK_PATH)
		return false
	return true


func _add_json_dir(packer: PCKPacker, dest_dir: String, src_dir: String) -> void:
	var dir := DirAccess.open(src_dir)
	if dir == null:
		return
	var names: PackedStringArray = dir.get_files()
	names.sort()
	for file_name in names:
		if file_name.ends_with(".json"):
			packer.add_file("%s/%s" % [dest_dir, file_name], "%s/%s" % [src_dir, file_name])


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("packed_catalog_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
