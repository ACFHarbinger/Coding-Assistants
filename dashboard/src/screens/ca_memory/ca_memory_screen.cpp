// Memory: list and search on the left; detail, links and graph on the right.

#include "ca_memory_screen.hpp"

#include <QFrame>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QMessageBox>
#include <QSplitter>
#include <QVBoxLayout>

#include <cstdlib>

#include "net/api_client.hpp"

namespace rp::dashboard::agents {

namespace {

QString qs(const std::string& text) { return QString::fromStdString(text); }

QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QLabel* muted(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  label->setWordWrap(true);
  return label;
}

QString error_text(const rp::dashboard::ApiResponse& res) {
  if (!res.error.isEmpty()) return res.error;
  if (!res.transport_error.isEmpty()) return res.transport_error;
  return QStringLiteral("HTTP %1").arg(res.status);
}

void add_field(QTreeWidget* tree, const QString& key, const QString& value) {
  auto* item = new QTreeWidgetItem(tree);
  item->setText(0, key);
  item->setText(1, value.isEmpty() ? QStringLiteral("-") : value);
}

}  // namespace

CaMemoryWidget::CaMemoryWidget(QWidget* parent) : QWidget(parent), link_(this) {
  build_ui();
  show_detail(nullptr);
}

void CaMemoryWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh(); });
  layout->addWidget(status_strip_);

  // --- Search bar ------------------------------------------------------------
  auto* bar = new QHBoxLayout();
  search_edit_ = new QLineEdit(this);
  search_edit_->setObjectName("caMemorySearchEdit");
  search_edit_->setPlaceholderText(QStringLiteral("Search memories (empty lists them)"));
  search_edit_->setClearButtonEnabled(true);
  connect(search_edit_, &QLineEdit::returnPressed, this, [this] { refresh(); });
  bar->addWidget(search_edit_, 1);
  mode_box_ = new QComboBox(this);
  mode_box_->setObjectName("caMemoryModeBox");
  mode_box_->addItem(QStringLiteral("Plain"), static_cast<int>(memory::SearchMode::kPlain));
  mode_box_->addItem(QStringLiteral("Semantic"), static_cast<int>(memory::SearchMode::kSemantic));
  mode_box_->addItem(QStringLiteral("Hybrid"), static_cast<int>(memory::SearchMode::kHybrid));
  mode_box_->setToolTip(QStringLiteral("Plain: words in title, body and tags. Semantic: nearest "
                                       "vectors. Hybrid: both, ranked together."));
  bar->addWidget(mode_box_);
  tier_box_ = new QComboBox(this);
  tier_box_->setObjectName("caMemoryTierBox");
  tier_box_->addItem(QStringLiteral("Any tier"), QString());
  for (const auto& tier : memory::tiers()) tier_box_->addItem(qs(tier), qs(tier));
  bar->addWidget(tier_box_);
  scope_box_ = new QComboBox(this);
  scope_box_->setObjectName("caMemoryScopeBox");
  scope_box_->addItem(QStringLiteral("Any scope"), QString());
  for (const auto& scope : memory::scopes()) scope_box_->addItem(qs(scope), qs(scope));
  bar->addWidget(scope_box_);
  stale_check_ = new QCheckBox(QStringLiteral("Include stale"), this);
  stale_check_->setObjectName("caMemoryStaleCheck");
  stale_check_->setToolTip(QStringLiteral("Applies to the list (empty search)"));
  bar->addWidget(stale_check_);
  search_btn_ = new QPushButton(QStringLiteral("Search"), this);
  search_btn_->setObjectName("caMemorySearchButton");
  connect(search_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  bar->addWidget(search_btn_);
  for (QComboBox* box : {mode_box_, tier_box_, scope_box_}) {
    connect(box, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this] { refresh(); });
  }
  connect(stale_check_, &QCheckBox::toggled, this, [this] { refresh(); });
  layout->addLayout(bar);

  auto* splitter = new QSplitter(Qt::Horizontal, this);
  splitter->setObjectName("caMemorySplitter");

  // --- Results -----------------------------------------------------------------
  auto* list_card = new QFrame(splitter);
  list_card->setObjectName("statCard");
  auto* list_layout = new QVBoxLayout(list_card);
  auto* list_head = new QHBoxLayout();
  list_head->addWidget(card_title(list_card, QStringLiteral("Memories")), 1);
  result_count_ = muted(list_card, QString());
  result_count_->setWordWrap(false);
  list_head->addWidget(result_count_);
  list_layout->addLayout(list_head);
  result_tree_ = new QTreeWidget(list_card);
  result_tree_->setObjectName("caMemoryResultTree");
  result_tree_->setRootIsDecorated(false);
  result_tree_->setUniformRowHeights(true);
  result_tree_->setColumnCount(5);
  result_tree_->setHeaderLabels({QStringLiteral("Title"), QStringLiteral("Tier"), QStringLiteral("Agent"),
                                 QStringLiteral("Score"), QStringLiteral("Updated")});
  result_tree_->header()->setStretchLastSection(false);
  result_tree_->header()->setSectionResizeMode(0, QHeaderView::Stretch);
  for (int col = 1; col < 5; ++col) result_tree_->header()->setSectionResizeMode(col, QHeaderView::ResizeToContents);
  connect(result_tree_, &QTreeWidget::currentItemChanged, this, [this](QTreeWidgetItem* item) {
    if (item) select_memory(item->data(0, Qt::UserRole).toString());
  });
  list_layout->addWidget(result_tree_, 1);

  // --- Detail / Links / Graph --------------------------------------------------
  tabs_ = new QTabWidget(splitter);
  tabs_->setObjectName("caMemoryTabs");
  tabs_->addTab(build_detail_tab(), QStringLiteral("Detail"));
  tabs_->addTab(build_links_tab(), QStringLiteral("Links"));
  tabs_->addTab(build_graph_tab(), QStringLiteral("Graph"));

  splitter->addWidget(list_card);
  splitter->addWidget(tabs_);
  splitter->setStretchFactor(0, 1);
  splitter->setStretchFactor(1, 1);
  splitter->setSizes({470, 530});
  layout->addWidget(splitter, 1);
}

