#include "dashboard/screens/atlas/shell/atlas_retired_names_model.hpp"

#include <algorithm>
#include <cctype>
#include <map>
#include <utility>

namespace rp::dashboard::atlas_shell {
namespace {

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

// Resolves a canonical entity id (`former_of`) to its live display name & kind.
// Strictly matches live entity IDs only (never resolves retired names as aliases).
void resolve_current_entity(const AtlasIndex& index,
                            std::string_view entity_id,
                            std::string& name_out,
                            std::string& kind_out) {
  name_out.clear();
  kind_out.clear();
  if (entity_id.empty()) return;
  for (const auto& ch : index.characters) {
    if (ch.id == entity_id) {
      name_out = ch.name.empty() ? ch.id : ch.name;
      kind_out = "character";
      return;
    }
  }
  for (const auto& r : index.regions) {
    if (r.id == entity_id) {
      name_out = r.title.empty() ? r.id : r.title;
      kind_out = "region";
      return;
    }
  }
  for (const auto& f : index.factions) {
    if (f.id == entity_id) {
      name_out = f.name.empty() ? f.id : f.name;
      kind_out = "faction";
      return;
    }
  }
  // Fallback: unknown id (never invent canon).
  name_out = std::string(entity_id);
}

// Extracts an explicit possessive subject from the rule quote when present:
// e.g. "Boss 2's Lady Séraphine / Quicksilver Mirror" -> "Boss 2"
//      "Charlotte's \"Starlit Weaver-Duelist\"" -> "Charlotte"
std::string extract_quote_possessive_subject(std::string_view raw_quote) {
  const std::string q = trim(clean_lore_prose_for_display(raw_quote));
  if (q.empty()) return {};
  // Check both ASCII apostrophe `'s ` and UTF-8 right single quotation mark `\xE2\x80\x99s `.
  size_t pos = q.find("'s ");
  if (pos == std::string::npos) {
    pos = q.find("\xE2\x80\x99s ");
  }
  if (pos == std::string::npos || pos == 0 || pos > 40) return {};
  const std::string subj = trim(std::string_view(q).substr(0, pos));
  // Guard against punctuation-heavy or multi-clause fragments.
  if (subj.empty() || subj.find(':') != std::string::npos || subj.find('.') != std::string::npos) {
    return {};
  }
  return subj;
}

std::string format_was_clause(const AtlasRetiredName& entry) {
  const std::string subj = extract_quote_possessive_subject(entry.source.quote);
  if (!subj.empty()) {
    return "was " + subj + "'s name";
  }
  return "former name";
}

RetiredSearchHit make_search_hit(const AtlasIndex& index, const AtlasRetiredName& entry) {
  RetiredSearchHit hit;
  hit.retired_name = entry.name;
  hit.former_of_id = entry.former_of;
  resolve_current_entity(index, entry.former_of, hit.current_entity_name, hit.current_entity_kind);

  const std::string target = hit.current_entity_name.empty() ? "?" : hit.current_entity_name;
  const std::string was = format_was_clause(entry);
  hit.subtitle = format_retired_search_subtitle(entry, target);
  hit.directory_label = "Retired · " + entry.name + "  (" + hit.subtitle + ")";
  hit.command_label = "Retired: " + entry.name + " (" + was + " \xE2\x86\x92 " + target + ")";
  hit.command_keywords = "atlas retired former fiction " + entry.name + " " +
                         fold_retired_search_text(entry.name) + " " + was + " " + target + " " +
                         entry.former_of;
  return hit;
}

}  // namespace

std::string fold_retired_search_text(std::string_view raw) {
  std::string out;
  out.reserve(raw.size());
  for (size_t i = 0; i < raw.size(); ++i) {
    const unsigned char c = static_cast<unsigned char>(raw[i]);
    if (c < 0x80u) {
      out.push_back(static_cast<char>(std::tolower(c)));
      continue;
    }
    // UTF-8 Latin-1 Supplement (U+00C0..U+00FF): two-byte sequences starting with 0xC3.
    if (c == 0xC3u && i + 1 < raw.size()) {
      const unsigned char c2 = static_cast<unsigned char>(raw[++i]);
      switch (c2) {
        case 0x80: case 0x81: case 0x82: case 0x83: case 0x84: case 0x85:
        case 0xA0: case 0xA1: case 0xA2: case 0xA3: case 0xA4: case 0xA5:
          out.push_back('a');
          break;
        case 0x87: case 0xA7:
          out.push_back('c');
          break;
        case 0x88: case 0x89: case 0x8A: case 0x8B:
        case 0xA8: case 0xA9: case 0xAA: case 0xAB:
          out.push_back('e');
          break;
        case 0x8C: case 0x8D: case 0x8E: case 0x8F:
        case 0xAC: case 0xAD: case 0xAE: case 0xAF:
          out.push_back('i');
          break;
        case 0x91: case 0xB1:
          out.push_back('n');
          break;
        case 0x92: case 0x93: case 0x94: case 0x95: case 0x96:
        case 0xB2: case 0xB3: case 0xB4: case 0xB5: case 0xB6:
          out.push_back('o');
          break;
        case 0x99: case 0x9A: case 0x9B: case 0x9C:
        case 0xB9: case 0xBA: case 0xBB: case 0xBC:
          out.push_back('u');
          break;
        case 0x9D: case 0xBD: case 0xBF:
          out.push_back('y');
          break;
        default:
          out.push_back(static_cast<char>(c));
          out.push_back(static_cast<char>(c2));
          break;
      }
      continue;
    }
    out.push_back(static_cast<char>(c));
  }
  return out;
}

std::string retired_name_slug(std::string_view retired_name) {
  const std::string folded = fold_retired_search_text(retired_name);
  std::string out;
  out.reserve(folded.size());
  bool prev_under = false;
  for (unsigned char c : folded) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(c));
      prev_under = false;
    } else if (!out.empty() && !prev_under) {
      out.push_back('_');
      prev_under = true;
    }
  }
  while (!out.empty() && out.back() == '_') out.pop_back();
  return out.empty() ? "retired" : out;
}

