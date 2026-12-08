// Qt 6 embedded clip player for the Review viewer (#224). See clip_player_widget.hpp.
#include "clip_player_widget.hpp"

#include "review_model.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

#include "screens/extract/player/mpv_widget.hpp"  // extract_player_qt public include dir

#include <cmath>

namespace rp::dashboard::review {

ClipPlayerWidget::ClipPlayerWidget(QWidget* parent) : QWidget(parent) {
  mpv_ = new rp::dashboard::extract::MpvWidget(this);
  mpv_->setMinimumHeight(280);
  connect(mpv_, &rp::dashboard::extract::MpvWidget::state_updated, this, &ClipPlayerWidget::on_snapshot);

  auto* transport = new QHBoxLayout();
  auto* frame_back = new QPushButton(QStringLiteral("⏮ frame"), this);
  play_btn_ = new QPushButton(QStringLiteral("Play"), this);
  auto* frame_fwd = new QPushButton(QStringLiteral("frame ⏭"), this);
  speed_combo_ = new QComboBox(this);
  for (double speed : clip_speeds()) {
    speed_combo_->addItem(QStringLiteral("%1×").arg(speed), speed);
  }
  speed_combo_->setCurrentIndex(3);  // 1×
  loop_check_ = new QCheckBox(QStringLiteral("loop"), this);
  loop_check_->setChecked(true);
  counter_ = new QLabel(this);
  transport->addWidget(frame_back);
  transport->addWidget(play_btn_);
  transport->addWidget(frame_fwd);
  transport->addWidget(speed_combo_);
  transport->addWidget(loop_check_);
  transport->addWidget(counter_, /*stretch*/ 1);
  update_counter();

  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->addWidget(mpv_);
  layout->addLayout(transport);

  connect(frame_back, &QPushButton::clicked, this, [this] { step_frames(-1); });
  connect(frame_fwd, &QPushButton::clicked, this, [this] { step_frames(1); });
  connect(play_btn_, &QPushButton::clicked, this, &ClipPlayerWidget::toggle_play);
  connect(speed_combo_, &QComboBox::currentIndexChanged, this, [this](int index) {
    mpv_->set_speed(speed_combo_->itemData(index).toDouble());
  });
}

ClipPlayerWidget::~ClipPlayerWidget() = default;

void ClipPlayerWidget::open(const QString& url, const QString& authorization) {
  was_eof_ = false;
  watched_ = false;
  update_counter();
  mpv_->engine().set_http_authorization(authorization.toStdString());
  mpv_->open_file(url, /*start_paused=*/true);
}

bool ClipPlayerWidget::is_loaded() const { return mpv_->engine().snapshot().loaded; }

void ClipPlayerWidget::set_take_fps(double fps) { take_fps_ = fps > 0.0 && fps <= 120.0 ? fps : 16.0; }

double ClipPlayerWidget::time_s() const {
  return static_cast<double>(mpv_->engine().snapshot().time_pos_ms) / 1000.0;
}

double ClipPlayerWidget::duration_s() const {
  return static_cast<double>(mpv_->engine().snapshot().duration_ms) / 1000.0;
}

void ClipPlayerWidget::restart_play() {
  mpv_->seek_absolute_ms(0);
  mpv_->play();
}

void ClipPlayerWidget::pause_playback() { mpv_->pause(); }

void ClipPlayerWidget::step_frames(int delta_frames) {
  mpv_->pause();
  const double target = next_shared_time(time_s(), delta_frames, take_fps_, duration_s());
  mpv_->seek_absolute_ms(static_cast<int64_t>(std::llround(target * 1000.0)));
}

void ClipPlayerWidget::seek_to_s(double seconds) {
  mpv_->pause();
  mpv_->seek_absolute_ms(static_cast<int64_t>(std::llround(seconds * 1000.0)));
}

void ClipPlayerWidget::toggle_play() { mpv_->toggle_pause(); }

void ClipPlayerWidget::on_snapshot(const rp::dashboard::extract::MpvSnapshot& snap) {
  play_btn_->setText(snap.paused ? QStringLiteral("Play") : QStringLiteral("Pause"));
  if (snap.eof_reached && !was_eof_) {
    watched_ = true;
    emit watched();
    if (loop_check_->isChecked()) restart_play();
  }
  was_eof_ = snap.eof_reached;
  update_counter();
  emit time_changed(time_s(), duration_s());
}

void ClipPlayerWidget::update_counter() {
  const double duration = duration_s();
  const int frame = static_cast<int>(std::llround(time_s() * take_fps_));
  const QString total =
      duration > 0.0 ? QString::number(static_cast<int>(std::llround(duration * take_fps_))) : QStringLiteral("?");
  counter_->setText(QStringLiteral("frame %1 / %2 at %3 fps%4")
                        .arg(frame)
                        .arg(total)
                        .arg(take_fps_)
                        .arg(watched_ ? QStringLiteral(" · played to the end once") : QString()));
}

}  // namespace rp::dashboard::review
