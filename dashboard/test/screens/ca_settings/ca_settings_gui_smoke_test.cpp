// Offscreen smoke test for the ca-settings screen against a scripted CaTransport: every tab
// fills from its routes; the header lists the saved workspaces and the scope buttons switch
// between global and workspace writes; a partner account's 403 shows the server's text in the
// tab and in the banner; every purge waits behind its typed confirmation (and Cancel sends
// nothing); a credential box echoes as a password, is emptied once control has the value, and
// the value reaches one request body and no widget; writes send the Rust parameter names; and
// the screen draws in every theme.

#include <QApplication>
#include <QComboBox>
#include <QImage>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QTableWidget>

#include <iostream>
#include <string>

#include "core/json/json_util.hpp"
#include "core/theme.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "screens/ca_settings/ca_settings_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string field(const std::string& body, const std::string& key) {
  rp::dashboard::json_util::JsonValue v;
  if (!rp::dashboard::json_util::json_parse(body, v)) return "<bad json>";
  const auto* f = v.find(key);
  if (!f) return "<missing>";
  return f->is_string() ? f->as_string() : rp::dashboard::json_util::json_stringify(*f);
}

// True when `needle` appears in any text or tooltip a user could see under `root`.
bool shown_anywhere(QWidget* root, const QString& needle) {
  for (auto* w : root->findChildren<QWidget*>()) {
    if (w->toolTip().contains(needle)) return true;
    if (auto* l = qobject_cast<QLabel*>(w); l && l->text().contains(needle)) return true;
    if (auto* p = qobject_cast<QPlainTextEdit*>(w); p && p->toPlainText().contains(needle)) return true;
    if (auto* b = qobject_cast<QAbstractButton*>(w); b && b->text().contains(needle)) return true;
    if (auto* e = qobject_cast<QLineEdit*>(w); e && e->echoMode() == QLineEdit::Normal && e->text().contains(needle))
      return true;
    if (auto* t = qobject_cast<QTableWidget*>(w)) {
      for (int r = 0; r < t->rowCount(); ++r)
        for (int c = 0; c < t->columnCount(); ++c)
          if (t->item(r, c) && (t->item(r, c)->text().contains(needle) || t->item(r, c)->toolTip().contains(needle)))
            return true;
    }
  }
  return false;
}

const char* kWorkspace = "/home/me/proj";

const char* kEffective = R"({"schema_version":1,"workspace":null,
  "backup_retention":3,"backup_retention_status":"inherited",
  "default_workspace":"/home/me/proj","default_workspace_status":"inherited",
  "default_session":"s-1","default_session_status":"override",
  "profiles":[{"name":"work","provider":"claude","model":null,"base_url":null,"secret_source":"env_var",
               "secret_badge":"env: ANTHROPIC_API_KEY"}],
  "harnesses":[{"harness":"claude","executable":"claude","workdir":null,"capture_polling":true,
                "inject_permission":false,"default_profile":"work","default_profile_status":"override",
                "default_profile_badge":"work","selected_model":"opus","selected_model_status":"inherited",
                "selected_effort":"","selected_effort_status":"inherited"}],
  "orchestration":{"confirm_new_enrollment":false,"confirm_new_enrollment_status":"override",
    "confirm_broadcast":true,"confirm_broadcast_status":"inherited","auto_enrollment_allowed":true,
    "auto_enrollment_allowed_status":"inherited","sandbox_strictness":"strict","sandbox_strictness_status":"override",
    "retention_days":null,"retention_days_status":"inherited","export_enabled":true,"export_enabled_status":"inherited",
    "memory_recall_enabled":true,"memory_recall_enabled_status":"inherited","memory_recall_limit":5,
    "memory_recall_limit_status":"inherited","allow_metered_quota_probes":true,"quota_auto_refresh_enabled":false,
    "quota_auto_refresh_interval_secs":300}})";

