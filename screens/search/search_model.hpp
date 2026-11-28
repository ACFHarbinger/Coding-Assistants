// Qt-free core for the native dashboard Search screen (#229).
// Ports the data handling of dashboard/src/screens/Search.tsx and its
// QueryBuilder: the tag query draft, the /catalog/search payload + response,
// the /pipeline/query/preview payload + response, and the /session role.
#pragma once

#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::search {

struct TagQueryDraft {
  std::vector<std::string> include;
  std::vector<std::vector<std::string>> include_or;
  std::vector<std::string> exclude;
  std::optional<int> min_site_score;
  std::string rating;
  std::string source;
  std::string artist;
};

TagQueryDraft empty_query_draft();

// (De)serialization for the local presets store (web: localStorage).
std::string query_draft_to_json(const TagQueryDraft& draft);
bool query_draft_from_json(const std::string& body, TagQueryDraft& out);

// Web input normalization: trim, then underscores become spaces.
std::string normalize_tag_input(const std::string& raw);

std::string build_search_payload(const std::string& source, const TagQueryDraft& draft, int limit);
std::string build_preview_payload(const std::string& source, const TagQueryDraft& draft,
                                  const std::string& role);

struct SearchHit {
  std::string image_id;
  std::string sha256_prefix;
  std::vector<std::string> tags;
};

struct SearchResponse {
  std::vector<SearchHit> hits;
  std::string cursor;
  long long total_estimate = 0;
};

bool parse_search_response(const std::string& body, SearchResponse& out);

struct LockedChip {
  std::string tag;
  std::string badge;
  bool locked = false;
  std::string reason;
  bool removable = false;
};

struct ClientSideClause {
  std::string text;
  std::string badge;
  bool locked = false;
  std::string kind;
};

struct CompiledQuery {
  std::string source;
  std::string sent;
  std::vector<std::string> sent_native_parts;
  std::vector<ClientSideClause> client_side;
  std::vector<std::string> post_download_checks;
  bool count_upper_bound_only = false;
  int tag_slots = 0;
};

struct EffectiveQuery {
  std::vector<std::string> effective_exclude_tags;
  std::vector<std::string> effective_include_tags;
  std::vector<LockedChip> locked_excludes;
  std::vector<LockedChip> locked_includes;
};

struct DropStat {
  std::string reason;
  long long count = 0;
};

struct PreviewResponse {
  bool preview_scope_catalog = false;
  EffectiveQuery effective;
  CompiledQuery compiled;
  long long preview_count = 0;
  std::vector<DropStat> drop_stats;
};

bool parse_preview_response(const std::string& body, PreviewResponse& out);

// /session role; "partner" only on an explicit {"role": "partner"}, else
// "overseer" (the web screen defaults to overseer on any failure).
std::string parse_session_role(const std::string& body);

}  // namespace rp::dashboard::search
