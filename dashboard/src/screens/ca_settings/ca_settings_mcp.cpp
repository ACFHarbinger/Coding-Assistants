// ca-settings Creative Tools and External MCP tabs (CreativeToolsTab.tsx, ExternalMcpTab.tsx)
// over /ca/mcp/creative and /ca/mcp/external. Both are per workspace: without one the tab says
// so and sends nothing. The status parsers are ca-ops' (ca_ops_core.hpp).

#include <QClipboard>
#include <QGuiApplication>
#include <QTimer>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::cell;
using ca_overview_ops::fit_columns;
using ca_overview_ops::make_table;
using ca_overview_ops::set_item_tone;
using ca_overview_ops::set_label_tone;

namespace {

constexpr int kEnabledColumn = 4;

QTableWidgetItem* enabled_item(bool enabled) {
  auto* item = new QTableWidgetItem(enabled ? QStringLiteral("enabled") : QStringLiteral("off"));
  item->setFlags(Qt::ItemIsEnabled | Qt::ItemIsSelectable | Qt::ItemIsUserCheckable);
  item->setCheckState(enabled ? Qt::Checked : Qt::Unchecked);
  item->setToolTip(QStringLiteral("Tick to write this server into the workspace's MCP configs."));
  return item;
}

}  // namespace

McpTab::McpTab(const std::string& family, CaTransport* transport, QWidget* parent)
    : SettingsTabBase(transport, parent), family_(family) {
  QWidget* pw = page_widget();
  const bool creative = family_ == "creative";
  QVBoxLayout* card = nullptr;
  page()->addWidget(make_card(pw, creative ? QStringLiteral("Creative tools MCP bridges")
                                           : QStringLiteral("External MCP servers"),
                              &card));
  workspace_label_ = muted_label(pw, QString());
  workspace_label_->setObjectName("caSettingsMcpWorkspace");
  card->addWidget(workspace_label_);

  auto* actions = new QHBoxLayout();
  actions->addStretch(1);
  reapply_ = new QPushButton(QStringLiteral("Re-apply to configs"), pw);
  reapply_->setObjectName("caSettingsMcpReapply");
  connect(reapply_, &QPushButton::clicked, this, [this] { reapply(); });
  actions->addWidget(reapply_);
  if (creative) {
    snippet_btn_ = new QPushButton(QStringLiteral("Copy Codex snippet"), pw);
    snippet_btn_->setObjectName("caSettingsCodexSnippet");
    connect(snippet_btn_, &QPushButton::clicked, this, [this] { copy_codex_snippet(); });
    actions->addWidget(snippet_btn_);
  }
  card->addLayout(actions);

  written_ = new QLabel(pw);
  written_->setObjectName("caSettingsMcpWritten");
  written_->setWordWrap(true);
  written_->hide();
  card->addWidget(written_);

  table_ = creative
               ? make_table(pw, {QStringLiteral("Tool"), QStringLiteral("Transport"), QStringLiteral("Bridge"),
                                 QStringLiteral("App"), QStringLiteral("Enabled"), QStringLiteral("Gated flag"),
                                 QStringLiteral("Bridge binary")},
                            "caSettingsCreativeTable")
               : make_table(pw, {QStringLiteral("Server"), QStringLiteral("Launcher"), QStringLiteral("Auth"),
                                 QStringLiteral("Sign-in hint"), QStringLiteral("Enabled"), QStringLiteral("Docs")},
                            "caSettingsExternalTable");
  table_->setTextElideMode(Qt::ElideMiddle);
  connect(table_, &QTableWidget::itemChanged, this, [this](QTableWidgetItem* item) {
    if (filling_ || item->column() != kEnabledColumn) return;
    // Later: the reply refills the table, and this item must outlive its own signal.
    const int row = item->row();
    const bool checked = item->checkState() == Qt::Checked;
    QTimer::singleShot(0, this, [this, row, checked] { set_enabled(row, checked); });
  });
  card->addWidget(table_);
  card->addWidget(muted_label(pw, creative
      ? QStringLiteral("Script execution in a bridge needs its gated flag, which is off by default for safety. "
                       "Enabling writes the bridge into the workspace's Claude, Gemini and opencode MCP configs.")
      : QStringLiteral("The registry never writes secrets into workspace files; the auth column is an advisory "
                       "hint from the app's environment.")));
  if (creative) {
    snippet_ = new QPlainTextEdit(pw);
    snippet_->setObjectName("caSettingsCodexSnippetView");
    snippet_->setReadOnly(true);
    snippet_->setPlaceholderText(QStringLiteral("The Codex TOML snippet appears here after Copy Codex snippet."));
    snippet_->setMaximumHeight(140);
    snippet_->hide();  // no empty pane until there is a snippet
    card->addWidget(snippet_);
  }
  page()->addStretch(1);
}

