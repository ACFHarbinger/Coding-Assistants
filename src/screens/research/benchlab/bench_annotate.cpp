#include "bench_annotate.hpp"

#include <QComboBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPushButton>
#include <QShortcut>
#include <QSpinBox>
#include <QVBoxLayout>

#include "screens/research/research_net.hpp"

namespace rp::dashboard::research::bench {

namespace {
QString q(const std::string& s) { return QString::fromStdString(s); }
QColor colour(const AnnotationSet* set, const std::string& label) {
  const uint32_t c = label_colour(set ? set->labels : std::vector<std::string>{}, label);
  return QColor((c >> 16) & 0xff, (c >> 8) & 0xff, c & 0xff);
}

struct SyncGuard {
  bool& flag;
  explicit SyncGuard(bool& f) : flag(f) { flag = true; }
  ~SyncGuard() { flag = false; }
};
}  // namespace

// ------------------------------------------------------------------ canvas

AnnotationCanvas::AnnotationCanvas(QWidget* parent) : ImageCanvas(parent) {
  setFocusPolicy(Qt::StrongFocus);
  setCursor(Qt::CrossCursor);
}

void AnnotationCanvas::set_tool(Tool tool) {
  tool_ = tool;
  draft_.clear();
  dragging_ = false;
  setCursor(tool == Tool::Select ? Qt::ArrowCursor : Qt::CrossCursor);
  update();
}

QPointF AnnotationCanvas::to_widget(const Point& p) const {
  const QRectF r = image_rect();
  return {r.x() + p.first * r.width(), r.y() + p.second * r.height()};
}

void AnnotationCanvas::paint_overlay(QPainter& p) {
  p.setRenderHint(QPainter::Antialiasing, true);
  auto draw_tag = [&](QPointF anchor, const QString& tag, const QColor& c) {
    if (tag.isEmpty()) return;
    const QFontMetrics fm = p.fontMetrics();
    QRect r = fm.boundingRect(tag).adjusted(-4, -2, 4, 2);
    r.moveBottomLeft(QPoint(static_cast<int>(anchor.x()), static_cast<int>(anchor.y())));
    if (r.top() < 2) r.moveTop(2);
    if (r.right() > width() - 2) r.moveRight(width() - 2);
    if (r.left() < 2) r.moveLeft(2);
    p.save();
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(11, 14, 19, 215));
    p.drawRoundedRect(r, 3, 3);
    p.setPen(c);
    p.drawText(r, Qt::AlignCenter, tag);
    p.restore();
  };
  auto draw = [&](Annotation::Shape shape, const std::vector<Point>& pts, const QColor& c, bool selected, const QString& tag) {
    QPen pen(c, selected ? 3 : 2);
    p.setPen(pen);
    p.setBrush(Qt::NoBrush);
    if (shape == Annotation::Shape::BBox && pts.size() == 2) {
      const QRectF box = QRectF(to_widget(pts[0]), to_widget(pts[1])).normalized();
      QColor fill = c;
      fill.setAlpha(selected ? 60 : 30);
      p.fillRect(box, fill);
      p.drawRect(box);
      draw_tag(box.topLeft() + QPointF(2, -3), tag, c);
    } else if (shape == Annotation::Shape::Point && !pts.empty()) {
      const QPointF c0 = to_widget(pts[0]);
      p.drawEllipse(c0, 7, 7);
      p.drawLine(c0 + QPointF(-11, 0), c0 + QPointF(11, 0));
      p.drawLine(c0 + QPointF(0, -11), c0 + QPointF(0, 11));
      draw_tag(c0 + QPointF(10, -8), tag, c);
    } else if (pts.size() >= 2 || (shape == Annotation::Shape::Polyline && !pts.empty())) {
      QPainterPath path(to_widget(pts[0]));
      for (size_t i = 1; i < pts.size(); ++i) path.lineTo(to_widget(pts[i]));
      p.drawPath(path);
      for (const auto& pt : pts) p.drawEllipse(to_widget(pt), 3, 3);
      draw_tag(to_widget(pts[0]) + QPointF(6, -6), tag, c);
    }
  };
  if (set_) {
    for (int i : set_->indices_for(image_ref_)) {
      const Annotation& a = set_->items[static_cast<size_t>(i)];
      draw(a.shape, a.points, colour(set_, a.label), i == selected_,
           QStringLiteral("%1 · %2%3").arg(q(a.label), QString::number(a.severity), a.defect.empty() ? QString() : " · " + q(a.defect)));
    }
  }
  if (!draft_.empty()) {
    const auto shape = tool_ == Tool::BBox ? Annotation::Shape::BBox
                       : tool_ == Tool::Point ? Annotation::Shape::Point
                                              : Annotation::Shape::Polyline;
    draw(shape, draft_, QColor("#ffffff"), true, QString());
  }
}