QWidget* CaMemoryWidget::build_detail_tab() {
  auto* page = new QFrame(this);
  page->setObjectName("statCard");
  auto* v = new QVBoxLayout(page);
  detail_title_ = card_title(page, QString());
  detail_title_->setObjectName("caMemoryDetailTitle");
  detail_title_->setWordWrap(true);
  v->addWidget(detail_title_);
  detail_fields_ = new QTreeWidget(page);
  detail_fields_->setObjectName("caMemoryDetailFields");
  detail_fields_->setRootIsDecorated(false);
  detail_fields_->setColumnCount(2);
  detail_fields_->setHeaderHidden(true);
  detail_fields_->setMaximumHeight(200);
  v->addWidget(detail_fields_);
  detail_body_ = new QPlainTextEdit(page);
  detail_body_->setObjectName("caMemoryDetailBody");
  detail_body_->setReadOnly(true);
  v->addWidget(detail_body_, 1);
  auto* actions = new QHBoxLayout();
  stale_btn_ = new QPushButton(QStringLiteral("Mark stale"), page);
  stale_btn_->setObjectName("caMemoryStaleButton");
  connect(stale_btn_, &QPushButton::clicked, this, [this] {
    const memory::Memory* m = find(current_id_);
    if (!m) return;
    action("POST", qs(memory::stale_path(m->id)), QByteArray::fromStdString(memory::stale_body(!m->stale)),
           m->stale ? QStringLiteral("Marked live") : QStringLiteral("Marked stale"));
  });
  actions->addWidget(stale_btn_);
  promote_box_ = new QComboBox(page);
  promote_box_->setObjectName("caMemoryPromoteBox");
  for (const auto& tier : memory::tiers()) promote_box_->addItem(qs(tier));
  promote_box_->setCurrentText(QStringLiteral("semantic"));
  actions->addWidget(promote_box_);
  promote_btn_ = new QPushButton(QStringLiteral("Promote"), page);
  promote_btn_->setObjectName("caMemoryPromoteButton");
  promote_btn_->setToolTip(QStringLiteral("Copy this memory into the chosen tier"));
  connect(promote_btn_, &QPushButton::clicked, this, [this] {
    if (current_id_.isEmpty()) return;
    action("POST", qs(memory::promote_path(current_id_.toStdString())),
           QByteArray::fromStdString(memory::promote_body(promote_box_->currentText().toStdString())),
           QStringLiteral("Promoted"));
  });
  actions->addWidget(promote_btn_);
  actions->addStretch(1);
  delete_btn_ = new QPushButton(QStringLiteral("Delete"), page);
  delete_btn_->setObjectName("caMemoryDeleteButton");
  connect(delete_btn_, &QPushButton::clicked, this, [this] {
    if (current_id_.isEmpty()) return;
    if (QMessageBox::question(this, QStringLiteral("Delete memory"),
                              QStringLiteral("Delete this memory and its links?")) != QMessageBox::Yes) {
      return;
    }
    const QString id = current_id_;
    current_id_.clear();
    action("DELETE", qs(memory::memory_path(id.toStdString())), {}, QStringLiteral("Deleted"));
  });
  actions->addWidget(delete_btn_);
  v->addLayout(actions);
  return page;
}

