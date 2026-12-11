// Screenshots of the ca-terminals screen against a running scratch CA control (not a test).
//
//   cd control && CA_HOME=<tmp> HOME=<tmp> PYTHONPATH=. python3 -m src.main serve --host 127.0.0.1 --port 0
//   QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 ca_terminals_screenshots --port <port printed by control> --out ~/RoguePlay-Data/screenshots
//
// The grid holds two /bin/sh panes (the second prints the 16 ANSI colours with a printf loop)
// and the browser pane on a file:// page written to a temp
// dir (an injected policy allows exactly that page; nothing remote is opened). A layout is
// saved through /ca/terminal-layouts so the layouts panel lists a real route reply.

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QTemporaryDir>
#include <QUrl>
#include <QVBoxLayout>
#include <QWidget>

#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

#include "core/ca_control.hpp"
#include "core/theme.hpp"
#include "core/url_policy.hpp"
#include "net/api_client.hpp"
#include "screens/ca_terminals/ca_terminals_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

using namespace rp::dashboard::ca_terminals;

void pump(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
}

bool grab(QWidget* frame, const QString& path) {
  pump(200);
  const bool ok = frame->grab().save(path);
  std::cout << (ok ? "wrote " : "FAILED ") << path.toStdString() << "\n";
  return ok;
}

