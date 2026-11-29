#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <map>
#include <set>
#include <sstream>
#include <variant>

#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

SourceRef parse_source_value(const JsonValue* val) {
  if (!val || val->is_null()) return {};
  if (val->is_string()) return parse_source_string(val->as_string());
  if (val->is_object()) {
    SourceRef ref;
    if (const auto* f = val->get("file")) ref.file = f->as_string();
    if (const auto* a = val->get("anchor")) ref.anchor = a->as_string();
    if (const auto* q = val->get("quote")) ref.quote = q->as_string();
    if (const auto* l = val->get("line"); l && l->is_number()) ref.line = l->as_int(0);
    if (const auto* t = val->get("text")) ref.raw_text = t->as_string();
    return ref;
  }
  return {};
}

std::vector<std::string> parse_string_list(const JsonValue* val) {
  std::vector<std::string> out;
  if (!val || !val->is_array()) return out;
  for (const auto& item : *val->as_array()) {
    if (item.is_string()) out.push_back(item.as_string());
  }
  return out;
}

AtlasRegion parse_region_obj(const JsonValue& item) {
  AtlasRegion r;
  if (const auto* v = item.get("id")) r.id = v->as_string();
  if (const auto* v = item.get("title")) r.title = v->as_string();
  if (r.title.empty()) {
    if (const auto* v = item.get("name")) r.title = v->as_string();
  }
  if (r.title.empty()) r.title = r.id;
  if (const auto* v = item.get("description")) r.description = v->as_string();
  if (r.description.empty()) {
    if (const auto* v = item.get("blurb")) r.description = v->as_string();
  }
  if (const auto* uv = item.get("world_uv"); uv && uv->is_array() && uv->as_array()->size() >= 2) {
    const auto& a = *uv->as_array();
    if (a[0].is_number() && a[1].is_number()) {
      r.world_u = a[0].as_double();
      r.world_v = a[1].as_double();
      r.has_uv = true;
    }
  } else if (const auto* u = item.get("u"); u && u->is_number()) {
    if (const auto* v = item.get("v"); v && v->is_number()) {
      r.world_u = u->as_double();
      r.world_v = v->as_double();
      r.has_uv = true;
    }
  }
  if (const auto* v = item.get("placement_confidence")) r.placement_confidence = v->as_string();
  if (r.placement_confidence.empty()) {
    if (const auto* v = item.get("confidence")) r.placement_confidence = v->as_string();
  }
  if (const auto* v = item.get("coord_confidence")) r.coord_confidence = v->as_string();
  r.source = parse_source_value(item.get("source"));
  r.aliases = parse_string_list(item.get("aliases"));

  if (const auto* chars = item.get("characters"); chars && chars->is_array()) {
    for (const auto& c : *chars->as_array()) {
      RegionCharacterLink link;
      if (c.is_string()) {
        link.character_id = c.as_string();
      } else if (c.is_object()) {
        if (const auto* cid = c.get("id")) link.character_id = cid->as_string();
        if (link.character_id.empty()) {
          if (const auto* cid = c.get("character_id")) link.character_id = cid->as_string();
        }
        if (const auto* role = c.get("role")) link.role = role->as_string();
        if (const auto* conf = c.get("confidence")) link.confidence = conf->as_string();
        link.source = parse_source_value(c.get("source"));
      }
      if (!link.character_id.empty()) r.characters.push_back(std::move(link));
    }
  }

  if (const auto* blds = item.get("buildings"); blds && blds->is_array()) {
    for (const auto& bv : *blds->as_array()) {
      if (!bv.is_object()) continue;
      AtlasBuilding b;
      if (const auto* v = bv.get("id")) b.id = v->as_string();
      if (const auto* v = bv.get("title")) b.title = v->as_string();
      if (b.title.empty()) b.title = b.id;
      if (const auto* v = bv.get("kind")) b.kind = v->as_string();
      if (const auto* uv = bv.get("world_uv"); uv && uv->is_array() && uv->as_array()->size() >= 2) {
        const auto& a = *uv->as_array();
        if (a[0].is_number() && a[1].is_number()) {
          b.world_u = a[0].as_double();
          b.world_v = a[1].as_double();
          b.has_uv = true;
        }
      }
      if (const auto* v = bv.get("placement_confidence")) b.placement_confidence = v->as_string();
      if (const auto* v = bv.get("coord_confidence")) b.coord_confidence = v->as_string();
      b.source = parse_source_value(bv.get("source"));
      if (!b.id.empty()) r.buildings.push_back(std::move(b));
    }
  }
  return r;
}

