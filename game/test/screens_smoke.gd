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
	_assert_hand_fan(failures)
	_assert_browser(failures)
	_assert_main_menu(failures)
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
	_assert_filter_chip(
		failures,
		browser,
		"All",
		_filter_caption("ui.card_browser.filter.all", 20, true),
	)
	_assert_filter_chip(
		failures,
		browser,
		"Shared",
		_filter_caption("ui.card_browser.filter.shared", 12, false),
	)
	_assert_filter_chip(
		failures,
		browser,
		"Allure",
		_filter_caption("ui.card_browser.filter.allure", 8, false),
	)
	_assert_filter_chip(
		failures,
		browser,
		"CostAll",
		_cost_caption("ui.card_browser.filter.cost_all", true),
	)
	browser.focus_card("advance")
	if browser.selected_id() != "advance":
		failures.append("inspector did not select advance")
	var target_text := str(browser.inspector_target_text())
	if target_text.find(tr("card.target.single_enemy")) < 0:
		failures.append("inspector missing target mode: '%s'" % target_text)
	if str(browser.inspector_title_text()) != tr("card.advance"):
		failures.append("inspector title '%s'" % browser.inspector_title_text())
	var advance_art := AssetManifest.load_texture("card." + "advance" + ".art")
	var preview_art := browser.get_node("Root/Body/Inspector/Preview/Layout/Art") as TextureRect
	if preview_art == null or preview_art.texture != advance_art:
		failures.append("inspector preview art is not card.advance.art")
	var preview_fallback := browser.get_node("Root/Body/Inspector/Preview/Layout/Art/Fallback")
	if preview_fallback.visible:
		failures.append("inspector preview fallback visible")
	var grid: Node = browser.get_node("Root/Body/Scroll/Grid")
	if grid.get_child_count() < 1:
		failures.append("card grid is empty")
	else:
		var grid_art := grid.get_child(0).get_node("Layout/Art") as TextureRect
		if grid_art == null or grid_art.texture == null:
			failures.append("first grid card art is null")
	if str(browser.inspector_cost_text()) != tr("ui.card_browser.cost") % 2:
		failures.append("inspector cost '%s'" % browser.inspector_cost_text())
	if str(browser.inspector_cost_text()).find(tr("battle.energy")) < 0:
		failures.append("inspector cost omits energy")
	var advance_lines := CardCatalogView.effect_lines(CardCatalogView.load_card("advance"))
	if advance_lines.size() < 2:
		failures.append("advance effect lines %d" % advance_lines.size())
	else:
		var primary: String = tr("ui.card_browser.effect.primary") % advance_lines[0]
		var secondary: String = tr("ui.card_browser.effect.secondary") % advance_lines[1]
		var expected := primary + "\n" + secondary
		if str(browser.inspector_effects_text()) != expected:
			failures.append("inspector effects '%s'" % browser.inspector_effects_text())
	var tier_phrase: String = tr("ui.card_browser.tier") % tr("ui.card_browser.tier.t1")
	if str(browser.inspector_tier_text()) != tier_phrase:
		failures.append("inspector tier '%s'" % browser.inspector_tier_text())
	browser.set_kind_filter("allure")
	var allure_ids: PackedStringArray = browser.visible_ids()
	if "strike" in allure_ids or "advance" in allure_ids:
		failures.append("allure filter still shows a shared primitive")
	if not ("tempt" in allure_ids):
		failures.append("allure filter missing tempt")
	if allure_ids.size() != 8:
		failures.append("allure filter count %d != 8" % allure_ids.size())
	_assert_filter_chip(
		failures,
		browser,
		"Allure",
		_filter_caption("ui.card_browser.filter.allure", 8, true),
	)
	_assert_filter_chip(
		failures,
		browser,
		"All",
		_filter_caption("ui.card_browser.filter.all", 20, false),
	)
	browser.set_kind_filter("shared")
	if browser.visible_ids().size() != 12:
		failures.append("shared filter count %d != 12" % browser.visible_ids().size())
	if not ("advance" in browser.visible_ids()):
		failures.append("shared filter missing advance")
	browser.set_cost_filter(0)
	var cost0: PackedStringArray = browser.visible_ids()
	if "energy" not in cost0 and "draw" not in cost0:
		failures.append("cost-0 shared filter missed draw/energy")
	_assert_filter_chip(
		failures,
		browser,
		"Cost0",
		_cost_caption("ui.card_browser.filter.cost_0", true),
	)
	_assert_filter_chip(
		failures,
		browser,
		"CostAll",
		_cost_caption("ui.card_browser.filter.cost_all", false),
	)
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


