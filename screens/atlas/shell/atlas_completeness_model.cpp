#include "dashboard/screens/atlas/shell/atlas_completeness_model.hpp"

#include <algorithm>
#include <cctype>
#include <set>

namespace rp::dashboard::atlas_shell {
namespace {

constexpr const char* kWorldMapFile = "game/data/world_map/world_map.json";
constexpr const char* kLoreBibleFile = "docs/design/bibles/lore_bible.md";
constexpr const char* kSection7Anchor = "#7-relationship-map";

std::string to_lower(std::string_view text) {
  std::string out(text);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

bool is_text_openable_path(std::string_view path) {
  if (path.empty()) return false;
  const std::string lower = to_lower(path);
  auto ends_with = [&](std::string_view suf) {
    return lower.size() >= suf.size() &&
           lower.compare(lower.size() - suf.size(), suf.size(), suf) == 0;
  };
  return ends_with(".md") || ends_with(".json") || ends_with(".txt") || ends_with(".yml") ||
         ends_with(".yaml");
}

std::string short_source_cite(const SourceRef& ref) {
  if (!ref.file.empty()) {
    std::string out = concordance_file_basename(ref.file);
    if (!ref.anchor.empty()) {
      out += ref.anchor;
    } else if (ref.line > 0) {
      out += ":" + std::to_string(ref.line);
    }
    return out;
  }
  if (!ref.raw_text.empty()) return ref.raw_text;
  return "?";
}

void attach_source(CompletenessItem& item, const SourceRef& ref) {
  if (is_text_openable_path(ref.file)) {
    item.open_file = ref.file;
    item.open_anchor = ref.anchor;
    item.open_line = ref.line;
  }
}

void attach_file(CompletenessItem& item, std::string file, std::string anchor = {}, int line = 0) {
  if (is_text_openable_path(file)) {
    item.open_file = std::move(file);
    item.open_anchor = std::move(anchor);
    item.open_line = line;
  }
}

void finalize_counts(EntityCompleteness& out) {
  out.present_count = 0;
  out.missing_count = 0;
  out.applicable_count = 0;
  out.pending_count = 0;
  out.missing_labels.clear();
  for (const auto& item : out.items) {
    switch (item.status) {
      case CompletenessStatus::Present:
        ++out.present_count;
        ++out.applicable_count;
        break;
      case CompletenessStatus::Missing:
        ++out.missing_count;
        ++out.applicable_count;
        out.missing_labels.push_back(item.label);
        break;
      case CompletenessStatus::Pending:
        ++out.pending_count;
        break;
      case CompletenessStatus::NotApplicable:
        break;
    }
  }
}

CompletenessItem eval_section7_edges(const AtlasIndex& idx, std::string_view entity_id,
                                     bool applicable) {
  CompletenessItem item;
  item.id = CompletenessItemId::Section7Edges;
  item.label = "§7 edges";
  if (!applicable) {
    item.status = CompletenessStatus::NotApplicable;
    item.detail = "Not applicable";
    return item;
  }

  const auto edges = edges_for_entity(idx, entity_id);
  if (!edges.empty()) {
    item.status = CompletenessStatus::Present;
    item.detail = std::to_string(edges.size()) +
                  (edges.size() == 1 ? " §7 edge" : " §7 edges");
    if (!edges[0]->source.file.empty()) {
      attach_source(item, edges[0]->source);
    } else {
      attach_file(item, kLoreBibleFile, kSection7Anchor, 0);
    }
  } else {
    item.status = CompletenessStatus::Missing;
    item.detail = "No §7 relationship edges";
    attach_file(item, kLoreBibleFile, kSection7Anchor, 0);
  }
  return item;
}

CompletenessItem eval_open_questions(const CompletenessFeeds& feeds, std::string_view entity_id,
                                     std::string_view display_name, std::string_view kind_hint) {
  CompletenessItem item;
  item.id = CompletenessItemId::OpenQuestions;
  item.label = "Open questions";
  if (!feeds.open_questions_loaded || !feeds.open_questions) {
    item.status = CompletenessStatus::Pending;
    item.detail = "Loading /lore/open-questions…";
    return item;
  }

  const EntityOpenQuestionsSummary sum =
      summarize_entity_open_questions(*feeds.open_questions, entity_id, display_name, kind_hint);
  if (sum.count == 0) {
    item.status = CompletenessStatus::Present;
    item.detail = "0 open questions";
    return item;
  }

  item.status = CompletenessStatus::Missing;
  std::string det = std::to_string(sum.count) +
                    (sum.count == 1 ? " open question" : " open questions");
  if (!sum.oldest_date.empty() && !feeds.ref_date_iso.empty()) {
    const std::string age = format_question_age(sum.oldest_date, feeds.ref_date_iso);
    if (!age.empty() && age != "?") det += " (oldest " + age + ")";
  }
  item.detail = std::move(det);

  // Link Open Source to the first matching open question with a real repo file.
  for (const auto& grp : feeds.open_questions->groups) {
    if (!open_question_group_matches_entity(grp, entity_id, display_name)) continue;
    for (const auto& q : grp.questions) {
      if (is_text_openable_path(q.file)) {
        attach_file(item, q.file, q.anchor, q.line);
        return item;
      }
    }
  }
  return item;
}

CompletenessItem eval_doc_mentions(const CompletenessFeeds& feeds, std::string_view entity_id,
                                   std::string_view group_hint) {
  CompletenessItem item;
  item.id = CompletenessItemId::DocMentions;
  item.label = "Doc mentions";
  if (!feeds.concordance_loaded || !feeds.concordance) {
    item.status = CompletenessStatus::Pending;
    item.detail = "Loading /lore/concordance…";
    return item;
  }

  const ConcordanceEntityMentions m =
      collect_entity_mentions(*feeds.concordance, entity_id, group_hint);
  if (m.total_occurrences > 0) {
    item.status = CompletenessStatus::Present;
    item.detail = std::to_string(m.total_occurrences) +
                  (m.total_occurrences == 1 ? " mention in " : " mentions in ") +
                  std::to_string(m.file_groups.size()) +
                  (m.file_groups.size() == 1 ? " doc" : " docs");
    if (!m.file_groups.empty() && !m.file_groups[0].occurrences.empty()) {
      const auto& first = m.file_groups[0].occurrences[0];
      attach_file(item, first.file, first.anchor, first.line);
    }
  } else {
    item.status = CompletenessStatus::Missing;
    item.detail = "0 doc mentions in concordance";
  }
  return item;
}

CompletenessItem eval_broken_doc_links(const CompletenessFeeds& feeds, std::string_view entity_id,
                                       std::string_view group_hint,
                                       const std::vector<std::string>& extra_files) {
  CompletenessItem item;
  item.id = CompletenessItemId::BrokenDocLinks;
  item.label = "Broken doc links";
  if (!feeds.docs_health_loaded || !feeds.docs_health || !feeds.concordance_loaded ||
      !feeds.concordance) {
    item.status = CompletenessStatus::Pending;
    item.detail = "Loading /lore/docs-links…";
    return item;
  }

  std::set<std::string> files_set;
  for (const auto& f : mentioned_files_for_entity(*feeds.concordance, entity_id, group_hint)) {
    if (!f.empty()) files_set.insert(f);
  }
  for (const auto& f : extra_files) {
    if (!f.empty()) files_set.insert(f);
  }

  if (files_set.empty()) {
    item.status = CompletenessStatus::Present;
    item.detail = "0 broken doc links";
    return item;
  }

  DocsHealthFilter filter;
  filter.include_archive = false;
  filter.filter_by_files = true;
  filter.allowed_files.assign(files_set.begin(), files_set.end());
  const DocsHealthView view = build_docs_health_view(*feeds.docs_health, filter);

  if (view.total_findings == 0) {
    item.status = CompletenessStatus::Present;
    item.detail = "0 broken links across " + std::to_string(files_set.size()) +
                  (files_set.size() == 1 ? " doc" : " docs");
  } else {
    item.status = CompletenessStatus::Missing;
    item.detail = std::to_string(view.total_findings) +
                  (view.total_findings == 1 ? " broken link in " : " broken links in ") +
                  std::to_string(view.file_groups.size()) +
                  (view.file_groups.size() == 1 ? " doc" : " docs");
    if (!view.file_groups.empty() && !view.file_groups[0].findings.empty()) {
      const auto& first = view.file_groups[0].findings[0];
      attach_file(item, first.source, {}, first.line);
    }
  }
  return item;
}

bool is_undecided_conf(std::string_view conf) {
  const std::string c = to_lower(conf);
  return c.empty() || c == "inferred" || c == "open" || c == "unknown";
}

}  // namespace

const CompletenessItem* EntityCompleteness::find_item(CompletenessItemId item_id) const {
  for (const auto& item : items) {
    if (item.id == item_id) return &item;
  }
  return nullptr;
}

EntityCompleteness evaluate_character_completeness(const AtlasIndex& idx,
                                                   const AtlasCharacter& ch,
                                                   const CompletenessFeeds& feeds) {
  EntityCompleteness out;
  out.kind = CompletenessEntityKind::Character;
  out.id = ch.id;
  out.display_name = ch.name.empty() ? ch.id : ch.name;
  out.subtitle = ch.kind.empty() ? "character" : ch.kind;

  // 1. Portrait & tier.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::Portrait;
    item.label = "Portrait & tier";
    if (ch.portrait.available && !ch.portrait.tier.empty()) {
      item.status = CompletenessStatus::Present;
      item.detail = ch.portrait.tier;
      if (!ch.portrait.path.empty()) {
        item.detail += " · " + concordance_file_basename(ch.portrait.path);
      }
      attach_source(item, ch.portrait.source);
    } else if (ch.portrait.available) {
      item.status = CompletenessStatus::Missing;
      item.detail = "Portrait mapped, tier unknown (?)";
      attach_source(item, ch.portrait.source);
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "No portrait mapped";
      if (!ch.brief.file.empty()) {
        attach_source(item, ch.brief);
      } else if (!ch.lore.file.empty()) {
        attach_source(item, ch.lore);
      }
    }
    out.items.push_back(std::move(item));
  }