std::string slugify_heading(std::string_view heading) {
  std::string out;
  for (unsigned char c : heading) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
    } else if (c == ' ' || c == '-') {
      out.push_back('-');
    }
  }
  return out;
}

}  // namespace

SourceRef parse_source_string(std::string_view raw) {
  SourceRef ref;
  ref.raw_text = trim(raw);
  if (ref.raw_text.empty()) return ref;

  // Check if the string begins with a repo-relative markdown/json path like
  // "docs/design/characters/boss_1_brief.md (stage-1 boss...)" or
  // "docs/design/bibles/lore_bible.md §4.2".
  size_t end = 0;
  while (end < ref.raw_text.size()) {
    const unsigned char c = static_cast<unsigned char>(ref.raw_text[end]);
    if (std::isspace(c) || c == '(' || c == ')' || c == ',' || c == ';') break;
    ++end;
  }
  const std::string_view head(ref.raw_text.data(), end);
  if (head.find('/') != std::string_view::npos &&
      (head.size() >= 3 && (head.substr(head.size() - 3) == ".md" ||
                            (head.size() >= 5 && head.substr(head.size() - 5) == ".json")))) {
    // Strip optional #anchor suffix from head.
    const size_t hash = head.find('#');
    if (hash != std::string_view::npos) {
      ref.file = std::string(head.substr(0, hash));
      ref.anchor = std::string(head.substr(hash));
    } else {
      ref.file = std::string(head);
    }
  }
  return ref;
}

