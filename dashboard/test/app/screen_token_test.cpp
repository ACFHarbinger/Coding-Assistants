// One dashboard screen against a throwaway control server. run_screen_token_test.py starts
// the server, runs this once without and once with an accounts store, and judges what the
// server received. This side opens the screen through MainWindow, the way the app does,
// then drives the actions that send the screen's other requests.
#include <QApplication>
#include <QElapsedTimer>
#include <QKeyEvent>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QThread>

#include <clocale>
#include <functional>
#include <iostream>
#include <map>
#include <string>

#include "app/main_window.hpp"
#include "net/api_client.hpp"
#include "core/ca_control.hpp"
#include "core/settings_store.hpp"
#include "core/url_policy.hpp"
#include "screens/curate/curate_screen.hpp"
#ifdef SCREEN_TOKEN_HAS_PLAYER
#include "screens/extract/player/mpv_engine.hpp"
#include "screens/extract/player/mpv_widget.hpp"
#endif
#include "screens/review/review_screen.hpp"
#include "screens/tasks/tasks_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

void pump(int ms) {
  QElapsedTimer clock;
  clock.start();
  while (clock.elapsed() < ms) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
    QThread::msleep(5);
  }
}

bool wait_until(const std::function<bool()>& done, int timeout_ms = 8000) {
  QElapsedTimer clock;
  clock.start();
  while (!done()) {
    if (clock.elapsed() > timeout_ms) return false;
    pump(20);
  }
  return true;
}

bool click(QWidget* root, const QString& text) {
  for (auto* button : root->findChildren<QPushButton*>()) {
    if (button->text() == text) {
      button->click();
      pump(700);
      return true;
    }
  }
  std::cerr << "FAIL: no button '" << text.toStdString() << "'\n";
  return false;
}

QListWidget* list_with_rows(QWidget* root) {
  for (auto* list : root->findChildren<QListWidget*>()) {
    if (list->count() > 0) return list;
  }
  return nullptr;
}

#ifdef SCREEN_TOKEN_HAS_PLAYER
// libmpv fetches clips itself. First: the screen hands its player the client's token.
// Second: a player given that token really sends it (any file the server serves will do).
bool drive_clips(rp::dashboard::review::ReviewWidget* review, const rp::dashboard::ApiClient& api) {
  const std::string token = api.auth().authorization_header;
  const auto items = review->filtered_items();
  int clip = -1;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (items[i].kind != rp::dashboard::review::Kind::Image) clip = static_cast<int>(i);
  }
  if (clip < 0) {
    std::cerr << "FAIL: no clip listed\n";
    return false;
  }
  review->open_filtered_index(clip);
  pump(900);
  auto* player = review->findChild<rp::dashboard::extract::MpvWidget*>();
  if (!player || player->engine().http_authorization() != token) {
    std::cerr << "FAIL: the clip player did not get the token\n";
    return false;
  }

  rp::dashboard::extract::MpvEngine engine;
  rp::dashboard::extract::MpvEngineOptions options;
  options.vo = "null";
  options.ao = "null";
  std::string error;
  if (!engine.init(options, &error)) {
    std::cerr << "FAIL: libmpv: " << error << "\n";
    return false;
  }
  engine.set_http_authorization(token);
  engine.open_file(api.base_url().origin + "/media/file?root=concepts&path=still_a.png&player=1");
  if (!wait_until([&] {
        engine.poll_events(0.05);
        return engine.snapshot().file_loaded_count > 0;
      })) {
    std::cerr << "FAIL: libmpv did not load the file: " << engine.snapshot().last_error << "\n";
    return false;
  }
  return true;
}
#endif

bool drive_review(QWidget* widget, const rp::dashboard::ApiClient& api) {
  auto* review = qobject_cast<rp::dashboard::review::ReviewWidget*>(widget);
  if (!review) return false;
  if (!wait_until([&] { return review->filtered_items().size() >= 3; })) {
    std::cerr << "FAIL: review listed " << review->filtered_items().size() << " items\n";
    return false;
  }
  pump(800);  // thumbnails come from a worker thread
  const auto items = review->filtered_items();
  int still = 0;
  while (items[static_cast<std::size_t>(still)].kind != rp::dashboard::review::Kind::Image) ++still;
  review->open_filtered_index(still);
  pump(900);
  review->setFocus();
  QKeyEvent keep(QEvent::KeyPress, Qt::Key_K, Qt::NoModifier, QStringLiteral("k"));
  QApplication::sendEvent(review, &keep);
  pump(900);
#ifdef SCREEN_TOKEN_HAS_PLAYER
  return drive_clips(review, api);
#else
  (void)api;
  return true;
#endif
}

