#include "dashboard/screens/workbench/workbench_widget.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QFile>
#include <QFileDialog>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QSaveFile>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>

#include "dashboard/screens/workbench/workbench_canvas.hpp"

#if defined(RP_WORKBENCH_HAS_API_CLIENT)
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::workbench {

namespace {

bool write_text_atomic(const QString& path, const std::string& content, QString* error) {
  QSaveFile f(path);
  if (!f.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
    if (error) *error = f.errorString();
    return false;
  }
  const QByteArray bytes = QByteArray::fromStdString(content);
  if (f.write(bytes) != bytes.size() || !f.commit()) {
    if (error) *error = f.errorString();
    return false;
  }
  return true;
}

bool read_text_file(const QString& path, std::string* out, QString* error) {
  QFile f(path);
  if (!f.open(QIODevice::ReadOnly)) {
    if (error) *error = f.errorString();
    return false;
  }
  if (out) *out = f.readAll().toStdString();
  return true;
}

bool is_terminal_status(const std::string& s) {
  return s == "done" || s == "failed" || s == "cancelled" || s == "error" || s == "completed";
}

}  // namespace

WorkbenchWidget::WorkbenchWidget(QWidget* parent)
    : QWidget(parent), catalog_(make_starter_catalog()) {
  poll_timer_ = new QTimer(this);
  poll_timer_->setInterval(500);
  connect(poll_timer_, &QTimer::timeout, this, &WorkbenchWidget::poll_active_run);

  build_ui();
  load_starter_graph(WorkbenchMode::MlModel);
}

void WorkbenchWidget::set_status_callback(std::function<void(const std::string&)> cb) {
  status_cb_ = std::move(cb);
}

void WorkbenchWidget::set_api_client(rp::dashboard::ApiClient* api) { api_ = api; }

void WorkbenchWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(8, 8, 8, 8);
  root->setSpacing(6);

  // Top toolbar row 1: Mode, Run name, File I/O, Run/Stop.
  auto* bar = new QHBoxLayout();
  bar->setSpacing(6);

  auto* mode_lbl = new QLabel(QStringLiteral("Mode:"), this);
  mode_combo_ = new QComboBox(this);
  mode_combo_->addItem(QStringLiteral("ML Model (DAG)"), static_cast<int>(WorkbenchMode::MlModel));
  mode_combo_->addItem(QStringLiteral("Solver (Composition)"),
                       static_cast<int>(WorkbenchMode::Solver));
  connect(mode_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          &WorkbenchWidget::on_mode_combo_changed);

  auto* run_lbl = new QLabel(QStringLiteral("Run name:"), this);
  run_name_edit_ = new QLineEdit(this);
  run_name_edit_->setMaximumWidth(180);
  run_name_edit_->setPlaceholderText(QStringLiteral("workbench_run"));
  connect(run_name_edit_, &QLineEdit::textChanged, this, [this](const QString& txt) {
    graph_.name = txt.trimmed().toStdString();
    refresh_validation_and_preview();
  });

  auto* catalog_btn = new QPushButton(QStringLiteral("Catalog…"), this);
  catalog_btn->setToolTip(QStringLiteral("Load L0 rp-component-catalog@1 JSON"));
  connect(catalog_btn, &QPushButton::clicked, this, &WorkbenchWidget::on_load_catalog_clicked);

  auto* open_btn = new QPushButton(QStringLiteral("Open…"), this);
  connect(open_btn, &QPushButton::clicked, this, &WorkbenchWidget::on_open_graph_clicked);

  auto* save_btn = new QPushButton(QStringLiteral("Save…"), this);
  connect(save_btn, &QPushButton::clicked, this, &WorkbenchWidget::on_save_graph_clicked);

  auto* starter_btn = new QPushButton(QStringLiteral("Starter"), this);
  starter_btn->setToolTip(QStringLiteral("Load starter example graph for the active mode"));
  connect(starter_btn, &QPushButton::clicked, this, [this]() { load_starter_graph(graph_.mode); });

  dry_run_cb_ = new QCheckBox(QStringLiteral("Dry-Run"), this);
  dry_run_cb_->setChecked(true);
  dry_run_cb_->setToolTip(QStringLiteral("Run dry-run by default (no GPU, no side effects)"));

  run_btn_ = new QPushButton(QStringLiteral("Run Graph"), this);
  connect(run_btn_, &QPushButton::clicked, this, [this]() { run_graph(); });

  stop_btn_ = new QPushButton(QStringLiteral("Stop"), this);
  stop_btn_->setEnabled(false);
  connect(stop_btn_, &QPushButton::clicked, this, &WorkbenchWidget::stop_run);

  export_btn_ = new QPushButton(QStringLiteral("Export L2…"), this);
  connect(export_btn_, &QPushButton::clicked, this, &WorkbenchWidget::on_export_l2_clicked);

  bar->addWidget(mode_lbl);
  bar->addWidget(mode_combo_);
  bar->addWidget(run_lbl);
  bar->addWidget(run_name_edit_);
  bar->addSpacing(4);
  bar->addWidget(catalog_btn);
  bar->addWidget(open_btn);
  bar->addWidget(save_btn);
  bar->addWidget(starter_btn);
  bar->addStretch(1);
  bar->addWidget(dry_run_cb_);
  bar->addWidget(run_btn_);
  bar->addWidget(stop_btn_);
  bar->addWidget(export_btn_);
  root->addLayout(bar);

  // Toolbar row 2: Edit, History, Grouping, Layout.
  auto* edit_bar = new QHBoxLayout();
  edit_bar->setSpacing(6);

  undo_btn_ = new QPushButton(QStringLiteral("Undo"), this);
  undo_btn_->setToolTip(QStringLiteral("Undo (Ctrl+Z)"));
  connect(undo_btn_, &QPushButton::clicked, this, [this]() { undo(); });

  redo_btn_ = new QPushButton(QStringLiteral("Redo"), this);
  redo_btn_->setToolTip(QStringLiteral("Redo (Ctrl+Shift+Z)"));
  connect(redo_btn_, &QPushButton::clicked, this, [this]() { redo(); });

  auto* copy_btn = new QPushButton(QStringLiteral("Copy"), this);
  copy_btn->setToolTip(QStringLiteral("Copy selected nodes & internal edges (Ctrl+C)"));
  connect(copy_btn, &QPushButton::clicked, this, [this]() { copy_selected(); });

  auto* paste_btn = new QPushButton(QStringLiteral("Paste"), this);
  paste_btn->setToolTip(QStringLiteral("Paste clipboard (Ctrl+V)"));
  connect(paste_btn, &QPushButton::clicked, this, [this]() { paste_from_clipboard(); });

  auto* grp_btn = new QPushButton(QStringLiteral("Group"), this);
  grp_btn->setToolTip(QStringLiteral("Group selected nodes into a sub-graph (Ctrl+G)"));
  connect(grp_btn, &QPushButton::clicked, this, [this]() { group_selected(); });

  auto* ungrp_btn = new QPushButton(QStringLiteral("Ungroup"), this);
  ungrp_btn->setToolTip(QStringLiteral("Ungroup selected sub-graph (Ctrl+Shift+G)"));
  connect(ungrp_btn, &QPushButton::clicked, this, [this]() { ungroup_selected(); });

  auto* del_btn = new QPushButton(QStringLiteral("Delete"), this);
  connect(del_btn, &QPushButton::clicked, this, &WorkbenchWidget::delete_selected);

  auto* layout_btn = new QPushButton(QStringLiteral("Auto-Layout"), this);
  connect(layout_btn, &QPushButton::clicked, this, &WorkbenchWidget::auto_layout_graph);

  auto* fit_btn = new QPushButton(QStringLiteral("Fit"), this);
  connect(fit_btn, &QPushButton::clicked, this, &WorkbenchWidget::fit_canvas);

  auto* validate_btn = new QPushButton(QStringLiteral("Validate L0"), this);
  connect(validate_btn, &QPushButton::clicked, this, [this]() { validate_now(); });

  edit_bar->addWidget(undo_btn_);
  edit_bar->addWidget(redo_btn_);
  edit_bar->addSpacing(6);
  edit_bar->addWidget(copy_btn);
  edit_bar->addWidget(paste_btn);
  edit_bar->addWidget(grp_btn);
  edit_bar->addWidget(ungrp_btn);
  edit_bar->addWidget(del_btn);
  edit_bar->addSpacing(6);
  edit_bar->addWidget(layout_btn);
  edit_bar->addWidget(fit_btn);
  edit_bar->addStretch(1);
  edit_bar->addWidget(validate_btn);
  root->addLayout(edit_bar);

  // Main 3-pane splitter: Component Palette | Node Canvas | Inspector / Issues / Export / Run Log.
  main_splitter_ = new QSplitter(Qt::Horizontal, this);

  // Left: L0 Component Palette.
  auto* left_pane = new QWidget(main_splitter_);
  auto* left_lay = new QVBoxLayout(left_pane);
  left_lay->setContentsMargins(0, 0, 0, 0);
  left_lay->setSpacing(4);
  auto* pal_title = new QLabel(QStringLiteral("L0 Components"), left_pane);
  palette_search_ = new QLineEdit(left_pane);
  palette_search_->setPlaceholderText(QStringLiteral("Filter components…"));
  connect(palette_search_, &QLineEdit::textChanged, this, [this]() { rebuild_palette(); });

  palette_list_ = new QListWidget(left_pane);
  connect(palette_list_, &QListWidget::itemDoubleClicked, this, [this](QListWidgetItem* item) {
    if (!item) return;
    add_component_node(item->data(Qt::UserRole).toString().toStdString());
  });

  auto* add_btn = new QPushButton(QStringLiteral("+ Add Selected Node"), left_pane);
  connect(add_btn, &QPushButton::clicked, this, [this]() {
    auto* item = palette_list_->currentItem();
    if (!item) return;
    add_component_node(item->data(Qt::UserRole).toString().toStdString());
  });

  left_lay->addWidget(pal_title);
  left_lay->addWidget(palette_search_);
  left_lay->addWidget(palette_list_, 1);
  left_lay->addWidget(add_btn);

  // Center: Node Canvas.
  canvas_ = new WorkbenchCanvas(main_splitter_);
  connect(canvas_, &WorkbenchCanvas::node_selected, this, [this](const QString& nid) {
    selected_node_id_ = nid.toStdString();
    rebuild_inspector();
  });
  connect(canvas_, &WorkbenchCanvas::node_drag_started, this, [this]() {
    drag_snapshot_armed_ = true;
  });
  connect(canvas_, &WorkbenchCanvas::node_moved, this,
          [this](const QString& nid, double x, double y) {
            if (drag_snapshot_armed_) {
              push_undo_snapshot("Move node");
              drag_snapshot_armed_ = false;
            }
            if (auto* n = graph_.find_node_mut(nid.toStdString())) {
              n->x = x;
              n->y = y;
            }
          });
  connect(canvas_, &WorkbenchCanvas::edge_requested, this,
          [this](const QString& fn, const QString& fp, const QString& tn, const QString& tp) {
            QString err;
            if (!connect_nodes(fn.toStdString(), fp.toStdString(), tn.toStdString(),
                               tp.toStdString(), &err)) {
              set_status(err, true);
            }
          });
  connect(canvas_, &WorkbenchCanvas::delete_requested, this, &WorkbenchWidget::delete_selected);
  connect(canvas_, &WorkbenchCanvas::copy_requested, this, [this]() { copy_selected(); });
  connect(canvas_, &WorkbenchCanvas::paste_requested, this, [this]() { paste_from_clipboard(); });
  connect(canvas_, &WorkbenchCanvas::undo_requested, this, [this]() { undo(); });
  connect(canvas_, &WorkbenchCanvas::redo_requested, this, [this]() { redo(); });
  connect(canvas_, &WorkbenchCanvas::group_requested, this, [this]() { group_selected(); });
  connect(canvas_, &WorkbenchCanvas::ungroup_requested, this, [this]() { ungroup_selected(); });

  // Right: Inspector / Issues / L2 Export / Run Log tabs.
  right_tabs_ = new QTabWidget(main_splitter_);

  auto* params_tab = new QWidget(right_tabs_);
  auto* params_lay = new QVBoxLayout(params_tab);
  params_lay->setContentsMargins(6, 6, 6, 6);
  node_header_label_ = new QLabel(QStringLiteral("Select a node to edit L0 parameters"), params_tab);
  node_header_label_->setWordWrap(true);
  param_scroll_ = new QScrollArea(params_tab);
  param_scroll_->setWidgetResizable(true);
  param_container_ = new QWidget(param_scroll_);
  param_scroll_->setWidget(param_container_);
  params_lay->addWidget(node_header_label_);
  params_lay->addWidget(param_scroll_, 1);

  issues_list_ = new QListWidget(right_tabs_);
  issues_list_->setWordWrap(true);
  connect(issues_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    if (!item) return;
    const QString nid = item->data(Qt::UserRole).toString();
    if (!nid.isEmpty()) canvas_->focus_node(nid.toStdString());
  });

  export_preview_ = new QPlainTextEdit(right_tabs_);
  export_preview_->setReadOnly(true);

  run_log_view_ = new QPlainTextEdit(right_tabs_);
  run_log_view_->setReadOnly(true);
  run_log_view_->setPlaceholderText(QStringLiteral("Click Run Graph to launch a dry-run…"));

  right_tabs_->addTab(params_tab, QStringLiteral("Params"));
  right_tabs_->addTab(issues_list_, QStringLiteral("Issues (0)"));
  right_tabs_->addTab(export_preview_, QStringLiteral("L2 Export"));
  right_tabs_->addTab(run_log_view_, QStringLiteral("Run Log"));

  main_splitter_->addWidget(left_pane);
  main_splitter_->addWidget(canvas_);
  main_splitter_->addWidget(right_tabs_);
  main_splitter_->setSizes({210, 620, 340});
  root->addWidget(main_splitter_, 1);

  status_label_ = new QLabel(QStringLiteral("Ready"), this);
  root->addWidget(status_label_);
  refresh_history_buttons();
}

