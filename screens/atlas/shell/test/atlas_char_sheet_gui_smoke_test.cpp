// Off-UI-thread render & pixel-level Safe Share smoke tests for Lore Atlas character sheet
// PNG export (#309, parent #269). Runs offscreen with isolated temp paths (never touches
// overseer settings or repo tree).
#include "dashboard/screens/atlas/shell/atlas_char_sheet_export.hpp"

#include <QApplication>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QImage>

#include <cassert>
#include <clocale>
#include <filesystem>
#include <iostream>
#include <string>

#include "dashboard/screens/common/layout_store.hpp"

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

int count_magenta_pixels(const QImage& img) {
  const QImage argb = img.convertToFormat(QImage::Format_ARGB32);
  int count = 0;
  for (int y = 0; y < argb.height(); ++y) {
    const auto* row = reinterpret_cast<const QRgb*>(argb.constScanLine(y));
    for (int x = 0; x < argb.width(); ++x) {
      const int r = qRed(row[x]);
      const int g = qGreen(row[x]);
      const int b = qBlue(row[x]);
      if (r >= 220 && g <= 40 && b >= 220) ++count;
    }
  }
  return count;
}

int count_differing_pixels(const QImage& a, const QImage& b) {
  if (a.size() != b.size()) return -1;
  const QImage ia = a.convertToFormat(QImage::Format_ARGB32);
  const QImage ib = b.convertToFormat(QImage::Format_ARGB32);
  int diff = 0;
  for (int y = 0; y < ia.height(); ++y) {
    const auto* ra = reinterpret_cast<const QRgb*>(ia.constScanLine(y));
    const auto* rb = reinterpret_cast<const QRgb*>(ib.constScanLine(y));
    for (int x = 0; x < ia.width(); ++x) {
      if (ra[x] != rb[x]) ++diff;
    }
  }
  return diff;
}

AtlasIndex make_test_index() {
  AtlasIndex idx;

  AtlasRegion r;
  r.id = "iron_conservatory";
  r.title = "The Iron Conservatory";
  r.placement_confidence = "overseer";
  r.coord_confidence = "drafted";
  idx.regions.push_back(r);

  AtlasCharacter ch;
  ch.id = "charlotte";
  ch.name = "Charlotte";
  ch.kind = "playable";
  ch.squad = 1;
  ch.confidence = "doc";
  ch.lore.file = "docs/design/bibles/lore_bible.md";
  ch.lore.anchor = "#5-character-roster";
  ch.lore.quote = "**Charlotte** — former Conservatory student.";
  ch.brief.file = "docs/design/characters/character_1_brief.md";
  ch.portrait.available = true;
  ch.portrait.tier = "T1";
  ch.portrait.path = "game/art/concepts/character-1/neutral-locked.jpg";
  ch.links.push_back(CharacterRegionLink{"iron_conservatory", "origin", "overseer", {}});
  idx.characters.push_back(ch);

  AtlasCharacter t0ch;
  t0ch.id = "safe_hero";
  t0ch.name = "Safe Hero";
  t0ch.kind = "playable";
  t0ch.confidence = "overseer";
  t0ch.portrait.available = true;
  t0ch.portrait.tier = "T0";
  t0ch.portrait.path = "game/art/concepts/t0/hero.jpg";
  idx.characters.push_back(t0ch);

  AtlasCharacter anon;
  anon.id = "childhood_friend";
  anon.name = "Charlotte's childhood friend";
  anon.kind = "anonymous";
  anon.confidence = "open";
  anon.portrait.available = false;
  idx.characters.push_back(anon);

  AtlasGraphEdge e1;
  e1.id = "e1";
  e1.from = "charlotte";
  e1.to = "childhood_friend";
  e1.style = "dashed";
  e1.label = "missing bond";
  idx.graph_edges.push_back(e1);

  return idx;
}

