#include "dashboard/screens/cast/cast_chart.hpp"

#include <QKeyEvent>
#include <QMenu>
#include <QMouseEvent>
#include <QPainter>
#include <QToolTip>

#include <algorithm>

#include "dashboard/screens/cast/cast_model.hpp"

namespace rp::dashboard::cast {

Chart::Chart(QWidget* parent) : QWidget(parent) {
  setMouseTracking(true);
  setFocusPolicy(Qt::StrongFocus);
}

void Chart::set_selected(const QString& id) {
  if (selected_ == id) return;
  selected_ = id;
  update();
}

const std::vector<Mark>& Chart::marks() {
  if (dirty_) {
    laid_ = layout_marks();
    dirty_ = false;
    if (focus_ >= static_cast<int>(laid_.size())) focus_ = static_cast<int>(laid_.size()) - 1;
  }
  return laid_;
}

bool Chart::is_selected(const QString& id) const { return matches_selection(selected_, id); }

bool Chart::mark_is_selected(const Mark& mark) const {
  return std::any_of(mark.ids.begin(), mark.ids.end(),
                     [this](const QString& id) { return is_selected(id); });
}

void Chart::invalidate() {
  dirty_ = true;
  update();
}

void Chart::paintEvent(QPaintEvent*) {
  marks();
  const Colors colors = theme_colors(this);
  QPainter painter(this);
  painter.setRenderHint(QPainter::Antialiasing);
  paint_chart(painter, colors);
  if (hasFocus() && focus_ >= 0 && focus_ < static_cast<int>(laid_.size())) {
    painter.setPen(QPen(colors.text, 1.0, Qt::DashLine));
    painter.setBrush(Qt::NoBrush);
    painter.drawRect(laid_[static_cast<size_t>(focus_)].hit.adjusted(-1, -1, 1, 1));
  }
}

void Chart::resizeEvent(QResizeEvent* event) {
  dirty_ = true;
  QWidget::resizeEvent(event);
}

void Chart::changeEvent(QEvent* event) {
  if (event->type() == QEvent::StyleChange || event->type() == QEvent::FontChange) invalidate();
  QWidget::changeEvent(event);
}

int Chart::mark_at(const QPointF& pos) {
  const auto& all = marks();
  int best = -1;
  double best_distance = 0.0;
  for (size_t i = 0; i < all.size(); ++i) {
    if (!all[i].hit.contains(pos)) continue;
    const QPointF d = all[i].hit.center() - pos;
    const double distance = d.x() * d.x() + d.y() * d.y();
    if (best < 0 || distance <= best_distance) {
      best = static_cast<int>(i);
      best_distance = distance;
    }
  }
  return best;
}

void Chart::mouseMoveEvent(QMouseEvent* event) {
  const int index = mark_at(event->position());
  if (index < 0) {
    QToolTip::hideText();
    unsetCursor();
    return;
  }
  const Mark& mark = laid_[static_cast<size_t>(index)];
  setCursor(mark.ids.isEmpty() ? Qt::ArrowCursor : Qt::PointingHandCursor);
  QToolTip::showText(event->globalPosition().toPoint(), mark.tip, this, mark.hit.toAlignedRect());
}

void Chart::mousePressEvent(QMouseEvent* event) {
  const int index = mark_at(event->position());
  if (index < 0 || event->button() != Qt::LeftButton) return;
  focus_ = index;
  activate(index, false);
  update();
}

void Chart::mouseDoubleClickEvent(QMouseEvent* event) {
  const int index = mark_at(event->position());
  if (index >= 0 && event->button() == Qt::LeftButton) activate(index, true);
}

void Chart::activate(int index, bool open) {
  const Mark mark = laid_[static_cast<size_t>(index)];
  auto send = [this, open](const QString& id) {
    if (open) {
      emit character_opened(id);
    } else {
      emit character_picked(id);
    }
  };
  if (!mark.primary.isEmpty()) {
    send(mark.primary);
  } else if (mark.ids.size() == 1) {
    send(mark.ids.front());
  } else if (!mark.ids.isEmpty()) {
    auto* menu = new QMenu(this);
    menu->setAttribute(Qt::WA_DeleteOnClose);
    for (const QString& id : mark.ids) {
      menu->addAction(names_.value(id, id), this, [send, id]() { send(id); });
    }
    menu->popup(mapToGlobal(mark.hit.bottomLeft().toPoint()));
  }
}

int Chart::step_mark(int from, int key) const {
  const int n = static_cast<int>(laid_.size());
  if (n == 0) return -1;
  if (key == Qt::Key_Home) return 0;
  if (key == Qt::Key_End) return n - 1;
  if (from < 0) return 0;
  const int delta = (key == Qt::Key_Right || key == Qt::Key_Down) ? 1 : -1;
  return std::clamp(from + delta, 0, n - 1);
}

void Chart::keyPressEvent(QKeyEvent* event) {
  marks();
  switch (event->key()) {
    case Qt::Key_Left:
    case Qt::Key_Right:
    case Qt::Key_Up:
    case Qt::Key_Down:
    case Qt::Key_Home:
    case Qt::Key_End:
      focus_ = step_mark(focus_, event->key());
      show_tip(focus_);
      update();
      return;
    case Qt::Key_Space:
    case Qt::Key_Return:
    case Qt::Key_Enter:
      if (focus_ >= 0 && focus_ < static_cast<int>(laid_.size())) {
        activate(focus_, event->key() != Qt::Key_Space);
      }
      return;
    default:
      QWidget::keyPressEvent(event);
  }
}

void Chart::show_tip(int index) {
  if (index < 0 || index >= static_cast<int>(laid_.size())) return;
  const Mark& mark = laid_[static_cast<size_t>(index)];
  setAccessibleDescription(mark.tip);
  if (isVisible()) {
    QToolTip::showText(mapToGlobal(mark.hit.bottomLeft().toPoint()), mark.tip, this);
  }
}

void Chart::focusInEvent(QFocusEvent* event) {
  marks();
  if (focus_ < 0 && !laid_.empty()) focus_ = 0;
  update();
  QWidget::focusInEvent(event);
}

void Chart::focusOutEvent(QFocusEvent* event) {
  QToolTip::hideText();
  update();
  QWidget::focusOutEvent(event);
}

}  // namespace rp::dashboard::cast
