// ca-ops Tools tab: creative-tool bridges, external MCP servers and the MCP client, over
// lane P10's /ca/mcp routes (ca_ops_core.hpp). A control without them answers 404 "not found"
// (no such route) and each section says "not available from control yet"; one without the
// Claude Channel registry answers 501 and each section says "not ready in control yet". Both
// are shown muted. A 404 with any other text (an unknown or disabled server key) shows the
// server's text as an error. An empty or relative workspace empties every section.

#include <QHBoxLayout>
#include <QScrollArea>
#include <QSplitter>
#include <QVBoxLayout>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

namespace {

void set_section_notice(QLabel* label, const std::string& text, Tone tone) {
  label->setText(qs(text));
  set_label_tone(label, tone);
}

std::string yes_no(bool value) { return value ? "yes" : "no"; }

}  // namespace

OpsToolsTab::OpsToolsTab(CaTransport* transport, QWidget* parent) : OpsTabBase(transport, parent) {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto* page = new QWidget(scroll);
  auto* layout = new QVBoxLayout(page);

  auto* ws_row = new QHBoxLayout();
  ws_row->addWidget(new QLabel(QStringLiteral("Workspace:"), page));
  workspace_edit_ = new QLineEdit(page);
  workspace_edit_->setObjectName("caOpsToolsWorkspace");
  workspace_edit_->setPlaceholderText(QStringLiteral("Absolute workspace path"));
  connect(workspace_edit_, &QLineEdit::returnPressed, this, [this] { load(); });
  ws_row->addWidget(workspace_edit_, 1);
  auto* load_btn = new QPushButton(QStringLiteral("Load"), page);
  load_btn->setObjectName("caOpsToolsLoad");
  connect(load_btn, &QPushButton::clicked, this, [this] { load(); });
  ws_row->addWidget(load_btn);
  layout->addLayout(ws_row);
  notice_->setParent(page);
  layout->addWidget(notice_);
  notice_->hide();

  QVBoxLayout* creative_layout = nullptr;
  auto* creative_card = make_card(page, QStringLiteral("Creative tools"), &creative_layout);
  creative_notice_ = muted_label(creative_card, QStringLiteral(
      "MCP bridges to creative apps, enabled per workspace in Settings."));
  creative_notice_->setObjectName("caOpsCreativeNotice");
  creative_layout->addWidget(creative_notice_);
  creative_table_ = make_table(creative_card,
                               {QStringLiteral("Tool"), QStringLiteral("Transport"), QStringLiteral("Bridge"),
                                QStringLiteral("App running"), QStringLiteral("Enabled"),
                                QStringLiteral("Gated flag")},
                               "caOpsCreative");
  creative_table_->setTextElideMode(Qt::ElideMiddle);  // paths keep both ends; the tooltip has it all
  creative_layout->addWidget(creative_table_);
  layout->addWidget(creative_card);

  QVBoxLayout* external_layout = nullptr;
  auto* external_card = make_card(page, QStringLiteral("External MCP servers"), &external_layout);
  external_notice_ = muted_label(external_card, QStringLiteral(
      "Third-party MCP servers this workspace can enable. Secrets are never shown."));
  external_notice_->setObjectName("caOpsExternalNotice");
  external_layout->addWidget(external_notice_);
  external_table_ = make_table(external_card,
                               {QStringLiteral("Server"), QStringLiteral("Auth"), QStringLiteral("Sign-in hint"),
                                QStringLiteral("Launcher"), QStringLiteral("Enabled"), QStringLiteral("Notes")},
                               "caOpsExternal");
  external_table_->setTextElideMode(Qt::ElideMiddle);  // paths keep both ends; the tooltip has it all
  external_layout->addWidget(external_table_);
  layout->addWidget(external_card);

  QVBoxLayout* client_layout = nullptr;
  auto* client_card = make_card(page, QStringLiteral("MCP client"), &client_layout);
  client_notice_ = muted_label(client_card, QStringLiteral(
      "Call a tool of an enabled server. Running a tool starts its server process, so it needs "
      "the overseer; each call is audited without its arguments."));
  client_notice_->setObjectName("caOpsClientNotice");
  client_layout->addWidget(client_notice_);
  auto* pick = new QHBoxLayout();
  pick->addWidget(new QLabel(QStringLiteral("Server:"), client_card));
  server_box_ = new QComboBox(client_card);
  server_box_->setObjectName("caOpsMcpServer");
  server_box_->setMinimumContentsLength(18);
  server_box_->setSizeAdjustPolicy(QComboBox::AdjustToContents);  // "Perplexity (API) (external)"
  connect(server_box_, QOverload<int>::of(&QComboBox::activated), this, [this](int) { load_tools(); });
  pick->addWidget(server_box_);
  pick->addWidget(new QLabel(QStringLiteral("Tool:"), client_card));
  tool_box_ = new QComboBox(client_card);
  tool_box_->setObjectName("caOpsMcpTool");
  tool_box_->setMinimumContentsLength(18);
  tool_box_->setSizeAdjustPolicy(QComboBox::AdjustToContents);
  connect(tool_box_, QOverload<int>::of(&QComboBox::activated), this, [this](int i) { select_tool(i); });
  pick->addWidget(tool_box_);
  pick->addStretch(1);
  run_btn_ = new QPushButton(QStringLiteral("Run tool"), client_card);
  run_btn_->setObjectName("caOpsMcpRun");
  run_btn_->setEnabled(false);
  connect(run_btn_, &QPushButton::clicked, this, [this] { run_tool(); });
  pick->addWidget(run_btn_);
  client_layout->addLayout(pick);
  tool_description_ = muted_label(client_card, QString());
  client_layout->addWidget(tool_description_);
  auto* split = new QSplitter(Qt::Horizontal, client_card);
  args_edit_ = new QPlainTextEdit(split);
  args_edit_->setObjectName("caOpsMcpArguments");
  args_edit_->setPlaceholderText(QStringLiteral("Arguments: a JSON object"));
  result_view_ = new QPlainTextEdit(split);
  result_view_->setObjectName("caOpsMcpResult");
  result_view_->setReadOnly(true);
  result_view_->setPlaceholderText(QStringLiteral("The tool's text result appears here."));
  split->addWidget(args_edit_);
  split->addWidget(result_view_);
  split->setMinimumHeight(160);
  client_layout->addWidget(split, 1);
  layout->addWidget(client_card, 1);

  scroll->setWidget(page);
  outer->addWidget(scroll);
}