bool parse_lore_index_json(std::string_view json_text, AtlasIndex& out, std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore index JSON root must be an object";
    return false;
  }

  AtlasIndex parsed;
  parsed.raw_json = std::string(json_text);

  if (const auto* iv = root.get("index_version")) {
    parsed.index_version = iv->as_int(0);
  }

  // Plate block: /lore/index uses "plate"; world_map.json may use "base_map" or "plate".
  if (const auto* plate = root.get("plate"); plate && plate->is_object()) {
    if (const auto* v = plate->get("asset_id")) parsed.plate.asset_id = v->as_string();
    if (const auto* v = plate->get("path")) parsed.plate.path = v->as_string();
    if (const auto* v = plate->get("sha256")) parsed.plate.sha256 = v->as_string();
    if (const auto* sz = plate->get("size"); sz && sz->is_array() && sz->as_array()->size() >= 2) {
      parsed.plate.width = (*sz->as_array())[0].as_int(0);
      parsed.plate.height = (*sz->as_array())[1].as_int(0);
    }
  } else if (const auto* bm = root.get("base_map"); bm && bm->is_object()) {
    if (const auto* v = bm->get("path")) parsed.plate.path = v->as_string();
    if (const auto* v = bm->get("sha256")) parsed.plate.sha256 = v->as_string();
    if (const auto* v = bm->get("width")) parsed.plate.width = v->as_int(0);
    if (const auto* v = bm->get("height")) parsed.plate.height = v->as_int(0);
  }

  // Regions (or fallback world_map.json "pins").
  const JsonValue* regions_val = root.get("regions");
  if (!regions_val) regions_val = root.get("pins");
  if (regions_val && regions_val->is_array()) {
    for (const auto& item : *regions_val->as_array()) {
      if (!item.is_object()) continue;
      AtlasRegion r = parse_region_obj(item);
      if (!r.id.empty()) parsed.regions.push_back(std::move(r));
    }
  }

  // Characters.
  if (const auto* chars = root.get("characters"); chars && chars->is_array()) {
    for (const auto& item : *chars->as_array()) {
      if (!item.is_object()) continue;
      AtlasCharacter c;
      if (const auto* v = item.get("id")) c.id = v->as_string();
      if (const auto* v = item.get("name")) c.name = v->as_string();
      if (c.name.empty()) c.name = c.id;
      if (const auto* v = item.get("kind")) c.kind = v->as_string();
      if (const auto* v = item.get("squad"); v && v->is_number()) c.squad = v->as_int(0);
      if (const auto* v = item.get("confidence")) c.confidence = v->as_string();
      c.aliases = parse_string_list(item.get("aliases"));
      c.brief = parse_source_value(item.get("brief"));
      c.lore = parse_source_value(item.get("lore"));
      c.squad_source = parse_source_value(item.get("squad_source"));
      if (const auto* p = item.get("portrait"); p && p->is_object()) {
        if (const auto* av = p->get("available"); av && av->is_bool()) {
          c.portrait.available = std::get<bool>(av->data);
        }
        if (const auto* v = p->get("path")) c.portrait.path = v->as_string();
        if (const auto* v = p->get("tier")) c.portrait.tier = v->as_string();
        if (const auto* v = p->get("url_full")) c.portrait.url_full = v->as_string();
        if (const auto* v = p->get("url_thumb")) c.portrait.url_thumb = v->as_string();
        c.portrait.source = parse_source_value(p->get("source"));
      }
      if (const auto* links = item.get("links"); links && links->is_array()) {
        for (const auto& lv : *links->as_array()) {
          if (!lv.is_object()) continue;
          CharacterRegionLink l;
          if (const auto* v = lv.get("region_id")) l.region_id = v->as_string();
          if (const auto* v = lv.get("role")) l.role = v->as_string();
          if (const auto* v = lv.get("confidence")) l.confidence = v->as_string();
          l.source = parse_source_value(lv.get("source"));
          if (!l.region_id.empty()) c.links.push_back(std::move(l));
        }
      }
      if (!c.id.empty()) parsed.characters.push_back(std::move(c));
    }
  }

  // Factions.
  if (const auto* facs = root.get("factions"); facs && facs->is_array()) {
    for (const auto& item : *facs->as_array()) {
      if (!item.is_object()) continue;
      AtlasFaction f;
      if (const auto* v = item.get("id")) f.id = v->as_string();
      if (const auto* v = item.get("name")) f.name = v->as_string();
      if (f.name.empty()) f.name = f.id;
      if (const auto* v = item.get("confidence")) f.confidence = v->as_string();
      f.members = parse_string_list(item.get("members"));
      f.source = parse_source_value(item.get("source"));
      if (!f.id.empty()) parsed.factions.push_back(std::move(f));
    }
  }

  // Retired fiction names (#305, #320): kept strictly separate from live aliases.
  if (const auto* rets = root.get("retired_names"); rets && rets->is_array()) {
    for (const auto& item : *rets->as_array()) {
      if (!item.is_object()) continue;
      AtlasRetiredName r;
      if (const auto* v = item.get("name")) r.name = v->as_string();
      if (const auto* v = item.get("former_of")) r.former_of = v->as_string();
      r.source = parse_source_value(item.get("source"));
      if (!r.name.empty()) parsed.retired_names.push_back(std::move(r));
    }
  }

  // Relationship graph (§7).
  if (const auto* g = root.get("graph"); g && g->is_object()) {
    if (const auto* v = g->get("source_anchor")) parsed.graph_source_anchor = v->as_string();
    if (const auto* nodes = g->get("nodes"); nodes && nodes->is_array()) {
      for (const auto& nv : *nodes->as_array()) {
        if (!nv.is_object()) continue;
        AtlasGraphNode n;
        if (const auto* v = nv.get("id")) n.id = v->as_string();
        if (const auto* v = nv.get("display")) n.display = v->as_string();
        if (n.display.empty()) n.display = n.id;
        if (const auto* v = nv.get("mermaid_id")) n.mermaid_id = v->as_string();
        if (const auto* v = nv.get("kind")) n.kind = v->as_string();
        if (const auto* v = nv.get("subgraph")) n.subgraph = v->as_string();
        if (const auto* v = nv.get("line"); v && v->is_number()) n.line = v->as_int(0);
        if (!n.id.empty()) parsed.graph_nodes.push_back(std::move(n));
      }
    }
    if (const auto* edges = g->get("edges"); edges && edges->is_array()) {
      for (const auto& ev : *edges->as_array()) {
        if (!ev.is_object()) continue;
        AtlasGraphEdge e;
        if (const auto* v = ev.get("id")) e.id = v->as_string();
        if (const auto* v = ev.get("key")) e.key = v->as_string();
        if (const auto* v = ev.get("from")) e.from = v->as_string();
        if (const auto* v = ev.get("to")) e.to = v->as_string();
        if (const auto* v = ev.get("label")) e.label = v->as_string();
        if (const auto* v = ev.get("style")) e.style = v->as_string();
        e.source = parse_source_value(ev.get("source"));
        if (!e.from.empty() || !e.to.empty()) parsed.graph_edges.push_back(std::move(e));
      }
    }
    if (const auto* subs = g->get("subgraphs"); subs && subs->is_array()) {
      for (const auto& sv : *subs->as_array()) {
        if (!sv.is_object()) continue;
        AtlasGraphSubgraph sg;
        if (const auto* v = sv.get("id")) sg.id = v->as_string();
        if (const auto* v = sv.get("label")) sg.label = v->as_string();
        sg.members = parse_string_list(sv.get("members"));
        if (!sg.id.empty()) parsed.graph_subgraphs.push_back(std::move(sg));
      }
    }
  }

  out = std::move(parsed);
  return true;
}