void WorkbenchWidget::push_undo_snapshot(const std::string& label) {
  history_.push(graph_, label);
  refresh_history_buttons();
}

void WorkbenchWidget::refresh_history_buttons() {
  if (undo_btn_) undo_btn_->setEnabled(history_.can_undo());
  if (redo_btn_) redo_btn_->setEnabled(history_.can_redo());
}

bool WorkbenchWidget::undo() {
  if (!history_.undo(&graph_)) return false;
  selected_node_id_ = graph_.nodes.empty() ? "" : graph_.nodes.front().id;
  {
    const QSignalBlocker b1(mode_combo_);
    mode_combo_->setCurrentIndex(graph_.mode == WorkbenchMode::MlModel ? 0 : 1);
    const QSignalBlocker b2(run_name_edit_);
    run_name_edit_->setText(QString::fromStdString(graph_.name));
  }
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  if (!selected_node_id_.empty()) canvas_->select_node(selected_node_id_);
  rebuild_inspector();
  refresh_validation_and_preview();
  refresh_history_buttons();
  set_status(QStringLiteral("Undo applied"));
  return true;
}

bool WorkbenchWidget::redo() {
  if (!history_.redo(&graph_)) return false;
  selected_node_id_ = graph_.nodes.empty() ? "" : graph_.nodes.front().id;
  {
    const QSignalBlocker b1(mode_combo_);
    mode_combo_->setCurrentIndex(graph_.mode == WorkbenchMode::MlModel ? 0 : 1);
    const QSignalBlocker b2(run_name_edit_);
    run_name_edit_->setText(QString::fromStdString(graph_.name));
  }
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  if (!selected_node_id_.empty()) canvas_->select_node(selected_node_id_);
  rebuild_inspector();
  refresh_validation_and_preview();
  refresh_history_buttons();
  set_status(QStringLiteral("Redo applied"));
  return true;
}

