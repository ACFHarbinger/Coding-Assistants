#pragma once

// Shared dashboard theme tokens and QSS (lane 23). One palette per theme id
// so the shell, Overview, and later screens (lane 24 telemetry) paint from
// the same hex values. Qt-free: callers wrap stylesheet_for_theme() in QString.

#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard {

struct ThemePalette {
  const char* id;
  const char* label;
  const char* bg;
  const char* bg_raised;
  const char* bg_input;
  const char* border;
  const char* text;
  const char* text_muted;
  const char* accent;
  const char* accent_hover;
  const char* accent_text;
  const char* disabled_bg;
  const char* disabled_text;
  const char* header_section;
  const char* header_border;
  const char* banner_bg;
  const char* banner_border;
  const char* banner_text;
  const char* ok;
  const char* warn;
  const char* error;
  const char* info;
};

// "velvet" (default dark), "obsidian" (cool dark), "parchment" (light).
const ThemePalette& palette_for(std::string_view theme_id);
std::string normalize_theme_id(std::string_view theme_id);
std::vector<std::string_view> known_theme_ids();

// Full-application Qt Style Sheet using the palette above. Widget object
// names (statCard, pipelineRow, mutedLabel, taskTray, taskTrayHeader,
// taskTrayTitle, taskTrayClose, taskTrayRow, taskTraySection, taskTrayMeta,
// taskTrayFooter, headerBar, headerNavBtn, offlineBanner, persistentStatusBar,
// toastOverlay, screen_status_strip, serverHostWarning) live here so screens
// do not hard-code hex.
// `font_scale` is clamped to [0.85, 1.50].
std::string stylesheet_for_theme(std::string_view theme_id);
std::string stylesheet_for_theme(std::string_view theme_id, double font_scale);

}  // namespace rp::dashboard
