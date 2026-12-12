#include <QApplication>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTextEdit>
#include <unistd.h>

#include <chrono>
#include <clocale>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>

#include "support/isolated_settings.hpp"
#include "app/main_window.hpp"
#include "net/api_client.hpp"
#include "core/ca_control.hpp"
#include "core/settings_store.hpp"
#include "screens/blind/blind_screen.hpp"
#include "screens/curate/curate_screen.hpp"
#include "screens/economy/economy_screen.hpp"
#include "screens/editor/editor_screen.hpp"
#include "screens/jobs/jobs_screen.hpp"
#include "screens/stitch/workspace_screen.hpp"
#include "screens/tasks/tasks_screen.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "SANDBOX E2E FAIL: " << msg << "\n";
    ++g_failures;
  } else {
    std::cout << "SANDBOX E2E OK: " << msg << "\n";
  }
}

void pump(QApplication& app, int ms) {
  for (int elapsed = 0; elapsed < ms; elapsed += 15) {
    app.processEvents();
    ::usleep(15000);
  }
}

bool wait_until(QApplication& app, const std::function<bool()>& pred, int timeout_ms = 8000) {
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
  while (std::chrono::steady_clock::now() < deadline) {
    app.processEvents();
    if (pred()) return true;
    ::usleep(15000);
  }
  app.processEvents();
  return pred();
}

QPushButton* find_button(QWidget* root, const QString& text) {
  if (!root) return nullptr;
  for (auto* btn : root->findChildren<QPushButton*>()) {
    if (btn->text().trimmed() == text) return btn;
  }
  return nullptr;
}

bool any_label_contains(QWidget* root, const QString& needle) {
  if (!root) return false;
  for (auto* lbl : root->findChildren<QLabel*>()) {
    if (lbl->text().contains(needle, Qt::CaseInsensitive)) return true;
  }
  return false;
}