void WorkbenchWidget::select_nodes(const std::vector<std::string>& node_ids) {
  canvas_->select_nodes(node_ids);
  selected_node_id_ = node_ids.empty() ? "" : node_ids.front();
  rebuild_inspector();
}

bool WorkbenchWidget::copy_selected() {
  auto nids = canvas_->selected_node_ids();
  if (nids.empty() && !selected_node_id_.empty()) nids.push_back(selected_node_id_);
  if (nids.empty()) {
    set_status(QStringLiteral("Select one or more nodes to copy"), true);
    return false;
  }
  clipboard_ = copy_selection(graph_, nids);
  set_status(QStringLiteral("Copied %1 node(s), %2 edge(s)")
                 .arg(clipboard_.nodes.size())
                 .arg(clipboard_.edges.size()));
  return !clipboard_.empty();
}

std::vector<std::string> WorkbenchWidget::paste_from_clipboard() {
  if (clipboard_.empty()) {
    set_status(QStringLiteral("Clipboard is empty"), true);
    return {};
  }
  if (clipboard_.mode != graph_.mode) {
    set_status(QStringLiteral("Cannot paste across different modes (ML Model vs Solver)"), true);
    return {};
  }
  push_undo_snapshot("Paste nodes");
  auto created = paste_clipboard(graph_, clipboard_, 36.0, 36.0);
  canvas_->rebuild();
  select_nodes(created);
  refresh_validation_and_preview();
  set_status(QStringLiteral("Pasted %1 node(s)").arg(created.size()));
  return created;
}

std::string WorkbenchWidget::group_selected(const std::string& label) {
  auto nids = canvas_->selected_node_ids();
  if (nids.empty() && !selected_node_id_.empty()) nids.push_back(selected_node_id_);
  if (nids.empty()) {
    set_status(QStringLiteral("Select one or more nodes to group into a sub-graph"), true);
    return "";
  }
  push_undo_snapshot("Group sub-graph");
  const std::string gid = create_group(graph_, nids, label);
  canvas_->rebuild();
  select_nodes(nids);
  refresh_validation_and_preview();
  set_status(QStringLiteral("Grouped %1 node(s) into %2")
                 .arg(nids.size())
                 .arg(QString::fromStdString(gid)));
  return gid;
}

bool WorkbenchWidget::ungroup_selected() {
  std::string gid = canvas_->selected_group_id();
  if (gid.empty()) {
    // Also allow ungrouping by selecting any member node.
    auto nids = canvas_->selected_node_ids();
    if (nids.empty() && !selected_node_id_.empty()) nids.push_back(selected_node_id_);
    for (const auto& nid : nids) {
      for (const auto& g : graph_.groups) {
        if (std::find(g.node_ids.begin(), g.node_ids.end(), nid) != g.node_ids.end()) {
          gid = g.id;
          break;
        }
      }
      if (!gid.empty()) break;
    }
  }
  if (gid.empty()) {
    set_status(QStringLiteral("Select a sub-graph group or member node to ungroup"), true);
    return false;
  }
  push_undo_snapshot("Ungroup sub-graph");
  const bool ok = ungroup(graph_, gid);
  canvas_->rebuild();
  refresh_validation_and_preview();
  if (ok) set_status(QStringLiteral("Ungrouped %1").arg(QString::fromStdString(gid)));
  return ok;
}