  // 2. Brief.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::Brief;
    item.label = "Brief";
    if (!ch.brief.file.empty()) {
      item.status = CompletenessStatus::Present;
      item.detail = short_source_cite(ch.brief);
      attach_source(item, ch.brief);
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "No character brief";
      if (!ch.lore.file.empty()) {
        attach_source(item, ch.lore);
      } else if (!ch.squad_source.file.empty()) {
        attach_source(item, ch.squad_source);
      }
    }
    out.items.push_back(std::move(item));
  }

  // 3. Bible section.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::BibleSection;
    item.label = "Bible section";
    if (!ch.lore.file.empty()) {
      item.status = CompletenessStatus::Present;
      item.detail = short_source_cite(ch.lore);
      attach_source(item, ch.lore);
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = ch.squad_source.file.empty() ? "No lore bible section"
                                                 : "No lore bible section (squad roster only)";
      if (!ch.squad_source.file.empty()) {
        attach_source(item, ch.squad_source);
      } else if (!ch.brief.file.empty()) {
        attach_source(item, ch.brief);
      }
    }
    out.items.push_back(std::move(item));
  }

  // 4. §7 edges.
  out.items.push_back(eval_section7_edges(idx, ch.id, true));

  // 5. Home pin.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::HomePin;
    item.label = "Home pin";
    const AtlasRegion* primary_region = nullptr;
    std::string role;
    SourceRef link_source;
    if (!ch.links.empty()) {
      primary_region = find_region(idx, ch.links[0].region_id);
      role = ch.links[0].role;
      link_source = ch.links[0].source;
      for (const auto& lk : ch.links) {
        if (to_lower(lk.role) == "origin") {
          primary_region = find_region(idx, lk.region_id);
          role = lk.role;
          link_source = lk.source;
          break;
        }
      }
    }
    if (!primary_region) {
      for (const auto& r : idx.regions) {
        for (const auto& rc : r.characters) {
          if (rc.character_id == ch.id) {
            primary_region = &r;
            role = rc.role;
            link_source = rc.source;
            break;
          }
        }
        if (primary_region) break;
      }
    }
    if (primary_region) {
      item.status = CompletenessStatus::Present;
      item.detail = primary_region->title + " (" + display_role(role) + ")";
      if (is_text_openable_path(link_source.file)) {
        attach_source(item, link_source);
      } else {
        attach_file(item, kWorldMapFile);
      }
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "No home pin on world map";
      attach_file(item, kWorldMapFile);
    }
    out.items.push_back(std::move(item));
  }

  // 6. Open questions (#302).
  out.items.push_back(eval_open_questions(feeds, ch.id, out.display_name, "character"));

  // 7. Doc mentions (#301).
  out.items.push_back(eval_doc_mentions(feeds, ch.id, "character"));

  // 8. Broken doc links (#307).
  std::vector<std::string> extra_docs;
  if (!ch.brief.file.empty()) extra_docs.push_back(ch.brief.file);
  if (!ch.lore.file.empty()) extra_docs.push_back(ch.lore.file);
  if (!ch.squad_source.file.empty()) extra_docs.push_back(ch.squad_source.file);
  out.items.push_back(eval_broken_doc_links(feeds, ch.id, "character", extra_docs));

  finalize_counts(out);
  return out;
}

