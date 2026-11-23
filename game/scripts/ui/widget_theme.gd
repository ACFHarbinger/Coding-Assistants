class_name WidgetTheme
extends RefCounted

## Helper for the 9-slice cel UI widget theme (T180, assets from T168).
## Hydrates StyleBoxTexture entries on rogue_play_widgets.tres when PNGs have not
## yet been imported into .godot/imported (e.g. un-imported headless runs).

const THEME_PATH := "res://themes/rogue_play_widgets.tres"
const WIDGET_PREFIX := "ui.widget."
const _PNG_DIR := "res://art/ui/widgets/png"

const BUTTON_NORMAL := WIDGET_PREFIX + "button_normal"
const BUTTON_HOVER := WIDGET_PREFIX + "button_hover"
const BUTTON_PRESSED := WIDGET_PREFIX + "button_pressed"
const PANEL := WIDGET_PREFIX + "panel"
const TOOLTIP := WIDGET_PREFIX + "tooltip"

const _PNG_BY_SLOT := {
	"Button:normal": _PNG_DIR + "/button_normal_192x64.png",
	"Button:hover": _PNG_DIR + "/button_hover_192x64.png",
	"Button:pressed": _PNG_DIR + "/button_pressed_192x64.png",
	"Button:disabled": _PNG_DIR + "/button_normal_192x64.png",
	"Panel:panel": _PNG_DIR + "/panel_256x256.png",
	"PanelContainer:panel": _PNG_DIR + "/panel_256x256.png",
	"TooltipPanel:panel": _PNG_DIR + "/tooltip_192x96.png",
}

static var _cache: Dictionary = {}


static func load_theme() -> Theme:
	var theme := load(THEME_PATH) as Theme
	if theme == null:
		return null
	hydrate(theme)
	return theme


static func hydrate(theme: Theme) -> Theme:
	if theme == null:
		return null
	for slot in _PNG_BY_SLOT:
		var parts := str(slot).split(":")
		var theme_type := parts[0]
		var style_name := parts[1]
		if not theme.has_stylebox(style_name, theme_type):
			continue
		var box := theme.get_stylebox(style_name, theme_type)
		if box is StyleBoxTexture and (box as StyleBoxTexture).texture == null:
			var tex := _load_texture(str(_PNG_BY_SLOT[slot]))
			if tex != null:
				(box as StyleBoxTexture).texture = tex
	return theme


static func clear_cache() -> void:
	_cache.clear()


static func _load_texture(path: String) -> Texture2D:
	if _cache.has(path):
		return _cache[path]
	if ResourceLoader.exists(path):
		var res: Resource = load(path)
		if res is Texture2D:
			_cache[path] = res as Texture2D
			return _cache[path]
	if FileAccess.file_exists(path):
		var abs_path := ProjectSettings.globalize_path(path)
		var img := Image.load_from_file(abs_path)
		if img != null and not img.is_empty():
			var tex := ImageTexture.create_from_image(img)
			_cache[path] = tex
			return tex
	return null