void OpsToolsTab::refresh() {
  if (!workspace_edit_->text().trimmed().isEmpty()) {
    load();
    return;
  }
  transport_->send("GET", "/ca/workspaces", {}, [this](const CaReply& reply) {
    json_util::JsonValue root;
    if (reply.ok() && parse_json(reply.body, root) && root.is_array() && !root.as_array()->empty()) {
      const std::string path = str_at(root.as_array()->front(), "path");
      if (!path.empty() && workspace_edit_->text().trimmed().isEmpty()) workspace_edit_->setText(qs(path));
    }
    load();
  });
}

void OpsToolsTab::load() {
  const std::string workspace = workspace_edit_->text().trimmed().toStdString();
  const int generation = ++load_generation_;
  ++tools_generation_;  // a tools/list or tools/call still in flight belongs to the previous load
  if (workspace.empty() || workspace.front() != '/') {
    clear_sections();
    set_notice("Enter the absolute path of a workspace to see its tools.", Tone::kWarn);
    return;
  }
  set_notice({});

  set_section_notice(creative_notice_, "Loading creative tools...", Tone::kMuted);
  transport_->send("GET", creative_tools_path(workspace), {}, [this, generation](const CaReply& reply) {
    if (generation != load_generation_) return;
    CreativeToolsStatus status;
    if (!reply.ok() || !parse_creative_tools(reply.body, status)) {
      creative_table_->setRowCount(0);
      set_section_notice(creative_notice_,
                         reply.ok() ? std::string("Creative tools sent a reply this screen cannot read.")
                                    : describe_failure(reply, "Creative tools"),
                         is_not_available(reply) ? Tone::kMuted : Tone::kError);
      return;
    }
    creative_table_->setRowCount(static_cast<int>(status.tools.size()));
    int enabled = 0;
    for (int row = 0; row < static_cast<int>(status.tools.size()); ++row) {
      const auto& t = status.tools[static_cast<size_t>(row)];
      enabled += t.enabled ? 1 : 0;
      creative_table_->setItem(row, 0, cell(t.display_name));
      creative_table_->setItem(row, 1, cell(t.transport + (t.port ? ":" + std::to_string(*t.port) : "")));
      auto* bridge = cell(t.binary_found ? (t.binary_path.empty() ? "found" : t.binary_path) : "missing");
      bridge->setToolTip(bridge->text());
      set_item_tone(bridge, this, t.binary_found ? Tone::kOk : Tone::kError);
      creative_table_->setItem(row, 2, bridge);
      creative_table_->setItem(row, 3, cell(yes_no(t.app_running)));
      auto* on = cell(yes_no(t.enabled));
      set_item_tone(on, this, t.enabled ? Tone::kOk : Tone::kMuted);
      creative_table_->setItem(row, 4, on);
      creative_table_->setItem(row, 5, cell(t.gated_flag.empty() ? "-" : t.gated_flag));
    }
    fit_columns(creative_table_, 420);
    fit_table_rows(creative_table_, 10);
    set_section_notice(creative_notice_,
                       std::to_string(status.tools.size()) + " bridges, " + std::to_string(enabled) +
                           " enabled for " + status.workspace + ".",
                       Tone::kMuted);
  });

  set_section_notice(external_notice_, "Loading external MCP servers...", Tone::kMuted);
  transport_->send("GET", external_mcp_path(workspace), {}, [this, generation](const CaReply& reply) {
    if (generation != load_generation_) return;
    ExternalMcpStatus status;
    if (!reply.ok() || !parse_external_mcp(reply.body, status)) {
      external_table_->setRowCount(0);
      set_section_notice(external_notice_,
                         reply.ok() ? std::string("External MCP sent a reply this screen cannot read.")
                                    : describe_failure(reply, "External MCP"),
                         is_not_available(reply) ? Tone::kMuted : Tone::kError);
      return;
    }
    external_table_->setRowCount(static_cast<int>(status.servers.size()));
    for (int row = 0; row < static_cast<int>(status.servers.size()); ++row) {
      const auto& s = status.servers[static_cast<size_t>(row)];
      auto* name = cell(s.display_name);
      name->setToolTip(qs(s.docs_url));
      external_table_->setItem(row, 0, name);
      external_table_->setItem(row, 1, cell(external_auth_text(s)));
      const std::string hint = external_auth_hint(s);
      auto* hint_cell = cell(hint.empty() ? "-" : hint);
      hint_cell->setToolTip(hint_cell->text());
      external_table_->setItem(row, 2, hint_cell);
      const bool remote = !s.remote_url.empty();
      auto* launcher = cell(remote ? "remote (hosted)"
                                   : (s.launcher_found ? (s.launcher_path.empty() ? "found" : s.launcher_path)
                                                       : "not on PATH"));
      launcher->setToolTip(remote ? qs(s.remote_url) : launcher->text());
      set_item_tone(launcher, this, remote ? Tone::kMuted : (s.launcher_found ? Tone::kOk : Tone::kWarn));
      external_table_->setItem(row, 3, launcher);
      auto* on = cell(yes_no(s.enabled));
      set_item_tone(on, this, s.enabled ? Tone::kOk : Tone::kMuted);
      external_table_->setItem(row, 4, on);
      auto* notes = cell(s.notes);
      notes->setToolTip(notes->text());
      external_table_->setItem(row, 5, notes);
    }
    fit_columns(external_table_);
    fit_table_rows(external_table_, 10);
    set_section_notice(external_notice_, std::to_string(status.servers.size()) + " servers.", Tone::kMuted);
  });

  set_section_notice(client_notice_, "Loading enabled MCP servers...", Tone::kMuted);
  transport_->send("GET", mcp_servers_path(workspace), {}, [this, generation](const CaReply& reply) {
    if (generation != load_generation_) return;
    std::vector<McpServer> servers;
    if (!reply.ok() || !parse_mcp_servers(reply.body, servers)) {
      servers_.clear();
      server_box_->clear();
      tool_box_->clear();
      run_btn_->setEnabled(false);
      set_section_notice(client_notice_,
                         reply.ok() ? std::string("The MCP client sent a reply this screen cannot read.")
                                    : describe_failure(reply, "The MCP client"),
                         is_not_available(reply) ? Tone::kMuted : Tone::kError);
      return;
    }
    servers_ = std::move(servers);
    server_box_->clear();
    for (const auto& s : servers_) server_box_->addItem(qs(s.display_name + " (" + s.kind + ")"), qs(s.key));
    if (servers_.empty()) {
      tool_box_->clear();
      run_btn_->setEnabled(false);
      set_section_notice(client_notice_,
                         "No MCP server is enabled for this workspace. Enable external MCP servers or "
                         "creative tools in Settings to call their tools here.",
                         Tone::kMuted);
      return;
    }
    set_section_notice(client_notice_, std::to_string(servers_.size()) + " enabled servers.", Tone::kMuted);
    load_tools();
  });
}