QWidget* CaMemoryWidget::build_links_tab() {
  auto* page = new QFrame(this);
  page->setObjectName("statCard");
  auto* v = new QVBoxLayout(page);
  v->addWidget(muted(page, QStringLiteral("Links touching this memory, either direction, newest first.")));
  link_tree_ = new QTreeWidget(page);
  link_tree_->setObjectName("caMemoryLinkTree");
  link_tree_->setRootIsDecorated(false);
  link_tree_->setColumnCount(5);
  link_tree_->setHeaderLabels({QStringLiteral("Dir"), QStringLiteral("Relation"), QStringLiteral("Other memory"),
                               QStringLiteral("By"), QStringLiteral("When")});
  link_tree_->header()->setSectionResizeMode(2, QHeaderView::Stretch);
  connect(link_tree_, &QTreeWidget::itemSelectionChanged, this,
          [this] { unlink_btn_->setEnabled(!link_tree_->selectedItems().isEmpty()); });
  connect(link_tree_, &QTreeWidget::itemDoubleClicked, this, [this](QTreeWidgetItem* item) {
    const QString other = item->data(2, Qt::UserRole).toString();
    if (!other.isEmpty()) select_memory(other);
  });
  v->addWidget(link_tree_, 1);
  auto* add_row = new QHBoxLayout();
  link_target_edit_ = new QLineEdit(page);
  link_target_edit_->setObjectName("caMemoryLinkTargetEdit");
  link_target_edit_->setPlaceholderText(QStringLiteral("Other memory id"));
  add_row->addWidget(link_target_edit_, 2);
  link_relation_edit_ = new QLineEdit(page);
  link_relation_edit_->setObjectName("caMemoryLinkRelationEdit");
  link_relation_edit_->setPlaceholderText(QStringLiteral("Relation (optional)"));
  link_relation_edit_->setToolTip(QStringLiteral("Free text, e.g. cites, builds_on, contradicts; empty means related"));
  add_row->addWidget(link_relation_edit_, 2);
  link_btn_ = new QPushButton(QStringLiteral("Link"), page);
  link_btn_->setObjectName("caMemoryLinkButton");
  connect(link_btn_, &QPushButton::clicked, this, [this] {
    const QString target = link_target_edit_->text().trimmed();
    if (current_id_.isEmpty() || target.isEmpty()) return;
    action("POST", QStringLiteral("/ca/memory/links"),
           QByteArray::fromStdString(memory::link_body(current_id_.toStdString(), target.toStdString(),
                                                       link_relation_edit_->text().trimmed().toStdString())),
           QStringLiteral("Linked"));
    link_target_edit_->clear();
    link_relation_edit_->clear();
  });
  add_row->addWidget(link_btn_);
  unlink_btn_ = new QPushButton(QStringLiteral("Unlink"), page);
  unlink_btn_->setObjectName("caMemoryUnlinkButton");
  unlink_btn_->setEnabled(false);
  connect(unlink_btn_, &QPushButton::clicked, this, [this] {
    QTreeWidgetItem* item = link_tree_->currentItem();
    if (!item) return;
    action("DELETE", qs(memory::unlink_path(item->data(0, Qt::UserRole).toString().toStdString())), {},
           QStringLiteral("Unlinked"));
  });
  add_row->addWidget(unlink_btn_);
  v->addLayout(add_row);
  return page;
}