func _assert_main_menu(failures: Array[String]) -> void:
	var packed: PackedScene = load("res://scenes/main.tscn")
	if packed == null:
		failures.append("main scene did not load")
		return
	var menu := packed.instantiate()
	root.add_child(menu)
	if not menu.is_node_ready():
		menu._ready()
	var backdrop := menu.get_node("Backdrop") as TextureRect
	var art := AssetManifest.load_texture("background.main_menu.art")
	if backdrop == null or backdrop.texture != art:
		failures.append("main menu backdrop is not the manifest texture")
	if menu.get_node("Backdrop/Fallback").visible:
		failures.append("main menu backdrop fallback visible")
	menu.free()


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
	var resolution := settings.get_node("Root/Pages/Display/Resolution") as OptionButton
	if resolution.get_item_text(0) != tr("ui.settings.resolution.1280"):
		failures.append("resolution option 0 '%s'" % resolution.get_item_text(0))
	if resolution.get_item_text(1) != tr("ui.settings.resolution.1920"):
		failures.append("resolution option 1 '%s'" % resolution.get_item_text(1))
	var scale := settings.get_node("Root/Pages/Display/Scale") as OptionButton
	if scale.get_item_text(0) != tr("ui.settings.scale.100"):
		failures.append("scale option 0 '%s'" % scale.get_item_text(0))
	if scale.get_item_text(1) != tr("ui.settings.scale.125"):
		failures.append("scale option 1 '%s'" % scale.get_item_text(1))
	if scale.get_item_text(2) != tr("ui.settings.scale.150"):
		failures.append("scale option 2 '%s'" % scale.get_item_text(2))
	var language := settings.get_node("Root/Pages/Gameplay/Language") as OptionButton
	if language.get_item_text(0) != "en":
		failures.append("language item '%s'" % language.get_item_text(0))
	var display_tab := settings.get_node("Root/Tabs/DisplayTab") as Button
	var audio_tab := settings.get_node("Root/Tabs/AudioTab") as Button
	var display_mark: String = tr("ui.settings.tab.on") % tr("ui.settings.display")
	if display_tab.text != display_mark:
		failures.append("display tab '%s'" % display_tab.text)
	if audio_tab.text != tr("ui.settings.audio"):
		failures.append("audio tab '%s'" % audio_tab.text)
	if not settings.get_node("Root/Pages/Display").visible:
		failures.append("display page hidden at start")
	audio_tab.emit_signal("pressed")
	var audio_mark: String = tr("ui.settings.tab.on") % tr("ui.settings.audio")
	if audio_tab.text != audio_mark:
		failures.append("audio tab mark '%s'" % audio_tab.text)
	if display_tab.text != tr("ui.settings.display"):
		failures.append("display tab stayed marked '%s'" % display_tab.text)
	if not settings.get_node("Root/Pages/Audio").visible:
		failures.append("audio page hidden")
	if settings.get_node("Root/Pages/Display").visible:
		failures.append("display page stayed visible")
	var tier_body := settings.get_node("Root/Pages/About/TierBody") as Label
	if tier_body.text != tr("ui.settings.tier.base"):
		failures.append("tier body '%s'" % tier_body.text)
	if not settings.has_node("Root/Pages/About/TierExplicit"):
		failures.append("tier explicit missing")
	else:
		var explicit := settings.get_node("Root/Pages/About/TierExplicit") as Label
		if explicit.text != tr("ui.settings.tier.explicit"):
			failures.append("tier explicit '%s'" % explicit.text)
	if not settings.has_method("change_master"):
		failures.append("settings screen missing change_master")
		settings.free()
		return
	settings.change_master(0.4)
	if abs(settings.session_master() - 0.4) > 0.001:
		failures.append("master volume did not persist in session: %s" % settings.session_master())
	var master_percent := settings.get_node("Root/Pages/Audio/MasterPercent") as Label
	var expected_percent: String = tr("ui.settings.percent") % 40
	if master_percent.text != expected_percent:
		failures.append("master percent '%s'" % master_percent.text)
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


