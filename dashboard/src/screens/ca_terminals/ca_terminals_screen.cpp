// Terminals: the terminal grid (harness CLIs, shells, llama.cpp, browser pane) and its layouts.

#include "ca_terminals_screen.hpp"

#include <QEvent>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QMessageBox>
#include <QScrollArea>
#include <QTimer>
#include <QVBoxLayout>

#ifdef CA_TERMINALS_HAS_WEBENGINE
#include <QWebEngineProfile>
#endif

#include "core/settings_store.hpp"
#include "net/api_client.hpp"
#include "screens/ca_overview/ca_tone.hpp"

namespace rp::dashboard::ca_terminals {

namespace {

QString q(const std::string& s) { return QString::fromStdString(s); }

QPushButton* button(QWidget* parent, const QString& text, const char* name) {
  auto* b = new QPushButton(text, parent);
  b->setObjectName(name);
  return b;
}

QLabel* muted(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  return label;
}

ca_overview_ops::Tone to_tone(Tone tone) {
  switch (tone) {
    case Tone::kOk: return ca_overview_ops::Tone::kOk;
    case Tone::kError: return ca_overview_ops::Tone::kError;
    case Tone::kMuted: return ca_overview_ops::Tone::kMuted;
    case Tone::kNormal: break;
  }
  return ca_overview_ops::Tone::kNormal;
}

}  // namespace

CaTerminalsWidget::CaTerminalsWidget(QWidget* parent, CaTransport* transport) : QWidget(parent) {
  setObjectName("caTerminalsScreen");
  if (transport) {
    transport_ = transport;
  } else {
    api_transport_ = std::make_unique<ca_overview_ops::ApiTransport>(this);
    transport_ = api_transport_.get();
  }
  hub_ = new PtyHub(this);
  presence_ = std::make_unique<ControlPresenceRegistrar>(transport_);
  model_ = std::make_unique<TerminalGridModel>(transport_, hub_);
  model_->set_presence_registrar(presence_.get());
  bool* pending = new bool(false);
  model_->set_on_changed([this, pending] {
    // Deferred: a pane's own button can close (delete) that pane.
    if (*pending) return;
    *pending = true;
    QTimer::singleShot(0, this, [this, pending] {
      *pending = false;
      render();
    });
  });
  connect(this, &QObject::destroyed, [pending] { delete pending; });
  choose_path_ = [this](bool for_export) {
    return for_export ? QFileDialog::getSaveFileName(this, QStringLiteral("Export terminal grid layout"),
                                                     QStringLiteral("terminal-grid.json"),
                                                     QStringLiteral("JSON (*.json)"))
                      : QFileDialog::getOpenFileName(this, QStringLiteral("Import terminal grid layout"), QString(),
                                                     QStringLiteral("JSON (*.json)"));
  };
  confirm_ = [this](const QString& text) {
    return QMessageBox::question(this, QStringLiteral("Delete layout"), text) == QMessageBox::Yes;
  };
  build_ui();
  render();
}

CaTerminalsWidget::~CaTerminalsWidget() {
  // ~QWidget closes a still-visible window after the members are gone, and the focus moving
  // out of a child then emits signals (the workspace edit's editingFinished) into handlers
  // that use model_. Cut every child's connections to this widget first.
  for (QObject* child : findChildren<QObject*>()) disconnect(child, nullptr, this, nullptr);
  model_->set_on_changed({});
  delete canvas_;  // panes and their web pages first
  canvas_ = nullptr;
#ifdef CA_TERMINALS_HAS_WEBENGINE
  delete profile_;
#endif
  profile_ = nullptr;
}

void CaTerminalsWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  layout->setSpacing(8);

