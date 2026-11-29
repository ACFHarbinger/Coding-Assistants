#include "dashboard/screens/atlas/shell/atlas_decisions_model.hpp"

#include <algorithm>
#include <cctype>
#include <map>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_shell {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

bool contains_ci(std::string_view haystack, std::string_view needle_lower) {
  if (needle_lower.empty()) return true;
  return to_lower(haystack).find(needle_lower) != std::string::npos;
}

bool contains_whole_word_ci(std::string_view haystack, std::string_view word_lower) {
  if (word_lower.empty()) return false;
  const std::string low = to_lower(haystack);
  size_t pos = 0;
  while ((pos = low.find(word_lower, pos)) != std::string::npos) {
    const bool left_ok =
        pos == 0 || !std::isalnum(static_cast<unsigned char>(low[pos - 1]));
    const size_t end = pos + word_lower.size();
    const bool right_ok =
        end >= low.size() || !std::isalnum(static_cast<unsigned char>(low[end]));
    if (left_ok && right_ok) return true;
    pos = end;
  }
  return false;
}

bool detect_retired_mention(const LoreDecision& d) {
  const std::string& sample = d.text.empty() ? d.quote : d.text;
  if (contains_whole_word_ci(sample, "retired")) return true;
  if (contains_ci(sample, "formerly ") && contains_ci(sample, "replaces")) return true;
  return false;
}

}  // namespace

std::string LoreDecision::source_key() const {
  if (file.empty()) return {};
  return line > 0 ? (file + ":" + std::to_string(line)) : file;
}

int LoreDecisionsLedger::dated_count() const {
  int n = 0;
  for (const auto& d : decisions) {
    if (d.date.has_value()) ++n;
  }
  return n;
}

int LoreDecisionsLedger::canon_rule_count() const {
  int n = 0;
  for (const auto& d : decisions) {
    if (!d.date.has_value()) ++n;
  }
  return n;
}

int LoreDecisionsLedger::superseded_count() const {
  int n = 0;
  for (const auto& d : decisions) {
    if (d.is_superseded()) ++n;
  }
  return n;
}

bool is_valid_decision_iso_date(std::string_view raw) {
  const std::string s = trim(raw);
  if (s.size() != 10) return false;
  if (s[4] != '-' || s[7] != '-') return false;
  for (size_t i : {0u, 1u, 2u, 3u, 5u, 6u, 8u, 9u}) {
    if (!std::isdigit(static_cast<unsigned char>(s[i]))) return false;
  }
  const int month = (s[5] - '0') * 10 + (s[6] - '0');
  const int day = (s[8] - '0') * 10 + (s[9] - '0');
  return month >= 1 && month <= 12 && day >= 1 && day <= 31;
}

bool parse_lore_decisions_json(std::string_view json_text, LoreDecisionsLedger& out,
                               std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore decisions root must be a JSON object";
    return false;
  }
  const JsonValue* arr = root.get("decisions");
  if (!arr || !arr->is_array()) {
    if (error_out) *error_out = "lore decisions payload missing 'decisions' array";
    return false;
  }

  LoreDecisionsLedger parsed;
  parsed.reported_count = root.int_or("count", static_cast<int>(arr->as_array()->size()));

  for (const auto& item : *arr->as_array()) {
    if (!item.is_object()) continue;
    LoreDecision d;
    if (const JsonValue* dv = item.get("date"); dv && dv->is_string()) {
      const std::string ds = trim(dv->as_string());
      if (!ds.empty()) d.date = ds;
    }
    d.text = trim(item.str_or("text"));
    d.quote = trim(item.str_or("quote"));
    if (d.text.empty()) d.text = d.quote;
    d.file = trim(item.str_or("file"));
    d.anchor = trim(item.str_or("anchor"));
    d.line = item.int_or("line", 0);

    if (const JsonValue* eids = item.get("entity_ids"); eids && eids->is_array()) {
      for (const auto& ev : *eids->as_array()) {
        if (!ev.is_string()) continue;
        const std::string id = trim(ev.as_string());
        if (!id.empty() &&
            std::find(d.entity_ids.begin(), d.entity_ids.end(), id) == d.entity_ids.end()) {
          d.entity_ids.push_back(id);
        }
      }
    }

    if (const JsonValue* sups = item.get("supersedes"); sups && sups->is_array()) {
      for (const auto& sv : *sups->as_array()) {
        if (!sv.is_string()) continue;
        const std::string ref = trim(sv.as_string());
        if (!ref.empty() &&
            std::find(d.supersedes.begin(), d.supersedes.end(), ref) == d.supersedes.end()) {
          d.supersedes.push_back(ref);
        }
      }
    }

    d.mentions_retired = detect_retired_mention(d);
    if (!d.file.empty() || !d.text.empty()) {
      parsed.decisions.push_back(std::move(d));
    }
  }

  // Build reverse index: if decision B lists A's source_key in B.supersedes,
  // mark A.superseded_by with B's source_key.
  std::map<std::string, std::vector<std::string>> reverse_sup;
  for (const auto& d : parsed.decisions) {
    const std::string src = d.source_key();
    if (src.empty()) continue;
    for (const auto& target : d.supersedes) {
      if (target == src) continue;
      auto& vec = reverse_sup[target];
      if (std::find(vec.begin(), vec.end(), src) == vec.end()) {
        vec.push_back(src);
      }
    }
  }
  for (auto& d : parsed.decisions) {
    const auto it = reverse_sup.find(d.source_key());
    if (it != reverse_sup.end()) {
      d.superseded_by = it->second;
      std::sort(d.superseded_by.begin(), d.superseded_by.end());
    }
  }

  // Sort newest first: dated entries descending by ISO date, undated §1 rules last,
  // deterministic tie-break by (file, line).
  std::sort(parsed.decisions.begin(), parsed.decisions.end(),
            [](const LoreDecision& a, const LoreDecision& b) {
              const bool a_dated = a.date.has_value();
              const bool b_dated = b.date.has_value();
              if (a_dated != b_dated) return a_dated;
              if (a_dated && b_dated && *a.date != *b.date) {
                return *a.date > *b.date;
              }
              if (a.file != b.file) return a.file < b.file;
              return a.line < b.line;
            });

  out = std::move(parsed);
  return true;
}