void WorkbenchWidget::set_mode(WorkbenchMode mode, bool load_starter) {
  if (load_starter) {
    load_starter_graph(mode);
    return;
  }
  push_undo_snapshot("Switch mode");
  graph_.mode = mode;
  {
    const QSignalBlocker block(mode_combo_);
    mode_combo_->setCurrentIndex(mode == WorkbenchMode::MlModel ? 0 : 1);
  }
  canvas_->clear_node_statuses();
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  rebuild_inspector();
  refresh_validation_and_preview();
}

void WorkbenchWidget::load_starter_graph(WorkbenchMode mode) {
  if (!graph_.nodes.empty()) push_undo_snapshot("Load starter");
  graph_ = (mode == WorkbenchMode::MlModel) ? make_ml_starter_graph(catalog_)
                                            : make_solver_starter_graph(catalog_);
  selected_node_id_ = graph_.nodes.empty() ? "" : graph_.nodes.front().id;
  {
    const QSignalBlocker b1(mode_combo_);
    mode_combo_->setCurrentIndex(mode == WorkbenchMode::MlModel ? 0 : 1);
    const QSignalBlocker b2(run_name_edit_);
    run_name_edit_->setText(QString::fromStdString(graph_.name));
  }
  canvas_->clear_node_statuses();
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  if (!selected_node_id_.empty()) canvas_->select_node(selected_node_id_);
  rebuild_inspector();
  refresh_validation_and_preview();
  set_status(QStringLiteral("Loaded %1 starter graph (%2 nodes)")
                 .arg(mode == WorkbenchMode::MlModel ? QStringLiteral("ML-Model")
                                                     : QStringLiteral("Solver"))
                 .arg(graph_.nodes.size()));
}

void WorkbenchWidget::rebuild_palette() {
  palette_list_->clear();
  const QString filter = palette_search_->text().trimmed().toLower();
  for (const auto& c : catalog_.components) {
    const bool matches_mode = (graph_.mode == WorkbenchMode::MlModel) ? is_graph_kind(c.kind)
                                                                      : is_solver_kind(c.kind);
    if (!matches_mode) continue;
    const QString label = QString::fromStdString(c.name + " [" + kind_to_string(c.kind) + "]");
    if (!filter.isEmpty() && !label.toLower().contains(filter) &&
        !QString::fromStdString(c.id).toLower().contains(filter)) {
      continue;
    }
    auto* item = new QListWidgetItem(label, palette_list_);
    item->setData(Qt::UserRole, QString::fromStdString(c.id));
    item->setToolTip(QString::fromStdString(c.factory + "\n" + c.description));
  }
}

void WorkbenchWidget::rebuild_inspector() {
  auto* form = qobject_cast<QFormLayout*>(param_container_->layout());
  if (!form) {
    if (QLayout* old_layout = param_container_->layout()) {
      while (old_layout->count() > 0) {
        QLayoutItem* child = old_layout->takeAt(0);
        if (!child) break;
        delete child->widget();
        delete child;
      }
      delete old_layout;
    }
    form = new QFormLayout(param_container_);
    form->setContentsMargins(6, 6, 6, 6);
    form->setSpacing(6);
  } else {
    // QFormLayout::takeAt(0) on an empty form prints "Invalid index 0".
    // removeRow(0) drops the label and field together while rows remain.
    while (form->rowCount() > 0) form->removeRow(0);
  }

  GraphNode* node = graph_.find_node_mut(selected_node_id_);
  if (!node) {
    node_header_label_->setText(QStringLiteral("Select a node to edit L0 parameters"));
    return;
  }
  const ComponentSpec* spec = catalog_.find(node->component_id);
  if (!spec) {
    node_header_label_->setText(
        QString::fromStdString("Unknown component: " + node->component_id));
    return;
  }

  node_header_label_->setText(QString::fromStdString(
      node->label + " (" + node->id + " · " + kind_to_string(spec->kind) + ")\n" + spec->factory));

  auto* lbl_edit = new QLineEdit(QString::fromStdString(node->label), param_container_);
  const std::string nid = node->id;
  connect(lbl_edit, &QLineEdit::editingFinished, this, [this, nid, lbl_edit]() {
    if (auto* n = graph_.find_node_mut(nid)) {
      const std::string next = lbl_edit->text().toStdString();
      if (n->label != next) {
        push_undo_snapshot("Rename node");
        n->label = next;
        canvas_->rebuild();
        canvas_->select_node(nid);
      }
    }
  });
  form->addRow(QStringLiteral("Label"), lbl_edit);

  for (const auto& p : spec->params) {
    const JsonValue cur = node->params.count(p.name)
                              ? node->params[p.name]
                              : p.default_value.value_or(JsonValue::make_null());
    const std::string pname = p.name;

    if (p.type == ParamType::Int) {
      auto* spin = new QSpinBox(param_container_);
      spin->setMinimum(p.low.has_value() ? static_cast<int>(*p.low)
                                         : std::numeric_limits<int>::min());
      spin->setMaximum(p.high.has_value() ? static_cast<int>(*p.high)
                                          : std::numeric_limits<int>::max());
      if (p.step.has_value()) spin->setSingleStep(std::max(1, static_cast<int>(*p.step)));
      spin->setValue(static_cast<int>(cur.as_number(p.low.value_or(0.0))));
      connect(spin, QOverload<int>::of(&QSpinBox::valueChanged), this, [this, nid, pname](int v) {
        if (auto* n = graph_.find_node_mut(nid)) {
          push_undo_snapshot("Edit param " + pname);
          n->params[pname] = JsonValue::make_int(v);
          refresh_validation_and_preview();
        }
      });
      form->addRow(QString::fromStdString(p.name), spin);
    } else if (p.type == ParamType::Float) {
      auto* spin = new QDoubleSpinBox(param_container_);
      spin->setDecimals(6);
      spin->setMinimum(p.low.value_or(-1e9));
      spin->setMaximum(p.high.value_or(1e9));
      if (p.step.has_value()) spin->setSingleStep(*p.step);
      spin->setValue(cur.as_number(p.low.value_or(0.0)));
      connect(spin, QOverload<double>::of(&QDoubleSpinBox::valueChanged), this,
              [this, nid, pname](double v) {
                if (auto* n = graph_.find_node_mut(nid)) {
                  push_undo_snapshot("Edit param " + pname);
                  n->params[pname] = JsonValue::make_double(v);
                  refresh_validation_and_preview();
                }
              });
      form->addRow(QString::fromStdString(p.name), spin);
    } else if (p.type == ParamType::Bool) {
      auto* cb = new QCheckBox(param_container_);
      cb->setChecked(cur.is_bool() ? cur.bool_val : false);
      connect(cb, &QCheckBox::toggled, this, [this, nid, pname](bool v) {
        if (auto* n = graph_.find_node_mut(nid)) {
          push_undo_snapshot("Edit param " + pname);
          n->params[pname] = JsonValue::make_bool(v);
          refresh_validation_and_preview();
        }
      });
      form->addRow(QString::fromStdString(p.name), cb);
    } else if (p.type == ParamType::Categorical) {
      auto* combo = new QComboBox(param_container_);
      int cur_idx = 0;
      for (std::size_t i = 0; i < p.choices.size(); ++i) {
        const std::string txt =
            p.choices[i].is_string() ? p.choices[i].str_val : dump_json(p.choices[i], 0);
        combo->addItem(QString::fromStdString(txt));
        if (cur.is_string() && p.choices[i].is_string() && cur.str_val == p.choices[i].str_val) {
          cur_idx = static_cast<int>(i);
        }
      }
      combo->setCurrentIndex(cur_idx);
      connect(combo, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
              [this, nid, pname, choices = p.choices](int idx) {
                if (idx < 0 || static_cast<std::size_t>(idx) >= choices.size()) return;
                if (auto* n = graph_.find_node_mut(nid)) {
                  push_undo_snapshot("Edit param " + pname);
                  n->params[pname] = choices[static_cast<std::size_t>(idx)];
                  refresh_validation_and_preview();
                }
              });
      form->addRow(QString::fromStdString(p.name), combo);
    } else {
      auto* edit = new QLineEdit(QString::fromStdString(cur.is_string() ? cur.str_val : ""),
                                 param_container_);
      connect(edit, &QLineEdit::editingFinished, this, [this, nid, pname, edit]() {
        if (auto* n = graph_.find_node_mut(nid)) {
          push_undo_snapshot("Edit param " + pname);
          n->params[pname] = JsonValue::make_string(edit->text().toStdString());
          refresh_validation_and_preview();
        }
      });
      form->addRow(QString::fromStdString(p.name), edit);
    }
  }
}

