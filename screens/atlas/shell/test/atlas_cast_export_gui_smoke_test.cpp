// Off-UI-thread render, contact-sheet layout, pixel-level Safe Share masking, cancel safety,
// and repo-path refusal smoke tests for Lore Atlas cast batch export (#315, parent #269).
// Runs offscreen with isolated temp LayoutStore & temp folders (never touches overseer settings
// or repository files).
#include "dashboard/screens/atlas/shell/atlas_cast_export.hpp"

#include <QApplication>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QImage>

#include <clocale>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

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
      if (qRed(row[x]) >= 220 && qGreen(row[x]) <= 40 && qBlue(row[x]) >= 220) ++count;
    }
  }
  return count;
}

int count_cyan_pixels(const QImage& img) {
  const QImage argb = img.convertToFormat(QImage::Format_ARGB32);
  int count = 0;
  for (int y = 0; y < argb.height(); ++y) {
    const auto* row = reinterpret_cast<const QRgb*>(argb.constScanLine(y));
    for (int x = 0; x < argb.width(); ++x) {
      if (qRed(row[x]) <= 40 && qGreen(row[x]) >= 220 && qBlue(row[x]) >= 220) ++count;
    }
  }
  return count;
}

int count_green_pixels(const QImage& img) {
  const QImage argb = img.convertToFormat(QImage::Format_ARGB32);
  int count = 0;
  for (int y = 0; y < argb.height(); ++y) {
    const auto* row = reinterpret_cast<const QRgb*>(argb.constScanLine(y));
    for (int x = 0; x < argb.width(); ++x) {
      if (qRed(row[x]) <= 40 && qGreen(row[x]) >= 210 && qBlue(row[x]) <= 40) ++count;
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

QImage make_solid_portrait(const QColor& col) {
  QImage img(256, 320, QImage::Format_ARGB32_Premultiplied);
  img.fill(col);
  return img;
}

AtlasIndex make_cast_index() {
  AtlasIndex idx;

  AtlasRegion r;
  r.id = "iron_conservatory";
  r.title = "Iron Conservatory";
  r.placement_confidence = "overseer";
  idx.regions.push_back(r);

  // 1. T0 playable Squad 1 (safe under Safe Share)
  {
    AtlasCharacter ch;
    ch.id = "scarlett";
    ch.name = "Scarlett";
    ch.kind = "playable";
    ch.squad = 1;
    ch.confidence = "overseer";
    ch.portrait.available = true;
    ch.portrait.tier = "T0";
    ch.lore.file = "docs/design/bibles/lore_bible.md";
    ch.lore.anchor = "squad-1";
    ch.lore.quote = "Sharp-eyed vanguard of Squad 1.";
    idx.characters.push_back(std::move(ch));
  }
  // 2. T1 boss (MUST be masked under Safe Share)
  {
    AtlasCharacter ch;
    ch.id = "maelis";
    ch.name = "Maelis";
    ch.kind = "boss";
    ch.squad = 0;
    ch.confidence = "overseer";
    ch.portrait.available = true;
    ch.portrait.tier = "T1";
    ch.lore.file = "docs/design/bibles/enemy_bible.md";
    ch.lore.anchor = "maelis";
    ch.lore.quote = "Circlet Guard warden.";
    idx.characters.push_back(std::move(ch));
  }
  // 3. Unknown-tier elite (MUST be masked under Safe Share)
  {
    AtlasCharacter ch;
    ch.id = "cord_bailiff";
    ch.name = "Cord-Bound Bailiff";
    ch.kind = "elite";
    ch.squad = 0;
    ch.confidence = "doc";
    ch.portrait.available = true;
    ch.portrait.tier = "";  // empty = unknown tier -> masked under Safe Share
    ch.lore.file = "docs/design/bibles/enemy_bible.md";
    ch.lore.anchor = "cord-bound-bailiff";
    idx.characters.push_back(std::move(ch));
  }
  // 4. Anonymous character with missing portrait (renders '?' monogram)
  {
    AtlasCharacter ch;
    ch.id = "childhood_friend";
    ch.name = "Charlotte's childhood friend";
    ch.kind = "anonymous";
    ch.squad = 0;
    ch.confidence = "open";
    ch.portrait.available = false;
    ch.lore.file = "docs/design/bibles/lore_bible.md";
    ch.lore.anchor = "relationships";
    idx.characters.push_back(std::move(ch));
  }
  // 5. Squad 2 playable T0
  {
    AtlasCharacter ch;
    ch.id = "sabine";
    ch.name = "Sabine";
    ch.kind = "playable";
    ch.squad = 2;
    ch.confidence = "inferred";
    ch.portrait.available = true;
    ch.portrait.tier = "T0";
    ch.lore.file = "docs/design/bibles/lore_bible.md";
    ch.lore.anchor = "squad-2";
    idx.characters.push_back(std::move(ch));
  }

  return idx;
}

std::vector<CharacterSheetExportSnapshot> build_snapshots(const AtlasIndex& idx,
                                                          const CastExportFilter& filter,
                                                          bool safe_share,
                                                          bool inject_leaked_sentinel_pixels) {
  std::vector<CharacterSheetExportSnapshot> out;
  for (const auto* ch : filter_cast_for_export(idx, filter)) {
    CharacterSheetExportSnapshot snap;
    snap.safe_share = safe_share;
    snap.show_mechanics = false;
    build_character_sheet_data(idx, ch->id, nullptr, "2026-11-29", safe_share, false, snap.data);
    if (ch->id == "scarlett" || ch->id == "sabine") {
      snap.portrait_image = make_solid_portrait(QColor(0, 235, 0));
    } else if (ch->id == "maelis") {
      if (!safe_share || inject_leaked_sentinel_pixels) {
        snap.portrait_image = make_solid_portrait(QColor(255, 0, 255));
      }
    } else if (ch->id == "cord_bailiff") {
      if (!safe_share || inject_leaked_sentinel_pixels) {
        snap.portrait_image = make_solid_portrait(QColor(0, 255, 255));
      }
    }
    out.push_back(std::move(snap));
  }
  return out;
}

template <typename Pred>
bool wait_until(QApplication& app, Pred&& pred, int timeout_ms = 15000) {
  QElapsedTimer t;
  t.start();
  while (!pred() && t.elapsed() < timeout_ms) {
    app.processEvents(QEventLoop::AllEvents, 20);
  }
  return pred();
}

}  // namespace

int main(int argc, char** argv) {
  std::setlocale(LC_ALL, "C");
  QApplication app(argc, argv);

  const std::filesystem::path tmp =
      std::filesystem::temp_directory_path() / "rp_atlas_cast_export_smoke_315";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp, ec);
  const std::filesystem::path fake_repo = tmp / "fake_repo";
  const std::filesystem::path fake_data = tmp / "fake_data";
  std::filesystem::create_directories(fake_repo, ec);
  std::filesystem::create_directories(fake_data, ec);

  // Isolate LayoutStore (settings-guard compliance: never touch overseer settings).
  rp::dashboard::common::LayoutStore::set_backing_file(
      QString::fromStdString((tmp / "layout_isolated.ini").string()));

  const AtlasIndex idx = make_cast_index();

  // 1. Contact-sheet layout render test (1x and 2x) + pixel-level Safe Share masking test.
  {
    CastExportSpec spec_unsafe;
    spec_unsafe.scale = 1;
    spec_unsafe.safe_share = false;
    spec_unsafe.date_iso = "2026-11-29";
    const auto snaps_unsafe = build_snapshots(idx, {}, false, true);

    QString err;
    const QImage cs_unsafe = render_contact_sheet_image(snaps_unsafe, spec_unsafe, &err);
    const auto expected_1x = compute_contact_sheet_layout(5, 0, 1);
    CHECK(!cs_unsafe.isNull() && err.isEmpty(), "1x contact sheet renders without error");
    CHECK(cs_unsafe.width() == expected_1x.out_w && cs_unsafe.height() == expected_1x.out_h,
          "1x contact sheet pixel dimensions match compute_contact_sheet_layout()");
    CHECK(count_green_pixels(cs_unsafe) > 1000 && count_magenta_pixels(cs_unsafe) > 1000 &&
              count_cyan_pixels(cs_unsafe) > 1000,
          "Unmasked contact sheet renders T0 green, T1 magenta, and unknown-tier cyan portraits");

    // Safe Share ON: even if caller mistakenly passes unmasked T1 magenta & unknown-tier cyan
    // images, defense-in-depth MUST mask them to 0 leaked pixels and be byte-identical to a clean
    // zero-portrait render!
    CastExportSpec spec_safe = spec_unsafe;
    spec_safe.safe_share = true;
    const auto snaps_safe_with_leak = build_snapshots(idx, {}, true, true);
    const auto snaps_safe_clean = build_snapshots(idx, {}, true, false);

    const QImage cs_safe_leaked_input =
        render_contact_sheet_image(snaps_safe_with_leak, spec_safe, &err);
    const QImage cs_safe_clean = render_contact_sheet_image(snaps_safe_clean, spec_safe, &err);

    CHECK(!cs_safe_leaked_input.isNull() && !cs_safe_clean.isNull(),
          "Safe Share contact sheets render cleanly");
    CHECK(count_magenta_pixels(cs_safe_leaked_input) == 0 &&
              count_cyan_pixels(cs_safe_leaked_input) == 0,
          "Rule 7: Safe Share contact sheet leaks ZERO above-T0 / unknown-tier pixels");
    CHECK(count_differing_pixels(cs_safe_leaked_input, cs_safe_clean) == 0,
          "Rule 7: Safe Share contact sheet is pixel-identical to clean zero-portrait render");
    CHECK(count_green_pixels(cs_safe_leaked_input) > 1000,
          "Rule 7: T0 portraits remain visible on Safe Share contact sheet");

    // 2x HiDPI contact sheet dimensions match exact 2x scaling.
    CastExportSpec spec_2x = spec_safe;
    spec_2x.scale = 2;
    const QImage cs_2x = render_contact_sheet_image(snaps_safe_clean, spec_2x, &err);
    const auto expected_2x = compute_contact_sheet_layout(5, 0, 2);
    CHECK(!cs_2x.isNull() && cs_2x.width() == expected_2x.out_w &&
              cs_2x.height() == expected_2x.out_h,
          "2x HiDPI contact sheet renders at exact doubled dimensions");
  }

  // 2. Off-UI-thread batch export via AtlasCastExportDialog (full cast, Safe Share ON).
  {
    auto count_cb = [&](const CastExportFilter& f) {
      return static_cast<int>(filter_cast_for_export(idx, f).size());
    };
    auto snap_cb = [&](const CastExportFilter& f, bool safe) {
      return build_snapshots(idx, f, safe, /*inject_leaked_sentinel_pixels=*/true);
    };

    AtlasCastExportDialog dlg(count_cb, snap_cb, /*atlas_safe_share=*/true,
                              /*show_mechanics=*/false, fake_repo, fake_data);
    CHECK(dlg.matched_count() == 5, "Dialog shows 5 matched characters for full cast");
    CHECK(dlg.output_dir().contains(QStringLiteral("_safe")),
          "Default dated folder includes _safe when Atlas Safe Share is ON");

    bool done = false;
    CastExportResult res;
    int progress_events = 0;
    QObject::connect(&dlg, &AtlasCastExportDialog::export_finished,
                     [&](const CastExportResult& r) {
                       res = r;
                       done = true;
                     });
    // Also verify Safe Share lock cannot be downgraded when Atlas Safe Share is ON.
    dlg.set_safe_share_override(false);
    dlg.start_export_now();
    CHECK(wait_until(app, [&]() { return done; }), "Off-thread cast batch export completes");
    (void)progress_events;
    CHECK(res.ok && !res.cancelled, "Full cast Safe Share batch export succeeded");
    CHECK(res.sheet_paths.size() == 5, "Batch export produced all 5 character sheet PNGs");
    CHECK(!res.contact_sheet_path.isEmpty() &&
              std::filesystem::exists(res.contact_sheet_path.toStdString()),
          "Batch export produced contact sheet PNG on disk");

    // Verify EVERY exported character sheet PNG AND contact sheet PNG loads and leaks 0 sentinel
    // pixels under Safe Share.
    for (const QString& sp : res.sheet_paths) {
      QImage loaded(sp);
      CHECK(!loaded.isNull() && count_magenta_pixels(loaded) == 0 &&
                count_cyan_pixels(loaded) == 0,
            "Every exported #309 character sheet PNG loads cleanly with 0 leaked Safe Share pixels");
    }
    QImage cs_disk(res.contact_sheet_path);
    CHECK(!cs_disk.isNull() && count_magenta_pixels(cs_disk) == 0 &&
              count_cyan_pixels(cs_disk) == 0 && count_green_pixels(cs_disk) > 1000,
          "Exported contact sheet PNG on disk loads cleanly and honors Rule 7 Safe Share");

    // 3. Filtered export (Squad 1 only) via dialog.
    done = false;
    dlg.set_squad_filter(1);
    CHECK(dlg.matched_count() == 1, "Squad 1 filter narrows matched count to 1");
    CHECK(dlg.output_dir().contains(QStringLiteral("_squad1")),
          "Default dated folder updates to include _squad1");
    dlg.start_export_now();
    CHECK(wait_until(app, [&]() { return done; }), "Filtered Squad 1 export completes");
    CHECK(res.ok && res.sheet_paths.size() == 1 && !res.contact_sheet_path.isEmpty(),
          "Filtered Squad 1 export writes 1 sheet + 1 contact sheet");

    // 4. Repo-path refusal via dialog.
    done = false;
    dlg.set_squad_filter(0);
    dlg.set_output_dir(QString::fromStdString((fake_repo / "docs/evil_cast_export").string()));
    dlg.start_export_now();
    CHECK(done && !res.ok && res.error.contains(QStringLiteral("repository")),
          "Export inside repo_root is immediately refused with clear error");
    CHECK(!std::filesystem::exists(fake_repo / "docs/evil_cast_export"),
          "Zero files or directories created inside repo_root on refusal");
  }

  // 5. Off-UI-thread cancellation test (24 heavy 2x snapshots cancelled mid-run).
  {
    std::vector<CharacterSheetExportSnapshot> heavy;
    const auto base = build_snapshots(idx, {}, false, false);
    for (int rep = 0; rep < 5; ++rep) {
      for (auto s : base) {
        s.data.id += "_" + std::to_string(rep);
        heavy.push_back(std::move(s));
      }
    }
    CastExportSpec spec;
    spec.scale = 2;
    spec.safe_share = true;
    spec.date_iso = "2026-11-29";

    AtlasCastExporter exporter;
    bool done = false;
    CastExportResult res;
    int progress_hits = 0;
    QObject::connect(&exporter, &AtlasCastExporter::progress_changed,
                     [&](int /*d*/, int /*t*/, int /*pct*/, const QString&) {
                       ++progress_hits;
                       if (progress_hits == 1) exporter.cancel();
                     });
    QObject::connect(&exporter, &AtlasCastExporter::finished, [&](const CastExportResult& r) {
      res = r;
      done = true;
    });

    exporter.start_export(std::move(heavy), spec, fake_data / "atlas/exports/cancel_test",
                          fake_repo);
    CHECK(wait_until(app, [&]() { return done; }),
          "Cancelled off-thread batch export terminates cleanly");
    CHECK(!res.ok && res.cancelled,
          "Cancelled batch export reports cancelled=true and ok=false");
  }

  std::filesystem::remove_all(tmp, ec);
  if (g_failures > 0) {
    std::cerr << "atlas_cast_export_gui_smoke FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_cast_export_gui_smoke: PASS\n";
  return 0;
}
