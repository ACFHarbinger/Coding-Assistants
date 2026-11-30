#pragma once

// Qt-free data model, /lore/index v0 JSON parser, portrait contract helpers (U1/U3),
// deep-link helpers, open-gaps summary, and source-path validation for the native
// dashboard Lore Atlas shell (#264, #275).
//
// Roadmap rules enforced here:
//   - Rule 1: Consume /lore/index JSON only; zero markdown parsing in C++.
//   - Rule 3: Split placement_confidence and coord_confidence preserved verbatim.
//   - Rule 4: Mechanics/GDD flag defaults OFF.
//   - Rule 5: Never invent canon; missing link roles and unknowns format as "?".
//   - Rule 7: Portrait tier is never guessed; unknown tier masks under Safe Share.

#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/core/screen.h"

namespace rp::dashboard::atlas_shell {

// Animation timing budget (ms) matching docs/design/atlas/ui-pass-v1.md §2.
inline constexpr int kAnimHoverCardMs = 120;
inline constexpr int kAnimInspectorCrossfadeMs = 140;
inline constexpr int kAnimDrawerSlideMs = 180;
inline constexpr int kAnimClusterFanOutMs = 220;
inline constexpr int kAnimMapFlyToMs = 280;
inline constexpr int kAnimGraph3DFlyToMs = 320;

inline constexpr int effective_anim_duration_ms(int base_ms, bool animations_enabled) {
  return animations_enabled ? base_ms : 0;
}

struct SourceRef {
  std::string file;      // Repo-relative file path when known (e.g. docs/design/bibles/lore_bible.md)
  std::string anchor;    // Optional markdown anchor (e.g. #7-relationship-map)
  std::string quote;     // Optional quoted line from lore index
  int line = 0;          // 1-based line number if provided (0 = unspecified)
  std::string raw_text;  // Original plain-text source string (e.g. region or link source)