EntityCompleteness evaluate_region_completeness(const AtlasIndex& idx, const AtlasRegion& r,
                                                const CompletenessFeeds& feeds) {
  EntityCompleteness out;
  out.kind = CompletenessEntityKind::Region;
  out.id = r.id;
  out.display_name = r.title.empty() ? r.id : r.title;
  out.subtitle = "region";

  // 1-2. Portrait & Brief: not applicable to regions.
  out.items.push_back({CompletenessItemId::Portrait, "Portrait & tier",
                       CompletenessStatus::NotApplicable, "Not applicable to regions", {}, {}, 0});
  out.items.push_back({CompletenessItemId::Brief, "Brief", CompletenessStatus::NotApplicable,
                       "Not applicable to regions", {}, {}, 0});

  // 3. Bible / canon source.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::BibleSection;
    item.label = "Bible section";
    const bool decided_place = !is_undecided_conf(r.placement_confidence);
    if (!r.source.empty() && decided_place) {
      item.status = CompletenessStatus::Present;
      item.detail = short_source_cite(r.source);
      if (is_text_openable_path(r.source.file)) {
        attach_source(item, r.source);
      } else {
        attach_file(item, kWorldMapFile);
      }
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "Placement " + display_confidence(r.placement_confidence) +
                    " — unconfirmed source";
      attach_file(item, kWorldMapFile);
    }
    out.items.push_back(std::move(item));
  }

  // 4. §7 edges.
  out.items.push_back(eval_section7_edges(idx, r.id, true));

  // 5. Home pin / coordinates.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::HomePin;
    item.label = "Home pin";
    const bool coord_reviewed = to_lower(r.coord_confidence) == "overseer_reviewed";
    const bool place_decided = !is_undecided_conf(r.placement_confidence);
    if (r.has_uv && place_decided && coord_reviewed) {
      item.status = CompletenessStatus::Present;
      item.detail = "Placed (" + display_confidence(r.placement_confidence) + " / " +
                    display_coord_confidence(r.coord_confidence) + ")";
    } else {
      item.status = CompletenessStatus::Missing;
      if (!r.has_uv) {
        item.detail = "Missing map coordinates";
      } else if (!place_decided) {
        item.detail = "Placement " + display_confidence(r.placement_confidence) + " · spot " +
                      display_coord_confidence(r.coord_confidence);
      } else {
        item.detail = "Coordinates " + display_coord_confidence(r.coord_confidence) +
                      " (not overseer-reviewed)";
      }
    }
    attach_file(item, kWorldMapFile);
    out.items.push_back(std::move(item));
  }

  // 6-8. Open questions, doc mentions, broken doc links.
  out.items.push_back(eval_open_questions(feeds, r.id, out.display_name, "region"));
  out.items.push_back(eval_doc_mentions(feeds, r.id, "region"));
  std::vector<std::string> extra_docs;
  if (!r.source.file.empty()) extra_docs.push_back(r.source.file);
  out.items.push_back(eval_broken_doc_links(feeds, r.id, "region", extra_docs));

  finalize_counts(out);
  return out;
}

