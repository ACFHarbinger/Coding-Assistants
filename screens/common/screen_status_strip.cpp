// Shared loading / empty / error status strip for every dashboard screen (#252).
#include "screen_status_strip.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QProgressBar>
#include <QPushButton>
#include <QStyle>

namespace rp::dashboard::common {

ScreenStatusStrip::ScreenStatusStrip(QWidget* parent) : QFrame(parent) {
  setObjectName(QStringLiteral("screen_status_strip"));
  setFrameShape(QFrame::StyledPanel);
  auto* row = new QHBoxLayout(this);
  row->setContentsMargins(10, 6, 10, 6);
  icon_label_ = new QLabel(this);
  busy_ = new QProgressBar(this);
  busy_->setRange(0, 0);  // indeterminate
  busy_->setMaximumWidth(140);
  busy_->setMinimumWidth(90);
  busy_->setMaximumHeight(10);
  busy_->setTextVisible(false);
  title_label_ = new QLabel(this);
  title_label_->setWordWrap(true);
  hint_label_ = new QLabel(this);
  hint_label_->setWordWrap(true);
  retry_button_ = new QPushButton(QStringLiteral("Retry"), this);
  retry_button_->setObjectName(QStringLiteral("status_retry"));
  connect(retry_button_, &QPushButton::clicked, this, [this] { emit retry_clicked(); });
  row->addWidget(busy_);
  row->addWidget(icon_label_);
  row->addWidget(title_label_, /*stretch*/ 1);
  row->addWidget(hint_label_, /*stretch*/ 2);
  row->addWidget(retry_button_);
  setVisible(false);
}

void ScreenStatusStrip::set_loading(const QString& text) {
  state_ = State::Loading;
  title_ = text.isEmpty() ? QStringLiteral("Loading…") : text;
  hint_.clear();
  rebuild();
}

void ScreenStatusStrip::set_empty(const QString& title, const QString& hint) {
  state_ = State::Empty;
  title_ = title;
  hint_ = hint;
  rebuild();
}

void ScreenStatusStrip::set_error(const QString& text) {
  state_ = State::Error;
  title_ = text;
  hint_ = QStringLiteral("The control server is unreachable. Start it (just art-serve) or "
                         "wait — this message clears itself once the server answers.");
  rebuild();
}

void ScreenStatusStrip::clear() {
  state_ = State::Hidden;
  title_.clear();
  hint_.clear();
  rebuild();
}

QString ScreenStatusStrip::text() const { return title_; }

void ScreenStatusStrip::settle() {
  if (state_ == State::Loading) clear();
}

void ScreenStatusStrip::rebuild() {
  const bool hidden = state_ == State::Hidden;
  setVisible(!hidden);
  busy_->setVisible(state_ == State::Loading);
  retry_button_->setVisible(state_ == State::Error);
  icon_label_->setVisible(state_ != State::Loading);
  if (state_ == State::Loading) {
    icon_label_->clear();
  } else if (state_ == State::Empty) {
    icon_label_->setPixmap(style()->standardIcon(QStyle::SP_MessageBoxInformation).pixmap(16, 16));
  } else if (state_ == State::Error) {
    icon_label_->setPixmap(style()->standardIcon(QStyle::SP_MessageBoxCritical).pixmap(16, 16));
  }
  title_label_->setText(title_);
  title_label_->setVisible(!title_.isEmpty());
  hint_label_->setText(hint_);
  hint_label_->setVisible(!hint_.isEmpty());
  const char* state_name = "hidden";
  if (state_ == State::Loading) {
    state_name = "loading";
    setAccessibleName(QStringLiteral("Loading status"));
  } else if (state_ == State::Empty) {
    state_name = "empty";
    setAccessibleName(QStringLiteral("Empty view status"));
  } else if (state_ == State::Error) {
    state_name = "error";
    setAccessibleName(QStringLiteral("Error status"));
  }
  setAccessibleDescription(title_ + (hint_.isEmpty() ? QString() : (QStringLiteral(" — ") + hint_)));
  setProperty("statusState", QString::fromLatin1(state_name));
  setStyleSheet(QString());
  if (QStyle* s = style()) {
    s->unpolish(this);
    s->polish(this);
  }
  update();
}

}  // namespace rp::dashboard::common