QWidget* CaMemoryWidget::build_graph_tab() {
  auto* page = new QFrame(this);
  page->setObjectName("statCard");
  auto* v = new QVBoxLayout(page);
  auto* row = new QHBoxLayout();
  row->addWidget(new QLabel(QStringLiteral("Depth"), page));
  depth_spin_ = new QSpinBox(page);
  depth_spin_->setObjectName("caMemoryDepthSpin");
  depth_spin_->setRange(memory::kGraphDepthMin, memory::kGraphDepthMax);
  depth_spin_->setValue(memory::kGraphDepthMin);
  connect(depth_spin_, QOverload<int>::of(&QSpinBox::valueChanged), this, [this] { load_graph(); });
  row->addWidget(depth_spin_);
  graph_reload_btn_ = new QPushButton(QStringLiteral("Reload"), page);
  graph_reload_btn_->setObjectName("caMemoryGraphReloadButton");
  connect(graph_reload_btn_, &QPushButton::clicked, this, [this] { load_graph(); });
  row->addWidget(graph_reload_btn_);
  graph_summary_ = muted(page, QString());
  graph_summary_->setObjectName("caMemoryGraphSummary");
  row->addWidget(graph_summary_, 1);
  v->addLayout(row);
  graph_view_ = new MemoryGraphView(page);
  connect(graph_view_, &MemoryGraphView::node_clicked, this, [this](const QString& id) {
    current_id_ = id;
    show_detail(find(id));
    load_links();
  });
  connect(graph_view_, &MemoryGraphView::node_double_clicked, this,
          [this](const QString& id) { select_memory(id); });
  v->addWidget(graph_view_, 1);
  v->addWidget(muted(page, QStringLiteral("Click a node for its detail; double-click to centre the graph on "
                                          "it. Drag to pan, Ctrl+wheel to zoom.")));
  return page;
}

void CaMemoryWidget::set_api(rp::dashboard::ApiClient* api) {
  link_.use(api);
  api_set_ = api != nullptr;
}

bool CaMemoryWidget::online() { return api_set_ && link_.has_shared(); }

memory::Filters CaMemoryWidget::filters() const {
  return {tier_box_->currentData().toString().toStdString(), scope_box_->currentData().toString().toStdString(),
          stale_check_->isChecked()};
}

memory::SearchMode CaMemoryWidget::search_mode() const {
  return static_cast<memory::SearchMode>(mode_box_->currentData().toInt());
}

void CaMemoryWidget::refresh() {
  if (!online()) return;
  const std::string query = search_edit_->text().trimmed().toStdString();
  const memory::Filters f = filters();
  const memory::SearchMode mode = search_mode();
  const int serial = ++search_serial_;
  status_strip_->set_loading(query.empty() ? QStringLiteral("Loading memories...")
                                           : QStringLiteral("Searching..."));
  link_.get(qs(memory::search_path(mode, query, f)),
            [this, serial, mode, query, f](const rp::dashboard::ApiResponse& res) {
              if (serial != search_serial_) return;  // a newer search is on its way
              if (!res.ok) return show_error(error_text(res));
              std::vector<memory::Memory> found;
              std::string error;
              if (!memory::parse_memories(res.raw_body.toStdString(), found, &error)) return show_error(qs(error));
              if (!query.empty() && mode == memory::SearchMode::kPlain) found = memory::filter_plain(found, f);
              status_strip_->clear();
              show_results(found);
            });
}

void CaMemoryWidget::show_results(const std::vector<memory::Memory>& results) {
  results_ = results;
  QSignalBlocker block(result_tree_);
  result_tree_->clear();
  QTreeWidgetItem* current = nullptr;
  for (const memory::Memory& m : results_) {
    auto* item = new QTreeWidgetItem(result_tree_);
    item->setText(0, qs(memory::memory_label(m)));
    item->setText(1, qs(m.tier) + (m.stale ? QStringLiteral(" (stale)") : QString()));
    item->setText(2, qs(m.agent_id.empty() ? std::string("-") : m.agent_id));
    item->setText(3, qs(memory::score_text(m)));
    item->setText(4, qs(m.updated_at.substr(0, 10)));
    item->setToolTip(0, qs(m.body.substr(0, 400)));
    item->setData(0, Qt::UserRole, qs(m.id));
    if (qs(m.id) == current_id_) current = item;
  }
  if (current) result_tree_->setCurrentItem(current);
  bool scored = false;
  for (const memory::Memory& m : results_) scored = scored || m.has_score;
  result_tree_->setColumnHidden(3, !scored);
  result_count_->setText(QStringLiteral("%1 shown").arg(results_.size()));
  if (results_.empty()) {
    status_strip_->set_empty(QStringLiteral("No memories found"),
                             search_edit_->text().isEmpty()
                                 ? QStringLiteral("Agents write memories with `ca memory write` or the memory routes.")
                                 : QStringLiteral("Try another search mode or clear the filters."));
  }
  if (const memory::Memory* m = find(current_id_)) show_detail(m);
}