bool wait_for_exporter(QApplication& app, AtlasCharacterSheetExporter& exp, bool& out_ok,
                       QString& out_path, QString& out_err) {
  bool done = false;
  const auto conn = QObject::connect(&exp, &AtlasCharacterSheetExporter::finished,
                                     [&](bool ok, const QString& path, const QString& err) {
                                       out_ok = ok;
                                       out_path = path;
                                       out_err = err;
                                       done = true;
                                     });
  QElapsedTimer t;
  t.start();
  while (!done && t.elapsed() < 10000) {
    app.processEvents(QEventLoop::AllEvents, 20);
  }
  QObject::disconnect(conn);
  return done;
}

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  // Strictly isolate LayoutStore to a temp file (settings-integrity guard).
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_char_sheet_smoke";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp / "fake_repo", ec);
  std::filesystem::create_directories(tmp / "exports", ec);
  rp::dashboard::common::LayoutStore::set_backing_file(
      QString::fromStdString((tmp / "layout.ini").string()));

  const AtlasIndex idx = make_test_index();
  OpenQuestionsReport oq;
  OpenQuestionGroup g;
  g.id = "charlotte";
  g.label = "Charlotte";
  g.oldest = "2026-11-07T10:00:00Z";
  g.questions.push_back(OpenQuestionEntry{"docs/design/characters/character_1_brief.md", 12, "",
                                          "Open detail", {"open"}, "doc", std::nullopt});
  oq.groups.push_back(g);

  // Bright magenta sentinel portrait to prove pixel-level Safe Share masking (as in #297).
  QImage sentinel(240, 240, QImage::Format_ARGB32_Premultiplied);
  sentinel.fill(QColor(255, 0, 255));

  // 1. Off-thread export of Charlotte (T1) with Safe Share OFF: sentinel portrait IS drawn.
  CharacterSheetExportSnapshot snap_normal;
  CHECK(build_character_sheet_data(idx, "charlotte", &oq, "2026-11-29", false, false,
                                   snap_normal.data),
        "build charlotte snapshot (Safe Share OFF)");
  snap_normal.safe_share = false;
  snap_normal.portrait_image = sentinel;
  snap_normal.base_font = app.font();

  CharacterSheetSpec spec_1x;
  spec_1x.scale = 1;
  spec_1x.safe_share = false;
  spec_1x.date_iso = "2026-11-29";
  const auto [exp_w1, exp_h1] = compute_character_sheet_dimensions(snap_normal.data, 1);

  AtlasCharacterSheetExporter exporter;
  bool ok = false;
  QString saved;
  QString err;
  const auto p_normal = tmp / "exports" / "charlotte_normal.png";
  exporter.start_export(snap_normal, spec_1x, p_normal, tmp / "fake_repo");
  CHECK(wait_for_exporter(app, exporter, ok, saved, err), "off-thread export completed in time");
  CHECK(ok, "Charlotte normal off-thread export succeeded");
  const QImage img_normal(saved);
  CHECK(!img_normal.isNull() && img_normal.width() == exp_w1 && img_normal.height() == exp_h1,
        "Charlotte 1x PNG matches expected dimensions");
  CHECK(count_magenta_pixels(img_normal) > 10000,
        "Charlotte normal export renders portrait pixels when Safe Share is OFF");

  // 2. Off-thread export of Charlotte (T1) with Safe Share ON (even with sentinel still attached
  //    in snapshot to test defense-in-depth): ZERO magenta pixels & 0 differing pixels vs clean!
  CharacterSheetSpec spec_safe_2x;
  spec_safe_2x.scale = 2;
  spec_safe_2x.safe_share = true;
  spec_safe_2x.date_iso = "2026-11-29";
  const auto [exp_w2, exp_h2] = compute_character_sheet_dimensions(snap_normal.data, 2);

  const auto p_safe = tmp / "exports" / "charlotte_safe_2x.png";
  exporter.start_export(snap_normal, spec_safe_2x, p_safe, tmp / "fake_repo");
  CHECK(wait_for_exporter(app, exporter, ok, saved, err) && ok,
        "Charlotte Safe Share 2x off-thread export succeeded");
  const QImage img_safe(saved);
  CHECK(!img_safe.isNull() && img_safe.width() == exp_w2 && img_safe.height() == exp_h2,
        "Charlotte 2x PNG matches exact 2x dimensions");
  CHECK(count_magenta_pixels(img_safe) == 0,
        "Safe Share masks above-T0 portrait completely (0 sentinel magenta pixels!)");

  CharacterSheetExportSnapshot snap_no_portrait = snap_normal;
  snap_no_portrait.portrait_image = QImage();
  const QImage img_safe_clean = render_character_sheet_image(snap_no_portrait, spec_safe_2x);
  CHECK(count_differing_pixels(img_safe, img_safe_clean) == 0,
        "Safe Share masked export is byte-for-byte identical to zero-unmasked-portrait render");

  // 3. Provably T0 character keeps its portrait under Safe Share ON.
  CharacterSheetExportSnapshot snap_t0;
  CHECK(build_character_sheet_data(idx, "safe_hero", &oq, "2026-11-29", true, false, snap_t0.data),
        "build T0 character snapshot");
  snap_t0.safe_share = true;
  snap_t0.portrait_image = sentinel;
  snap_t0.base_font = app.font();
  CharacterSheetSpec spec_t0;
  spec_t0.scale = 1;
  spec_t0.safe_share = true;
  spec_t0.date_iso = "2026-11-29";
  const QImage img_t0 = render_character_sheet_image(snap_t0, spec_t0);
  CHECK(count_magenta_pixels(img_t0) > 10000,
        "Provably T0 portrait remains visible when Safe Share is ON");

  // 4. Anonymous character ("?" monogram) exports cleanly off-thread.
  CharacterSheetExportSnapshot snap_anon;
  CHECK(build_character_sheet_data(idx, "childhood_friend", &oq, "2026-11-29", false, false,
                                   snap_anon.data),
        "build anonymous character snapshot");
  snap_anon.base_font = app.font();
  const auto p_anon = tmp / "exports" / "childhood_friend.png";
  exporter.start_export(snap_anon, spec_1x, p_anon, tmp / "fake_repo");
  CHECK(wait_for_exporter(app, exporter, ok, saved, err) && ok,
        "Anonymous character off-thread export succeeded");
  const QImage img_anon(saved);
  const auto [aw, ah] = compute_character_sheet_dimensions(snap_anon.data, 1);
  CHECK(!img_anon.isNull() && img_anon.width() == aw && img_anon.height() == ah,
        "Anonymous character PNG matches expected dimensions");

  // 5. Hard guard: refuses exporting inside repo_root (reuses #297 validate_poster_export_path).
  const auto p_in_repo = tmp / "fake_repo" / "charlotte.png";
  exporter.start_export(snap_anon, spec_1x, p_in_repo, tmp / "fake_repo");
  CHECK(wait_for_exporter(app, exporter, ok, saved, err) && !ok && !err.isEmpty(),
        "Off-thread exporter refuses writing inside repository root");
  CHECK(!std::filesystem::exists(p_in_repo), "No file written inside repository root");

  std::filesystem::remove_all(tmp, ec);
  if (g_failures > 0) {
    std::cerr << "atlas_char_sheet_gui_smoke FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_char_sheet_gui_smoke: PASS\n";
  return 0;
}
