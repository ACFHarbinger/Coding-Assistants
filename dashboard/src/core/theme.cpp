#include "core/theme.hpp"

#include <algorithm>
#include <cmath>

namespace rp::dashboard {
namespace {

constexpr ThemePalette kVelvet = {
    "velvet",
    "Velvet",
    "#140d0a",
    "#2b1d16",
    "#221711",
    "#463022",
    "#f0e2d0",
    "#b5a394",
    "#d15648",
    "#e06a5c",
    "#180f0a",
    "#3b2a22",
    "#8c7565",
    "#2b1d16",
    "#463022",
    "#3d1c17",
    "#d15648",
    "#ffd9d2",
    "#26de81",
    "#feca57",
    "#eb3b5a",
    "#4b7bec",
};

constexpr ThemePalette kObsidian = {
    "obsidian",
    "Obsidian",
    "#0d1017",
    "#1e2638",
    "#171d2b",
    "#2d374d",
    "#edf2fa",
    "#8c98ad",
    "#c06cf5",
    "#cf87fa",
    "#0d1017",
    "#262e42",
    "#6e7b94",
    "#1e2638",
    "#2d374d",
    "#361b26",
    "#eb3b5a",
    "#ffd6de",
    "#26de81",
    "#feca57",
    "#eb3b5a",
    "#4b7bec",
};

constexpr ThemePalette kParchment = {
    "parchment",
    "Parchment",
    "#f4ece0",
    "#eadcc8",
    "#fcf8f2",
    "#d4c3aa",
    "#261911",
    "#7c6b5a",
    "#b33b2e",
    "#c94638",
    "#fcf8f2",
    "#d4c3aa",
    "#7c6b5a",
    "#eadcc8",
    "#d4c3aa",
    "#f5d6cc",
    "#b33b2e",
    "#611a12",
    "#1f8a54",
    "#b8860b",
    "#b33b2e",
    "#3d5a99",
};

std::string replace_all(std::string haystack, std::string_view needle, std::string_view with) {
  size_t pos = 0;
  while ((pos = haystack.find(needle, pos)) != std::string::npos) {
    haystack.replace(pos, needle.size(), with);
    pos += with.size();
  }
  return haystack;
}

}  // namespace

std::string normalize_theme_id(std::string_view theme_id) {
  if (theme_id == "obsidian" || theme_id == "parchment") return std::string(theme_id);
  return "velvet";
}

const ThemePalette& palette_for(std::string_view theme_id) {
  const std::string id = normalize_theme_id(theme_id);
  if (id == "obsidian") return kObsidian;
  if (id == "parchment") return kParchment;
  return kVelvet;
}

std::vector<std::string_view> known_theme_ids() { return {"velvet", "obsidian", "parchment"}; }

std::string stylesheet_for_theme(std::string_view theme_id) {
  return stylesheet_for_theme(theme_id, 1.0);
}

std::string stylesheet_for_theme(std::string_view theme_id, double font_scale) {
  const ThemePalette& p = palette_for(theme_id);
  const double scale =
      std::isfinite(font_scale) ? std::clamp(font_scale, 0.85, 1.50) : 1.0;
  auto px = [scale](int base) {
    return std::to_string(std::max(8, static_cast<int>(std::llround(base * scale)))) + "px";
  };

  // Placeholders are @token so they never collide with QSS braces.
  const char* tmpl = R"(
      QMainWindow, QWidget { background: @bg; color: @text; font-size: @fs_base; }
      QStackedWidget, QScrollArea, QAbstractScrollArea { background: @bg; border: none; }
      QTreeWidget, QLineEdit, QComboBox, QPlainTextEdit, QListWidget, QTableWidget, QSpinBox,
      QTextEdit {
        background: @input; border: 1px solid @border; padding: 5px 7px; border-radius: 4px;
        color: @text; selection-background-color: @accent; selection-color: @accent_text;
      }
      QTreeWidget:focus, QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus,
      QListWidget:focus, QTableWidget:focus, QSpinBox:focus, QTextEdit:focus {
        border: 1px solid @accent;
      }
      QHeaderView::section {
        background: @section; color: @text; border: 1px solid @border; padding: 5px 8px;
        font-weight: bold;
      }
      QGroupBox {
        border: 1px solid @border; border-radius: 6px; margin-top: 12px; padding: 14px 10px 10px 10px;
        font-weight: bold; color: @text;
      }
      QGroupBox::title {
        subcontrol-origin: margin; left: 10px; padding: 0 5px; color: @text;
      }
      QPushButton {
        background: @accent; color: @accent_text; border: 1px solid transparent; padding: 5px 11px;
        border-radius: 4px; font-weight: 600;
      }
      QPushButton:hover { background: @accent_hover; }
      QPushButton:disabled { background: @disabled_bg; color: @disabled_text; }
      QPushButton:focus { border: 1px solid @text; outline: 1px solid @accent; outline-offset: 1px; }
      QFrame#headerBar { border-bottom: 1px solid @header_border; background: @bg; }
      QFrame#headerBar QPushButton { padding: 4px 9px; }
      QPushButton#headerNavBtn, QFrame#headerBar QPushButton#headerNavBtn {
        background: @input; color: @text; border: 1px solid @border; border-radius: 4px;
        padding: 4px 6px; font-weight: 600;
      }
      QPushButton#headerNavBtn:hover, QFrame#headerBar QPushButton#headerNavBtn:hover {
        background: @raised; border: 1px solid @accent; color: @text;
      }
      QPushButton#headerNavBtn:disabled, QFrame#headerBar QPushButton#headerNavBtn:disabled {
        background: @bg; color: @disabled_text; border: 1px solid @border;
      }
      QFrame#offlineBanner {
        background: @banner_bg; border-bottom: 1px solid @banner_border;
      }
      QFrame#offlineBanner QLabel { background: transparent; color: @banner_text; font-weight: bold; }
      QLabel#mutedLabel { background: transparent; border: none; color: @muted; }
      QLabel#statValue {
        background: transparent; border: none; color: @text; font-size: @fs_stat_val; font-weight: bold;
      }
      QLabel#statCaption { background: transparent; border: none; color: @muted; font-size: @fs_caption; }
      QLabel#statSub { background: transparent; border: none; color: @muted; font-size: @fs_sub; }
      QPushButton#statCard {
        background: @input; color: @text; border: 1px solid @border; border-radius: 6px;
        padding: 0px; text-align: left; font-weight: normal;
      }
      QPushButton#statCard:hover { background: @raised; border: 1px solid @accent; color: @text; }
      QPushButton#statCard:focus { border: 2px solid @accent; color: @text; }
      QFrame#pipelineRow {
        background: @input; border: 1px solid @border; border-radius: 5px;
      }
      QFrame#taskTray {
        background: @raised; border: 1px solid @border; border-radius: 8px;
      }
      QFrame#taskTray QScrollArea, QWidget#taskTrayViewport,
      QWidget#taskTrayBody, QWidget#taskTrayTitleBar {
        background: transparent; border: none;
      }
      QPushButton#taskTrayHeader, QFrame#headerBar QPushButton#taskTrayHeader {
        background: @input; color: @text; border: 1px solid @border; border-radius: 4px;
        text-align: left; font-weight: 600; padding: 4px 10px;
      }
      QPushButton#taskTrayHeader:hover, QFrame#headerBar QPushButton#taskTrayHeader:hover {
        background: @raised; border: 1px solid @accent; color: @text;
      }
      QLabel#taskTrayTitle {
        background: transparent; border: none; color: @text;
        font-weight: bold; font-size: @fs_base; padding: 2px 4px;
      }
      QPushButton#taskTrayClose {
        background: transparent; color: @muted; border: 1px solid transparent;
        border-radius: 4px; padding: 1px 5px; font-weight: bold;
      }
      QPushButton#taskTrayClose:hover {
        background: @input; color: @text; border: 1px solid @border;
      }
      QFrame#taskTrayRow {
        background: @input; border: 1px solid @border; border-radius: 6px;
      }
      QFrame#taskTrayRow:hover {
        border: 1px solid @accent;
      }
      QFrame#taskTrayRow QLabel {
        background: transparent; border: none; color: @text;
      }
      QLabel#taskTraySection {
        background: transparent; border: none; color: @muted;
        font-size: @fs_caption; font-weight: bold; padding-top: 4px;
      }
      QLabel#taskTrayMeta, QFrame#taskTrayRow QLabel#taskTrayMeta {
        background: transparent; border: none; color: @muted; font-size: @fs_caption;
      }
      QPushButton#taskTrayFooter {
        background: @input; color: @accent; border: 1px solid @border;
        border-radius: 5px; padding: 5px 10px; font-weight: 600;
      }
      QPushButton#taskTrayFooter:hover {
        background: @accent; color: @accent_text; border: 1px solid @accent;
      }
      QFrame#screen_status_strip {
        background: @raised; border: 1px solid @border; border-radius: 5px;
      }
      QFrame#screen_status_strip[statusState="loading"] {
        background: @raised; border: 1px solid @info;
      }
      QFrame#screen_status_strip[statusState="empty"] {
        background: @input; border: 1px solid @border;
      }
      QFrame#screen_status_strip[statusState="error"] {
        background: @banner_bg; border: 1px solid @error;
      }
      QFrame#screen_status_strip QLabel {
        background: transparent; border: none; color: @text;
      }
      QFrame#screen_status_strip[statusState="error"] QLabel {
        color: @banner_text;
      }
      QFrame#persistentStatusBar {
        background: @raised; border-top: 1px solid @border;
      }
      QFrame#persistentStatusBar QLabel {
        background: transparent; color: @muted; font-size: @fs_caption;
      }
      QPushButton#statusPill {
        background: @input; color: @text; border: 1px solid @border; border-radius: 10px;
        padding: 2px 9px; font-size: @fs_caption; font-weight: 600;
      }
      QPushButton#statusPill:hover { border: 1px solid @accent; background: @bg; }
      QPushButton#statusPill[pillTone="ok"] { border: 1px solid @ok; color: @ok; }
      QPushButton#statusPill[pillTone="warn"] { border: 1px solid @warn; color: @warn; }
      QPushButton#statusPill[pillTone="error"] { border: 1px solid @error; color: @error; }
      QPushButton#statusPill[pillTone="muted"] { border: 1px solid @border; color: @muted; }
      QLabel#serverHostWarning {
        border: 1px solid @warn; border-radius: 4px; color: @warn; padding: 6px 8px;
      }
      QFrame#toastOverlay {
        background: @raised; border: 1px solid @border; border-radius: 8px;
      }
      QFrame#toastOverlay[toastSeverity="ok"] { border: 1px solid @ok; }
      QFrame#toastOverlay[toastSeverity="error"] { background: @banner_bg; border: 1px solid @error; }
      QFrame#toastOverlay QLabel { background: transparent; border: none; color: @text; }
      QFrame#toastOverlay[toastSeverity="error"] QLabel { color: @banner_text; }
      QProgressBar {
        background: @input; border: 1px solid @border; border-radius: 3px; color: @text;
        text-align: center;
      }
      QProgressBar::chunk { background: @accent; border-radius: 2px; }
      QTabBar::tab {
        background: @raised; color: @muted; border: 1px solid @border; padding: 6px 12px;
      }
      QTabBar::tab:selected { background: @input; color: @text; border-bottom: 1px solid @input; }
      QTabBar::tab:focus { border: 1px solid @accent; }
      QTabWidget::pane { border: 1px solid @border; background: @bg; }
      QStatusBar, QStatusBar QLabel { background: @bg; color: @muted; }
      QSplitter::handle { background: @border; width: 3px; height: 3px; }
      QSplitter::handle:hover { background: @accent; }
      QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {
        background: @accent; color: @accent_text;
      }
      QTreeWidget::item:hover, QListWidget::item:hover { background: @raised; }
      QMenu { background: @raised; color: @text; border: 1px solid @border; }
      QMenu::item:selected { background: @accent; color: @accent_text; }
      QToolTip { background: @raised; color: @text; border: 1px solid @border; }
      QScrollBar:vertical { background: @bg; width: 10px; margin: 0; }
      QScrollBar::handle:vertical { background: @border; min-height: 24px; border-radius: 4px; }
      QScrollBar:horizontal { background: @bg; height: 10px; margin: 0; }
      QScrollBar::handle:horizontal { background: @border; min-width: 24px; border-radius: 4px; }
      QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
      QCheckBox { background: transparent; spacing: 6px; }
      QCheckBox::indicator {
        width: 14px; height: 14px; border: 1px solid @muted; border-radius: 3px; background: @input;
      }
      QCheckBox::indicator:hover, QCheckBox::indicator:focus { border: 1px solid @accent; }
      QCheckBox::indicator:checked { background: @accent; border: 1px solid @accent; }
      QCheckBox::indicator:disabled { background: @disabled_bg; border: 1px solid @disabled_text; }
      QCheckBox::indicator:checked:disabled { background: @disabled_text; }
      QComboBox QAbstractItemView {
        background: @input; color: @text; border: 1px solid @border;
        selection-background-color: @accent; selection-color: @accent_text;
      }
    )";
  std::string out = tmpl;
  // Longer tokens first so "@text" cannot eat "@accent_text" / "@banner_text".
  out = replace_all(out, "@fs_stat_val", px(22));
  out = replace_all(out, "@fs_caption", px(11));
  out = replace_all(out, "@fs_sub", px(10));
  out = replace_all(out, "@fs_base", px(13));
  out = replace_all(out, "@accent_hover", p.accent_hover);
  out = replace_all(out, "@accent_text", p.accent_text);
  out = replace_all(out, "@accent", p.accent);
  out = replace_all(out, "@disabled_bg", p.disabled_bg);
  out = replace_all(out, "@disabled_text", p.disabled_text);
  out = replace_all(out, "@header_border", p.header_border);
  out = replace_all(out, "@banner_bg", p.banner_bg);
  out = replace_all(out, "@banner_border", p.banner_border);
  out = replace_all(out, "@banner_text", p.banner_text);
  out = replace_all(out, "@raised", p.bg_raised);
  out = replace_all(out, "@input", p.bg_input);
  out = replace_all(out, "@border", p.border);
  out = replace_all(out, "@section", p.header_section);
  out = replace_all(out, "@muted", p.text_muted);
  out = replace_all(out, "@text", p.text);
  out = replace_all(out, "@bg", p.bg);
  out = replace_all(out, "@ok", p.ok);
  out = replace_all(out, "@warn", p.warn);
  out = replace_all(out, "@error", p.error);
  out = replace_all(out, "@info", p.info);
  (void)p.label;
  return out;
}

}  // namespace rp::dashboard
