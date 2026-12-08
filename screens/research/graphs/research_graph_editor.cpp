#include "dashboard/screens/research/graphs/research_graph_editor.hpp"

#include <QAction>
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QCoreApplication>
#include <QDir>
#include <QDoubleSpinBox>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QFontMetricsF>
#include <QFormLayout>
#include <QGraphicsItem>
#include <QGraphicsPathItem>
#include <QGraphicsScene>
#include <QGraphicsSceneMouseEvent>
#include <QGraphicsSimpleTextItem>
#include <QGraphicsView>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QLocale>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPainter>
#include <QPainterPath>
#include <QPlainTextEdit>
#include <QRegularExpressionValidator>
#include <QSaveFile>
#include <QScrollArea>
#include <QSpinBox>
#include <QSplitter>
#include <QStyleOptionGraphicsItem>
#include <QTabWidget>
#include <QThread>
#include <QToolBar>
#include <QUrl>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <climits>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <set>

#include "dashboard/core/server_config.hpp"

namespace rp::dashboard::research_graphs {

namespace {

constexpr int kObjectInfoTimeoutMs = 5000;
const QString kOfflineText = QStringLiteral("ComfyUI offline — no type info");

QString qs(const std::string& s) { return QString::fromStdString(s); }
std::string ss(const QString& s) { return s.toStdString(); }

QColor category_color(NodeCategory c) {
  switch (c) {
    case NodeCategory::Loader: return QColor(0x4f, 0x7f, 0xbf);
    case NodeCategory::Conditioning: return QColor(0xc9, 0xa2, 0x27);
    case NodeCategory::Sampling: return QColor(0xc0, 0x50, 0x3a);
    case NodeCategory::LatentImage: return QColor(0x8a, 0x6c, 0xc8);
    case NodeCategory::Adapter: return QColor(0x3f, 0x9f, 0x8f);
    case NodeCategory::Output: return QColor(0x6a, 0xa8, 0x48);
    case NodeCategory::Other: return QColor(0x80, 0x80, 0x80);
  }
  return QColor(0x80, 0x80, 0x80);
}

const LayoutParams& layout_params() {
  static const LayoutParams p{};
  return p;
}

bool fits_int(const std::string& literal, long long* out) {
  try {
    size_t used = 0;
    const long long v = std::stoll(literal, &used);
    if (used != literal.size() || v < INT_MIN || v > INT_MAX) return false;
    *out = v;
    return true;
  } catch (...) {
    return false;
  }
}

int decimals_of(const std::string& literal) {
  const auto dot = literal.find('.');
  if (dot == std::string::npos || literal.find_first_of("eE") != std::string::npos) return 2;
  return std::clamp(static_cast<int>(literal.size() - dot - 1), 2, 10);
}

bool read_text_file(const QString& path, std::string* out, QString* error) {
  std::ifstream in(std::filesystem::path(path.toStdString()), std::ios::binary);
  if (!in) {
    if (error) *error = QStringLiteral("Cannot read %1").arg(path);
    return false;
  }
  out->assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
  return true;
}

}  // namespace

// ---------------------------------------------------------------------------
// Scene items
// ---------------------------------------------------------------------------
class GraphEdgeItem;

class GraphNodeItem : public QGraphicsItem {
 public:
  GraphNodeItem(const Workflow* wf, const ObjectInfo* info, const std::string& id, const NodeLayout& nl)
      : wf_(wf), info_(info), id_(id), w_(nl.width), h_(nl.height) {
    setFlags(ItemIsSelectable | ItemIsMovable | ItemSendsGeometryChanges);
    setPos(nl.x, nl.y);
    setZValue(1);
    const GraphNode* n = wf_->node(id_);
    if (n) setToolTip(qs("node " + n->id + "\n" + n->class_type + "\n" + category_name(n->category)));
  }

  QRectF boundingRect() const override { return QRectF(-6, -6, w_ + 12, h_ + 12); }

  const std::string& id() const { return id_; }
  void set_has_error(bool e) {
    if (e != has_error_) {
      has_error_ = e;
      update();
    }
  }
  void add_edge(GraphEdgeItem* e) { edges_.push_back(e); }

  // Port positions in item coordinates.
  QPointF input_port(const std::string& input) const {
    const GraphNode* n = wf_->node(id_);
    const auto& p = layout_params();
    int row = 0;
    if (n) {
      for (size_t i = 0; i < n->inputs.size(); ++i) {
        if (n->inputs[i].name == input) row = static_cast<int>(i);
      }
    }
    return {0, p.header_height + (row + 0.5) * p.row_height};
  }
  QPointF output_port(long long index) const {
    const auto& p = layout_params();
    const double y = p.header_height + (static_cast<double>(std::max(0LL, index)) + 0.5) * p.row_height;
    return {w_, std::min(y, h_ - 6)};
  }

