#pragma once

#include <QImage>
#include <QOpenGLWidget>
#include <QPoint>
#include <QString>

#include <atomic>
#include <cstdint>
#include <memory>
#include <optional>

#include "mpv_engine.hpp"

namespace rp::dashboard::extract {

// Qt 6 QOpenGLWidget embedding libmpv via the official OpenGL render API.
//
// Opens local files directly via `MpvEngine` (no proxy, no `/extract/preview`),
// renders video frames directly into Qt's framebuffer object, supports
// click-to-toggle playback (parity row 18), wheel seek (+/- wheel_seek_ms,
// Shift 10x, parity row 22), double-click fullscreen, and right-click context
// menu (parity row 43).
class MpvWidget : public QOpenGLWidget {
  Q_OBJECT

 public:
  explicit MpvWidget(QWidget* parent = nullptr);
  ~MpvWidget() override;

  MpvEngine& engine() { return engine_; }
  const MpvEngine& engine() const { return engine_; }

  void set_wheel_seek_ms(int64_t ms);
  int64_t wheel_seek_ms() const { return wheel_seek_ms_; }

  bool open_file(const QString& path, bool start_paused = true, int64_t initial_pos_ms = 0);
  void play();
  void pause();
  void toggle_pause();
  void seek_absolute_ms(int64_t ms, bool exact = true);
  void seek_relative_ms(int64_t delta_ms, bool exact = true);
  void frame_step();
  void frame_back_step();
  void set_speed(double speed);
  void set_volume(int volume);
  void set_muted(bool muted);
  void set_ab_loop(std::optional<int64_t> a_ms, std::optional<int64_t> b_ms);
  void clear_ab_loop();

  // Captures the currently displayed frame as a QImage via libmpv `screenshot-raw`.
  QImage grab_current_frame();

 signals:
  void state_updated(const rp::dashboard::extract::MpvSnapshot& snap);
  void playback_toggled_by_click();
  void wheel_seek_requested(qint64 delta_ms);
  void fullscreen_toggle_requested();
  void context_menu_requested(const QPoint& global_pos);
  void error_occurred(const QString& message);

 protected:
  void initializeGL() override;
  void paintGL() override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseDoubleClickEvent(QMouseEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;

 private slots:
  void on_mpv_events();
  void on_render_update();
  void on_gl_context_about_to_destroy();

 private:
  static void* get_proc_address(void* ctx, const char* name);

  MpvEngine engine_;
  std::shared_ptr<std::atomic<bool>> alive_ = std::make_shared<std::atomic<bool>>(true);
  int64_t wheel_seek_ms_ = 100;
  bool gl_initialized_ = false;
  QString pending_open_path_;
  bool pending_open_paused_ = true;
  int64_t pending_open_pos_ms_ = 0;
};

}  // namespace rp::dashboard::extract

Q_DECLARE_METATYPE(rp::dashboard::extract::MpvSnapshot)