void AnnotationCanvas::press_at(double x, double y) {
  if (image_.isNull() || x < 0 || y < 0 || x > 1 || y > 1) return;
  switch (tool_) {
    case Tool::Select: {
      const int i = set_ ? set_->hit(image_ref_, x, y) : -1;
      selected_ = i;
      emit picked(i);
      break;
    }
    case Tool::BBox:
      draft_ = {{x, y}, {x, y}};
      dragging_ = true;
      break;
    case Tool::Point:
      emit shape_drawn(static_cast<int>(Annotation::Shape::Point), {{x, y}});
      break;
    case Tool::Polyline:
      draft_.push_back({x, y});
      break;
  }
  update();
}

void AnnotationCanvas::drag_to(double x, double y) {
  if (tool_ == Tool::BBox && dragging_ && draft_.size() == 2) {
    draft_[1] = {std::clamp(x, 0.0, 1.0), std::clamp(y, 0.0, 1.0)};
    update();
  }
}

void AnnotationCanvas::release_at(double x, double y) {
  if (tool_ != Tool::BBox || !dragging_) return;
  drag_to(x, y);
  dragging_ = false;
  const auto pts = draft_;
  draft_.clear();
  if (pts.size() == 2 && std::abs(pts[0].first - pts[1].first) > 0.003 && std::abs(pts[0].second - pts[1].second) > 0.003) {
    emit shape_drawn(static_cast<int>(Annotation::Shape::BBox), pts);
  }
  update();
}

void AnnotationCanvas::finish_polyline() {
  if (tool_ != Tool::Polyline) return;
  const auto pts = draft_;
  draft_.clear();
  if (pts.size() >= 2) emit shape_drawn(static_cast<int>(Annotation::Shape::Polyline), pts);
  update();
}

void AnnotationCanvas::mousePressEvent(QMouseEvent* e) {
  setFocus();
  if (e->button() == Qt::RightButton && tool_ == Tool::Polyline) {
    finish_polyline();
    return;
  }
  if (e->button() != Qt::LeftButton) return;
  const QPointF n = to_image(e->position());
  press_at(n.x(), n.y());
}

void AnnotationCanvas::mouseMoveEvent(QMouseEvent* e) {
  const QPointF n = to_image(e->position());
  if (dragging_ && (e->buttons() & Qt::LeftButton)) drag_to(n.x(), n.y());
  ImageCanvas::mouseMoveEvent(e);
}

void AnnotationCanvas::mouseReleaseEvent(QMouseEvent* e) {
  if (e->button() != Qt::LeftButton) return;
  const QPointF n = to_image(e->position());
  release_at(n.x(), n.y());
}

void AnnotationCanvas::mouseDoubleClickEvent(QMouseEvent*) {
  // The double click's first press already added the last point twice; drop the duplicate.
  if (tool_ == Tool::Polyline && draft_.size() >= 2 && draft_[draft_.size() - 1] == draft_[draft_.size() - 2]) draft_.pop_back();
  finish_polyline();
}

void AnnotationCanvas::keyPressEvent(QKeyEvent* e) {
  if (e->key() == Qt::Key_Return || e->key() == Qt::Key_Enter) finish_polyline();
  else if (e->key() == Qt::Key_Escape) {
    draft_.clear();
    dragging_ = false;
    update();
  } else {
    ImageCanvas::keyPressEvent(e);
  }
}

// ------------------------------------------------------------------ view

