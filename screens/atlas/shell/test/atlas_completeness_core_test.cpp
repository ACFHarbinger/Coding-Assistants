#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/screens/atlas/shell/atlas_completeness_model.hpp"

namespace {

using rp::dashboard::atlas_shell::AtlasIndex;
using rp::dashboard::atlas_shell::CompletenessEntityKind;
using rp::dashboard::atlas_shell::CompletenessFeeds;
using rp::dashboard::atlas_shell::CompletenessItemId;
using rp::dashboard::atlas_shell::CompletenessStatus;
using rp::dashboard::atlas_shell::DocsHealthReport;
using rp::dashboard::atlas_shell::EntityCompleteness;
using rp::dashboard::atlas_shell::LoreConcordance;
using rp::dashboard::atlas_shell::OpenQuestionsReport;
using rp::dashboard::atlas_shell::build_completeness_ranking;
using rp::dashboard::atlas_shell::evaluate_entity_completeness;
using rp::dashboard::atlas_shell::format_completeness_header;
using rp::dashboard::atlas_shell::format_ranking_row_text;
using rp::dashboard::atlas_shell::parse_lore_concordance_json;
using rp::dashboard::atlas_shell::parse_lore_docs_links_json;
using rp::dashboard::atlas_shell::parse_lore_index_json;
using rp::dashboard::atlas_shell::parse_lore_open_questions_json;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS COMPLETENESS CORE TEST FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p, std::ios::binary);
  check(in.good(), "open fixture " + p.string());
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

std::filesystem::path repo_root() {
  return std::filesystem::path(__FILE__)
      .parent_path()
      .parent_path()
      .parent_path()
      .parent_path()
      .parent_path()
      .parent_path();
}

}  // namespace