const AtlasRegion* find_region(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  for (const auto& r : idx.regions) {
    if (r.id == id_or_alias) return &r;
  }
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& r : idx.regions) {
    if (to_lower(r.id) == needle || to_lower(r.title) == needle) return &r;
    for (const auto& a : r.aliases) {
      if (to_lower(a) == needle) return &r;
    }
  }
  return nullptr;
}

FoundBuilding find_building(const AtlasIndex& idx, std::string_view building_id_or_title,
                            std::string_view region_id_hint) {
  if (building_id_or_title.empty()) return {};
  const std::string needle = to_lower(trim(building_id_or_title));
  const std::string region_hint = to_lower(trim(region_id_hint));
  auto match_in_region = [&](const AtlasRegion& r) -> const AtlasBuilding* {
    for (const auto& b : r.buildings) {
      if (b.id == building_id_or_title) return &b;
    }
    for (const auto& b : r.buildings) {
      if (to_lower(b.id) == needle || to_lower(b.title) == needle) return &b;
    }
    return nullptr;
  };
  if (!region_hint.empty()) {
    for (const auto& r : idx.regions) {
      if (to_lower(r.id) == region_hint) {
        if (const auto* b = match_in_region(r)) return {&r, b};
      }
    }
  }
  for (const auto& r : idx.regions) {
    if (const auto* b = match_in_region(r)) return {&r, b};
  }
  return {};
}

const AtlasCharacter* find_character(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  for (const auto& c : idx.characters) {
    if (c.id == id_or_alias) return &c;
  }
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& c : idx.characters) {
    if (to_lower(c.id) == needle || to_lower(c.name) == needle) return &c;
    for (const auto& a : c.aliases) {
      if (to_lower(a) == needle) return &c;
    }
  }
  return nullptr;
}

const AtlasFaction* find_faction(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& f : idx.factions) {
    if (to_lower(f.id) == needle || to_lower(f.name) == needle) return &f;
  }
  return nullptr;
}

const AtlasGraphNode* find_graph_node(const AtlasIndex& idx, std::string_view id_or_mermaid) {
  if (id_or_mermaid.empty()) return nullptr;
  const std::string needle = to_lower(trim(id_or_mermaid));
  for (const auto& n : idx.graph_nodes) {
    if (to_lower(n.id) == needle || to_lower(n.mermaid_id) == needle ||
        to_lower(n.display) == needle) {
      return &n;
    }
  }
  return nullptr;
}

bool is_region_undecided(const AtlasRegion& region) {
  const std::string pc = to_lower(region.placement_confidence);
  const std::string cc = to_lower(region.coord_confidence);
  if (pc != "overseer" && pc != "doc") return true;
  if (cc != "overseer_reviewed") return true;
  for (const auto& link : region.characters) {
    if (link.role.empty()) return true;
    const std::string lc = to_lower(link.confidence);
    if (lc == "inferred" || lc == "open" || lc.empty()) return true;
  }
  return false;
}

bool is_character_undecided(const AtlasCharacter& ch) {
  const std::string c = to_lower(ch.confidence);
  if (c == "inferred" || c == "open" || c.empty()) return true;
  for (const auto& link : ch.links) {
    if (link.role.empty()) return true;
    const std::string lc = to_lower(link.confidence);
    if (lc == "inferred" || lc == "open" || lc.empty()) return true;
  }
  return false;
}

std::string display_role(std::string_view role) {
  const std::string cleaned = trim(role);
  return cleaned.empty() ? "?" : cleaned;
}

std::string display_confidence(std::string_view confidence) {
  const std::string c = to_lower(trim(confidence));
  if (c == "overseer") return "Overseer";
  if (c == "doc") return "Doc";
  if (c == "inferred") return "Inferred";
  if (c == "open") return "Open (?)";
  return "?";
}

std::string display_coord_confidence(std::string_view coord_confidence) {
  const std::string c = to_lower(trim(coord_confidence));
  if (c == "overseer_reviewed") return "Reviewed";
  if (c == "drafted") return "Drafted";
  return "?";
}

