#include "atlas_change_highlight.hpp"

#include <algorithm>
#include <cctype>
#include <set>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas {

namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

std::string trim_str(std::string_view sv) {
  std::size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  std::size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

std::string to_lower_str(std::string_view sv) {
  std::string out(sv);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

bool sha_matches_filter(std::string_view commit_sha, std::string_view filter_lower) {
  if (filter_lower.empty()) return true;
  const std::string c_low = to_lower_str(trim_str(commit_sha));
  if (c_low.empty()) return false;
  if (c_low == filter_lower) return true;
  if (filter_lower.size() >= 4 && c_low.size() >= filter_lower.size() &&
      c_low.compare(0, filter_lower.size(), filter_lower) == 0) {
    return true;
  }
  return false;
}

std::string truncate_subject(std::string_view raw, std::size_t max_chars) {
  const std::string t = trim_str(raw);
  if (t.empty()) return "?";
  if (max_chars == 0 || t.size() <= max_chars) return t;
  if (max_chars <= 3) return t.substr(0, max_chars);
  return t.substr(0, max_chars - 3) + "...";
}

void record_hit(std::map<std::string, ChangeHighlightInfo>& bucket,
                const std::string& key,
                const std::string& sha,
                const std::string& date,
                const std::string& subject,
                bool via_char,
                const std::string& char_id,
                std::set<std::string>& counted_in_this_commit) {
  const bool first_in_commit = counted_in_this_commit.insert(key).second;
  auto it = bucket.find(key);
  if (it == bucket.end()) {
    ChangeHighlightInfo info;
    info.commit_sha = sha;
    info.short_sha = format_change_short_sha(sha);
    info.date = date;
    info.date_short = format_change_short_date(date);
    info.subject = trim_str(subject).empty() ? "?" : trim_str(subject);
    info.commit_count = 1;
    info.via_character = via_char;
    if (via_char && !char_id.empty()) {
      info.via_char_ids.push_back(char_id);
    }
    bucket.emplace(key, std::move(info));
    return;
  }

  ChangeHighlightInfo& existing = it->second;
  if (first_in_commit) {
    existing.commit_count += 1;
  }
  if (!via_char) {
    existing.via_character = false;
  } else if (!char_id.empty()) {
    if (std::find(existing.via_char_ids.begin(), existing.via_char_ids.end(), char_id) ==
        existing.via_char_ids.end()) {
      existing.via_char_ids.push_back(char_id);
    }
  }
}

}  // namespace

std::string format_change_short_sha(std::string_view sha) {
  const std::string t = trim_str(sha);
  if (t.empty()) return "?";
  return t.size() > 8 ? t.substr(0, 8) : t;
}

std::string format_change_short_date(std::string_view iso_date) {
  const std::string t = trim_str(iso_date);
  if (t.size() >= 10 && t[4] == '-' && t[7] == '-') {
    return t.substr(0, 10);
  }
  return t.empty() ? "?" : t;
}

const ChangeHighlightInfo* MapChangeHighlights::find_pin(std::string_view pin_id) const {
  if (pin_id.empty()) return nullptr;
  const auto it = pins.find(to_lower_str(trim_str(pin_id)));
  if (it != pins.end()) return &it->second;
  const auto exact = pins.find(std::string(pin_id));
  return exact != pins.end() ? &exact->second : nullptr;
}

const ChangeHighlightInfo* MapChangeHighlights::find_building(std::string_view region_id,
                                                              std::string_view building_id) const {
  if (region_id.empty() || building_id.empty()) return nullptr;
  const std::string key = building_override_key(to_lower_str(trim_str(region_id)),
                                                to_lower_str(trim_str(building_id)));
  const auto it = buildings.find(key);
  if (it != buildings.end()) return &it->second;
  const auto exact = buildings.find(building_override_key(region_id, building_id));
  return exact != buildings.end() ? &exact->second : nullptr;
}

const ChangeHighlightInfo* MapChangeHighlights::find_item(const LaidOutItem& item) const {
  if (!item.is_cluster) {
    return find_pin(item.id);
  }
  const ChangeHighlightInfo* best = nullptr;
  for (const auto& mid : item.member_ids) {
    const ChangeHighlightInfo* cand = find_pin(mid);
    if (!cand) continue;
    if (!best) {
      best = cand;
    } else if (!cand->date.empty() && (best->date.empty() || cand->date > best->date)) {
      best = cand;
    }
  }
  return best;
}

bool parse_and_map_changes_json(std::string_view changes_json,
                                const AtlasMapModel& model,
                                MapChangeHighlights& out,
                                std::string_view selected_commit_sha,
                                std::string_view date_cutoff_yyyy_mm_dd,
                                std::string_view since_label_override,
                                std::string* error_out) {
  JsonValue root;
  JsonParser parser(changes_json);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore changes root must be a JSON object";
    return false;
  }
  const auto* arr = root.get("changes");
  if (!arr || !arr->is_array()) {
    if (error_out) *error_out = "lore changes payload missing 'changes' array";
    return false;
  }

  MapChangeHighlights parsed;
  parsed.head_sha = root.str_or("head");
  const std::string override_lbl = trim_str(since_label_override);
  const std::string cutoff = trim_str(date_cutoff_yyyy_mm_dd);
  if (!override_lbl.empty()) {
    parsed.since_label = override_lbl;
  } else if (!cutoff.empty()) {
    parsed.since_label = cutoff;
  } else {
    parsed.since_label = root.str_or("since");
  }

  const std::string sha_filter = to_lower_str(trim_str(selected_commit_sha));
  if (!sha_filter.empty()) {
    parsed.selected_commit_sha = trim_str(selected_commit_sha);
    parsed.selected_commit_short_sha = format_change_short_sha(parsed.selected_commit_sha);
  }

  // Build lookup tables for case-insensitive pin & building resolution.
  std::map<std::string, std::string> pin_by_lower;
  std::map<std::string, std::vector<std::string>> building_keys_by_bare_id;
  std::map<std::string, std::string> building_key_by_qualified;
  for (const auto& pin : model.pins) {
    pin_by_lower[to_lower_str(pin.id)] = pin.id;
    if (!pin.region_id.empty()) {
      pin_by_lower[to_lower_str(pin.region_id)] = pin.id;
    }
    for (const auto& b : pin.buildings) {
      const std::string bkey = building_override_key(pin.id, b.id);
      building_keys_by_bare_id[to_lower_str(b.id)].push_back(bkey);
      building_key_by_qualified[to_lower_str(bkey)] = bkey;
    }
  }

  for (const auto& item : *arr->as_array()) {
    if (!item.is_object()) continue;
    const std::string commit = item.str_or("commit");
    const std::string date = item.str_or("date");
    const std::string subject = item.str_or("subject");

    if (!cutoff.empty()) {
      if (date.size() < 10 || date.compare(0, 10, cutoff) < 0) continue;
    }
    if (!sha_matches_filter(commit, sha_filter)) continue;

    if (!sha_filter.empty() && parsed.selected_commit_subject.empty()) {
      parsed.selected_commit_sha = commit.empty() ? parsed.selected_commit_sha : commit;
      parsed.selected_commit_short_sha = format_change_short_sha(parsed.selected_commit_sha);
      parsed.selected_commit_date_short = format_change_short_date(date);
      parsed.selected_commit_subject = trim_str(subject).empty() ? "?" : trim_str(subject);
    }

    const auto* ents = item.get("entities");
    if (!ents || !ents->is_array()) continue;

    std::set<std::string> commit_pin_hits;
    std::set<std::string> commit_bldg_hits;

    // Pass 1: direct regions and buildings take precedence over linked characters.
    for (const auto& ent : *ents->as_array()) {
      if (!ent.is_object()) continue;
      const std::string eid = trim_str(ent.str_or("id"));
      const std::string ekind = to_lower_str(trim_str(ent.str_or("kind")));
      if (eid.empty()) continue;

      if (ekind == "region") {
        const auto pit = pin_by_lower.find(to_lower_str(eid));
        if (pit != pin_by_lower.end()) {
          record_hit(parsed.pins, pit->second, commit, date, subject, false, {}, commit_pin_hits);
        }
      } else if (ekind == "building") {
        const std::string elow = to_lower_str(eid);
        if (elow.find('/') != std::string::npos) {
          const auto qit = building_key_by_qualified.find(elow);
          if (qit != building_key_by_qualified.end()) {
            record_hit(parsed.buildings, qit->second, commit, date, subject, false, {},
                       commit_bldg_hits);
          }
        } else {
          const auto bit = building_keys_by_bare_id.find(elow);
          if (bit != building_keys_by_bare_id.end()) {
            for (const auto& bkey : bit->second) {
              record_hit(parsed.buildings, bkey, commit, date, subject, false, {},
                         commit_bldg_hits);
            }
          }
        }
      }
    }

    // Pass 2: changed characters highlight their linked region pins (without clobbering direct hits).
    for (const auto& ent : *ents->as_array()) {
      if (!ent.is_object()) continue;
      const std::string eid = trim_str(ent.str_or("id"));
      const std::string ekind = to_lower_str(trim_str(ent.str_or("kind")));
      if (eid.empty() || ekind != "character") continue;

      const auto linked_pins = model.pin_ids_for_character(eid);
      for (const auto& pid : linked_pins) {
        record_hit(parsed.pins, pid, commit, date, subject, true, to_lower_str(eid),
                   commit_pin_hits);
      }
    }
  }

  out = std::move(parsed);
  return true;
}

