#pragma once

#include <QImage>
#include <QLabel>
#include <QPoint>
#include <QTimer>
#include <QWidget>

#include <cstdint>
#include <optional>
#include <vector>

#include "player_session.hpp"
#include "time_format.hpp"

namespace rp::dashboard::extract {

// Full-duration timeline scrub bar (parity rows 19, 19b, 37-43):
//   - Covers 0..duration_ms over the entire file without reloading.
//   - Paints active range [start_ms, end_ms], cuts, A/B loop bracket, and tag ticks.
//   - Drag-scrubs smoothly and shows an optional hover thumbnail preview popup
//     (fed via `set_hover_thumbnail` from mpv `screenshot-raw` or `/extract/still`).
class ScrubBarWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ScrubBarWidget(QWidget* parent = nullptr);
  ~ScrubBarWidget() override;

  void set_duration_ms(int64_t duration_ms);
  void set_position_ms(int64_t position_ms);
  void set_range_ms(std::optional<int64_t> start_ms, std::optional<int64_t> end_ms);
  void set_ab_loop(const AbLoopState& ab);
  void set_cuts(const std::vector<CutRange>& cuts);
  void set_tags(const std::vector<TimelineTag>& tags);
  void set_time_format(TimeDisplayFormat fmt);

  int64_t duration_ms() const { return duration_ms_; }
  int64_t position_ms() const { return position_ms_; }
  bool is_dragging() const { return dragging_; }

  // Supplies a rendered thumbnail image for the currently hovered timestamp.
  void set_hover_thumbnail(int64_t ts_ms, const QImage& image);

 signals:
  void scrub_started(qint64 ms);
  void scrub_moved(qint64 ms);
  void scrub_committed(qint64 ms);
  void hover_thumbnail_requested(qint64 ms, int width);
  void context_menu_requested(const QPoint& global_pos, qint64 at_ms);

 protected:
  void paintEvent(QPaintEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void leaveEvent(QEvent* event) override;
  QSize sizeHint() const override;

 private:
  int64_t x_to_ms(double x) const;
  double ms_to_x(int64_t ms) const;
  void update_hover_popup(const QPoint& local_pos, int64_t hover_ms);
  void hide_hover_popup();

  int64_t duration_ms_ = 0;
  int64_t position_ms_ = 0;
  std::optional<int64_t> start_ms_;
  std::optional<int64_t> end_ms_;
  AbLoopState ab_loop_;
  std::vector<CutRange> cuts_;
  std::vector<TimelineTag> tags_;
  TimeDisplayFormat time_format_ = TimeDisplayFormat::MsMs;

  bool dragging_ = false;
  int64_t drag_ms_ = 0;
  int64_t last_hover_ms_ = -1;
  QTimer hover_debounce_;
  QLabel* popup_ = nullptr;
  QLabel* popup_image_ = nullptr;
  QLabel* popup_time_ = nullptr;
};

}  // namespace rp::dashboard::extract
