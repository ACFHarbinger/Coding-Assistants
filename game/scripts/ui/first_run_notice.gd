extends Control

## Age gate. Confirming stores the 18+ choice. Declining does not.

const WidgetThemeHelper := preload("res://scripts/ui/widget_theme.gd")

signal menu_released


func _ready() -> void:
	WidgetThemeHelper.hydrate(theme)
	GameI18n.install_csv()
	$Root/Title.text = tr("ui.first_run.title")
	$Root/Age.text = tr("ui.first_run.age")
	$Root/Tier.text = tr("ui.first_run.tier")
	$Root/Telemetry.text = tr("ui.first_run.telemetry")
	$Root/Actions/Confirm.text = tr("ui.first_run.confirm")
	$Root/Actions/Decline.text = tr("ui.first_run.decline")
	$Root/Actions/Settings.text = tr("ui.first_run.settings")
	$Root/Actions/Continue.text = tr("ui.first_run.continue")
	$Root/Actions/Confirm.pressed.connect(confirm_age)
	$Root/Actions/Decline.pressed.connect(_on_decline_pressed)
	$Root/Actions/Settings.pressed.connect(open_settings)
	$Root/Actions/Continue.pressed.connect(continue_to_menu)
	$Root/Actions/Settings.disabled = true
	$Root/Actions/Continue.disabled = true


func confirm_age() -> void:
	SessionSettings.set_age_confirmed(true)
	$Root/Actions/Confirm.disabled = true
	$Root/Actions/Decline.disabled = true
	$Root/Actions/Settings.disabled = false
	$Root/Actions/Continue.disabled = false


func decline_age() -> bool:
	return not SessionSettings.is_age_confirmed()


func open_settings() -> void:
	if not SessionSettings.is_age_confirmed():
		return
	get_tree().change_scene_to_file("res://scenes/ui/settings.tscn")


func continue_to_menu() -> void:
	if not SessionSettings.is_age_confirmed():
		return
	menu_released.emit()
	hide()
	queue_free()


func _on_decline_pressed() -> void:
	if not decline_age():
		return
	get_tree().quit()
