extends SceneTree

const CARDS_DIR := "res://data/cards/p_a"
const DECK_PATH := "res://data/decks/p_a_full.json"
const ENCOUNTER_PATH := "res://data/encounters/p_a/e1_sparring_partner.json"


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures: Array[String] = []
	root.size = Vector2i(1280, 720)
	GameI18n.install_csv()
	_assert_browser(failures)
	_assert_settings(failures)
	if ClassDB.class_exists("RulesCore"):
		await _assert_result_panel(failures)
	else:
		failures.append("RulesCore class is not registered")
	_finish(failures)


func _assert_browser(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/ui/card_browser.tscn")
	if packed == null:
		failures.append("card browser scene did not load")
		return
	var browser := packed.instantiate()
	root.add_child(browser)
	if not browser.is_node_ready():
		browser._ready()
	if browser.visible_ids().size() != 20:
		failures.append("browser all-filter count %d != 20" % browser.visible_ids().size())
	browser.focus_card("advance")
	if browser.selected_id() != "advance":
		failures.append("inspector did not select advance")
	var target_text := str(browser.inspector_target_text())
	if target_text.find(tr("card.target.single_enemy")) < 0:
		failures.append("inspector missing target mode: '%s'" % target_text)
	if str(browser.inspector_title_text()) != tr("card.advance"):
		failures.append("inspector title '%s'" % browser.inspector_title_text())
	if str(browser.inspector_tier_text()) != tr("ui.card_browser.tier") % "T0":
		failures.append("inspector tier '%s'" % browser.inspector_tier_text())
	browser.set_kind_filter("allure")
	var allure_ids: PackedStringArray = browser.visible_ids()
	if "strike" in allure_ids:
		failures.append("allure filter still shows strike")
	if not ("tempt" in allure_ids):
		failures.append("allure filter missing tempt")
	if allure_ids.is_empty():
		failures.append("allure filter produced no cards")
	browser.set_kind_filter("shared")
	browser.set_cost_filter(0)
	var cost0: PackedStringArray = browser.visible_ids()
	if "energy" not in cost0 and "draw" not in cost0:
		failures.append("cost-0 shared filter missed draw/energy")
	var escalate_text := CardCatalogView.condition_text(CardCatalogView.load_card("escalate"))
	if escalate_text.find(tr("battle.allure")) < 0 or escalate_text.find("7") < 0:
		failures.append("escalate condition '%s'" % escalate_text)
	if escalate_text.find("{") >= 0:
		failures.append("escalate condition dumps a dictionary: '%s'" % escalate_text)
	var parry_text := CardCatalogView.condition_text(CardCatalogView.load_card("parry"))
	if parry_text.find("{") >= 0:
		failures.append("parry condition dumps a dictionary: '%s'" % parry_text)
	var strike_text := CardCatalogView.condition_text(CardCatalogView.load_card("strike"))
	if strike_text != tr("ui.card_browser.condition.none"):
		failures.append("strike condition '%s'" % strike_text)
	browser.free()


func _assert_settings(failures: Array[String]) -> void:
	SessionSettings.restore_defaults()
	var packed: PackedScene = load("res://scenes/ui/settings.tscn")
	if packed == null:
		failures.append("settings scene did not load")
		return
	var settings := packed.instantiate()
	root.add_child(settings)
	if not settings.is_node_ready():
		settings._ready()
	if not settings.has_method("change_master"):
		failures.append("settings screen missing change_master")
		settings.free()
		return
	settings.change_master(0.4)
	if abs(settings.session_master() - 0.4) > 0.001:
		failures.append("master volume did not persist in session: %s" % settings.session_master())
	settings.queue_free()
	var again := packed.instantiate()
	root.add_child(again)
	if not again.is_node_ready():
		again._ready()
	if abs(again.session_master() - 0.4) > 0.001:
		failures.append("master volume did not survive a new settings screen")
	SessionSettings.restore_defaults()
	again.free()


func _assert_result_panel(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/battle/grey_box_fight.tscn")
	if packed == null:
		failures.append("grey-box fight scene did not load")
		return
	var fight := packed.instantiate()
	root.add_child(fight)
	if not fight.is_node_ready():
		fight._ready()
	fight.start_fight(1)
	await process_frame
	await process_frame
	var steps := 0
	while str(fight.snapshot().get("outcome", "")) == "ongoing" and steps < 40:
		steps += 1
		if not _play_first_enabled(fight):
			fight.end_turn()
	if str(fight.snapshot().get("outcome", "")) != "win":
		failures.append(
			"result smoke expected win, got '%s'" % str(fight.snapshot().get("outcome"))
		)
		fight.free()
		return
	if not bool(fight.get_node("Root/Result").visible):
		failures.append("result modal hidden after win")
	if str(fight.get_node("Root/Result/Outcome").text) != tr("battle.outcome.win"):
		failures.append("result outcome '%s'" % fight.get_node("Root/Result/Outcome").text)
	if not fight.get_node("Root/Result/Restart").visible:
		failures.append("result restart hidden")
	fight.free()
	await process_frame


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
		print("screens_smoke: PASS")
		quit(0)
		return
	for failure in failures:
		push_error(failure)
	quit(1)