std::string format_source_summary(const SourceRef& ref) {
  if (ref.empty()) return "?";
  std::string out;
  if (!ref.file.empty()) {
    out = ref.file;
    if (ref.line > 0) out += ":" + std::to_string(ref.line);
    if (!ref.anchor.empty()) out += " " + ref.anchor;
    if (!ref.quote.empty()) out += " — \"" + ref.quote + "\"";
    return out;
  }
  if (!ref.raw_text.empty()) return ref.raw_text;
  if (!ref.anchor.empty()) return ref.anchor;
  if (!ref.quote.empty()) return "\"" + ref.quote + "\"";
  return "?";
}

std::string clean_lore_prose_for_display(std::string_view raw) {
  std::string out;
  out.reserve(raw.size());
  for (size_t i = 0; i < raw.size();) {
    if (i + 1 < raw.size() && ((raw[i] == '*' && raw[i + 1] == '*') ||
                               (raw[i] == '_' && raw[i + 1] == '_'))) {
      i += 2;
      continue;
    }
    out.push_back(raw[i]);
    ++i;
  }
  return trim(out);
}

bool is_portrait_provably_t0(const AtlasPortrait& portrait) {
  return to_lower(trim(portrait.tier)) == "t0";
}

PortraitVisualState portrait_visual_state(const AtlasPortrait& portrait, bool safe_share) {
  if (!portrait.available) return PortraitVisualState::Missing;
  if (safe_share && !is_portrait_provably_t0(portrait)) return PortraitVisualState::SafeMasked;
  if (is_portrait_provably_t0(portrait)) return PortraitVisualState::NormalT0;
  return PortraitVisualState::NormalHigherTier;
}

std::string portrait_request_path(const AtlasCharacter& ch, std::string_view size,
                                  bool safe_share) {
  const std::string sz = (to_lower(size) == "thumb") ? "thumb" : "full";
  const std::string safe_val = safe_share ? "1" : "0";
  const std::string& base_url = (sz == "thumb") ? ch.portrait.url_thumb : ch.portrait.url_full;
  if (!base_url.empty()) {
    const size_t qpos = base_url.find('?');
    const std::string route = (qpos == std::string::npos) ? base_url : base_url.substr(0, qpos);
    return route + "?size=" + sz + "&safe=" + safe_val;
  }
  if (ch.id.empty()) return {};
  return "/lore/portrait/" + ch.id + "?size=" + sz + "&safe=" + safe_val;
}

std::string portrait_tier_badge(const AtlasPortrait& portrait, bool safe_share) {
  switch (portrait_visual_state(portrait, safe_share)) {
    case PortraitVisualState::Missing:
      return "?";
    case PortraitVisualState::SafeMasked:
      return "T0 MASK";
    case PortraitVisualState::NormalT0:
      return "T0";
    case PortraitVisualState::NormalHigherTier: {
      const std::string t = trim(portrait.tier);
      return t.empty() ? "?" : t;
    }
  }
  return "?";
}

std::string character_initials(std::string_view display_name) {
  static const std::set<std::string> kSkipTitles = {
      "grand", "arbiter", "empress", "dr", "dr.", "the", "lady", "sir", "captain", "lieutenant",
  };
  std::vector<std::string> words;
  std::string cur;
  for (unsigned char c : display_name) {
    if (std::isalnum(c)) {
      cur.push_back(static_cast<char>(c));
    } else if (!cur.empty()) {
      words.push_back(cur);
      cur.clear();
    }
  }
  if (!cur.empty()) words.push_back(cur);

  for (const auto& w : words) {
    if (kSkipTitles.count(to_lower(w)) == 0) {
      std::string out;
      out.push_back(static_cast<char>(std::toupper(static_cast<unsigned char>(w[0]))));
      if (w.size() >= 2) {
        out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(w[1]))));
      }
      return out;
    }
  }
  if (!words.empty()) {
    std::string out;
    out.push_back(static_cast<char>(std::toupper(static_cast<unsigned char>(words[0][0]))));
    if (words[0].size() >= 2) {
      out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(words[0][1]))));
    }
    return out;
  }
  return "?";
}

