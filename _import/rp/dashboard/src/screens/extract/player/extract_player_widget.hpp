#pragma once

#include <QCheckBox>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QImage>
#include <QLabel>
#include <QPushButton>
#include <QSlider>
#include <QSpinBox>
#include <QString>
#include <QWidget>

#include <cstdint>
#include <optional>

#include "mpv_widget.hpp"
#include "player_session.hpp"
#include "scrub_bar_widget.hpp"
#include "shortcuts.hpp"
#include "time_input_widget.hpp"
#include "video_tabs_widget.hpp"

namespace rp::dashboard::extract {

// Full native Extract player widget (#217) ready to embed inside the Extract
// screen (#218 adds options, export, queue, recents, gallery, lightbox around it).
//
// Combines:
//   - Multi-video closable tab bar (`VideoTabsWidget`, parity rows 12-16)
//   - Embedded libmpv OpenGL surface (`MpvWidget`, direct file open, no proxy)
//   - Full-duration scrub bar with range/cuts/A-B/tags + hover thumbnails (`ScrubBarWidget`)
//   - Click-to-type timestamp field (`TimeInputWidget`, parity rows 20-21)
//   - Transport controls: Play/Pause, Frame Back/Forward, configurable Skip,
//     Speed 0.25x-4x, A/B loop controls, Mute/Volume, Fullscreen, Wheel step
//   - Range/Cuts/Tags quick bar + right-click context menu (parity rows 37-43)
//   - Complete Image-Toolkit keyboard shortcut filter (parity rows 22-25, 34)
class ExtractPlayerWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ExtractPlayerWidget(QWidget* parent = nullptr);
  ~ExtractPlayerWidget() override;

  const PlayerSession& session() const { return session_; }
  PlayerSession& session() { return session_; }

  MpvWidget* mpv_widget() { return mpv_; }
  const MpvWidget* mpv_widget() const { return mpv_; }
  ScrubBarWidget* scrub_bar() { return scrub_; }
  TimeInputWidget* time_input() { return time_input_; }
  VideoTabsWidget* video_tabs() { return tabs_; }

  QString active_video_path() const;
  int64_t current_position_ms() const;
  int64_t duration_ms() const;
  double fps() const;
  bool is_fullscreen() const { return fullscreen_; }
  QString player_size_preset() const;
  bool is_vertical_player() const;
  QString ab_a_button_text() const { return ab_a_btn_ ? ab_a_btn_->text() : QString(); }
  QString ab_b_button_text() const { return ab_b_btn_ ? ab_b_btn_->text() : QString(); }
  QString range_start_button_text() const {
    return set_start_btn_ ? set_start_btn_->text() : QString();
  }
  QString range_end_button_text() const {
    return set_end_btn_ ? set_end_btn_->text() : QString();
  }

  // Persistence helpers for SettingsStore (#216 / #218).
  QString save_session_json() const;
  bool restore_session_json(const QString& json);

 public slots:
  // Opens a local video directly in libmpv (or switches to its existing tab).
  void open_video(const QString& path, bool start_paused = true);
  void close_tab(int index);
  void close_video_by_path(const QString& path);
  void seek_to_ms(qint64 ms, bool pause_after = false);
  void toggle_play();
  void pause_playback();
  void frame_step();
  void frame_back_step();
  void set_playback_speed(double speed);
  void set_volume(int volume);
  void toggle_mute();
  void set_seek_step_ms(qint64 ms);
  void set_player_size(const QString& preset, bool vertical);
  void toggle_fullscreen();
  void exit_fullscreen();
  void set_hover_thumbnail(qint64 ts_ms, const QImage& image);

  // Range / A-B / Cuts / Tags actions.
  void set_range_start_here();
  void set_range_end_here();
  void go_range_start();
  void go_range_end();
  void clear_range();
  void set_ab_a_here();
  void set_ab_b_here();
  void toggle_ab_loop();
  void clear_ab_loop();
  void add_cut_from_range();
  void add_tag_here(const QString& label = QString());

 signals:
  // Integration signals consumed by #218 Extract side panels.
  void active_video_changed(const QString& path);
  void position_changed(qint64 ms);
  void duration_changed(qint64 ms, double fps);
  void playback_state_changed(bool paused);
  void range_changed(qint64 start_ms, qint64 end_ms, bool valid, qint64 effective_ms);
  void cuts_changed();
  void tags_changed();
  void snapshot_requested(qint64 snapped_ms);
  void extract_range_requested();
  void hover_thumbnail_requested(qint64 ts_ms, int width);
  void open_external_requested(const QString& path);
  void status_message(const QString& message);
  void error_message(const QString& message);

 protected:
  bool eventFilter(QObject* watched, QEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;

 private:
  void build_ui();
  void wire_signals();
  void apply_active_tab_to_engine(bool load_file);
  void apply_player_viewport_size();
  void refresh_ui_from_session();
  void rebuild_chips_bar();
  void show_context_menu(const QPoint& global_pos, std::optional<int64_t> at_ms);
  bool dispatch_action(PlayerAction action);
  static KeyCode map_qt_key(int qt_key);
  static bool is_text_input_widget(const QWidget* w);

  PlayerSession session_;
  bool fullscreen_ = false;
  bool was_playing_before_scrub_ = false;
  bool updating_controls_ = false;

  // Layout containers & widgets.
  VideoTabsWidget* tabs_ = nullptr;
  QWidget* video_host_ = nullptr;
  MpvWidget* mpv_ = nullptr;
  ScrubBarWidget* scrub_ = nullptr;
  TimeInputWidget* time_input_ = nullptr;
  QLabel* duration_label_ = nullptr;
  QComboBox* time_fmt_combo_ = nullptr;

  // Transport buttons & controls.
  QPushButton* play_btn_ = nullptr;
  QPushButton* frame_back_btn_ = nullptr;
  QPushButton* frame_fwd_btn_ = nullptr;
  QPushButton* skip_back_btn_ = nullptr;
  QDoubleSpinBox* skip_amount_spin_ = nullptr;
  QComboBox* skip_unit_combo_ = nullptr;
  QPushButton* skip_fwd_btn_ = nullptr;
  QComboBox* speed_combo_ = nullptr;
  QComboBox* subs_combo_ = nullptr;
  uint64_t subs_loaded_count_ = 0;
  void refresh_subtitle_tracks();
  QPushButton* ab_a_btn_ = nullptr;
  QPushButton* ab_b_btn_ = nullptr;
  QPushButton* ab_toggle_btn_ = nullptr;
  QPushButton* ab_clear_btn_ = nullptr;
  QPushButton* mute_btn_ = nullptr;
  QSlider* volume_slider_ = nullptr;
  QSpinBox* wheel_step_spin_ = nullptr;
  QComboBox* player_size_combo_ = nullptr;
  QCheckBox* vertical_player_check_ = nullptr;
  QPushButton* fullscreen_btn_ = nullptr;

  // Range / Cuts / Tags quick strip.
  QPushButton* set_start_btn_ = nullptr;
  QPushButton* go_start_btn_ = nullptr;
  QPushButton* set_end_btn_ = nullptr;
  QPushButton* go_end_btn_ = nullptr;
  QPushButton* clear_range_btn_ = nullptr;
  QPushButton* add_cut_btn_ = nullptr;
  QPushButton* add_tag_btn_ = nullptr;
  QLabel* range_info_label_ = nullptr;
  QWidget* chips_bar_ = nullptr;
  QLabel* status_banner_ = nullptr;
};

}  // namespace rp::dashboard::extract