  // --- Workspace and grid actions -------------------------------------------------
  auto* top = new QHBoxLayout();
  top->addWidget(muted(this, QStringLiteral("Workspace:")));
  workspace_edit_ = new QLineEdit(this);
  workspace_edit_->setObjectName("caTerminalsWorkspace");
  workspace_edit_->setPlaceholderText(QStringLiteral("Absolute workspace root, e.g. /home/me/project"));
  connect(workspace_edit_, &QLineEdit::editingFinished, this, [this] { set_workspace(workspace_edit_->text()); });
  top->addWidget(workspace_edit_, 1);
  canvas_label_ = muted(this, QString());
  top->addWidget(canvas_label_);
  restore_btn_ = button(this, QStringLiteral("Restore grid"), "caTerminalsRestore");
  connect(restore_btn_, &QPushButton::clicked, this, [this] { model_->restore_grid(); });
  top->addWidget(restore_btn_);
  layouts_btn_ = button(this, QStringLiteral("Layouts"), "caTerminalsLayoutsButton");
  layouts_btn_->setCheckable(true);
  connect(layouts_btn_, &QPushButton::toggled, this, [this](bool on) { toggle_layouts_panel(on); });
  top->addWidget(layouts_btn_);
  reset_btn_ = button(this, QStringLiteral("Reset grid"), "caTerminalsReset");
  reset_btn_->setToolTip(QStringLiteral("Close all panes and reset the layout"));
  connect(reset_btn_, &QPushButton::clicked, this, [this] { model_->reset_grid(); });
  top->addWidget(reset_btn_);
  layout->addLayout(top);

  // --- Add pane palette ---------------------------------------------------------------
  auto* palette = new QWidget(this);
  auto* row = new QHBoxLayout(palette);
  row->setContentsMargins(0, 0, 0, 0);
  row->setSpacing(4);
  row->addWidget(muted(palette, QStringLiteral("Add pane:")));
  auto add = [&](const std::string& harness, std::function<void()> on_click) {
    auto* b = button(palette, QString(), "caTerminalsAdd");
    b->setProperty("harness", q(harness));
    connect(b, &QPushButton::clicked, this, std::move(on_click));
    add_buttons_[harness] = b;
    row->addWidget(b);
  };
  for (const std::string& harness : all_harnesses()) {
    add(harness, [this, harness] { model_->launch_harness(harness); });
  }
  add(kShellHarness, [this] { model_->launch_harness(kShellHarness); });
  add(kBrowserHarness, [this] { model_->add_browser_pane(); });
  add(kLlamaCppHarness, [this] { open_llama_form(); });
  row->addStretch(1);
  auto* scroll = new QScrollArea(this);
  scroll->setObjectName("caTerminalsPalette");
  scroll->setWidget(palette);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  scroll->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
  scroll->setFixedHeight(palette->sizeHint().height() + 14);
  layout->addWidget(scroll);

  // --- llama.cpp form (LlamaCppLaunchForm.tsx) --------------------------------------------
  llama_form_ = new QFrame(this);
  llama_form_->setObjectName("statCard");
  auto* lrow = new QHBoxLayout(llama_form_);
  lrow->addWidget(muted(llama_form_, QStringLiteral("Model file")));
  llama_model_ = new QLineEdit(llama_form_);
  llama_model_->setObjectName("caTerminalsLlamaModel");
  llama_model_->setPlaceholderText(QStringLiteral("Absolute path to the model file"));
  lrow->addWidget(llama_model_, 1);
  lrow->addWidget(muted(llama_form_, QStringLiteral("Port")));
  llama_port_ = new QLineEdit(QStringLiteral("8080"), llama_form_);
  llama_port_->setObjectName("caTerminalsLlamaPort");
  llama_port_->setMaximumWidth(90);
  lrow->addWidget(llama_port_);
  llama_start_ = button(llama_form_, QStringLiteral("Start llama-server"), "caTerminalsLlamaStart");
  auto* llama_cancel = button(llama_form_, QStringLiteral("Cancel"), "caTerminalsLlamaCancel");
  lrow->addWidget(llama_start_);
  lrow->addWidget(llama_cancel);
  connect(llama_start_, &QPushButton::clicked, this, [this] {
    QPointer<CaTerminalsWidget> self(this);
    model_->launch_llamacpp(llama_model_->text().toStdString(), llama_port_->text().trimmed().toStdString(),
                            [self](bool started) {
                              if (self && started) self->llama_form_->hide();
                            });
  });
  connect(llama_cancel, &QPushButton::clicked, llama_form_, &QWidget::hide);
  llama_form_->hide();
  layout->addWidget(llama_form_);

  // --- Message ---------------------------------------------------------------------------
  message_ = new QLabel(this);
  message_->setObjectName("caTerminalsMessage");
  message_->setWordWrap(true);
  layout->addWidget(message_);

