extends SceneTree

## Run start applies the saved profile through rogue_play_core (#184):
## fresh vs maxed profile produce different starting stats and snapshot hashes,
## and the same seed replays byte-identically. All numbers are placeholders.

const ProfileStore := preload("res://scripts/ui/profile_store.gd")


func _init() -> void:
	_run.call_deferred()


func _maxed_profile() -> Dictionary:
	var profile := ProfileStore.default_profile()
	profile["meta_unlocks"] = [
		"room:command:l3", "room:parlour:l3", "room:fixer:l3", "room:infirmary:l3",
		"room:archive:l3", "room:apothecary:l3", "room:sparring:l3", "room:workshop:l3",
		"comfort:t3",
	]
	profile["points"] = 99999
	profile["wins"] = 40
	return profile


func _start_fight(fight: Node, seed: int) -> Dictionary:
	fight.start_fight(seed)
	await process_frame
	await process_frame
	return fight.snapshot()


func _header(snapshot: Dictionary) -> Dictionary:
	var header_json: String = snapshot.get("replay_header", "")
	if header_json == "":
		return {}
	var json := JSON.new()
	if json.parse(header_json) != OK:
		return {}
	return json.data


func _run() -> void:
	var failures: Array[String] = []
	if not ClassDB.class_exists("RulesCore"):
		failures.append("RulesCore class is not registered")
		_finish(failures)
		return
	var packed: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed == null:
		failures.append("grey-box fight scene did not load")
		_finish(failures)
		return

	var profile_path := ProjectSettings.globalize_path(ProfileStore.DEFAULT_PATH)
	DirAccess.remove_absolute(profile_path)

	# Fresh (empty default) profile: baseline starting stats.
	if ProfileStore.save_profile(ProfileStore.default_profile()) != OK:
		failures.append("could not save the fresh profile")
		_finish(failures)
		return
	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	var fresh := await _start_fight(fight, 7)
	var fresh_header := _header(fresh)
	if fresh_header.is_empty():
		failures.append("fresh run has no replay_header")
	elif str(fresh_header.get("schema", "")) != "rp-replay-header@1":
		failures.append("replay_header schema is not rp-replay-header@1")
	elif str(fresh_header.get("snapshot_hash", "")).length() != 16:
		failures.append("replay_header snapshot_hash is not 16 hex chars")
	var fresh_hp := int(fresh.get("player_hp", -1))
	var fresh_enemy_hp := -1
	var fresh_enemies: Array = fresh.get("enemies", [])
	if fresh_enemies.size() > 0:
		fresh_enemy_hp = int((fresh_enemies[0] as Dictionary).get("hp", -1))
	if fresh_hp <= 0 or fresh_enemy_hp <= 0:
		failures.append("fresh run has no starting HP to compare")

	# Maxed profile: capped power raises player HP, ascension scales enemy HP,
	# and the snapshot hash changes.
	if ProfileStore.save_profile(_maxed_profile()) != OK:
		failures.append("could not save the maxed profile")
		_finish(failures)
		return
	var maxed := await _start_fight(fight, 7)
	var maxed_header := _header(maxed)
	if maxed_header.is_empty():
		failures.append("maxed run has no replay_header")
	var maxed_hp := int(maxed.get("player_hp", -1))
	var maxed_enemy_hp := -1
	var maxed_enemies: Array = maxed.get("enemies", [])
	if maxed_enemies.size() > 0:
		maxed_enemy_hp = int((maxed_enemies[0] as Dictionary).get("hp", -1))
	# Placeholder fixture numbers: ceiling 25%, ascension.40 enemy_stat_pct 160.
	if maxed_hp != fresh_hp + fresh_hp * 25 / 100:
		failures.append("maxed player_hp %d != fresh %d + 25%%" % [maxed_hp, fresh_hp])
	if maxed_enemy_hp != fresh_enemy_hp * 160 / 100:
		failures.append("maxed enemy hp %d != fresh %d * 160%%" % [maxed_enemy_hp, fresh_enemy_hp])
	if str(maxed_header.get("snapshot_hash", "")) == str(fresh_header.get("snapshot_hash", "")):
		failures.append("snapshot_hash did not change between fresh and maxed")
	var maxed_profile: Dictionary = maxed_header.get("profile", {})
	if str(maxed_profile.get("schema", "")) != "rp-profile@1" or int(maxed_profile.get("wins", -1)) != 40:
		failures.append("header profile is not the maxed rp-profile@1 snapshot")

	# Same seed + same profile: byte-identical replay.
	var again := await _start_fight(fight, 7)
	if JSON.stringify(again) != JSON.stringify(maxed):
		failures.append("same seed did not replay byte-identically with the same profile")

	# Back to the default profile for other smokes.
	DirAccess.remove_absolute(profile_path)
	fight.queue_free()
	_finish(failures)


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("profile_run_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