const memory::Memory* CaMemoryWidget::find(const QString& memory_id) const {
  if (memory_id.isEmpty()) return nullptr;
  for (const auto& m : results_) {
    if (qs(m.id) == memory_id) return &m;
  }
  for (const auto& m : graph_nodes_) {
    if (qs(m.id) == memory_id) return &m;
  }
  return nullptr;
}

void CaMemoryWidget::select_memory(const QString& memory_id) {
  if (memory_id.isEmpty()) return;
  current_id_ = memory_id;
  show_detail(find(memory_id));
  graph_view_->set_selected(memory_id);
  load_links();
  load_graph();
}

void CaMemoryWidget::show_detail(const memory::Memory* m) {
  detail_fields_->clear();
  const bool have = m != nullptr;
  for (QPushButton* b : {stale_btn_, promote_btn_, delete_btn_}) b->setEnabled(have);
  promote_box_->setEnabled(have);
  link_btn_->setEnabled(!current_id_.isEmpty());
  if (!have) {
    detail_title_->setText(current_id_.isEmpty() ? QStringLiteral("No memory selected")
                                                 : QStringLiteral("Memory ") + current_id_);
    detail_body_->setPlainText(current_id_.isEmpty() ? QStringLiteral("Pick a memory from the list.")
                                                     : QString());
    return;
  }
  detail_title_->setText(qs(memory::memory_label(*m, 120)));
  add_field(detail_fields_, QStringLiteral("Id"), qs(m->id));
  add_field(detail_fields_, QStringLiteral("Tier"), qs(m->tier));
  add_field(detail_fields_, QStringLiteral("Scope"),
            qs(m->scope) + (m->workspace_path.empty() ? QString() : QStringLiteral("  ") + qs(m->workspace_path)));
  add_field(detail_fields_, QStringLiteral("Agent"), qs(m->agent_id));
  add_field(detail_fields_, QStringLiteral("Tags"), qs(memory::tags_text(*m)));
  add_field(detail_fields_, QStringLiteral("Created"), qs(m->created_at));
  add_field(detail_fields_, QStringLiteral("Updated"), qs(m->updated_at));
  add_field(detail_fields_, QStringLiteral("Stale"), m->stale ? QStringLiteral("yes") : QStringLiteral("no"));
  if (!m->tool.empty()) add_field(detail_fields_, QStringLiteral("Tool"), qs(m->tool));
  if (m->has_score) add_field(detail_fields_, QStringLiteral("Score"), qs(memory::score_text(*m)));
  detail_fields_->resizeColumnToContents(0);
  detail_body_->setPlainText(qs(m->body));
  stale_btn_->setText(m->stale ? QStringLiteral("Mark live") : QStringLiteral("Mark stale"));
}

void CaMemoryWidget::load_links() {
  if (!online() || current_id_.isEmpty()) return;
  const QString id = current_id_;
  link_.get(qs(memory::links_path(id.toStdString())), [this, id](const rp::dashboard::ApiResponse& res) {
    if (!res.ok) return show_error(QStringLiteral("Links: ") + error_text(res));
    std::vector<memory::Link> links;
    if (memory::parse_links(res.raw_body.toStdString(), links)) show_links(id, links);
  });
}

void CaMemoryWidget::show_links(const QString& memory_id, const std::vector<memory::Link>& links) {
  if (memory_id != current_id_) return;
  links_ = links;
  link_tree_->clear();
  for (const memory::Link& link : links_) {
    const std::string other = memory::other_end(link, memory_id.toStdString());
    const memory::Memory* known = find(qs(other));
    auto* item = new QTreeWidgetItem(link_tree_);
    item->setText(0, qs(memory::direction_arrow(link, memory_id.toStdString())));
    item->setText(1, qs(memory::relation_text(link)));
    item->setText(2, known ? qs(memory::memory_label(*known)) : qs(other));
    item->setText(3, qs(link.created_by));
    item->setText(4, qs(link.created_at.substr(0, 10)));
    item->setToolTip(2, qs(other));
    item->setData(0, Qt::UserRole, qs(link.id));
    item->setData(2, Qt::UserRole, qs(other));
  }
  for (int col : {0, 1, 3, 4}) link_tree_->resizeColumnToContents(col);
  unlink_btn_->setEnabled(false);
  tabs_->setTabText(kLinksTab, QStringLiteral("Links (%1)").arg(links_.size()));
}