  void paint(QPainter* painter, const QStyleOptionGraphicsItem*, QWidget*) override {
    const GraphNode* n = wf_->node(id_);
    if (!n) return;
    const auto& p = layout_params();
    const QColor cat = category_color(n->category);
    painter->setRenderHint(QPainter::Antialiasing, true);

    QPainterPath body;
    body.addRoundedRect(QRectF(0, 0, w_, h_), 7, 7);
    painter->fillPath(body, QColor(0x24, 0x1b, 0x17));
    // Header band.
    painter->save();
    painter->setClipPath(body);
    painter->fillRect(QRectF(0, 0, w_, p.header_height - 6), cat.darker(170));
    painter->fillRect(QRectF(0, 0, 5, h_), cat);
    painter->restore();

    QPen border(isSelected() ? QColor(0xff, 0xe9, 0xb0) : (has_error_ ? QColor(0xff, 0x55, 0x44) : cat),
                isSelected() ? 2.6 : (has_error_ ? 2.2 : 1.3));
    painter->setPen(border);
    painter->drawPath(body);

    QFont f = painter->font();
    f.setPointSizeF(9.5);
    f.setBold(true);
    painter->setFont(f);
    painter->setPen(QColor(0xf4, 0xea, 0xdc));
    const QFontMetricsF fm(f);
    const QString title = qs("#" + n->id + "  " + n->label());
    painter->drawText(QPointF(12, 17), fm.elidedText(title, Qt::ElideRight, w_ - 20));
    f.setBold(false);
    f.setPointSizeF(8);
    painter->setFont(f);
    const QFontMetricsF fm2(f);
    painter->setPen(QColor(0xc8, 0xb8, 0xa4));
    const std::string sub = n->title.empty() ? std::string(category_name(n->category))
                                             : n->class_type + "  ·  " + category_name(n->category);
    painter->drawText(QPointF(12, 32), fm2.elidedText(qs(sub), Qt::ElideRight, w_ - 20));

    // Input rows.
    for (size_t i = 0; i < n->inputs.size(); ++i) {
      const auto& in = n->inputs[i];
      const double y = p.header_height + static_cast<double>(i) * p.row_height;
      const double base = y + p.row_height * 0.72;
      if (in.is_link) {
        const GraphNode* src = wf_->node(in.link_node);
        const QColor pc = src ? category_color(src->category) : QColor(0xff, 0x55, 0x44);
        painter->setPen(Qt::NoPen);
        painter->setBrush(pc);
        painter->drawEllipse(QPointF(0, y + p.row_height / 2), 4, 4);
        painter->setPen(QColor(0xd9, 0xcc, 0xbb));
        const QString t = qs(in.name + "  ← " + in.link_node + "[" + std::to_string(in.link_output) + "]");
        painter->drawText(QPointF(12, base), fm2.elidedText(t, Qt::ElideRight, w_ - 24));
      } else {
        painter->setPen(QColor(0x9c, 0x8e, 0x80));
        const QString name = qs(in.name);
        const double nw = std::min(fm2.horizontalAdvance(name), (w_ - 24) * 0.5);
        painter->drawText(QPointF(12, base), fm2.elidedText(name, Qt::ElideRight, nw));
        painter->setPen(QColor(0xf0, 0xe2, 0xd0));
        std::string val = in.display;
        std::replace(val.begin(), val.end(), '\n', ' ');
        const QString v = fm2.elidedText(qs(val), Qt::ElideRight, w_ - 30 - nw);
        painter->drawText(QPointF(w_ - 10 - fm2.horizontalAdvance(v), base), v);
      }
    }
    // Output ports.
    int outs = used_output_count(*wf_, id_);
    if (const ClassSpec* spec = info_ ? info_->find(n->class_type) : nullptr) {
      outs = std::max(outs, static_cast<int>(spec->outputs.size()));
    }
    painter->setPen(Qt::NoPen);
    painter->setBrush(cat.lighter(120));
    for (int k = 0; k < outs; ++k) {
      const QPointF pt = output_port(k);
      if (pt.y() > h_ - 6 && k > 0) break;
      painter->drawEllipse(pt, 4, 4);
    }
  }

 protected:
  QVariant itemChange(GraphicsItemChange change, const QVariant& value) override;

 private:
  const Workflow* wf_;
  const ObjectInfo* info_;
  std::string id_;
  double w_;
  double h_;
  bool has_error_ = false;
  std::vector<GraphEdgeItem*> edges_;
};

class GraphEdgeItem : public QGraphicsPathItem {
 public:
  GraphEdgeItem(GraphNodeItem* from, long long out_index, GraphNodeItem* to, std::string input, const QColor& color,
                const QString& label)
      : from_(from), to_(to), out_index_(out_index), input_(std::move(input)) {
    setZValue(0);
    QPen pen(QColor(color.red(), color.green(), color.blue(), 190), 1.8);
    pen.setCapStyle(Qt::RoundCap);
    setPen(pen);
    label_ = new QGraphicsSimpleTextItem(label, this);
    QFont f = label_->font();
    f.setPointSizeF(7.5);
    label_->setFont(f);
    label_->setBrush(color.lighter(140));
    adjust();
  }

  void adjust() {
    const QPointF a = from_->mapToScene(from_->output_port(out_index_));
    const QPointF b = to_->mapToScene(to_->input_port(input_));
    const double dx = std::max(60.0, std::abs(b.x() - a.x()) * 0.5);
    QPainterPath path(a);
    path.cubicTo(a + QPointF(dx, 0), b - QPointF(dx, 0), b);
    setPath(path);
    label_->setPos(a + QPointF(7, -13));
  }