std::string format_retired_search_subtitle(const AtlasRetiredName& entry,
                                           std::string_view current_entity_name) {
  const std::string was = format_was_clause(entry);
  const std::string target = trim(current_entity_name);
  if (target.empty()) {
    return "retired: " + was;
  }
  return "retired: " + was + " \xE2\x86\x92 " + target;
}

std::string format_retired_group_title(std::string_view retired_name,
                                       std::string_view current_entity_name) {
  const std::string rn = trim(retired_name);
  const std::string cur = trim(current_entity_name);
  if (cur.empty()) return rn.empty() ? "?" : rn;
  return rn + " \xE2\x86\x92 now " + cur;
}

RetiredNamesSummary build_retired_names_summary(const AtlasIndex& index,
                                                const LoreConcordance* concordance) {
  RetiredNamesSummary summary;
  // Map folded retired name -> index into summary.groups for O(1) merging while preserving
  // canonical index order for ties.
  std::map<std::string, size_t> key_to_idx;

  for (const auto& entry : index.retired_names) {
    if (entry.name.empty()) continue;
    const std::string key = fold_retired_search_text(trim(entry.name));
    if (key_to_idx.count(key) > 0) continue;

    RetiredNameGroup g;
    g.retired_name = entry.name;
    g.former_of_id = entry.former_of;
    resolve_current_entity(index, entry.former_of, g.current_entity_name, g.current_entity_kind);
    g.rule_source = entry.source;
    g.group_title = format_retired_group_title(g.retired_name, g.current_entity_name);
    g.search_subtitle = format_retired_search_subtitle(entry, g.current_entity_name);
    key_to_idx[key] = summary.groups.size();
    summary.groups.push_back(std::move(g));
  }

  if (concordance) {
    for (const auto& f : concordance->findings) {
      if (f.kind != "retired") continue;
      const std::string text = trim(f.text);
      const std::string key = fold_retired_search_text(text.empty() ? "?" : text);
      size_t idx = 0;
      auto it = key_to_idx.find(key);
      if (it == key_to_idx.end()) {
        // Finding appeared in concordance without an index.retired_names entry: keep it visible.
        RetiredNameGroup g;
        g.retired_name = text.empty() ? "?" : text;
        if (!f.entity_ids.empty()) {
          g.former_of_id = f.entity_ids.front();
          resolve_current_entity(index, g.former_of_id, g.current_entity_name,
                                 g.current_entity_kind);
        }
        g.group_title = format_retired_group_title(g.retired_name, g.current_entity_name);
        AtlasRetiredName synth;
        synth.name = g.retired_name;
        synth.former_of = g.former_of_id;
        g.search_subtitle = format_retired_search_subtitle(synth, g.current_entity_name);
        idx = summary.groups.size();
        key_to_idx[key] = idx;
        summary.groups.push_back(std::move(g));
      } else {
        idx = it->second;
      }

      RetiredNameOccurrence occ;
      occ.file = f.file;
      occ.anchor = f.anchor;
      occ.line = f.line;
      occ.context = f.context;
      occ.text = f.text;
      occ.entity_ids = f.entity_ids;
      summary.groups[idx].occurrences.push_back(std::move(occ));
    }
  }

  // Sort occurrences ascending by (file, line) inside each group, and tally totals.
  for (auto& g : summary.groups) {
    std::stable_sort(g.occurrences.begin(), g.occurrences.end(),
                     [](const RetiredNameOccurrence& a, const RetiredNameOccurrence& b) {
                       if (a.file != b.file) return a.file < b.file;
                       return a.line < b.line;
                     });
    summary.total_occurrences += g.occurrences.size();
  }

  // Order groups by occurrence count descending, preserving canonical index order on ties.
  std::stable_sort(summary.groups.begin(), summary.groups.end(),
                   [](const RetiredNameGroup& a, const RetiredNameGroup& b) {
                     return a.occurrences.size() > b.occurrences.size();
                   });
  summary.total_groups = summary.groups.size();
  return summary;
}

