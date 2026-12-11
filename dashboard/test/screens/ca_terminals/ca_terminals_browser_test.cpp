// Offscreen test of the grid's browser pane (QWebEngineView). Only local file:// pages in a
// temp dir are opened, through an injected policy; the default policy (browser_pane.rs's
// public-https rule) is checked to refuse them. No network.

#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QImage>
#include <QTest>
#include <QUrl>
#include <QWebEnginePage>
#include <QWebEngineView>

#include <unistd.h>

#include <filesystem>
#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_terminals/ca_terminals_screen.hpp"
#include "support/isolated_settings.hpp"
#include "screens/ca_terminals/scratch_dir.hpp"

namespace {

using namespace rp::dashboard::ca_terminals;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(const std::function<bool()>& done, int ms = 20000) {
  QElapsedTimer t;
  t.start();
  while (!done()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 20);
    QTest::qWait(10);
  }
  return true;
}

class NoControl : public CaTransport {
 public:
  void send(const std::string&, const std::string&, const std::string&,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    done({404, R"({"error":"not found"})", ""});
  }
};

void write_page(const std::filesystem::path& path, const char* body_colour, const char* text) {
  QFile f(QString::fromStdString(path.string()));
  if (!f.open(QIODevice::WriteOnly)) return;
  f.write(QStringLiteral("<!doctype html><html><body style=\"margin:0;background:%1\"><h1>%2</h1></body></html>")
              .arg(QString::fromLatin1(body_colour), QString::fromLatin1(text))
              .toUtf8());
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::ScratchDir scratch("ca_terminals_browser_");  // first: removed last, on every path
  rp::dashboard::test::IsolatedSettings isolated_settings;
  if (!scratch.ok()) {
    std::cerr << "ca_terminals_browser_test: cannot make a temp dir\n";
    return 1;
  }
  const std::filesystem::path& tmp = scratch.path();
  const auto allowed_path = tmp / "page.html";
  const auto other_path = tmp / "other.html";
  write_page(allowed_path, "#2a7a3a", "local page");
  write_page(other_path, "#aa0000", "not allowed");
  const std::string allowed = QUrl::fromLocalFile(QString::fromStdString(allowed_path.string())).toString().toStdString();
  const std::string other = QUrl::fromLocalFile(QString::fromStdString(other_path.string())).toString().toStdString();

  // Chromium may write under HOME and the XDG dirs even off the record: keep it in the temp dir.
  ::setenv("HOME", tmp.c_str(), 1);
  ::setenv("CA_HOME", (tmp / "ca").c_str(), 1);
  ::setenv("XDG_CONFIG_HOME", (tmp / "config").c_str(), 1);
  ::setenv("XDG_CACHE_HOME", (tmp / "cache").c_str(), 1);
  ::setenv("XDG_DATA_HOME", (tmp / "data").c_str(), 1);
  QApplication app(argc, argv);

  check(default_browser_policy().open(allowed).has_value(), "the default policy refuses file://");
  check(default_browser_policy().open("https://localhost/").has_value(), "the default policy refuses localhost");

  {
    // The page guard of a pane with the default policy (fix round 1): a long public redirect
    // passes it, a loopback one does not. No page is loaded (no profile), so nothing is fetched.
    BrowserPane guard_pane("guard", nullptr, default_browser_policy());
    const QString long_redirect = QStringLiteral("https://chat.deepseek.com/login?state=") + QString(2100, 'a');
    check(guard_pane.navigate(long_redirect) == kBrowserPaneUrlError, "a typed 2100-character URL is refused");
    check(guard_pane.accept_page_navigation(long_redirect), "a followed 2100-character public redirect passes");
    check(!guard_pane.accept_page_navigation(QStringLiteral("https://127.0.0.1/")) &&
              guard_pane.error_text() == kBrowserPaneUrlError,
          "a followed loopback redirect is refused and reported");
  }

  NoControl control;
  auto* w = new CaTerminalsWidget(nullptr, &control);
  BrowserUrlPolicy only_allowed;
  only_allowed.open = [allowed](const std::string& url) -> std::optional<std::string> {
    if (url == allowed) return std::nullopt;
    return std::string(kBrowserPaneUrlError);
  };
  only_allowed.follow = [allowed](const std::string& url) { return url == allowed; };
  w->set_browser_policy(only_allowed);
  w->resize(1100, 700);
  w->show();
  w->add_button(kBrowserHarness)->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 1; }), "the browser pane is added");
  const std::string leaf = collect_leaves(w->model().layout()).front()->id;
  BrowserPane* pane = w->canvas()->browser_pane(leaf);
  check(pane && pane->has_engine(), "the pane has a web view");
  if (!pane || !pane->has_engine()) return 1;
  // The DeepSeek home is refused by this test's policy, so nothing remote is loaded.
  check(pane->error_text() == kBrowserPaneUrlError, "the remote home was refused by the injected policy");

  bool loaded = false;
  QObject::connect(pane, &BrowserPane::load_finished, [&](bool ok) { loaded = ok; });
  check(pane->navigate(QString::fromStdString(allowed)).isEmpty(), "the allowed page is accepted");
  check(wait_for([&] { return loaded; }), "the local page loads");
  check(wait_for([&] { return w->model().layout() && find_leaf(w->model().layout(), leaf)->url ==
                                                         std::optional<std::string>(allowed); }),
        "the pane's URL is kept in the layout");
  check(pane->error_text().isEmpty(), "no error after an allowed navigation");
  // Give the compositor a moment, then check the page's colour reached the widget.
  bool painted = wait_for([&] {
    const QImage img = pane->view()->grab().toImage();
    return !img.isNull() && img.pixelColor(img.width() / 2, img.height() - 5) == QColor("#2a7a3a");
  }, 10000);
  check(painted, "the page is painted in the pane");

  // Typed URL outside the policy: refused without navigating.
  check(pane->navigate(QString::fromStdString(other)) == kBrowserPaneUrlError, "a typed URL outside the policy");
  // A page-initiated navigation outside the policy is refused by the page guard.
  pane->view()->page()->runJavaScript(QStringLiteral("location.href = %1;").arg(
      QStringLiteral("'") + QString::fromStdString(other) + QStringLiteral("'")));
  QTest::qWait(600);
  check(pane->current_url().toStdString() == allowed, "script navigation outside the policy is blocked");
  check(pane->error_text() == kBrowserPaneUrlError, "the block is reported");

  // Closing the pane deletes the view.
  pane->close_button()->click();
  check(wait_for([&] { return w->canvas()->pane_count() == 0; }), "close removes the browser pane");

  delete w;
  if (g_failures == 0) {
    std::cout << "ca_terminals_browser_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_terminals_browser_test: " << g_failures << " failure(s)\n";
  return 1;
}