 private:
  GraphNodeItem* from_;
  GraphNodeItem* to_;
  long long out_index_;
  std::string input_;
  QGraphicsSimpleTextItem* label_ = nullptr;
};

QVariant GraphNodeItem::itemChange(GraphicsItemChange change, const QVariant& value) {
  if (change == ItemPositionHasChanged) {
    for (auto* e : edges_) e->adjust();
  }
  return QGraphicsItem::itemChange(change, value);
}

class GraphCanvasView : public QGraphicsView {
 public:
  explicit GraphCanvasView(QGraphicsScene* scene, QWidget* parent) : QGraphicsView(scene, parent) {
    setRenderHint(QPainter::Antialiasing, true);
    setDragMode(QGraphicsView::ScrollHandDrag);
    setTransformationAnchor(QGraphicsView::AnchorUnderMouse);
    setViewportUpdateMode(QGraphicsView::BoundingRectViewportUpdate);
    setBackgroundBrush(QColor(0x16, 0x10, 0x0d));
    setObjectName(QStringLiteral("researchGraphView"));
  }

  void zoom_by(double factor) {
    const double current = transform().m11();
    const double next = std::clamp(current * factor, 0.08, 4.0);
    scale(next / current, next / current);
  }

 protected:
  void wheelEvent(QWheelEvent* event) override {
    const double steps = event->angleDelta().y() / 120.0;
    if (steps == 0) {
      QGraphicsView::wheelEvent(event);
      return;
    }
    zoom_by(std::pow(1.15, steps));
    event->accept();
  }
};

// ---------------------------------------------------------------------------
// Editor
// ---------------------------------------------------------------------------
ResearchGraphEditor::ResearchGraphEditor(QWidget* parent, bool fetch_object_info) : QWidget(parent) {
  setObjectName(QStringLiteral("researchGraphEditor"));
  workflows_dir_ = default_workflows_dir();
  nam_ = new QNetworkAccessManager(this);
  build_ui();
  if (fetch_object_info) {
    reload_object_info();
  } else {
    set_info_status(kOfflineText);
  }
}

ResearchGraphEditor::~ResearchGraphEditor() {
  // Children die after this body; a selected item emits selectionChanged
  // when the scene clears, and form editors must not commit into a dying
  // editor.
  rebuilding_form_ = true;
  loaded_ = false;
  if (scene_) {
    QObject::disconnect(scene_, nullptr, this, nullptr);
    delete scene_;
    scene_ = nullptr;
  }
  ++info_generation_;
  if (reply_) reply_->abort();
  for (QThread* t : workers_) {
    t->wait();
    delete t;
  }
  workers_.clear();
}

QString ResearchGraphEditor::default_workflows_dir() const {
  std::filesystem::path exe;
  if (QCoreApplication::instance()) exe = ss(QCoreApplication::applicationFilePath());
  std::error_code ec;
  const auto root = resolve_repo_root(std::filesystem::current_path(ec), exe);
  if (!root.empty()) {
    const auto dir = root / "pipeline" / "data" / "comfyui" / "workflows";
    if (std::filesystem::is_directory(dir, ec)) return qs(dir.string());
  }
  return QDir::homePath();
}

QString ResearchGraphEditor::object_info_base_url() const {
  QString base = qEnvironmentVariable("COMFYUI_URL").trimmed();
  if (base.isEmpty()) base = QStringLiteral("http://127.0.0.1:8188");
  while (base.endsWith('/')) base.chop(1);
  return base;
}

void ResearchGraphEditor::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(0);

  auto* bar = new QToolBar(this);
  bar->setObjectName(QStringLiteral("researchGraphToolbar"));
  bar->setToolButtonStyle(Qt::ToolButtonTextOnly);
  auto* open = bar->addAction(tr("Open…"));
  open->setObjectName(QStringLiteral("actionOpen"));
  open->setShortcut(QKeySequence::Open);
  open->setShortcutContext(Qt::WidgetWithChildrenShortcut);
  save_action_ = bar->addAction(tr("Save As…"));
  save_action_->setObjectName(QStringLiteral("actionSaveAs"));
  save_action_->setShortcut(QKeySequence::SaveAs);
  save_action_->setShortcutContext(Qt::WidgetWithChildrenShortcut);
  save_action_->setEnabled(false);
  bar->addSeparator();
  auto* validate = bar->addAction(tr("Validate"));
  validate->setObjectName(QStringLiteral("actionValidate"));
  auto* reload = bar->addAction(tr("Reload object_info"));
  reload->setObjectName(QStringLiteral("actionReloadObjectInfo"));
  auto* fit = bar->addAction(tr("Fit"));
  fit->setObjectName(QStringLiteral("actionFit"));
  fit->setShortcut(QKeySequence(Qt::Key_F));
  fit->setShortcutContext(Qt::WidgetWithChildrenShortcut);
  addActions({open, save_action_, fit});
  bar->addSeparator();
  file_label_ = new QLabel(tr("No workflow open"), bar);
  file_label_->setObjectName(QStringLiteral("researchGraphFile"));
  file_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  bar->addWidget(file_label_);
  root->addWidget(bar);