RetiredNamesSummary filter_retired_names_summary(const RetiredNamesSummary& summary,
                                                 std::string_view search_query) {
  const std::string q = fold_retired_search_text(trim(search_query));
  if (q.empty()) return summary;

  RetiredNamesSummary out;
  for (const auto& g : summary.groups) {
    const bool group_match =
        fold_retired_search_text(g.retired_name).find(q) != std::string::npos ||
        fold_retired_search_text(g.current_entity_name).find(q) != std::string::npos ||
        fold_retired_search_text(g.former_of_id).find(q) != std::string::npos ||
        fold_retired_search_text(g.search_subtitle).find(q) != std::string::npos;
    if (group_match) {
      out.total_occurrences += g.occurrences.size();
      out.groups.push_back(g);
      continue;
    }

    RetiredNameGroup filtered = g;
    filtered.occurrences.clear();
    for (const auto& occ : g.occurrences) {
      if (fold_retired_search_text(occ.file).find(q) != std::string::npos ||
          fold_retired_search_text(occ.anchor).find(q) != std::string::npos ||
          fold_retired_search_text(occ.text).find(q) != std::string::npos) {
        filtered.occurrences.push_back(occ);
      }
    }
    if (!filtered.occurrences.empty()) {
      out.total_occurrences += filtered.occurrences.size();
      out.groups.push_back(std::move(filtered));
    }
  }
  out.total_groups = out.groups.size();
  return out;
}

std::vector<RetiredSearchHit> search_retired_names(const AtlasIndex& index,
                                                   std::string_view query) {
  std::vector<RetiredSearchHit> out;
  const std::string q = fold_retired_search_text(trim(query));
  if (q.empty()) return out;

  for (const auto& entry : index.retired_names) {
    if (entry.name.empty()) continue;
    const std::string folded_name = fold_retired_search_text(entry.name);
    if (folded_name.find(q) != std::string::npos) {
      out.push_back(make_search_hit(index, entry));
    }
  }
  return out;
}

std::vector<RetiredSearchHit> build_retired_name_commands(const AtlasIndex& index) {
  std::vector<RetiredSearchHit> out;
  out.reserve(index.retired_names.size());
  for (const auto& entry : index.retired_names) {
    if (entry.name.empty()) continue;
    out.push_back(make_search_hit(index, entry));
  }
  return out;
}

}  // namespace rp::dashboard::atlas_shell