AnnotateView::AnnotateView(ResearchClient* client, QWidget* parent) : QWidget(parent), client_(client) {
  setObjectName("benchAnnotate");
  auto* root = new QVBoxLayout(this);
  header_ = new QLabel(tr("Open a run in Compare first."), this);
  header_->setStyleSheet("color: #8f9bb3;");
  root->addWidget(header_);
  auto* body = new QHBoxLayout();
  images_ = new QListWidget(this);
  images_->setObjectName("benchAnnotateImages");
  images_->setMaximumWidth(240);
  body->addWidget(images_);
  canvas_ = new AnnotationCanvas(this);
  canvas_->setObjectName("benchAnnotateCanvas");
  body->addWidget(canvas_, 1);

  auto* side = new QVBoxLayout();
  auto* form = new QFormLayout();
  tool_ = new QComboBox(this);
  tool_->setObjectName("benchAnnotateTool");
  tool_->addItems({tr("Select"), tr("Box (drag)"), tr("Polyline (click…, Enter)"), tr("Point (click)")});
  tool_->setCurrentIndex(1);
  label_ = new QComboBox(this);
  label_->setObjectName("benchAnnotateLabel");
  label_->setEditable(true);
  defect_ = new QLineEdit(this);
  defect_->setPlaceholderText(tr("e.g. extra finger"));
  severity_ = new QSpinBox(this);
  severity_->setRange(1, 3);
  severity_->setValue(2);
  note_ = new QLineEdit(this);
  form->addRow(tr("Tool"), tool_);
  form->addRow(tr("Label"), label_);
  form->addRow(tr("Defect"), defect_);
  form->addRow(tr("Severity 1–3"), severity_);
  form->addRow(tr("Note"), note_);
  side->addLayout(form);
  items_ = new QListWidget(this);
  items_->setObjectName("benchAnnotateItems");
  side->addWidget(new QLabel(tr("On this image"), this));
  side->addWidget(items_, 1);
  auto* buttons = new QHBoxLayout();
  auto* del = new QPushButton(tr("Delete"), this);
  save_ = new QPushButton(tr("Save"), this);
  save_->setObjectName("benchAnnotateSave");
  buttons->addWidget(del);
  buttons->addStretch(1);
  buttons->addWidget(save_);
  side->addLayout(buttons);
  error_ = new QLabel(this);
  error_->setWordWrap(true);
  error_->setStyleSheet("color: #e5737f;");
  side->addWidget(error_);
  auto* side_host = new QWidget(this);
  side_host->setLayout(side);
  side_host->setFixedWidth(300);
  body->addWidget(side_host);
  root->addLayout(body, 1);

  connect(tool_, &QComboBox::currentIndexChanged, this,
          [this](int i) { canvas_->set_tool(static_cast<AnnotationCanvas::Tool>(i)); });
  connect(images_, &QListWidget::currentRowChanged, this, [this](int r) {
    if (!syncing_) select_image(r);
  });
  connect(canvas_, &AnnotationCanvas::shape_drawn, this, &AnnotateView::add_shape);
  connect(canvas_, &AnnotationCanvas::picked, this, [this](int index) {
    SyncGuard guard(syncing_);
    const auto idx = current_ >= 0 ? set_.indices_for(refs_[static_cast<size_t>(current_)]) : std::vector<int>{};
    const auto it = std::find(idx.begin(), idx.end(), index);
    items_->setCurrentRow(it == idx.end() ? -1 : static_cast<int>(it - idx.begin()));
    sync_form_to(index);
  });
  connect(items_, &QListWidget::currentRowChanged, this, [this](int r) {
    if (syncing_ || current_ < 0) return;
    SyncGuard guard(syncing_);
    const auto idx = set_.indices_for(refs_[static_cast<size_t>(current_)]);
    const int sel = r >= 0 && r < static_cast<int>(idx.size()) ? idx[static_cast<size_t>(r)] : -1;
    canvas_->set_selected(sel);
    sync_form_to(sel);
  });
  // Editing the fields while an annotation is selected changes that annotation.
  connect(label_, &QComboBox::currentTextChanged, this, [this]() { edit_selected(); });
  connect(defect_, &QLineEdit::editingFinished, this, [this]() { edit_selected(); });
  connect(severity_, &QSpinBox::valueChanged, this, [this]() { edit_selected(); });
  connect(note_, &QLineEdit::editingFinished, this, [this]() { edit_selected(); });
  connect(del, &QPushButton::clicked, this, &AnnotateView::delete_selected);
  connect(save_, &QPushButton::clicked, this, &AnnotateView::save);
  auto* sc_del = new QShortcut(QKeySequence::Delete, this);
  sc_del->setContext(Qt::WidgetWithChildrenShortcut);
  connect(sc_del, &QShortcut::activated, this, &AnnotateView::delete_selected);
  auto* sc_save = new QShortcut(QKeySequence::Save, this);
  sc_save->setContext(Qt::WidgetWithChildrenShortcut);
  connect(sc_save, &QShortcut::activated, this, &AnnotateView::save);
}

