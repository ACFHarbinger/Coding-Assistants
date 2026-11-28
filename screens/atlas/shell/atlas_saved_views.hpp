#pragma once

// Qt-free data model, JSON (de)serialization, name validation, CRUD helpers, and
// `#/atlas?view=<name>` deep-link round-tripping for Atlas Saved Views (#295).
// Persisted via LayoutStore/QSettings under $ROGUE_PLAY_DATA/dashboard/layout.ini
// (never in the repository).

#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_shell {

inline constexpr int kSavedAtlasViewsSchemaVersion = 1;
inline constexpr std::size_t kMaxSavedViewNameLength = 64;

struct SavedAtlasView {
  std::string name;
  AtlasViewMode mode = AtlasViewMode::Map;

  // Map camera state. `center_u`/`center_v` provide resize-resilient centering when
  // `has_center_uv` is true; `pan_x`/`pan_y` preserve exact pixel pan as fallback.
  double zoom = 1.0;
  double pan_x = 0.0;
  double pan_y = 0.0;
  bool has_center_uv = false;
  double center_u = 0.5;
  double center_v = 0.5;

  // Map & Atlas layer / filter toggles.
  bool region_art_enabled = true;
  double region_art_opacity = 0.80;
  bool buildings_enabled = true;
  bool pin_portraits_enabled = true;
  bool pin_medallions_enabled = true;
  bool undecided_only = false;
  bool show_mechanics = false;  // Roadmap Rule 4: defaults OFF

  // Safe Share state (Roadmap Rule 7).
  bool safe_share = false;

  // Optional active selection (restored gracefully with a notice if missing later).
  std::string selected_pin_id;
  std::string selected_building_region_id;
  std::string selected_building_id;
  std::string selected_who_id;
};

// Trims and validates a saved-view name. Rejects empty, overly long, control-char,
// parent-traversal (".."), and reserved mode names ("map", "graph").
bool validate_saved_view_name(std::string_view raw, std::string& cleaned_out,
                              std::string* error_out = nullptr);

// Case-insensitive lookup by trimmed name.
const SavedAtlasView* find_saved_view(const std::vector<SavedAtlasView>& views,
                                      std::string_view name);
SavedAtlasView* find_saved_view_mut(std::vector<SavedAtlasView>& views, std::string_view name);

// Saves or overwrites a view by case-insensitive name match.
bool upsert_saved_view(std::vector<SavedAtlasView>& views, SavedAtlasView view,
                       std::string* error_out = nullptr);

// Renames an existing view (case-insensitive lookup; rejects collision with a different view).
bool rename_saved_view_in_list(std::vector<SavedAtlasView>& views, std::string_view old_name,
                               std::string_view new_name, std::string* error_out = nullptr);

// Deletes a view by case-insensitive name match. Returns true if an entry was removed.
bool delete_saved_view_from_list(std::vector<SavedAtlasView>& views, std::string_view name);

// Pure C++17 C-locale JSON (de)serialization (never depends on LC_NUMERIC).
std::string serialize_saved_views_json(const std::vector<SavedAtlasView>& views);
bool deserialize_saved_views_json(std::string_view json_text, std::vector<SavedAtlasView>& out,
                                  std::string* error_out = nullptr);

// Deep-link round trip: `#/atlas?view=<url-encoded-name>`.
// Returns empty string when `view_name` is invalid or reserved.
std::string format_atlas_saved_view_uri(std::string_view view_name);
// Extracts saved-view name from a `#/atlas?view=<name>` URI.
// Returns std::nullopt for non-atlas URIs or reserved mode keywords (`map` / `graph`).
std::optional<std::string> parse_atlas_saved_view_uri(std::string_view uri);

// Compact single-line summary for list rows & Ctrl+K search keywords.
std::string format_saved_view_summary(const SavedAtlasView& view);

}  // namespace rp::dashboard::atlas_shell
