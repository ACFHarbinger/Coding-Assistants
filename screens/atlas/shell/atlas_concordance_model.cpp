#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"

#include <algorithm>
#include <cctype>
#include <map>

#include "dashboard/screens/atlas/common/atlas_json.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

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

std::string normalize_group_hint(std::string_view hint) {
  const std::string g = to_lower(trim(hint));
  if (g == "character" || g == "characters") return "characters";
  if (g == "region" || g == "regions" || g == "pin") return "regions";
  if (g == "faction" || g == "factions") return "factions";
  if (g == "building" || g == "buildings") return "buildings";
  return g;
}

std::vector<std::string> parse_string_array(const JsonValue* val) {
  std::vector<std::string> out;
  if (!val || !val->is_array()) return out;
  for (const auto& item : *val->as_array()) {
    if (item.is_string() && !item.as_string().empty()) {
      out.push_back(item.as_string());
    }
  }
  return out;
}

bool contains_id_ci(const std::vector<std::string>& ids, std::string_view lower_needle) {
  for (const auto& id : ids) {
    if (to_lower(trim(id)) == lower_needle) return true;
  }
  return false;
}

std::string collapse_single_line(std::string_view raw) {
  std::string out;
  out.reserve(raw.size());
  bool prev_space = true;
  for (unsigned char c : raw) {
    if (c == '\r' || c == '\n' || c == '\t' || c == ' ') {
      if (!prev_space) {
        out.push_back(' ');
        prev_space = true;
      }
    } else {
      out.push_back(static_cast<char>(c));
      prev_space = false;
    }
  }
  while (!out.empty() && out.back() == ' ') out.pop_back();
  return out;
}

// Advances backwards/forwards to a valid UTF-8 codepoint boundary so slicing never splits a multibyte char.
size_t utf8_floor_boundary(std::string_view s, size_t idx) {
  if (idx >= s.size()) return s.size();
  while (idx > 0 && (static_cast<unsigned char>(s[idx]) & 0xC0u) == 0x80u) {
    --idx;
  }
  return idx;
}

size_t utf8_ceil_boundary(std::string_view s, size_t idx) {
  if (idx >= s.size()) return s.size();
  while (idx < s.size() && (static_cast<unsigned char>(s[idx]) & 0xC0u) == 0x80u) {
    ++idx;
  }
  return idx;
}

// Strips inline markdown link syntax `[label](url)` -> `label` for cleaner one-line display.
std::string strip_markdown_links(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  size_t i = 0;
  while (i < text.size()) {
    if (text[i] == '[') {
      const size_t close_br = text.find(']', i + 1);
      if (close_br != std::string_view::npos && close_br + 1 < text.size() &&
          text[close_br + 1] == '(') {
        const size_t close_par = text.find(')', close_br + 2);
        if (close_par != std::string_view::npos) {
          out.append(text.substr(i + 1, close_br - (i + 1)));
          i = close_par + 1;
          continue;
        }
      }
    }
    out.push_back(text[i]);
    ++i;
  }
  return out;
}

}  // namespace

const ConcordanceEntity* LoreConcordance::find_entity(std::string_view id,
                                                      std::string_view group_hint) const {
  if (id.empty()) return nullptr;
  const std::string needle = to_lower(trim(id));
  const std::string gneedle = normalize_group_hint(group_hint);

  const ConcordanceEntity* fallback = nullptr;
  for (const auto& e : entities) {
    if (to_lower(trim(e.id)) != needle) continue;
    if (gneedle.empty() || normalize_group_hint(e.group) == gneedle) return &e;
    if (!fallback) fallback = &e;
  }
  return fallback;
}

bool parse_lore_concordance_json(std::string_view json_text, LoreConcordance& out,
                                 std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore concordance root must be a JSON object";
    return false;
  }

  const auto* ents = root.get("entities");
  if (!ents || !ents->is_array()) {
    if (error_out) *error_out = "lore concordance payload missing 'entities' array";
    return false;
  }
  const auto* fnds = root.get("findings");
  if (!fnds || !fnds->is_array()) {
    if (error_out) *error_out = "lore concordance payload missing 'findings' array";
    return false;
  }

  LoreConcordance parsed;
  parsed.entities.reserve(ents->as_array()->size());
  for (const auto& item : *ents->as_array()) {
    if (!item.is_object()) continue;
    ConcordanceEntity ent;
    ent.id = item.str_or("id");
    ent.name = item.str_or("name");
    ent.group = item.str_or("group");
    ent.aliases = parse_string_array(item.get("aliases"));
    if (const auto* occs = item.get("occurrences"); occs && occs->is_array()) {
      ent.occurrences.reserve(occs->as_array()->size());
      for (const auto& ov : *occs->as_array()) {
        if (!ov.is_object()) continue;
        ConcordanceOccurrence occ;
        occ.file = ov.str_or("file");
        occ.anchor = ov.str_or("anchor");
        occ.line = ov.int_or("line", 0);
        occ.context = ov.str_or("context");
        occ.text = ov.str_or("text");
        if (!occ.file.empty()) {
          ent.occurrences.push_back(std::move(occ));
        }
      }
    }
    if (!ent.id.empty()) {
      parsed.entities.push_back(std::move(ent));
    }
  }

  parsed.findings.reserve(fnds->as_array()->size());
  for (const auto& item : *fnds->as_array()) {
    if (!item.is_object()) continue;
    ConcordanceFinding f;
    f.kind = item.str_or("kind");
    f.file = item.str_or("file");
    f.anchor = item.str_or("anchor");
    f.line = item.int_or("line", 0);
    f.context = item.str_or("context");
    f.text = item.str_or("text");
    f.entity_ids = parse_string_array(item.get("entity_ids"));
    f.label_ids = parse_string_array(item.get("label_ids"));
    if (!f.file.empty() && !f.kind.empty()) {
      parsed.findings.push_back(std::move(f));
    }
  }

  out = std::move(parsed);
  return true;
}