  bool empty() const {
    return file.empty() && anchor.empty() && quote.empty() && raw_text.empty() && line <= 0;
  }
};

struct AtlasPlate {
  std::string asset_id;
  std::string path;
  int width = 0;
  int height = 0;
  std::string sha256;
};

struct RegionCharacterLink {
  std::string character_id;
  std::string role;        // origin | encounter | residence | "" (renders as "?")
  std::string confidence;  // overseer | doc | inferred | open
  SourceRef source;
};

struct CharacterRegionLink {
  std::string region_id;
  std::string role;        // origin | encounter | residence | "" (renders as "?")
  std::string confidence;  // overseer | doc | inferred | open
  SourceRef source;
};

struct AtlasBuilding {
  std::string id;
  std::string title;
  std::string kind;  // academy | courtyard | hall | ... | "" (renders as "?")
  double world_u = 0.0;
  double world_v = 0.0;
  bool has_uv = false;
  std::string placement_confidence;  // overseer | doc | inferred | open
  std::string coord_confidence;      // overseer_reviewed | drafted | unknown
  SourceRef source;
};

struct AtlasRegion {
  std::string id;
  std::string title;
  std::string description;
  double world_u = 0.0;
  double world_v = 0.0;
  bool has_uv = false;
  std::string placement_confidence;  // overseer | doc | inferred | open
  std::string coord_confidence;      // overseer_reviewed | drafted | unknown
  SourceRef source;
  std::vector<std::string> aliases;
  std::vector<RegionCharacterLink> characters;
  std::vector<AtlasBuilding> buildings;
};

struct FoundBuilding {
  const AtlasRegion* region = nullptr;
  const AtlasBuilding* building = nullptr;
};

struct AtlasPortrait {
  bool available = false;
  std::string path;       // Repo-relative concept still path when known
  std::string tier;       // "" when unknown/null (treated as above-T0 under safe=1), else "T0"|"T1"|"T2"
  std::string url_full;   // e.g. "/lore/portrait/<id>?size=full&safe=0"
  std::string url_thumb;  // e.g. "/lore/portrait/<id>?size=thumb&safe=0"
  SourceRef source;
};

enum class PortraitVisualState {
  NormalT0,
  NormalHigherTier,
  SafeMasked,
  Missing,
};

struct AtlasCharacter {
  std::string id;
  std::string name;
  std::string kind;  // playable | boss | elite | figure | anonymous
  int squad = 0;     // 0 = none/null, 1 = Squad 1, 2 = Squad 2
  std::string confidence;
  std::vector<std::string> aliases;
  SourceRef brief;
  SourceRef lore;
  SourceRef squad_source;
  AtlasPortrait portrait;  // Additive U1 (#273) portrait contract; defaults unavailable.
  std::vector<CharacterRegionLink> links;
};

struct AtlasFaction {
  std::string id;
  std::string name;
  std::string confidence;
  std::vector<std::string> members;
  SourceRef source;
};

struct AtlasGraphNode {
  std::string id;
  std::string display;
  std::string mermaid_id;
  std::string kind;
  std::string subgraph;
  int line = 0;
};

struct AtlasGraphEdge {
  std::string id;
  std::string key;
  std::string from;
  std::string to;
  std::string label;
  std::string style;  // solid | dashed | undirected | bidirectional
  SourceRef source;
};

struct AtlasGraphSubgraph {
  std::string id;
  std::string label;
  std::vector<std::string> members;
};

// Retired fiction entry from /lore/index `retired_names` (#305, #320).
// Stored separately from live aliases so retired names NEVER resolve as live aliases.
struct AtlasRetiredName {
  std::string name;       // e.g. "Lady Séraphine", "Starlit Weaver-Duelist"
  std::string former_of;  // Canonical id of the current entity (e.g. "aster", "charlotte")
  SourceRef source;       // Citation to lore_bible §1 rule 5
};

struct AtlasIndex {
  int index_version = 0;
  AtlasPlate plate;
  std::vector<AtlasRegion> regions;
  std::vector<AtlasCharacter> characters;
  std::vector<AtlasFaction> factions;
  std::vector<AtlasRetiredName> retired_names;
  std::string graph_source_anchor;
  std::vector<AtlasGraphNode> graph_nodes;
  std::vector<AtlasGraphEdge> graph_edges;
  std::vector<AtlasGraphSubgraph> graph_subgraphs;
  std::string raw_json;

