#include "dashboard/screens/atlas/shell/atlas_char_sheet_model.hpp"

#include <algorithm>
#include <cctype>
#include <map>
#include <tuple>

namespace rp::dashboard::atlas_shell {

namespace {

std::string to_lower_copy(std::string_view sv) {
  std::string out(sv);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

std::string sanitize_slug_local(std::string_view raw) {
  std::string out;
  out.reserve(raw.size());
  bool prev_sep = false;
  for (unsigned char c : raw) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
      prev_sep = false;
    } else if ((c == '-' || c == '_' || c == ' ') && !out.empty() && !prev_sep) {
      out.push_back('_');
      prev_sep = true;
    }
  }
  while (!out.empty() && out.back() == '_') out.pop_back();
  return out.empty() ? "character" : out;
}

int home_pin_role_rank(std::string_view role) {
  const std::string low = to_lower_copy(role);
  if (low == "origin") return 0;
  if (low == "residence") return 1;
  if (low == "encounter") return 2;
  return 3;
}

std::string resolve_peer_display_name(const AtlasIndex& idx, std::string_view peer_id) {
  if (const auto* ch = find_character(idx, peer_id)) {
    if (!ch->name.empty()) return ch->name;
  }
  if (const auto* r = find_region(idx, peer_id)) {
    if (!r->title.empty()) return r->title;
  }
  if (const auto* f = find_faction(idx, peer_id)) {
    if (!f->name.empty()) return f->name;
  }
  if (const auto* n = find_graph_node(idx, peer_id)) {
    if (!n->display.empty()) return n->display;
  }
  return peer_id.empty() ? "?" : std::string(peer_id);
}

}  // namespace

std::string display_character_kind(std::string_view kind) {
  const std::string low = to_lower_copy(kind);
  if (low == "playable") return "Playable";
  if (low == "boss") return "Boss";
  if (low == "elite") return "Elite";
  if (low == "figure") return "Figure";
  if (low == "anonymous") return "Anonymous";
  return low.empty() ? "?" : std::string(kind);
}

std::string display_edge_style_label(std::string_view style) {
  const std::string low = to_lower_copy(style);
  if (low == "dashed") return "inferred";
  if (low == "bidirectional") return "bidirectional";
  if (low == "undirected") return "undirected";
  if (low == "solid") return "decided";
  return low.empty() ? "?" : low;
}

bool build_character_sheet_data(const AtlasIndex& index,
                                std::string_view char_id,
                                const OpenQuestionsReport* open_questions,
                                std::string_view ref_date_iso,
                                bool safe_share,
                                bool show_mechanics,
                                CharacterSheetData& out,
                                std::string* error_out) {
  const auto* ch = find_character(index, char_id);
  if (!ch) {
    if (error_out) {
      *error_out = "Character not found in lore index: " + std::string(char_id);
    }
    return false;
  }

  CharacterSheetData data;
  data.id = ch->id;
  data.name = ch->name.empty() ? (ch->id.empty() ? "?" : ch->id) : ch->name;
  data.kind = ch->kind.empty() ? "unknown" : ch->kind;
  data.kind_label = display_character_kind(ch->kind);
  data.squad = ch->squad;
  data.confidence = display_confidence(ch->confidence);
  data.aliases = ch->aliases;
  data.bio_quote = ch->lore.quote.empty() ? "?" : clean_lore_prose_for_display(ch->lore.quote);

  data.portrait = ch->portrait;
  data.portrait_state = portrait_visual_state(ch->portrait, safe_share);
  data.portrait_tier_badge = portrait_tier_badge(ch->portrait, safe_share);
  if (to_lower_copy(ch->kind) == "anonymous" || data.portrait_state == PortraitVisualState::Missing) {
    data.portrait_initials = "?";
  } else {
    data.portrait_initials = character_initials(data.name);
  }

  // Home pin(s): prioritize origin, then residence, then encounter, then other links.
  const auto regs = regions_for_character(index, ch->id);
  for (const auto& rl : regs) {
    const auto* r = find_region(index, rl.region_id);
    CharacterSheetHomePin hp;
    hp.region_id = rl.region_id;
    hp.region_title = (r && !r->title.empty()) ? r->title : rl.region_id;
    hp.role = display_role(rl.role);
    hp.confidence = display_confidence(rl.confidence);
    data.home_pins.push_back(std::move(hp));
  }
  std::stable_sort(data.home_pins.begin(), data.home_pins.end(),
                   [](const CharacterSheetHomePin& a, const CharacterSheetHomePin& b) {
                     return home_pin_role_rank(a.role) < home_pin_role_rank(b.role);
                   });

  // §7 Relationships: preserve edge styles & deduplicate parallel identical-direction edges.
  struct EdgeGroup {
    std::string peer_id;
    bool outgoing = true;
    std::string style;
    std::vector<std::string> labels;
  };
  std::vector<EdgeGroup> grouped;
  std::map<std::tuple<bool, std::string, std::string>, std::size_t> group_idx;

  for (const auto* e : edges_for_entity(index, ch->id)) {
    if (!e) continue;
    const bool outgoing = (e->from == ch->id);
    const std::string peer_id = outgoing ? e->to : e->from;
    const std::string style = e->style.empty() ? "solid" : to_lower_copy(e->style);
    const std::string text = show_mechanics ? e->label : lore_label(e->label);
    const auto key = std::make_tuple(outgoing, peer_id, style);
    auto it = group_idx.find(key);
    if (it == group_idx.end()) {
      group_idx.emplace(key, grouped.size());
      EdgeGroup g;
      g.peer_id = peer_id;
      g.outgoing = outgoing;
      g.style = style;
      if (!text.empty()) g.labels.push_back(text);
      grouped.push_back(std::move(g));
    } else if (!text.empty()) {
      auto& vec = grouped[it->second].labels;
      if (std::find(vec.begin(), vec.end(), text) == vec.end()) {
        vec.push_back(text);
      }
    }
  }

  for (const auto& g : grouped) {
    CharacterSheetRelationship rel;
    rel.peer_id = g.peer_id;
    rel.peer_name = resolve_peer_display_name(index, g.peer_id);
    rel.outgoing = g.outgoing;
    rel.style = g.style;
    rel.style_label = display_edge_style_label(g.style);
    for (std::size_t i = 0; i < g.labels.size(); ++i) {
      if (i > 0) rel.label += "; ";
      rel.label += g.labels[i];
    }
    data.relationships.push_back(std::move(rel));
  }

  // Open questions count (#302).
  if (open_questions) {
    data.open_questions_loaded = true;
    const EntityOpenQuestionsSummary sum =
        summarize_entity_open_questions(*open_questions, ch->id, ch->name, "character");
    data.open_questions_count = sum.count;
    data.open_questions_summary = format_inspector_open_questions_summary(sum, ref_date_iso);
  } else {
    data.open_questions_loaded = false;
    data.open_questions_count = 0;
    data.open_questions_summary = "Open questions: ?";
  }

  // Source citations (read-only, never invented).
  if (!ch->lore.empty()) {
    data.source_citations.push_back("Lore: " + format_source_summary(ch->lore));
  }
  if (!ch->brief.empty()) {
    data.source_citations.push_back("Brief: " + format_source_summary(ch->brief));
  }
  if (!ch->squad_source.empty()) {
    data.source_citations.push_back("Squad: " + format_source_summary(ch->squad_source));
  }
  if (ch->portrait.available && !ch->portrait.source.empty()) {
    data.source_citations.push_back("Portrait: " + format_source_summary(ch->portrait.source));
  } else if (ch->portrait.available && !ch->portrait.path.empty()) {
    data.source_citations.push_back("Portrait: " + ch->portrait.path);
  }
  if (data.source_citations.empty()) {
    data.source_citations.push_back("?");
  }

  out = std::move(data);
  return true;
}