void OpsToolsTab::load_tools() {
  const std::string workspace = workspace_edit_->text().trimmed().toStdString();
  const std::string key = server_box_->currentData().toString().toStdString();
  if (key.empty()) return;
  const int generation = ++tools_generation_;
  tool_box_->clear();
  run_btn_->setEnabled(false);
  result_view_->clear();
  transport_->send("GET", mcp_tools_path(workspace, key), {}, [this, generation, key](const CaReply& reply) {
    if (generation != tools_generation_) return;
    std::vector<McpTool> tools;
    if (!reply.ok() || !parse_mcp_tools(reply.body, tools)) {
      tools_.clear();
      select_tool(-1);  // no description or arguments of the previous server's tool
      set_section_notice(client_notice_,
                         reply.ok() ? std::string("tools/list sent a reply this screen cannot read.")
                                    : describe_failure(reply, "tools/list for " + key),
                         is_not_available(reply) ? Tone::kMuted : Tone::kError);
      return;
    }
    tools_ = std::move(tools);
    for (const auto& t : tools_) tool_box_->addItem(qs(t.name), qs(t.name));
    set_section_notice(client_notice_, key + ": " + std::to_string(tools_.size()) + " tools.", Tone::kMuted);
    select_tool(tools_.empty() ? -1 : 0);
  });
}