bool has_active_decision_filters(const DecisionsFilterOptions& opts) {
  return !trim(opts.entity_id).empty() || is_valid_decision_iso_date(opts.date_from) ||
         is_valid_decision_iso_date(opts.date_to) || opts.canon_rules_only;
}

std::vector<LoreDecision> filter_lore_decisions(const LoreDecisionsLedger& ledger,
                                                const DecisionsFilterOptions& opts) {
  const std::string want_entity = to_lower(trim(opts.entity_id));
  const std::string from = trim(opts.date_from);
  const std::string to = trim(opts.date_to);
  const bool has_from = is_valid_decision_iso_date(from);
  const bool has_to = is_valid_decision_iso_date(to);
  const std::string q_low = to_lower(trim(opts.search_query));

  std::vector<LoreDecision> out;
  out.reserve(ledger.decisions.size());

  for (const auto& d : ledger.decisions) {
    if (opts.canon_rules_only) {
      if (d.date.has_value()) continue;
    } else if (has_from || has_to) {
      if (!d.date.has_value()) continue;
      const std::string& ds = *d.date;
      if (has_from && ds.compare(0, 10, from) < 0) continue;
      if (has_to && ds.compare(0, 10, to) > 0) continue;
    }

    if (!want_entity.empty()) {
      bool matched = false;
      for (const auto& eid : d.entity_ids) {
        if (to_lower(eid) == want_entity) {
          matched = true;
          break;
        }
      }
      if (!matched) continue;
    }

    if (!q_low.empty()) {
      bool matched = contains_ci(d.text, q_low) || contains_ci(d.quote, q_low) ||
                     contains_ci(d.file, q_low) || contains_ci(d.anchor, q_low) ||
                     (d.date.has_value() && contains_ci(*d.date, q_low));
      if (!matched) {
        for (const auto& eid : d.entity_ids) {
          if (contains_ci(eid, q_low)) {
            matched = true;
            break;
          }
        }
      }
      if (!matched) continue;
    }

    out.push_back(d);
  }

  return out;
}

bool parse_decision_source_ref(std::string_view ref, std::string& file_out, int& line_out) {
  const std::string s = trim(ref);
  const size_t colon = s.rfind(':');
  if (colon == std::string::npos || colon == 0 || colon + 1 >= s.size()) return false;
  const std::string line_part = s.substr(colon + 1);
  for (unsigned char c : line_part) {
    if (!std::isdigit(c)) return false;
  }
  int ln = 0;
  for (char c : line_part) {
    ln = ln * 10 + (c - '0');
    if (ln > 10000000) return false;
  }
  if (ln <= 0) return false;
  file_out = s.substr(0, colon);
  line_out = ln;
  return true;
}

std::string format_decision_excerpt(std::string_view text, size_t max_chars) {
  const std::string s = trim(text);
  if (max_chars == 0 || s.size() <= max_chars) return s;
  size_t cut = max_chars;
  // Back up if we landed in the middle of a UTF-8 continuation byte (10xxxxxx).
  while (cut > 0 && (static_cast<unsigned char>(s[cut]) & 0xC0u) == 0x80u) {
    --cut;
  }
  // Prefer breaking cleanly on whitespace near the end of the window.
  const size_t space = s.rfind(' ', cut);
  if (space != std::string::npos && space + 32 >= cut) {
    cut = space;
  }
  return trim(std::string_view(s).substr(0, cut)) + "…";
}

std::string format_decision_source_short(std::string_view file, int line) {
  const std::string s = trim(file);
  if (s.empty()) return "?";
  const size_t slash = s.rfind('/');
  const std::string base = slash == std::string::npos ? s : s.substr(slash + 1);
  return line > 0 ? (base + ":" + std::to_string(line)) : base;
}

std::string format_decisions_fetch_error(int http_status, std::string_view transport_error,
                                         std::string_view response_body) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable while fetching /lore/decisions";
    if (!transport_error.empty()) msg += " (" + std::string(transport_error) + ")";
    return msg + ".";
  }
  std::string detail;
  if (!response_body.empty()) {
    JsonValue body;
    std::string parse_err;
    if (JsonParser(response_body).parse(body, &parse_err) && body.is_object()) {
      detail = body.str_or("error");
    }
  }
  if (http_status == 404) {
    std::string msg = "Decisions endpoint not found (HTTP 404)";
    if (!detail.empty()) {
      msg += ": " + detail;
    } else {
      msg += " — ensure the control server includes GET /lore/decisions (#321).";
    }
    return msg;
  }
  std::string msg = "Lore decisions request failed (HTTP " + std::to_string(http_status) + ")";
  if (!detail.empty()) {
    msg += ": " + detail;
  } else if (!transport_error.empty()) {
    msg += ": " + std::string(transport_error);
  }
  return msg;
}

}  // namespace rp::dashboard::atlas_shell