std::pair<int, int> compute_character_sheet_dimensions(const CharacterSheetData& data, int scale) {
  const int s = std::clamp(scale, 1, 2);
  constexpr int kBaseW = 1200;

  const int pin_rows = std::max(1, std::min<int>(static_cast<int>(data.home_pins.size()), 4));
  const int rel_rows = std::max(1, std::min<int>(static_cast<int>(data.relationships.size()), 14));
  const bool rel_overflow = static_cast<int>(data.relationships.size()) > 14;
  const int src_rows = std::max(1, std::min<int>(static_cast<int>(data.source_citations.size()), 6));

  int logical_h = 330                        // top padding + hero portrait/bio band
                  + (56 + pin_rows * 34)     // home pins section
                  + 18                       // spacing
                  + (58 + rel_rows * 44 + (rel_overflow ? 26 : 0))  // §7 relationships
                  + 18                       // spacing
                  + (56 + src_rows * 26)     // source citations
                  + 36                       // bottom margin
                  + 54;                      // mandatory INTERNAL ONLY footer caption bar
  logical_h = std::clamp(logical_h, 820, 2200);
  return {kBaseW * s, logical_h * s};
}

std::string default_character_sheet_filename(std::string_view char_id,
                                             std::string_view date_iso,
                                             int scale,
                                             bool safe_share) {
  const std::string slug = sanitize_slug_local(char_id);
  const std::string date = date_iso.empty() ? "undated" : std::string(date_iso);
  std::string name = "atlas_character_" + date + "_" + slug;
  if (safe_share) name += "_safe";
  if (scale >= 2) name += "_2x";
  name += ".png";
  return name;
}

CharacterSheetCaption format_character_sheet_caption(const CharacterSheetData& data,
                                                     const CharacterSheetSpec& spec,
                                                     int out_w,
                                                     int out_h) {
  CharacterSheetCaption cap;
  cap.badge_text = "INTERNAL ONLY";
  const std::string date = spec.date_iso.empty() ? "?" : spec.date_iso;
  cap.left_text = "Lore Atlas · Character Sheet · " + data.name + " · " + date;
  cap.right_text = std::to_string(out_w) + "×" + std::to_string(out_h);
  if (spec.scale >= 2) {
    cap.right_text += " (2x)";
  }
  if (spec.safe_share) {
    cap.right_text += " · Safe Share: T0 MASK";
  }
  return cap;
}

}  // namespace rp::dashboard::atlas_shell
