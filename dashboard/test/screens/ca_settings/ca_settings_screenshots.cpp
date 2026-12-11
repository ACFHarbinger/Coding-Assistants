// Screenshots of the ca-settings screen against a running CA control. Not a ctest: run it by
// hand, offscreen, with a control seeded by seed_ca_settings.py:
//
//   QT_QPA_PLATFORM=offscreen ./ca_settings_screenshots --port <control port> --out <dir> --workspace <dir>
//
// Writes <dir>/<tab>-<theme>.png for the eleven tabs in the themes velvet, obsidian and
// parchment, <tab>-end-<theme>.png for the long tabs scrolled to the end, and a few states:
// the workspace scope, an open danger confirmation and the open audit drawer. Ports 8877, 8878
// and 5555 (live servers) are refused. Start that control with a temp CA_HOME, HOME and XDG
// dirs, a fake keyring backend, and a PATH without agent CLIs: GET /ca/settings/harness-models
// runs the opencode, agy and grok CLIs it finds on PATH. Nothing here types a credential.

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QLineEdit>
#include <QPixmap>
#include <QScrollArea>
#include <QScrollBar>
#include <QVBoxLayout>
#include <QWidget>

#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

#include "core/ca_control.hpp"
#include "core/theme.hpp"
#include "core/url_policy.hpp"
#include "net/api_client.hpp"
#include "screens/ca_settings/ca_settings_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

void pump(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
}

bool grab(QWidget* frame, const QString& path) {
  pump(150);
  const bool ok = frame->grab().save(path);
  std::cout << (ok ? "wrote " : "FAILED ") << path.toStdString() << "\n";
  return ok;
}

QScrollArea* scroll_of(QWidget* tab) { return tab ? tab->findChild<QScrollArea*>() : nullptr; }

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_settings;

  int port = 0;
  QString out;
  std::string workspace;
  int width = 1400, height = 900, wait_ms = 2500;
  const QStringList args = app.arguments();
  for (int i = 1; i + 1 < args.size(); ++i) {
    if (args[i] == "--port") port = args[++i].toInt();
    else if (args[i] == "--out") out = args[++i];
    else if (args[i] == "--workspace") workspace = args[++i].toStdString();
    else if (args[i] == "--wait-ms") wait_ms = args[++i].toInt();
  }
  if (port <= 0 || out.isEmpty() || workspace.empty()) {
    std::cerr << "usage: ca_settings_screenshots --port <control port> --out <dir> --workspace <path> [--wait-ms N]\n";
    return 2;
  }
  if (port == 8878 || port == 5555) {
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
  QDir().mkpath(out);

  const std::vector<std::string> long_tabs = {"agents", "credentials", "orchestration", "danger", "diagnostics"};
  int failures = 0;
  for (const std::string theme : {"velvet", "obsidian", "parchment"}) {
    // A fresh screen per theme: tones are read from the theme when a widget is filled.
    QWidget frame;
    frame.setProperty("theme_id", QString::fromStdString(theme));
    frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
    auto* layout = new QVBoxLayout(&frame);
    layout->setContentsMargins(12, 12, 12, 12);
    CaSettingsScreen screen(&frame);
    layout->addWidget(screen.widget());
    rp::dashboard::ScreenContext ctx;
    ctx.api = &api;
    screen.attach(ctx);
    frame.resize(width, height);
    frame.show();
    screen.on_activated({kSettingsScreenId, {{"workspace", workspace}}});
    pump(wait_ms);
    CaSettingsWidget* w = screen.settings_widget();
    auto name = [&](const std::string& stem) { return out + "/" + QString::fromStdString(stem + "-" + theme) + ".png"; };

    for (const auto& spec : settings_tabs()) {
      w->select_tab(spec.id);
      pump(wait_ms);
      if (!grab(&frame, name(spec.id))) ++failures;
      if (std::find(long_tabs.begin(), long_tabs.end(), spec.id) != long_tabs.end()) {
        if (auto* scroll = scroll_of(w->tab(spec.id)); scroll && scroll->verticalScrollBar()->maximum() > 0) {
          scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum());
          if (!grab(&frame, name(spec.id + "-end"))) ++failures;
          scroll->verticalScrollBar()->setValue(0);
        }
      }
    }

    // Workspace scope: pills and reset buttons.
    w->set_workspace_scope(true);
    for (const char* id : {"workspace", "orchestration", "agents"}) {
      w->select_tab(id);
      pump(wait_ms);
      if (!grab(&frame, name(std::string(id) + "-scoped"))) ++failures;
    }
    w->set_workspace_scope(false);

    // An open danger confirmation (nothing is typed, so nothing runs).
    w->select_tab("danger");
    pump(wait_ms);
    if (auto* danger = dynamic_cast<DangerTab*>(w->tab("danger"))) {
      danger->start_confirm("purge_data");
      pump(300);
      if (auto* scroll = scroll_of(danger)) {
        scroll->ensureWidgetVisible(danger->confirm_box("purge_data"));
      }
      if (!grab(&frame, name("danger-confirm"))) ++failures;
      danger->cancel_confirm();
    }

    // The audit drawer open.
    w->select_tab("general");
    w->set_audit_open(true);
    pump(wait_ms);
    if (!grab(&frame, name("general-audit"))) ++failures;
    w->set_audit_open(false);
    screen.on_deactivated();
  }
  return failures == 0 ? 0 : 1;
}