void WorkbenchWidget::refresh_validation_and_preview() {
  issues_ = validate_graph(graph_, catalog_);
  issues_list_->clear();
  int err_count = 0;
  for (const auto& iss : issues_) {
    const bool is_err = (iss.severity == IssueSeverity::Error);
    if (is_err) ++err_count;
    QString text = QStringLiteral("[%1] %2: %3")
                       .arg(is_err ? QStringLiteral("ERROR") : QStringLiteral("WARN"))
                       .arg(QString::fromStdString(iss.path))
                       .arg(QString::fromStdString(iss.message));
    if (!iss.hint.empty()) {
      text += QStringLiteral("\n  Hint: %1").arg(QString::fromStdString(iss.hint));
    }
    auto* item = new QListWidgetItem(text, issues_list_);
    item->setData(Qt::UserRole, QString::fromStdString(iss.node_id));
    item->setForeground(is_err ? QColor("#e06c75") : QColor("#e5c07b"));
  }
  right_tabs_->setTabText(1, QStringLiteral("Issues (%1)").arg(issues_.size()));
  export_btn_->setEnabled(err_count == 0);
  if (run_btn_) run_btn_->setEnabled(err_count == 0);

  ExportOptions opts;
  opts.run_name = run_name_edit_->text().trimmed().toStdString();
  auto exp = export_l2_config(graph_, catalog_, opts);
  if (exp.ok) {
    export_preview_->setPlainText(QString::fromStdString(exp.json_text));
  } else {
    export_preview_->setPlainText(
        QStringLiteral("// Export blocked: resolve %1 L0 validation error(s) first.")
            .arg(err_count));
  }
}

const std::vector<ValidationIssue>& WorkbenchWidget::validate_now() {
  refresh_validation_and_preview();
  const bool errs = has_errors(issues_);
  set_status(errs ? QStringLiteral("Validation failed (%1 issue(s))").arg(issues_.size())
                  : QStringLiteral("L0 validation OK (%1 warning(s))").arg(issues_.size()),
             errs);
  return issues_;
}

std::string WorkbenchWidget::add_component_node(const std::string& component_id) {
  const ComponentSpec* spec = catalog_.find(component_id);
  if (!spec) {
    set_status(QStringLiteral("Unknown component '%1'").arg(QString::fromStdString(component_id)),
               true);
    return "";
  }
  push_undo_snapshot("Add " + spec->name);
  const std::string id = graph_.next_node_id();
  const double offset = static_cast<double>(graph_.nodes.size()) * 32.0;
  graph_.nodes.push_back(make_node_from_spec(*spec, id, 60.0 + offset, 60.0 + offset));
  selected_node_id_ = id;
  canvas_->rebuild();
  canvas_->select_node(id);
  rebuild_inspector();
  refresh_validation_and_preview();
  set_status(QStringLiteral("Added node %1 (%2)")
                 .arg(QString::fromStdString(id), QString::fromStdString(spec->name)));
  return id;
}

bool WorkbenchWidget::connect_nodes(const std::string& from_node, const std::string& from_port,
                                    const std::string& to_node, const std::string& to_port,
                                    QString* error) {
  const GraphNode* fn = graph_.find_node(from_node);
  const GraphNode* tn = graph_.find_node(to_node);
  if (!fn || !tn) {
    if (error) *error = QStringLiteral("Cannot connect: unknown node");
    return false;
  }
  const ComponentSpec* fs = catalog_.find(fn->component_id);
  const ComponentSpec* ts = catalog_.find(tn->component_id);
  if (!fs || !ts) {
    if (error) *error = QStringLiteral("Cannot connect: unknown component spec");
    return false;
  }

  GraphEdge edge;
  edge.id = graph_.next_edge_id();
  edge.from_node = from_node;
  edge.to_node = to_node;
  if (graph_.mode == WorkbenchMode::MlModel) {
    edge.from_port = from_port;
    edge.to_port = to_port;
  } else {
    edge.role = default_solver_role(ts->kind);
  }

  WorkbenchGraph trial = graph_;
  trial.edges.push_back(edge);
  auto trial_issues = validate_graph(trial, catalog_);
  for (const auto& iss : trial_issues) {
    if (iss.severity == IssueSeverity::Error &&
        (iss.edge_id == edge.id || iss.message.find("cycle") != std::string::npos)) {
      if (error) {
        *error = QString::fromStdString(iss.message + (iss.hint.empty() ? "" : " — " + iss.hint));
      }
      return false;
    }
  }

  push_undo_snapshot("Connect " + from_node + " -> " + to_node);
  graph_.edges.push_back(std::move(edge));
  canvas_->rebuild();
  refresh_validation_and_preview();
  set_status(QStringLiteral("Connected %1 -> %2")
                 .arg(QString::fromStdString(from_node), QString::fromStdString(to_node)));
  return true;
}

