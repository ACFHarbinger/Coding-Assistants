// Qt-free C++17 change-highlight mapper for the Lore Atlas map (#303).
// Consumes GET /lore/changes?since=<ref> JSON (read-only; zero git or markdown
// access) and resolves changed regions, buildings, and linked characters onto
// AtlasMapModel pin and building IDs for map ring/glow rendering, hover cards,
// single-commit filtering from the Changes tab, and poster export (#297).
#pragma once

#include <cstddef>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "atlas_model.hpp"

namespace rp::dashboard::atlas {

struct ChangeHighlightInfo {
  std::string commit_sha;   // Full 40-char git SHA (or empty)
  std::string short_sha;    // 8-char short SHA (or "?")
  std::string date;         // Raw ISO-8601 timestamp from /lore/changes
  std::string date_short;   // "YYYY-MM-DD" (or "?")
  std::string subject;      // Commit subject line (or "?")
  int commit_count = 0;     // Number of matching commits touching this item in scope
  bool via_character = false;            // True if only matched via linked character(s)
  std::vector<std::string> via_char_ids; // Deduplicated linked character ids
};

struct MapChangeHighlights {
  std::string since_label;                // e.g. "HEAD~20" or "2026-11-27"
  std::string head_sha;                   // HEAD SHA reported by /lore/changes
  std::string selected_commit_sha;        // Non-empty when filtered to one commit
  std::string selected_commit_short_sha;  // 8-char short SHA for selected commit
  std::string selected_commit_date_short; // "YYYY-MM-DD" for selected commit
  std::string selected_commit_subject;    // Subject for selected commit

  // Keyed by canonical MapPin::id (lowercase snake_case).
  std::map<std::string, ChangeHighlightInfo> pins;
  // Keyed by building_override_key(region_id, building_id).
  std::map<std::string, ChangeHighlightInfo> buildings;

  bool empty() const { return pins.empty() && buildings.empty(); }
  bool has_selected_commit() const { return !selected_commit_sha.empty(); }

  const ChangeHighlightInfo* find_pin(std::string_view pin_id) const;
  const ChangeHighlightInfo* find_building(std::string_view region_id,
                                           std::string_view building_id) const;
  // Resolves an individual pin OR returns the newest changed member of a cluster.
  const ChangeHighlightInfo* find_item(const LaidOutItem& item) const;
};

// Pure Qt-free parser & mapper from GET /lore/changes?since=<ref> JSON onto AtlasMapModel.
// - `selected_commit_sha`: optional exact or prefix SHA; when non-empty, maps ONLY that commit.
// - `date_cutoff_yyyy_mm_dd`: optional "YYYY-MM-DD" cutoff for ISO-date filters in Changes tab.
// - `since_label_override`: optional display label (e.g. "2026-11-27" or user input).
bool parse_and_map_changes_json(std::string_view changes_json,
                                const AtlasMapModel& model,
                                MapChangeHighlights& out,
                                std::string_view selected_commit_sha = {},
                                std::string_view date_cutoff_yyyy_mm_dd = {},
                                std::string_view since_label_override = {},
                                std::string* error_out = nullptr);

// Pure display formatters (never return empty strings for unknown fields; use "?" per Rule 5).
std::string format_change_short_sha(std::string_view sha);
std::string format_change_short_date(std::string_view iso_date);
std::string format_change_hover_header(const ChangeHighlightInfo& info);
std::string format_change_hover_subject(const ChangeHighlightInfo& info,
                                        std::size_t max_chars = 96);
std::string format_change_layers_label(const MapChangeHighlights& highlights);
std::string format_change_legend_label(const MapChangeHighlights& highlights);

}  // namespace rp::dashboard::atlas
