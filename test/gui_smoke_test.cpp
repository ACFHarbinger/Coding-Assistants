#include <QApplication>
#include <QKeyEvent>
#include <unistd.h>

#include <algorithm>
#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>

#include "dashboard/util/isolated_settings.hpp"
#include "dashboard/app/extract_screen.hpp"
#include "dashboard/app/main_window.hpp"
#include "dashboard/app/server_launcher.hpp"
#include "dashboard/app/single_instance.hpp"
#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/screen.h"
#include "dashboard/core/settings_store.hpp"
#include "dashboard/core/theme.hpp"
#include "dashboard/screens/common/layout_store.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"
#include "dashboard/screens/jobs/jobs_screen.hpp"
#include "dashboard/screens/library/library_screen.hpp"
#include "dashboard/screens/overview/overview_screen.hpp"
#include "dashboard/screens/drafts/drafts_screen.hpp"
#include "dashboard/screens/presets/presets_screen.hpp"
#include "dashboard/screens/provenance/provenance_screen.hpp"
#include "dashboard/screens/research/research_screen.hpp"
#include "dashboard/screens/server/server_screen.hpp"
#include "dashboard/screens/review/review_screen.hpp"
#include "dashboard/screens/search/search_screen.hpp"
#include "dashboard/screens/stitch/stitch_screen.hpp"
#include "dashboard/screens/stitch/workspace_screen.hpp"
#include "dashboard/screens/tasks/tasks_screen.hpp"
#include "dashboard/screens/curate/curate_screen.hpp"
#include "dashboard/screens/dataset/dataset_screen.hpp"
#include "dashboard/screens/gallery/gallery_screen.hpp"
#include "dashboard/screens/inspect/inspect_screen.hpp"
#include "dashboard/screens/media/media_screen.hpp"
#include "dashboard/screens/review/review_screen.hpp"
#include "dashboard/screens/stats/stats_screen.hpp"
#include "dashboard/screens/blind/blind_screen.hpp"
#include "dashboard/screens/crawl/crawl_screen.hpp"
#include "dashboard/screens/economy/economy_screen.hpp"
#include "dashboard/screens/editor/editor_screen.hpp"
#include "dashboard/screens/report/report_screen.hpp"
#include "dashboard/screens/stitch/stitch_screen.hpp"
#include "dashboard/screens/stitch/workspace_screen.hpp"
#include "dashboard/screens/studio/studio_screen.hpp"
#include "dashboard/screens/training/training_screen.hpp"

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
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("rp_dashboard_gui_smoke_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  rp::dashboard::SettingsStore settings(rp::dashboard::SettingsStore::default_path(tmp_root));
  rp::dashboard::ApiClient api(tmp_root);
  api.set_base_url("http://127.0.0.1:18879");
  rp::dashboard::ServerLauncher launcher(tmp_root, "127.0.0.1", 18879);
  rp::dashboard::MainWindow window(&api, &settings, &launcher, tmp_root.string(), tmp_root.string());

  // 1. Verify real screens replaced the placeholders through rp::dashboard::Screen.
  auto* extract_scr = dynamic_cast<rp::dashboard::ExtractScreen*>(window.screen_by_id("extract"));
  auto* review_scr = dynamic_cast<rp::dashboard::review::ReviewScreen*>(window.screen_by_id("review"));
  auto* stitch_scr = dynamic_cast<rp::dashboard::stitch::StitchScreen*>(window.screen_by_id("stitch"));
  auto* ws_scr = dynamic_cast<rp::dashboard::stitch::StitchWorkspaceScreen*>(
      window.screen_by_id("stitch-workspace"));
  auto* tasks_scr = dynamic_cast<rp::dashboard::tasks::TasksScreen*>(window.screen_by_id("tasks"));
  auto* overview_scr =
      dynamic_cast<rp::dashboard::overview::OverviewScreen*>(window.screen_by_id("overview"));
  auto* jobs_scr = dynamic_cast<rp::dashboard::jobs::JobQueueScreen*>(window.screen_by_id("jobs"));
  auto* library_scr =
      dynamic_cast<rp::dashboard::library::LibraryScreen*>(window.screen_by_id("library"));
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
  check(dynamic_cast<rp::dashboard::curate::CurateScreen*>(window.screen_by_id("curate")) != nullptr,
        "Curate screen is registered as real CurateScreen");
  check(dynamic_cast<rp::dashboard::dataset::DatasetScreen*>(window.screen_by_id("dataset")) != nullptr,
        "Dataset screen is registered as real DatasetScreen");
  check(dynamic_cast<rp::dashboard::inspect::InspectScreen*>(window.screen_by_id("inspect")) != nullptr,
        "Inspect screen is registered as real InspectScreen");
  check(dynamic_cast<rp::dashboard::gallery::GalleryScreen*>(window.screen_by_id("gallery")) != nullptr,
        "Gallery screen is registered as real GalleryScreen");
  check(dynamic_cast<rp::dashboard::media::MediaScreen*>(window.screen_by_id("media")) != nullptr,
        "Media screen is registered as real MediaScreen");
  check(dynamic_cast<rp::dashboard::studio::StudioScreen*>(window.screen_by_id("studio")) != nullptr,
        "Studio screen is registered as real StudioScreen");
  // #229: Training, Drafts, Presets, Provenance, Search registered as real
  // screens instead of placeholders.
  auto* training_scr =
      dynamic_cast<rp::dashboard::training::TrainingScreen*>(window.screen_by_id("training"));
  auto* drafts_scr = dynamic_cast<rp::dashboard::drafts::DraftsScreen*>(window.screen_by_id("drafts"));
  auto* presets_scr =
      dynamic_cast<rp::dashboard::presets::PresetsScreen*>(window.screen_by_id("presets"));
  auto* provenance_scr =
      dynamic_cast<rp::dashboard::provenance::ProvenanceScreen*>(window.screen_by_id("provenance"));
  auto* search_scr = dynamic_cast<rp::dashboard::search::SearchScreen*>(window.screen_by_id("search"));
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
    auto* search_w = qobject_cast<rp::dashboard::search::SearchWidget*>(search_scr->widget());
    check(search_w != nullptr && search_w->source() == "danbooru",
          "Search widget keeps the web default source");
  }
  auto* stats_scr = dynamic_cast<rp::dashboard::stats::StatsScreen*>(window.screen_by_id("stats"));
  check(stats_scr != nullptr && stats_scr->widget() != nullptr,
        "Stats screen is registered as real StatsScreen");
  check(dynamic_cast<rp::dashboard::economy::EconomyScreen*>(window.screen_by_id("economy")) != nullptr,
        "Economy screen registered");
  check(dynamic_cast<rp::dashboard::report::ReportScreen*>(window.screen_by_id("report")) != nullptr,
        "Report screen registered");
  check(dynamic_cast<rp::dashboard::crawl::CrawlScreen*>(window.screen_by_id("crawl")) != nullptr,
        "Crawl screen registered");
  check(dynamic_cast<rp::dashboard::blind::BlindScreen*>(window.screen_by_id("blind")) != nullptr,
        "Blind screen registered");
  check(dynamic_cast<rp::dashboard::editor::EditorScreen*>(window.screen_by_id("editor")) != nullptr,
        "Editor screen registered");
  auto* atlas_scr =
      dynamic_cast<rp::dashboard::atlas_shell::AtlasScreen*>(window.screen_by_id("atlas"));
  check(atlas_scr != nullptr && atlas_scr->widget() != nullptr,
        "Atlas screen is registered as real AtlasScreen");
  auto* research_scr =
      dynamic_cast<rp::dashboard::research::ResearchScreen*>(window.screen_by_id("research"));
  check(research_scr != nullptr && research_scr->widget() != nullptr,
        "Research screen is registered as real ResearchScreen");

  // Lane 29: Server screen registered, navigable, and renders the launcher state.
  auto* server_scr = dynamic_cast<rp::dashboard::server::ServerScreen*>(window.screen_by_id("server"));
  check(server_scr != nullptr && server_scr->widget() != nullptr,
        "Server screen is registered as real ServerScreen");
  check(window.navigate_to("server") && window.active_screen_id() == "server",
        "navigates to the Server screen");
  if (server_scr) {
    auto* server_w = qobject_cast<rp::dashboard::server::ServerWidget*>(server_scr->widget());
    check(server_w != nullptr, "Server screen widget is a ServerWidget");
    if (server_w) {
      server_w->refresh_now();
      check(server_w->state_value()->text() == "Stopped",
            "Server screen shows Stopped with no server running");
      check(server_w->host_edit()->text() == "127.0.0.1", "Server form defaults to loopback");
      check(!server_w->autostart_check()->isChecked(), "Server auto-start defaults off");
      check(server_w->start_button()->isEnabled() && !server_w->stop_button()->isEnabled(),
            "Server actions match the stopped state");
    }
  }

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
  auto* stitch_w = stitch_scr ? qobject_cast<rp::dashboard::stitch::StitchWidget*>(stitch_scr->widget())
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
    auto* tw = qobject_cast<rp::dashboard::tasks::TasksWidget*>(tasks_scr->widget());
    rp::dashboard::tasks::TaskList tl;
    const std::string sample = R"json({"unread":1,"pending":1,"open":1,"tasks":[{"id":"0123456789abcdef0123456789abcdef","title":"Ask Block Check","description":"Verify inline ask rendering","where":"Tasks","link":"#/tasks?open=0123456789abcdef0123456789abcdef","created_by":"claude","created_at":"2026-11-25T14:00:00Z","status":"pending","read_at":null,"items":[],"history":[],"doc":{"markdown":"# Note\n```ask\n{\"id\":\"q1\",\"type\":\"yesno\",\"prompt\":\"Approve?\"}\n```\n","questions":[{"id":"q1","type":"yesno","prompt":"Approve?","required":true}]},"answers":{"values":{},"saved_at":null,"submitted_at":null}}]})json";
    check(rp::dashboard::tasks::parse_task_list_json(sample, tl), "parse sample ask-block task");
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
  check(window.navigate_to("#/research?tab=runs"), "deep-link navigate to research");
  check(window.active_screen_id() == "research", "active screen updated to research");
  {
    bool open_journal = false, add_result = false, launch = false;
    for (const auto& e : window.collect_palette_entries()) {
      open_journal = open_journal || e.label == "Research: open journal";
      add_result = add_result || e.label == "Research: add result";
      launch = launch || e.label == "Research: launch experiment";
    }
    check(open_journal && add_result && launch,
          "Ctrl+K palette lists the three Research commands on the Research screen");
  }
  check(window.navigate_to("gallery"), "navigate to gallery");
  check(window.active_screen_id() == "gallery", "active screen updated to gallery");
  check(window.navigate_to("media"), "navigate to media");
  check(window.active_screen_id() == "media", "active screen updated to media");
  check(window.navigate_to("studio"), "navigate to studio");
  check(window.active_screen_id() == "studio", "active screen updated to studio");

  check(window.navigate_to("#/atlas?pin=annex"), "deep-link navigate to atlas pin");
  check(window.active_screen_id() == "atlas", "active screen updated to atlas");
  check(window.navigate_to("#/atlas?who=thalassa&view=graph"), "deep-link navigate to atlas who");
  check(window.active_screen_id() == "atlas", "active screen stays on atlas for who deep link");

  check(window.navigate_to("#/cast?who=alder&tab=characters"), "deep-link navigate to cast who");
  auto* cast_scr = dynamic_cast<rp::dashboard::cast::CastScreen*>(window.screen_by_id("cast"));
  check(window.active_screen_id() == "cast" && cast_scr != nullptr,
        "Cast screen is registered as real CastScreen");
  if (cast_scr) {
    check(cast_scr->cast_widget()->current_tab() == rp::dashboard::cast::Tab::Characters,
          "Cast deep link opens the Characters view");
    const auto cast_entries = window.collect_palette_entries();
    check(std::any_of(cast_entries.begin(), cast_entries.end(),
                      [](const auto& e) { return e.id == "cast.view.designer"; }),
          "Ctrl+K palette surfaces the Cast screen's commands");
  }

  check(window.navigate_to("extract"), "navigate back to extract");
  if (extract_scr) {
    check(extract_scr->player()->active_video_path() == "/tmp/smoke_ep01.mkv",
          "Extract keeps active video across screen switches");
  }

  window.apply_theme("obsidian");
  check(settings.get_string("ui.theme") == "obsidian", "theme persisted in SettingsStore");
  check(window.styleSheet().contains("QPushButton#statCard"),
        "shared theme QSS styles overview stat cards");
  check(window.styleSheet().contains("#0d1017"), "obsidian QSS applied from shared palette");

  {
    const std::string before = window.active_screen_id();
    window.cycle_screen(1);
    check(window.active_screen_id() != before, "cycle_screen(1) leaves the current screen");
    window.cycle_screen(-1);
    check(window.active_screen_id() == before, "cycle_screen(-1) returns to the previous screen");
  }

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

  // 5. Verify Tasks unread nav badge updates live (both directly and via TasksWidget::tasks_loaded).
  window.set_tasks_unread_count(3);
  check(window.tasks_unread_count() == 3, "tasks unread count stored");
  check(window.nav_item_text("tasks") == "Tasks (3)",
        "Tasks nav item displays live unread badge");
  window.set_nav_filter("Tasks");
  check(window.nav_item_text("tasks") == "Tasks (3)",
        "Tasks unread badge survives nav filter rebuild");
  window.set_nav_filter("");
  window.set_tasks_unread_count(0);
  check(window.nav_item_text("tasks") == "Tasks",
        "Tasks nav item clears badge when unread == 0");

  // 5b. Floating task tray: lists open tasks (in progress first) with ask-block
  //     steps, header click collapses/expands, row click opens the task.
  {
    auto* tray = window.task_tray();
    check(tray != nullptr, "task tray exists");
    rp::dashboard::tasks::TaskList list;
    const std::string json = R"({"tasks":[
      {"id":"t1","title":"Review round","status":"pending","where":"Atlas","created_by":"claude",
       "doc":{"markdown":"x","questions":[
         {"id":"a","type":"single","prompt":"Path finder","options":["Approve","Reject"]},
         {"id":"b","type":"text","prompt":"Notes","required":false}]},
       "answers":{"values":{"a":{"choice":"Approve"}}}},
      {"id":"t2","title":"Pick icons","status":"in_progress","description":"Choose building icons"},
      {"id":"t3","title":"Old","status":"done"}],
      "unread":0,"pending":1,"open":2})";
    std::string err;
    check(rp::dashboard::tasks::parse_task_list_json(json, list, &err), "tray fixture parses");
    tray->set_task_list(list);
    app.processEvents();
    check(tray->in_progress_count() == 1 && tray->waiting_count() == 1 && tray->row_count() == 2,
          "tray shows only open tasks (done hidden)");
    check(tray->header_text().contains("1 in progress") && tray->header_text().contains("1 waiting"),
          "tray header counts in-progress and waiting tasks");
    check(tray->step_count() == 3 && tray->answered_step_count() == 1,
          "tray lists each task's steps and ticks answered questions");
    check(tray->header_button()->parentWidget() != tray,
          "tray toggle lives in the header bar");
    const bool was_collapsed = tray->is_collapsed();
    tray->header_button()->click();
    check(tray->is_collapsed() != was_collapsed, "header click toggles the tray");
    tray->header_button()->click();
    check(tray->is_collapsed() == was_collapsed, "second header click restores the tray");
    tray->set_collapsed(false);
    check(tray->panel_shown(), "expanded tray with open tasks shows its panel");
    {
      QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
      QApplication::sendEvent(&window, &esc);
      app.processEvents();
    }
    check(tray->is_collapsed() && !tray->panel_shown(),
          "Escape collapses the open-tasks tray so it covers nothing");
    tray->set_collapsed(false);
    rp::dashboard::tasks::TaskList none;
    tray->set_task_list(none);
    app.processEvents();
    check(!tray->panel_shown() && tray->isHidden() &&
              tray->header_text().contains("nothing open"),
          "tray with nothing open hides its panel and covers nothing");
    tray->set_task_list(list);
    app.processEvents();
    check(tray->panel_shown(), "tray panel returns when tasks open again");
    tray->set_collapsed(was_collapsed);
    emit tray->task_activated(QStringLiteral("t1"));
    app.processEvents();
    check(window.active_screen_id() == "tasks", "clicking a tray task opens the Tasks screen");
  }

  // 6. Verify SingleInstanceGuard IPC round trip + MainWindow::activate_from_external.
  {
    rp::dashboard::SingleInstanceGuard primary(tmp_root);
    check(primary.start_listening(), "SingleInstanceGuard listens cleanly");
    QString got_video;
    QObject::connect(&primary, &rp::dashboard::SingleInstanceGuard::activation_requested,
                     &window, [&](const QString& v, const QString& s) {
                       got_video = v;
                       window.activate_from_external(v, s);
                     });
    bool sent = false;
    std::thread sender([&]() {
      rp::dashboard::SingleInstanceGuard secondary(tmp_root);
      rp::dashboard::SingleInstancePayload p;
      p.video_path = "/tmp/second_launch_ep02.mkv";
      sent = secondary.try_send_to_existing(p, 1500);
    });
    for (int i = 0; i < 80 && got_video.isEmpty(); ++i) {
      app.processEvents();
      ::usleep(10000);
    }
    sender.join();
    check(sent, "Secondary SingleInstanceGuard sent payload and received OK ack");
    check(got_video == "/tmp/second_launch_ep02.mkv",
          "Primary SingleInstanceGuard received forwarded --video path");
    check(window.active_screen_id() == "extract",
          "activate_from_external with --video switches to extract");
    if (extract_scr) {
      check(extract_scr->player()->active_video_path() == "/tmp/second_launch_ep02.mkv",
            "activate_from_external opens forwarded video in Extract");
    }
  }

  // 7. #250: Verify Ctrl+K command palette + F1 shortcut help across screens,
  // including dynamic per-screen command registration without touching MainWindow.
  {
    window.navigate_to("extract");
    app.processEvents();
    const auto extract_entries = window.collect_palette_entries();
    int jump_count = 0;
    bool has_extract_load_folder = false;
    for (const auto& e : extract_entries) {
      if (e.kind == rp::dashboard::PaletteKind::ScreenJump) ++jump_count;
      if (e.id == "extract.load_output_folder") has_extract_load_folder = true;
    }
    check(jump_count >= 25, "Ctrl+K palette exposes jumps to all 25 screens");
    check(has_extract_load_folder,
          "Ctrl+K palette surfaces Extract's registered Load Output Folder action");

    // Fuzzy jump from Extract -> Blind via CommandPaletteDialog.
    auto* pal = window.open_command_palette();
    check(pal != nullptr && window.active_command_palette() == pal,
          "open_command_palette shows live dialog");
    pal->set_query("go to blind");
    app.processEvents();
    check(pal->result_count() >= 1 && pal->selected_entry_id() == "screen.blind",
          "Command palette fuzzy query 'go to blind' selects screen.blind");
    check(pal->execute_selected(), "Command palette executes selected jump");
    app.processEvents();
    check(window.active_screen_id() == "blind",
          "Command palette jump switches MainWindow to Blind screen");

    // Verify Blind's registered Reveal Pack action appears dynamically.
    auto* pal2 = window.open_command_palette();
    pal2->set_query("reveal pack");
    app.processEvents();
    check(pal2->result_count() >= 1 && pal2->selected_entry_id() == "blind.reveal",
          "Command palette on Blind surfaces registered Reveal Pack action");
    pal2->set_query("theme parchment");
    app.processEvents();
    check(pal2->execute_selected(), "Command palette executes Switch Theme: Parchment");
    app.processEvents();
    check(window.current_theme() == "parchment",
          "Command palette theme action switches active theme to parchment");
    window.apply_theme("velvet");

    // Verify a brand-new Screen subclass registers actions & shortcuts with zero MainWindow edits.
    struct PluginScreen final : public rp::dashboard::Screen {
      QWidget* w = new QWidget();
      int ran_count = 0;
      rp::dashboard::ScreenDescriptor descriptor() const override {
        return {"plugin-smoke", "Plugin Smoke", "Art Review", "Custom screen command check"};
      }
      QWidget* widget() override { return w; }
      std::vector<rp::dashboard::ScreenCommand> commands() override {
        return {{"plugin.custom_ping", "Run Custom Plugin Ping", "Plugin Smoke", "Ctrl+P",
                 "custom ping plugin", [this]() { ++ran_count; }}};
      }
      std::vector<rp::dashboard::ShortcutHint> shortcuts() const override {
        return {{"Ctrl+P", "Trigger custom plugin ping", "Plugin"}};
      }
    };
    auto plugin = std::make_unique<PluginScreen>();
    PluginScreen* plugin_ptr = plugin.get();
    window.register_screen(std::move(plugin));
    check(window.navigate_to("plugin-smoke"), "navigate to custom plugin screen");
    auto* pal3 = window.open_command_palette();
    pal3->set_query("custom plugin ping");
    app.processEvents();
    check(pal3->selected_entry_id() == "plugin.custom_ping",
          "Custom screen action discovered without editing MainWindow");
    check(pal3->execute_selected(), "Custom screen action executes cleanly");
    app.processEvents();
    check(plugin_ptr->ran_count == 1, "Custom screen action callback fired once");

    // Verify F1 shortcut help overlay on Review and Extract.
    window.navigate_to("review");
    app.processEvents();
    auto* help_rev = window.open_shortcut_help();
    check(help_rev != nullptr && window.active_shortcut_help() == help_rev,
          "open_shortcut_help shows F1 overlay on Review");
    const QStringList rev_keys = help_rev->rendered_keys();
    check(rev_keys.contains("k") && rev_keys.contains("m") && rev_keys.contains("r") &&
              rev_keys.contains("Ctrl+K") && rev_keys.contains("F1"),
          "F1 overlay on Review lists Review triage keys (k/m/r) + Global keys");
    help_rev->set_filter("zoom");
    app.processEvents();
    check(help_rev->visible_shortcut_count() >= 3 && help_rev->visible_group_count() == 1,
          "F1 overlay filter narrows cleanly to zoom shortcuts");
    help_rev->close();
    app.processEvents();

    window.navigate_to("extract");
    app.processEvents();
    auto* help_ext = window.open_shortcut_help();
    const QStringList ext_titles = help_ext->visible_group_titles();
    const QStringList ext_keys = help_ext->rendered_keys();
    check(ext_titles.contains("Extract — Player") && ext_titles.contains("Extract — Gallery") &&
              ext_titles.contains("Global"),
          "F1 overlay on Extract shows Player, Gallery, and Global shortcut groups");
    check(ext_keys.contains("Space") && ext_keys.contains("F2") && ext_keys.contains("C") &&
              ext_keys.contains("Ctrl+K"),
          "F1 overlay on Extract includes Space, F2, C, and Ctrl+K");
    help_ext->close();
    app.processEvents();
  }

  // 8. Verify window geometry & last screen persistence across restart.
  window.navigate_to("library");
  window.resize(1420, 820);
  window.show();
  app.processEvents();
  if (auto* tray = window.task_tray()) {
    check(tray->isVisible() && tray->x() > 0 &&
              tray->geometry().right() < tray->parentWidget()->width(),
          "task tray is visible top-right inside the content area");
  }
  app.processEvents();
  const int saved_w = window.width();
  const int saved_h = window.height();
  window.close();
  app.processEvents();

  rp::dashboard::SettingsStore reloaded_settings(rp::dashboard::SettingsStore::default_path(tmp_root));
  check(reloaded_settings.load(), "reloaded settings after MainWindow close");
  check(reloaded_settings.get_string("ui.last_screen") == "library",
        "last screen persisted on close");
  check(reloaded_settings.get_int("window.width", 0) == saved_w &&
            reloaded_settings.get_int("window.height", 0) == saved_h &&
            saved_w >= 1420 && saved_h >= 820 &&
            reloaded_settings.get_bool("window.has_pos", false),
        "window geometry persisted on close");

  {
    rp::dashboard::MainWindow window2(&api, &reloaded_settings, &launcher,
                                 tmp_root.string(), tmp_root.string());
    check(window2.active_screen_id() == "library",
          "second MainWindow restores ui.last_screen");
    check(window2.width() == saved_w && window2.height() == saved_h,
          "second MainWindow restores saved window geometry");
  }

  // 9. #258: Verify QSettings persistence of safe route args, splitter sizes,
  // per-screen filters & sorts (Media, Gallery, Tasks, Jobs, Library, Search),
  // and Ctrl+K palette Reset Layout across restarts.
  {
    const auto persist_root = tmp_root / "persist_258";
    std::filesystem::create_directories(persist_root, ec);
    rp::dashboard::SettingsStore psettings(rp::dashboard::SettingsStore::default_path(persist_root));
    rp::dashboard::ApiClient papi(persist_root);
    papi.set_base_url("http://127.0.0.1:18879");
    rp::dashboard::ServerLauncher plauncher(persist_root, "127.0.0.1", 18879);

    {
      rp::dashboard::MainWindow w1(&papi, &psettings, &plauncher,
                                   persist_root.string(), persist_root.string());
      w1.resize(1440, 860);
      w1.show();
      app.processEvents();
      w1.main_splitter()->setSizes({290, 1150});
      rp::dashboard::common::LayoutStore::save_splitter("window", "main", w1.main_splitter());

      // Configure filters & sorts on all 6 required screens.
      auto* media_scr = dynamic_cast<rp::dashboard::media::MediaScreen*>(w1.screen_by_id("media"));
      check(media_scr != nullptr && media_scr->media_widget() != nullptr, "#258 media resolved");
      if (media_scr && media_scr->media_widget()) {
        media_scr->media_widget()->set_filters_and_sort("image", true, "boss", "size_desc");
        media_scr->media_widget()->splitter()->setSizes({180, 320, 500});
        rp::dashboard::common::LayoutStore::save_splitter("media", "main",
                                                          media_scr->media_widget()->splitter());
      }

      auto* gal_scr = dynamic_cast<rp::dashboard::gallery::GalleryScreen*>(w1.screen_by_id("gallery"));
      check(gal_scr != nullptr && gal_scr->gallery_widget() != nullptr, "#258 gallery resolved");
      if (gal_scr && gal_scr->gallery_widget()) {
        gal_scr->gallery_widget()->set_filter_and_sort("card", "name_desc");
        gal_scr->gallery_widget()->splitter()->setSizes({210, 290, 500});
        rp::dashboard::common::LayoutStore::save_splitter("gallery", "main",
                                                          gal_scr->gallery_widget()->splitter());
      }

      auto* tasks_scr2 = dynamic_cast<rp::dashboard::tasks::TasksScreen*>(w1.screen_by_id("tasks"));
      check(tasks_scr2 != nullptr, "#258 tasks resolved");
      if (tasks_scr2) {
        if (auto* tw = qobject_cast<rp::dashboard::tasks::TasksWidget*>(tasks_scr2->widget())) {
          tw->set_filters_and_sort("pending", true, "review", "title_asc");
        }
      }

      auto* jobs_scr2 = dynamic_cast<rp::dashboard::jobs::JobQueueScreen*>(w1.screen_by_id("jobs"));
      check(jobs_scr2 != nullptr, "#258 jobs resolved");
      if (jobs_scr2) {
        if (auto* jw = qobject_cast<rp::dashboard::jobs::JobQueueWidget*>(jobs_scr2->widget())) {
          jw->set_filters_and_sort(rp::dashboard::jobs::JobFilter::Kept, "hero", "rating_desc");
          jw->splitter()->setSizes({280, 360, 460});
          rp::dashboard::common::LayoutStore::save_splitter("jobs", "main", jw->splitter());
        }
      }

      auto* lib_scr2 = dynamic_cast<rp::dashboard::library::LibraryScreen*>(w1.screen_by_id("library"));
      check(lib_scr2 != nullptr, "#258 library resolved");
      if (lib_scr2) {
        if (auto* lw = qobject_cast<rp::dashboard::library::LibraryWidget*>(lib_scr2->widget())) {
          lw->set_filters_and_sort("portrait", true, "name_desc");
        }
      }

      auto* search_scr2 = dynamic_cast<rp::dashboard::search::SearchScreen*>(w1.screen_by_id("search"));
      check(search_scr2 != nullptr, "#258 search resolved");
      if (search_scr2) {
        if (auto* sw = qobject_cast<rp::dashboard::search::SearchWidget*>(search_scr2->widget())) {
          sw->set_source_and_tags("gelbooru", {"1girl", "solo"}, {"monochrome"});
          sw->set_hits_sort(1, Qt::DescendingOrder);
        }
      }

      // Navigate to a route containing both safe args (root, dir) and unsafe arg (token).
      w1.navigate_to(rp::dashboard::NavigationRequest{
          "media", {{"root", "clips"}, {"dir", "hero"}, {"token", "TOPSECRET"}}});
      app.processEvents();
      w1.save_layout_state();
      w1.close();
      app.processEvents();
    }

    // Second launch against the same data_root: must restore route, safe params,
    // splitters, and all 6 screens' filter & sort choices.
    {
      rp::dashboard::MainWindow w2(&papi, &psettings, &plauncher,
                                   persist_root.string(), persist_root.string());
      check(w2.active_screen_id() == "media", "#258 restart restored last screen (media)");
      check(w2.active_route().params.count("root") == 1 &&
                w2.active_route().params.at("root") == "clips" &&
                w2.active_route().params.count("dir") == 1 &&
                w2.active_route().params.at("dir") == "hero" &&
                w2.active_route().params.count("token") == 0,
            "#258 restart restored safe route args and stripped token");

      auto* media_scr = dynamic_cast<rp::dashboard::media::MediaScreen*>(w2.screen_by_id("media"));
      if (media_scr && media_scr->media_widget()) {
        auto* mw = media_scr->media_widget();
        check(mw->current_kind_filter() == "image" && mw->current_unreviewed_only() &&
                  mw->current_search_filter() == "boss" && mw->current_sort_order() == "size_desc",
              "#258 restart restored Media filters & sort");
      }

      auto* gal_scr = dynamic_cast<rp::dashboard::gallery::GalleryScreen*>(w2.screen_by_id("gallery"));
      if (gal_scr && gal_scr->gallery_widget()) {
        auto* gw = gal_scr->gallery_widget();
        check(gw->current_search_filter() == "card" && gw->current_sort_order() == "name_desc",
              "#258 restart restored Gallery filter & sort");
      }

      auto* tasks_scr2 = dynamic_cast<rp::dashboard::tasks::TasksScreen*>(w2.screen_by_id("tasks"));
      if (tasks_scr2) {
        if (auto* tw = qobject_cast<rp::dashboard::tasks::TasksWidget*>(tasks_scr2->widget())) {
          check(tw->current_status_filter() == "pending" && tw->current_unread_only() &&
                    tw->current_search_filter() == "review" &&
                    tw->current_sort_order() == "title_asc",
                "#258 restart restored Tasks filters & sort");
        }
      }

      auto* jobs_scr2 = dynamic_cast<rp::dashboard::jobs::JobQueueScreen*>(w2.screen_by_id("jobs"));
      if (jobs_scr2) {
        if (auto* jw = qobject_cast<rp::dashboard::jobs::JobQueueWidget*>(jobs_scr2->widget())) {
          check(jw->current_status_filter() == rp::dashboard::jobs::JobFilter::Kept &&
                    jw->current_search_filter() == "hero" &&
                    jw->current_sort_order() == "rating_desc",
                "#258 restart restored Job Queue filters & sort");
        }
      }

      auto* lib_scr2 = dynamic_cast<rp::dashboard::library::LibraryScreen*>(w2.screen_by_id("library"));
      if (lib_scr2) {
        if (auto* lw = qobject_cast<rp::dashboard::library::LibraryWidget*>(lib_scr2->widget())) {
          check(lw->current_search_filter() == "portrait" && lw->current_issues_only() &&
                    lw->current_sort_order() == "name_desc",
                "#258 restart restored Library filters & sort");
        }
      }

      auto* search_scr2 = dynamic_cast<rp::dashboard::search::SearchScreen*>(w2.screen_by_id("search"));
      if (search_scr2) {
        if (auto* sw = qobject_cast<rp::dashboard::search::SearchWidget*>(search_scr2->widget())) {
          check(sw->source() == "gelbooru" && sw->query().include.size() == 2 &&
                    sw->query().exclude.size() == 1 && sw->current_sort_column() == 1 &&
                    sw->current_sort_order() == Qt::DescendingOrder,
                "#258 restart restored Search source, tags & sort");
        }
      }

      // Invoke Reset Layout via Ctrl+K command palette!
      auto* pal = w2.open_command_palette();
      pal->set_query("reset layout");
      app.processEvents();
      check(pal->result_count() >= 1 && pal->selected_entry_id() == "global.reset_layout",
            "#258 Ctrl+K palette finds global.reset_layout");
      check(pal->execute_selected(), "#258 Ctrl+K palette executes Reset Layout");
      app.processEvents();

      if (media_scr && media_scr->media_widget()) {
        check(media_scr->media_widget()->current_search_filter().isEmpty() &&
                  media_scr->media_widget()->current_sort_order() == "name_asc",
              "#258 Reset Layout cleared live Media filters & sort");
      }
      if (lib_scr2) {
        if (auto* lw = qobject_cast<rp::dashboard::library::LibraryWidget*>(lib_scr2->widget())) {
          check(lw->current_search_filter().isEmpty() && !lw->current_issues_only(),
                "#258 Reset Layout cleared live Library filters");
        }
      }
    }

    // Third launch after Reset Layout (without saving again): starts clean on overview!
    {
      rp::dashboard::SettingsStore psettings3(
          rp::dashboard::SettingsStore::default_path(persist_root));
      psettings3.load();
      rp::dashboard::MainWindow w3(&papi, &psettings3, &plauncher,
                                   persist_root.string(), persist_root.string());
      check(w3.active_screen_id() == "overview",
            "#258 launch after Reset Layout starts clean on overview");
      auto* lib_scr3 = dynamic_cast<rp::dashboard::library::LibraryScreen*>(w3.screen_by_id("library"));
      if (lib_scr3) {
        if (auto* lw = qobject_cast<rp::dashboard::library::LibraryWidget*>(lib_scr3->widget())) {
          check(lw->current_search_filter().isEmpty() && !lw->current_issues_only() &&
                    lw->current_sort_order() == "default",
                "#258 launch after Reset Layout restores clean defaults");
        }
      }

      // Lane 28: Persistent status bar, job completion/failure toast, font scaling, Ctrl+K.
      w3.ingest_status_payloads(
          R"({"slots":[{"index":0,"busy":true,"holder":"gemini"},{"index":1,"busy":false}]})",
          R"({"runs":[{"id":"run1","name":"lora_r2","status":"running"}]})",
          R"({"open_claims":[{"id":"c1","stale":false}]})");
      check(w3.status_gpu_pill_text() == "GPU: 1/2 busy", "Lane 28 status bar GPU pill");
      check(w3.status_jobs_pill_text() == "Jobs: 1 running", "Lane 28 status bar Jobs pill");
      check(w3.status_bus_pill_text() == "Bus: 1 open", "Lane 28 status bar Bus pill");
      check(!w3.notification_visible(), "Lane 28 initial seed does not show toast");

      w3.ingest_status_payloads(
          "",
          R"({"runs":[{"id":"run1","name":"lora_r2","status":"done"}]})",
          "");
      check(w3.notification_visible() && w3.notification_text().contains("lora_r2"),
            "Lane 28 job completion triggers toast notification");

      if (const char* cap_dir = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
          cap_dir != nullptr && cap_dir[0] != '\0') {
        std::filesystem::path out_dir(cap_dir);
        std::filesystem::create_directories(out_dir, ec);
        w3.resize(1360, 840);
        w3.show();
        app.processEvents();
        w3.grab().save(QString::fromStdString((out_dir / "overview_toast.png").string()));
        w3.dismiss_notification();
        for (const char* sid : {"overview", "jobs", "training", "tasks", "telemetry", "bus"}) {
          if (w3.navigate_to(sid)) {
            app.processEvents();
            w3.grab().save(QString::fromStdString((out_dir / (std::string(sid) + ".png")).string()));
          }
        }
        w3.apply_theme("parchment");
        w3.navigate_to("overview");
        app.processEvents();
        w3.grab().save(QString::fromStdString((out_dir / "overview_parchment.png").string()));
        w3.apply_theme("velvet");
      }
      // Lane 31: Extract available-media gallery lives in a drag-resizable vertical splitter,
      // starts taller by default, and persists resized sizes across session capture/restore.
      {
        const auto media_dir = tmp_root / "lane31_media";
        std::filesystem::create_directories(media_dir, ec);
        for (int i = 1; i <= 16; ++i) {
          std::ofstream f(media_dir / ("episode_" + std::to_string(i) + ".mp4"));
          f << "fake";
        }
        w3.resize(1360, 860);
        w3.show();
        w3.dismiss_notification();
        if (w3.navigate_to("extract")) {
          if (auto* es = dynamic_cast<rp::dashboard::ExtractScreen*>(w3.screen_by_id("extract"))) {
            es->open_folder(QString::fromStdString(media_dir.string()));
            app.processEvents();
            auto* ew = qobject_cast<rp::dashboard::ExtractScreenWidget*>(es->widget());
            check(ew != nullptr && ew->gallery_splitter() != nullptr,
                  "Lane 31 Extract screen exposes vertical gallery splitter");
            if (ew && ew->gallery_splitter()) {
              check(ew->gallery_splitter()->orientation() == Qt::Vertical,
                    "Lane 31 gallery splitter is vertical");
              const auto initial_sizes = ew->gallery_splitter()->sizes();
              check(initial_sizes.size() == 2 && initial_sizes[0] >= 200,
                    "Lane 31 available-media gallery starts taller (>= 200 px)");
              if (const char* cap_ext = std::getenv("RP_CAPTURE_EXTRACT_DIR");
                  cap_ext != nullptr && cap_ext[0] != '\0') {
                std::filesystem::path out_dir(cap_ext);
                std::filesystem::create_directories(out_dir, ec);
                w3.grab().save(QString::fromStdString((out_dir / "extract_folder.png").string()));
              }
              ew->gallery_splitter()->setSizes({380, 420});
              app.processEvents();
              const auto saved = ew->capture_session();
              check(saved.gallery_splitter_ratio > 0.40 && saved.gallery_splitter_ratio < 0.55,
                    "Lane 31 capture_session records resized gallery splitter ratio");
              if (const char* cap_ext = std::getenv("RP_CAPTURE_EXTRACT_DIR");
                  cap_ext != nullptr && cap_ext[0] != '\0') {
                std::filesystem::path out_dir(cap_ext);
                w3.grab().save(
                    QString::fromStdString((out_dir / "extract_folder_resized.png").string()));
              }
              ew->gallery_splitter()->setSizes({180, 620});
              ew->restore_session(saved);
              app.processEvents();
              const auto restored_sizes = ew->gallery_splitter()->sizes();
              check(restored_sizes.size() == 2 && restored_sizes[0] >= 280,
                    "Lane 31 restore_session restores resized gallery splitter height");
            }
          }
        }
      }

      w3.dismiss_notification();
      check(!w3.notification_visible(), "Lane 28 toast dismisses cleanly");
      w3.step_font_scale_by(2);
      check(w3.font_scale() > 1.15 && w3.font_scale() < 1.25, "Lane 28 font scale +2 -> 120%");
      auto* pal_f = w3.open_command_palette();
      pal_f->set_query("reset font");
      app.processEvents();
      check(pal_f->result_count() >= 1 && pal_f->selected_entry_id() == "global.font_reset",
            "Lane 28 Ctrl+K finds global.font_reset");
      check(pal_f->execute_selected(), "Lane 28 Ctrl+K executes global.font_reset");
      check(w3.font_scale() > 0.99 && w3.font_scale() < 1.01, "Lane 28 font scale resets to 100%");
    }
  }

  // 10. Shell UI/UX: left-nav sync, back/forward history, collapsible sidebar,
  // nav filter ergonomics, theme-driven TaskTrayWidget + Escape dismissal.
  {
    const auto ux_root = tmp_root / "ux_shell";
    std::filesystem::create_directories(ux_root, ec);
    rp::dashboard::SettingsStore ux_settings(
        rp::dashboard::SettingsStore::default_path(ux_root));
    rp::dashboard::ApiClient ux_api(ux_root);
    ux_api.set_base_url("http://127.0.0.1:18879");
    rp::dashboard::ServerLauncher ux_launcher(ux_root, "127.0.0.1", 18879);

    rp::dashboard::MainWindow w(&ux_api, &ux_settings, &ux_launcher,
                                ux_root.string(), ux_root.string());
    w.resize(1360, 840);
    w.show();
    app.processEvents();

    // 10a. Initial state + left-nav selection sync across navigate_to and filter rebuilds.
    check(w.active_screen_id() == "overview", "U1 fresh window starts on overview");
    check(w.selected_nav_screen_id() == "overview", "U1 nav_tree syncs to initial overview");
    check(!w.can_go_back() && !w.can_go_forward(), "U1 initial history has no back/forward");
    check(w.nav_back_button() != nullptr && !w.nav_back_button()->isEnabled() &&
              w.nav_forward_button() != nullptr && !w.nav_forward_button()->isEnabled(),
          "U1 Back/Forward header buttons start disabled");

    check(w.navigate_to("jobs"), "U1 navigate_to(jobs)");
    check(w.selected_nav_screen_id() == "jobs" && w.nav_tree()->currentItem() != nullptr,
          "U1 navigate_to(jobs) syncs nav_tree current item");
    // Duplicate consecutive navigate_to should not push a duplicate history entry.
    check(w.navigate_to("jobs"), "U1 duplicate navigate_to(jobs)");
    check(w.navigate_to("atlas"), "U1 navigate_to(atlas)");
    check(w.selected_nav_screen_id() == "atlas", "U1 navigate_to(atlas) syncs nav_tree current item");

    // Nav filter rebuild keeps active screen selected when matching.
    w.set_nav_filter("Atlas");
    check(w.selected_nav_screen_id() == "atlas", "U1 rebuild_nav_tree preserves active nav selection");
    w.set_nav_filter("");
    check(w.selected_nav_screen_id() == "atlas", "U1 clearing nav filter restores active nav selection");

    // 10b. Back / Forward navigation history and button enabled states.
    check(w.can_go_back() && !w.can_go_forward(), "U1 after overview->jobs->atlas: can go back only");
    check(w.nav_back_button()->isEnabled() && !w.nav_forward_button()->isEnabled(),
          "U1 Back button enabled, Forward disabled");
    check(w.navigate_back() && w.active_screen_id() == "jobs" &&
              w.selected_nav_screen_id() == "jobs",
          "U1 navigate_back returns from atlas to jobs (deduplicated) and syncs nav");
    check(w.can_go_back() && w.can_go_forward() &&
              w.nav_back_button()->isEnabled() && w.nav_forward_button()->isEnabled(),
          "U1 mid-history enables both Back and Forward");
    check(w.navigate_back() && w.active_screen_id() == "overview",
          "U1 second navigate_back returns to overview");
    check(!w.can_go_back() && w.can_go_forward() &&
              !w.nav_back_button()->isEnabled() && w.nav_forward_button()->isEnabled(),
          "U1 at start of history: Back disabled, Forward enabled");
    check(w.navigate_forward() && w.active_screen_id() == "jobs",
          "U1 navigate_forward moves overview -> jobs");
    check(w.navigate_forward() && w.active_screen_id() == "atlas" &&
              w.selected_nav_screen_id() == "atlas",
          "U1 second navigate_forward moves jobs -> atlas");
    check(!w.can_go_forward() && !w.nav_forward_button()->isEnabled(),
          "U1 at end of history: Forward disabled again");

    // Branching after going back truncates forward history.
    check(w.navigate_back() && w.active_screen_id() == "jobs", "U1 back to jobs before branching");
    check(w.navigate_to("review") && !w.can_go_forward(),
          "U1 navigating to new screen clears forward history");

    // 10c. Collapsible sidebar toggle + settings persistence.
    check(!w.is_sidebar_collapsed() && w.sidebar_widget() != nullptr &&
              !w.sidebar_widget()->isHidden(),
          "U1 sidebar starts visible");
    w.sidebar_toggle_button()->click();
    app.processEvents();
    check(w.is_sidebar_collapsed() && w.sidebar_widget()->isHidden(),
          "U1 sidebar toggle button hides sidebar");
    check(ux_settings.get_bool("ui.sidebar_collapsed", false),
          "U1 ui.sidebar_collapsed persisted as true");
    w.sidebar_toggle_button()->click();
    app.processEvents();
    check(!w.is_sidebar_collapsed() && !w.sidebar_widget()->isHidden(),
          "U1 second toggle click restores sidebar");
    check(!ux_settings.get_bool("ui.sidebar_collapsed", true),
          "U1 ui.sidebar_collapsed persisted as false");

    // 10d. Nav filter ergonomics: clear button, Escape clears filter, Return jumps to first match.
    check(w.nav_filter() != nullptr && w.nav_filter()->isClearButtonEnabled(),
          "U1 nav_filter has clear button enabled");
    w.set_nav_filter("Extract");
    {
      QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
      QApplication::sendEvent(w.nav_filter(), &esc);
      app.processEvents();
    }
    check(w.nav_filter()->text().isEmpty(), "U1 Escape in nav_filter clears non-empty text");
    w.set_nav_filter("Extract");
    {
      QKeyEvent ret(QEvent::KeyPress, Qt::Key_Return, Qt::NoModifier);
      QApplication::sendEvent(w.nav_filter(), &ret);
      app.processEvents();
    }
    check(w.active_screen_id() == "extract" && w.selected_nav_screen_id() == "extract",
          "U1 Return in nav_filter navigates to first visible matching screen");
    check(w.nav_filter()->text().isEmpty(), "U1 Return in nav_filter clears query after jump");

    // 10e. TaskTrayWidget theme fidelity (no hardcoded palette()), close/footer actions,
    // and reliable Escape dismissal even when a child widget receives the key event.
    auto* tray = w.task_tray();
    check(tray != nullptr && !tray->styleSheet().contains("palette("),
          "U1 TaskTrayWidget has no hardcoded palette() inline styles");
    check(tray->close_button() != nullptr && tray->footer_button() != nullptr,
          "U1 TaskTrayWidget exposes close and footer buttons");
    {
      rp::dashboard::tasks::TaskList list;
      const std::string json = R"({"tasks":[
        {"id":"ux1","title":"Verify tray styling","status":"in_progress","where":"Shell","created_by":"agent"}],
        "unread":1,"pending":0,"open":1})";
      check(rp::dashboard::tasks::parse_task_list_json(json, list), "U1 tray fixture parses");
      tray->set_task_list(list);
      tray->set_collapsed(false);
      app.processEvents();
      check(tray->panel_shown() && !tray->is_collapsed(), "U1 tray expanded with open task");

      // Send Escape to a child widget (the tray's footer button) -> tray still collapses!
      {
        QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
        QApplication::sendEvent(tray->footer_button(), &esc);
        app.processEvents();
      }
      check(tray->is_collapsed() && !tray->panel_shown(),
            "U1 Escape on child widget collapses floating task tray");

      // Close button collapses the tray.
      tray->set_collapsed(false);
      app.processEvents();
      tray->close_button()->click();
      app.processEvents();
      check(tray->is_collapsed() && !tray->panel_shown(), "U1 tray close button collapses tray");

      // Footer button opens Tasks screen and collapses tray.
      tray->set_collapsed(false);
      app.processEvents();
      tray->footer_button()->click();
      app.processEvents();
      check(w.active_screen_id() == "tasks" && tray->is_collapsed(),
            "U1 tray footer button opens Tasks screen and collapses tray");
    }

    // 10f. F1 shortcut help documents Alt+Left, Alt+Right, Ctrl+B, and Esc.
    {
      auto* help = w.open_shortcut_help();
      const QStringList keys = help->rendered_keys();
      check(keys.contains("Alt+Left") && keys.contains("Alt+Right") &&
                keys.contains("Ctrl+B") && keys.contains("Esc"),
            "U1 F1 shortcut help lists Alt+Left, Alt+Right, Ctrl+B, and Esc");
      help->close();
      app.processEvents();
    }

    // 10g. Theme stylesheet includes task tray rules across Velvet, Obsidian, and Parchment.
    for (const std::string_view tid : rp::dashboard::known_theme_ids()) {
      const std::string qss = rp::dashboard::stylesheet_for_theme(tid);
      const bool has_rules =
          qss.find("QFrame#taskTray") != std::string::npos &&
          qss.find("QPushButton#taskTrayHeader") != std::string::npos &&
          qss.find("QFrame#taskTrayRow") != std::string::npos &&
          qss.find("QLabel#taskTraySection") != std::string::npos &&
          qss.find("QLabel#taskTrayMeta") != std::string::npos &&
          qss.find("QPushButton#taskTrayClose") != std::string::npos &&
          qss.find("QPushButton#taskTrayFooter") != std::string::npos &&
          qss.find('@') == std::string::npos;
      check(has_rules, "U1 theme stylesheet defines all taskTray rules cleanly");
    }

    w.close();
    app.processEvents();
  }

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures > 0) return 1;
  std::cout << "dashboard_gui_smoke: PASS\n";
  return 0;
}