void McpTab::refresh() {
  ++generation_;
  set_notice({});
  written_->hide();
  const bool have = !scope_.root.empty();
  reapply_->setEnabled(have);
  if (snippet_btn_) snippet_btn_->setEnabled(have);
  table_->setVisible(have);
  if (!have) {
    workspace_label_->setText(family_ == "creative"
                                  ? QStringLiteral("Choose a workspace at the top to configure its creative tools "
                                                   "MCP bridges.")
                                  : QStringLiteral("Choose a workspace at the top to configure its external MCP "
                                                   "servers."));
    return;
  }
  workspace_label_->setText(
      family_ == "creative"
          ? QStringLiteral("Expose local creative software (Blender, Krita, Godot, Aseprite, Unreal, Unity, "
                           "OpenToonz, Ableton Live, CLIP STUDIO PAINT) and the Inkscape, FFmpeg, Colab "
                           "and ComfyUI helpers to coding agents in %1.")
                .arg(qs(shorten_path(scope_.root, 48)))
          : QStringLiteral("Shared external MCP servers (Perplexity and others) for coding agents in %1.")
                .arg(qs(shorten_path(scope_.root, 48))));
  const std::string path = family_ == "creative" ? ca_overview_ops::creative_tools_path(scope_.root)
                                                 : ca_overview_ops::external_mcp_path(scope_.root);
  load(path, family_ == "creative" ? "Creative tools" : "External MCP servers",
       [this](const std::string& body) { show_status(body, false); });
}

void McpTab::show_status(const std::string& body, bool reapply_notice) {
  std::vector<std::string> written;
  if (family_ == "creative") {
    ca_overview_ops::CreativeToolsStatus status;
    if (!ca_overview_ops::parse_creative_tools(body, status)) {
      set_notice("Creative tools: control sent a reply this screen cannot read.", Tone::kError);
      return;
    }
    show_creative(status);
    written = status.written_configs;
  } else {
    ca_overview_ops::ExternalMcpStatus status;
    if (!ca_overview_ops::parse_external_mcp(body, status)) {
      set_notice("External MCP servers: control sent a reply this screen cannot read.", Tone::kError);
      return;
    }
    show_external(status);
    written = status.written_configs;
  }
  const std::string notice = written_configs_notice(written, reapply_notice);
  written_->setText(qs(notice));
  written_->setVisible(!notice.empty());
  set_label_tone(written_, Tone::kOk);
}

void McpTab::show_creative(const ca_overview_ops::CreativeToolsStatus& status) {
  filling_ = true;
  keys_.clear();
  table_->setRowCount(static_cast<int>(status.tools.size()));
  for (size_t i = 0; i < status.tools.size(); ++i) {
    const auto& t = status.tools[i];
    const int r = static_cast<int>(i);
    keys_.push_back(t.key);
    table_->setItem(r, 0, cell(t.display_name));
    table_->setItem(r, 1, cell(t.transport + (t.port ? ":" + std::to_string(*t.port) : "")));
    auto* bridge = cell(t.binary_found ? "installed" : "binary missing");
    set_item_tone(bridge, this, t.binary_found ? Tone::kOk : Tone::kWarn);
    table_->setItem(r, 2, bridge);
    auto* app = cell(t.app_running ? "running" : "idle");
    set_item_tone(app, this, t.app_running ? Tone::kOk : Tone::kMuted);
    table_->setItem(r, 3, app);
    table_->setItem(r, kEnabledColumn, enabled_item(t.enabled));
    table_->setItem(r, 5, cell(t.gated_flag.empty() ? "-" : t.gated_flag));
    table_->setItem(r, 6, cell(t.binary_path.empty() ? "not found on PATH or in the app directory" : t.binary_path));
  }
  fit_columns(table_, 240);
  fit_rows(table_, 12);
  filling_ = false;
}