EntityCompleteness evaluate_faction_completeness(const AtlasIndex& idx, const AtlasFaction& fac,
                                                 const CompletenessFeeds& feeds) {
  EntityCompleteness out;
  out.kind = CompletenessEntityKind::Faction;
  out.id = fac.id;
  out.display_name = fac.name.empty() ? fac.id : fac.name;
  out.subtitle = "faction";

  out.items.push_back({CompletenessItemId::Portrait, "Portrait & tier",
                       CompletenessStatus::NotApplicable, "Not applicable to factions", {}, {}, 0});
  out.items.push_back({CompletenessItemId::Brief, "Brief", CompletenessStatus::NotApplicable,
                       "Not applicable to factions", {}, {}, 0});

  // 3. Bible section.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::BibleSection;
    item.label = "Bible section";
    if (!fac.source.file.empty()) {
      item.status = CompletenessStatus::Present;
      item.detail = short_source_cite(fac.source);
      attach_source(item, fac.source);
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "No lore bible section";
    }
    out.items.push_back(std::move(item));
  }

  // 4. §7 edges.
  out.items.push_back(eval_section7_edges(idx, fac.id, true));

  // 5. Home pin (via pinned members or matching region).
  {
    CompletenessItem item;
    item.id = CompletenessItemId::HomePin;
    item.label = "Home pin";
    const AtlasRegion* linked = nullptr;
    for (const auto& mid : fac.members) {
      if (const AtlasCharacter* ch = find_character(idx, mid)) {
        if (!ch->links.empty()) {
          linked = find_region(idx, ch->links[0].region_id);
          if (linked) break;
        }
      }
    }
    if (linked) {
      item.status = CompletenessStatus::Present;
      item.detail = linked->title + " (via member)";
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "No pinned home region";
    }
    attach_file(item, kWorldMapFile);
    out.items.push_back(std::move(item));
  }

  // 6-8. Open questions, doc mentions, broken doc links.
  out.items.push_back(eval_open_questions(feeds, fac.id, out.display_name, "faction"));
  out.items.push_back(eval_doc_mentions(feeds, fac.id, "faction"));
  std::vector<std::string> extra_docs;
  if (!fac.source.file.empty()) extra_docs.push_back(fac.source.file);
  out.items.push_back(eval_broken_doc_links(feeds, fac.id, "faction", extra_docs));

  finalize_counts(out);
  return out;
}