  bool empty() const {
    return regions.empty() && characters.empty() && factions.empty() && graph_nodes.empty();
  }
};

enum class AtlasViewMode { Map, Graph };

struct AtlasRoute {
  AtlasViewMode view = AtlasViewMode::Map;
  bool has_view_mode = false;
  std::string saved_view_name;  // Non-empty for `#/atlas?view=<name>` (not reserved "map"/"graph")
  std::string pin_id;
  std::string who_id;
};

struct ResolvedSourcePath {
  bool ok = false;
  bool exists = false;
  std::filesystem::path absolute_path;
  std::string reason;
};

struct OpenGapItem {
  std::string target_kind;  // "pin" | "who"
  std::string target_id;
  std::string title;
  std::string reason;
};

// Parses `/lore/index` v0 JSON (or fallback `world_map.json` with `"pins"`).
bool parse_lore_index_json(std::string_view json_text, AtlasIndex& out,
                           std::string* error_out = nullptr);

// Parses a plain-text source string (e.g. "docs/design/characters/boss_1_brief.md (stage-1)")
// extracting a repo-relative file path when present without mutating raw_text.
SourceRef parse_source_string(std::string_view raw);

// Case-insensitive lookup by id, title/name, or alias.
const AtlasRegion* find_region(const AtlasIndex& idx, std::string_view id_or_alias);
FoundBuilding find_building(const AtlasIndex& idx, std::string_view building_id_or_title,
                            std::string_view region_id_hint = {});
const AtlasCharacter* find_character(const AtlasIndex& idx, std::string_view id_or_alias);
const AtlasFaction* find_faction(const AtlasIndex& idx, std::string_view id_or_alias);
const AtlasGraphNode* find_graph_node(const AtlasIndex& idx, std::string_view id_or_mermaid);

// Confidence & display helpers (Roadmap Rules 3 & 5).
bool is_region_undecided(const AtlasRegion& region);
bool is_character_undecided(const AtlasCharacter& ch);
std::string display_role(std::string_view role);
std::string display_confidence(std::string_view confidence);
std::string display_coord_confidence(std::string_view coord_confidence);
std::string format_source_summary(const SourceRef& ref);

// Display-only stripping of raw markdown emphasis tokens (e.g. "**Name:** **Thalassa**")
// without modifying any source markdown file (Roadmap Rule 1).
std::string clean_lore_prose_for_display(std::string_view raw);

// U1/U3 portrait helpers (Roadmap Rules 5 & 7).
bool is_portrait_provably_t0(const AtlasPortrait& portrait);
PortraitVisualState portrait_visual_state(const AtlasPortrait& portrait, bool safe_share);
std::string portrait_request_path(const AtlasCharacter& ch, std::string_view size, bool safe_share);
std::string portrait_tier_badge(const AtlasPortrait& portrait, bool safe_share);
std::string character_initials(std::string_view display_name);

// Repo-relative path to Overseer Cross's picked pin medallion when one exists for a region.
std::string picked_pin_medallion_rel_path(std::string_view region_id);

// Collects undecided regions, untyped links, open mysteries, and missing portraits for
// the right-drawer "Open Gaps" tab (never invents canon).
std::vector<OpenGapItem> collect_open_gaps(const AtlasIndex& idx);

// True when a label/note describes mechanics/GDD details (e.g. "[H]", pair-gate, card cost)
// that belong behind the "Show GDD / Mechanics" toggle (default OFF, Roadmap Rule 4).
bool is_mechanics_text(std::string_view text);

// The label with its mechanics clauses removed, for the default (GDD off) view.
// "Sterile field gate; romance optional" -> "", "mentor, then stage-1 boss" -> "mentor".
std::string lore_label(std::string_view text);

// Returns the Causeway Island cluster members in canonical order:
// The Iron Conservatory, The Quicksilver Gallery, The Annex.
std::vector<const AtlasRegion*> causeway_cluster_members(const AtlasIndex& idx);
bool is_causeway_member_id(std::string_view region_id);

// Cross-reference lookups.
std::vector<CharacterRegionLink> regions_for_character(const AtlasIndex& idx,
                                                       std::string_view character_id);
std::vector<const AtlasGraphEdge*> edges_for_entity(const AtlasIndex& idx,
                                                    std::string_view entity_id);
std::vector<const AtlasFaction*> factions_for_character(const AtlasIndex& idx,
                                                        std::string_view character_id);

// Deep-link parsing and formatting (#/atlas?pin=<id>, #/atlas?who=<id>, &view=graph).
AtlasRoute parse_atlas_route(const rp::dashboard::NavigationRequest& req);
std::string format_atlas_pin_uri(std::string_view pin_id,
                                 AtlasViewMode view = AtlasViewMode::Map);
std::string format_atlas_character_uri(std::string_view who_id,
                                       AtlasViewMode view = AtlasViewMode::Map);

// Resolves a cited source file strictly inside repo_root (rejecting "..", absolute paths,
// and box-only "/workspace/..." paths).
ResolvedSourcePath resolve_source_path(const std::filesystem::path& repo_root,
                                       std::string_view relative_file);

// Read-only line locator used strictly when the user clicks "Open source" so the
// viewer scrolls to the cited quote or anchor heading when `line == 0`.
int locate_source_line(const std::filesystem::path& file_path, const SourceRef& ref);

// Formats a user-facing error message from HTTP status + body/transport error.
std::string format_lore_fetch_error(int http_status, std::string_view transport_error,
                                    std::string_view raw_body);

}  // namespace rp::dashboard::atlas_shell