std::string picked_pin_medallion_rel_path(std::string_view region_id) {
  const std::string id = to_lower(trim(region_id));
  if (id == "annex") return "game/art/concepts/world-map/pins/annex-2.jpg";
  if (id == "eastern_empire") return "game/art/concepts/world-map/pins/eastern-empire-2.jpg";
  if (id == "feline_homeland") return "game/art/concepts/world-map/pins/feline-homeland-1.jpg";
  if (id == "human_homeland") return "game/art/concepts/world-map/pins/human-homeland-1.jpg";
  if (id == "iron_conservatory") return "game/art/concepts/world-map/pins/iron-conservatory-1.jpg";
  if (id == "eastern_island_offshoot")
    return "game/art/concepts/world-map/pins/island-offshoot-1.jpg";
  if (id == "species_meeting_ground")
    return "game/art/concepts/world-map/pins/meeting-ground-2.jpg";
  if (id == "quicksilver_gallery")
    return "game/art/concepts/world-map/pins/quicksilver-gallery-1.jpg";
  if (id == "sovereign_sanctum") return "game/art/concepts/world-map/pins/sovereign-sanctum-1.jpg";
  if (id == "twins_homeland") return "game/art/concepts/world-map/pins/twins-homeland-1.jpg";
  return {};
}

std::vector<OpenGapItem> collect_open_gaps(const AtlasIndex& idx) {
  std::vector<OpenGapItem> out;
  for (const auto& r : idx.regions) {
    if (!is_region_undecided(r)) continue;
    std::string reason;
    if (to_lower(r.placement_confidence) != "overseer" &&
        to_lower(r.placement_confidence) != "doc") {
      reason = "Placement: " + display_confidence(r.placement_confidence);
    }
    if (to_lower(r.coord_confidence) != "overseer_reviewed") {
      if (!reason.empty()) reason += " · ";
      reason += "Coords: " + display_coord_confidence(r.coord_confidence);
    }
    for (const auto& cl : r.characters) {
      if (cl.role.empty()) {
        if (!reason.empty()) reason += " · ";
        reason += "Untyped link (?)";
        break;
      }
    }
    out.push_back({"pin", r.id, r.title, reason.empty() ? "Undecided" : reason});
  }
  for (const auto& ch : idx.characters) {
    std::string reason;
    const std::string c = to_lower(ch.confidence);
    if (c == "inferred" || c == "open" || c.empty()) {
      reason = "Confidence: " + display_confidence(ch.confidence);
    } else if (is_character_undecided(ch)) {
      bool untyped = false;
      for (const auto& link : ch.links) {
        if (link.role.empty()) untyped = true;
      }
      reason = untyped ? "Untyped region link (?)" : "Inferred / open region link";
    }
    if (!ch.portrait.available) {
      if (!reason.empty()) reason += " · ";
      reason += "No portrait (?)";
    }
    if (ch.squad == 2 && ch.lore.empty()) {
      if (!reason.empty()) reason += " · ";
      reason += "Missing §5 lore";
    }
    if (!reason.empty()) {
      out.push_back({"who", ch.id, ch.name, reason});
    }
  }
  return out;
}

namespace {

// One clause or comma part of a label is mechanics when it names a GDD rule:
// [H] numbers, stages, pair gates ("Field notes gate"), romance-route or parity notes.
bool is_mechanics_segment(std::string_view segment) {
  const std::string lower = to_lower(trim(segment));
  if (lower.empty()) return false;
  static constexpr const char* kTokens[] = {
      "[h]", "pair-gate", "pair gate", "card cost", "deck", "hp ", "damage", "debuff",
      "shield", "mana", "energy", "stage-1", "stage-2", "stage-3", "stage 1", "stage 2",
      "stage 3", "boss 1", "boss 2", "boss 3", "boss 4", "gdd", "romance optional",
      "parity",
  };
  for (const char* tok : kTokens) {
    if (lower.find(tok) != std::string::npos) return true;
  }
  // Pair-gate titles: "Sterile field gate", "Rain on Steel gate".
  const std::string_view gate = " gate";
  return lower.size() > gate.size() &&
         lower.compare(lower.size() - gate.size(), gate.size(), gate) == 0;
}

std::vector<std::string> split_on(std::string_view text, char sep) {
  std::vector<std::string> out;
  size_t start = 0;
  for (size_t i = 0; i <= text.size(); ++i) {
    if (i == text.size() || text[i] == sep) {
      out.push_back(trim(text.substr(start, i - start)));
      start = i + 1;
    }
  }
  return out;
}

}  // namespace

std::string lore_label(std::string_view text) {
  std::string out;
  for (const auto& clause : split_on(text, ';')) {
    std::string kept;
    for (const auto& part : split_on(clause, ',')) {
      if (part.empty() || is_mechanics_segment(part)) continue;
      if (!kept.empty()) kept += ", ";
      kept += part;
    }
    if (kept.empty()) continue;
    if (!out.empty()) out += "; ";
    out += kept;
  }
  return out;
}

