#include "time_input_widget.hpp"

#include <QFocusEvent>
#include <QKeyEvent>
#include <QStyle>

#include <algorithm>

namespace rp::dashboard::extract {

TimeInputWidget::TimeInputWidget(QWidget* parent) : QLineEdit(parent) {
  setFixedWidth(128);
  setAlignment(Qt::AlignCenter);
  setToolTip("Click to type a timestamp (MM:SS:mmm, HH:MM:SS, SS.mmm, 250ms, 1.5s); Enter to jump, Esc to cancel");
  setStyleSheet("QLineEdit { font-family: monospace; } QLineEdit[invalid=\"true\"] { border: 1px solid #eb3b5a; }");
  sync_display();
}

void TimeInputWidget::set_time_ms(int64_t ms) {
  time_ms_ = std::max<int64_t>(0, ms);
  if (!editing_) {
    sync_display();
  }
}

void TimeInputWidget::set_duration_ms(int64_t duration_ms) {
  duration_ms_ = std::max<int64_t>(0, duration_ms);
}

void TimeInputWidget::set_display_format(TimeDisplayFormat fmt) {
  format_ = fmt;
  if (!editing_) {
    sync_display();
  }
}

void TimeInputWidget::sync_display() {
  set_invalid_state(false);
  setText(QString::fromStdString(format_time_ms(time_ms_, format_)));
}

void TimeInputWidget::set_invalid_state(bool invalid) {
  setProperty("invalid", invalid);
  style()->unpolish(this);
  style()->polish(this);
}

void TimeInputWidget::focusInEvent(QFocusEvent* event) {
  editing_ = true;
  QLineEdit::focusInEvent(event);
  selectAll();
}

void TimeInputWidget::focusOutEvent(QFocusEvent* event) {
  editing_ = false;
  sync_display();
  QLineEdit::focusOutEvent(event);
}

void TimeInputWidget::keyPressEvent(QKeyEvent* event) {
  if (event->key() == Qt::Key_Return || event->key() == Qt::Key_Enter) {
    commit_current_text();
    event->accept();
    return;
  }
  if (event->key() == Qt::Key_Escape) {
    editing_ = false;
    sync_display();
    clearFocus();
    event->accept();
    return;
  }
  QLineEdit::keyPressEvent(event);
}

void TimeInputWidget::commit_current_text() {
  const QString raw = text().trimmed();
  const auto parsed = parse_time_ms(raw.toStdString());
  if (!parsed.has_value()) {
    set_invalid_state(true);
    emit invalid_time_entered(raw);
    return;
  }
  int64_t target = std::max<int64_t>(0, *parsed);
  if (duration_ms_ > 0) {
    target = std::min(target, duration_ms_);
  }
  time_ms_ = target;
  editing_ = false;
  sync_display();
  clearFocus();
  emit time_committed(static_cast<qint64>(target));
}

}  // namespace rp::dashboard::extract