void type(TerminalView* view, const std::string& text) {
  for (char32_t c : QString::fromStdString(text).toStdU32String()) view->screen()->unichar(c);
  view->screen()->key(Key::kEnter);
  pump(500);  // let the command finish: typeahead echo and output would interleave
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QTemporaryDir scratch;
  if (!scratch.isValid()) return 2;
  ::setenv("HOME", scratch.path().toLocal8Bit().constData(), 1);
  ::setenv("SHELL", "/bin/sh", 1);
  ::setenv("PS1", "$ ", 1);
  for (const char* xdg : {"XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"}) {
    ::setenv(xdg, (scratch.path() + QStringLiteral("/") + QString::fromLatin1(xdg)).toLocal8Bit().constData(), 1);
  }
  QApplication app(argc, argv);

  int port = 0;
  QString out;
  int width = 1500, height = 920;
  const QStringList args = app.arguments();
  for (int i = 1; i + 1 < args.size(); ++i) {
    if (args[i] == "--port") port = args[++i].toInt();
    else if (args[i] == "--out") out = args[++i];
  }
  if (port <= 0 || out.isEmpty()) {
    std::cerr << "usage: ca_terminals_screenshots --port <control port> --out <dir>\n";
    return 2;
  }
  if (port == 8877 || port == 8878 || port == 5555) {
    std::cerr << "port " << port << " belongs to a live server on this machine; use a scratch control\n";
    return 2;
  }
  if (const std::string refusal = rp::dashboard::ca::control_port_refusal(port); !refusal.empty()) {
    std::cerr << refusal << "\n";
    return 2;
  }
  const auto url = rp::dashboard::validate_control_url("http://127.0.0.1:" + std::to_string(port));
  if (!url.ok) {
    std::cerr << "bad control URL: " << url.error << "\n";
    return 2;
  }
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{url.url, {}});

  // The local page the browser pane shows.
  const QString page_path = scratch.filePath(QStringLiteral("browser-pane.html"));
  {
    QFile f(page_path);
    if (!f.open(QIODevice::WriteOnly)) return 2;
    f.write(R"(<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;font:15px sans-serif;background:#f4f1ea;color:#222}
header{background:#3b5b8c;color:#fff;padding:14px 18px;font-size:19px}
main{padding:14px 18px} li{margin:6px 0} code{background:#e4dfd3;padding:1px 4px}
</style></head><body><header>Local page in the browser pane</header><main>
<p>This page is a <code>file://</code> file in a temp dir. The screenshot program allows exactly
this URL; the dashboard's own policy opens only public https pages.</p>
<ul><li>Navigation is checked on every main-frame load.</li><li>New windows are refused.</li>
<li>The URL is saved with the grid layout.</li></ul></main></body></html>)");
  }
  const std::string page_url = QUrl::fromLocalFile(page_path).toString().toStdString();

  QDir().mkpath(out + "/ca-terminals");
  QWidget frame;
  auto* layout = new QVBoxLayout(&frame);
  layout->setContentsMargins(12, 12, 12, 12);
  CaTerminalsScreen screen(&frame);
  layout->addWidget(screen.widget());
  rp::dashboard::ScreenContext ctx;
  ctx.api = &api;
  screen.attach(ctx);
  CaTerminalsWidget* w = screen.terminals_widget();
  BrowserUrlPolicy only_page;
  only_page.open = [page_url](const std::string& u) -> std::optional<std::string> {
    if (u == page_url) return std::nullopt;
    return std::string(kBrowserPaneUrlError);
  };
  only_page.follow = [page_url](const std::string& u) { return u == page_url; };
  w->set_browser_policy(only_page);
  w->model().set_shell_program("/bin/sh");
  w->set_workspace(scratch.path());
  frame.resize(width, height);
  frame.show();
  screen.on_activated({"ca-terminals", {}});
  pump(300);

  w->model().launch_harness(kShellHarness);
  pump(300);
  w->model().launch_harness(kShellHarness);
  pump(300);
  w->model().add_browser_pane();
  pump(500);

  std::vector<TerminalView*> views;
  std::string browser_leaf;
  for (const NodePtr& leaf : collect_leaves(w->model().layout())) {
    if (auto* pane = w->canvas()->terminal_pane(leaf->id); pane && pane->view()) views.push_back(pane->view());
    if (is_browser_leaf(*leaf)) browser_leaf = leaf->id;
  }
  if (views.size() != 2 || browser_leaf.empty()) {
    std::cerr << "expected two shell panes and a browser pane\n";
    return 1;
  }
  BrowserPane* browser = w->canvas()->browser_pane(browser_leaf);
  browser->navigate(QString::fromStdString(page_url));
  type(views[0], "echo \"pane one: $(uname -s) $SHELL\"; stty size");
  type(views[0], "printf '\\033[32mgreen\\033[0m \\033[1;34mbold blue\\033[0m \\033[7mreverse\\033[0m\\n'");
  // The 16 ANSI foregrounds (SGR 30-37, 90-97) in the theme's palette, then two pairs with
  // their own background, which keep libvterm's stock colours.
  type(views[1], "for c in 30 31 32 33 34 35 36 37; do printf '\\033[%sm%s \\033[0m' $c $c; done; echo");
  type(views[1], "for c in 90 91 92 93 94 95 96 97; do printf '\\033[%sm%s \\033[0m' $c $c; done; echo");
  type(views[1], "printf '\\033[1;33mbold 33\\033[0m \\033[30;47m 30 on 47 \\033[0m \\033[37;44m 37 on 44 \\033[0m\\n'");
  pump(2500);

  // A saved layout listed through the real route.
  w->model().save_layout("two shells and a page");
  pump(800);
  w->toggle_layouts_panel(true);
  pump(800);

  const std::vector<std::string> themes = {"velvet", "obsidian", "parchment"};
  int failures = 0;
  for (const auto& theme : themes) {
    frame.setProperty("theme_id", QString::fromStdString(theme));
    frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
    pump(600);
    if (!grab(&frame, out + "/ca-terminals/grid-" + QString::fromStdString(theme) + ".png")) ++failures;
  }
  // One with the llama.cpp form open (its route answers 404 until lane P11 lands).
  frame.setProperty("theme_id", QStringLiteral("velvet"));
  frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme("velvet")));
  w->open_llama_form();
  w->llama_model_edit()->setText(scratch.filePath(QStringLiteral("model.gguf")));
  w->llama_start_button()->click();
  pump(800);
  if (!grab(&frame, out + "/ca-terminals/llamacpp-form-velvet.png")) ++failures;
  std::cout << "message: " << w->message_label()->text().toStdString() << "\n";
  return failures == 0 ? 0 : 1;
}