void McpTab::show_external(const ca_overview_ops::ExternalMcpStatus& status) {
  filling_ = true;
  keys_.clear();
  table_->setRowCount(static_cast<int>(status.servers.size()));
  for (size_t i = 0; i < status.servers.size(); ++i) {
    const auto& s = status.servers[i];
    const int r = static_cast<int>(i);
    keys_.push_back(s.key);
    auto* name = cell(s.display_name);
    if (!s.notes.empty()) name->setToolTip(qs(s.display_name + ": " + s.notes));
    table_->setItem(r, 0, name);
    auto* launcher = cell(s.launcher_found ? (s.launcher_path.empty() ? "installed" : s.launcher_path)
                                           : "missing in the app's PATH");
    set_item_tone(launcher, this, s.launcher_found ? Tone::kOk : Tone::kWarn);
    table_->setItem(r, 1, launcher);
    auto* auth = cell(ca_overview_ops::external_auth_text(s));
    set_item_tone(auth, this,
                  !s.auth_configured ? Tone::kNormal : *s.auth_configured ? Tone::kOk : Tone::kWarn);
    table_->setItem(r, 2, auth);
    const std::string hint = ca_overview_ops::external_auth_hint(s);
    table_->setItem(r, 3, cell(hint.empty() ? "-" : hint));
    table_->setItem(r, kEnabledColumn, enabled_item(s.enabled));
    table_->setItem(r, 5, cell(s.docs_url.empty() ? "-" : s.docs_url));
  }
  fit_columns(table_, 220);
  fit_rows(table_, 10);
  filling_ = false;
}

void McpTab::set_enabled(int row, bool enabled) {
  if (row < 0 || row >= static_cast<int>(keys_.size()) || scope_.root.empty()) return;
  const std::string key = keys_[static_cast<size_t>(row)];
  const Request request = mcp_set_enabled(family_, scope_.root, key, enabled);
  transport_->send(request.verb, request.path, request.body,
                   [this, key, enabled](const CaReply& reply) {
                     if (!reply.ok()) {
                       refresh();  // put the box back as control has it (this clears the notice)
                       fail(reply, (enabled ? "Enabling " : "Disabling ") + key);
                       return;
                     }
                     set_notice({});
                     show_status(reply.body, false);
                     emit changed();
                   });
}

void McpTab::reapply() {
  if (scope_.root.empty()) return;
  write(mcp_reapply(family_, scope_.root), "Re-applying the MCP configs",
        [this](const std::string& body) { show_status(body, true); });
}

void McpTab::copy_codex_snippet() {
  if (scope_.root.empty() || !snippet_) return;
  transport_->send("GET", codex_snippet_path(scope_.root), {}, [this](const CaReply& reply) {
    if (!reply.ok()) {
      fail(reply, "The Codex snippet");
      return;
    }
    std::string snippet;
    parse_json_string(reply.body, snippet);
    if (snippet.find_first_not_of(" \t\r\n") == std::string::npos) {
      snippet_->clear();
      snippet_->hide();
      set_notice("No creative tools are currently enabled for this workspace.", Tone::kError);
      return;
    }
    snippet_->setPlainText(qs(snippet));
    snippet_->show();
    if (auto* clipboard = QGuiApplication::clipboard()) clipboard->setText(qs(snippet));
    set_notice("Copied the Codex TOML snippet to the clipboard.", Tone::kOk);
  });
}

}  // namespace rp::dashboard::ca_settings