bool is_mechanics_text(std::string_view text) {
  for (const auto& clause : split_on(text, ';')) {
    for (const auto& part : split_on(clause, ',')) {
      if (is_mechanics_segment(part)) return true;
    }
  }
  return false;
}

bool is_causeway_member_id(std::string_view region_id) {
  const std::string id = to_lower(region_id);
  return id == "iron_conservatory" || id == "quicksilver_gallery" || id == "annex";
}

std::vector<const AtlasRegion*> causeway_cluster_members(const AtlasIndex& idx) {
  static constexpr const char* kCanonicalOrder[] = {
      "iron_conservatory",
      "quicksilver_gallery",
      "annex",
  };
  std::vector<const AtlasRegion*> out;
  std::set<std::string> seen;
  for (const char* id : kCanonicalOrder) {
    if (const auto* r = find_region(idx, id)) {
      out.push_back(r);
      seen.insert(r->id);
    }
  }
  // Include any additional regions clustered closely on the Causeway island.
  for (const auto& r : idx.regions) {
    if (seen.count(r.id) || !r.has_uv) continue;
    const double du = r.world_u - 0.608;
    const double dv = r.world_v - 0.254;
    if (std::hypot(du, dv) <= 0.045) {
      out.push_back(&r);
      seen.insert(r.id);
    }
  }
  return out;
}

std::vector<CharacterRegionLink> regions_for_character(const AtlasIndex& idx,
                                                       std::string_view character_id) {
  std::vector<CharacterRegionLink> out;
  const std::string cid = to_lower(character_id);
  if (cid.empty()) return out;

  std::set<std::string> seen;
  if (const auto* ch = find_character(idx, cid)) {
    for (const auto& l : ch->links) {
      const std::string key = to_lower(l.region_id) + "|" + to_lower(l.role);
      if (seen.insert(key).second) out.push_back(l);
    }
  }
  for (const auto& r : idx.regions) {
    for (const auto& cl : r.characters) {
      if (to_lower(cl.character_id) != cid) continue;
      const std::string key = to_lower(r.id) + "|" + to_lower(cl.role);
      if (seen.insert(key).second) {
        CharacterRegionLink back;
        back.region_id = r.id;
        back.role = cl.role;
        back.confidence = cl.confidence;
        back.source = cl.source;
        out.push_back(std::move(back));
      }
    }
  }
  return out;
}

std::vector<const AtlasGraphEdge*> edges_for_entity(const AtlasIndex& idx,
                                                    std::string_view entity_id) {
  std::vector<const AtlasGraphEdge*> out;
  const std::string eid = to_lower(entity_id);
  if (eid.empty()) return out;
  for (const auto& e : idx.graph_edges) {
    if (to_lower(e.from) == eid || to_lower(e.to) == eid) {
      out.push_back(&e);
    }
  }
  return out;
}

std::vector<const AtlasFaction*> factions_for_character(const AtlasIndex& idx,
                                                        std::string_view character_id) {
  std::vector<const AtlasFaction*> out;
  const std::string cid = to_lower(character_id);
  if (cid.empty()) return out;
  for (const auto& f : idx.factions) {
    for (const auto& m : f.members) {
      if (to_lower(m) == cid) {
        out.push_back(&f);
        break;
      }
    }
  }
  return out;
}

AtlasRoute parse_atlas_route(const rp::dashboard::NavigationRequest& req) {
  AtlasRoute route;
  if (auto it = req.params.find("view"); it != req.params.end()) {
    const std::string raw = trim(it->second);
    const std::string low = to_lower(raw);
    if (low == "graph") {
      route.view = AtlasViewMode::Graph;
      route.has_view_mode = true;
    } else if (low == "map") {
      route.view = AtlasViewMode::Map;
      route.has_view_mode = true;
    } else if (!raw.empty()) {
      route.saved_view_name = raw;
    }
  }
  if (auto it = req.params.find("pin"); it != req.params.end()) {
    route.pin_id = trim(it->second);
  }
  if (auto it = req.params.find("who"); it != req.params.end()) {
    route.who_id = trim(it->second);
  }
  return route;
}

std::string format_atlas_pin_uri(std::string_view pin_id, AtlasViewMode view) {
  rp::dashboard::NavigationRequest req;
  req.screen_id = "atlas";
  if (!pin_id.empty()) req.params["pin"] = std::string(pin_id);
  if (view == AtlasViewMode::Graph) req.params["view"] = "graph";
  return rp::dashboard::format_navigation_uri(req);
}

