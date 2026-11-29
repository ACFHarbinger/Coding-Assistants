#pragma once

// Qt-free data model, snapshot builder, layout sizing, filename sanitization, and
// caption formatter for Lore Atlas character sheet PNG export (#309, parent #269).
//
// Roadmap rules enforced here:
//   - Rule 1: Consumes /lore/index and /lore/open-questions JSON models only; zero markdown writes.
//   - Rule 4: §7 edge labels strip mechanics clauses unless Show GDD / Mechanics is ON.
//   - Rule 5: Never invent canon; missing home pin, bio, citations, or portrait render as "?".
//   - Rule 7: Safe Share masks above-T0 and unknown-tier portraits; anonymous characters render "?".

#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"

namespace rp::dashboard::atlas_shell {

struct CharacterSheetHomePin {
  std::string region_id;
  std::string region_title;
  std::string role;        // "origin" | "residence" | "encounter" | "?"
  std::string confidence;  // "overseer" | "doc" | "inferred" | "open"
};

struct CharacterSheetRelationship {
  std::string peer_id;
  std::string peer_name;
  bool outgoing = true;
  std::string style;        // "solid" | "dashed" | "bidirectional" | "undirected"
  std::string style_label;  // "decided" | "inferred" | "bidirectional" | "undirected"
  std::string label;        // Lore-only when !show_mechanics (Rule 4)
};

struct CharacterSheetData {
  std::string id;
  std::string name;
  std::string kind;        // playable | boss | elite | figure | anonymous
  std::string kind_label;  // Playable | Boss | Elite | Figure | Anonymous
  int squad = 0;
  std::string confidence;  // overseer | doc | inferred | open | ?
  std::vector<std::string> aliases;
  std::string bio_quote;   // Display-clean quote, or "?"

  AtlasPortrait portrait;
  PortraitVisualState portrait_state = PortraitVisualState::Missing;
  std::string portrait_initials;    // "?" for anonymous or missing portraits
  std::string portrait_tier_badge;  // "T0" | "T1" | "T2" | "T0 MASK" | "?"

  std::vector<CharacterSheetHomePin> home_pins;
  std::vector<CharacterSheetRelationship> relationships;

  bool open_questions_loaded = false;
  int open_questions_count = 0;
  std::string open_questions_summary;  // e.g. "Open questions: 5 (oldest 22 days)"

  std::vector<std::string> source_citations;  // Never empty ("?" fallback)
};

struct CharacterSheetSpec {
  int scale = 1;               // 1 = 1200 px wide standard, 2 = 2400 px wide HiDPI
  bool safe_share = false;     // Roadmap Rule 7: mask above-T0 / unknown-tier portraits
  bool show_mechanics = false; // Roadmap Rule 4: defaults OFF
  std::string date_iso;        // YYYY-MM-DD
};

struct CharacterSheetCaption {
  std::string badge_text;  // Always "INTERNAL ONLY"
  std::string left_text;   // "Lore Atlas · Character Sheet · YYYY-MM-DD"
  std::string right_text;  // "<W>x<H> [· 2x] [· Safe Share: T0 MASK]"
};

// Pure Qt-free builder from AtlasIndex + optional OpenQuestionsReport.
bool build_character_sheet_data(const AtlasIndex& index,
                                std::string_view char_id,
                                const OpenQuestionsReport* open_questions,
                                std::string_view ref_date_iso,
                                bool safe_share,
                                bool show_mechanics,
                                CharacterSheetData& out,
                                std::string* error_out = nullptr);

// Deterministic logical/pixel PNG dimensions for the sheet card (scale clamped to [1..2]).
std::pair<int, int> compute_character_sheet_dimensions(const CharacterSheetData& data,
                                                       int scale = 1);

// Descriptive default filename inside $ROGUE_PLAY_DATA/atlas/exports/ (never inside repo).
std::string default_character_sheet_filename(std::string_view char_id,
                                             std::string_view date_iso,
                                             int scale,
                                             bool safe_share);

// Formats the mandatory footer caption block matching #297's poster bar.
CharacterSheetCaption format_character_sheet_caption(const CharacterSheetData& data,
                                                     const CharacterSheetSpec& spec,
                                                     int out_w,
                                                     int out_h);

// Pure display helpers.
std::string display_character_kind(std::string_view kind);
std::string display_edge_style_label(std::string_view style);

}  // namespace rp::dashboard::atlas_shell