  connect(open, &QAction::triggered, this, &ResearchGraphEditor::on_open);
  connect(save_action_, &QAction::triggered, this, &ResearchGraphEditor::on_save_as);
  connect(validate, &QAction::triggered, this, [this] {
    validate_now();
    if (tabs_) tabs_->setCurrentIndex(0);
    if (!loaded_) set_status(tr("Nothing to validate"));
  });
  connect(reload, &QAction::triggered, this, &ResearchGraphEditor::reload_object_info);
  connect(fit, &QAction::triggered, this, &ResearchGraphEditor::fit_to_view);

  auto* split = new QSplitter(Qt::Horizontal, this);
  scene_ = new QGraphicsScene(this);
  view_ = new GraphCanvasView(scene_, split);
  split->addWidget(view_);
  connect(scene_, &QGraphicsScene::selectionChanged, this, &ResearchGraphEditor::on_selection_changed);

  auto* side = new QSplitter(Qt::Vertical, split);
  form_scroll_ = new QScrollArea(side);
  form_scroll_->setObjectName(QStringLiteral("researchGraphForm"));
  form_scroll_->setWidgetResizable(true);
  side->addWidget(form_scroll_);
  tabs_ = new QTabWidget(side);
  issues_list_ = new QListWidget(tabs_);
  issues_list_->setObjectName(QStringLiteral("researchGraphIssues"));
  changes_list_ = new QListWidget(tabs_);
  changes_list_->setObjectName(QStringLiteral("researchGraphChanges"));
  tabs_->addTab(issues_list_, tr("Issues"));
  tabs_->addTab(changes_list_, tr("Changes"));
  side->addWidget(tabs_);
  side->setStretchFactor(0, 3);
  side->setStretchFactor(1, 2);
  side->setSizes({520, 240});
  side->setMinimumWidth(300);
  side->setMaximumWidth(560);
  split->addWidget(side);
  split->setStretchFactor(0, 1);
  split->setStretchFactor(1, 0);
  split->setCollapsible(0, false);
  split->setSizes({900, 380});
  root->addWidget(split, 1);

  auto jump = [this](QListWidgetItem* item) {
    const QString id = item ? item->data(Qt::UserRole).toString() : QString();
    if (!id.isEmpty()) select_node(id);
  };
  connect(issues_list_, &QListWidget::itemActivated, this, jump);
  connect(changes_list_, &QListWidget::itemActivated, this, jump);

  // Legend + status line.
  auto* foot = new QWidget(this);
  auto* fl = new QHBoxLayout(foot);
  fl->setContentsMargins(8, 3, 8, 3);
  QString legend;
  for (NodeCategory c : {NodeCategory::Loader, NodeCategory::Conditioning, NodeCategory::Sampling,
                         NodeCategory::LatentImage, NodeCategory::Adapter, NodeCategory::Output}) {
    legend += QStringLiteral("<span style='color:%1'>■</span> %2&nbsp;&nbsp;")
                  .arg(category_color(c).name(), QString::fromLatin1(category_name(c)));
  }
  auto* legend_label = new QLabel(legend, foot);
  legend_label->setTextFormat(Qt::RichText);
  fl->addWidget(legend_label);
  fl->addStretch(1);
  status_label_ = new QLabel(foot);
  status_label_->setObjectName(QStringLiteral("researchGraphStatus"));
  fl->addWidget(status_label_);
  info_label_ = new QLabel(foot);
  info_label_->setObjectName(QStringLiteral("researchGraphObjectInfo"));
  fl->addWidget(info_label_);
  root->addWidget(foot);

  rebuild_form();
  set_status(tr("Open an API-format workflow (Save (API Format) in ComfyUI)."));
}

QWidget* ResearchGraphEditor::form_widget() const { return form_scroll_ ? form_scroll_->widget() : nullptr; }

QString ResearchGraphEditor::status_text() const { return status_label_ ? status_label_->text() : QString(); }
QString ResearchGraphEditor::object_info_status_text() const { return info_label_ ? info_label_->text() : QString(); }

void ResearchGraphEditor::set_status(const QString& text, bool error) {
  if (!status_label_) return;
  status_label_->setText(text);
  status_label_->setStyleSheet(error ? QStringLiteral("color: #ff7a66;") : QString());
}

void ResearchGraphEditor::set_info_status(const QString& text) {
  if (info_label_) info_label_->setText(text);
}

// --- files -----------------------------------------------------------------
bool ResearchGraphEditor::open_json(const QByteArray& bytes, const QString& display_name) {
  Workflow wf;
  std::string perr;
  if (!parse_workflow(bytes.toStdString(), &wf, &perr)) {
    set_status(QStringLiteral("%1: %2").arg(display_name, qs(perr)), true);
    return false;
  }
  workflow_ = std::move(wf);
  workflow_.apply_categories(info_available_ ? &info_ : nullptr);
  loaded_ = true;
  // No file behind it: Save As suggests <workflows dir>/<display name>.edited.json.
  opened_path_ = QDir(workflows_dir_).filePath(QFileInfo(display_name).fileName());
  selected_id_.clear();
  file_label_->setText(display_name);
  file_label_->setToolTip(tr("Loaded from the control server; not saved yet"));
  save_action_->setEnabled(true);
  rebuild_scene();
  rebuild_form();
  refresh_issues();
  refresh_changes();
  fit_to_view();
  set_status(tr("Opened %1 — %2 nodes").arg(display_name, QString::number(workflow_.nodes().size())));
  return true;
}