  // --- Grid and the layouts panel ----------------------------------------------------------
  auto* body = new QHBoxLayout();
  canvas_ = new GridCanvas(model_.get(), hub_, this);
  body->addWidget(canvas_, 1);

  layouts_panel_ = new QFrame(this);
  layouts_panel_->setObjectName("statCard");
  layouts_panel_->setFixedWidth(340);
  auto* lp = new QVBoxLayout(layouts_panel_);
  auto* title = new QLabel(QStringLiteral("Grid layouts"), layouts_panel_);
  QFont f = title->font();
  f.setBold(true);
  title->setFont(f);
  lp->addWidget(title);
  lp->addWidget(muted(layouts_panel_, QStringLiteral("Save current layout:")));
  auto* save_row = new QHBoxLayout();
  layout_name_ = new QLineEdit(layouts_panel_);
  layout_name_->setObjectName("caTerminalsLayoutName");
  layout_name_->setPlaceholderText(QStringLiteral("Layout name (e.g. trio-dev)"));
  save_row->addWidget(layout_name_, 1);
  save_btn_ = button(layouts_panel_, QStringLiteral("Save"), "caTerminalsSaveLayout");
  save_row->addWidget(save_btn_);
  lp->addLayout(save_row);
  connect(layout_name_, &QLineEdit::textChanged, this, [this] { render(); });
  connect(save_btn_, &QPushButton::clicked, this, [this] {
    model_->save_layout(layout_name_->text().toStdString());
    if (model_->layout()) layout_name_->clear();
  });
  auto* file_row = new QHBoxLayout();
  export_btn_ = button(layouts_panel_, QStringLiteral("Export to file…"), "caTerminalsExport");
  import_btn_ = button(layouts_panel_, QStringLiteral("Import from file…"), "caTerminalsImport");
  export_btn_->setToolTip(QStringLiteral("Write the current layout to a JSON file (CA control writes it)"));
  import_btn_->setToolTip(QStringLiteral(
      "Read a layout file: the Coding Assistants format or an Ubuntu terminal alignment"));
  file_row->addWidget(export_btn_);
  file_row->addWidget(import_btn_);
  lp->addLayout(file_row);
  connect(export_btn_, &QPushButton::clicked, this, [this] {
    if (!model_->layout()) return model_->export_layout({});
    model_->export_layout(choose_path_(true).toStdString());
  });
  connect(import_btn_, &QPushButton::clicked, this,
          [this] { model_->import_layout(choose_path_(false).toStdString()); });
  auto* list_row = new QHBoxLayout();
  list_row->addWidget(muted(layouts_panel_, QStringLiteral("Saved layouts")), 1);
  refresh_btn_ = button(layouts_panel_, QStringLiteral("Refresh"), "caTerminalsRefreshLayouts");
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { model_->refresh_layouts(); });
  list_row->addWidget(refresh_btn_);
  lp->addLayout(list_row);
  layouts_tree_ = new QTreeWidget(layouts_panel_);
  layouts_tree_->setObjectName("caTerminalsLayoutsTree");
  layouts_tree_->setRootIsDecorated(false);
  layouts_tree_->setColumnCount(2);
  layouts_tree_->setHeaderLabels({QStringLiteral("Name"), QStringLiteral("Panes")});
  layouts_tree_->header()->setStretchLastSection(false);
  layouts_tree_->header()->setSectionResizeMode(0, QHeaderView::Stretch);
  layouts_tree_->header()->setSectionResizeMode(1, QHeaderView::ResizeToContents);
  lp->addWidget(layouts_tree_, 1);
  auto* act_row = new QHBoxLayout();
  load_btn_ = button(layouts_panel_, QStringLiteral("Load"), "caTerminalsLoadLayout");
  load_btn_->setToolTip(QStringLiteral("Load this layout (never starts a process)"));
  delete_btn_ = button(layouts_panel_, QStringLiteral("Delete"), "caTerminalsDeleteLayout");
  act_row->addWidget(load_btn_);
  act_row->addWidget(delete_btn_);
  lp->addLayout(act_row);
  auto selected = [this]() -> std::string {
    QTreeWidgetItem* item = layouts_tree_->currentItem();
    return item ? item->data(0, Qt::UserRole).toString().toStdString() : std::string();
  };
  connect(load_btn_, &QPushButton::clicked, this, [this, selected] {
    if (const std::string name = selected(); !name.empty()) model_->load_layout(name);
  });
  connect(delete_btn_, &QPushButton::clicked, this, [this, selected] {
    const std::string name = selected();
    if (!name.empty() && confirm_(QStringLiteral("Delete layout \"%1\"?").arg(q(name)))) {
      model_->delete_layout(name);
    }
  });
  connect(layouts_tree_, &QTreeWidget::itemSelectionChanged, this, [this] { render(); });
  connect(layouts_tree_, &QTreeWidget::itemDoubleClicked, this, [this](QTreeWidgetItem* item) {
    model_->load_layout(item->data(0, Qt::UserRole).toString().toStdString());
  });
  layouts_panel_->hide();
  body->addWidget(layouts_panel_);
  layout->addLayout(body, 1);
}

