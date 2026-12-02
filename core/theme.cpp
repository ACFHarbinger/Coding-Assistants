#include "dashboard/core/theme.hpp"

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
  const ThemePalette& p = palette_for(theme_id);
  // Placeholders are @token so they never collide with QSS braces.
  const char* tmpl = R"(
      QMainWindow, QWidget { background: @bg; color: @text; }
      QStackedWidget, QScrollArea, QAbstractScrollArea { background: @bg; border: none; }
      QTreeWidget, QLineEdit, QComboBox, QPlainTextEdit, QListWidget, QTableWidget, QSpinBox,
      QTextEdit {
        background: @input; border: 1px solid @border; padding: 4px; border-radius: 3px;
        color: @text; selection-background-color: @accent; selection-color: @accent_text;
      }
      QHeaderView::section {
        background: @section; color: @text; border: 1px solid @border; padding: 4px 6px;
        font-weight: bold;
      }
      QGroupBox {
        border: 1px solid @border; border-radius: 6px; margin-top: 10px; padding-top: 12px;
        font-weight: bold; color: @text;
      }
      QGroupBox::title {
        subcontrol-origin: margin; left: 10px; padding: 0 4px; color: @text;
      }
      QPushButton {
        background: @accent; color: @accent_text; border: none; padding: 5px 10px;
        border-radius: 4px;
      }
      QPushButton:hover { background: @accent_hover; }
      QPushButton:disabled { background: @disabled_bg; color: @disabled_text; }
      QPushButton:focus { outline: 1px solid @accent; outline-offset: 1px; }
      QFrame#headerBar { border-bottom: 1px solid @header_border; background: @bg; }
      QFrame#headerBar QPushButton { padding: 4px 8px; }
      QFrame#offlineBanner {
        background: @banner_bg; border-bottom: 1px solid @banner_border;
      }
      QFrame#offlineBanner QLabel { background: transparent; color: @banner_text; font-weight: bold; }
      QLabel#mutedLabel { background: transparent; border: none; color: @muted; }
      QLabel#statValue {
        background: transparent; border: none; color: @text; font-size: 22px; font-weight: bold;
      }
      QLabel#statCaption { background: transparent; border: none; color: @muted; font-size: 11px; }
      QLabel#statSub { background: transparent; border: none; color: @muted; font-size: 10px; }
      QPushButton#statCard {
        background: @input; color: @text; border: 1px solid @border; border-radius: 6px;
        padding: 0px; text-align: left;
      }
      QPushButton#statCard:hover { background: @raised; border: 1px solid @accent; color: @text; }
      QPushButton#statCard:focus { border: 1px solid @accent; color: @text; }
      QFrame#pipelineRow {
        background: @input; border: 1px solid @border; border-radius: 5px;
      }
      QFrame#taskTray {
        background: @raised; border: 1px solid @border; border-radius: 8px;
      }
      QProgressBar {
        background: @input; border: 1px solid @border; border-radius: 3px; color: @text;
        text-align: center;
      }
      QProgressBar::chunk { background: @accent; border-radius: 2px; }
      QTabBar::tab {
        background: @raised; color: @muted; border: 1px solid @border; padding: 5px 10px;
      }
      QTabBar::tab:selected { background: @input; color: @text; border-bottom: 1px solid @input; }
      QTabWidget::pane { border: 1px solid @border; background: @bg; }
      QStatusBar, QStatusBar QLabel { background: @bg; color: @muted; }
      QSplitter::handle { background: @border; width: 2px; height: 2px; }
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
      QComboBox QAbstractItemView {
        background: @input; color: @text; border: 1px solid @border;
        selection-background-color: @accent; selection-color: @accent_text;
      }
    )";
  std::string out = tmpl;
  // Longer tokens first so "@text" cannot eat "@accent_text" / "@banner_text".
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
  (void)p.ok;
  (void)p.warn;
  (void)p.error;
  (void)p.info;
  (void)p.label;
  return out;
}

}  // namespace rp::dashboard
