extends SceneTree

## Run end pays out Annex Scrip (points) and Exam Seals (wins) from the replay
## log through ProfileStore (#189). A won run pays scrip_win + seals_win; a lost
## run pays scrip_loss_pct of scrip_win and no seals (placeholder constants in
## game/data/hub/payouts.json, rp-payouts@1). All numbers are placeholders.

const ProfileStore := preload("res://scripts/ui/profile_store.gd")

const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const RUN_PATH := "res://data/runs/p_a_run.json"
const HUB_DIR := "res://data/hub"

const SCRIP_WIN := 100
const SCRIP_LOSS := 33
const SEALS_WIN := 1


func _init() -> void:
	_run.call_deferred()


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
	var fresh := ProfileStore.default_profile()
	fresh["points"] = 0
	fresh["wins"] = 0
	if ProfileStore.save_profile(fresh) != OK:
		failures.append("could not save the fresh profile")
		_finish(failures)
		return

	# Bridge face: before any run finishes, the payout must be empty and
	# applying it must fail (pure function of the replay, not of the client).
	var rules: Object = ClassDB.instantiate("RulesCore")
	if not bool(rules.call("load_catalog_dir", CARDS_DIR, DECK_PATH)):
		failures.append("bridge load_catalog_dir failed")
	else:
		var applied: Variant = rules.call("apply_profile", ProfileStore.serialize_profile(fresh), HUB_DIR)
		if typeof(applied) != TYPE_DICTIONARY or not bool(applied.get("ok", false)):
			failures.append("bridge apply_profile failed")
		elif not bool(applied.get("has_payouts", false)):
			failures.append("apply_profile did not attach payouts.json")
		else:
			var loaded: Variant = rules.call("load_run", RUN_PATH, 5)
			if typeof(loaded) != TYPE_DICTIONARY or not bool(loaded.get("ok", true)):
				failures.append("bridge load_run failed")
			else:
				var pending: Variant = rules.call("run_payout")
				if typeof(pending) != TYPE_DICTIONARY or not bool(pending.get("ok", false)):
					failures.append("run_payout failed on a pending run")
				elif bool(pending.get("finished", true)) or int(pending.get("scrip", -1)) != 0:
					failures.append("pending run must pay nothing yet")
				var early: Variant = rules.call("apply_run_payout", ProfileStore.serialize_profile(fresh))
				if typeof(early) == TYPE_DICTIONARY and bool(early.get("ok", false)):
					failures.append("apply_run_payout must fail before the run finishes")
	rules.free()

	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()

	# Run 1: drive all three fights to a win. The finished run pays
	# SCRIP_WIN Annex Scrip + SEALS_WIN Exam Seal through ProfileStore.
	fight.start_fight(11)
	var fights := 0
	while not bool(fight.snapshot().get("run_finished", false)) and fights < 4:
		fights += 1
		_drive_to_win(failures, fight)
		if str(fight.snapshot().get("outcome", "")) != "win":
			failures.append("run 1 fight %d: expected win, got '%s'" % [fights, str(fight.snapshot().get("outcome", ""))])
			break
		if not bool(fight.snapshot().get("run_finished", false)):
			fight.next_fight()
	var snap: Dictionary = fight.snapshot()
	if not bool(snap.get("run_finished", false)):
		failures.append("run 1 did not finish after %d fights" % fights)
	elif not bool(snap.get("run_won", false)):
		failures.append("run 1 should be a win")
	var after_win := ProfileStore.load_profile()
	if int(after_win.get("points", -1)) != SCRIP_WIN:
		failures.append("after win: points %d != %d" % [int(after_win.get("points", -1)), SCRIP_WIN])
	if int(after_win.get("wins", -1)) != SEALS_WIN:
		failures.append("after win: wins %d != %d" % [int(after_win.get("wins", -1)), SEALS_WIN])

	# The payout is applied exactly once: extra input after run end changes
	# nothing on the profile.
	fight.next_fight()
	fight.end_turn()
	var after_extra := ProfileStore.load_profile()
	if int(after_extra.get("points", -1)) != SCRIP_WIN or int(after_extra.get("wins", -1)) != SEALS_WIN:
		failures.append("payout applied more than once after run end")

	# Run 2: force a loss on the first fight. A lost run pays SCRIP_LOSS
	# Annex Scrip and no seals.
	fight.start_fight(12)
	var weakened: Dictionary = fight.snapshot()
	weakened["player_hp"] = 1
	fight.replace_snapshot(weakened)
	fight.end_turn()
	var snap2: Dictionary = fight.snapshot()
	if not bool(snap2.get("run_finished", false)):
		failures.append("run 2 did not finish after the forced loss")
	elif bool(snap2.get("run_won", true)):
		failures.append("run 2 should be a loss")
	var after_loss := ProfileStore.load_profile()
	if int(after_loss.get("points", -1)) != SCRIP_WIN + SCRIP_LOSS:
		failures.append("after loss: points %d != %d" % [int(after_loss.get("points", -1)), SCRIP_WIN + SCRIP_LOSS])
	if int(after_loss.get("wins", -1)) != SEALS_WIN:
		failures.append("after loss: wins %d != %d (seals are win-only)" % [int(after_loss.get("wins", -1)), SEALS_WIN])

	fight.free()
	await process_frame
	DirAccess.remove_absolute(profile_path)
	_finish(failures)


func _drive_to_win(failures: Array[String], fight: Node) -> void:
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 60:
		steps += 1
		if not _play_first_enabled(fight):
			fight.end_turn()


func _play_first_enabled(fight: Node) -> bool:
	var host: Node = fight.get_node("Root/Hand")
	for i in host.get_child_count():
		var button: Button = host.get_child(i)
		if not button.disabled:
			fight.play_card(i)
			return true
	return false


func _finish(failures: Array[String]) -> void:
	if failures.is_empty():
		print("payout_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