std::string format_change_hover_header(const ChangeHighlightInfo& info) {
  std::string out = "Changed " +
                    (info.date_short.empty() ? format_change_short_date(info.date) : info.date_short) +
                    " · " +
                    (info.short_sha.empty() ? format_change_short_sha(info.commit_sha) : info.short_sha);
  if (info.commit_count > 1) {
    out += " (+" + std::to_string(info.commit_count - 1) + " earlier)";
  }
  return out;
}

std::string format_change_hover_subject(const ChangeHighlightInfo& info, std::size_t max_chars) {
  std::string out = truncate_subject(info.subject, max_chars);
  if (info.via_character && !info.via_char_ids.empty()) {
    out += " [via ";
    const std::size_t show = std::min<std::size_t>(info.via_char_ids.size(), 2);
    for (std::size_t i = 0; i < show; ++i) {
      if (i > 0) out += ", ";
      out += info.via_char_ids[i];
    }
    if (info.via_char_ids.size() > show) {
      out += ", +" + std::to_string(info.via_char_ids.size() - show);
    }
    out += "]";
  }
  return out;
}

std::string format_change_layers_label(const MapChangeHighlights& highlights) {
  if (highlights.has_selected_commit()) {
    return "Changed in " + highlights.selected_commit_short_sha;
  }
  if (!highlights.since_label.empty()) {
    return "Changed since " + highlights.since_label;
  }
  return "Changed since…";
}

std::string format_change_legend_label(const MapChangeHighlights& highlights) {
  std::string base = format_change_layers_label(highlights);
  if (highlights.empty()) {
    return base + " (0)";
  }
  const std::size_t np = highlights.pins.size();
  const std::size_t nb = highlights.buildings.size();
  if (np > 0 && nb > 0) {
    return base + " (" + std::to_string(np) + "p · " + std::to_string(nb) + "b)";
  }
  if (np > 0) {
    return base + " (" + std::to_string(np) + (np == 1 ? " pin)" : " pins)");
  }
  return base + " (" + std::to_string(nb) + (nb == 1 ? " bldg)" : " bldgs)");
}

}  // namespace rp::dashboard::atlas
