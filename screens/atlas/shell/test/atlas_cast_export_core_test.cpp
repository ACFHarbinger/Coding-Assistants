// Qt-free core unit tests for Lore Atlas cast batch export & contact sheet model (#315).
#include "dashboard/screens/atlas/shell/atlas_cast_export_model.hpp"

#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

using namespace rp::dashboard::atlas_shell;

namespace {

int g_failures = 0;

void check(bool cond, const char* msg, int line) {
  if (!cond) {
    std::cerr << "FAIL [line " << line << "]: " << msg << "\n";
    ++g_failures;
  }
}

#define CHECK(cond, msg) check((cond), (msg), __LINE__)

AtlasIndex make_sample_index() {
  AtlasIndex idx;
  auto add = [&](std::string id, std::string name, std::string kind, int squad,
                 std::string conf = "doc") {
    AtlasCharacter ch;
    ch.id = std::move(id);
    ch.name = std::move(name);
    ch.kind = std::move(kind);
    ch.squad = squad;
    ch.confidence = std::move(conf);
    idx.characters.push_back(std::move(ch));
  };
  // Intentionally scrambled insertion order to test deterministic sorting.
  add("childhood_friend", "Charlotte's childhood friend", "anonymous", 0, "open");
  add("maelis", "Maelis", "boss", 0, "overseer");
  add("cord_bailiff", "Cord-Bound Bailiff", "elite", 0, "doc");
  add("sabine", "Sabine", "playable", 2, "doc");
  add("scarlett", "Scarlett", "playable", 1, "overseer");
  add("charlotte", "Charlotte", "playable", 1, "overseer");
  add("aster", "Aster", "playable", 2, "doc");
  add("vaelen", "Vaelen", "figure", 0, "inferred");
  add("thalassa", "Thalassa", "boss", 0, "overseer");
  return idx;
}

}  // namespace

