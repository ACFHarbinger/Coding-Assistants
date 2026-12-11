#include "ca_settings_screen.hpp"

#include <QButtonGroup>
#include <algorithm>
#include <QHBoxLayout>
#include <QLineEdit>
#include <QSignalBlocker>
#include <QVBoxLayout>

#include "screens/ca_overview/ca_api_transport.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::ApiTransport;
using ca_overview_ops::cell;
using ca_overview_ops::describe_failure;
using ca_overview_ops::fit_columns;
using ca_overview_ops::make_table;
using ca_overview_ops::set_label_tone;
using ca_overview_ops::tone_color;

namespace {

SettingsTabBase* make_tab(const std::string& id, CaTransport* transport, QWidget* parent) {
  if (id == "general") return new GeneralTab(transport, parent);
  if (id == "workspace") return new WorkspaceTab(transport, parent);
  if (id == "agents") return new AgentsTab(transport, parent);
  if (id == "creative") return new McpTab("creative", transport, parent);
  if (id == "external_mcp") return new McpTab("external", transport, parent);
  if (id == "credentials") return new CredentialsTab(transport, parent);
  if (id == "sync") return new SyncTab(transport, parent);
  if (id == "orchestration") return new OrchestrationTab(transport, parent);
  if (id == "memory") return new MemoryTab(transport, parent);
  if (id == "diagnostics") return new DiagnosticsTab(transport, parent);
  return new DangerTab(transport, parent);
}

}  // namespace