EntityCompleteness evaluate_building_completeness(const AtlasIndex& idx,
                                                  const AtlasRegion& parent_region,
                                                  const AtlasBuilding& b,
                                                  const CompletenessFeeds& feeds) {
  EntityCompleteness out;
  out.kind = CompletenessEntityKind::Building;
  out.id = b.id;
  out.parent_region_id = parent_region.id;
  out.display_name = b.title.empty() ? b.id : b.title;
  out.subtitle = "building · " + (parent_region.title.empty() ? parent_region.id : parent_region.title);

  out.items.push_back({CompletenessItemId::Portrait, "Portrait & tier",
                       CompletenessStatus::NotApplicable, "Not applicable to buildings", {}, {},
                       0});
  out.items.push_back({CompletenessItemId::Brief, "Brief", CompletenessStatus::NotApplicable,
                       "Not applicable to buildings", {}, {}, 0});

  // 3. Bible / brief source.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::BibleSection;
    item.label = "Bible section";
    const bool decided_place = !is_undecided_conf(b.placement_confidence);
    if (!b.source.empty() && decided_place) {
      item.status = CompletenessStatus::Present;
      item.detail = short_source_cite(b.source);
      if (is_text_openable_path(b.source.file)) {
        attach_source(item, b.source);
      } else {
        attach_file(item, kWorldMapFile);
      }
    } else {
      item.status = CompletenessStatus::Missing;
      item.detail = "Placement " + display_confidence(b.placement_confidence) +
                    " — unconfirmed source";
      attach_file(item, kWorldMapFile);
    }
    out.items.push_back(std::move(item));
  }

  // 4. §7 edges (buildings are not §7 graph nodes).
  out.items.push_back(eval_section7_edges(idx, b.id, false));

  // 5. Home pin / building coordinates + kind.
  {
    CompletenessItem item;
    item.id = CompletenessItemId::HomePin;
    item.label = "Home pin";
    const bool coord_reviewed = to_lower(b.coord_confidence) == "overseer_reviewed";
    const bool place_decided = !is_undecided_conf(b.placement_confidence);
    if (b.has_uv && !b.kind.empty() && place_decided && coord_reviewed) {
      item.status = CompletenessStatus::Present;
      item.detail = parent_region.title + " (" + b.kind + ", overseer-reviewed)";
    } else {
      item.status = CompletenessStatus::Missing;
      if (!b.has_uv) {
        item.detail = "Missing building map coordinates";
      } else if (b.kind.empty()) {
        item.detail = "Building kind unknown (?)";
      } else if (!place_decided) {
        item.detail = "Placement " + display_confidence(b.placement_confidence) + " · spot " +
                      display_coord_confidence(b.coord_confidence);
      } else {
        item.detail = "Coordinates " + display_coord_confidence(b.coord_confidence) +
                      " (not overseer-reviewed)";
      }
    }
    attach_file(item, kWorldMapFile);
    out.items.push_back(std::move(item));
  }

  // 6-8. Open questions, doc mentions, broken doc links.
  out.items.push_back(eval_open_questions(feeds, b.id, out.display_name, "building"));
  out.items.push_back(eval_doc_mentions(feeds, b.id, "building"));
  std::vector<std::string> extra_docs;
  if (!b.source.file.empty()) extra_docs.push_back(b.source.file);
  out.items.push_back(eval_broken_doc_links(feeds, b.id, "building", extra_docs));

  finalize_counts(out);
  return out;
}