void script_ok(rp::dashboard::ca_overview_ops::test::FakeTransport& fake) {
  fake.reply("GET", "/ca/agents/data-dir", 200, R"("/tmp/ca-test-home/data")");
  fake.reply("GET", "/ca/settings/load-status", 200, R"({"status":"loaded"})");
  fake.reply("GET", "/ca/workspaces", 200, R"([{"id":"w1","name":"Proj","path":"/home/me/proj"}])");
  fake.reply("GET", "/ca/settings/audit-events", 200,
             R"([{"id":"a1","root_path":"settings","path":"backup_retention","operation":"update",
                  "observed_at":"2026-12-11T09:00:00Z","process_json":"{\"scope\":\"global\"}"},
                 {"id":"a2","root_path":"settings","path":"default_session","operation":"update",
                  "observed_at":"2026-12-11T10:00:00Z","process_json":"{\"scope\":\"/home/me/proj\"}"}])");
  fake.reply("GET", "/ca/settings/effective", 200, kEffective);
  fake.reply("GET", "/ca/settings/profiles", 200,
             R"([{"name":"work","provider":"claude","model":null,"base_url":null,"secret_source":"env_var",
                  "secret_badge":"env: ANTHROPIC_API_KEY"}])");
  fake.reply("GET", "/ca/settings/harnesses", 200,
             R"([{"harness":"claude","executable":"claude","workdir":null,"capture_polling":true,
                  "inject_permission":false,"default_profile":"work","default_profile_status":"override",
                  "default_profile_badge":"work","selected_model":"opus","selected_model_status":"inherited",
                  "selected_effort":"high","selected_effort_status":"override"}])");
  fake.reply("GET", "/ca/settings/harness-models", 200,
             R"({"claude":{"harness":"claude","models":["opus","sonnet"],"effort_options":["low","high"]}})");
  fake.reply("GET", "/ca/agents", 200,
             R"([{"id":"claude","display_name":"Claude","role":"lead","team_member":true},
                 {"id":"grok","display_name":"Grok","role":null,"team_member":false}])");
  fake.reply("GET", "/ca/roles", 200,
             R"([{"id":"cto","display_name":"CTO","is_builtin":true,"daily_ungated_quota":null,
                  "max_broadcast_recipients":null,"can_archive_messages":true,"can_update_agent_roles":true,
                  "can_allocate_tasks":true,"responsibilities":[]}])");
  fake.reply("GET", "/ca/roles/agent", 200, "[]");
  fake.reply("GET", "/ca/mcp/creative", 200, R"({"workspace":"/home/me/proj","writtenConfigs":[],"tools":[
      {"key":"blender","displayName":"Blender","transport":"stdio","port":null,"gatedFlag":"--allow-python",
       "binaryFound":false,"binaryPath":"","appRunning":false,"enabled":false}]})");
  fake.reply("GET", "/ca/mcp/external", 200, R"({"workspace":"/home/me/proj","writtenConfigs":[],"servers":[
      {"key":"perplexity","displayName":"Perplexity","docsUrl":"","auth":{"kind":"api_key","env_var":"PERPLEXITY_API_KEY"},
       "authConfigured":false,"notes":"","launcherFound":true,"launcherPath":"/usr/bin/npx","enabled":false}]})");
  fake.reply("POST", "/ca/mcp/creative/set-enabled", 200, R"({"workspace":"/home/me/proj",
      "writtenConfigs":["/home/me/proj/.mcp.json"],"tools":[
      {"key":"blender","displayName":"Blender","transport":"stdio","port":null,"gatedFlag":"--allow-python",
       "binaryFound":false,"binaryPath":"","appRunning":false,"enabled":true}]})");
  fake.reply("GET", "/ca/mcp/creative/codex-snippet", 200, R"("[mcp_servers.blender]\ncommand = \"blender-mcp\"\n")");
  fake.reply("GET", "/ca/settings/credentials/fields", 200,
             R"([{"id":"provider.deepseek.api_key","displayName":"DeepSeek API key","ownerKind":"provider",
                  "ownerKey":"deepseek","envVar":"DEEPSEEK_API_KEY","secret":true,"scope":"global","docsUrl":"","notes":""}])");
  fake.reply("GET", "/ca/settings/credentials/status", 200,
             R"({"key":"provider.deepseek.api_key","source":"none","isSet":false,"updatedAt":null})");
  fake.reply("POST", "/ca/settings/credentials/set", 200,
             R"({"key":"provider.deepseek.api_key","source":"keychain","isSet":true,"updatedAt":1765443600})");
  fake.reply("GET", "/ca/settings/credentials/accounts", 200,
             R"([{"provider":"openai","externalLabel":null,"connectionKind":"vendor_cli_login","isLinked":false,
                  "linkedAt":null,"source":"none"}])");
  fake.reply("GET", "/ca/sync/status", 200,
             R"({"plan":{"account_connected":false,"local_schema":"3","replica_schema":"",
                 "category_counts":{"hub_database":3},"lock_held":false,"errors":[]},"lock":null})");
  fake.reply("GET", "/ca/settings/standing-policy", 200, R"({"confirm_wakes":true,"allow_auto_wake":false})");
  fake.reply("GET", "/ca/settings/agent-budgets", 200,
             R"([{"agent_id":"claude","limit_units":10.0,"spent_units":7.0,"paused":true,"updated_at":"t"}])");
  fake.reply("PATCH", "/ca/settings/orchestration", 200, kEffective);
  fake.reply("PATCH", "/ca/settings", 200, kEffective);
  fake.reply("POST", "/ca/settings/reset-field", 200, kEffective);
  fake.reply("PUT", "/ca/settings/default-session", 200, kEffective);
  fake.reply("POST", "/ca/settings/danger/purge-transcript", 200, "4");
  fake.reply("POST", "/ca/settings/danger/purge-workspace", 200, R"({"messages":1,"memories":2})");
  fake.reply("PATCH", "/ca/agents/display-name", 200, R"({"id":"claude","display_name":"Claude Code"})");
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_settings;
  using rp::dashboard::ca_overview_ops::Tone;
  using rp::dashboard::ca_overview_ops::test::FakeTransport;

  // ---- Every tab fills ------------------------------------------------------------------------
  FakeTransport fake;
  script_ok(fake);
  CaSettingsScreen screen(nullptr, &fake);
  auto* w = screen.settings_widget();
  w->resize(1400, 900);
  w->show();
  check(screen.descriptor().id == "ca-settings" && screen.descriptor().group == "Agents", "descriptor");
  check(w->nav()->count() == 11, "eleven tabs in the nav");
  check(screen.commands().size() == 12, "refresh plus one command per tab");

  screen.on_activated({"ca-settings", {{"workspace", kWorkspace}}});
  app.processEvents();
  check(w->store_label()->text().contains("/tmp/ca-test-home/data"), "store dir in the header");
  check(w->workspace_box()->count() == 1 && w->workspace_box()->itemData(0).toString() == kWorkspace,
        "saved workspaces listed");
  check(w->workspace_button()->isEnabled() && w->global_button()->isChecked(), "global scope by default");
  check(!w->banner()->isVisible(), "no banner when everything answers");
  check(w->audit_toggle()->text().contains("(2)"), "audit drawer counts the rows");
  w->set_audit_open(true);
  check(w->audit_table()->isVisible() && w->audit_table()->rowCount() == 2 &&
            w->audit_table()->item(0, 3)->text() == "default_session",
        "audit drawer lists newest first");

  auto* general = static_cast<GeneralTab*>(w->tab("general"));
  check(general->default_workspace_edit()->text() == kWorkspace, "general: default workspace");

  for (const auto& spec : settings_tabs()) {
    w->select_tab(spec.id);
    app.processEvents();
    check(w->current_tab() == spec.id, "select_tab " + spec.id);
    const auto* tab = w->tab(spec.id);
    check(tab && (tab->notice_text().empty() || tab->notice_tone() != Tone::kError),
          spec.id + ": loads without an error (" + (tab ? tab->notice_text() : std::string("?")) + ")");
  }

  auto* agents = static_cast<AgentsTab*>(w->tab("agents"));
  check(agents->agents_table()->rowCount() == 2, "agents: team table");
  check(agents->roles_table()->rowCount() == 1 && agents->role_box()->count() == 1, "agents: roles");
  check(agents->profiles_table()->rowCount() == 1, "agents: profiles");
  check(agents->harness_box("claude", "model") && agents->harness_box("claude", "effort") &&
            agents->harness_box("claude", "profile"),
        "agents: the claude harness card");
  check(agents->harness_box("claude", "profile") &&
            agents->harness_box("claude", "profile")->currentData().toString() == "work",
        "agents: the workspace profile is selected");

  auto* creative = static_cast<McpTab*>(w->tab("creative"));
  check(creative->table()->rowCount() == 1 && creative->table()->item(0, 0)->text() == "Blender", "creative table");
  check(static_cast<McpTab*>(w->tab("external_mcp"))->table()->rowCount() == 1, "external table");
  auto* credentials = static_cast<CredentialsTab*>(w->tab("credentials"));
  check(credentials->value_edit("provider.deepseek.api_key") != nullptr, "credentials: a field row");
  check(credentials->accounts_table()->rowCount() == 1, "credentials: accounts");
  check(credentials->source_pill("provider.deepseek.api_key")->text() == "Not Set", "credentials: Not Set");
  auto* sync = static_cast<SyncTab*>(w->tab("sync"));
  check(sync->counts_value()->text().contains("hub_database: 3"), "sync counts");
  auto* orch = static_cast<OrchestrationTab*>(w->tab("orchestration"));
  check(orch->confirm_wakes_box()->isChecked() && !orch->auto_wake_box()->isChecked(), "standing policy");
  check(!orch->toggle_box("confirm_new_enrollment")->isChecked(), "orchestration toggle value");
  check(orch->sandbox_button("strict")->isChecked(), "sandbox level");
  check(orch->budgets_table()->rowCount() == 1, "budgets");
  check(!orch->interval_spin()->isEnabled(), "interval off while auto-refresh is off");
  auto* diag = static_cast<DiagnosticsTab*>(w->tab("diagnostics"));
  check(diag->store_status_value()->text() == "LOADED", "diagnostics: store status");
  check(diag->payload_view()->toPlainText().contains("\"proj\"") &&
            !diag->payload_view()->toPlainText().contains("/home/me"),
        "diagnostics: redacted payload names only the basename");

  // ---- Writes send the Rust names ---------------------------------------------------------------
  w->select_tab("orchestration");
  app.processEvents();
  orch->toggle("confirm_broadcast");
  const auto* sent = fake.last("PATCH", "/ca/settings/orchestration");
  check(sent && sent->body == R"({"patch":{"confirm_broadcast":false},"workspace":null})",
        "orchestration toggle body (global scope)");
  // The tab shows what control reads back, not the write's reply (a global write in a
  // workspace view answers with the global snapshot).
  fake.reply("PATCH", "/ca/settings/orchestration", 200,
             R"({"schema_version":1,"orchestration":{"sandbox_strictness":"permissive","confirm_broadcast":false}})");
  orch->toggle("confirm_broadcast");
  check(orch->sandbox_button("strict")->isChecked() && !orch->sandbox_button("permissive")->isChecked(),
        "after a write the tab shows the GET, not the write's reply");
  check(orch->notice_text() == "Saved." && orch->notice_tone() == Tone::kOk, "a write that worked says Saved.");
  fake.reply("PATCH", "/ca/settings/orchestration", 200, kEffective);
  fake.reply("PUT", "/ca/settings/standing-policy/allow-auto-wake", 200, R"({"confirm_wakes":true,"allow_auto_wake":true})");
  const size_t policy_gets = fake.count("GET", "/ca/settings/standing-policy");
  orch->set_wake_flag(false, true);
  check(fake.count("GET", "/ca/settings/standing-policy") > policy_gets && !orch->auto_wake_box()->isChecked(),
        "a wake-policy write reads the policy back (control still says off)");
  orch->retention_edit()->setText("abc");
  const size_t puts = fake.count("PUT", "/ca/settings/retention-days");
  orch->save_retention_days();
  check(fake.count("PUT", "/ca/settings/retention-days") == puts && orch->notice_tone() == Tone::kError,
        "bad retention days are refused before sending");

  // Workspace scope: writes name the workspace; reset buttons appear for overrides.
  w->set_workspace_scope(true);
  app.processEvents();
  check(w->workspace_button()->isChecked(), "workspace scope selected");
  check(orch->reset_button("confirm_new_enrollment")->isVisible(), "reset shown for an override");
  check(!orch->reset_button("confirm_broadcast")->isVisible(), "no reset for an inherited value");
  orch->toggle("allow_metered_quota_probes");
  sent = fake.last("PATCH", "/ca/settings/orchestration");
  check(sent && field(sent->body, "workspace") == "null",
        "a global-only toggle writes the global scope even in workspace scope");
  orch->toggle("confirm_broadcast");
  sent = fake.last("PATCH", "/ca/settings/orchestration");
  check(sent && field(sent->body, "workspace") == kWorkspace, "a scoped toggle writes the workspace");
  check(orch->sandbox_button("strict")->property("pillTone").toString() == "ok" &&
            orch->sandbox_button("standard")->property("pillTone").toString() == "muted",
        "the selected sandbox level is the ok pill");
  orch->reset("sandbox_strictness");
  sent = fake.last("POST", "/ca/settings/reset-field");
  check(sent && field(sent->body, "workspace") == kWorkspace && field(sent->body, "field") == "sandbox_strictness",
        "reset-field names the workspace and field");

  w->select_tab("workspace");
  app.processEvents();
  auto* ws_tab = static_cast<WorkspaceTab*>(w->tab("workspace"));
  check(ws_tab->pill()->isVisible() && ws_tab->pill()->text() == "Workspace Override", "workspace pill");
  ws_tab->session_edit()->setText("s-9");
  ws_tab->save();
  sent = fake.last("PUT", "/ca/settings/default-session");
  check(sent && sent->body == R"({"session":"s-9","workspace":"/home/me/proj"})", "default session body");
  w->set_workspace_scope(false);
  app.processEvents();

  w->select_tab("agents");
  app.processEvents();
  agents->agents_table()->selectRow(0);
  agents->display_name_edit()->setText("Grok");
  const size_t patches = fake.count("PATCH", "/ca/agents/display-name");
  agents->rename_selected();
  check(fake.count("PATCH", "/ca/agents/display-name") == patches &&
            agents->notice_text().find("already in use by @grok") != std::string::npos,
        "a taken display name is refused in place");
  agents->display_name_edit()->setText("Claude Code");
  agents->rename_selected();
  sent = fake.last("PATCH", "/ca/agents/display-name");
  check(sent && sent->body == R"({"agent_id":"claude","display_name":"Claude Code"})", "rename body");

  w->select_tab("creative");
  app.processEvents();
  creative->table()->item(0, 4)->setCheckState(Qt::Checked);
  app.processEvents();  // the toggle goes out on the next turn of the loop
  sent = fake.last("POST", "/ca/mcp/creative/set-enabled");
  check(sent && sent->body == R"({"enabled":true,"key":"blender","workspace":"/home/me/proj"})", "set-enabled body");
  check(creative->written_notice()->isVisible() && creative->written_notice()->text().contains(".mcp.json"),
        "written configs shown");
  fake.reply("POST", "/ca/mcp/creative/set-enabled", 500, R"({"error":"could not write .mcp.json"})");
  creative->table()->item(0, 4)->setCheckState(Qt::Unchecked);
  app.processEvents();
  check(creative->notice_text().find("could not write .mcp.json") != std::string::npos &&
            creative->notice_tone() == Tone::kError,
        "a refused toggle keeps control's error in view (" + creative->notice_text() + ")");
  creative->copy_codex_snippet();
  check(creative->snippet_view()->toPlainText().contains("[mcp_servers.blender]"), "codex snippet shown");

  // ---- Credentials are write-only -------------------------------------------------------------
  w->select_tab("credentials");
  app.processEvents();
  const QString secret = QStringLiteral("sk-test-NOT-A-REAL-KEY-7781");
  QLineEdit* box = credentials->value_edit("provider.deepseek.api_key");
  check(box->echoMode() == QLineEdit::Password, "credential box is a password box");
  box->setText(secret);
  check(credentials->save_button("provider.deepseek.api_key")->isEnabled(), "save enabled once typed");
  check(!shown_anywhere(w, secret), "a typed value is shown nowhere");
  credentials->set_credential("provider.deepseek.api_key");
  sent = fake.last("POST", "/ca/settings/credentials/set");
  check(sent && field(sent->body, "field_id") == "provider.deepseek.api_key" &&
            field(sent->body, "value") == secret.toStdString(),
        "set sends field_id and value");
  int carrying = 0;
  for (const auto& s : fake.sent) carrying += (s.body.find(secret.toStdString()) != std::string::npos ||
                                               s.path.find(secret.toStdString()) != std::string::npos)
                                                  ? 1
                                                  : 0;
  check(carrying == 1, "the value is in exactly one request");
  check(box->text().isEmpty(), "the box is emptied once control has the value");
  check(credentials->source_pill("provider.deepseek.api_key")->text() == "Keychain", "source pill updated");
  check(!shown_anywhere(w, secret), "the value is shown nowhere after saving");

  // A refused set keeps the box (so it can be retried) but still never shows the value.
  fake.reply("POST", "/ca/settings/credentials/set", 500, R"({"error":"secret store unavailable: worker keyring exited"})");
  box->setText(secret);
  credentials->set_credential("provider.deepseek.api_key");
  check(box->echoMode() == QLineEdit::Password && box->text() == secret, "a failed set keeps the box");
  check(!shown_anywhere(w, secret), "a failed set shows the value nowhere");
  check(shown_anywhere(w, QStringLiteral("secret store unavailable")), "a failed set shows control's error");
  box->clear();

  // ---- Danger: typed confirmation ----------------------------------------------------------------
  w->select_tab("danger");
  app.processEvents();
  auto* danger = static_cast<DangerTab*>(w->tab("danger"));
  const size_t purges = fake.count("POST", "/ca/settings/danger/");
  check(danger->action_button("purge_transcript")->isEnabled(), "purge enabled with a workspace");
  check(!danger->confirm_box("purge_transcript")->isVisible(), "no confirm box before the click");
  danger->start_confirm("purge_transcript");
  check(danger->confirm_box("purge_transcript")->isVisible(), "confirm box opens");
  check(!danger->confirm_button("purge_transcript")->isEnabled() &&
            danger->confirm_button("purge_transcript")->property("pillTone").toString() == "muted",
        "confirm starts disabled and muted");
  danger->confirm_edit("purge_transcript")->setText("Proj");
  check(!danger->confirm_button("purge_transcript")->isEnabled(), "wrong case keeps it disabled");
  danger->confirm();
  check(fake.count("POST", "/ca/settings/danger/") == purges, "a wrong name sends nothing");
  danger->cancel_confirm();
  check(fake.count("POST", "/ca/settings/danger/") == purges && danger->confirming().empty(),
        "cancel sends nothing");
  danger->start_confirm("purge_transcript");
  check(danger->confirm_edit("purge_transcript")->text().isEmpty(), "the typed text does not survive a cancel");
  danger->confirm_edit("purge_transcript")->setText(" proj ");
  check(danger->confirm_button("purge_transcript")->isEnabled() &&
            danger->confirm_button("purge_transcript")->property("pillTone").toString() == "error",
        "the workspace name enables confirm (red)");
  danger->confirm();
  sent = fake.last("POST", "/ca/settings/danger/purge-transcript");
  check(sent && sent->body == R"({"workspace":"/home/me/proj"})", "purge body");
  check(danger->result_label()->text() == "Purged 4 transcript messages for proj.", "purge result");
  danger->start_confirm("purge_data");
  danger->confirm_edit("purge_data")->setText("proj");
  danger->confirm();
  check(danger->result_label()->text() == "Purged 1 transcript message and 2 memories for proj.", "purge data result");

  // Without a workspace there is nothing to purge.
  w->set_workspace("");
  app.processEvents();
  check(!danger->action_button("purge_transcript")->isEnabled(), "no workspace: purges disabled");
  check(!w->workspace_button()->isEnabled(), "no workspace: no workspace scope");
  w->set_workspace(kWorkspace);
  app.processEvents();

  // ---- A partner account: the server's 403 text --------------------------------------------------
  {
    FakeTransport partner;
    const char* refusal = R"({"error": "overseer role required"})";
    for (const char* path :
         {"/ca/settings/effective", "/ca/settings/load-status", "/ca/settings/audit-events", "/ca/settings/profiles",
          "/ca/settings/harnesses", "/ca/settings/harness-models", "/ca/settings/credentials/fields",
          "/ca/settings/credentials/accounts", "/ca/settings/standing-policy", "/ca/settings/agent-budgets",
          "/ca/mcp/creative", "/ca/mcp/external"}) {
      partner.reply("GET", path, 403, refusal);
    }
    partner.reply("GET", "/ca/agents/data-dir", 200, R"("/tmp/ca-test-home/data")");
    partner.reply("GET", "/ca/workspaces", 200, "[]");
    partner.reply("GET", "/ca/agents", 200, "[]");
    partner.reply("GET", "/ca/roles", 200, "[]");
    partner.reply("GET", "/ca/sync/status", 200, R"({"plan":{},"lock":null})");
    CaSettingsWidget pw(nullptr, &partner);
    pw.resize(1200, 800);
    pw.show();
    pw.set_workspace(kWorkspace);
    pw.set_active(true);
    app.processEvents();
    check(pw.banner()->isVisible() && pw.banner()->text().contains("overseer role required") &&
              pw.banner()->text().contains("403"),
          "partner: the banner carries the server's 403 text");
    for (const auto& spec : settings_tabs()) {
      if (spec.id == "sync") continue;  // sync status is readable by any account
      pw.select_tab(spec.id);
      app.processEvents();
      const auto* tab = pw.tab(spec.id);
      check(tab->notice_tone() == Tone::kError && tab->notice_text().find("overseer role required") != std::string::npos,
            "partner: " + spec.id + " shows the 403 in place (" + tab->notice_text() + ")");
    }
    check(pw.audit_toggle()->text().contains("(0)"), "partner: no audit rows");
  }

  // ---- No API client: says so, sends nothing ----------------------------------------------------
  {
    CaSettingsWidget lone;
    lone.set_active(true);
    app.processEvents();
    check(lone.tab("general")->notice_text().find("no API client") != std::string::npos,
          "no client: the tab says why it is empty (" + lone.tab("general")->notice_text() + ")");
  }

  // ---- Themes ------------------------------------------------------------------------------------
  for (const char* theme : {"velvet", "obsidian", "parchment"}) {
    QWidget frame;
    frame.setProperty("theme_id", QString::fromLatin1(theme));
    frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
    FakeTransport themed;
    script_ok(themed);
    auto* tw = new CaSettingsWidget(&frame, &themed);
    frame.resize(1400, 900);
    tw->resize(1400, 900);
    frame.show();
    tw->set_workspace(kWorkspace);
    tw->set_active(true);
    for (const auto& spec : settings_tabs()) {
      tw->select_tab(spec.id);
      app.processEvents();
      const QImage img = tw->grab().toImage();
      check(!img.isNull() && img.width() >= 1000, std::string(theme) + ": " + spec.id + " draws");
    }
  }

  if (g_failures) {
    std::cerr << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "ca_settings_gui_smoke_test: all checks passed\n";
  return 0;
}