std::string format_atlas_character_uri(std::string_view who_id, AtlasViewMode view) {
  rp::dashboard::NavigationRequest req;
  req.screen_id = "atlas";
  if (!who_id.empty()) req.params["who"] = std::string(who_id);
  if (view == AtlasViewMode::Graph) req.params["view"] = "graph";
  return rp::dashboard::format_navigation_uri(req);
}

ResolvedSourcePath resolve_source_path(const std::filesystem::path& repo_root,
                                       std::string_view relative_file) {
  ResolvedSourcePath res;
  const std::string cleaned = trim(relative_file);
  if (cleaned.empty()) {
    res.reason = "No cited source file on this entry.";
    return res;
  }
  if (cleaned[0] == '/' || cleaned[0] == '\\' || cleaned[0] == '~') {
    res.reason = "Source path is outside the repo (box-only/absolute path): " + cleaned;
    return res;
  }
  const std::filesystem::path rel(cleaned);
  for (const auto& part : rel) {
    if (part == "..") {
      res.reason = "Refused parent-directory traversal in source path.";
      return res;
    }
  }
  if (repo_root.empty()) {
    res.reason = "Repository root is not configured.";
    return res;
  }

  std::error_code ec;
  const std::filesystem::path canonical_root = std::filesystem::weakly_canonical(repo_root, ec);
  const std::filesystem::path candidate =
      std::filesystem::weakly_canonical(canonical_root / rel, ec);
  if (ec) {
    res.reason = "Failed to resolve source path inside repository.";
    return res;
  }
  const std::string root_str = canonical_root.string();
  const std::string cand_str = candidate.string();
  if (cand_str != root_str &&
      (cand_str.size() <= root_str.size() || cand_str.compare(0, root_str.size(), root_str) != 0 ||
       cand_str[root_str.size()] != std::filesystem::path::preferred_separator)) {
    res.reason = "Source path resolves outside repository root.";
    return res;
  }

  res.ok = true;
  res.absolute_path = candidate;
  res.exists = std::filesystem::is_regular_file(candidate, ec);
  if (!res.exists) {
    res.reason = "Cited file not found in checkout: " + cleaned;
  }
  return res;
}

int locate_source_line(const std::filesystem::path& file_path, const SourceRef& ref) {
  if (ref.line > 0) return ref.line;
  std::ifstream in(file_path);
  if (!in.is_open()) return 1;

  std::string target_anchor = ref.anchor;
  if (!target_anchor.empty() && target_anchor[0] == '#') target_anchor.erase(0, 1);
  target_anchor = to_lower(target_anchor);

  const std::string quote_lower = to_lower(trim(ref.quote));

  int anchor_line = 0;
  int quote_line = 0;
  std::string line;
  int lineno = 0;
  while (std::getline(in, line)) {
    ++lineno;
    if (quote_line == 0 && !quote_lower.empty()) {
      if (to_lower(line).find(quote_lower) != std::string::npos) {
        quote_line = lineno;
      }
    }
    if (anchor_line == 0 && !target_anchor.empty() && !line.empty() && line[0] == '#') {
      size_t p = 0;
      while (p < line.size() && (line[p] == '#' || line[p] == ' ')) ++p;
      if (slugify_heading(line.substr(p)) == target_anchor) {
        anchor_line = lineno;
      }
    }
    if (quote_line > 0 && (target_anchor.empty() || anchor_line > 0)) break;
  }
  if (quote_line > 0) return quote_line;
  if (anchor_line > 0) return anchor_line;
  return 1;
}

std::string format_lore_fetch_error(int http_status, std::string_view transport_error,
                                    std::string_view raw_body) {
  if (http_status == 0) {
    const std::string err = trim(transport_error);
    return "Control server unreachable while loading /lore/index" +
           (err.empty() ? "." : (": " + err));
  }
  // Extract JSON {"error": "..."} if present without crashing on non-JSON bodies.
  JsonValue body;
  std::string parse_err;
  if (!raw_body.empty() && JsonParser(raw_body).parse(body, &parse_err) && body.is_object()) {
    if (const auto* err = body.get("error"); err && err->is_string() && !err->as_string().empty()) {
      return "Lore index error (HTTP " + std::to_string(http_status) + "): " + err->as_string();
    }
    if (const auto* detail = body.get("detail");
        detail && detail->is_string() && !detail->as_string().empty()) {
      return "Lore index error (HTTP " + std::to_string(http_status) +
             "): " + detail->as_string();
    }
  }
  return "Failed to load /lore/index (HTTP " + std::to_string(http_status) + ").";
}

}  // namespace rp::dashboard::atlas_shell