EntityCompleteness evaluate_entity_completeness(const AtlasIndex& idx,
                                                CompletenessEntityKind kind,
                                                std::string_view entity_id,
                                                std::string_view parent_region_id,
                                                const CompletenessFeeds& feeds) {
  switch (kind) {
    case CompletenessEntityKind::Character:
      if (const AtlasCharacter* ch = find_character(idx, entity_id)) {
        return evaluate_character_completeness(idx, *ch, feeds);
      }
      break;
    case CompletenessEntityKind::Region:
      if (const AtlasRegion* r = find_region(idx, entity_id)) {
        return evaluate_region_completeness(idx, *r, feeds);
      }
      break;
    case CompletenessEntityKind::Faction:
      if (const AtlasFaction* f = find_faction(idx, entity_id)) {
        return evaluate_faction_completeness(idx, *f, feeds);
      }
      break;
    case CompletenessEntityKind::Building: {
      const FoundBuilding fb = find_building(idx, entity_id, parent_region_id);
      if (fb.region && fb.building) {
        return evaluate_building_completeness(idx, *fb.region, *fb.building, feeds);
      }
      break;
    }
  }
  EntityCompleteness empty;
  empty.kind = kind;
  empty.id = std::string(entity_id);
  empty.display_name = std::string(entity_id);
  return empty;
}

std::vector<EntityCompleteness> build_completeness_ranking(const AtlasIndex& idx,
                                                           const CompletenessFeeds& feeds,
                                                           bool only_with_missing) {
  std::vector<EntityCompleteness> out;
  out.reserve(idx.characters.size() + idx.regions.size() + idx.factions.size() + 16);

  auto push_if = [&](EntityCompleteness c) {
    if (!only_with_missing || c.missing_count > 0) {
      out.push_back(std::move(c));
    }
  };

  for (const auto& ch : idx.characters) {
    push_if(evaluate_character_completeness(idx, ch, feeds));
  }
  for (const auto& r : idx.regions) {
    push_if(evaluate_region_completeness(idx, r, feeds));
    for (const auto& b : r.buildings) {
      push_if(evaluate_building_completeness(idx, r, b, feeds));
    }
  }
  for (const auto& f : idx.factions) {
    push_if(evaluate_faction_completeness(idx, f, feeds));
  }

  std::sort(out.begin(), out.end(),
            [](const EntityCompleteness& a, const EntityCompleteness& b) {
              if (a.missing_count != b.missing_count) return a.missing_count > b.missing_count;
              // Tie-break: lower completion ratio first (e.g. 2/5 before 4/8).
              const int a_lhs = a.present_count * std::max(1, b.applicable_count);
              const int b_lhs = b.present_count * std::max(1, a.applicable_count);
              if (a_lhs != b_lhs) return a_lhs < b_lhs;
              const std::string an = to_lower(a.display_name);
              const std::string bn = to_lower(b.display_name);
              if (an != bn) return an < bn;
              return a.id < b.id;
            });
  return out;
}

std::string format_completeness_header(const EntityCompleteness& c) {
  if (c.applicable_count == 0) return "What's missing";
  if (c.missing_count == 0 && c.pending_count == 0) {
    return "What's missing — " + std::to_string(c.present_count) + "/" +
           std::to_string(c.applicable_count) + " complete ✓";
  }
  std::string out = "What's missing — " + std::to_string(c.present_count) + "/" +
                    std::to_string(c.applicable_count) + " · " +
                    std::to_string(c.missing_count) + " missing";
  if (c.pending_count > 0) {
    out += " (" + std::to_string(c.pending_count) + " loading)";
  }
  return out;
}

std::string format_ranking_row_text(const EntityCompleteness& c) {
  std::string out = c.display_name + " (" + c.subtitle + ") — " +
                    std::to_string(c.missing_count) + " missing";
  if (!c.missing_labels.empty()) {
    out += ": ";
    for (size_t i = 0; i < c.missing_labels.size(); ++i) {
      if (i > 0) out += ", ";
      out += c.missing_labels[i];
    }
  }
  return out;
}

}  // namespace rp::dashboard::atlas_shell
