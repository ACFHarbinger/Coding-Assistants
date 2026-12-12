// Offscreen driver for the Playtests screen against a REAL loopback control server.
// Started by test/screens/playtests/run_playtests_live.py (never by hand against real data): it passes the
// base URL, a token via ROGUE_PLAY_DASHBOARD_TOKEN, and the session id to open. Walks the
// Notes, Scores, Telemetry and Compare tabs, checks what each shows, and saves screenshots.

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QPlainTextEdit>
#include <QSlider>
#include <QTabWidget>
#include <QTableWidget>
#include <filesystem>
#include <functional>
#include <iostream>

#include "screens/playtests/compare_view.hpp"
#include "screens/playtests/playtests_screen.hpp"
#include "screens/playtests/register.hpp"
#include "screens/playtests/telemetry_panel.hpp"
#include "net/api_client.hpp"
#include "core/auth.hpp"
#include "core/ca_control.hpp"
#include "support/isolated_settings.hpp"

namespace {
int failures = 0;
void check(bool cond, const char* msg) {
  std::cout << (cond ? "LIVE OK: " : "LIVE FAIL: ") << msg << "\n" << std::flush;
  if (!cond) ++failures;
}
bool wait_for(const std::function<bool()>& cond, int ms = 8000) {
  QElapsedTimer t;
  t.start();
  while (!cond() && t.elapsed() < ms) QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
  return cond();
}
}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  using namespace rp::dashboard::playtests;
  if (argc < 4) {
    std::cerr << "usage: playtests_live_driver <base-url> <session-id> <shot-dir> [expected-notes]\n";
    return 2;
  }
  const std::string url = argv[1], sid = argv[2];
  const QString shots = argv[3];
  const QString notes_expected = argc > 4 ? QString(argv[4]) : QString();
  QDir().mkpath(shots);

  auto screen = create_playtests_screen();
  auto* pt = dynamic_cast<PlaytestsScreen*>(screen.get())->playtests_widget();
  // The runner points ROGUE_PLAY_DATA at its temp dir; never fall back to the real ~/RoguePlay-Data.
  if (qEnvironmentVariableIsEmpty("ROGUE_PLAY_DATA")) {
    std::cerr << "ROGUE_PLAY_DATA must point at a temp data dir\n";
    return 2;
  }
  // Accounts live under the CA data root ($ROGUE_PLAY_DATA/ca here), as the control server has it.
  rp::dashboard::ApiClient api{rp::dashboard::ca::resolve_data_root()};
  std::string err;
  check(api.set_base_url(url, &err), "base url accepted");
  check(!api.refresh_auth().authorization_header.empty(), "token resolved");
  pt->set_api(&api);
  pt->resize(1200, 800);
  pt->show();

  pt->reload_list();
  check(wait_for([&] { return pt->row_count() >= 1; }), "session list loads from live server");
  pt->open_session(sid);
  check(wait_for([&] { return pt->current_id() == sid; }), "session opens");
  QApplication::processEvents();

  QTabWidget* detail = nullptr;
  QTabWidget* main_tabs = nullptr;
  for (auto* t : pt->findChildren<QTabWidget*>()) {
    for (int i = 0; i < t->count(); ++i) {
      if (t->tabText(i) == "Notes") detail = t;
      if (t->tabText(i) == "Compare") main_tabs = t;
    }
  }
  check(detail && main_tabs, "tab widgets found");
  if (!detail || !main_tabs) return 1;
  auto select = [&](QTabWidget* t, const QString& name) {
    for (int i = 0; i < t->count(); ++i)
      if (t->tabText(i) == name) {
        t->setCurrentIndex(i);
        QApplication::processEvents();
        return true;
      }
    return false;
  };
  auto shot = [&](const QString& n) { return pt->grab().save(QDir(shots).filePath(n + ".png")); };

  check(select(detail, "Notes"), "Notes tab");
  auto* notes = detail->widget(detail->currentIndex())->findChild<QPlainTextEdit*>();
  check(notes && (notes_expected.isEmpty() || notes->toPlainText() == notes_expected), "notes text from server");
  shot("notes");

  check(select(detail, "Scores"), "Scores tab");
  auto* scores = detail->widget(detail->currentIndex());
  const auto sliders = scores->findChildren<QSlider*>();
  check(!sliders.isEmpty(), "score sliders present");
  int fun = -1;
  if (!sliders.isEmpty()) fun = sliders.first()->value();
  check(fun == 8, "first score (fun) is 8 from server");
  shot("scores");

  check(select(detail, "Telemetry"), "Telemetry tab");
  auto* tele = pt->telemetry_panel();
  check(wait_for([&] { return tele->summary_row_count() > 0; }), "telemetry summary rows load");
  shot("telemetry");

  check(select(main_tabs, "Compare"), "Compare tab");
  check(wait_for([&] { return !pt->compare_view()->chart()->points().empty(); }), "compare chart has points");
  shot("compare");

  std::cout << "LIVE failures: " << failures << "\n";
  return failures ? 1 : 0;
}