int main() {
  const AtlasIndex idx = make_sample_index();

  // 1. Default (all cast) deterministic ordering: Playable S1 -> Playable S2 -> Boss -> Elite ->
  //    Figure -> Anonymous, alphabetical within each bucket.
  {
    const auto all = filter_cast_for_export(idx, CastExportFilter{});
    CHECK(all.size() == 9, "All-cast filter matches all 9 characters");
    CHECK(all[0]->id == "charlotte" && all[1]->id == "scarlett",
          "Playable Squad 1 sorted alphabetically first");
    CHECK(all[2]->id == "aster" && all[3]->id == "sabine",
          "Playable Squad 2 sorted alphabetically second");
    CHECK(all[4]->id == "maelis" && all[5]->id == "thalassa",
          "Bosses sorted alphabetically after playables");
    CHECK(all[6]->id == "cord_bailiff", "Elite follows bosses");
    CHECK(all[7]->id == "vaelen", "Figure follows elites");
    CHECK(all[8]->id == "childhood_friend", "Anonymous follows figures");
  }

  // 2. Kind and Squad filtering (including case-insensitive kind and combined filters).
  {
    CastExportFilter f_squad1;
    f_squad1.squad = 1;
    const auto s1 = filter_cast_for_export(idx, f_squad1);
    CHECK(s1.size() == 2 && s1[0]->id == "charlotte" && s1[1]->id == "scarlett",
          "Squad 1 filter selects only Squad 1 characters");

    CastExportFilter f_boss;
    f_boss.kind = "BOSS";
    const auto bosses = filter_cast_for_export(idx, f_boss);
    CHECK(bosses.size() == 2 && bosses[0]->id == "maelis" && bosses[1]->id == "thalassa",
          "Case-insensitive Boss filter selects only bosses");

    CastExportFilter f_combo;
    f_combo.kind = "playable";
    f_combo.squad = 2;
    const auto s2 = filter_cast_for_export(idx, f_combo);
    CHECK(s2.size() == 2 && s2[0]->id == "aster" && s2[1]->id == "sabine",
          "Combined kind=playable + squad=2 filter works");

    CastExportFilter f_empty;
    f_empty.kind = "boss";
    f_empty.squad = 1;
    CHECK(filter_cast_for_export(idx, f_empty).empty(),
          "Disjoint kind+squad filter returns empty list cleanly");

    CHECK(normalize_cast_kind_filter("ALL").empty() && normalize_cast_kind_filter("Any").empty(),
          "ALL / Any normalize to empty (all kinds)");
  }

  // 3. Human-readable filter labels and dated folder / file naming.
  {
    CHECK(format_cast_filter_label(CastExportFilter{}) == "All cast",
          "Empty filter formats as 'All cast'");
    CHECK(format_cast_filter_label({"boss", 0}) == "Boss", "Kind filter label formats cleanly");
    CHECK(format_cast_filter_label({"", 1}) == "Squad 1", "Squad filter label formats cleanly");
    CHECK(format_cast_filter_label({"playable", 2}) == "Playable · Squad 2",
          "Combined filter label formats cleanly");

    CHECK(default_cast_export_folder_name("2026-11-29", {}, false) == "cast_2026-11-29",
          "Dated full-cast folder name matches convention");
    CHECK(default_cast_export_folder_name("2026-11-29", {"", 1}, false) ==
              "cast_2026-11-29_squad1",
          "Squad-filtered folder name appends _squad1");
    CHECK(default_cast_export_folder_name("2026-11-29", {"boss", 0}, true) ==
              "cast_2026-11-29_boss_safe",
          "Kind + Safe Share folder name appends _boss_safe");
    CHECK(default_cast_export_folder_name("", {}, false) == "cast_undated",
          "Empty date falls back to cast_undated");

    const auto def_dir = default_cast_export_dir("/tmp/rp_data_test", "2026-11-29", {}, false);
    CHECK(def_dir == std::filesystem::path("/tmp/rp_data_test/atlas/exports/cast_2026-11-29"),
          "default_cast_export_dir nests under <data_root>/atlas/exports/<dated>");

    CHECK(cast_member_sheet_filename("charlotte", 1, false) == "charlotte.png",
          "Per-member sheet filename 1x");
    CHECK(cast_member_sheet_filename("Charlotte's Friend!", 2, true) ==
              "charlottes_friend_safe_2x.png",
          "Per-member sheet filename sanitizes slug and appends _safe_2x");
    CHECK(contact_sheet_filename(1, false) == "contact_sheet.png",
          "Contact sheet filename 1x");
    CHECK(contact_sheet_filename(2, true) == "contact_sheet_safe_2x.png",
          "Contact sheet filename 2x safe");
  }

  // 4. Hard export-directory path guard (strictly outside repo_root, no '..' traversal).
  {
    const std::filesystem::path repo = "/tmp/fake_rp_repo_315";
    std::string err;
    CHECK(validate_cast_export_dir("/tmp/fake_rp_data_315/atlas/exports/cast_2026-11-29", repo,
                                   &err),
          "External export dir accepted");
    CHECK(!validate_cast_export_dir("", repo, &err), "Empty dir rejected");
    CHECK(!validate_cast_export_dir("/tmp/fake_rp_data_315/../escape", repo, &err),
          "Parent '..' traversal rejected");
    CHECK(!validate_cast_export_dir(repo, repo, &err), "Repo root itself rejected");
    CHECK(!validate_cast_export_dir(repo / "game/art/cast_2026-11-29", repo, &err),
          "Non-existent subdir inside repo_root rejected");
    CHECK(err.find("repository") != std::string::npos,
          "Repo-path rejection explains ~/RoguePlay-Data/atlas/exports/");
  }

  // 5. Contact-sheet grid layout math (1..25+ items, 1x vs 2x, non-overlapping tiles).
  {
    const auto l1 = compute_contact_sheet_layout(1, 0, 1);
    CHECK(l1.columns == 1 && l1.rows == 1 && l1.tiles.size() == 1 && l1.logical_w >= 960,
          "1-item layout uses 1 column and floors logical_w >= 960");

    const auto l21 = compute_contact_sheet_layout(21, 0, 1);
    CHECK(l21.columns == 5 && l21.rows == 5 && l21.tiles.size() == 21,
          "21-character full cast uses 5x5 grid");

    const auto l21_2x = compute_contact_sheet_layout(21, 0, 2);
    CHECK(l21_2x.out_w == l21.out_w * 2 && l21_2x.out_h == l21.out_h * 2,
          "2x HiDPI contact sheet doubles pixel dimensions cleanly");

    // Verify all 21 tiles lie within canvas bounds below header and above footer and do not overlap.
    bool bounds_ok = true;
    bool overlap = false;
    for (std::size_t i = 0; i < l21.tiles.size(); ++i) {
      const auto& a = l21.tiles[i];
      if (a.x < 0 || a.x + a.w > l21.logical_w || a.y < l21.header_h ||
          a.y + a.h > l21.logical_h - l21.footer_h) {
        bounds_ok = false;
      }
      for (std::size_t j = i + 1; j < l21.tiles.size(); ++j) {
        const auto& b = l21.tiles[j];
        const bool sep = (a.x + a.w <= b.x) || (b.x + b.w <= a.x) || (a.y + a.h <= b.y) ||
                         (b.y + b.h <= a.y);
        if (!sep) overlap = true;
      }
    }
    CHECK(bounds_ok && !overlap, "All 21 contact-sheet tiles fit cleanly without overlap");

    const auto l_explicit = compute_contact_sheet_layout(6, 3, 1);
    CHECK(l_explicit.columns == 3 && l_explicit.rows == 2,
          "Explicit column count override respected");
  }

  // 6. Mandatory INTERNAL ONLY contact-sheet footer caption formatting.
  {
    CastExportSpec spec;
    spec.filter = {"playable", 1};
    spec.scale = 2;
    spec.safe_share = true;
    spec.date_iso = "2026-11-29";
    const auto layout = compute_contact_sheet_layout(4, 0, 2);
    const auto cap = format_contact_sheet_caption(spec, layout);
    CHECK(cap.badge_text == "INTERNAL ONLY", "Caption badge is always INTERNAL ONLY");
    CHECK(cap.left_text.find("4 characters") != std::string::npos &&
              cap.left_text.find("Playable · Squad 1") != std::string::npos &&
              cap.left_text.find("2026-11-29") != std::string::npos,
          "Caption left text carries count, filter label, and date");
    CHECK(cap.right_text.find("2x") != std::string::npos &&
              cap.right_text.find("Safe Share: T0 MASK") != std::string::npos,
          "Caption right text carries 2x scale and Safe Share badge");
  }

  if (g_failures > 0) {
    std::cerr << "atlas_cast_export_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_cast_export_core_tests: PASS\n";
  return 0;
}
