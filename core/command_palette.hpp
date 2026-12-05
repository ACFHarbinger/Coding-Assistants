#pragma once

// Qt-free core logic for the Rogue Play Dashboard Ctrl+K command palette and
// F1 keyboard shortcut help overlay (#250).

#include <cstddef>
#include <string>
#include <vector>

#include "dashboard/core/screen.h"

namespace rp::dashboard {

enum class PaletteKind {
  ScreenAction,
  GlobalAction,
  ScreenJump,
};

struct PaletteEntry {
  std::string id;
  std::string label;
  std::string category;
  std::string shortcut;
  std::string keywords;
  PaletteKind kind = PaletteKind::GlobalAction;
  std::string screen_id;   // Target screen id when kind == ScreenJump
  size_t action_index = 0; // Index into caller's callback table for actions
};

struct FuzzyMatchResult {
  bool matched = false;
  int score = 0;
  std::vector<size_t> matched_indices;
};

struct RankedPaletteEntry {
  PaletteEntry entry;
  int score = 0;
};

struct ShortcutGroup {
  std::string title;
  std::vector<ShortcutHint> items;
};

// Case-insensitive subsequence matcher with word-boundary, prefix, and
// contiguous-run scoring bonuses. Empty query matches with score 0.
FuzzyMatchResult fuzzy_match(const std::string& query, const std::string& text);

// Filters and ranks command palette entries against `query`.
// Empty query returns all entries ordered by kind priority
// (ScreenAction -> GlobalAction -> ScreenJump) preserving registration order.
std::vector<RankedPaletteEntry> filter_palette_entries(
    const std::vector<PaletteEntry>& entries,
    const std::string& query);

// Single list of global shortcuts the shell binds. F1 help and every other
// caller use this list so the overlay matches the window.
std::vector<ShortcutHint> default_global_shortcuts();

// Builds ordered shortcut groups for the F1 overlay: active screen groups
// first (split by ShortcutHint::category when non-empty), then "Global".
std::vector<ShortcutGroup> build_shortcut_groups(
    const std::string& active_screen_label,
    const std::vector<ShortcutHint>& screen_shortcuts,
    const std::vector<ShortcutHint>& global_shortcuts = default_global_shortcuts());

// Filters shortcut groups by query against keys, description, and group title,
// dropping groups with zero matching items.
std::vector<ShortcutGroup> filter_shortcut_groups(
    const std::vector<ShortcutGroup>& groups,
    const std::string& query);

}  // namespace rp::dashboard