bool ResearchGraphEditor::open_file(const QString& path, QString* error) {
  std::string text;
  QString err;
  if (!read_text_file(path, &text, &err)) {
    set_status(err, true);
    if (error) *error = err;
    return false;
  }
  Workflow wf;
  std::string perr;
  if (!parse_workflow(text, &wf, &perr)) {
    err = QStringLiteral("%1: %2").arg(QFileInfo(path).fileName(), qs(perr));
    set_status(err, true);
    if (error) *error = err;
    return false;
  }
  workflow_ = std::move(wf);
  workflow_.apply_categories(info_available_ ? &info_ : nullptr);
  loaded_ = true;
  opened_path_ = QFileInfo(path).absoluteFilePath();
  selected_id_.clear();
  file_label_->setText(QFileInfo(path).fileName());
  file_label_->setToolTip(opened_path_);
  save_action_->setEnabled(true);
  rebuild_scene();
  rebuild_form();
  refresh_issues();
  refresh_changes();
  fit_to_view();
  set_status(tr("Opened %1 — %2 nodes, %3 links")
                 .arg(QFileInfo(path).fileName(), QString::number(workflow_.nodes().size()),
                      QString::number(workflow_.edges().size())));
  emit workflow_loaded(opened_path_);
  return true;
}

bool ResearchGraphEditor::save_as(const QString& path, QString* error) {
  auto fail = [&](const QString& m) {
    set_status(m, true);
    if (error) *error = m;
    return false;
  };
  if (!loaded_) return fail(tr("No workflow open"));
  if (path.trimmed().isEmpty()) return fail(tr("No file name given"));
  const QFileInfo target(path);
  const QFileInfo opened(opened_path_);
  const bool same = target.absoluteFilePath() == opened.absoluteFilePath() ||
                    (target.exists() && target.canonicalFilePath() == opened.canonicalFilePath());
  if (same) return fail(tr("Save As never overwrites the opened file; choose a new name."));
  issues_ = validate(workflow_, info_available_ ? &info_ : nullptr);
  refresh_issues();
  if (has_errors(issues_)) {
    if (tabs_) tabs_->setCurrentIndex(0);
    return fail(tr("Not saved: validation has errors (see Issues)."));
  }
  QSaveFile out(target.absoluteFilePath());
  if (!out.open(QIODevice::WriteOnly)) return fail(tr("Cannot write %1: %2").arg(path, out.errorString()));
  const std::string text = workflow_.serialize();
  out.write(text.data(), static_cast<qint64>(text.size()));
  if (!out.commit()) return fail(tr("Cannot write %1: %2").arg(path, out.errorString()));
  const auto changes = diff_against_original(workflow_);
  set_status(tr("Saved %1 (%2 change(s) vs the opened file)").arg(target.fileName(), QString::number(changes.size())));
  emit workflow_saved(target.absoluteFilePath());
  return true;
}

void ResearchGraphEditor::on_open() {
  const QString start = opened_path_.isEmpty() ? workflows_dir_ : QFileInfo(opened_path_).absolutePath();
  const QString path = QFileDialog::getOpenFileName(this, tr("Open ComfyUI API-format workflow"), start,
                                                    tr("ComfyUI workflow (*.json);;All files (*)"));
  if (!path.isEmpty()) open_file(path);
}

void ResearchGraphEditor::on_save_as() {
  if (!loaded_) return;
  const QFileInfo fi(opened_path_);
  const QString suggest = fi.absolutePath() + QStringLiteral("/") + fi.completeBaseName() +
                          QStringLiteral(".edited.json");
  const QString path = QFileDialog::getSaveFileName(this, tr("Save workflow as (API format)"), suggest,
                                                    tr("ComfyUI workflow (*.json)"));
  if (!path.isEmpty()) save_as(path);
}

QStringList ResearchGraphEditor::validate_now() {
  QStringList out;
  if (!loaded_) return out;
  issues_ = validate(workflow_, info_available_ ? &info_ : nullptr);
  refresh_issues();
  for (const auto& i : issues_) out << qs(format_issue(i));
  int errors = 0, warnings = 0;
  for (const auto& i : issues_) (i.severity == Severity::Error ? errors : warnings)++;
  if (issues_.empty()) {
    set_status(info_available_ ? tr("Valid (checked against object_info)") : tr("Valid (structure only; no type info)"));
  } else {
    set_status(tr("%1 error(s), %2 warning(s)").arg(errors).arg(warnings), errors > 0);
  }
  return out;
}

QStringList ResearchGraphEditor::change_summary() const {
  QStringList out;
  if (!loaded_) return out;
  for (const auto& c : diff_against_original(workflow_)) out << qs(format_change(c));
  return out;
}