void OpsToolsTab::clear_sections() {
  creative_table_->setRowCount(0);
  external_table_->setRowCount(0);
  servers_.clear();
  tools_.clear();
  server_box_->clear();
  tool_box_->clear();
  tool_description_->clear();
  args_edit_->clear();
  result_view_->clear();
  run_btn_->setEnabled(false);
  set_section_notice(creative_notice_, "No workspace: creative tools are listed per workspace.", Tone::kMuted);
  set_section_notice(external_notice_, "No workspace: external MCP servers are listed per workspace.",
                     Tone::kMuted);
  set_section_notice(client_notice_, "No workspace: pick one to call its MCP servers' tools.", Tone::kMuted);
}

void OpsToolsTab::select_tool(int index) {
  if (index < 0 || index >= static_cast<int>(tools_.size())) {
    tool_description_->clear();
    args_edit_->clear();
    run_btn_->setEnabled(false);
    return;
  }
  const auto& tool = tools_[static_cast<size_t>(index)];
  tool_description_->setText(qs(tool.description));
  args_edit_->setPlainText(qs(arguments_template(tool.input_schema_json)));
  result_view_->clear();
  run_btn_->setEnabled(true);
}

void OpsToolsTab::run_tool() {
  const std::string workspace = workspace_edit_->text().trimmed().toStdString();
  const std::string key = server_box_->currentData().toString().toStdString();
  const std::string tool = tool_box_->currentData().toString().toStdString();
  std::string body, error;
  if (key.empty() || tool.empty()) return;
  if (!mcp_call_body(workspace, key, tool, args_edit_->toPlainText().toStdString(), body, error)) {
    set_section_notice(client_notice_, error, Tone::kError);
    return;
  }
  run_btn_->setEnabled(false);
  set_section_notice(client_notice_, "Running " + key + " / " + tool + "...", Tone::kMuted);
  const int generation = tools_generation_;
  transport_->send("POST", kMcpClientCallPath, body, [this, generation, key, tool](const CaReply& reply) {
    if (generation != tools_generation_) return;  // the workspace or server changed meanwhile
    run_btn_->setEnabled(true);
    McpCallResult result;
    if (!reply.ok() || !parse_mcp_call(reply.body, result)) {
      result_view_->clear();
      set_section_notice(client_notice_,
                         reply.ok() ? std::string("tools/call sent a reply this screen cannot read.")
                                    : describe_failure(reply, "tools/call"),
                         Tone::kError);
      return;
    }
    result_view_->setPlainText(qs(result.text));
    set_section_notice(client_notice_,
                       key + " / " + tool + (result.is_error ? ": the tool reported an error." : ": done."),
                       result.is_error ? Tone::kError : Tone::kOk);
  });
}

}  // namespace rp::dashboard::ca_overview_ops