bool drive_drafts(QWidget* widget) {
  QListWidget* list = nullptr;
  if (!wait_until([&] { return (list = list_with_rows(widget)) != nullptr; })) {
    std::cerr << "FAIL: no drafts listed\n";
    return false;
  }
  list->itemClicked(list->item(0));
  pump(100);
  return click(widget, QStringLiteral("Save draft")) && click(widget, QStringLiteral("Assist")) &&
         click(widget, QStringLiteral("Accept into a job"));
}

bool drive_tasks(QWidget* widget, const std::string& task_id) {
  auto* tasks = qobject_cast<rp::dashboard::tasks::TasksWidget*>(widget);
  if (!tasks) return false;
  if (!wait_until([&] { return !tasks->task_list().tasks.empty(); })) {
    std::cerr << "FAIL: no tasks listed\n";
    return false;
  }
  tasks->set_open_task_id(task_id);
  pump(200);
  auto* reader = tasks->open_note_reader(task_id);
  if (!reader) {
    std::cerr << "FAIL: no note reader for the seeded task\n";
    return false;
  }
  reader->set_answer_value("q_ok", rp::dashboard::tasks::AnswerValue::make_yesno("yes"));
  reader->submit_now();
  pump(900);
  tasks->mark_all_read_now();
  pump(900);
  return true;
}

bool drive_jobs(QWidget* widget) {
  QListWidget* list = nullptr;
  if (!wait_until([&] { return (list = list_with_rows(widget)) != nullptr; })) {
    std::cerr << "FAIL: no jobs listed\n";
    return false;
  }
  list->setCurrentRow(0);
  pump(500);
  for (auto* edit : widget->findChildren<QPlainTextEdit*>()) {
    if (!edit->isReadOnly()) edit->setPlainText(QStringLiteral("plain gradient placeholder"));
  }
  return click(widget, QStringLiteral("Queue job"));
}

bool drive_curate(QWidget* widget, const QString& png) {
  auto* curate = qobject_cast<rp::dashboard::curate::CurateWidget*>(widget);
  if (!curate) return false;
  if (!wait_until([&] { return !curate->sets().empty(); })) {
    std::cerr << "FAIL: no art sets listed\n";
    return false;
  }
  if (!curate->current_set()) {
    for (auto* list : curate->findChildren<QListWidget*>()) {
      if (list->count() > 0) {
        list->setCurrentRow(0);
        break;
      }
    }
  }
  if (!wait_until([&] { return curate->current_set().has_value(); })) {
    std::cerr << "FAIL: no art set opened\n";
    return false;
  }
  curate->upload_png_file(png);
  pump(1200);
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  std::map<std::string, std::string> args;
  for (int i = 1; i + 1 < argc; i += 2) args[argv[i]] = argv[i + 1];
  const std::string screen = args["--screen"];
  const std::string port = args["--port"];
  const std::string data_root = args["--data-root"];
  if (screen.empty() || data_root.empty() || port.empty() || port == "8877") {
    std::cerr << "usage: screen_token_test --screen ID --port SPARE --data-root TEMP "
                 "--repo-root TEMP [--nav URI] [--task ID] [--png FILE]\n";
    return 2;
  }

  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  rp::dashboard::SettingsStore settings(std::filesystem::path(data_root) / "token_test.json");
  // The control server keeps its accounts under the CA data root (CA_HOME, else
  // $ROGUE_PLAY_DATA/ca); the runner sets the environment so both sides agree.
  rp::dashboard::ApiClient api{rp::dashboard::ca::resolve_data_root()};
  if (!api.set_base_url("http://127.0.0.1:" + port)) return 2;

  const std::string uri = args.count("--nav") ? args["--nav"] : screen;
  rp::dashboard::MainWindow window(&api, &settings, nullptr, data_root, args["--repo-root"],
                                   rp::dashboard::parse_navigation_uri(uri));
  window.resize(1360, 860);
  window.show();
  pump(1500);

  rp::dashboard::Screen* active = window.active_screen();
  if (!active || active->descriptor().id != screen) {
    std::cerr << "FAIL: screen '" << screen << "' did not open\n";
    return 1;
  }
  QWidget* widget = active->widget();

  bool ok = true;
  if (screen == "review") ok = drive_review(widget, api);
  if (screen == "drafts") ok = drive_drafts(widget);
  if (screen == "tasks") ok = drive_tasks(widget, args["--task"]);
  if (screen == "jobs") ok = drive_jobs(widget);
  if (screen == "curate") ok = drive_curate(widget, QString::fromStdString(args["--png"]));
  if (screen == "search") ok = click(widget, QStringLiteral("Search catalog"));
  if (screen == "training") ok = click(widget, QStringLiteral("Browse"));

  pump(800);
  return ok ? 0 : 1;
}
