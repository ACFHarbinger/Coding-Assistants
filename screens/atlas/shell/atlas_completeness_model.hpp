#pragma once

// Qt-free per-entity completeness checklist ("What's missing", #318) and
// Gaps-tab missing-count ranking for the Lore Atlas shell.
//
// Computed strictly client-side from data the Atlas already loads:
//   - /lore/index (portrait + tier, brief, bible section, §7 edges, home pin / coords)
//   - /lore/open-questions (#302)
//   - /lore/concordance (#301)
//   - /lore/docs-links (#307)
//
// Roadmap rules:
//   - Rule 1: Zero markdown parsing or writes in C++.
//   - Rule 5: Never invent canon; missing tiers/roles render honestly as "?".

#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_docs_health_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"

namespace rp::dashboard::atlas_shell {

enum class CompletenessEntityKind {
  Character,
  Region,
  Faction,
  Building,
};

enum class CompletenessStatus {
  Present,        // ✓
  Missing,        // ○
  NotApplicable,  // – (not counted toward missing or applicable totals)
  Pending,        // … (async feed not yet loaded; not counted as missing)
};

enum class CompletenessItemId {
  Portrait,
  Brief,
  BibleSection,
  Section7Edges,
  HomePin,
  OpenQuestions,
  DocMentions,
  BrokenDocLinks,
};

struct CompletenessFeeds {
  const OpenQuestionsReport* open_questions = nullptr;
  bool open_questions_loaded = false;
  const LoreConcordance* concordance = nullptr;
  bool concordance_loaded = false;
  const DocsHealthReport* docs_health = nullptr;
  bool docs_health_loaded = false;
  std::string ref_date_iso;  // Optional ISO date ("YYYY-MM-DD") for open-question age text.
};

struct CompletenessItem {
  CompletenessItemId id = CompletenessItemId::Portrait;
  std::string label;
  CompletenessStatus status = CompletenessStatus::NotApplicable;
  std::string detail;
  std::string open_file;    // Repo-relative text/markdown/json path for read-only Open Source.
  std::string open_anchor;  // Optional markdown anchor (e.g. "#7-relationship-map").
  int open_line = 0;        // Optional 1-based line number (0 = unspecified).

  bool has_open_source() const { return !open_file.empty(); }
};

struct EntityCompleteness {
  CompletenessEntityKind kind = CompletenessEntityKind::Character;
  std::string id;
  std::string parent_region_id;  // Non-empty for Building.
  std::string display_name;
  std::string subtitle;
  std::vector<CompletenessItem> items;
  int present_count = 0;
  int missing_count = 0;
  int applicable_count = 0;
  int pending_count = 0;
  std::vector<std::string> missing_labels;

  const CompletenessItem* find_item(CompletenessItemId item_id) const;
};

EntityCompleteness evaluate_character_completeness(const AtlasIndex& idx,
                                                   const AtlasCharacter& ch,
                                                   const CompletenessFeeds& feeds);
EntityCompleteness evaluate_region_completeness(const AtlasIndex& idx, const AtlasRegion& r,
                                                const CompletenessFeeds& feeds);
EntityCompleteness evaluate_faction_completeness(const AtlasIndex& idx, const AtlasFaction& fac,
                                                 const CompletenessFeeds& feeds);
EntityCompleteness evaluate_building_completeness(const AtlasIndex& idx,
                                                  const AtlasRegion& parent_region,
                                                  const AtlasBuilding& b,
                                                  const CompletenessFeeds& feeds);

EntityCompleteness evaluate_entity_completeness(const AtlasIndex& idx,
                                                CompletenessEntityKind kind,
                                                std::string_view entity_id,
                                                std::string_view parent_region_id,
                                                const CompletenessFeeds& feeds);

// Evaluates all entities in `idx` (characters, regions, factions, buildings) and sorts
// descending by `missing_count` (ties: lower completion ratio first, then display name).
std::vector<EntityCompleteness> build_completeness_ranking(const AtlasIndex& idx,
                                                           const CompletenessFeeds& feeds,
                                                           bool only_with_missing = true);

std::string format_completeness_header(const EntityCompleteness& c);
std::string format_ranking_row_text(const EntityCompleteness& c);

}  // namespace rp::dashboard::atlas_shell
