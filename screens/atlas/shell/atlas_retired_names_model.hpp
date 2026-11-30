#pragma once

// Qt-free data model, grouping, accent-folded search matching, and display helpers for
// Lore Atlas retired-fiction panel and retired-name search hits (#320, parent #269).
// Consumes /lore/index `retired_names` and /lore/concordance `kind: "retired"` rows (#305).
//
// Roadmap rules enforced here:
//   - Rule 1: Consumes JSON models only; zero markdown writes.
//   - Rule 5: Never invent canon; context & citations come strictly from index/concordance JSON.
//   - Retired names NEVER resolve as live aliases (find_character/region/faction ignore them).

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_shell {

struct RetiredNameOccurrence {
  std::string file;
  std::string anchor;
  int line = 0;
  std::string context;
  std::string text;
  std::vector<std::string> entity_ids;
};

struct RetiredNameGroup {
  std::string retired_name;        // e.g. "Lady Séraphine"
  std::string former_of_id;        // e.g. "aster"
  std::string current_entity_name; // e.g. "Aster Kensington" (or former_of_id / "?" if missing)
  std::string current_entity_kind; // "character" | "region" | "faction" | ""
  SourceRef rule_source;           // Citation from index.retired_names[].source
  std::string group_title;         // e.g. "Lady Séraphine → now Aster Kensington"
  std::string search_subtitle;     // e.g. "retired: was Boss 2's name → Aster Kensington"
  std::vector<RetiredNameOccurrence> occurrences;
};

struct RetiredNamesSummary {
  size_t total_groups = 0;
  size_t total_occurrences = 0;
  std::vector<RetiredNameGroup> groups;
};

struct RetiredSearchHit {
  std::string retired_name;        // e.g. "Lady Séraphine"
  std::string former_of_id;        // e.g. "aster"
  std::string current_entity_name; // e.g. "Aster Kensington"
  std::string current_entity_kind; // "character" | "region" | "faction" | ""
  std::string subtitle;            // e.g. "retired: was Boss 2's name → Aster Kensington"
  std::string directory_label;     // e.g. "Retired · Lady Séraphine — retired: was Boss 2's name → Aster Kensington"
  std::string command_label;       // e.g. "Retired: Lady Séraphine (was Boss 2's name → Aster Kensington)"
  std::string command_keywords;    // Accent-folded + raw keywords for Ctrl+K matching
};

// Lowercases ASCII and folds common Latin-1 accented UTF-8 characters (e.g. "Séraphine" -> "seraphine")
// so writers typing ASCII or accented forms match retired names consistently.
std::string fold_retired_search_text(std::string_view raw);

// Builds a stable slug for Ctrl+K command IDs (e.g. "Lady Séraphine" -> "lady_seraphine").
std::string retired_name_slug(std::string_view retired_name);

// Formats the muted search subtitle strictly from `entry.source.quote` and `current_entity_name`
// (never inventing canon): e.g. "retired: was Boss 2's name → Aster Kensington".
std::string format_retired_search_subtitle(const AtlasRetiredName& entry,
                                           std::string_view current_entity_name);

// Formats the Gaps-tab group heading: "<Retired Name> → now <Current Entity Name>".
std::string format_retired_group_title(std::string_view retired_name,
                                       std::string_view current_entity_name);

// Groups all `index.retired_names` entries with all `concordance->findings` rows where
// `kind == "retired"`. Occurrences inside each group are sorted ascending by `(file, line)`.
// Groups are ordered by occurrence count descending, then canonical index order / name ascending.
RetiredNamesSummary build_retired_names_summary(const AtlasIndex& index,
                                                const LoreConcordance* concordance);

// Filters a built summary by search query (accent-folded match against retired name, current
// entity name, file path, anchor, or context).
RetiredNamesSummary filter_retired_names_summary(const RetiredNamesSummary& summary,
                                                 std::string_view search_query);

// Returns muted search hits matching `query` (accent-folded substring on retired name or
// rule-quote context). Returns empty when `query` is blank so retired names never pollute
// default live entity lists.
std::vector<RetiredSearchHit> search_retired_names(const AtlasIndex& index,
                                                   std::string_view query);

// Builds Ctrl+K entries for every retired name in `index.retired_names` (always muted under
// "Atlas — Retired", jumping to the current entity without resolving as a live alias).
std::vector<RetiredSearchHit> build_retired_name_commands(const AtlasIndex& index);

}  // namespace rp::dashboard::atlas_shell
