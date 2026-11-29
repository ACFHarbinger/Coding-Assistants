#pragma once

// Qt-free data model, cast filtering, deterministic ordering, dated folder validation,
// contact-sheet grid layout math, and caption formatter for Lore Atlas cast batch export
// (#315, parent #269; builds on #309 character sheet cards & #297 export-path safety).
//
// Roadmap rules enforced here:
//   - Rule 1: Consumes /lore/index JSON model only; zero markdown writes.
//   - Rule 5: Never invent canon; missing metadata stays empty/"?".
//   - Rule 7: Safe Share propagates into default folder/file naming and contact-sheet caption.

#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_shell {

struct CastExportFilter {
  std::string kind;  // "" = all; or "playable" | "boss" | "elite" | "figure" | "anonymous"
  int squad = 0;     // 0 = all; or 1, 2
};

struct CastExportSpec {
  CastExportFilter filter;
  int scale = 1;            // 1 = standard, 2 = HiDPI
  int contact_columns = 0;  // 0 = auto based on item_count, else clamped to [1..8]
  bool safe_share = false;  // Roadmap Rule 7: mask above-T0 / unknown-tier portraits
  bool show_mechanics = false;
  std::string date_iso;     // YYYY-MM-DD
};

struct ContactSheetTileRect {
  int col = 0;
  int row = 0;
  int x = 0;
  int y = 0;
  int w = 0;
  int h = 0;
};

struct ContactSheetLayout {
  int scale = 1;
  int item_count = 0;
  int columns = 1;
  int rows = 1;
  int outer_pad = 36;
  int header_h = 112;
  int footer_h = 58;
  int gap_x = 18;
  int gap_y = 18;
  int tile_w = 276;
  int tile_h = 316;
  int logical_w = 0;
  int logical_h = 0;
  int out_w = 0;
  int out_h = 0;
  std::vector<ContactSheetTileRect> tiles;
};

struct ContactSheetCaption {
  std::string badge_text;  // Always "INTERNAL ONLY"
  std::string left_text;   // "Lore Atlas · Cast Contact Sheet · <N> characters · <filter> · <date>"
  std::string right_text;  // "<W>x<H> [· 2x] [· Safe Share: T0 MASK]"
};

// Normalizes a kind filter token ("playable", "boss", "elite", "figure", "anonymous", or "").
std::string normalize_cast_kind_filter(std::string_view kind);

// Returns true when `ch` satisfies both kind and squad filters.
bool character_matches_cast_filter(const AtlasCharacter& ch, const CastExportFilter& filter);

// Filters and deterministically orders characters for cast export:
// Playable (Squad 1, Squad 2, other), Boss, Elite, Figure, Anonymous, then alphabetical by name/id.
std::vector<const AtlasCharacter*> filter_cast_for_export(const AtlasIndex& index,
                                                          const CastExportFilter& filter);

// Human-readable filter label ("All cast", "Playable", "Squad 1", "Playable · Squad 1", etc.).
std::string format_cast_filter_label(const CastExportFilter& filter);

// Builds a dated folder name, e.g. "cast_2026-11-29", "cast_2026-11-29_squad1_safe".
std::string default_cast_export_folder_name(std::string_view date_iso,
                                            const CastExportFilter& filter,
                                            bool safe_share);

// Default dated cast export folder under <data_root>/atlas/exports/<dated_folder>/
// (or $ROGUE_PLAY_DATA/atlas/exports/..., falling back to $HOME/RoguePlay-Data/atlas/exports/...).
// Never inside the repository.
std::filesystem::path default_cast_export_dir(const std::filesystem::path& data_root,
                                              std::string_view date_iso,
                                              const CastExportFilter& filter,
                                              bool safe_share);

// Validates that `target_dir` is non-empty, contains no '..' traversal components, and is strictly
// OUTSIDE `repo_root` (even when `target_dir` does not yet exist).
bool validate_cast_export_dir(const std::filesystem::path& target_dir,
                              const std::filesystem::path& repo_root,
                              std::string* error_out = nullptr);

// Per-character PNG filename inside the dated cast folder (e.g. "charlotte.png", "charlotte_safe_2x.png").
std::string cast_member_sheet_filename(std::string_view char_id, int scale, bool safe_share);

// Contact-sheet PNG filename inside the dated cast folder (e.g. "contact_sheet.png", "contact_sheet_safe_2x.png").
std::string contact_sheet_filename(int scale, bool safe_share);

// Deterministic contact-sheet grid geometry in logical & scaled pixel coordinates.
ContactSheetLayout compute_contact_sheet_layout(int item_count,
                                                int requested_columns = 0,
                                                int scale = 1);

// Mandatory footer caption block matching #297 & #309 ("INTERNAL ONLY").
ContactSheetCaption format_contact_sheet_caption(const CastExportSpec& spec,
                                                 const ContactSheetLayout& layout);

}  // namespace rp::dashboard::atlas_shell