void WorkbenchWidget::delete_selected() {
  auto nids = canvas_->selected_node_ids();
  if (!nids.empty()) {
    push_undo_snapshot("Delete nodes");
    std::set<std::string> del_set(nids.begin(), nids.end());
    graph_.nodes.erase(
        std::remove_if(graph_.nodes.begin(), graph_.nodes.end(),
                       [&](const GraphNode& n) { return del_set.count(n.id) > 0; }),
        graph_.nodes.end());
    graph_.edges.erase(
        std::remove_if(graph_.edges.begin(), graph_.edges.end(),
                       [&](const GraphEdge& e) {
                         return del_set.count(e.from_node) > 0 || del_set.count(e.to_node) > 0;
                       }),
        graph_.edges.end());
    prune_empty_groups(graph_);
    selected_node_id_.clear();
    canvas_->rebuild();
    rebuild_inspector();
    refresh_validation_and_preview();
    set_status(QStringLiteral("Deleted %1 node(s)").arg(nids.size()));
    return;
  }
  const std::string eid = canvas_->selected_edge_id();
  if (!eid.empty()) {
    push_undo_snapshot("Delete edge");
    graph_.edges.erase(
        std::remove_if(graph_.edges.begin(), graph_.edges.end(),
                       [&](const GraphEdge& e) { return e.id == eid; }),
        graph_.edges.end());
    canvas_->rebuild();
    refresh_validation_and_preview();
    set_status(QStringLiteral("Deleted edge %1").arg(QString::fromStdString(eid)));
    return;
  }
  const std::string gid = canvas_->selected_group_id();
  if (!gid.empty()) {
    ungroup_selected();
  }
}

bool WorkbenchWidget::is_dry_run_default() const {
  return dry_run_cb_ ? dry_run_cb_->isChecked() : true;
}

void WorkbenchWidget::set_dry_run(bool dry_run) {
  if (dry_run_cb_) dry_run_cb_->setChecked(dry_run);
}

bool WorkbenchWidget::run_graph(QString* error) {
  const bool dry_run = is_dry_run_default();
  ExportOptions opts;
  opts.run_name = run_name_edit_->text().trimmed().toStdString();
  auto payload = build_l2_launch_payload(graph_, catalog_, opts, dry_run, /*gpu=*/false);
  refresh_validation_and_preview();
  if (!payload.ok) {
    const QString msg = QStringLiteral("Cannot run: fix L0 validation errors first");
    if (error) *error = msg;
    set_status(msg, true);
    return false;
  }

  active_log_lines_.clear();
  run_log_view_->clear();
  right_tabs_->setCurrentWidget(run_log_view_);

  // Set all nodes to Queued immediately for crisp visual feedback.
  apply_run_status("queued", {});

#if defined(RP_WORKBENCH_HAS_API_CLIENT)
  if (api_ != nullptr) {
    QJsonParseError jerr{};
    const QJsonDocument doc =
        QJsonDocument::fromJson(QByteArray::fromStdString(payload.json_text), &jerr);
    if (jerr.error != QJsonParseError::NoError || !doc.isObject()) {
      const QString msg = QStringLiteral("Internal JSON error building L2 launch payload");
      if (error) *error = msg;
      set_status(msg, true);
      return false;
    }
    if (stop_btn_) stop_btn_->setEnabled(true);
    set_status(dry_run ? QStringLiteral("Submitting dry-run to /workbench/runs…")
                       : QStringLiteral("Submitting run to /workbench/runs…"));
    QPointer<WorkbenchWidget> guard(this);
    api_->post_json(QStringLiteral("/workbench/runs"), doc.object(),
                    [guard](const rp::dashboard::ApiResponse& resp) {
                      if (!guard) return;
                      if (!resp.ok || !resp.json.isObject()) {
                        guard->apply_run_status("failed", {});
                        guard->run_log_view_->appendPlainText(
                            QStringLiteral("Launch failed: %1").arg(resp.error));
                        guard->set_status(QStringLiteral("Launch failed: %1").arg(resp.error),
                                          true);
                        if (guard->stop_btn_) guard->stop_btn_->setEnabled(false);
                        return;
                      }
                      const QJsonObject obj = resp.json.object();
                      const QJsonObject run_obj =
                          obj.contains("run") ? obj.value("run").toObject() : obj;
                      guard->active_run_id_ = run_obj.value("id").toString();
                      const std::string st =
                          run_obj.value("status").toString(QStringLiteral("queued")).toStdString();
                      guard->run_log_view_->appendPlainText(
                          QStringLiteral("Started run %1 (status=%2)")
                              .arg(guard->active_run_id_, QString::fromStdString(st)));
                      guard->apply_run_status(st, guard->active_log_lines_);
                      if (!guard->active_run_id_.isEmpty() && !is_terminal_status(st)) {
                        guard->poll_timer_->start();
                      } else if (guard->stop_btn_) {
                        guard->stop_btn_->setEnabled(false);
                      }
                    });
    return true;
  }
#endif

  // Offline / detached fallback: deterministic local dry-run stepping every node in topo order.
  if (!dry_run) {
    const QString msg =
        QStringLiteral("Control server not attached; enable Dry-Run or connect to :8877");
    if (error) *error = msg;
    apply_run_status("failed", {});
    set_status(msg, true);
    return false;
  }

  const auto order = topological_order(graph_);
  active_log_lines_.push_back("[workbench] offline dry-run validated against L0 rp-component@1");
  for (const auto& nid : order) {
    active_log_lines_.push_back("[node:" + nid + "] running");
    active_log_lines_.push_back("[node:" + nid + "] done");
  }
  apply_run_status("done", active_log_lines_);
  for (const auto& line : active_log_lines_) {
    run_log_view_->appendPlainText(QString::fromStdString(line));
  }
  set_status(QStringLiteral("Dry-run complete (%1 node(s) OK)").arg(order.size()));
  return true;
}

