#include <QApplication>
#include <unistd.h>

#include <clocale>
#include <filesystem>
#include <iostream>
#include <string>

#include "desk/app/extract_screen.hpp"
#include "desk/app/main_window.hpp"
#include "desk/app/server_launcher.hpp"
#include "desk/core/api/api_client.hpp"
#include "desk/core/screen.h"
#include "desk/core/settings_store.hpp"
#include "desk/screens/jobs/jobs_screen.hpp"
#include "desk/screens/library/library_screen.hpp"
#include "desk/screens/overview/overview_screen.hpp"
#include "desk/screens/drafts/drafts_screen.hpp"
#include "desk/screens/presets/presets_screen.hpp"
#include "desk/screens/provenance/provenance_screen.hpp"
#include "desk/screens/review/review_screen.hpp"
#include "desk/screens/search/search_screen.hpp"
#include "desk/screens/stitch/stitch_screen.hpp"
#include "desk/screens/stitch/workspace_screen.hpp"
#include "desk/screens/tasks/tasks_screen.hpp"
#include "desk/screens/curate/curate_screen.hpp"
#include "desk/screens/dataset/dataset_screen.hpp"
#include "desk/screens/gallery/gallery_screen.hpp"
#include "desk/screens/inspect/inspect_screen.hpp"
#include "desk/screens/media/media_screen.hpp"
#include "desk/screens/review/review_screen.hpp"
#include "desk/screens/stats/stats_screen.hpp"
#include "desk/screens/blind/blind_screen.hpp"
#include "desk/screens/crawl/crawl_screen.hpp"
#include "desk/screens/economy/economy_screen.hpp"
#include "desk/screens/editor/editor_screen.hpp"
#include "desk/screens/report/report_screen.hpp"
#include "desk/screens/stitch/stitch_screen.hpp"
#include "desk/screens/stitch/workspace_screen.hpp"
#include "desk/screens/studio/studio_screen.hpp"
#include "desk/screens/training/training_screen.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("rp_desk_gui_smoke_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  rp::desk::SettingsStore settings(rp::desk::SettingsStore::default_path(tmp_root));
  rp::desk::ApiClient api(tmp_root);
  api.set_base_url("http://127.0.0.1:18879");
  rp::desk::ServerLauncher launcher(tmp_root, "127.0.0.1", 18879);
  rp::desk::MainWindow window(&api, &settings, &launcher, tmp_root.string(), tmp_root.string());

  // 1. Verify real screens replaced the placeholders through rp::desk::Screen.
  auto* extract_scr = dynamic_cast<rp::desk::ExtractScreen*>(window.screen_by_id("extract"));
  auto* review_scr = dynamic_cast<rp::desk::review::ReviewScreen*>(window.screen_by_id("review"));
  auto* stitch_scr = dynamic_cast<rp::desk::stitch::StitchScreen*>(window.screen_by_id("stitch"));
  auto* ws_scr = dynamic_cast<rp::desk::stitch::StitchWorkspaceScreen*>(
      window.screen_by_id("stitch-workspace"));
  auto* tasks_scr = dynamic_cast<rp::desk::tasks::TasksScreen*>(window.screen_by_id("tasks"));
  auto* overview_scr =
      dynamic_cast<rp::desk::overview::OverviewScreen*>(window.screen_by_id("overview"));
  auto* jobs_scr = dynamic_cast<rp::desk::jobs::JobQueueScreen*>(window.screen_by_id("jobs"));
  auto* library_scr =
      dynamic_cast<rp::desk::library::LibraryScreen*>(window.screen_by_id("library"));
  check(extract_scr != nullptr && extract_scr->widget() != nullptr,
        "Extract screen is registered as real ExtractScreen");
  check(extract_scr && extract_scr->player() != nullptr && extract_scr->options_panel() != nullptr &&
            extract_scr->export_panel() != nullptr && extract_scr->queue_panel() != nullptr &&
            extract_scr->recents_panel() != nullptr && extract_scr->gallery_panel() != nullptr,
        "Extract screen composes player + all 5 side panels");
  check(review_scr != nullptr && review_scr->widget() != nullptr,
        "Review screen is registered as real ReviewScreen");
  check(stitch_scr != nullptr && stitch_scr->widget() != nullptr,
        "Stitch screen is registered as real StitchScreen");
  check(ws_scr != nullptr && ws_scr->widget() != nullptr,
        "Stitch Workspace screen is registered as real StitchWorkspaceScreen");
  check(tasks_scr != nullptr && tasks_scr->widget() != nullptr,
        "Tasks screen is registered as real TasksScreen");
  check(overview_scr != nullptr && overview_scr->widget() != nullptr,
        "Overview screen is registered as real OverviewScreen");
  check(jobs_scr != nullptr && jobs_scr->widget() != nullptr,
        "Job Queue screen is registered as real JobQueueScreen");
  check(library_scr != nullptr && library_scr->widget() != nullptr,
        "Library screen is registered as real LibraryScreen");
  check(dynamic_cast<rp::desk::curate::CurateScreen*>(window.screen_by_id("curate")) != nullptr,
        "Curate screen is registered as real CurateScreen");
  check(dynamic_cast<rp::desk::dataset::DatasetScreen*>(window.screen_by_id("dataset")) != nullptr,
        "Dataset screen is registered as real DatasetScreen");
  check(dynamic_cast<rp::desk::inspect::InspectScreen*>(window.screen_by_id("inspect")) != nullptr,
        "Inspect screen is registered as real InspectScreen");
  check(dynamic_cast<rp::desk::gallery::GalleryScreen*>(window.screen_by_id("gallery")) != nullptr,
        "Gallery screen is registered as real GalleryScreen");
  check(dynamic_cast<rp::desk::media::MediaScreen*>(window.screen_by_id("media")) != nullptr,
        "Media screen is registered as real MediaScreen");
  check(dynamic_cast<rp::desk::studio::StudioScreen*>(window.screen_by_id("studio")) != nullptr,
        "Studio screen is registered as real StudioScreen");
  // #229: Training, Drafts, Presets, Provenance, Search registered as real
  // screens instead of placeholders.
  auto* training_scr =
      dynamic_cast<rp::desk::training::TrainingScreen*>(window.screen_by_id("training"));
  auto* drafts_scr = dynamic_cast<rp::desk::drafts::DraftsScreen*>(window.screen_by_id("drafts"));
  auto* presets_scr =
      dynamic_cast<rp::desk::presets::PresetsScreen*>(window.screen_by_id("presets"));
  auto* provenance_scr =
      dynamic_cast<rp::desk::provenance::ProvenanceScreen*>(window.screen_by_id("provenance"));
  auto* search_scr = dynamic_cast<rp::desk::search::SearchScreen*>(window.screen_by_id("search"));
  check(training_scr != nullptr && training_scr->widget() != nullptr,
        "Training screen is registered as real TrainingScreen");
  check(drafts_scr != nullptr && drafts_scr->widget() != nullptr,
        "Drafts screen is registered as real DraftsScreen");
  check(presets_scr != nullptr && presets_scr->widget() != nullptr,
        "Presets screen is registered as real PresetsScreen");
  check(provenance_scr != nullptr && provenance_scr->widget() != nullptr,
        "Provenance screen is registered as real ProvenanceScreen");
  check(search_scr != nullptr && search_scr->widget() != nullptr,
        "Search screen is registered as real SearchScreen");
  if (search_scr) {
    auto* search_w = qobject_cast<rp::desk::search::SearchWidget*>(search_scr->widget());
    check(search_w != nullptr && search_w->source() == "danbooru",
          "Search widget keeps the web default source");
  }
  auto* stats_scr = dynamic_cast<rp::desk::stats::StatsScreen*>(window.screen_by_id("stats"));
  check(stats_scr != nullptr && stats_scr->widget() != nullptr,
        "Stats screen is registered as real StatsScreen");
  check(dynamic_cast<rp::desk::economy::EconomyScreen*>(window.screen_by_id("economy")) != nullptr,
        "Economy screen registered");
  check(dynamic_cast<rp::desk::report::ReportScreen*>(window.screen_by_id("report")) != nullptr,
        "Report screen registered");
  check(dynamic_cast<rp::desk::crawl::CrawlScreen*>(window.screen_by_id("crawl")) != nullptr,
        "Crawl screen registered");
  check(dynamic_cast<rp::desk::blind::BlindScreen*>(window.screen_by_id("blind")) != nullptr,
        "Blind screen registered");
  check(dynamic_cast<rp::desk::editor::EditorScreen*>(window.screen_by_id("editor")) != nullptr,
        "Editor screen registered");

  // 2. Nav filter narrows cleanly.
  window.set_nav_filter("Extract");
  check(window.visible_nav_item_count() == 1, "nav filter narrows to Extract");
  window.set_nav_filter("");
  window.set_nav_filter("Presets");
  check(window.visible_nav_item_count() >= 1 && window.visible_nav_item_count() < 6, "nav filter narrows to Presets");
  window.set_nav_filter("");

  // 3. Navigate through Extract -> Review -> Stitch -> Stitch Workspace -> Extract.
  check(window.navigate_to("extract"), "navigate to extract");
  check(window.active_screen_id() == "extract", "active screen is extract");
  if (extract_scr) {
    // Open a virtual path in session and confirm it survives screen switches.
    extract_scr->player()->session().open_or_activate("/tmp/smoke_ep01.mkv");
    check(extract_scr->player()->active_video_path() == "/tmp/smoke_ep01.mkv",
          "Extract session records active video");
  }

  check(window.navigate_to("#/review?library=concepts"), "deep-link navigate to review");
  check(window.active_screen_id() == "review", "active screen updated to review");

  check(window.navigate_to("#/stitch?inputs=/tmp/a.png,/tmp/b.png"), "deep-link navigate to stitch");
  check(window.active_screen_id() == "stitch", "active screen updated to stitch");
  auto* stitch_w = stitch_scr ? qobject_cast<rp::desk::stitch::StitchWidget*>(stitch_scr->widget())
                              : nullptr;
  check(stitch_w != nullptr && stitch_w->form_state().inputs.size() == 2,
        "StitchScreen received deep-link inputs");

  check(window.navigate_to("#/stitch-workspace?path=/tmp/out_stitch1.png"),
        "deep-link navigate to stitch-workspace");
  check(window.active_screen_id() == "stitch-workspace", "active screen updated to stitch-workspace");

  check(window.navigate_to("overview"), "navigate to overview");
  check(window.active_screen_id() == "overview", "active screen updated to overview");

  check(window.navigate_to("#/tasks?open=0123456789abcdef0123456789abcdef"),
        "deep-link navigate to tasks");
  check(window.active_screen_id() == "tasks", "active screen updated to tasks");
  if (tasks_scr) {
    auto* tw = qobject_cast<rp::desk::tasks::TasksWidget*>(tasks_scr->widget());
    rp::desk::tasks::TaskList tl;
    const std::string sample = R"json({"unread":1,"pending":1,"open":1,"tasks":[{"id":"0123456789abcdef0123456789abcdef","title":"Ask Block Check","description":"Verify inline ask rendering","where":"Tasks","link":"#/tasks?open=0123456789abcdef0123456789abcdef","created_by":"claude","created_at":"2026-11-25T14:00:00Z","status":"pending","read_at":null,"items":[],"history":[],"doc":{"markdown":"# Note\n```ask\n{\"id\":\"q1\",\"type\":\"yesno\",\"prompt\":\"Approve?\"}\n```\n","questions":[{"id":"q1","type":"yesno","prompt":"Approve?","required":true}]},"answers":{"values":{},"saved_at":null,"submitted_at":null}}]})json";
    check(rp::desk::tasks::parse_task_list_json(sample, tl), "parse sample ask-block task");
    if (tw) {
      tw->set_task_list(tl);
      check(tw->open_note_reader("0123456789abcdef0123456789abcdef") != nullptr,
            "TasksScreen opened NoteReaderWidget for deep-linked ask-block task");
    }
  }

  check(window.navigate_to("queue"), "legacy alias queue navigates to jobs");
  check(window.active_screen_id() == "jobs", "active screen updated to jobs");

  check(window.navigate_to("library"), "navigate to library");
  check(window.active_screen_id() == "library", "active screen updated to library");
  check(window.navigate_to("curate"), "navigate to curate");
  check(window.active_screen_id() == "curate", "active screen updated to curate");
  check(window.navigate_to("dataset"), "navigate to dataset");
  check(window.active_screen_id() == "dataset", "active screen updated to dataset");
  check(window.navigate_to("#/inspect?a=concepts:a.png&b=concepts:b.png"), "navigate to inspect");
  check(window.active_screen_id() == "inspect", "active screen updated to inspect");
  check(window.navigate_to("gallery"), "navigate to gallery");
  check(window.active_screen_id() == "gallery", "active screen updated to gallery");
  check(window.navigate_to("media"), "navigate to media");
  check(window.active_screen_id() == "media", "active screen updated to media");
  check(window.navigate_to("studio"), "navigate to studio");
  check(window.active_screen_id() == "studio", "active screen updated to studio");

  check(window.navigate_to("extract"), "navigate back to extract");
  if (extract_scr) {
    check(extract_scr->player()->active_video_path() == "/tmp/smoke_ep01.mkv",
          "Extract keeps active video across screen switches");
  }

  window.apply_theme("obsidian");
  check(settings.get_string("ui.theme") == "obsidian", "theme persisted in SettingsStore");

  // 4. Verify offline banner appears cleanly when control health fails against closed port.
  window.check_control_health();
  for (int i = 0; i < 40 && !window.is_offline_banner_visible(); ++i) {
    app.processEvents();
    ::usleep(10000);
  }
  check(!window.is_control_online(), "control marked offline when port is closed");
  check(window.is_offline_banner_visible(),
        "offline banner shown when control health fails");
  check(window.health_pill_text() == "Control: offline",
        "health pill reflects offline state");

  window.show();
  app.processEvents();
  window.close();
  app.processEvents();

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures > 0) return 1;
  std::cout << "desk_gui_smoke: PASS\n";
  return 0;
}