void AnnotateView::sync_form_to(int index) {
  if (index < 0 || index >= static_cast<int>(set_.items.size())) return;
  const Annotation& a = set_.items[static_cast<size_t>(index)];
  label_->setCurrentText(q(a.label));
  defect_->setText(q(a.defect));
  severity_->setValue(a.severity);
  note_->setText(q(a.note));
}

void AnnotateView::open_run(const QString& run) {
  if (run.isEmpty()) return;
  run_ = run;
  set_ = AnnotationSet{};
  compare_ = BenchCompare{};
  mark_dirty(false);
  client_->get(q(compare_route(run.toStdString())), this, [this, run](const HttpResult& r) {
    if (run != run_) return;
    if (!r.ok || !parse_compare(r.body_str(), compare_)) {
      emit status_message(tr("Annotate: could not load %1").arg(run));
      return;
    }
    rebuild_images();
  });
  client_->get(q(compare_route(run.toStdString())) + "/annotations", this, [this, run](const HttpResult& r) {
    if (run != run_) return;
    std::string err;
    if (!r.ok || !parse_annotations(r.body_str(), set_, &err)) {
      emit status_message(tr("Annotate: could not load annotations of %1").arg(run));
      return;
    }
    syncing_ = true;
    const QString keep = label_->currentText();
    label_->clear();
    for (const auto& l : set_.labels) label_->addItem(q(l));
    if (!keep.isEmpty() && label_->findText(keep) >= 0) label_->setCurrentText(keep);
    syncing_ = false;
    rebuild_images();
  });
}

void AnnotateView::rebuild_images() {
  refs_.clear();
  for (const auto& shot : compare_.shots) {
    if (!shot.og.empty()) refs_.push_back({ImageRef::Kind::Og, shot.shot});
    for (const auto& v : shot.variants) {
      if (v.exists && !v.file.empty()) refs_.push_back({ImageRef::Kind::Gen, v.file});
    }
  }
  SyncGuard guard(syncing_);
  images_->clear();
  for (const auto& ref : refs_) {
    const int n = set_.count_for(ref);
    images_->addItem(q(ref.label()) + (n ? QStringLiteral("  (%1)").arg(n) : QString()));
  }
  header_->setText(tr("%1 · %2 annotations · sidecar annotations.json%3")
                       .arg(run_, QString::number(set_.items.size()), dirty_ ? tr(" · unsaved") : QString()));
  if (!refs_.empty()) select_image(current_ >= 0 && current_ < static_cast<int>(refs_.size()) ? current_ : 0);
}

void AnnotateView::refresh_counts() {
  SyncGuard guard(syncing_);
  for (int i = 0; i < images_->count() && i < static_cast<int>(refs_.size()); ++i) {
    const int n = set_.count_for(refs_[static_cast<size_t>(i)]);
    images_->item(i)->setText(q(refs_[static_cast<size_t>(i)].label()) +
                              (n ? QStringLiteral("  (%1)").arg(n) : QString()));
  }
  header_->setText(tr("%1 · %2 annotations · sidecar annotations.json%3")
                       .arg(run_, QString::number(set_.items.size()), dirty_ ? tr(" · unsaved") : QString()));
  rebuild_items();
}

void AnnotateView::select_image(int row) {
  if (row < 0 || row >= static_cast<int>(refs_.size())) return;
  current_ = row;
  if (images_->currentRow() != row) {
    syncing_ = true;
    images_->setCurrentRow(row);
    syncing_ = false;
  }
  const ImageRef ref = refs_[static_cast<size_t>(row)];
  canvas_->set_annotations(&set_, ref);
  canvas_->set_selected(-1);
  canvas_->set_placeholder(q(ref.label()));
  const std::string run = run_.toStdString();
  const QString route = ref.kind == ImageRef::Kind::Og ? q(og_image_route(run, ref.key)) : q(gen_image_route(run, ref.key));
  client_->load_image(route, QSize(), this, [this, row, ref](const QImage& img, const QString& err) {
    if (row != current_) return;
    if (img.isNull()) canvas_->set_placeholder(q(ref.label()) + " — " + err);
    else canvas_->set_image(img, q(ref.label()));
  });
  rebuild_items();
}

