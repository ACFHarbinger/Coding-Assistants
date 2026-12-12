// Offscreen smoke test for the ca-terminals screen (lane S4). A fake CA control answers the
// routes; its embedded relaunch names /bin/sh, so the panes run a real shell in a real PTY
// and never a harness CLI. Covers: the screen renders in every theme, Connect -> relaunch ->
// PTY -> libvterm -> pixels, typing into the pane, presence registered through
// /ca/harness/sessions/embedded and taken back on exit, close, import and screen delete, the
// wheel sent to the program on the alternate screen and with mouse reporting on, Restart of an exited pane (re-attach and re-size), the view sizing a PTY that started at
// another size, layout save/list/load/delete/export/import through the panel,
// maximize/close, the llama.cpp form's "not available" message, and deleting the visible
// screen while the workspace field has focus.

#include <QApplication>
#include <QElapsedTimer>
#include <QImage>
#include <QKeyEvent>
#include <QLineEdit>
#include <QTest>
#include <QTreeWidget>
#include <QWheelEvent>

#include <unistd.h>

#include <algorithm>
#include <filesystem>
#include <functional>
#include <map>
#include <iostream>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "core/screen.h"
#include "core/theme.hpp"
#include "screens/ca_terminals/ca_terminals_screen.hpp"
#include "screens/ca_terminals/register.hpp"
#include "screens/ca_terminals/web_harness.hpp"
#include "support/isolated_settings.hpp"
#include "screens/ca_terminals/scratch_dir.hpp"

namespace {

using namespace rp::dashboard::ca_terminals;
namespace json_util = rp::dashboard::json_util;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(const std::function<bool()>& done, int ms = 10000) {
  QElapsedTimer t;
  t.start();
  while (!done()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 20);
    QTest::qWait(10);
  }
  return true;
}

json_util::JsonValue parsed(const std::string& body) {
  json_util::JsonValue v;
  json_util::json_parse(body, v);
  return v;
}

// A CA control that keeps saved layouts in memory.
class FakeControl : public CaTransport {
 public:
  struct Call {
    std::string verb, path, body;
  };
  void send(const std::string& verb, const std::string& path, const std::string& body,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    calls.push_back({verb, path, body});
    done(answer(verb, path, body));
  }
  CaReply answer(const std::string& verb, const std::string& path, const std::string& body) {
    if (path == "/ca/harness/sessions/embedded" && verb == "POST") {
      const std::string id = "e" + std::to_string(++registrations);
      live[id] = parsed(body).find("pid")->as_int();
      return {200, R"({"id":")" + id + R"("})", ""};
    }
    if (path.rfind("/ca/harness/sessions/embedded?id=", 0) == 0 && verb == "DELETE") {
      const std::string id = path.substr(path.find('=') + 1);
      if (!live.erase(id)) return {404, R"({"error":"no such embedded session"})", ""};
      return {200, "{}", ""};
    }
    if (path == "/ca/harness/relaunch/embedded") {
      auto b = parsed(body);
      const std::string harness = b.find("harness")->as_string();
      const std::string sid = "harness-terminal:" + harness + ":" + b.find("workspace")->as_string() + ":" +
                              b.find("instance_key")->as_string();
      return {200,
              R"({"sessionId":")" + sid + R"(","detail":"Started a fresh )" + harness +
                  R"( instance session in-app","program":"/bin/sh","args":["-c","printf 'pane-ready\n'; exec /bin/sh -i"],"cwd":")" +
                  b.find("workspace")->as_string() + R"(","rows":24,"cols":80})",
              ""};
    }
    if (path == "/ca/terminal-layouts" && verb == "POST") {
      auto b = parsed(body);
      saved_name = b.find("name")->as_string();
      saved_layout = json_util::json_stringify(*b.find("layout"));
      return {200, R"({"version":1,"name":")" + saved_name + R"(","savedAt":"2026-12-11T00:00:00Z","canvas":null,"layout":)" + saved_layout + "}", ""};
    }
    if (path == "/ca/terminal-layouts" && verb == "GET") {
      if (saved_name.empty()) return {200, "[]", ""};
      return {200, R"([{"name":")" + saved_name + R"(","savedAt":"2026-12-11T00:00:00Z","paneCount":2}])", ""};
    }
    if (path.rfind("/ca/terminal-layouts/layout?name=", 0) == 0) {
      if (verb == "DELETE") {
        saved_name.clear();
        return {200, "null", ""};
      }
      return {200, R"({"version":1,"name":")" + saved_name + R"(","savedAt":"x","canvas":null,"layout":)" + saved_layout + "}", ""};
    }
    if (path == "/ca/terminal-layouts/export") return {200, "{}", ""};
    if (path == "/ca/terminal-layouts/import") {
      return {200, R"({"version":1,"name":"imported","savedAt":"x","canvas":null,"layout":{"type":"leaf","id":"imp-1","harness":"gemini","cwd":"/p/one"}})", ""};
    }
    if (path == kWebStartPath) {
      return {200,
              R"({"harness":"deepseek","workspace":"/w","url":"http://127.0.0.1:3080/","port":3080,)"
              R"("pid":1,"detail":"DeepSeek web app"})",
              ""};
    }
    if (path == kWebStopPath) return {200, "{}", ""};
    if (path.rfind(kWebStatusPath, 0) == 0) {
      return {200, R"({"harness":"deepseek","url":"http://127.0.0.1:3080/","port":3080,"pid":1})", ""};
    }
    return {404, R"({"error":"not found"})", ""};
  }
  std::vector<Call> calls;
  std::string saved_name, saved_layout;
  int registrations = 0;
  std::map<std::string, int64_t> live;  // embedded registrations not taken back: id -> pid
};