// --- scene -----------------------------------------------------------------
void ResearchGraphEditor::rebuild_scene() {
  const QSignalBlocker block(scene_);
  scene_->clear();
  node_items_.clear();
  if (!loaded_) return;
  const auto layout = layout_workflow(workflow_, layout_params());
  std::map<std::string, GraphNodeItem*> items;
  for (const auto& nl : layout) {
    auto* item = new GraphNodeItem(&workflow_, &info_, nl.id, nl);
    scene_->addItem(item);
    items[nl.id] = item;
    node_items_.append(item);
  }
  for (const auto& e : workflow_.edges()) {
    auto f = items.find(e.from_node);
    auto t = items.find(e.to_node);
    if (f == items.end() || t == items.end()) continue;
    const GraphNode* src = workflow_.node(e.from_node);
    QString label = QStringLiteral("[%1]").arg(e.from_output);
    if (const ClassSpec* spec = info_available_ && src ? info_.find(src->class_type) : nullptr) {
      const auto k = static_cast<size_t>(e.from_output);
      if (e.from_output >= 0 && k < spec->outputs.size()) {
        const std::string& nm = k < spec->output_names.size() && !spec->output_names[k].empty()
                                    ? spec->output_names[k]
                                    : spec->outputs[k];
        label = QStringLiteral("[%1] %2").arg(e.from_output).arg(qs(nm));
      }
    }
    auto* edge = new GraphEdgeItem(f->second, e.from_output, t->second, e.to_input,
                                   category_color(src ? src->category : NodeCategory::Other), label);
    scene_->addItem(edge);
    f->second->add_edge(edge);
    t->second->add_edge(edge);
  }
  scene_->setSceneRect(scene_->itemsBoundingRect().adjusted(-200, -200, 200, 200));
  if (!selected_id_.isEmpty()) {
    for (auto* it : node_items_) {
      if (qs(it->id()) == selected_id_) it->setSelected(true);
    }
  }
}

void ResearchGraphEditor::fit_to_view() {
  if (!view_ || !scene_) return;
  const QRectF r = scene_->itemsBoundingRect();
  if (r.isEmpty()) return;
  view_->resetTransform();
  view_->fitInView(r.adjusted(-30, -30, 30, 30), Qt::KeepAspectRatio);
  if (view_->transform().m11() > 1.4) {
    view_->resetTransform();
    view_->scale(1.4, 1.4);
    view_->centerOn(r.center());
  }
}

bool ResearchGraphEditor::select_node(const QString& id) {
  for (auto* it : node_items_) {
    if (qs(it->id()) == id) {
      scene_->clearSelection();
      it->setSelected(true);
      view_->ensureVisible(it, 40, 40);
      return true;
    }
  }
  return false;
}

void ResearchGraphEditor::on_selection_changed() {
  QString id;
  const auto sel = scene_->selectedItems();
  for (auto* item : sel) {
    if (auto* n = dynamic_cast<GraphNodeItem*>(item)) {
      id = qs(n->id());
      break;
    }
  }
  if (id == selected_id_) return;
  selected_id_ = id;
  rebuild_form();
}