void CaTerminalsWidget::changeEvent(QEvent* event) {
  QWidget::changeEvent(event);
  if (event->type() == QEvent::StyleChange && message_) render();
}

QPushButton* CaTerminalsWidget::add_button(const std::string& harness) const {
  auto it = add_buttons_.find(harness);
  return it == add_buttons_.end() ? nullptr : it->second;
}

void CaTerminalsWidget::toggle_layouts_panel(bool open) {
  if (layouts_btn_->isChecked() != open) layouts_btn_->setChecked(open);
  layouts_panel_->setVisible(open);
  if (open) model_->refresh_layouts();
}

void CaTerminalsWidget::open_llama_form() {
  llama_form_->show();
  llama_model_->setFocus();
}

void CaTerminalsWidget::set_api(rp::dashboard::ApiClient* api) {
  if (api_transport_) api_transport_->use(api);
}

void CaTerminalsWidget::set_settings(rp::dashboard::SettingsStore* settings, const std::string& default_workspace) {
  settings_ = settings;
  if (!workspace_edit_->text().isEmpty()) return;
  std::string ws = settings_ ? settings_->get_string(kWorkspaceKey, "") : std::string();
  set_workspace(q(ws.empty() ? default_workspace : ws));
}

void CaTerminalsWidget::set_data_root(const std::string& data_root) { data_root_ = data_root; }

void CaTerminalsWidget::set_browser_policy(BrowserUrlPolicy policy) {
  canvas_->set_browser_policy(policy ? std::move(policy) : default_browser_policy());
}

void CaTerminalsWidget::set_workspace(const QString& workspace) {
  const QString clean = workspace.trimmed();
  if (workspace_edit_->text() != clean) workspace_edit_->setText(clean);
  model_->set_workspace(clean.toStdString());
  if (settings_ && settings_->get_string(kWorkspaceKey, "") != clean.toStdString()) {
    settings_->set_string(kWorkspaceKey, clean.toStdString());
    settings_->save();
  }
}

QString CaTerminalsWidget::workspace() const { return workspace_edit_->text().trimmed(); }

QWebEngineProfile* CaTerminalsWidget::browser_profile() {
#ifdef CA_TERMINALS_HAS_WEBENGINE
  if (!profile_made_) {
    profile_made_ = true;
    if (data_root_.empty()) {
      profile_ = new QWebEngineProfile(this);  // off the record: nothing on disk
    } else {
      const QString dir = q(data_root_) + QStringLiteral("/dashboard/browser-pane");
      profile_ = new QWebEngineProfile(QStringLiteral("ca-terminals-browser"), this);
      profile_->setPersistentStoragePath(dir + QStringLiteral("/storage"));
      profile_->setCachePath(dir + QStringLiteral("/cache"));
    }
  }
#endif
  return profile_;
}

