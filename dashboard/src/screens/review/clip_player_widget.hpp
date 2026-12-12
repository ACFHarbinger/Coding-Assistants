// Qt 6 embedded clip player for the Review viewer (#224). Wraps the #217
// MpvWidget (libmpv OpenGL surface) with the web ClipPlayer transport row
// (dashboard/src/screens/Review.tsx): play/pause, one-frame step at the take
// fps, speed presets, loop switch and a frame counter. Built only when the
// Extract player lane is available (RP_REVIEW_WITH_PLAYER).
#pragma once

#include <QWidget>

class QCheckBox;
class QComboBox;
class QLabel;
class QPushButton;

namespace rp::dashboard::extract {
class MpvWidget;
struct MpvSnapshot;
}

namespace rp::dashboard::review {

// One embedded clip. The overseer ReviewWidget owns 0-2 of these (open clip +
// blind-compare clip), drives the shared Play both / Step both through
// restart_play()/step_frames() and keeps the sync group in review_model.
class ClipPlayerWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ClipPlayerWidget(QWidget* parent = nullptr);
  ~ClipPlayerWidget() override;

  // `authorization` is the control server's bearer header value; empty sends none.
  void open(const QString& url, const QString& authorization = QString());
  bool is_loaded() const;

  // Take fps from the clip's .take.json record (frameRate() in the web);
  // frame steps seek at this rate, not at the container fps.
  void set_take_fps(double fps);
  double take_fps() const { return take_fps_; }

  double time_s() const;
  double duration_s() const;

  // syncPlay(): back to the beginning and play.
  void restart_play();
  void pause_playback();
  // stepBoth(delta): pause, then an exact seek of delta frames at the take fps.
  void step_frames(int delta_frames);
  // Exact seek (used by the ReviewWidget with the shared sync-group targets).
  void seek_to_s(double seconds);

  bool is_watched() const { return watched_; }

 signals:
  // First time playback reaches the end (web onWatched -> watched_all).
  void watched();
  void time_changed(double time_s, double duration_s);

 private slots:
  void on_snapshot(const rp::dashboard::extract::MpvSnapshot& snap);
  void toggle_play();

 private:
  void update_counter();

  rp::dashboard::extract::MpvWidget* mpv_ = nullptr;
  QLabel* counter_ = nullptr;
  QPushButton* play_btn_ = nullptr;
  QComboBox* speed_combo_ = nullptr;
  QCheckBox* loop_check_ = nullptr;
  double take_fps_ = 16.0;
  bool was_eof_ = false;
  bool watched_ = false;
};

}  // namespace rp::dashboard::review