ConcordanceEntityMentions collect_entity_mentions(const LoreConcordance& report,
                                                  std::string_view entity_id,
                                                  std::string_view group_hint) {
  ConcordanceEntityMentions result;
  result.entity_id = trim(entity_id);
  if (result.entity_id.empty()) return result;

  const std::string lower_id = to_lower(result.entity_id);
  if (const auto* ent = report.find_entity(result.entity_id, group_hint)) {
    result.entity_found = true;
    result.entity_id = ent->id;
    result.entity_name = ent->name;
    result.group = ent->group;
    result.total_occurrences = ent->occurrences.size();

    std::map<std::string, std::vector<ConcordanceOccurrence>> by_file;
    for (const auto& occ : ent->occurrences) {
      by_file[occ.file].push_back(occ);
    }
    result.file_groups.reserve(by_file.size());
    for (auto& [file, rows] : by_file) {
      std::stable_sort(rows.begin(), rows.end(),
                       [](const ConcordanceOccurrence& a, const ConcordanceOccurrence& b) {
                         return a.line < b.line;
                       });
      ConcordanceFileGroup fg;
      fg.file = file;
      fg.occurrences = std::move(rows);
      result.file_groups.push_back(std::move(fg));
    }
  }

  for (const auto& f : report.findings) {
    if (!contains_id_ci(f.entity_ids, lower_id) && !contains_id_ci(f.label_ids, lower_id)) {
      continue;
    }
    if (f.kind == "near_miss") {
      result.near_miss_findings.push_back(f);
    } else {
      result.other_findings.push_back(f);
    }
  }

  auto sort_findings = [](std::vector<ConcordanceFinding>& vec) {
    std::stable_sort(vec.begin(), vec.end(),
                     [](const ConcordanceFinding& a, const ConcordanceFinding& b) {
                       if (a.file != b.file) return a.file < b.file;
                       return a.line < b.line;
                     });
  };
  sort_findings(result.near_miss_findings);
  sort_findings(result.other_findings);
  return result;
}

std::string format_mentions_context_snippet(std::string_view raw_context,
                                            std::string_view match_text, size_t max_chars) {
  std::string cleaned =
      collapse_single_line(clean_lore_prose_for_display(strip_markdown_links(raw_context)));
  if (cleaned.empty()) return "?";
  if (max_chars < 24 || cleaned.size() <= max_chars) return cleaned;

  size_t match_pos = std::string::npos;
  if (!match_text.empty()) {
    const std::string lc = to_lower(cleaned);
    const std::string lm = to_lower(trim(match_text));
    if (!lm.empty()) match_pos = lc.find(lm);
  }

  size_t start = 0;
  if (match_pos != std::string::npos && match_pos > max_chars / 3) {
    start = match_pos - max_chars / 3;
    if (start + max_chars > cleaned.size()) {
      start = cleaned.size() > max_chars ? cleaned.size() - max_chars : 0;
    }
    start = utf8_ceil_boundary(cleaned, start);
    // Advance to next word boundary when possible so we don't start mid-word.
    const size_t sp = cleaned.find(' ', start);
    if (sp != std::string::npos && sp < match_pos && sp - start <= 14) {
      start = sp + 1;
    }
  }

  size_t end = std::min(cleaned.size(), start + max_chars);
  end = utf8_floor_boundary(cleaned, end);
  if (end < cleaned.size()) {
    const size_t last_sp = cleaned.rfind(' ', end);
    if (last_sp != std::string::npos && last_sp > start + max_chars / 2) {
      end = last_sp;
    }
  }

  std::string snippet;
  if (start > 0) snippet += "…";
  snippet.append(cleaned.substr(start, end - start));
  if (end < cleaned.size()) snippet += "…";
  return snippet;
}

std::string format_mentions_header(size_t occurrence_count, size_t warning_count, bool expanded,
                                   bool loading, bool has_error) {
  const std::string chevron = expanded ? "▾ " : "▸ ";
  if (loading) return chevron + "Mentions (…)";
  if (has_error) return chevron + "Mentions (!)";
  std::string hdr = chevron + "Mentions (" + std::to_string(occurrence_count) + ")";
  if (warning_count == 1) {
    hdr += " · 1 warning";
  } else if (warning_count > 1) {
    hdr += " · " + std::to_string(warning_count) + " warnings";
  }
  return hdr;
}

std::string format_concordance_fetch_error(int http_status, std::string_view transport_error,
                                           std::string_view response_body) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable for /lore/concordance";
    if (!transport_error.empty()) {
      msg += " (" + trim(transport_error) + ")";
    }
    msg += ". Start the control server or click Retry.";
    return msg;
  }

  std::string detail;
  if (!response_body.empty()) {
    JsonValue parsed;
    JsonParser parser(response_body);
    if (parser.parse(parsed, nullptr) && parsed.is_object()) {
      detail = parsed.str_or("error");
      if (detail.empty()) detail = parsed.str_or("detail");
    }
    if (detail.empty()) {
      detail = trim(response_body);
      if (detail.size() > 140) detail = detail.substr(0, 140) + "…";
    }
  }
  std::string msg = "HTTP " + std::to_string(http_status) + " from /lore/concordance";
  if (!detail.empty()) msg += ": " + detail;
  return msg;
}

std::string concordance_file_basename(std::string_view rel_path) {
  const size_t slash = rel_path.find_last_of("/\\");
  if (slash == std::string_view::npos) return std::string(rel_path);
  return std::string(rel_path.substr(slash + 1));
}

}  // namespace rp::dashboard::atlas_shell