void CaTerminalsWidget::render() {
  const TerminalGridModel& m = *model_;
  message_->setText(q(m.message()));
  message_->setVisible(!m.message().empty());
  const QColor tone = ca_overview_ops::tone_color(this, to_tone(m.message_tone()));
  message_->setStyleSheet(tone.isValid() ? QStringLiteral("color: %1;").arg(tone.name()) : QString());

  const auto counts = m.harness_counts();
  const bool busy = !m.busy().empty();
  for (auto& [harness, b] : add_buttons_) {
    auto it = counts.find(harness);
    const int n = it == counts.end() ? 0 : it->second;
    b->setText(QStringLiteral("+ %1%2").arg(q(display_name(harness)),
                                            n > 0 ? QStringLiteral(" · %1").arg(n) : QString()));
    b->setEnabled(harness == kBrowserHarness || !busy);
  }
  llama_start_->setEnabled(!busy);
  restore_btn_->setVisible(!m.maximized().empty());
  reset_btn_->setEnabled(m.layout() != nullptr);
  canvas_label_->setText(m.canvas() ? QStringLiteral("Grid: %1×%2px").arg(m.canvas()->width).arg(m.canvas()->height)
                                    : QString());
  canvas_label_->setVisible(m.canvas().has_value());

  // Layouts panel.
  const QString current = layouts_tree_->currentItem()
                              ? layouts_tree_->currentItem()->data(0, Qt::UserRole).toString()
                              : QString();
  {
    QSignalBlocker block(layouts_tree_);
    layouts_tree_->clear();
    for (const LayoutSummary& s : m.saved_layouts()) {
      auto* item = new QTreeWidgetItem(layouts_tree_);
      item->setText(0, q(s.name));
      item->setData(0, Qt::UserRole, q(s.name));
      item->setToolTip(0, QStringLiteral("Saved %1").arg(q(s.saved_at)));
      item->setText(1, QString::number(s.pane_count));
      if (q(s.name) == current) layouts_tree_->setCurrentItem(item);
    }
    if (m.saved_layouts().empty()) {
      auto* item = new QTreeWidgetItem(layouts_tree_);
      item->setText(0, m.layouts_loading() ? QStringLiteral("Loading layouts…") : QStringLiteral("No saved layouts yet."));
      item->setFlags(Qt::NoItemFlags);
    }
  }
  const bool has_selection = layouts_tree_->currentItem() &&
                             !layouts_tree_->currentItem()->data(0, Qt::UserRole).toString().isEmpty();
  load_btn_->setEnabled(has_selection);
  delete_btn_->setEnabled(has_selection);
  save_btn_->setEnabled(m.layout() && !layout_name_->text().trimmed().isEmpty());
  export_btn_->setEnabled(m.layout() != nullptr);

  // The web profile exists only once a browser pane does.
  for (const NodePtr& leaf : collect_leaves(m.layout())) {
    if (is_browser_leaf(*leaf)) {
      canvas_->set_browser_profile(browser_profile());
      break;
    }
  }
  canvas_->sync();
}

// ---- Screen -------------------------------------------------------------------------------

CaTerminalsScreen::CaTerminalsScreen(QWidget* parent) { widget_ = new CaTerminalsWidget(parent); }

rp::dashboard::ScreenDescriptor CaTerminalsScreen::descriptor() const {
  return {kScreenId, "Terminals", "Agents",
          "Terminal grid: harness CLIs in PTYs, saved layouts, llama.cpp and the browser pane"};
}

void CaTerminalsScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  widget_->set_api(ctx.api);
  widget_->set_data_root(ctx.ca_data_root.empty() ? ctx.data_root : ctx.ca_data_root);
  widget_->set_settings(ctx.settings, ctx.repo_root);
}

void CaTerminalsScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->render(); }

std::vector<rp::dashboard::ScreenCommand> CaTerminalsScreen::commands() {
  auto* w = widget_;
  return {
      {"ca-terminals.shell", "Add a shell pane", "Terminals", "", "terminal shell pty grid",
       [w]() { w->model().launch_harness(kShellHarness); }},
      {"ca-terminals.browser", "Add the DeepSeek GUI pane", "Terminals", "", "browser web deepseek",
       [w]() { w->model().add_browser_pane(); }},
      {"ca-terminals.layouts", "Show grid layouts", "Terminals", "", "layout save load export import",
       [w]() { w->toggle_layouts_panel(true); }},
      {"ca-terminals.restore", "Restore the grid", "Terminals", "", "maximize restore",
       [w]() { w->model().restore_grid(); }},
      {"ca-terminals.reset", "Close all panes", "Terminals", "", "reset close kill",
       [w]() { w->model().reset_grid(); }},
  };
}

}  // namespace rp::dashboard::ca_terminals