func _filter_caption(key: String, count: int, active: bool) -> String:
	var caption: String = tr("ui.card_browser.filter.n") % [tr(key), count]
	if active:
		return tr("ui.card_browser.filter.on") % caption
	return caption


func _cost_caption(key: String, active: bool) -> String:
	var caption := tr(key)
	if active:
		return tr("ui.card_browser.filter.on") % caption
	return caption


func _assert_filter_chip(
	failures: Array[String], browser: Node, node_name: String, expected: String
) -> void:
	var text := str(browser.get_node("Root/Filters/" + node_name).text)
	if text != expected:
		failures.append("filter %s '%s' != '%s'" % [node_name, text, expected])


func _assert_hand_fan(failures: Array[String]) -> void:
	var script: Script = load("res://scripts/ui/hand_fan.gd")
	var fan := script.new() as Control
	fan.size = Vector2(800, 400)
	root.add_child(fan)
	fan.size = Vector2(800, 400)
	var packed: PackedScene = load("res://scenes/ui/card_frame.tscn")
	if packed == null:
		failures.append("card frame scene did not load")
		fan.free()
		return
	var child_0: Button = packed.instantiate()
	var child_1: Button = packed.instantiate()
	fan.add_child(child_0)
	fan.add_child(child_1)
	var strike := {"id": "strike", "cost": 1}
	child_0.bind(strike, true)
	child_1.bind(strike, true)
	fan.layout_cards()
	var rest_0 := child_0.position.y
	var rest_1 := child_1.position.y
	if absf(rest_0 - rest_1) > 0.5:
		failures.append("hand fan ends y %s != %s" % [rest_0, rest_1])
	child_0.set_armed(true)
	fan.layout_cards()
	if fan.modulate != Color(1, 1, 1, 0.72):
		failures.append("hand fan modulate %s != armed dim" % fan.modulate)
	var armed_style := child_0.get_theme_stylebox("normal") as StyleBoxFlat
	if armed_style == null:
		failures.append("armed border missing")
	elif armed_style.border_color != Color(0.960784, 0.65098, 0.137255, 1):
		failures.append("armed border %s" % armed_style.border_color)
	var armed_gap := child_1.position.y - child_0.position.y
	if absf(armed_gap - 80.0) > 0.5:
		failures.append("armed lift %s != 80" % armed_gap)
	child_0.set_armed(false)
	child_1.notification(Control.NOTIFICATION_MOUSE_ENTER)
	fan.layout_cards()
	var hover_style := child_1.get_theme_stylebox("normal") as StyleBoxFlat
	if hover_style == null:
		failures.append("hover border missing")
	elif hover_style.border_color != Color(0.305882, 0.533333, 0.901961, 1):
		failures.append("hover border %s" % hover_style.border_color)
	var hover_gap := child_0.position.y - child_1.position.y
	if absf(hover_gap - 40.0) > 0.5:
		failures.append("hover lift %s != 40" % hover_gap)
	child_1.notification(Control.NOTIFICATION_MOUSE_EXIT)
	if absf(child_0.position.y - child_1.position.y) > 0.5:
		failures.append("hand fan y after exit %s != %s" % [child_0.position.y, child_1.position.y])
	if fan.modulate != Color.WHITE:
		failures.append("hand fan modulate %s != idle" % fan.modulate)
	fan.free()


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