void AnnotateView::rebuild_items() {
  syncing_ = true;
  items_->clear();
  if (current_ >= 0) {
    for (int i : set_.indices_for(refs_[static_cast<size_t>(current_)])) {
      const Annotation& a = set_.items[static_cast<size_t>(i)];
      items_->addItem(QStringLiteral("%1 %2 · sev %3%4")
                          .arg(q(shape_name(a.shape)), q(a.label), QString::number(a.severity),
                               a.defect.empty() ? QString() : " · " + q(a.defect)));
    }
  }
  syncing_ = false;
  canvas_->update();
}

void AnnotateView::add_shape(int shape, const std::vector<Point>& points) {
  if (current_ < 0) return;
  Annotation a;
  a.id = set_.next_id();
  a.image = refs_[static_cast<size_t>(current_)];
  a.shape = static_cast<Annotation::Shape>(shape);
  a.points = points;
  a.label = label_->currentText().trimmed().toStdString();
  a.defect = defect_->text().trimmed().toStdString();
  a.severity = severity_->value();
  a.note = note_->text().trimmed().toStdString();
  a = normalised(a);
  if (const std::string err = validate_annotation(a); !err.empty()) {
    error_->setText(q(err));
    return;
  }
  error_->clear();
  set_.items.push_back(std::move(a));
  mark_dirty(true);
  rebuild_items();
  syncing_ = true;
  images_->item(current_)->setText(q(refs_[static_cast<size_t>(current_)].label()) +
                                   QStringLiteral("  (%1)").arg(set_.count_for(refs_[static_cast<size_t>(current_)])));
  syncing_ = false;
}

void AnnotateView::edit_selected() {
  if (syncing_) return;
  const int i = canvas_->selected();
  if (i < 0 || i >= static_cast<int>(set_.items.size())) return;
  Annotation a = set_.items[static_cast<size_t>(i)];
  a.label = label_->currentText().trimmed().toStdString();
  a.defect = defect_->text().trimmed().toStdString();
  a.severity = severity_->value();
  a.note = note_->text().trimmed().toStdString();
  if (const std::string err = validate_annotation(a); !err.empty()) {
    error_->setText(q(err));
    return;
  }
  const Annotation& old = set_.items[static_cast<size_t>(i)];
  if (a.label == old.label && a.defect == old.defect && a.severity == old.severity && a.note == old.note) return;
  set_.items[static_cast<size_t>(i)] = a;
  mark_dirty(true);
  rebuild_items();
}

void AnnotateView::delete_selected() {
  const int i = canvas_->selected();
  if (i < 0 || i >= static_cast<int>(set_.items.size())) return;
  set_.items.erase(set_.items.begin() + i);
  canvas_->set_selected(-1);
  mark_dirty(true);
  refresh_counts();
}

void AnnotateView::save() {
  if (run_.isEmpty()) return;
  save_->setEnabled(false);
  const QString run = run_;
  client_->put(q(compare_route(run.toStdString())) + "/annotations", annotations_put_json(set_), this,
               [this, run](const HttpResult& r) {
                 save_->setEnabled(true);
                 if (run != run_) return;
                 if (!r.ok) {
                   error_->setText(tr("Save refused (%1): %2").arg(r.status).arg(q(r.body_str())));
                   return;
                 }
                 AnnotationSet stored;
                 if (parse_annotations(r.body_str(), stored)) set_ = stored;
                 error_->clear();
                 mark_dirty(false);
                 refresh_counts();
                 emit saved(run, static_cast<int>(set_.items.size()));
                 emit status_message(tr("Annotate: saved %1 annotations on %2").arg(set_.items.size()).arg(run));
               });
}

void AnnotateView::mark_dirty(bool dirty) {
  dirty_ = dirty;
  if (save_) save_->setText(dirty ? tr("Save *") : tr("Save"));
  if (header_ && !run_.isEmpty()) {
    header_->setText(tr("%1 · %2 annotations · sidecar annotations.json%3")
                         .arg(run_, QString::number(set_.items.size()), dirty_ ? tr(" · unsaved") : QString()));
  }
}

QString AnnotateView::error_text() const { return error_->text(); }
void AnnotateView::set_label(const QString& label) { label_->setCurrentText(label); }
void AnnotateView::set_defect(const QString& text) { defect_->setText(text); }
void AnnotateView::set_severity(int severity) { severity_->setValue(severity); }

}  // namespace rp::dashboard::research::bench