// --- form ------------------------------------------------------------------
void ResearchGraphEditor::rebuild_form() {
  rebuilding_form_ = true;
  auto* host = new QWidget;
  auto* outer = new QVBoxLayout(host);
  outer->setContentsMargins(10, 10, 10, 10);
  const GraphNode* node = loaded_ && !selected_id_.isEmpty() ? workflow_.node(ss(selected_id_)) : nullptr;
  if (!node) {
    auto* hint = new QLabel(loaded_ ? tr("Select a node to edit its literal inputs.")
                                    : tr("Open an API-format workflow JSON to view its graph."),
                            host);
    hint->setWordWrap(true);
    outer->addWidget(hint);
    outer->addStretch(1);
    form_scroll_->setWidget(host);
    rebuilding_form_ = false;
    return;
  }
  const ClassSpec* spec = info_available_ ? info_.find(node->class_type) : nullptr;
  auto* head = new QLabel(host);
  head->setTextFormat(Qt::RichText);
  head->setWordWrap(true);
  head->setText(QStringLiteral("<b>#%1 %2</b><br><span style='color:%3'>%4</span> · %5")
                    .arg(qs(node->id).toHtmlEscaped(), qs(node->label()).toHtmlEscaped(),
                         category_color(node->category).name(), QString::fromLatin1(category_name(node->category)),
                         qs(node->class_type).toHtmlEscaped()));
  outer->addWidget(head);
  auto* form = new QFormLayout;
  form->setFieldGrowthPolicy(QFormLayout::AllNonFixedFieldsGrow);
  outer->addLayout(form);

  const QString nid = qs(node->id);
  for (const auto& in : node->inputs) {
    const QString name = qs(in.name);
    const InputSpec* ispec = spec ? spec->input(in.name) : nullptr;
    QWidget* editor = nullptr;
    if (in.is_link) {
      const GraphNode* src = workflow_.node(in.link_node);
      auto* l = new QLabel(qs("→ node " + in.link_node + "[" + std::to_string(in.link_output) + "]" +
                              (src ? "  " + src->label() : std::string("  (missing)"))),
                           host);
      l->setObjectName(QStringLiteral("link:") + name);
      l->setStyleSheet(QStringLiteral("color: #b8a894;"));
      editor = l;
    } else if (in.type == LiteralType::Bool) {
      auto* cb = new QCheckBox(host);
      cb->setChecked(in.display == "true");
      connect(cb, &QCheckBox::toggled, this, [this, nid, name](bool on) {
        commit_literal(nid, name, on ? QStringLiteral("true") : QStringLiteral("false"));
      });
      editor = cb;
    } else if (in.type == LiteralType::Int) {
      long long v = 0;
      const bool spec_fits = !ispec || ((!ispec->has_min || ispec->min >= INT_MIN) && ispec->has_max && ispec->max <= INT_MAX);
      const bool seedish = in.name.find("seed") != std::string::npos;
      if (fits_int(in.display, &v) && spec_fits && !seedish) {
        auto* sb = new QSpinBox(host);
        sb->setRange(ispec && ispec->has_min ? static_cast<int>(ispec->min) : INT_MIN,
                     ispec && ispec->has_max ? static_cast<int>(ispec->max) : INT_MAX);
        if (ispec && ispec->step >= 1) sb->setSingleStep(static_cast<int>(ispec->step));
        sb->setKeyboardTracking(false);
        sb->setValue(static_cast<int>(v));
        connect(sb, qOverload<int>(&QSpinBox::valueChanged), this,
                [this, nid, name](int value) { commit_literal(nid, name, QString::number(value)); });
        editor = sb;
      } else {
        auto* le = new QLineEdit(qs(in.display), host);
        le->setValidator(new QRegularExpressionValidator(QRegularExpression(QStringLiteral("[-+]?\\d+")), le));
        connect(le, &QLineEdit::editingFinished, this,
                [this, nid, name, le] { commit_literal(nid, name, le->text()); });
        editor = le;
      }
    } else if (in.type == LiteralType::Float) {
      auto* sb = new QDoubleSpinBox(host);
      sb->setLocale(QLocale::c());  // JSON numbers use '.', whatever the desktop locale
      sb->setDecimals(decimals_of(in.display));
      sb->setRange(ispec && ispec->has_min ? ispec->min : -1e12, ispec && ispec->has_max ? ispec->max : 1e12);
      sb->setSingleStep(ispec && ispec->step > 0 ? ispec->step : 0.05);
      sb->setKeyboardTracking(false);
      sb->setValue(QString::fromStdString(in.display).toDouble());
      connect(sb, qOverload<double>(&QDoubleSpinBox::valueChanged), this,
              [this, nid, name](double value) { commit_literal(nid, name, QString::number(value, 'g', 15)); });
      editor = sb;
    } else if (in.type == LiteralType::String && ispec && !ispec->choices.empty()) {
      auto* combo = new QComboBox(host);
      const QString cur = qs(in.display);
      bool found = false;
      for (const auto& c : ispec->choices) {
        combo->addItem(qs(c), qs(c));
        if (c == in.display) found = true;
      }
      if (!found) combo->insertItem(0, cur + tr("  (not installed)"), cur);
      combo->setCurrentIndex(combo->findData(cur));
      connect(combo, qOverload<int>(&QComboBox::currentIndexChanged), this, [this, nid, name, combo](int idx) {
        if (idx >= 0) commit_literal(nid, name, combo->itemData(idx).toString());
      });
      editor = combo;
    } else if (in.type == LiteralType::String &&
               ((ispec && ispec->multiline) || in.display.find('\n') != std::string::npos || in.display.size() > 48 ||
                in.name == "text")) {
      auto* te = new QPlainTextEdit(qs(in.display), host);
      te->setMinimumHeight(80);
      te->setMaximumHeight(160);
      connect(te, &QPlainTextEdit::textChanged, this,
              [this, nid, name, te] { commit_literal(nid, name, te->toPlainText()); });
      editor = te;
    } else {
      auto* le = new QLineEdit(qs(in.display), host);
      if (in.type != LiteralType::String) le->setToolTip(tr("JSON value"));
      connect(le, &QLineEdit::editingFinished, this, [this, nid, name, le] { commit_literal(nid, name, le->text()); });
      editor = le;
    }
    if (editor->objectName().isEmpty()) editor->setObjectName(QStringLiteral("input:") + name);
    QString tip = in.is_link ? tr("link") : QString::fromLatin1(literal_type_name(in.type));
    if (ispec && !ispec->type.empty()) tip += QStringLiteral(" · ") + qs(ispec->type);
    editor->setToolTip(editor->toolTip().isEmpty() ? tip : editor->toolTip() + QStringLiteral(" · ") + tip);
    form->addRow(name, editor);
  }
  if (!spec && !info_available_) {
    auto* note = new QLabel(tr("No type info: values are edited as plain text, keeping each value's JSON type."), host);
    note->setWordWrap(true);
    note->setStyleSheet(QStringLiteral("color: #9c8e80;"));
    outer->addWidget(note);
  } else if (!spec) {
    auto* note = new QLabel(tr("This class is not in object_info (not installed on that ComfyUI)."), host);
    note->setWordWrap(true);
    note->setStyleSheet(QStringLiteral("color: #ff7a66;"));
    outer->addWidget(note);
  }
  outer->addStretch(1);
  form_scroll_->setWidget(host);
  rebuilding_form_ = false;
}

bool ResearchGraphEditor::commit_literal(const QString& node_id, const QString& input, const QString& text) {
  if (rebuilding_form_ || !loaded_) return false;
  std::string err;
  if (!workflow_.set_literal(ss(node_id), ss(input), ss(text), &err)) {
    set_status(qs(err), true);
    return false;
  }
  refresh_after_edit(node_id);
  return true;
}