CaSettingsWidget::CaSettingsWidget(QWidget* parent, CaTransport* transport) : QWidget(parent) {
  if (transport) {
    transport_ = transport;
  } else {
    own_transport_ = std::make_unique<ApiTransport>(this);
    transport_ = own_transport_.get();
  }
  tab_specs_ = settings_tabs();

  auto* layout = new QVBoxLayout(this);

  // ---- Header -------------------------------------------------------------------------------
  auto* header = new QHBoxLayout();
  auto* title_col = new QVBoxLayout();
  title_col->addWidget(card_title(this, QStringLiteral("Settings")));
  store_ = muted_label(this, QStringLiteral("Settings store: -"));
  store_->setObjectName("caSettingsStore");
  store_->setWordWrap(false);
  store_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  title_col->addWidget(store_);
  header->addLayout(title_col, 1);

  header->addWidget(new QLabel(QStringLiteral("Workspace:"), this));
  workspace_box_ = new QComboBox(this);
  workspace_box_->setObjectName("caSettingsWorkspace");
  workspace_box_->setEditable(true);
  workspace_box_->setInsertPolicy(QComboBox::NoInsert);
  workspace_box_->setMinimumContentsLength(28);
  workspace_box_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  workspace_box_->lineEdit()->setPlaceholderText(QStringLiteral("no workspace (global only)"));
  connect(workspace_box_, QOverload<int>::of(&QComboBox::activated), this, [this](int index) {
    const QString path = workspace_box_->itemData(index).toString();
    set_workspace((path.isEmpty() ? workspace_box_->currentText() : path).trimmed().toStdString());
  });
  connect(workspace_box_->lineEdit(), &QLineEdit::editingFinished, this, [this] {
    const std::string typed = workspace_box_->currentText().trimmed().toStdString();
    const int index = workspace_box_->currentIndex();
    const std::string data = index >= 0 ? workspace_box_->itemData(index).toString().toStdString() : std::string();
    const std::string root = workspace_box_->itemText(index).toStdString() == typed && !data.empty() ? data : typed;
    if (root != scope_.root) set_workspace(root);
  });
  header->addWidget(workspace_box_);

  auto* group = new QButtonGroup(this);
  header->addWidget(new QLabel(QStringLiteral("Scope:"), this));
  global_btn_ = make_segment(this, QStringLiteral("Global"));
  global_btn_->setProperty("caSettingsScope", QStringLiteral("global"));
  workspace_btn_ = make_segment(this, QStringLiteral("This workspace"));
  workspace_btn_->setProperty("caSettingsScope", QStringLiteral("workspace"));
  workspace_btn_->setToolTip(QStringLiteral("Edit this workspace's overrides of the global defaults."));
  group->addButton(global_btn_);
  group->addButton(workspace_btn_);
  group->setExclusive(true);
  connect(global_btn_, &QPushButton::clicked, this, [this] { set_workspace_scope(false); });
  connect(workspace_btn_, &QPushButton::clicked, this, [this] { set_workspace_scope(true); });
  header->addWidget(global_btn_);
  header->addWidget(workspace_btn_);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn->setObjectName("caSettingsRefresh");
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  header->addWidget(refresh_btn);
  layout->addLayout(header);

  banner_ = new QLabel(this);
  banner_->setObjectName("caSettingsBanner");
  banner_->setWordWrap(true);
  banner_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  banner_->hide();
  layout->addWidget(banner_);

  // ---- Nav and tabs -------------------------------------------------------------------------
  auto* body = new QHBoxLayout();
  nav_ = new QListWidget(this);
  nav_->setObjectName("caSettingsNav");
  nav_->setFixedWidth(190);
  nav_->setFocusPolicy(Qt::StrongFocus);
  stack_ = new QStackedWidget(this);
  for (const auto& spec : tab_specs_) {
    auto* item = new QListWidgetItem(qs(spec.label), nav_);
    item->setToolTip(qs(spec.summary));
    item->setData(Qt::UserRole, qs(spec.id));
    if (spec.dangerous) {
      const QColor color = tone_color(this, Tone::kError);
      if (color.isValid()) item->setForeground(color);
    }
    SettingsTabBase* tab = make_tab(spec.id, transport_, stack_);
    tab->setObjectName(qs("caSettingsTab-" + spec.id));
    connect(tab, &SettingsTabBase::forbidden, this, [this](const QString& text) {
      forbidden_text_ = text.toStdString();
      show_banner();
    });
    connect(tab, &SettingsTabBase::changed, this, [this] {
      // A write can change what other tabs show (a new profile in the danger zone): they
      // load again when next shown.
      loaded_.clear();
      loaded_.insert(nav_->currentRow());
      load_audit();
      load_header();
    });
    stack_->addWidget(tab);
    tabs_.push_back(tab);
  }
  connect(nav_, &QListWidget::currentRowChanged, this, [this](int row) { on_nav_changed(row); });
  body->addWidget(nav_);
  body->addWidget(stack_, 1);
  layout->addLayout(body, 1);

  // ---- Audit drawer -------------------------------------------------------------------------
  audit_toggle_ = new QPushButton(QStringLiteral("Show recent settings changes"), this);
  audit_toggle_->setObjectName("caSettingsAuditToggle");
  connect(audit_toggle_, &QPushButton::clicked, this, [this] { set_audit_open(!audit_open_); });
  auto* drawer_row = new QHBoxLayout();
  drawer_row->addWidget(audit_toggle_);
  audit_notice_ = muted_label(this, QString());
  audit_notice_->hide();
  drawer_row->addWidget(audit_notice_, 1);
  drawer_row->addStretch(1);
  layout->addLayout(drawer_row);
  audit_table_ = make_table(this, {QStringLiteral("When"), QStringLiteral("Operation"), QStringLiteral("Scope"),
                                   QStringLiteral("Field")},
                            "caSettingsAudit");
  audit_table_->setMaximumHeight(180);
  audit_table_->hide();
  layout->addWidget(audit_table_);

  nav_->setCurrentRow(0);
  apply_scope();
}

CaSettingsWidget::~CaSettingsWidget() = default;

void CaSettingsWidget::set_api(rp::dashboard::ApiClient* api) {
  if (own_transport_) own_transport_->use(api);
}

SettingsTabBase* CaSettingsWidget::tab(const std::string& id) const {
  for (size_t i = 0; i < tab_specs_.size(); ++i) {
    if (tab_specs_[i].id == id) return tabs_[i];
  }
  return nullptr;
}

std::string CaSettingsWidget::current_tab() const {
  const int row = nav_->currentRow();
  return row >= 0 && row < static_cast<int>(tab_specs_.size()) ? tab_specs_[static_cast<size_t>(row)].id
                                                                : std::string();
}