void maybe_grab(QWidget* win, const std::string& shots_dir, const std::string& filename) {
  if (shots_dir.empty() || !win) return;
  const QString out = QString::fromStdString(shots_dir + "/" + filename);
  win->grab().save(out);
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  int port = 0;
  std::string data_root;
  std::string repo_root;
  std::string stitch_output;
  std::string ask_task_id;
  std::string shots_dir;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next = [&]() -> std::string { return (i + 1 < argc) ? std::string(argv[++i]) : ""; };
    if (arg == "--port") port = std::stoi(next());
    else if (arg == "--data-root") data_root = next();
    else if (arg == "--repo-root") repo_root = next();
    else if (arg == "--stitch-output") stitch_output = next();
    else if (arg == "--ask-task-id") ask_task_id = next();
    else if (arg == "--screenshots-dir") shots_dir = next();
  }

  if (port <= 0 || port == 8877) {
    std::cerr << "SANDBOX E2E REFUSED: --port must be a spare port (never 8877), got " << port << "\n";
    return 2;
  }
  if (data_root.empty() || repo_root.empty()) {
    std::cerr << "SANDBOX E2E REFUSED: --data-root and --repo-root are required\n";
    return 2;
  }

  // Extra safety guard: never allow the real ~/RoguePlay-Data root.
  const char* home = std::getenv("HOME");
  if (home && *home) {
    std::error_code ec;
    const auto real_root = std::filesystem::weakly_canonical(std::filesystem::path(home) / "RoguePlay-Data", ec);
    const auto given_root = std::filesystem::weakly_canonical(std::filesystem::path(data_root), ec);
    if (!ec && given_root == real_root) {
      std::cerr << "SANDBOX E2E REFUSED: --data-root points at real ~/RoguePlay-Data\n";
      return 2;
    }
  }

  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  std::cout << "QPA platform: " << app.platformName().toStdString() << "\n";

  const std::filesystem::path root_path(data_root);
  rp::dashboard::SettingsStore settings(root_path / "dashboard" / "sandbox_e2e_settings.json");
  // Accounts live under the CA data root ($ROGUE_PLAY_DATA/ca here), as the control server has it.
  rp::dashboard::ApiClient api(rp::dashboard::ca::resolve_data_root());
  api.set_base_url("http://127.0.0.1:" + std::to_string(port));

  rp::dashboard::MainWindow win(&api, &settings, nullptr, data_root, repo_root,
                                rp::dashboard::NavigationRequest{"overview", {}});
  win.apply_theme("velvet");
  win.resize(1360, 860);
  win.show();
  win.check_control_health();

  check(wait_until(app, [&]() { return win.is_control_online(); }, 10000),
        "MainWindow connected to isolated sandbox control server");

  // -------------------------------------------------------------------------
  // 1. Blind: pick all 4 pairs on sandbox-demo, submit, and reveal
  // -------------------------------------------------------------------------
  check(win.navigate_to("blind"), "Navigate to Blind");
  auto* blind_scr = dynamic_cast<rp::dashboard::blind::BlindScreen*>(win.active_screen());
  auto* blind_w = blind_scr ? qobject_cast<rp::dashboard::blind::BlindWidget*>(blind_scr->widget())
                            : nullptr;
  check(blind_w != nullptr, "BlindWidget materialized");
  if (blind_w) {
    auto* pairs_list = blind_w->findChild<QListWidget*>();
    check(wait_until(app, [&]() { return pairs_list && pairs_list->count() == 4; }),
          "Blind loaded 4 pairs from sandbox-demo");

    QLineEdit* reviewer_edit = nullptr;
    for (auto* le : blind_w->findChildren<QLineEdit*>()) {
      if (le->placeholderText().contains("reviewer", Qt::CaseInsensitive)) {
        reviewer_edit = le;
        break;
      }
    }
    check(reviewer_edit != nullptr, "Blind reviewer input found");
    if (reviewer_edit) reviewer_edit->setText("e2e-bot");

    blind_w->set_pick("01", {rp::dashboard::blind::Choice::Left, "e2e-left", {}});
    blind_w->set_pick("02", {rp::dashboard::blind::Choice::Right, "e2e-right", {}});
    blind_w->set_pick("03", {rp::dashboard::blind::Choice::Left, "e2e-sharp", {}});
    blind_w->set_pick("04", {rp::dashboard::blind::Choice::CannotTell, "e2e-tie", {}});
    blind_w->trigger_submit();

    check(wait_until(app, [&]() { return any_label_contains(blind_w, "Review submitted"); }),
          "Blind review submitted and locked");

    blind_w->trigger_reveal();
    auto* reveal_box = blind_w->findChild<QTextEdit*>();
    check(wait_until(app,
                     [&]() {
                       return reveal_box && reveal_box->toPlainText().contains("baseline") &&
                              reveal_box->toPlainText().contains("sandbox_v2");
                     }),
          "Blind reveal CSV rendered");
    pump(app, 120);
    maybe_grab(&win, shots_dir, "257_01_blind.png");
  }

  // -------------------------------------------------------------------------
  // 2. Editor: select seeded review job, crop 16,16,128,128, and Apply edit
  // -------------------------------------------------------------------------
  check(win.navigate_to("editor"), "Navigate to Editor");
  auto* editor_scr = dynamic_cast<rp::dashboard::editor::EditorScreen*>(win.active_screen());
  auto* editor_w =
      editor_scr ? qobject_cast<rp::dashboard::editor::EditorWidget*>(editor_scr->widget())
                 : nullptr;
  check(editor_w != nullptr, "EditorWidget materialized");
  if (editor_w) {
    auto combos = editor_w->findChildren<QComboBox*>();
    QComboBox* job_box = combos.isEmpty() ? nullptr : combos[0];
    check(wait_until(app, [&]() { return job_box && job_box->count() > 1; }),
          "Editor loaded seeded editable review jobs");
    if (job_box && job_box->count() > 1) {
      // Pick a pending review job (e.g. sandbox.hero.portrait) since already-kept
      // jobs are sealed against edits on the server.
      int chosen_idx = job_box->count() - 1;
      for (int i = 1; i < job_box->count(); ++i) {
        if (job_box->itemText(i).contains("sandbox.hero.portrait")) {
          chosen_idx = i;
          break;
        }
      }
      job_box->setCurrentIndex(chosen_idx);
      editor_w->set_crop_fields({16, 16, 128, 128});
      auto* apply_btn = find_button(editor_w, "Apply edit");
      check(apply_btn != nullptr, "Editor Apply edit button found");
      if (apply_btn) apply_btn->click();
      const bool applied =
          wait_until(app, [&]() { return any_label_contains(editor_w, "Edit applied."); });
      if (!applied) {
        for (auto* lbl : editor_w->findChildren<QLabel*>()) {
          if (!lbl->text().isEmpty()) {
            std::cerr << "Editor label: " << lbl->text().toStdString() << "\n";
          }
        }
      }
      check(applied, "Editor crop applied to review job");
      pump(app, 120);
      maybe_grab(&win, shots_dir, "257_02_editor.png");
    }
  }

  // -------------------------------------------------------------------------
  // 3. Curate: load sandbox-set, edit caption on first image, and Save Caption
  // -------------------------------------------------------------------------
  check(win.navigate_to("curate"), "Navigate to Curate");
  auto* curate_scr = dynamic_cast<rp::dashboard::curate::CurateScreen*>(win.active_screen());
  auto* curate_w = curate_scr ? curate_scr->curate_widget() : nullptr;
  check(curate_w != nullptr, "CurateWidget materialized");
  if (curate_w) {
    check(wait_until(app,
                     [&]() {
                       return !curate_w->sets().empty() && curate_w->current_set().has_value() &&
                              !curate_w->current_set()->images.empty();
                     }),
          "Curate loaded seeded sandbox-set with images");
    auto lists = curate_w->findChildren<QListWidget*>();
    if (lists.size() >= 2 && lists[1]->count() > 0) {
      lists[1]->setCurrentRow(0);
      pump(app, 100);
    }
    auto* cap_edit = curate_w->findChild<QTextEdit*>();
    auto* save_cap_btn = find_button(curate_w, "Save Caption");
    check(cap_edit != nullptr && save_cap_btn != nullptr, "Curate caption editor & button found");
    if (cap_edit && save_cap_btn) {
      cap_edit->setPlainText("e2e verified sunset study");
      save_cap_btn->click();
      check(wait_until(app,
                       [&]() {
                         if (!curate_w->current_set().has_value()) return false;
                         for (const auto& im : curate_w->current_set()->images) {
                           if (im.caption == "e2e verified sunset study") return true;
                         }
                         return any_label_contains(curate_w, "Caption saved");
                       }),
            "Curate caption saved");
      pump(app, 150);
      maybe_grab(&win, shots_dir, "257_03_curate.png");
    }
  }

  // -------------------------------------------------------------------------
  // 4. Economy: add a new sale entry and verify ledger grows 2 -> 3
  // -------------------------------------------------------------------------
  check(win.navigate_to("economy"), "Navigate to Economy");
  auto* econ_scr = dynamic_cast<rp::dashboard::economy::EconomyScreen*>(win.active_screen());
  auto* econ_w =
      econ_scr ? qobject_cast<rp::dashboard::economy::EconomyWidget*>(econ_scr->widget())
               : nullptr;
  check(econ_w != nullptr, "EconomyWidget materialized");
  if (econ_w) {
    check(wait_until(app, [&]() { return econ_w->ledger().entries.size() >= 2; }),
          "Economy loaded seeded ledger entries");
    auto combos = econ_w->findChildren<QComboBox*>();
    auto edits = econ_w->findChildren<QLineEdit*>();
    auto* rec_btn = find_button(econ_w, "Record");
    check(combos.size() >= 2 && edits.size() >= 4 && rec_btn != nullptr,
          "Economy entry form controls found");
    if (combos.size() >= 2 && edits.size() >= 4 && rec_btn) {
      combos[0]->setCurrentText("base");
      combos[1]->setCurrentText("sale");
      edits[1]->setText("2");
      edits[2]->setText("19.50");
      edits[3]->setText("e2e sandbox sale");
      rec_btn->click();
      check(wait_until(app, [&]() { return econ_w->ledger().entries.size() >= 3; }),
            "Economy recorded new ledger entry (2 -> 3)");
      pump(app, 120);
      maybe_grab(&win, shots_dir, "257_04_economy.png");
    }
  }

  // -------------------------------------------------------------------------
  // 5. Tasks: open seeded ```ask note, answer q_ok = yes, and submit
  // -------------------------------------------------------------------------
  const std::string tasks_uri =
      ask_task_id.empty() ? "tasks" : ("#/tasks?open=" + ask_task_id);
  check(win.navigate_to(tasks_uri), "Navigate to Tasks");
  auto* tasks_scr = dynamic_cast<rp::dashboard::tasks::TasksScreen*>(win.active_screen());
  auto* tasks_w =
      tasks_scr ? qobject_cast<rp::dashboard::tasks::TasksWidget*>(tasks_scr->widget())
                : nullptr;
  check(tasks_w != nullptr, "TasksWidget materialized");
  if (tasks_w) {
    check(wait_until(app, [&]() { return tasks_w->task_list().tasks.size() >= 2; }),
          "Tasks loaded 2 seeded tasks");
    std::string target_id = ask_task_id;
    if (target_id.empty()) {
      for (const auto& t : tasks_w->task_list().tasks) {
        if (t.doc.has_value() && !t.doc->questions.empty()) {
          target_id = t.id;
          break;
        }
      }
    }
    if (!target_id.empty()) {
      tasks_w->set_open_task_id(target_id);
      rp::dashboard::tasks::NoteReaderWidget* reader = nullptr;
      check(wait_until(app,
                       [&]() {
                         reader = tasks_w->open_note_reader(target_id);
                         return reader != nullptr;
                       }),
            "Tasks opened inline ask NoteReaderWidget");
      if (reader) {
        reader->set_answer_value("q_ok", rp::dashboard::tasks::AnswerValue::make_yesno("yes"));
        reader->submit_now();
        check(wait_until(app,
                         [&]() {
                           for (const auto& t : tasks_w->task_list().tasks) {
                             if (t.id == target_id &&
                                 t.status == rp::dashboard::tasks::TaskStatus::Done) {
                               return true;
                             }
                           }
                           return false;
                         }),
              "Tasks ask note submitted and transitioned to Done");
        pump(app, 120);
        maybe_grab(&win, shots_dir, "257_05_tasks.png");
      }
    } else {
      check(false, "Could not locate seeded ask-note task id");
    }
  }

  // -------------------------------------------------------------------------
  // 6. Job Queue: inspect seeded jobs and queue a new art job
  // -------------------------------------------------------------------------
  check(win.navigate_to("jobs"), "Navigate to Job Queue");
  auto* jobs_scr = dynamic_cast<rp::dashboard::jobs::JobQueueScreen*>(win.active_screen());
  auto* jobs_w =
      jobs_scr ? qobject_cast<rp::dashboard::jobs::JobQueueWidget*>(jobs_scr->widget())
               : nullptr;
  check(jobs_w != nullptr, "JobQueueWidget materialized");
  if (jobs_w) {
    check(wait_until(app, [&]() { return jobs_w->jobs().size() >= 3; }),
          "Job Queue loaded 3 seeded jobs");
    if (!jobs_w->jobs().empty()) {
      jobs_w->select_job(jobs_w->jobs().front().id);
      check(!jobs_w->selected_job_id().empty(), "Job Queue selected seeded job");
    }
    QLineEdit* asset_edit = nullptr;
    for (auto* le : jobs_w->findChildren<QLineEdit*>()) {
      if (le->placeholderText().contains("card.advance.art", Qt::CaseInsensitive)) {
        asset_edit = le;
        break;
      }
    }
    QPlainTextEdit* prompt_edit = nullptr;
    for (auto* te : jobs_w->findChildren<QPlainTextEdit*>()) {
      if (te->placeholderText().contains("masterpiece", Qt::CaseInsensitive)) {
        prompt_edit = te;
        break;
      }
    }
    auto* queue_btn = find_button(jobs_w, "Queue job");
    check(asset_edit != nullptr && prompt_edit != nullptr && queue_btn != nullptr,
          "Job Queue form controls found");
    if (asset_edit && prompt_edit && queue_btn) {
      asset_edit->setText("e2e.queue.01");
      prompt_edit->setPlainText("sandbox e2e prompt");
      queue_btn->click();
      check(wait_until(app, [&]() { return jobs_w->jobs().size() >= 4; }),
            "Job Queue created new job (3 -> 4)");
      pump(app, 120);
      maybe_grab(&win, shots_dir, "257_06_jobs.png");
    }
  }

  // -------------------------------------------------------------------------
  // 7. Stitch Workspace: load seeded ASP run and verify graph & sidecars
  // -------------------------------------------------------------------------
  const std::string ws_uri =
      stitch_output.empty() ? "stitch-workspace" : ("#/stitch-workspace?path=" + stitch_output);
  check(win.navigate_to(ws_uri), "Navigate to Stitch Workspace");
  auto* ws_scr =
      dynamic_cast<rp::dashboard::stitch::StitchWorkspaceScreen*>(win.active_screen());
  auto* ws_w =
      ws_scr ? qobject_cast<rp::dashboard::stitch::StitchWorkspaceWidget*>(ws_scr->widget())
             : nullptr;
  check(ws_w != nullptr, "StitchWorkspaceWidget materialized");
  if (ws_w) {
    check(wait_until(app,
                     [&]() {
                       return !ws_w->data().frames.empty() && !ws_w->data().edges.empty() &&
                              !ws_w->data().poses_path.empty() &&
                              !ws_w->data().match_graph_path.empty() &&
                              !ws_w->data().adjustments_path.empty();
                     }),
          "Stitch Workspace loaded seeded ASP run (frames, edges, poses, match_graph, adjustments)");
    check(ws_w->data().summary.valid_edges >= 1, "Stitch Workspace reports valid match-graph edges");
    pump(app, 120);
    maybe_grab(&win, shots_dir, "257_07_stitch_workspace.png");
  }

  win.close();
  pump(app, 100);

  std::cout << "SUMMARY 257: failures=" << g_failures << "\n";
  return g_failures == 0 ? 0 : 1;
}