void WorkbenchWidget::stop_run() {
  poll_timer_->stop();
  if (stop_btn_) stop_btn_->setEnabled(false);
#if defined(RP_WORKBENCH_HAS_API_CLIENT)
  if (api_ != nullptr && !active_run_id_.isEmpty()) {
    const QString path = QStringLiteral("/workbench/runs/%1/stop").arg(active_run_id_);
    QPointer<WorkbenchWidget> guard(this);
    api_->post_json(path, QJsonObject(), [guard](const rp::dashboard::ApiResponse&) {
      if (!guard) return;
      guard->apply_run_status("cancelled", guard->active_log_lines_);
      guard->set_status(QStringLiteral("Run stop requested"));
    });
    return;
  }
#endif
  apply_run_status("cancelled", active_log_lines_);
  set_status(QStringLiteral("Run cancelled"));
}

void WorkbenchWidget::poll_active_run() {
#if defined(RP_WORKBENCH_HAS_API_CLIENT)
  if (api_ == nullptr || active_run_id_.isEmpty()) {
    poll_timer_->stop();
    return;
  }
  const QString run_id = active_run_id_;
  QPointer<WorkbenchWidget> guard(this);
  api_->get_json(QStringLiteral("/workbench/runs/%1").arg(run_id),
                 [guard, run_id](const rp::dashboard::ApiResponse& resp) {
                   if (!guard || guard->active_run_id_ != run_id) return;
                   if (!resp.ok || !resp.json.isObject()) return;
                   const QJsonObject obj = resp.json.object();
                   const QJsonObject run_obj =
                       obj.contains("run") ? obj.value("run").toObject() : obj;
                   const std::string st = run_obj.value("status").toString().toStdString();
                   guard->apply_run_status(st, guard->active_log_lines_);
                   if (is_terminal_status(st)) {
                     guard->poll_timer_->stop();
                     if (guard->stop_btn_) guard->stop_btn_->setEnabled(false);
                     guard->set_status(QStringLiteral("Run %1 finished: %2")
                                           .arg(run_id, QString::fromStdString(st)),
                                       st == "failed" || st == "error");
                   }
                 });
  api_->get_json(QStringLiteral("/workbench/runs/%1/logs").arg(run_id),
                 [guard, run_id](const rp::dashboard::ApiResponse& resp) {
                   if (!guard || guard->active_run_id_ != run_id) return;
                   if (!resp.ok || !resp.json.isObject()) return;
                   const QJsonArray arr = resp.json.object().value("logs").toArray();
                   std::vector<std::string> lines;
                   lines.reserve(static_cast<std::size_t>(arr.size()));
                   for (const auto& v : arr) {
                     if (v.isObject()) {
                       lines.push_back(v.toObject().value("line").toString().toStdString());
                     } else if (v.isString()) {
                       lines.push_back(v.toString().toStdString());
                     }
                   }
                   if (lines.size() != guard->active_log_lines_.size()) {
                     guard->active_log_lines_ = std::move(lines);
                     QString joined;
                     for (const auto& l : guard->active_log_lines_) {
                       joined += QString::fromStdString(l) + "\n";
                     }
                     guard->run_log_view_->setPlainText(joined);
                   }
                 });
#else
  poll_timer_->stop();
#endif
}

void WorkbenchWidget::apply_run_status(const std::string& run_status,
                                       const std::vector<std::string>& log_lines) {
  auto states = derive_node_statuses(graph_, run_status, log_lines);
  canvas_->set_node_statuses(states);
}

NodeRunState WorkbenchWidget::node_run_state(const std::string& node_id) const {
  return canvas_ ? canvas_->node_status(node_id) : NodeRunState::Idle;
}

QString WorkbenchWidget::run_log_text() const {
  return run_log_view_ ? run_log_view_->toPlainText() : QString();
}

void WorkbenchWidget::auto_layout_graph() {
  push_undo_snapshot("Auto-layout");
  auto_layout(graph_);
  canvas_->rebuild();
  canvas_->fit_all();
}

void WorkbenchWidget::fit_canvas() { canvas_->fit_all(); }

void WorkbenchWidget::reset_layout_state() {
  if (main_splitter_) main_splitter_->setSizes({210, 620, 340});
  if (palette_search_) palette_search_->clear();
  fit_canvas();
}

bool WorkbenchWidget::load_catalog_file(const QString& path, QString* error) {
  std::string text;
  if (!read_text_file(path, &text, error)) return false;
  ComponentCatalog loaded;
  std::vector<SpecIssue> spec_issues;
  if (!load_catalog_text(text, &loaded, &spec_issues)) {
    const QString msg = spec_issues.empty()
                            ? QStringLiteral("Invalid L0 catalog file")
                            : QString::fromStdString(spec_issues.front().path + ": " +
                                                     spec_issues.front().message);
    if (error) *error = msg;
    set_status(msg, true);
    return false;
  }
  catalog_ = std::move(loaded);
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  rebuild_inspector();
  refresh_validation_and_preview();
  set_status(QStringLiteral("Loaded L0 catalog (%1 components)").arg(catalog_.components.size()));
  return true;
}

bool WorkbenchWidget::open_graph_file(const QString& path, QString* error) {
  std::string text;
  if (!read_text_file(path, &text, error)) return false;
  WorkbenchGraph loaded;
  std::string perr;
  if (!load_graph_text(text, &loaded, &perr)) {
    const QString msg = QString::fromStdString(perr);
    if (error) *error = msg;
    set_status(msg, true);
    return false;
  }
  push_undo_snapshot("Open graph");
  graph_ = std::move(loaded);
  selected_node_id_ = graph_.nodes.empty() ? "" : graph_.nodes.front().id;
  {
    const QSignalBlocker b1(mode_combo_);
    mode_combo_->setCurrentIndex(graph_.mode == WorkbenchMode::MlModel ? 0 : 1);
    const QSignalBlocker b2(run_name_edit_);
    run_name_edit_->setText(QString::fromStdString(graph_.name));
  }
  canvas_->clear_node_statuses();
  rebuild_palette();
  canvas_->set_graph(&graph_, &catalog_);
  if (!selected_node_id_.empty()) canvas_->select_node(selected_node_id_);
  rebuild_inspector();
  refresh_validation_and_preview();
  set_status(QStringLiteral("Opened graph %1").arg(path));
  return true;
}

