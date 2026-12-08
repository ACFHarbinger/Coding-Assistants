#include "scrub_bar_widget.hpp"

#include <QMouseEvent>
#include <QPainter>
#include <QPen>
#include <QPixmap>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::extract {

namespace {
constexpr int kTrackMarginX = 10;
constexpr int kTrackHeight = 8;
constexpr int kPreviewWidth = 192;
constexpr int kPreviewHeight = 108;
}  // namespace

ScrubBarWidget::ScrubBarWidget(QWidget* parent) : QWidget(parent) {
  setMouseTracking(true);
  setMinimumHeight(32);
  setCursor(Qt::PointingHandCursor);

  hover_debounce_.setSingleShot(true);
  hover_debounce_.setInterval(65);
  connect(&hover_debounce_, &QTimer::timeout, this, [this]() {
    if (last_hover_ms_ >= 0 && duration_ms_ > 0) {
      emit hover_thumbnail_requested(static_cast<qint64>(last_hover_ms_), kPreviewWidth);
    }
  });

  popup_ = new QLabel(nullptr, Qt::ToolTip | Qt::FramelessWindowHint);
  popup_->setStyleSheet(
      "QLabel { background: #141720; color: #e8ecf4; border: 1px solid #3a4459; "
      "border-radius: 4px; padding: 3px; }");
  auto* box = new QVBoxLayout(popup_);
  box->setContentsMargins(4, 4, 4, 4);
  box->setSpacing(2);

  popup_image_ = new QLabel(popup_);
  popup_image_->setAlignment(Qt::AlignCenter);
  popup_image_->setFixedSize(kPreviewWidth, kPreviewHeight);
  popup_image_->setStyleSheet("background: #0d1017; border: none;");
  popup_image_->hide();
  box->addWidget(popup_image_);

  popup_time_ = new QLabel(popup_);
  popup_time_->setAlignment(Qt::AlignCenter);
  popup_time_->setStyleSheet("border: none; font-family: monospace; font-size: 11px;");
  box->addWidget(popup_time_);
  popup_->hide();
}

ScrubBarWidget::~ScrubBarWidget() {
  delete popup_;
  popup_ = nullptr;
}

QSize ScrubBarWidget::sizeHint() const { return QSize(480, 34); }

void ScrubBarWidget::set_duration_ms(int64_t duration_ms) {
  duration_ms_ = std::max<int64_t>(0, duration_ms);
  update();
}

void ScrubBarWidget::set_position_ms(int64_t position_ms) {
  position_ms_ = std::max<int64_t>(0, position_ms);
  if (!dragging_) {
    update();
  }
}

void ScrubBarWidget::set_range_ms(std::optional<int64_t> start_ms,
                                  std::optional<int64_t> end_ms) {
  start_ms_ = start_ms;
  end_ms_ = end_ms;
  update();
}

void ScrubBarWidget::set_ab_loop(const AbLoopState& ab) {
  ab_loop_ = ab;
  update();
}

void ScrubBarWidget::set_cuts(const std::vector<CutRange>& cuts) {
  cuts_ = cuts;
  update();
}

void ScrubBarWidget::set_tags(const std::vector<TimelineTag>& tags) {
  tags_ = tags;
  update();
}

void ScrubBarWidget::set_time_format(TimeDisplayFormat fmt) {
  time_format_ = fmt;
  update();
}

void ScrubBarWidget::set_hover_thumbnail(int64_t ts_ms, const QImage& image) {
  if (!popup_ || !popup_->isVisible() || image.isNull()) {
    return;
  }
  if (last_hover_ms_ >= 0 && std::abs(ts_ms - last_hover_ms_) > 1500) {
    return;
  }
  QPixmap pm = QPixmap::fromImage(image).scaled(
      kPreviewWidth, kPreviewHeight, Qt::KeepAspectRatio, Qt::SmoothTransformation);
  popup_image_->setPixmap(pm);
  popup_image_->show();
  popup_->adjustSize();
}

int64_t ScrubBarWidget::x_to_ms(double x) const {
  if (duration_ms_ <= 0) return 0;
  const double usable = std::max(1.0, static_cast<double>(width() - 2 * kTrackMarginX));
  const double frac = std::clamp((x - kTrackMarginX) / usable, 0.0, 1.0);
  return static_cast<int64_t>(std::llround(frac * static_cast<double>(duration_ms_)));
}

double ScrubBarWidget::ms_to_x(int64_t ms) const {
  if (duration_ms_ <= 0) return kTrackMarginX;
  const double usable = std::max(1.0, static_cast<double>(width() - 2 * kTrackMarginX));
  const double frac = std::clamp(static_cast<double>(ms) / static_cast<double>(duration_ms_),
                                 0.0, 1.0);
  return kTrackMarginX + frac * usable;
}

void ScrubBarWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);

  const int track_y = (height() - kTrackHeight) / 2;
  const int track_w = std::max(1, width() - 2 * kTrackMarginX);
  const QRectF track_rect(kTrackMarginX, track_y, track_w, kTrackHeight);

  // Base track.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0x28, 0x2f, 0x3f));
  p.drawRoundedRect(track_rect, 4.0, 4.0);

  if (duration_ms_ <= 0) {
    return;
  }

  // Played fill.
  const int64_t shown_ms = dragging_ ? drag_ms_ : position_ms_;
  const double head_x = ms_to_x(shown_ms);
  p.setBrush(QColor(0x4b, 0x7b, 0xec));
  p.drawRoundedRect(QRectF(kTrackMarginX, track_y, std::max(0.0, head_x - kTrackMarginX), kTrackHeight),
                    4.0, 4.0);

  // Active extraction range [start_ms, end_ms].
  if (start_ms_.has_value() && end_ms_.has_value() && *end_ms_ > *start_ms_) {
    const double x0 = ms_to_x(*start_ms_);
    const double x1 = ms_to_x(*end_ms_);
    p.setBrush(QColor(0x26, 0xde, 0x81, 140));
    p.drawRect(QRectF(x0, track_y - 2, std::max(2.0, x1 - x0), kTrackHeight + 4));
  }

  // Cut spans inside track.
  p.setBrush(QColor(0xeb, 0x3b, 0x5a, 185));
  for (const auto& cut : cuts_) {
    if (cut.end_ms > cut.start_ms) {
      const double x0 = ms_to_x(cut.start_ms);
      const double x1 = ms_to_x(cut.end_ms);
      p.drawRect(QRectF(x0, track_y, std::max(2.0, x1 - x0), kTrackHeight));
    }
  }

  // A/B loop bracket above the track.
  if (ab_loop_.a_ms.has_value() || ab_loop_.b_ms.has_value()) {
    const QColor ab_col = ab_loop_.is_active() ? QColor(0x00, 0xd2, 0xd3) : QColor(0x88, 0xa0, 0xb8);
    p.setPen(QPen(ab_col, 2.0));
    if (ab_loop_.a_ms.has_value() && ab_loop_.b_ms.has_value()) {
      const double xa = ms_to_x(*ab_loop_.a_ms);
      const double xb = ms_to_x(*ab_loop_.b_ms);
      p.drawLine(QPointF(xa, track_y - 5), QPointF(xb, track_y - 5));
      p.drawLine(QPointF(xa, track_y - 7), QPointF(xa, track_y - 2));
      p.drawLine(QPointF(xb, track_y - 7), QPointF(xb, track_y - 2));
    } else if (ab_loop_.a_ms.has_value()) {
      const double xa = ms_to_x(*ab_loop_.a_ms);
      p.drawLine(QPointF(xa, track_y - 7), QPointF(xa, track_y - 2));
    } else if (ab_loop_.b_ms.has_value()) {
      const double xb = ms_to_x(*ab_loop_.b_ms);
      p.drawLine(QPointF(xb, track_y - 7), QPointF(xb, track_y - 2));
    }
  }

  // Tag tick marks below the track.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0xfe, 0xca, 0x57));
  for (const auto& tag : tags_) {
    const double tx = ms_to_x(tag.time_ms);
    p.drawRect(QRectF(tx - 1.5, track_y + kTrackHeight + 2, 3.0, 6.0));
  }

  // Playhead handle.
  p.setBrush(QColor(0xf5, 0xf7, 0xfa));
  p.setPen(QPen(QColor(0x1b, 0x22, 0x33), 1.5));
  p.drawEllipse(QPointF(head_x, track_y + kTrackHeight * 0.5), 6.5, 6.5);
}

void ScrubBarWidget::mousePressEvent(QMouseEvent* event) {
  const int64_t ms = x_to_ms(event->position().x());
  if (event->button() == Qt::RightButton) {
    emit context_menu_requested(event->globalPosition().toPoint(), static_cast<qint64>(ms));
    event->accept();
    return;
  }
  if (event->button() == Qt::LeftButton && duration_ms_ > 0) {
    dragging_ = true;
    drag_ms_ = ms;
    update();
    emit scrub_started(static_cast<qint64>(ms));
    emit scrub_moved(static_cast<qint64>(ms));
    update_hover_popup(event->position().toPoint(), ms);
    event->accept();
    return;
  }
  QWidget::mousePressEvent(event);
}

void ScrubBarWidget::mouseMoveEvent(QMouseEvent* event) {
  if (duration_ms_ <= 0) {
    return;
  }
  const int64_t ms = x_to_ms(event->position().x());
  if (dragging_) {
    drag_ms_ = ms;
    update();
    emit scrub_moved(static_cast<qint64>(ms));
  }
  update_hover_popup(event->position().toPoint(), ms);
  event->accept();
}

void ScrubBarWidget::mouseReleaseEvent(QMouseEvent* event) {
  if (event->button() == Qt::LeftButton && dragging_) {
    dragging_ = false;
    const int64_t ms = x_to_ms(event->position().x());
    position_ms_ = ms;
    update();
    emit scrub_committed(static_cast<qint64>(ms));
    event->accept();
    return;
  }
  QWidget::mouseReleaseEvent(event);
}

void ScrubBarWidget::leaveEvent(QEvent* event) {
  if (!dragging_) {
    hide_hover_popup();
  }
  QWidget::leaveEvent(event);
}

void ScrubBarWidget::update_hover_popup(const QPoint& local_pos, int64_t hover_ms) {
  if (!popup_ || duration_ms_ <= 0) return;

  popup_time_->setText(QString::fromStdString(format_time_ms(hover_ms, time_format_)));
  popup_->adjustSize();

  const QPoint global_top = mapToGlobal(QPoint(local_pos.x(), 0));
  const int px = global_top.x() - popup_->width() / 2;
  const int py = global_top.y() - popup_->height() - 8;
  popup_->move(px, py);
  popup_->show();

  if (std::abs(hover_ms - last_hover_ms_) >= 100 || last_hover_ms_ < 0) {
    last_hover_ms_ = hover_ms;
    hover_debounce_.start();
  }
}

void ScrubBarWidget::hide_hover_popup() {
  hover_debounce_.stop();
  last_hover_ms_ = -1;
  if (popup_) {
    popup_->hide();
    popup_image_->hide();
  }
}

}  // namespace rp::dashboard::extract
