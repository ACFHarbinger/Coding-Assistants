// Screenshots of the ca-settings screen against a running CA control. Not a ctest: run it by
// hand, offscreen, with a control seeded by seed_ca_settings.py:
//
//   QT_QPA_PLATFORM=offscreen ./ca_settings_screenshots --port <control port> --out <dir> --workspace <dir>
//
// Writes <dir>/<tab>-<theme>.png for the eleven tabs in the themes velvet, obsidian and
// parchment, <tab>-end-<theme>.png for the long tabs scrolled to the end, and a few states:
// the workspace scope, an open danger confirmation and the open audit drawer. With --writes it
// then drives the tabs' write paths against that control and prints each tab's notice. Ports 8877, 8878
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

// --writes: after the screenshots, drive the tabs' own write paths against the scratch control
// and print each tab's notice (never a credential value). Returns the number of writes that
// ended in an error notice.
int exercise_writes(rp::dashboard::ApiClient& api, const std::string& workspace, int wait_ms) {
  using namespace rp::dashboard::ca_settings;
  using rp::dashboard::ca_overview_ops::Tone;
  QWidget frame;
  frame.setProperty("theme_id", QStringLiteral("velvet"));
  auto* layout = new QVBoxLayout(&frame);
  CaSettingsScreen screen(&frame);
  layout->addWidget(screen.widget());
  rp::dashboard::ScreenContext ctx;
  ctx.api = &api;
  screen.attach(ctx);
  frame.resize(1400, 900);
  frame.show();
  screen.on_activated({kSettingsScreenId, {{"workspace", workspace}}});
  pump(wait_ms);
  CaSettingsWidget* w = screen.settings_widget();
  int errors = 0;
  auto report = [&](const char* label, SettingsTabBase* tab) {
    pump(wait_ms);
    const bool error = tab->notice_tone() == Tone::kError;
    errors += error ? 1 : 0;
    std::cout << "write " << label << ": " << (error ? "ERROR " : "") << tab->notice_text() << "\n";
  };
  auto open = [&](const char* id) {
    w->select_tab(id);
    pump(wait_ms);
    return w->tab(id);
  };

  w->set_workspace_scope(true);
  auto* orch = static_cast<OrchestrationTab*>(open("orchestration"));
  orch->toggle("export_enabled");
  report("orchestration scoped toggle (workspace)", orch);
  const bool export_after = orch->toggle_box("export_enabled")->isChecked();
  std::cout << "  export_enabled now " << export_after << ", pill "
            << orch->toggle_pill("export_enabled")->text().toStdString() << "\n";
  orch->toggle("allow_metered_quota_probes");
  report("orchestration global-only toggle from workspace scope", orch);
  orch->retention_edit()->setText(QStringLiteral("45"));
  orch->save_retention_days();
  report("retention days (workspace)", orch);
  orch->reset("sandbox_strictness");
  report("reset-field sandbox_strictness", orch);
  orch->set_wake_flag(false, true);
  report("standing policy allow-auto-wake", orch);
  std::cout << "  allow_auto_wake now " << orch->auto_wake_box()->isChecked() << "\n";
  orch->budget_agent_box()->setEditText(QStringLiteral("gemini"));
  orch->budget_limit_edit()->setText(QStringLiteral("3"));
  orch->save_budget();
  report("agent budget", orch);
  std::cout << "  budget rows " << orch->budgets_table()->rowCount() << "\n";

  auto* ws = static_cast<WorkspaceTab*>(open("workspace"));
  ws->session_edit()->setText(QStringLiteral("live-check"));
  ws->save();
  report("default session (workspace)", ws);
  auto* mem = static_cast<MemoryTab*>(open("memory"));
  mem->retention_spin()->setValue(6);
  mem->save();
  report("backup retention (workspace)", mem);
  w->set_workspace_scope(false);

  auto* agents = static_cast<AgentsTab*>(open("agents"));
  agents->profile_name_edit()->setText(QStringLiteral("live-check"));
  agents->profile_provider_box()->setCurrentIndex(agents->profile_provider_box()->findData(QStringLiteral("codex")));
  agents->profile_secret_param_edit()->setText(QStringLiteral("OPENAI_API_KEY"));
  agents->save_profile();
  report("provider profile save", agents);
  std::cout << "  profiles " << agents->profiles_table()->rowCount() << "\n";

  auto* creds = static_cast<CredentialsTab*>(open("credentials"));
  if (QLineEdit* box = creds->value_edit("provider.deepseek.api_key")) {
    box->setText(QStringLiteral("sk-test-fake-dashboard-write"));  // a made-up value for the fake keyring
    creds->set_credential("provider.deepseek.api_key");
    report("credential set", creds);
    std::cout << "  box empty " << box->text().isEmpty() << ", echo password "
              << (box->echoMode() == QLineEdit::Password) << ", pill "
              << creds->source_pill("provider.deepseek.api_key")->text().toStdString() << "\n";
  }

  auto* creative = static_cast<McpTab*>(open("creative"));
  creative->set_enabled(0, false);
  report("creative set-enabled off", creative);
  creative->reapply();
  report("creative reapply", creative);

  auto* danger = static_cast<DangerTab*>(open("danger"));
  const QString base = QString::fromStdString(workspace_basename(workspace));
  danger->start_confirm("purge_transcript");
  danger->confirm_edit("purge_transcript")->setText(base);
  danger->confirm();
  pump(wait_ms);
  std::cout << "write purge transcript: " << danger->result_label()->text().toStdString() << " "
            << danger->notice_text() << "\n";
  danger->start_confirm("reset_workspace");
  danger->confirm_edit("reset_workspace")->setText(base);
  danger->confirm();
  pump(wait_ms);
  std::cout << "write reset overrides: " << danger->result_label()->text().toStdString() << " "
            << danger->notice_text() << "\n";
  errors += danger->notice_tone() == Tone::kError ? 1 : 0;
  danger->profile_box()->setCurrentIndex(danger->profile_box()->findData(QStringLiteral("live-check")));
  danger->start_confirm("delete_profile");
  danger->confirm_edit("delete_profile")->setText(QStringLiteral("live-check"));
  danger->confirm();
  pump(wait_ms);
  std::cout << "write delete profile: " << danger->result_label()->text().toStdString() << " "
            << danger->notice_text() << "\n";
  errors += danger->notice_tone() == Tone::kError ? 1 : 0;

  // After the reset: the workspace view has no overrides left.
  w->set_workspace_scope(true);
  orch = static_cast<OrchestrationTab*>(open("orchestration"));
  std::cout << "  after reset: sandbox reset visible " << orch->reset_button("sandbox_strictness")->isVisible()
            << ", export reset visible " << orch->reset_button("export_enabled")->isVisible() << "\n";
  screen.on_deactivated();
  return errors;
}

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
  const bool writes = args.contains(QStringLiteral("--writes"));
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
      // The harness cards (pills, resets, the workspace profile) are at the end of Agents.
      if (std::string(id) == "agents") {
        if (auto* scroll = scroll_of(w->tab(id)); scroll && scroll->verticalScrollBar()->maximum() > 0) {
          scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum());
          if (!grab(&frame, name("agents-scoped-end"))) ++failures;
          scroll->verticalScrollBar()->setValue(0);
        }
      }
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
  if (writes) failures += exercise_writes(api, workspace, wait_ms);
  return failures == 0 ? 0 : 1;
}