void CaSettingsWidget::select_tab(const std::string& id) {
  for (size_t i = 0; i < tab_specs_.size(); ++i) {
    if (tab_specs_[i].id == id) nav_->setCurrentRow(static_cast<int>(i));
  }
}

void CaSettingsWidget::on_nav_changed(int row) {
  if (row < 0 || row >= static_cast<int>(tabs_.size())) return;
  stack_->setCurrentIndex(row);
  if (active_ && !loaded_.count(row)) {
    loaded_.insert(row);
    tabs_[static_cast<size_t>(row)]->refresh();
  }
}

void CaSettingsWidget::apply_scope() {
  if (scope_.root.empty()) scope_.workspace = false;
  workspace_btn_->setEnabled(!scope_.root.empty());
  {
    const QSignalBlocker a(global_btn_), b(workspace_btn_);
    set_segment(global_btn_, !scope_.workspace);
    set_segment(workspace_btn_, scope_.workspace);
  }
  for (auto* tab : tabs_) tab->set_scope(scope_);
}

void CaSettingsWidget::set_workspace(const std::string& root) {
  scope_.root = root;
  if (root.empty()) scope_.workspace = false;
  {
    const QSignalBlocker block(workspace_box_);
    const int index = workspace_box_->findData(qs(root));
    if (index >= 0) {
      workspace_box_->setCurrentIndex(index);
    } else {
      workspace_box_->setEditText(qs(root));
    }
    workspace_box_->lineEdit()->setCursorPosition(0);
    workspace_box_->setToolTip(qs(root));
  }
  apply_scope();
  loaded_.clear();
  if (active_) {
    const int row = nav_->currentRow();
    loaded_.insert(row);
    tabs_[static_cast<size_t>(row)]->refresh();
  }
}

void CaSettingsWidget::set_workspace_scope(bool workspace) {
  scope_.workspace = workspace && !scope_.root.empty();
  apply_scope();
  loaded_.clear();
  if (active_) {
    const int row = nav_->currentRow();
    loaded_.insert(row);
    tabs_[static_cast<size_t>(row)]->refresh();
  }
}

void CaSettingsWidget::set_active(bool active) {
  active_ = active;
  if (active_) refresh();
}

void CaSettingsWidget::refresh() {
  forbidden_text_.clear();
  show_banner();
  loaded_.clear();
  load_header();
  load_audit();
  const int row = nav_->currentRow();
  if (row >= 0 && row < static_cast<int>(tabs_.size())) {
    loaded_.insert(row);
    tabs_[static_cast<size_t>(row)]->refresh();
  }
}

void CaSettingsWidget::show_banner() {
  std::string text = forbidden_text_;
  if (!load_text_.empty()) text += (text.empty() ? "" : "\n") + load_text_;
  banner_->setText(qs(text));
  banner_->setVisible(!text.empty());
  set_label_tone(banner_, Tone::kError);
}

void CaSettingsWidget::load_header() {
  const int generation = ++header_generation_;
  transport_->send("GET", kDataDirPath, {}, [this, generation](const CaReply& reply) {
    if (generation != header_generation_) return;
    std::string dir;
    if (reply.ok() && parse_json_string(reply.body, dir)) {
      store_->setText(qs("Settings store: " + dir));
      store_->setToolTip(qs(dir));
    } else {
      store_->setText(qs("Settings store: " + describe_failure(reply, "the data directory")));
    }
  });
  transport_->send("GET", kLoadStatusPath, {}, [this, generation](const CaReply& reply) {
    if (generation != header_generation_) return;
    LoadStatus status;
    load_text_ = reply.ok() && parse_load_status(reply.body, status) ? load_status_banner(status) : std::string();
    if (is_forbidden(reply)) forbidden_text_ = forbidden_banner(reply);
    show_banner();
  });
  transport_->send("GET", kWorkspacesPath, {}, [this, generation](const CaReply& reply) {
    if (generation != header_generation_) return;
    std::vector<SavedWorkspace> saved;
    if (!reply.ok() || !parse_workspaces(reply.body, saved)) return;
    const QSignalBlocker block(workspace_box_);
    workspace_box_->clear();
    for (const auto& ws : saved) {
      workspace_box_->addItem(qs(ws.name + "  (" + shorten_path(ws.path, 22) + ")"), qs(ws.path));
      workspace_box_->setItemData(workspace_box_->count() - 1, qs(ws.path), Qt::ToolTipRole);
    }
    const int index = workspace_box_->findData(qs(scope_.root));
    if (index >= 0) {
      workspace_box_->setCurrentIndex(index);
    } else {
      workspace_box_->setCurrentIndex(-1);
      workspace_box_->setEditText(qs(scope_.root));
    }
    workspace_box_->lineEdit()->setCursorPosition(0);  // the name, not the tail of the path
    workspace_box_->setToolTip(qs(scope_.root));
  });
}