void CaMemoryWidget::load_graph() {
  if (!online() || current_id_.isEmpty()) return;
  const QString id = current_id_;
  link_.get(qs(memory::graph_path(id.toStdString(), depth_spin_->value())),
            [this, id](const rp::dashboard::ApiResponse& res) {
              if (id != current_id_ && !graph_view_->graph().memory_id.empty()) return;
              if (!res.ok) {
                graph_view_->clear_graph(QStringLiteral("Graph unavailable: ") + error_text(res));
                graph_summary_->clear();
                return;
              }
              memory::Graph graph;
              std::string error;
              if (!memory::parse_graph(res.raw_body.toStdString(), graph, &error)) {
                graph_view_->clear_graph(qs(error));
                return;
              }
              show_graph(graph);
            });
}

void CaMemoryWidget::show_graph(const memory::Graph& graph) {
  graph_nodes_ = graph.nodes;
  graph_view_->set_selected(current_id_);
  graph_view_->set_graph(graph);
  graph_summary_->setText(qs(memory::graph_summary(graph)));
  if (find(current_id_)) show_detail(find(current_id_));
  if (!links_.empty()) show_links(current_id_, links_);
}

void CaMemoryWidget::show_tab(Tab tab) { tabs_->setCurrentIndex(static_cast<int>(tab)); }

void CaMemoryWidget::show_error(const QString& text) { status_strip_->set_error(text); }

void CaMemoryWidget::action(const QByteArray& verb, const QString& path, const QByteArray& body,
                            const QString& done) {
  if (!online()) return;
  rp::dashboard::ApiRequest request;
  request.verb = verb;
  request.path = path;
  if (!body.isEmpty()) {
    request.body = body;
    request.content_type = "application/json";
  }
  link_.send(request, [this, done](const rp::dashboard::ApiResponse& res) {
    if (!res.ok) return show_error(done + QStringLiteral(" failed: ") + error_text(res));
    status_strip_->clear();
    refresh();
    if (!current_id_.isEmpty()) {
      load_links();
      load_graph();
    } else {
      show_detail(nullptr);
      graph_view_->clear_graph(QStringLiteral("Select a memory to see its graph."));
      link_tree_->clear();
    }
  });
}

// ---------------------------------------------------------------------------- screen

CaMemoryScreen::CaMemoryScreen(QWidget* parent) { widget_ = new CaMemoryWidget(parent); }

rp::dashboard::ScreenDescriptor CaMemoryScreen::descriptor() const {
  return {"ca-memory", "Memory", "Agents", "Agent memory: search, detail, links and the memory graph"};
}

void CaMemoryScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaMemoryScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  const auto param = [&request](const char* key) -> std::string {
    const auto it = request.params.find(key);
    return it == request.params.end() ? std::string() : it->second;
  };
  if (const std::string query = param("query"); !query.empty()) {
    widget_->search_edit()->setText(QString::fromStdString(query));
  }
  if (const std::string mode = param("mode"); !mode.empty()) {
    const int idx = mode == "semantic" ? 1 : mode == "hybrid" ? 2 : 0;
    QSignalBlocker block(widget_->mode_box());
    widget_->mode_box()->setCurrentIndex(idx);
  }
  if (const std::string depth = param("depth"); !depth.empty()) {
    QSignalBlocker block(widget_->depth_spin());
    widget_->depth_spin()->setValue(memory::clamp_depth(std::atoi(depth.c_str())));
  }
  widget_->refresh();
  if (const std::string id = param("memory"); !id.empty()) widget_->select_memory(QString::fromStdString(id));
  if (const std::string view = param("view"); !view.empty()) {
    widget_->show_tab(view == "graph"   ? CaMemoryWidget::kGraphTab
                      : view == "links" ? CaMemoryWidget::kLinksTab
                                        : CaMemoryWidget::kDetailTab);
  }
}

std::vector<rp::dashboard::ScreenCommand> CaMemoryScreen::commands() {
  return {{"ca-memory.refresh", "Refresh memories", "Memory", "", "memory search list reload",
           [w = widget_]() { w->refresh(); }},
          {"ca-memory.graph", "Show memory graph", "Memory", "", "memory graph links related",
           [w = widget_]() {
             w->show_tab(CaMemoryWidget::kGraphTab);
             w->load_graph();
           }}};
}

}  // namespace rp::dashboard::agents