void ResearchGraphEditor::refresh_after_edit(const QString& node_id) {
  for (auto* it : node_items_) {
    if (qs(it->id()) == node_id) it->update();
  }
  refresh_issues();
  refresh_changes();
  const int n = changes_list_ ? changes_list_->count() : 0;
  set_status(n == 0 ? tr("No changes vs the opened file") : tr("%1 change(s) vs the opened file").arg(n),
             has_errors(issues_));
  emit workflow_changed();
}

void ResearchGraphEditor::refresh_issues() {
  issues_list_->clear();
  if (!loaded_) return;
  issues_ = validate(workflow_, info_available_ ? &info_ : nullptr);
  std::set<std::string> bad;
  for (const auto& i : issues_) {
    auto* item = new QListWidgetItem(qs(format_issue(i)), issues_list_);
    item->setData(Qt::UserRole, qs(i.node_id));
    item->setForeground(i.severity == Severity::Error ? QColor(0xff, 0x7a, 0x66) : QColor(0xe0, 0xb8, 0x50));
    if (i.severity == Severity::Error) bad.insert(i.node_id);
  }
  if (issues_.empty()) {
    auto* item = new QListWidgetItem(info_available_ ? tr("No issues (checked against object_info).")
                                                     : tr("No structural issues. No type info: class and "
                                                          "output checks need ComfyUI."),
                                     issues_list_);
    item->setFlags(Qt::ItemIsEnabled);
  }
  for (auto* it : node_items_) it->set_has_error(bad.count(it->id()) > 0);
  tabs_->setTabText(0, issues_.empty() ? tr("Issues") : tr("Issues (%1)").arg(issues_.size()));
}

void ResearchGraphEditor::refresh_changes() {
  changes_list_->clear();
  if (!loaded_) return;
  const auto changes = diff_against_original(workflow_);
  for (const auto& c : changes) {
    auto* item = new QListWidgetItem(qs(format_change(c)), changes_list_);
    item->setData(Qt::UserRole, qs(c.node_id));
  }
  tabs_->setTabText(1, changes.empty() ? tr("Changes") : tr("Changes (%1)").arg(changes.size()));
}

// --- object_info ------------------------------------------------------------
void ResearchGraphEditor::reload_object_info() {
  const int gen = ++info_generation_;
  if (reply_) reply_->abort();
  const QString url = object_info_base_url() + QStringLiteral("/object_info");
  set_info_status(tr("Fetching object_info…"));
  QNetworkRequest req{QUrl(url)};
  req.setTransferTimeout(kObjectInfoTimeoutMs);
  QNetworkReply* reply = nam_->get(req);
  reply_ = reply;
  connect(reply, &QNetworkReply::finished, this, [this, reply, gen, url] {
    reply->deleteLater();
    if (gen != info_generation_) return;
    if (reply->error() != QNetworkReply::NoError) {
      set_offline(reply->errorString());
      return;
    }
    const QByteArray bytes = reply->readAll();
    // Parse the (multi-megabyte) object_info off the UI thread.
    auto parsed = std::make_shared<ObjectInfo>();
    auto ok = std::make_shared<bool>(false);
    QThread* worker = QThread::create([bytes, parsed, ok] {
      std::string err;
      *ok = parse_object_info(bytes.toStdString(), parsed.get(), &err);
    });
    workers_.append(worker);
    connect(worker, &QThread::finished, this, [this, worker, parsed, ok, gen, url] {
      workers_.removeAll(worker);
      worker->deleteLater();
      if (gen != info_generation_) return;
      if (!*ok || parsed->empty()) {
        set_offline(tr("object_info unreadable"));
        return;
      }
      apply_object_info(parsed, url);
    });
    worker->start();
  });
}

bool ResearchGraphEditor::set_object_info_json(const QByteArray& json, QString* error) {
  auto parsed = std::make_shared<ObjectInfo>();
  std::string err;
  if (!parse_object_info(json.toStdString(), parsed.get(), &err)) {
    if (error) *error = qs(err);
    return false;
  }
  ++info_generation_;
  apply_object_info(parsed, tr("supplied JSON"));
  return true;
}

void ResearchGraphEditor::apply_object_info(std::shared_ptr<ObjectInfo> info, const QString& source) {
  info_ = std::move(*info);
  info_available_ = !info_.empty();
  set_info_status(info_available_ ? tr("object_info: %1 node types (%2)").arg(info_.classes.size()).arg(source)
                                  : kOfflineText);
  if (loaded_) {
    workflow_.apply_categories(info_available_ ? &info_ : nullptr);
    rebuild_scene();
    refresh_issues();
  }
  rebuild_form();
  emit object_info_changed(info_available_);
}

void ResearchGraphEditor::set_offline(const QString& reason) {
  const bool had = info_available_;
  info_ = ObjectInfo{};
  info_available_ = false;
  set_info_status(kOfflineText);
  if (info_label_) info_label_->setToolTip(reason);
  if (loaded_ && had) {
    workflow_.apply_categories(nullptr);
    rebuild_scene();
    refresh_issues();
    rebuild_form();
  }
  emit object_info_changed(false);
}

QWidget* create_research_graph_editor(QWidget* parent) { return new ResearchGraphEditor(parent); }

}  // namespace rp::dashboard::research_graphs