void apply_theme(QWidget* w, const char* theme) {
  w->setProperty("theme_id", QString::fromLatin1(theme));
  w->setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
}

bool has_ink(const QImage& img, QColor bg) {
  int differing = 0;
  for (int y = 0; y < img.height(); y += 2) {
    for (int x = 0; x < img.width(); x += 2) {
      if (img.pixelColor(x, y) != bg) ++differing;
    }
  }
  return differing > 20;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::ScratchDir scratch("ca_terminals_gui_");  // first: removed last, on every path
  if (!TerminalScreen::emulates()) {
    std::cout << "ca_terminals_gui_smoke_test: SKIP, built without libvterm (the core tests cover the rest)\n";
    return 77;
  }
  rp::dashboard::test::IsolatedSettings isolated_settings;
  if (!scratch.ok()) {
    std::cerr << "ca_terminals_gui_smoke_test: cannot make a temp dir\n";
    return 1;
  }
  const std::filesystem::path& tmp = scratch.path();
  ::setenv("HOME", tmp.c_str(), 1);
  ::setenv("CA_HOME", (tmp / "ca").c_str(), 1);
  ::setenv("SHELL", "/bin/sh", 1);
  ::setenv("PS1", "$ ", 1);
  ::setenv("XDG_CONFIG_HOME", (tmp / "config").c_str(), 1);
  ::setenv("XDG_CACHE_HOME", (tmp / "cache").c_str(), 1);
  ::setenv("XDG_DATA_HOME", (tmp / "data").c_str(), 1);
  QApplication app(argc, argv);

  {
    // The registration entry point builds the screen the shell lists.
    auto screen = create_ca_terminals_screen(nullptr);
    check(screen->descriptor().id == "ca-terminals" && screen->descriptor().group == "Agents" &&
              screen->descriptor().label == "Terminals",
          "descriptor");
    screen->attach(rp::dashboard::ScreenContext{});  // no API client: nothing is sent
    screen->on_activated({"ca-terminals", {}});
    check(screen->commands().size() == 5, "five palette commands");
    delete screen->widget();
  }

  {
    // A view whose grid is exactly 24x80 still tells a PTY that started at another size: attach
    // always sends the view's size (fix round 2; control's relaunch names its own rows/cols).
    PtyHub hub;
    TerminalView view;
    const QSize cell = view.cell_size();
    view.resize(80 * cell.width() + 4, 24 * cell.height() + 4);
    view.show();
    QApplication::processEvents();
    const SpawnResult r = hub.spawn(
        "size-probe", SpawnSpec{"/bin/sh", {"-c", "sleep 0.5; stty size; exec sleep 5"}, tmp.string(), 10, 40});
    check(r.ok, "size probe spawned: " + r.error);
    view.attach(&hub, "size-probe");
    check(view.rows() == 24 && view.cols() == 80, "the probe view is 24x80");
    check(wait_for([&] { return hub.status("size-probe").output_tail.find("24 80") != std::string::npos; }),
          "a PTY started at 10x40 is told 24 80: " + hub.status("size-probe").output_tail);
    hub.kill("size-probe");
    check(wait_for([&] { return !hub.status("size-probe").running; }), "size probe ended");
  }

  FakeControl control;
  auto* w = new CaTerminalsWidget(nullptr, &control);
  w->set_confirm([](const QString&) { return true; });
  std::string chooser_answer;
  w->set_path_chooser([&](bool) { return QString::fromStdString(chooser_answer); });
  w->set_workspace(QString::fromStdString(tmp.string()));
  w->resize(1280, 800);
  w->show();
  QApplication::processEvents();

  check(w->canvas()->empty_label()->isVisible(), "the empty grid explains itself");
  check(w->add_button("claude") && w->add_button("claude")->text() == "+ Claude", "add buttons per harness");
  check(w->add_button("deepseek") && w->add_button("deepseek")->text() == "+ DeepSeek",
        "DeepSeek is a harness add button, not the public GUI");
  check(w->add_button(kShellHarness) && w->add_button(kBrowserHarness) && w->add_button(kLlamaCppHarness),
        "shell, browser and llama.cpp buttons");

  // Add a Gemini pane: relaunch -> /bin/sh in a PTY -> the libvterm view shows its output.
  w->add_button("gemini")->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 1; }), "one pane after + Claude");
  const std::string leaf = w->model().terminals().begin()->first;
  const std::string sid = w->model().terminals().begin()->second;
  TerminalPane* pane = w->canvas()->terminal_pane(leaf);
  check(pane && pane->view() && pane->view()->isVisible(), "the pane shows a terminal view");
  check(wait_for([&] { return pane->view()->screen()->text().find("pane-ready") != std::string::npos; }),
        "the relaunched program's output reaches the view");
  const long pane_pid = static_cast<long>(w->hub().pid(sid));
  check(control.calls.size() == 2 && control.calls[0].path == "/ca/harness/relaunch/embedded" &&
            control.calls[1].verb == "POST" && control.calls[1].path == "/ca/harness/sessions/embedded",
        "the relaunch, then the presence registration");
  check(control.live == std::map<std::string, int64_t>{{"e1", pane_pid}} &&
            parsed(control.calls[1].body).find("pane_id")->as_string() == leaf &&
            parsed(control.calls[1].body).find("harness")->as_string() == "gemini",
        "the pane is registered with its leaf, harness and the PTY child's pid");
  check(pane->view()->rows() > 10 && pane->view()->cols() > 60, "the view sized the PTY to the pane");

  // Type into the pane: keys go through libvterm to the PTY.
  pane->view()->setFocus();
  QTest::keyClicks(pane->view(), "echo typed-$((6*7))");
  QTest::keyClick(pane->view(), Qt::Key_Return);
  check(wait_for([&] { return pane->view()->screen()->text().find("typed-42") != std::string::npos; }),
        "typed input runs in the shell");
  // stty size inside the pane reports the view's size.
  QTest::keyClicks(pane->view(), "stty size");
  QTest::keyClick(pane->view(), Qt::Key_Return);
  const std::string size_line =
      std::to_string(pane->view()->rows()) + " " + std::to_string(pane->view()->cols());
  check(wait_for([&] { return pane->view()->screen()->text().find(size_line) != std::string::npos; }),
        "stty size in the pane reports " + size_line);

  // The wheel (React's attachCustomWheelEventHandler): on the alternate screen it goes to the
  // program as arrow keys; with mouse reporting on, as an SGR mouse report. `cat -v` shows them.
  auto wheel = [&](TerminalView* view, int angle) {
    const QPointF at(view->cell_size().width() * 3 + 3, view->cell_size().height() * 2 + 3);
    QWheelEvent ev(at, view->mapToGlobal(at), QPoint(), QPoint(0, angle), Qt::NoButton, Qt::NoModifier,
                   Qt::NoScrollPhase, false);
    QApplication::sendEvent(view, &ev);
  };
  TerminalView* view = pane->view();
  view->setFocus();
  QTest::keyClicks(view, "printf '\\033[?1049h'; cat -v");
  QTest::keyClick(view, Qt::Key_Return);
  check(wait_for([&] { return view->screen()->alt_screen(); }), "the program switched to the alternate screen");
  wheel(view, 120);
  check(wait_for([&] { return view->screen()->text().find("^[[A^[[A^[[A") != std::string::npos; }),
        "one notch up on the alternate screen sends three ESC[A: " + view->screen()->text());
  QTest::keyClick(view, Qt::Key_C, Qt::ControlModifier);
  QTest::qWait(300);
  QTest::keyClicks(view, "printf '\\033[?1000h\\033[?1006h'; cat -v");
  QTest::keyClick(view, Qt::Key_Return);
  check(wait_for([&] { return view->screen()->mouse_reporting(); }, 15000),
        "the program turned mouse reporting on");
  wheel(view, -120);
  check(wait_for([&] { return view->screen()->text().find("^[[<65;4;3M") != std::string::npos; }),
        "one notch down with mouse reporting sends an SGR wheel report at the pointer's cell: " +
            view->screen()->text());
  QTest::keyClick(view, Qt::Key_C, Qt::ControlModifier);
  QTest::keyClicks(view, "printf '\\033[?1000l\\033[?1006l\\033[?1049l'");
  QTest::keyClick(view, Qt::Key_Return);
  check(wait_for([&] { return !view->screen()->mouse_reporting() && !view->screen()->alt_screen(); }),
        "both modes off again");

  // Restart an exited pane (fix round 2): control's relaunch reuses the leaf's session id, so the
  // pane must still re-attach, drop the exit label, and size the new PTY to the view.
  QTest::keyClicks(pane->view(), "exit 3");
  QTest::keyClick(pane->view(), Qt::Key_Return);
  check(wait_for([&] { return !pane->exit_detail().isEmpty(); }), "the pane shows its exit");
  check(control.live.empty() && control.calls.back().verb == "DELETE" &&
            control.calls.back().path == "/ca/harness/sessions/embedded?id=e1",
        "the exit takes the registration back");
  check(pane->connect_button()->isVisible() && pane->connect_button()->text() == "Restart",
        "an exited pane offers Restart");
  pane->connect_button()->click();
  check(wait_for([&] { return w->hub().status(sid).running && pane->exit_detail().isEmpty(); }),
        "Restart clears the exit label: '" + pane->exit_detail().toStdString() + "'");
  check(w->model().session_for(leaf) == sid, "the restarted pane keeps its session id");
  check(wait_for([&] { return !pane->connect_button()->isVisible(); }), "a running pane hides Restart");
  check(wait_for([&] { return pane->view()->screen()->text().find("pane-ready") != std::string::npos; }),
        "the view shows the new process");
  pane->view()->setFocus();
  QTest::keyClicks(pane->view(), "stty size");
  QTest::keyClick(pane->view(), Qt::Key_Return);
  const std::string restarted_size =
      std::to_string(pane->view()->rows()) + " " + std::to_string(pane->view()->cols());
  check(wait_for([&] { return pane->view()->screen()->text().find(restarted_size) != std::string::npos; }),
        "stty size in the restarted pane reports " + restarted_size + ", not 24 80: " +
            pane->view()->screen()->text().substr(0, 400));
  const long restarted_pid = static_cast<long>(w->hub().pid(sid));
  check(restarted_pid > 0 && restarted_pid != pane_pid, "the restart runs a new process");
  check(control.live == std::map<std::string, int64_t>{{"e2", restarted_pid}}, "the restarted process is registered");

  // Render: every theme paints text over the theme background.
  for (const char* theme : {"velvet", "obsidian", "parchment"}) {
    apply_theme(w, theme);
    QApplication::processEvents();
    const QImage img = pane->view()->grab().toImage();
    const QColor bg(rp::dashboard::palette_for(theme).bg_input);
    check(img.pixelColor(img.width() - 3, img.height() - 3) == bg, std::string("terminal background in ") + theme);
    check(has_ink(img, bg), std::string("terminal text painted in ") + theme);
    check(!w->grab().isNull(), std::string("screen grabs in ") + theme);
  }

  // A second pane: a shell, side by side, with a splitter between.
  w->add_button(kShellHarness)->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 2 && w->canvas()->splitter_count() == 1; }),
        "two panes and a splitter");
  check(w->add_button("gemini")->text() == "+ Gemini · 1", "the add button counts open panes");

  // Layouts panel: save, list, load, delete, export, import.
  w->layouts_button()->click();
  check(w->layouts_panel()->isVisible(), "the layouts panel opens");
  check(wait_for([&] { return w->layouts_tree()->topLevelItemCount() == 1; }), "empty list row");
  check(w->layouts_tree()->topLevelItem(0)->text(0) == "No saved layouts yet.", "empty list text");
  check(!w->save_layout_button()->isEnabled(), "save needs a name");
  w->layout_name_edit()->setText("two panes");
  check(w->save_layout_button()->isEnabled(), "save enabled with a name");
  w->save_layout_button()->click();
  check(control.saved_name == "two panes", "saved through POST /ca/terminal-layouts");
  check(wait_for([&] {
          return w->layouts_tree()->topLevelItemCount() == 1 && w->layouts_tree()->topLevelItem(0)->text(0) == "two panes";
        }),
        "the saved layout is listed");
  check(w->message_label()->text() == "Layout \"two panes\" saved successfully.", "save message");
  const NodePtr saved_tree = w->model().layout();

  // Close the shell pane, then load the layout back: the tree returns, the shell is not restarted.
  std::string shell_leaf;
  for (const auto& [l, s] : w->model().terminals()) {
    if (l != leaf) shell_leaf = l;
  }
  w->canvas()->terminal_pane(shell_leaf)->close_button()->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 1; }), "closing a pane removes it");
  w->layouts_tree()->setCurrentItem(w->layouts_tree()->topLevelItem(0));
  check(w->load_layout_button()->isEnabled(), "load enabled with a selection");
  w->load_layout_button()->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 2; }), "loading restores two panes");
  check(nodes_equal(w->model().layout(), saved_tree), "the loaded tree is the saved tree");
  TerminalPane* restored = w->canvas()->terminal_pane(shell_leaf);
  check(restored && restored->connect_button()->isVisible() && restored->connect_button()->text() == "Connect",
        "a restored pane waits for Connect");
  check(w->model().session_for(leaf) == sid, "the still-running pane keeps its PTY");

  // Connect on the restored pane starts a shell in it.
  restored->connect_button()->click();
  check(wait_for([&] { return restored->view() && restored->view()->isVisible(); }), "Connect starts the pane");

  // Export / import through the injected chooser.
  chooser_answer = (tmp / "grid.json").string();
  w->export_button()->click();
  check(control.calls.back().path == "/ca/terminal-layouts/export" &&
            parsed(control.calls.back().body).find("path")->as_string() == chooser_answer,
        "export posts the chosen path");
  chooser_answer.clear();
  const std::size_t before = control.calls.size();
  w->import_button()->click();
  check(control.calls.size() == before, "a cancelled chooser sends nothing");

  // Delete (confirmed by the injected prompt).
  w->layouts_tree()->setCurrentItem(w->layouts_tree()->topLevelItem(0));
  w->delete_layout_button()->click();
  check(control.saved_name.empty() &&
            wait_for([&] { return w->message_label()->text() == "Layout \"two panes\" deleted."; }),
        "delete");

  // Maximize and restore.
  pane->maximize_button()->click();
  check(wait_for([&] { return w->model().maximized() == leaf && pane->geometry() == w->canvas()->rect(); }),
        "maximize fills the canvas");
  pane->maximize_button()->click();
  check(wait_for([&] { return w->model().maximized().empty(); }), "restore");

  // llama.cpp: the form posts to /ca/llamacpp/launch; this control has no such route.
  w->add_button(kLlamaCppHarness)->click();
  check(w->llama_form()->isVisible(), "the llama.cpp form opens");
  w->llama_model_edit()->setText("/models/x.gguf");
  w->llama_start_button()->click();
  check(wait_for([&] { return w->message_label()->text() == "llama.cpp launch is not available from control yet"; }),
        "llama.cpp 404 message");
  check(w->llama_form()->isVisible(), "the form stays open after a refusal");

  // Import replaces the grid and closes the PTYs that are not in it.
  chooser_answer = "/tmp/in.json";
  w->import_button()->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 1; }), "import shows the imported pane");
  check(w->model().terminals().empty(), "the old panes' sessions were closed");
  check(wait_for([&] { return !w->hub().status(sid).running; }), "the closed pane's shell exited");
  // The hub reaps a closed pane's child (no zombie left behind).
  check(restarted_pid > 0 && wait_for([&] {
          return !std::filesystem::exists("/proc/" + std::to_string(restarted_pid));
        }),
        "the closed pane's pid is reaped");
  check(control.live.empty(), "closing the panes took every registration back");
  check(std::none_of(control.calls.begin(), control.calls.end(),
                     [](const FakeControl::Call& c) {
                       return c.path.rfind("/ca/harness/sessions", 0) == 0 &&
                              c.path.rfind("/ca/harness/sessions/embedded", 0) != 0;
                     }),
        "only the embedded registration routes are called (never managed or observed rows)");

  // Reset.
  w->reset_button()->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 0 && w->canvas()->empty_label()->isVisible(); }),
        "reset empties the grid");

  // Delete the screen while it is visible and the workspace field has focus (fix round 2):
  // ~QWidget closes the window after the members are gone, and the focus leaving the field
  // emits editingFinished. That used to reach a destroyed model and crash.
  w->model().set_shell_program("/bin/sh");
  w->add_button(kShellHarness)->click();
  w->add_button("gemini")->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 2; }), "two panes are running at delete");
  check(control.live.size() == 1, "the gemini pane is registered");
  auto* ws_edit = w->findChild<QLineEdit*>("caTerminalsWorkspace");
  w->activateWindow();
  check(QTest::qWaitForWindowActive(w), "the screen window is active");
  ws_edit->setFocus();
  ws_edit->setText(ws_edit->text() + "/");
  check(wait_for([&] { return ws_edit->hasFocus(); }), "the workspace field has focus");
  delete w;  // shown, focused: reaps every PTY child and must not crash
  check(control.live.empty() && control.calls.back().verb == "DELETE",
        "deleting the screen takes the live registration back");
  if (g_failures == 0) {
    std::cout << "ca_terminals_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_terminals_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
