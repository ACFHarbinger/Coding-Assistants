// Real-window verification & screenshot capture harness for Atlas Shell (#264, #275 U3).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_shell_demo --repo <repo_root> [--fixture <path>] --capture-dir ~/RoguePlay-Data/screenshots/gemini-2

#include <QApplication>
#include <QDialog>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QPixmap>
#include <QScrollArea>
#include <QScrollBar>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>
#include <string>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_commit_diff_dialog.hpp"
#include "dashboard/screens/atlas/shell/atlas_decisions_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/atlas/tiles/atlas_tiles_widget.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace {

const char* kVelvetStylesheet = R"(
  QWidget { background: #140d0a; color: #f0e2d0; }
  QLineEdit, QListWidget, QTableWidget, QPlainTextEdit, QScrollArea {
    background: #221711; border: 1px solid #463022; padding: 4px; border-radius: 3px;
  }
  QHeaderView::section {
    background: #2b1d16; color: #f0e2d0; border: 1px solid #463022; padding: 4px 6px; font-weight: bold;
  }
  QGroupBox {
    border: 1px solid #463022; border-radius: 8px; margin-top: 10px; padding-top: 12px; font-weight: bold;
  }
  QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
  QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; border-radius: 5px; font-weight: bold; }
  QPushButton:hover { background: #e06a5c; }
  QPushButton:checked { background: #f6d37b; color: #180f0a; }
)";

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(kVelvetStylesheet);

  std::filesystem::path repo_root = std::filesystem::current_path();
  std::filesystem::path fixture_override;
  QString api_url;
  QString capture_dir;
  QString mode;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--repo") repo_root = argv[++i];
    if (arg == "--fixture") fixture_override = argv[++i];
    if (arg == "--api-url") api_url = QString::fromLocal8Bit(argv[++i]);
    if (arg == "--capture-dir") capture_dir = QString::fromLocal8Bit(argv[++i]);
    if (arg == "--mode") mode = QString::fromLocal8Bit(argv[++i]);
  }

  // Isolate QSettings during demo capture so user layout isn't modified.
  const auto demo_ini = std::filesystem::temp_directory_path() / "rp_atlas_shell_demo_layout.ini";
  rp::dashboard::common::LayoutStore::set_backing_file(QString::fromStdString(demo_ini.string()));
  rp::dashboard::common::LayoutStore::clear_all();

  rp::dashboard::ApiClient live_api(std::filesystem::temp_directory_path());
  rp::dashboard::atlas_shell::AtlasScreen screen;
  rp::dashboard::ScreenContext ctx;
  ctx.repo_root = repo_root.string();
  if (!api_url.isEmpty()) {
    live_api.set_base_url(api_url.toStdString());
    ctx.api = &live_api;
  }
  screen.attach(ctx);

  auto* w = screen.atlas_widget();
  w->setWindowTitle("Rogue Play Dashboard — Lore Atlas (#296)");
  w->resize(1440, 880);

  if (!api_url.isEmpty()) {
    w->show();
    w->reload();
    if (capture_dir.isEmpty()) {
      return app.exec();
    }
    QDir().mkpath(capture_dir);
    auto grab = [&](const QString& filename) {
      app.processEvents();
      app.processEvents();
      const QPixmap pm = w->grab();
      const QString out = QDir(capture_dir).filePath(filename);
      pm.save(out, "PNG");
      std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
                << ")\n";
    };

    bool index_ready = false;
    bool changes_ready = false;
    bool open_questions_ready = false;
    bool started_capture = false;
    auto maybe_run = [&]() {
      if (mode == QStringLiteral("319")) {
        if (!index_ready || started_capture) return;
        started_capture = true;
        QTimer::singleShot(350, &app, [&app, &grab, w]() {
          std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
          w->set_animations_enabled(false);
          w->fit_map();
          w->select_character(QStringLiteral("rose"), false);
          auto* dp = w->decisions_panel();
          if (!dp) {
            app.exit(1);
            return;
          }
          QObject::connect(
              dp, &rp::dashboard::atlas_shell::AtlasDecisionsPanel::decisions_load_completed, &app,
              [&app, &grab, w, dp](bool ok) {
                if (!ok) {
                  std::cerr << "atlas_shell_demo (319): live /lore/decisions fetch failed\n";
                  app.exit(1);
                  return;
                }
                QTimer::singleShot(250, &app, [&app, &grab, w, dp]() {
                  // 1. Default live Decisions tab (newest first, 156 decisions, Filter: Rose chip).
                  grab("319_01_decisions_tab_newest_first_live.png");

                  // 2. Filter by entity ("rose") -> shows Supersedes + Superseded decisions for Rose.
                  dp->set_entity_filter(QStringLiteral("rose"));
                  grab("319_02_decisions_entity_rose_superseded_live.png");
                  dp->clear_entity_filter();

                  // 3. Filter by date range (2026-11-24 .. 2026-11-28).
                  dp->set_date_range(QStringLiteral("2026-11-24"), QStringLiteral("2026-11-28"));
                  grab("319_03_decisions_date_range_live.png");

                  // 4. Filter §1 Rules -> shows canon rules incl. Rule 5 Retired badge.
                  dp->set_canon_rules_only(true);
                  grab("319_04_decisions_canon_rules_retired_live.png");

                  dp->reset_layout();
                  app.quit();
                });
              },
              Qt::SingleShotConnection);
          w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Decisions);
        });
        return;
      }

      if (mode == QStringLiteral("314")) {
        if (!index_ready || !changes_ready || started_capture) return;
        started_capture = true;
        QTimer::singleShot(350, &app, [&app, &grab, w, capture_dir]() {
          std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
          w->set_animations_enabled(false);
          w->fit_map();
          w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
          auto* cp = w->changes_panel();
          if (!cp) {
            app.exit(1);
            return;
          }

          auto grab_widget = [&app, capture_dir](QWidget* target, const QString& filename) {
            app.processEvents();
            app.processEvents();
            const QPixmap pm = target->grab();
            const QString out = QDir(capture_dir).filePath(filename);
            pm.save(out, "PNG");
            std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x"
                      << pm.height() << ")\n";
          };

          QObject::connect(
              cp, &rp::dashboard::atlas_shell::AtlasChangesPanel::feed_load_completed, &app,
              [&app, &grab, grab_widget, w, cp](bool ok) {
                if (!ok) {
                  std::cerr << "atlas_shell_demo (314): live /lore/changes?since=HEAD~50 failed\n";
                  app.exit(1);
                  return;
                }
                QTimer::singleShot(250, &app, [&app, &grab, grab_widget, w, cp]() {
                  // 1. Changes tab showing clickable commit subjects + Diff buttons on live commits.
                  grab("314_01_changes_tab_with_diff_buttons_live.png");

                  // Find a multi-file commit (prefer d7e570ed) from the live Changes feed.
                  const auto& entries = cp->displayed_changes();
                  if (entries.empty()) {
                    std::cerr << "atlas_shell_demo (314): no live commits found\n";
                    app.exit(1);
                    return;
                  }
                  const rp::dashboard::atlas_shell::LoreChangeEntry* picked = &entries.front();
                  for (const auto& e : entries) {
                    if (e.commit.rfind("d7e570ed", 0) == 0 || e.files.size() >= 2) {
                      picked = &e;
                      break;
                    }
                  }

                  auto* dlg = w->open_commit_diff_preview(
                      QString::fromStdString(picked->commit),
                      QString::fromStdString(picked->date),
                      QString::fromStdString(picked->author),
                      QString::fromStdString(picked->subject), true);

                  QObject::connect(
                      dlg, &rp::dashboard::atlas_shell::AtlasCommitDiffDialog::diff_load_completed,
                      &app,
                      [&app, grab_widget, w, dlg](bool diff_ok) {
                        if (!diff_ok) {
                          std::cerr << "atlas_shell_demo (314): commit diff fetch failed\n";
                          app.exit(1);
                          return;
                        }
                        QTimer::singleShot(250, &app, [&app, grab_widget, w, dlg]() {
                          // 2. Live read-only unified diff preview (multi-file: bible + world_map.json).
                          grab_widget(dlg, "314_02_commit_diff_preview_live.png");

                          // 3. Collapse all files to verify per-file collapse UI cleanly.
                          dlg->collapse_all_files();
                          grab_widget(dlg, "314_03_commit_diff_collapsed_per_file_live.png");
                          dlg->expand_all_files();

                          // 4. Open Source at exact new line from the first file/hunk.
                          if (!dlg->payload().files.empty()) {
                            const auto& f0 = dlg->payload().files.front();
                            emit dlg->open_source_requested(
                                QString::fromStdString(f0.path), f0.first_open_source_line());
                          }
                          QTimer::singleShot(250, &app, [&app, grab_widget, w, dlg]() {
                            if (auto* sd = w->active_source_dialog()) {
                              grab_widget(sd, "314_04_commit_diff_open_source_line_live.png");
                              sd->close();
                            }
                            dlg->close();
                            app.quit();
                          });
                        });
                      },
                      Qt::SingleShotConnection);
                });
              },
              Qt::SingleShotConnection);
          cp->set_since_input(QStringLiteral("HEAD~50"), true);
        });
        return;
      }

      if (mode == QStringLiteral("308")) {
        if (!index_ready || !changes_ready || started_capture) return;
        started_capture = true;
        QTimer::singleShot(350, &app, [&app, &grab, w]() {
          std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
          w->set_animations_enabled(false);
          w->fit_map();
          w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
          auto* cp = w->changes_panel();
          auto* mw = w->map_widget();
          if (!cp) {
            app.exit(1);
            return;
          }
          if (mw) mw->set_changed_since_enabled(true);

          QObject::connect(
              cp, &rp::dashboard::atlas_shell::AtlasChangesPanel::feed_load_completed, &app,
              [&app, &grab, w, cp](bool ok) {
                if (!ok) {
                  std::cerr << "atlas_shell_demo (308): live /lore/changes?since=HEAD~50 failed\n";
                  app.exit(1);
                  return;
                }
                QTimer::singleShot(250, &app, [&app, &grab, w, cp]() {
                  // 1. Default view: entity-less merge commit hidden (1 entity-less hidden),
                  //    current selection chip offered ("Filter: The Iron Conservatory").
                  w->select_pin(QStringLiteral("iron_conservatory"), false);
                  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
                  grab("308_01_changes_default_merge_hidden_live.png");

                  // 2. Toggle Entity-less ON -> reveals "Merge branch 'agent/cursor' into main".
                  cp->set_show_entityless(true);
                  grab("308_02_changes_show_entityless_live.png");
                  cp->set_show_entityless(false);

                  // 3. Apply Entity filter chip ("The Iron Conservatory") -> narrows commits
                  //    + drives #303 map highlight strictly to The Iron Conservatory!
                  cp->set_entity_filter(QStringLiteral("region"),
                                        QStringLiteral("iron_conservatory"));
                  grab("308_03_changes_entity_filter_and_map_highlight_live.png");
                  cp->clear_entity_filter();

                  // 4. Filter by File category ("Briefs") over HEAD~200 -> narrows to brief
                  //    commits + drives #303 map highlight to linked character pins!
                  QObject::connect(
                      cp, &rp::dashboard::atlas_shell::AtlasChangesPanel::feed_load_completed, &app,
                      [&app, &grab, cp](bool ok2) {
                        if (!ok2) {
                          app.exit(1);
                          return;
                        }
                        QTimer::singleShot(200, &app, [&app, &grab, cp]() {
                          cp->set_file_category_filter(
                              rp::dashboard::atlas_shell::ChangeFileCategory::Briefs);
                          grab("308_04_changes_file_filter_briefs_and_map_live.png");
                          cp->reset_layout();
                          app.quit();
                        });
                      },
                      Qt::SingleShotConnection);
                  cp->set_since_input(QStringLiteral("HEAD~200"), true);
                });
              },
              Qt::SingleShotConnection);
          cp->set_since_input(QStringLiteral("HEAD~50"), true);
        });
        return;
      }

      if (mode == QStringLiteral("302")) {
        if (!index_ready || !open_questions_ready || started_capture) return;
        started_capture = true;
        QTimer::singleShot(350, &app, [&app, &grab, w]() {
          std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
          w->set_animations_enabled(false);
          w->fit_map();

          // 1. Live Charlotte Inspector showing "Open questions: N (oldest X days) ▸".
          w->select_character(QStringLiteral("charlotte"), true);
          QTimer::singleShot(300, &app, [&app, &grab, w]() {
            grab("302_01_inspector_charlotte_open_questions.png");

            // 2. Live Gaps tab: existing Index & Lint Gaps + Open Questions grouped oldest-first.
            w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
            if (auto* oqp = w->open_questions_panel()) oqp->clear_entity_focus();
            QTimer::singleShot(200, &app, [&app, &grab, w]() {
              grab("302_02_gaps_tab_open_questions_live.png");

              // 3. Click Inspector link -> focused on Charlotte's open questions group.
              w->open_entity_open_questions(QStringLiteral("charlotte"));
              QTimer::singleShot(200, &app, [&app, &grab, w]() {
                grab("302_03_inspector_link_charlotte_focused.png");

                // 4. Focus region open question (twins_homeland) on map + open source preview.
                if (auto* oqp = w->open_questions_panel()) {
                  oqp->focus_entity_group(QStringLiteral("twins_homeland"));
                  emit oqp->question_row_clicked(QStringLiteral("twins_homeland"),
                                                 QStringLiteral("Twin Sovereigns' homeland"),
                                                 QStringLiteral("twins_homeland"));
                }
                QTimer::singleShot(250, &app, [&app, &grab, w]() {
                  grab("302_04_gaps_row_focus_region_live.png");
                  w->open_question_source(QStringLiteral("docs/design/characters/character_1_brief.md"),
                                          QStringLiteral("#94-relationships-foils-and-pair-gates"),
                                          QStringLiteral("TODO(overseer)"), 259, true);
                  QTimer::singleShot(200, &app, [&app, &grab, w]() {
                    if (auto* dlg = w->active_source_dialog()) {
                      dlg->close();
                    }
                    app.quit();
                  });
                });
              });
            });
          });
        });
        return;
      }

      if (!index_ready || !changes_ready || started_capture) return;
      started_capture = true;
      QTimer::singleShot(350, [&]() {
        std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
        w->set_animations_enabled(false);
        w->fit_map();

        // 1. Live Character Inspector ("Charlotte") scrolled to Source Citation + live "Last changed".
        w->select_character(QStringLiteral("charlotte"), true);
        QTimer::singleShot(300, &app, [&app, &grab, w]() {
          if (auto* sa = w->findChild<QScrollArea*>()) {
            if (auto* sb = sa->verticalScrollBar()) sb->setValue(sb->maximum());
          }
          grab("296_01_charlotte_last_changed_live.png");

          // 2. Live Building Inspector ("Dead Capital" in Eastern Empire) with live "Last changed".
          w->select_building(QStringLiteral("eastern_empire"), QStringLiteral("dead_capital"), true);
          QTimer::singleShot(200, &app, [&app, &grab, w]() {
            if (auto* sa = w->findChild<QScrollArea*>()) {
              if (auto* sb = sa->verticalScrollBar()) sb->setValue(0);
            }
            grab("296_02_building_last_changed_live.png");

            // 3. Live "Changes" drawer tab (HEAD~20) showing the throwaway brief commit live at top.
            auto* cp = w->changes_panel();
            QObject::connect(
                cp, &rp::dashboard::atlas_shell::AtlasChangesPanel::feed_load_completed, &app,
                [&app, &grab, cp, step = 0](bool) mutable {
                  ++step;
                  if (step == 1) {
                    QTimer::singleShot(150, &app, [&grab, cp]() {
                      grab("296_03_recent_changes_tab_live.png");
                      // 4. Future ISO date -> Empty state strip.
                      cp->set_since_input(QStringLiteral("2099-01-01"), true);
                    });
                  } else if (step == 2) {
                    QTimer::singleShot(150, &app, [&grab, cp]() {
                      grab("296_04_changes_date_empty.png");
                      // 5. Invalid rev -> Error state strip with Retry.
                      cp->set_since_input(QStringLiteral("no_such_rev_296"), true);
                    });
                  } else if (step == 3) {
                    QTimer::singleShot(150, &app, [&app, &grab]() {
                      grab("296_05_changes_error_strip.png");
                      app.quit();
                    });
                  }
                });
            w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
          });
        });
      });
    };

    QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::index_load_completed, &app,
                     [&](bool ok) {
                       if (!ok) {
                         std::cerr << "atlas_shell_demo: live /lore/index fetch failed\n";
                         app.exit(1);
                         return;
                       }
                       index_ready = true;
                       maybe_run();
                     });
    QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::entity_changes_load_completed,
                     &app, [&](bool ok) {
                       if (!ok) {
                         std::cerr << "atlas_shell_demo: live /lore/changes fetch failed\n";
                         app.exit(1);
                         return;
                       }
                       changes_ready = true;
                       maybe_run();
                     });
    QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::open_questions_load_completed,
                     &app, [&](bool ok) {
                       if (!ok && mode == QStringLiteral("302")) {
                         std::cerr << "atlas_shell_demo: live /lore/open-questions fetch failed\n";
                         app.exit(1);
                         return;
                       }
                       open_questions_ready = ok;
                       maybe_run();
                     });
    QTimer::singleShot(15000, &app, [&]() {
      std::cerr << "atlas_shell_demo: timed out waiting for live server capture\n";
      app.exit(2);
    });
    return app.exec();
  }

  const auto fixture = fixture_override.empty()
                           ? (repo_root / "control/test/fixtures/lore_index_v0.json")
                           : fixture_override;
  std::ifstream fin(fixture, std::ios::binary);
  const std::string index_json((std::istreambuf_iterator<char>(fin)),
                               std::istreambuf_iterator<char>());
  std::string load_err;
  if (index_json.empty() || !w->load_index_json(index_json, &load_err)) {
    std::cerr << "atlas_shell_demo: cannot load " << fixture << " " << load_err << "\n";
    return 1;
  }
  w->show();

  if (capture_dir.isEmpty()) {
    return app.exec();
  }

  QDir().mkpath(capture_dir);
  auto grab = [&](const QString& filename) {
    app.processEvents();
    app.processEvents();
    const QPixmap pm = w->grab();
    const QString out = QDir(capture_dir).filePath(filename);
    pm.save(out, "PNG");
    std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
              << ")\n";
  };

  QTimer::singleShot(350, [&]() {
    std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";

    // Disable crossfade delay during automated screenshot grabs so frames capture at full opacity.
    w->set_animations_enabled(false);

    // 1. Overview with reworked 46 px header, Iron Conservatory medallion & linked cast portraits.
    w->fit_map();
    w->select_pin("iron_conservatory", false);
    grab("275_01_overview_conservatory.png");

    // 2. Character side-panel portrait header: Charlotte (T0/mapped portrait, clean prose).
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=charlotte"));
    grab("275_02_character_charlotte_portrait.png");

    // 3. Safe Share: T0 ON -> masks non-T0/null-tier portrait cleanly with amber T0 MASK.
    w->set_safe_share(true);
    grab("275_03_safe_share_masked.png");
    w->set_safe_share(false);

    // 4. Missing portrait ('?') + clean prose: Thalassa.
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
    grab("275_04_missing_portrait_thalassa.png");

    // 5. Open Gaps tab inside the right drawer.
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
    grab("275_05_open_gaps_tab.png");

    // 6. Collapsed drawer (100% edge-to-edge map focus) + Motion: ON badge visible.
    w->set_animations_enabled(true);
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Inspector);
    w->set_drawer_collapsed(true);
    QTimer::singleShot(260, [&]() {
      grab("275_06_drawer_collapsed_full_map.png");

      // 7. Reopen drawer & verify Pin Nudge Workbench (N) + 2D Graph + Error strip.
      w->set_animations_enabled(false);
      w->set_drawer_collapsed(false);
      w->set_nudge_mode(true);
      w->select_pin("annex", true);
      emit w->map_widget()->pin_nudged(QStringLiteral("annex"), 0.634, 0.252);
      w->map_widget()->set_pin_uv_override(QStringLiteral("annex"), 0.634, 0.252);
      grab("275_07_nudge_workbench.png");
      w->nudge_workbench()->reset();
      w->set_nudge_mode(false);

      app.quit();
    });
  });

  return app.exec();
}