void CaSettingsWidget::load_audit() {
  transport_->send("GET", kAuditEventsPath, {}, [this](const CaReply& reply) {
    if (!reply.ok()) {
      audit_notice_->setText(qs(describe_failure(reply, "Recent settings changes")));
      set_label_tone(audit_notice_, is_forbidden(reply) ? Tone::kError : Tone::kMuted);
      audit_notice_->show();
      audit_table_->setRowCount(0);
      audit_count_ = 0;
      set_audit_open(audit_open_);
      return;
    }
    audit_notice_->hide();
    std::vector<AuditRow> rows;
    parse_audit(reply.body, rows);
    std::sort(rows.begin(), rows.end(),
              [](const AuditRow& a, const AuditRow& b) { return a.observed_at > b.observed_at; });
    audit_count_ = static_cast<int>(rows.size());
    audit_table_->setRowCount(audit_count_);
    for (int r = 0; r < audit_count_; ++r) {
      const auto& row = rows[static_cast<size_t>(r)];
      audit_table_->setItem(r, 0, cell(row.observed_at));
      audit_table_->setItem(r, 1, cell(row.operation));
      audit_table_->setItem(r, 2, cell(row.scope.empty() ? "global" : row.scope));
      audit_table_->setItem(r, 3, cell(row.path));
    }
    fit_columns(audit_table_);
    set_audit_open(audit_open_);
  });
}

void CaSettingsWidget::set_audit_open(bool open) {
  audit_open_ = open;
  audit_table_->setVisible(open);
  audit_toggle_->setText(open ? QStringLiteral("Hide recent settings changes (%1)").arg(audit_count_)
                              : QStringLiteral("Show recent settings changes (%1)").arg(audit_count_));
}

// ---- Screen ---------------------------------------------------------------------------------------

CaSettingsScreen::CaSettingsScreen(QWidget* parent, CaTransport* transport) {
  widget_ = new CaSettingsWidget(parent, transport);
}

rp::dashboard::ScreenDescriptor CaSettingsScreen::descriptor() const {
  return {kSettingsScreenId, "Settings", "Agents",
          "Coding-agent settings: workspaces, harnesses, credentials, orchestration and the danger zone"};
}

void CaSettingsScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaSettingsScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  const auto tab = request.params.find("tab");
  if (tab != request.params.end()) widget_->select_tab(tab->second);
  const auto workspace = request.params.find("workspace");
  if (workspace != request.params.end()) widget_->set_workspace(workspace->second);
  const auto scope = request.params.find("scope");
  if (scope != request.params.end()) widget_->set_workspace_scope(scope->second == "workspace");
  widget_->set_active(true);
}

void CaSettingsScreen::on_deactivated() { widget_->set_active(false); }

std::vector<rp::dashboard::ScreenCommand> CaSettingsScreen::commands() {
  std::vector<rp::dashboard::ScreenCommand> out = {
      {"ca-settings.refresh", "Refresh settings", "Agents", "", "settings ca refresh",
       [w = widget_]() { w->refresh(); }}};
  for (const auto& spec : settings_tabs()) {
    out.push_back({"ca-settings.tab." + spec.id, "Settings: " + spec.label, "Agents", "",
                   "settings ca " + spec.id, [w = widget_, id = spec.id]() { w->select_tab(id); }});
  }
  return out;
}

}  // namespace rp::dashboard::ca_settings