int main() {
  const std::filesystem::path root = repo_root();
  const std::filesystem::path shell_fix =
      root / "dashboard" / "screens" / "atlas" / "shell" / "test" / "fixtures";

  AtlasIndex idx;
  std::string err;
  check(parse_lore_index_json(
            read_file(root / "control" / "test" / "fixtures" / "lore_index_v0.json"), idx, &err),
        "parse lore_index_v0.json: " + err);

  LoreConcordance conc;
  check(parse_lore_concordance_json(read_file(shell_fix / "lore_concordance_sample.json"), conc,
                                    &err),
        "parse lore_concordance_sample.json: " + err);

  OpenQuestionsReport oq;
  check(parse_lore_open_questions_json(read_file(shell_fix / "lore_open_questions_sample.json"), oq,
                                       &err),
        "parse lore_open_questions_sample.json: " + err);

  DocsHealthReport dh;
  check(parse_lore_docs_links_json(read_file(shell_fix / "lore_docs_links_sample.json"), dh, &err),
        "parse lore_docs_links_sample.json: " + err);

  CompletenessFeeds feeds;
  feeds.open_questions = &oq;
  feeds.open_questions_loaded = true;
  feeds.concordance = &conc;
  feeds.concordance_loaded = true;
  feeds.docs_health = &dh;
  feeds.docs_health_loaded = true;
  feeds.ref_date_iso = "2026-11-29";

  // 1. Charlotte (playable): portrait+tier, brief, bible, §7 edges, doc mentions present.
  {
    const EntityCompleteness c =
        evaluate_entity_completeness(idx, CompletenessEntityKind::Character, "charlotte", {}, feeds);
    check(c.items.size() == 8 && c.applicable_count == 8 && c.pending_count == 0,
          "Charlotte evaluates all 8 applicable items");
    const auto* portrait = c.find_item(CompletenessItemId::Portrait);
    const auto* brief = c.find_item(CompletenessItemId::Brief);
    const auto* bible = c.find_item(CompletenessItemId::BibleSection);
    const auto* edges = c.find_item(CompletenessItemId::Section7Edges);
    const auto* mentions = c.find_item(CompletenessItemId::DocMentions);
    check(portrait && portrait->status == CompletenessStatus::Present &&
              portrait->detail.find("T1") != std::string::npos,
          "Charlotte portrait + T1 tier is Present");
    check(portrait && portrait->open_file.find(".jpg") == std::string::npos,
          "Portrait Open Source never points at a binary image file");
    check(brief && brief->status == CompletenessStatus::Present && brief->has_open_source(),
          "Charlotte brief is Present with Open Source");
    check(bible && bible->status == CompletenessStatus::Present && bible->has_open_source(),
          "Charlotte bible section is Present with Open Source");
    check(edges && edges->status == CompletenessStatus::Present && edges->has_open_source(),
          "Charlotte §7 edges are Present with Open Source");
    check(mentions && mentions->status == CompletenessStatus::Present && mentions->has_open_source(),
          "Charlotte doc mentions are Present from concordance fixture");
    check(format_completeness_header(c).find("What's missing") != std::string::npos,
          "Header formats cleanly for Charlotte");
  }

  // 2. Anonymous character (childhood_friend): missing portrait, brief, and home pin.
  {
    const EntityCompleteness a = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Character, "childhood_friend", {}, feeds);
    const auto* portrait = a.find_item(CompletenessItemId::Portrait);
    const auto* brief = a.find_item(CompletenessItemId::Brief);
    const auto* bible = a.find_item(CompletenessItemId::BibleSection);
    const auto* edges = a.find_item(CompletenessItemId::Section7Edges);
    const auto* pin = a.find_item(CompletenessItemId::HomePin);
    check(portrait && portrait->status == CompletenessStatus::Missing,
          "Anonymous character childhood_friend is missing Portrait & tier");
    check(brief && brief->status == CompletenessStatus::Missing,
          "Anonymous character childhood_friend is missing Brief");
    check(bible && bible->status == CompletenessStatus::Present,
          "Anonymous character childhood_friend has Bible section");
    check(edges && edges->status == CompletenessStatus::Present,
          "Anonymous character childhood_friend has §7 edge");
    check(pin && pin->status == CompletenessStatus::Missing && pin->has_open_source(),
          "Anonymous character childhood_friend is missing Home pin with world_map Open Source");
    check(a.missing_count >= 3, "Anonymous character has at least 3 missing items");
  }

  // 3. Squad 2 character (aurora): missing bible section while having portrait & brief.
  {
    const EntityCompleteness au =
        evaluate_entity_completeness(idx, CompletenessEntityKind::Character, "aurora", {}, feeds);
    const auto* portrait = au.find_item(CompletenessItemId::Portrait);
    const auto* brief = au.find_item(CompletenessItemId::Brief);
    const auto* bible = au.find_item(CompletenessItemId::BibleSection);
    check(portrait && portrait->status == CompletenessStatus::Present && brief &&
              brief->status == CompletenessStatus::Present && bible &&
              bible->status == CompletenessStatus::Missing,
          "Aurora has portrait & brief but flags missing lore bible section");
  }

  // 4. Regions: sovereign_sanctum (inferred/drafted + §7 edge) vs eastern_empire (decided/reviewed).
  {
    const EntityCompleteness ss = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Region, "sovereign_sanctum", {}, feeds);
    check(ss.find_item(CompletenessItemId::Portrait)->status == CompletenessStatus::NotApplicable &&
              ss.find_item(CompletenessItemId::Brief)->status == CompletenessStatus::NotApplicable,
          "Region marks Portrait and Brief as NotApplicable");
    check(ss.find_item(CompletenessItemId::BibleSection)->status == CompletenessStatus::Missing,
          "Inferred region sovereign_sanctum flags unconfirmed source");
    check(ss.find_item(CompletenessItemId::Section7Edges)->status == CompletenessStatus::Present,
          "sovereign_sanctum has §7 edge (e24)");
    check(ss.find_item(CompletenessItemId::HomePin)->status == CompletenessStatus::Missing,
          "sovereign_sanctum flags inferred placement / drafted coordinates");

    const EntityCompleteness ee = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Region, "eastern_empire", {}, feeds);
    check(ee.find_item(CompletenessItemId::BibleSection)->status == CompletenessStatus::Present &&
              ee.find_item(CompletenessItemId::HomePin)->status == CompletenessStatus::Present,
          "eastern_empire has decided overseer-reviewed placement and source");
  }

  // 5. Faction (conservatory_faction) & Building (iron_conservatory/velvet_salon).
  {
    const EntityCompleteness fac = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Faction, "conservatory_faction", {}, feeds);
    check(fac.find_item(CompletenessItemId::BibleSection)->status == CompletenessStatus::Present &&
              fac.find_item(CompletenessItemId::Section7Edges)->status ==
                  CompletenessStatus::Present &&
              fac.find_item(CompletenessItemId::HomePin)->status == CompletenessStatus::Present,
          "conservatory_faction has bible section, §7 edges, and member-linked home pin");

    const EntityCompleteness bld = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Building, "velvet_salon", "iron_conservatory", feeds);
    check(bld.find_item(CompletenessItemId::Section7Edges)->status ==
              CompletenessStatus::NotApplicable &&
              bld.find_item(CompletenessItemId::BibleSection)->status ==
                  CompletenessStatus::Present &&
              bld.find_item(CompletenessItemId::HomePin)->status == CompletenessStatus::Missing,
          "velvet_salon has confirmed source, NotApplicable §7 edges, and drafted-coord pin gap");
  }

  // 6. Pending async feeds never inflate missing_count.
  {
    CompletenessFeeds unloaded;
    const EntityCompleteness c_unloaded = evaluate_entity_completeness(
        idx, CompletenessEntityKind::Character, "thalassa", {}, unloaded);
    check(c_unloaded.pending_count == 3 && c_unloaded.applicable_count == 5,
          "Unloaded async feeds report Pending instead of inflating missing_count");
    check(c_unloaded.missing_count == 0,
          "Thalassa has 0 index-level missing items (portrait+T1, brief, bible, §7, home pin)");
  }

  // 7. Gaps-tab ranking: strictly sorted descending by missing_count; anonymous > Charlotte.
  {
    const auto ranked = build_completeness_ranking(idx, feeds, true);
    check(!ranked.empty(), "build_completeness_ranking returns entities with missing items");
    int charlotte_pos = -1;
    int anon_pos = -1;
    for (size_t i = 0; i < ranked.size(); ++i) {
      if (i > 0) {
        check(ranked[i - 1].missing_count >= ranked[i].missing_count,
              "ranking is strictly sorted descending by missing_count");
      }
      if (ranked[i].kind == CompletenessEntityKind::Character && ranked[i].id == "charlotte") {
        charlotte_pos = static_cast<int>(i);
      }
      if (ranked[i].kind == CompletenessEntityKind::Character &&
          ranked[i].id == "childhood_friend") {
        anon_pos = static_cast<int>(i);
      }
    }
    check(anon_pos >= 0 && (charlotte_pos < 0 || anon_pos < charlotte_pos),
          "Anonymous childhood_friend ranks ahead of Charlotte in most-missing sort");
    check(format_ranking_row_text(ranked[0]).find("missing") != std::string::npos,
          "Ranking row formatter describes missing items clearly");
  }

  if (g_failures > 0) {
    std::cerr << "atlas_completeness_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_completeness_core_tests: PASS\n";
  return 0;
}