bool WorkbenchWidget::save_graph_file(const QString& path, QString* error) {
  const std::string text = dump_json(graph_to_json(graph_), 2) + "\n";
  if (!write_text_atomic(path, text, error)) {
    set_status(error ? *error : QStringLiteral("Save failed"), true);
    return false;
  }
  set_status(QStringLiteral("Saved graph to %1").arg(path));
  return true;
}

bool WorkbenchWidget::export_l2_file(const QString& path, QString* error) {
  ExportOptions opts;
  opts.run_name = run_name_edit_->text().trimmed().toStdString();
  auto exp = export_l2_config(graph_, catalog_, opts);
  refresh_validation_and_preview();
  if (!exp.ok) {
    const QString msg = QStringLiteral("Refused L2 export: fix L0 validation errors first");
    if (error) *error = msg;
    set_status(msg, true);
    return false;
  }
  if (!write_text_atomic(path, exp.json_text + "\n", error)) {
    set_status(error ? *error : QStringLiteral("Export write failed"), true);
    return false;
  }
  set_status(QStringLiteral("Exported L2 config to %1").arg(path));
  return true;
}

QString WorkbenchWidget::export_preview_text() const { return export_preview_->toPlainText(); }

QString WorkbenchWidget::status_text() const { return status_label_->text(); }

void WorkbenchWidget::set_status(const QString& msg, bool is_error) {
  status_label_->setText(msg);
  status_label_->setStyleSheet(is_error ? QStringLiteral("color: #e06c75;")
                                        : QStringLiteral("color: #c8c0d4;"));
  if (status_cb_) status_cb_(msg.toStdString());
}

void WorkbenchWidget::on_mode_combo_changed(int index) {
  const auto m = (index == 0) ? WorkbenchMode::MlModel : WorkbenchMode::Solver;
  if (m != graph_.mode) load_starter_graph(m);
}

void WorkbenchWidget::on_load_catalog_clicked() {
  const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("Load L0 Catalog JSON"),
                                                    QString(), QStringLiteral("JSON (*.json)"));
  if (!path.isEmpty()) load_catalog_file(path);
}

void WorkbenchWidget::on_open_graph_clicked() {
  const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("Open Workbench Graph"),
                                                    QString(), QStringLiteral("JSON (*.json)"));
  if (!path.isEmpty()) open_graph_file(path);
}

void WorkbenchWidget::on_save_graph_clicked() {
  const QString path = QFileDialog::getSaveFileName(this, QStringLiteral("Save Workbench Graph"),
                                                    QStringLiteral("graph.json"),
                                                    QStringLiteral("JSON (*.json)"));
  if (!path.isEmpty()) save_graph_file(path);
}

void WorkbenchWidget::on_export_l2_clicked() {
  const QString path = QFileDialog::getSaveFileName(this, QStringLiteral("Export L2 Run Config"),
                                                    QStringLiteral("workbench_run.json"),
                                                    QStringLiteral("JSON (*.json)"));
  if (!path.isEmpty()) export_l2_file(path);
}

#if RP_WORKBENCH_HAS_SCREEN_IFACE
WorkbenchScreen::WorkbenchScreen(QWidget* parent) : widget_(new WorkbenchWidget(parent)) {}

rp::dashboard::ScreenDescriptor WorkbenchScreen::descriptor() const {
  return {
      "workbench",
      "Graph Builder",
      "Creation & Pipeline",
      "ML-model & solver node editor validated against L0 rp-component@1 with L2 dry-run & export",
  };
}

QWidget* WorkbenchScreen::widget() { return widget_; }

void WorkbenchScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  if (ctx.set_status) widget_->set_status_callback(ctx.set_status);
  if (ctx.api) widget_->set_api_client(ctx.api);
}

std::vector<rp::dashboard::ScreenCommand> WorkbenchScreen::commands() {
  return {
      {"workbench.mode.ml", "Graph Builder: ML Model mode", "Graph Builder", "",
       "ml model layer dag", [this]() { widget_->set_mode(WorkbenchMode::MlModel, true); }},
      {"workbench.mode.solver", "Graph Builder: Solver mode", "Graph Builder", "",
       "solver optim alns cuts", [this]() { widget_->set_mode(WorkbenchMode::Solver, true); }},
      {"workbench.run", "Graph Builder: Run graph (dry-run)", "Graph Builder", "",
       "run dry launch l2", [this]() { widget_->run_graph(); }},
      {"workbench.undo", "Graph Builder: Undo", "Graph Builder", "Ctrl+Z",
       "undo history", [this]() { widget_->undo(); }},
      {"workbench.redo", "Graph Builder: Redo", "Graph Builder", "Ctrl+Shift+Z",
       "redo history", [this]() { widget_->redo(); }},
      {"workbench.group", "Graph Builder: Group selected nodes", "Graph Builder", "Ctrl+G",
       "group subgraph", [this]() { widget_->group_selected(); }},
      {"workbench.ungroup", "Graph Builder: Ungroup sub-graph", "Graph Builder", "Ctrl+Shift+G",
       "ungroup subgraph", [this]() { widget_->ungroup_selected(); }},
      {"workbench.validate", "Graph Builder: Validate L0 graph", "Graph Builder", "",
       "validate l0 spec", [this]() { widget_->validate_now(); }},
      {"workbench.layout", "Graph Builder: Auto-layout graph", "Graph Builder", "",
       "layout fit", [this]() { widget_->auto_layout_graph(); }},
  };
}

std::vector<rp::dashboard::ShortcutHint> WorkbenchScreen::shortcuts() const {
  return {
      {"Ctrl+Z / Ctrl+Shift+Z", "Undo / Redo graph edits", "Graph Builder"},
      {"Ctrl+C / Ctrl+V", "Copy / Paste selected nodes & internal edges", "Graph Builder"},
      {"Ctrl+G / Ctrl+Shift+G", "Group / Ungroup sub-graph", "Graph Builder"},
      {"Del", "Delete selected node(s), edge, or group", "Graph Builder"},
      {"Wheel", "Zoom canvas in or out", "Graph Builder"},
  };
}

void WorkbenchScreen::on_layout_reset() { widget_->reset_layout_state(); }
#endif

}  // namespace rp::dashboard::workbench
