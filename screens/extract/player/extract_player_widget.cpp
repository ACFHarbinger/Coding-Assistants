#include "extract_player_widget.hpp"

#include <QAbstractSpinBox>
#include <QAction>
#include <QApplication>
#include <QHBoxLayout>
#include <QInputDialog>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QMenu>
#include <QPlainTextEdit>
#include <QResizeEvent>
#include <QTextEdit>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::extract {

ExtractPlayerWidget::ExtractPlayerWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  wire_signals();
  refresh_ui_from_session();
  if (qApp) {
    qApp->installEventFilter(this);
  }
}

ExtractPlayerWidget::~ExtractPlayerWidget() {
  if (qApp) {
    qApp->removeEventFilter(this);
  }
}

void ExtractPlayerWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(6, 6, 6, 6);
  root->setSpacing(6);

  // 1. Multi-video tabs strip (parity rows 12-16).
  tabs_ = new VideoTabsWidget(this);
  root->addWidget(tabs_);

  // 2. Embedded libmpv OpenGL video surface (centered when Player Size preset is active; row 30).
  video_host_ = new QWidget(this);
  video_host_->setStyleSheet("background-color: #0b0d12;");
  auto* host_layout = new QVBoxLayout(video_host_);
  host_layout->setContentsMargins(0, 0, 0, 0);
  mpv_ = new MpvWidget(video_host_);
  host_layout->addWidget(mpv_, 1);
  root->addWidget(video_host_, 1);

  // 3. Scrub bar + TimeInput + Duration + Format selector.
  auto* timeline_row = new QHBoxLayout();
  timeline_row->setSpacing(8);

  time_input_ = new TimeInputWidget(this);
  timeline_row->addWidget(time_input_);

  scrub_ = new ScrubBarWidget(this);
  timeline_row->addWidget(scrub_, 1);

  duration_label_ = new QLabel("/ 00:00:000", this);
  duration_label_->setStyleSheet("font-family: monospace;");
  timeline_row->addWidget(duration_label_);

  time_fmt_combo_ = new QComboBox(this);
  time_fmt_combo_->addItem("m:s:ms", static_cast<int>(TimeDisplayFormat::MsMs));
  time_fmt_combo_->addItem("h:m:s", static_cast<int>(TimeDisplayFormat::Hms));
  time_fmt_combo_->addItem("ms", static_cast<int>(TimeDisplayFormat::Milliseconds));
  time_fmt_combo_->addItem("us", static_cast<int>(TimeDisplayFormat::Microseconds));
  time_fmt_combo_->setToolTip("Extractor Time Display Format");
  timeline_row->addWidget(time_fmt_combo_);

  root->addLayout(timeline_row);

  // 4. Main transport toolbar.
  auto* transport = new QHBoxLayout();
  transport->setSpacing(6);

  auto make_btn = [this](const QString& text, const QString& tip) {
    auto* btn = new QPushButton(text, this);
    btn->setToolTip(tip);
    btn->setFocusPolicy(Qt::NoFocus);  // Prevent Space key from re-clicking focused buttons.
    return btn;
  };

  play_btn_ = make_btn("Play", "Play / Pause (Space)");
  play_btn_->setCheckable(true);
  frame_back_btn_ = make_btn("◀|", "Step back 1 frame (, or Shift+Left)");
  frame_fwd_btn_ = make_btn("|▶", "Step forward 1 frame (. or Shift+Right)");
  skip_back_btn_ = make_btn("« Back", "Jump back by configured amount");

  skip_amount_spin_ = new QDoubleSpinBox(this);
  skip_amount_spin_->setRange(0.01, 3600.0);
  skip_amount_spin_->setDecimals(2);
  skip_amount_spin_->setValue(session_.preferences().skip_amount);
  skip_amount_spin_->setFixedWidth(70);
  skip_amount_spin_->setToolTip("Skip step amount");

  skip_unit_combo_ = new QComboBox(this);
  skip_unit_combo_->addItem("ms", static_cast<int>(SkipUnit::Milliseconds));
  skip_unit_combo_->addItem("s", static_cast<int>(SkipUnit::Seconds));
  skip_unit_combo_->addItem("m", static_cast<int>(SkipUnit::Minutes));
  skip_unit_combo_->addItem("us", static_cast<int>(SkipUnit::Microseconds));
  skip_unit_combo_->setCurrentIndex(1);  // seconds

  skip_fwd_btn_ = make_btn("Skip »", "Skip ahead by configured amount");

  speed_combo_ = new QComboBox(this);
  for (double s : playback_speed_presets()) {
    speed_combo_->addItem(QString::number(s, 'g', 3) + "x", s);
  }
  speed_combo_->setCurrentText("1x");
  speed_combo_->setToolTip("Playback speed (- / + / 0)");

  ab_a_btn_ = make_btn("Loop A [00:00]",
                      "Set playback-loop in-point at the playhead (A). Not the extraction Start.");
  ab_b_btn_ = make_btn("Loop B [00:00]",
                      "Set playback-loop out-point at the playhead (B). Not the extraction End.");
  ab_toggle_btn_ = make_btn("Loop", "Toggle playback loop between Loop A and Loop B (L)");
  ab_toggle_btn_->setCheckable(true);
  ab_clear_btn_ = make_btn("Clear loop", "Clear playback loop (Shift+A or Shift+L)");
  ab_a_btn_->setMinimumWidth(128);
  ab_b_btn_->setMinimumWidth(128);

  mute_btn_ = make_btn("Muted", "Mute / Unmute (M)");
  mute_btn_->setCheckable(true);
  mute_btn_->setChecked(true);

  volume_slider_ = new QSlider(Qt::Horizontal, this);
  volume_slider_->setRange(0, 100);
  volume_slider_->setValue(0);
  volume_slider_->setFixedWidth(84);
  volume_slider_->setToolTip("Volume (0-100)");

  wheel_step_spin_ = new QSpinBox(this);
  wheel_step_spin_->setRange(10, 5000);
  wheel_step_spin_->setSingleStep(50);
  wheel_step_spin_->setSuffix(" ms");
  wheel_step_spin_->setValue(static_cast<int>(session_.preferences().wheel_seek_ms));
  wheel_step_spin_->setFixedWidth(86);
  wheel_step_spin_->setToolTip("Mouse wheel & Left/Right arrow seek step (10-5000 ms)");

  player_size_combo_ = new QComboBox(this);
  player_size_combo_->addItem("Fit", "Fit");
  player_size_combo_->addItem("720p", "720p");
  player_size_combo_->addItem("1080p", "1080p");
  player_size_combo_->addItem("1440p", "1440p");
  player_size_combo_->addItem("4K", "4K");
  player_size_combo_->setToolTip("Player viewport size preset (parity row 30)");
  player_size_combo_->setFocusPolicy(Qt::NoFocus);

  vertical_player_check_ = new QCheckBox("Vert", this);
  vertical_player_check_->setToolTip("Portrait 9:16 player viewport (parity row 30)");
  vertical_player_check_->setFocusPolicy(Qt::NoFocus);

  fullscreen_btn_ = make_btn("Fullscreen", "Toggle Fullscreen (F, Esc to exit)");

  transport->addWidget(play_btn_);
  transport->addWidget(frame_back_btn_);
  transport->addWidget(frame_fwd_btn_);
  transport->addSpacing(4);
  transport->addWidget(skip_back_btn_);
  transport->addWidget(skip_amount_spin_);
  transport->addWidget(skip_unit_combo_);
  transport->addWidget(skip_fwd_btn_);
  transport->addSpacing(4);
  transport->addWidget(speed_combo_);
  subs_combo_ = new QComboBox(this);
  subs_combo_->setToolTip("Subtitles (off by default)");
  subs_combo_->addItem("Subs: off", QVariant::fromValue<qlonglong>(0));
  connect(subs_combo_, QOverload<int>::of(&QComboBox::activated), this, [this](int idx) {
    mpv_->engine().set_subtitle_track(subs_combo_->itemData(idx).toLongLong());
  });
  transport->addWidget(subs_combo_);
  transport->addStretch(1);
  root->addLayout(transport);

  // 4b. Audio / size / fullscreen (no loop or range controls — those are the next rows).
  auto* transport2 = new QHBoxLayout();
  transport2->setSpacing(6);
  transport2->addStretch(1);
  transport2->addWidget(mute_btn_);
  transport2->addWidget(volume_slider_);
  transport2->addWidget(wheel_step_spin_);
  transport2->addWidget(player_size_combo_);
  transport2->addWidget(vertical_player_check_);
  transport2->addWidget(fullscreen_btn_);
  root->addLayout(transport2);

  // 4c. Playback loop on its own row so Loop A/B times are not confused with
  // extraction Start/End, and so the labels are not clipped by the audio row.
  auto* loop_row = new QHBoxLayout();
  loop_row->setSpacing(6);
  auto* loop_caption = new QLabel("Playback loop", this);
  loop_caption->setObjectName("extractLoopCaption");
  loop_caption->setStyleSheet("color: #9aa7bd; font-weight: 600;");
  loop_caption->setToolTip(
      "In/out points for looping playback while you inspect the clip. "
      "Extraction still uses Start/End on the next row.");
  loop_row->addWidget(loop_caption);
  loop_row->addWidget(ab_a_btn_);
  loop_row->addWidget(ab_b_btn_);
  loop_row->addWidget(ab_toggle_btn_);
  loop_row->addWidget(ab_clear_btn_);
  loop_row->addStretch(1);
  root->addLayout(loop_row);

  connect(player_size_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this](int) {
            if (updating_controls_) return;
            set_player_size(player_size_combo_->currentData().toString(),
                            vertical_player_check_->isChecked());
          });
  connect(vertical_player_check_, &QCheckBox::toggled, this, [this](bool checked) {
    if (updating_controls_) return;
    set_player_size(player_size_combo_->currentData().toString(), checked);
  });

  // 5. Range / Cuts / Tags quick strip (parity rows 33, 37-42).
  auto* range_row = new QHBoxLayout();
  range_row->setSpacing(6);

  auto* range_caption = new QLabel("Extraction range", this);
  range_caption->setObjectName("extractRangeCaption");
  range_caption->setStyleSheet("color: #9aa7bd; font-weight: 600;");
  range_caption->setToolTip(
      "Start/End of the range that Extract / Add Cut will use. "
      "Not the playback loop on the row above.");
  set_start_btn_ = make_btn("Start [00:00]", "Set extraction start at playhead ([)");
  go_start_btn_ = make_btn("Go", "Jump to extraction start and pause (Home)");
  set_end_btn_ = make_btn("End [00:00]", "Set extraction end at playhead (])");
  go_end_btn_ = make_btn("Go", "Jump to extraction end and pause (End)");
  clear_range_btn_ = make_btn("Clear range", "Clear extraction Start/End markers");
  add_cut_btn_ = make_btn("Add Cut", "Add active range as a cut (C)");
  add_tag_btn_ = make_btn("Add Tag", "Add named timeline tag at playhead (T)");

  range_info_label_ = new QLabel("No range selected", this);
  range_info_label_->setStyleSheet("color: #9aa7bd;");

  range_row->addWidget(range_caption);
  range_row->addWidget(set_start_btn_);
  range_row->addWidget(go_start_btn_);
  range_row->addWidget(set_end_btn_);
  range_row->addWidget(go_end_btn_);
  range_row->addWidget(clear_range_btn_);
  range_row->addSpacing(6);
  range_row->addWidget(add_cut_btn_);
  range_row->addWidget(add_tag_btn_);
  range_row->addStretch(1);
  range_row->addWidget(range_info_label_);
  root->addLayout(range_row);

  // 5b. Cuts & Tags interactive chips bar (auto-hidden when empty; parity rows 40 & 42).
  chips_bar_ = new QWidget(this);
  auto* chips_layout = new QHBoxLayout(chips_bar_);
  chips_layout->setContentsMargins(0, 0, 0, 0);
  chips_layout->setSpacing(4);
  chips_bar_->hide();
  root->addWidget(chips_bar_);

  // 6. Status / error banner (parity row 13 & row 32).
  status_banner_ = new QLabel(this);
  status_banner_->setWordWrap(true);
  status_banner_->hide();
  root->addWidget(status_banner_);
}

void ExtractPlayerWidget::wire_signals() {
  // Tabs.
  connect(tabs_, &VideoTabsWidget::tab_selected, this, [this](int index) {
    if (session_.switch_to(index)) {
      apply_active_tab_to_engine(true);
      refresh_ui_from_session();
      emit active_video_changed(active_video_path());
    }
  });
  connect(tabs_, &VideoTabsWidget::tab_close_requested, this, &ExtractPlayerWidget::close_tab);
  connect(tabs_, &VideoTabsWidget::close_other_tabs_requested, this, [this](int keep) {
    session_.close_other_tabs(keep);
    apply_active_tab_to_engine(true);
    refresh_ui_from_session();
    emit active_video_changed(active_video_path());
  });

  // MpvWidget events -> session + UI.
  connect(mpv_, &MpvWidget::state_updated, this, [this](const MpvSnapshot& snap) {
    auto* cur = session_.active();
    if (cur && snap.current_path == cur->path) {
      const bool dur_changed =
          (snap.duration_ms != cur->duration_ms) || (std::abs(snap.fps - cur->fps) > 1e-4);
      cur->current_ms = snap.time_pos_ms;
      if (snap.duration_ms > 0) cur->duration_ms = snap.duration_ms;
      if (snap.fps > 0.0) cur->fps = snap.fps;
      cur->speed = snap.speed;
      cur->volume = snap.volume;
      cur->muted = snap.muted;

      if (!scrub_->is_dragging()) {
        scrub_->set_duration_ms(cur->duration_ms);
        scrub_->set_position_ms(cur->current_ms);
        time_input_->set_duration_ms(cur->duration_ms);
        time_input_->set_time_ms(cur->current_ms);
      }
      duration_label_->setText(
          "/ " + QString::fromStdString(
                     format_time_ms(cur->duration_ms, session_.preferences().time_format)));

      updating_controls_ = true;
      play_btn_->setChecked(!snap.paused);
      play_btn_->setText(snap.paused ? "Play" : "Pause");
      mute_btn_->setChecked(snap.muted);
      mute_btn_->setText(snap.muted ? "Muted" : "Sound");
      volume_slider_->setValue(snap.volume);
      updating_controls_ = false;

      if (snap.file_loaded_count != subs_loaded_count_) {
        subs_loaded_count_ = snap.file_loaded_count;
        refresh_subtitle_tracks();
      }
      emit position_changed(static_cast<qint64>(cur->current_ms));
      emit playback_state_changed(snap.paused);
      if (dur_changed && cur->duration_ms > 0) {
        emit duration_changed(static_cast<qint64>(cur->duration_ms), cur->fps);
      }
    }
  });

  connect(mpv_, &MpvWidget::wheel_seek_requested, this, [this](qint64 delta_ms) {
    mpv_->seek_relative_ms(delta_ms, true);
  });
  connect(mpv_, &MpvWidget::fullscreen_toggle_requested, this,
          &ExtractPlayerWidget::toggle_fullscreen);
  connect(mpv_, &MpvWidget::context_menu_requested, this, [this](const QPoint& global_pos) {
    show_context_menu(global_pos, std::nullopt);
  });
  connect(mpv_, &MpvWidget::error_occurred, this, [this](const QString& msg) {
    status_banner_->setText(msg);
    status_banner_->setStyleSheet("color: #ff6b81; padding: 2px 4px;");
    status_banner_->show();
    emit error_message(msg);
  });

  // Scrub bar (drag-scrub without reloading file).
  connect(scrub_, &ScrubBarWidget::scrub_started, this, [this](qint64) {
    was_playing_before_scrub_ = !mpv_->engine().snapshot().paused;
    if (was_playing_before_scrub_) {
      mpv_->pause();
    }
  });
  connect(scrub_, &ScrubBarWidget::scrub_moved, this, [this](qint64 ms) {
    mpv_->seek_absolute_ms(ms, true);
    time_input_->set_time_ms(ms);
  });
  connect(scrub_, &ScrubBarWidget::scrub_committed, this, [this](qint64 ms) {
    mpv_->seek_absolute_ms(ms, true);
    time_input_->set_time_ms(ms);
    if (was_playing_before_scrub_) {
      mpv_->play();
    }
  });
  connect(scrub_, &ScrubBarWidget::hover_thumbnail_requested, this,
          &ExtractPlayerWidget::hover_thumbnail_requested);
  connect(scrub_, &ScrubBarWidget::context_menu_requested, this,
          [this](const QPoint& global_pos, qint64 at_ms) {
            show_context_menu(global_pos, static_cast<int64_t>(at_ms));
          });

  // TimeInput & format selector.
  connect(time_input_, &TimeInputWidget::time_committed, this, [this](qint64 ms) {
    seek_to_ms(ms, false);
  });
  connect(time_input_, &TimeInputWidget::invalid_time_entered, this, [this](const QString&) {
    const QString msg = "Please use MM:SS:mmm, MM:SS, or SS formats.";
    status_banner_->setText(msg);
    status_banner_->setStyleSheet("color: #feca57; padding: 2px 4px;");
    status_banner_->show();
    emit status_message(msg);
  });
  connect(time_fmt_combo_, &QComboBox::currentIndexChanged, this, [this](int idx) {
    if (updating_controls_ || idx < 0) return;
    const auto fmt = static_cast<TimeDisplayFormat>(time_fmt_combo_->itemData(idx).toInt());
    session_.preferences().time_format = fmt;
    time_input_->set_display_format(fmt);
    scrub_->set_time_format(fmt);
    refresh_ui_from_session();
  });

  // Transport controls.
  connect(play_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::toggle_play);
  connect(frame_back_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::frame_back_step);
  connect(frame_fwd_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::frame_step);
  connect(skip_back_btn_, &QPushButton::clicked, this, [this]() {
    const int64_t delta = skip_delta_ms(session_.preferences().skip_amount,
                                        session_.preferences().skip_unit);
    mpv_->seek_relative_ms(-delta, true);
  });
  connect(skip_fwd_btn_, &QPushButton::clicked, this, [this]() {
    const int64_t delta = skip_delta_ms(session_.preferences().skip_amount,
                                        session_.preferences().skip_unit);
    mpv_->seek_relative_ms(delta, true);
  });
  connect(skip_amount_spin_, &QDoubleSpinBox::valueChanged, this, [this](double v) {
    session_.preferences().skip_amount = v;
  });
  connect(skip_unit_combo_, &QComboBox::currentIndexChanged, this, [this](int idx) {
    if (idx >= 0) {
      session_.preferences().skip_unit =
          static_cast<SkipUnit>(skip_unit_combo_->itemData(idx).toInt());
    }
  });
  connect(speed_combo_, &QComboBox::currentIndexChanged, this, [this](int idx) {
    if (updating_controls_ || idx < 0) return;
    set_playback_speed(speed_combo_->itemData(idx).toDouble());
  });

  // A/B loop controls.
  connect(ab_a_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::set_ab_a_here);
  connect(ab_b_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::set_ab_b_here);
  connect(ab_toggle_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::toggle_ab_loop);
  connect(ab_clear_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::clear_ab_loop);

  // Audio & wheel & fullscreen.
  connect(mute_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::toggle_mute);
  connect(volume_slider_, &QSlider::valueChanged, this, [this](int v) {
    if (updating_controls_) return;
    set_volume(v);
  });
  connect(wheel_step_spin_, &QSpinBox::valueChanged, this, [this](int v) {
    session_.preferences().wheel_seek_ms = std::clamp<int64_t>(v, 10, 5000);
    mpv_->set_wheel_seek_ms(session_.preferences().wheel_seek_ms);
  });
  connect(fullscreen_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::toggle_fullscreen);

  // Range / Cuts / Tags.
  connect(set_start_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::set_range_start_here);
  connect(go_start_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::go_range_start);
  connect(set_end_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::set_range_end_here);
  connect(go_end_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::go_range_end);
  connect(clear_range_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::clear_range);
  connect(add_cut_btn_, &QPushButton::clicked, this, &ExtractPlayerWidget::add_cut_from_range);
  connect(add_tag_btn_, &QPushButton::clicked, this, [this]() { add_tag_here(); });
}

QString ExtractPlayerWidget::active_video_path() const {
  const auto* cur = session_.active();
  return cur ? QString::fromStdString(cur->path) : QString();
}

int64_t ExtractPlayerWidget::current_position_ms() const {
  const auto* cur = session_.active();
  return cur ? cur->current_ms : 0;
}

int64_t ExtractPlayerWidget::duration_ms() const {
  const auto* cur = session_.active();
  return cur ? cur->duration_ms : 0;
}

double ExtractPlayerWidget::fps() const {
  const auto* cur = session_.active();
  return cur ? cur->fps : 0.0;
}

QString ExtractPlayerWidget::save_session_json() const {
  return QString::fromStdString(session_.to_json());
}

bool ExtractPlayerWidget::restore_session_json(const QString& json) {
  if (!session_.from_json(json.toStdString())) {
    return false;
  }
  mpv_->set_wheel_seek_ms(session_.preferences().wheel_seek_ms);
  if (session_.active()) {
    apply_active_tab_to_engine(true);
  }
  refresh_ui_from_session();
  if (session_.active()) {
    emit active_video_changed(active_video_path());
  }
  return true;
}

void ExtractPlayerWidget::open_video(const QString& path, bool start_paused) {
  if (path.isEmpty()) return;
  status_banner_->hide();
  const std::string target = path.toStdString();
  const bool already_loaded =
      mpv_->engine().snapshot().loaded && mpv_->engine().snapshot().current_path == target;
  session_.open_or_activate(target);
  apply_active_tab_to_engine(!already_loaded);
  if (!start_paused) {
    mpv_->play();
  }
  refresh_ui_from_session();
  emit active_video_changed(active_video_path());
}

void ExtractPlayerWidget::close_tab(int index) {
  const auto res = session_.close_tab(index);
  if (!res.ok) {
    const QString msg = QString::fromStdString(res.message);
    status_banner_->setText(msg);
    status_banner_->setStyleSheet("color: #feca57; padding: 2px 4px;");
    status_banner_->show();
    emit status_message(msg);
    return;
  }
  status_banner_->hide();
  apply_active_tab_to_engine(true);
  refresh_ui_from_session();
  emit active_video_changed(active_video_path());
}

void ExtractPlayerWidget::close_video_by_path(const QString& path) {
  const std::string target = path.toStdString();
  const auto& all = session_.tabs();
  for (int i = 0; i < static_cast<int>(all.size()); ++i) {
    if (all[static_cast<size_t>(i)].path == target) {
      close_tab(i);
      return;
    }
  }
}

QString ExtractPlayerWidget::player_size_preset() const {
  return QString::fromStdString(session_.preferences().player_size);
}

bool ExtractPlayerWidget::is_vertical_player() const {
  return session_.preferences().vertical_player;
}

void ExtractPlayerWidget::set_player_size(const QString& preset, bool vertical) {
  const QString clean = preset.isEmpty() ? QString("Fit") : preset;
  session_.preferences().player_size = clean.toStdString();
  session_.preferences().vertical_player = vertical;
  if (player_size_combo_ && vertical_player_check_) {
    const bool prev = updating_controls_;
    updating_controls_ = true;
    const int idx = player_size_combo_->findData(clean);
    if (idx >= 0) player_size_combo_->setCurrentIndex(idx);
    vertical_player_check_->setChecked(vertical);
    updating_controls_ = prev;
  }
  apply_player_viewport_size();
}

void ExtractPlayerWidget::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  apply_player_viewport_size();
}

void ExtractPlayerWidget::apply_player_viewport_size() {
  if (!mpv_ || !video_host_) return;
  auto* host_layout = qobject_cast<QVBoxLayout*>(video_host_->layout());
  const std::string& preset = session_.preferences().player_size;
  const bool vertical = session_.preferences().vertical_player;

  int target_w = 0;
  int target_h = 0;
  if (preset == "720p") {
    target_w = 1280;
    target_h = 720;
  } else if (preset == "1080p") {
    target_w = 1920;
    target_h = 1080;
  } else if (preset == "1440p") {
    target_w = 2560;
    target_h = 1440;
  } else if (preset == "4K") {
    target_w = 3840;
    target_h = 2160;
  }

  if (target_w == 0 || target_h == 0) {
    mpv_->setMinimumSize(320, 200);
    mpv_->setMaximumSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX);
    if (host_layout) host_layout->setAlignment(mpv_, Qt::Alignment());
    mpv_->setToolTip("Player viewport: Fit");
    return;
  }

  if (vertical) std::swap(target_w, target_h);
  const QSize avail = video_host_->size();
  const int aw = std::max(320, avail.width());
  const int ah = std::max(200, avail.height());
  const double scale =
      std::min({1.0, static_cast<double>(aw) / target_w, static_cast<double>(ah) / target_h});
  const int fw = std::max(160, static_cast<int>(target_w * scale));
  const int fh = std::max(160, static_cast<int>(target_h * scale));
  mpv_->setFixedSize(fw, fh);
  if (host_layout) host_layout->setAlignment(mpv_, Qt::AlignCenter);
  mpv_->setToolTip(QString("Player viewport: %1 (%2×%3%4)")
                       .arg(QString::fromStdString(preset))
                       .arg(target_w)
                       .arg(target_h)
                       .arg(vertical ? " portrait" : ""));
}

void ExtractPlayerWidget::seek_to_ms(qint64 ms, bool pause_after) {
  if (pause_after) {
    mpv_->pause();
  }
  mpv_->seek_absolute_ms(static_cast<int64_t>(ms), true);
  if (auto* cur = session_.active()) {
    cur->current_ms = std::max<int64_t>(0, static_cast<int64_t>(ms));
  }
  scrub_->set_position_ms(static_cast<int64_t>(ms));
  time_input_->set_time_ms(static_cast<int64_t>(ms));
}

void ExtractPlayerWidget::toggle_play() { mpv_->toggle_pause(); }
void ExtractPlayerWidget::pause_playback() { mpv_->pause(); }
void ExtractPlayerWidget::frame_step() { mpv_->frame_step(); }
void ExtractPlayerWidget::frame_back_step() { mpv_->frame_back_step(); }

void ExtractPlayerWidget::set_playback_speed(double speed) {
  const double clamped = clamp_playback_speed(speed);
  if (auto* cur = session_.active()) {
    cur->speed = clamped;
  }
  mpv_->set_speed(clamped);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::set_volume(int volume) {
  const int clamped = std::clamp(volume, 0, 100);
  if (auto* cur = session_.active()) {
    cur->volume = clamped;
    if (clamped > 0 && cur->muted) {
      cur->muted = false;
      mpv_->set_muted(false);
    }
  }
  mpv_->set_volume(clamped);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::toggle_mute() {
  bool next_muted = true;
  if (auto* cur = session_.active()) {
    cur->muted = !cur->muted;
    next_muted = cur->muted;
    if (!next_muted && cur->volume == 0) {
      cur->volume = 50;
      mpv_->set_volume(50);
    }
  } else {
    next_muted = !mpv_->engine().snapshot().muted;
  }
  mpv_->set_muted(next_muted);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::set_seek_step_ms(qint64 ms) {
  const int64_t clamped = std::clamp<int64_t>(ms, 10, 5000);
  session_.preferences().wheel_seek_ms = clamped;
  if (wheel_step_spin_) {
    const bool prev = updating_controls_;
    updating_controls_ = true;
    wheel_step_spin_->setValue(static_cast<int>(clamped));
    updating_controls_ = prev;
  }
}

void ExtractPlayerWidget::toggle_fullscreen() {
  if (fullscreen_) {
    exit_fullscreen();
    return;
  }
  QWidget* win = window();
  if (win) {
    win->showFullScreen();
  }
  fullscreen_ = true;
  fullscreen_btn_->setText("Exit Fullscreen");
}

void ExtractPlayerWidget::exit_fullscreen() {
  if (!fullscreen_) return;
  QWidget* win = window();
  if (win && win->isFullScreen()) {
    win->showNormal();
  }
  fullscreen_ = false;
  fullscreen_btn_->setText("Fullscreen");
}

void ExtractPlayerWidget::set_hover_thumbnail(qint64 ts_ms, const QImage& image) {
  scrub_->set_hover_thumbnail(static_cast<int64_t>(ts_ms), image);
}

void ExtractPlayerWidget::set_range_start_here() {
  session_.set_start_ms(current_position_ms());
  refresh_ui_from_session();
}

void ExtractPlayerWidget::set_range_end_here() {
  session_.set_end_ms(current_position_ms());
  refresh_ui_from_session();
}

void ExtractPlayerWidget::go_range_start() {
  const auto* cur = session_.active();
  if (cur && cur->start_ms.has_value()) {
    seek_to_ms(*cur->start_ms, true);  // Parity row 33: pause after jump.
  }
}

void ExtractPlayerWidget::go_range_end() {
  const auto* cur = session_.active();
  if (cur && cur->end_ms.has_value()) {
    seek_to_ms(*cur->end_ms, true);  // Parity row 33: pause after jump.
  }
}

void ExtractPlayerWidget::clear_range() {
  session_.clear_range();
  refresh_ui_from_session();
}

void ExtractPlayerWidget::set_ab_a_here() {
  session_.set_ab_a(current_position_ms());
  apply_active_tab_to_engine(false);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::set_ab_b_here() {
  session_.set_ab_b(current_position_ms());
  apply_active_tab_to_engine(false);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::toggle_ab_loop() {
  session_.toggle_ab_loop();
  apply_active_tab_to_engine(false);
  refresh_ui_from_session();
}

void ExtractPlayerWidget::clear_ab_loop() {
  session_.clear_ab_loop();
  mpv_->clear_ab_loop();
  refresh_ui_from_session();
}

void ExtractPlayerWidget::add_cut_from_range() {
  const auto res = session_.add_cut_from_range();
  if (!res.ok) {
    const QString msg = QString::fromStdString(res.message);
    status_banner_->setText(msg);
    status_banner_->setStyleSheet("color: #feca57; padding: 2px 4px;");
    status_banner_->show();
    emit status_message(msg);
    return;
  }
  status_banner_->hide();
  refresh_ui_from_session();
  emit cuts_changed();
}

void ExtractPlayerWidget::add_tag_here(const QString& label) {
  if (!session_.active()) return;
  QString final_label = label;
  if (final_label.isEmpty()) {
    const QString def = QString("Tag %1").arg(session_.active()->tags.size() + 1);
    bool ok = false;
    final_label = QInputDialog::getText(this, "Add Tag", "Tag name:", QLineEdit::Normal, def, &ok);
    if (!ok) return;
  }
  session_.add_tag(current_position_ms(), final_label.toStdString());
  refresh_ui_from_session();
  emit tags_changed();
}

void ExtractPlayerWidget::apply_active_tab_to_engine(bool load_file) {
  const auto* cur = session_.active();
  if (!cur) return;

  if (load_file) {
    mpv_->open_file(QString::fromStdString(cur->path), true, cur->current_ms);
  }
  mpv_->set_speed(cur->speed);
  mpv_->set_volume(cur->volume);
  mpv_->set_muted(cur->muted);
  if (cur->ab_loop.is_active()) {
    mpv_->set_ab_loop(cur->ab_loop.a_ms, cur->ab_loop.b_ms);
  } else {
    mpv_->clear_ab_loop();
  }
}

void ExtractPlayerWidget::refresh_ui_from_session() {
  updating_controls_ = true;
  tabs_->sync_from_session(session_);

  const auto fmt = session_.preferences().time_format;
  time_input_->set_display_format(fmt);
  scrub_->set_time_format(fmt);

  const auto* cur = session_.active();
  if (cur) {
    scrub_->set_duration_ms(cur->duration_ms);
    scrub_->set_position_ms(cur->current_ms);
    scrub_->set_range_ms(cur->start_ms, cur->end_ms);
    scrub_->set_ab_loop(cur->ab_loop);
    scrub_->set_cuts(cur->cuts);
    scrub_->set_tags(cur->tags);

    time_input_->set_duration_ms(cur->duration_ms);
    time_input_->set_time_ms(cur->current_ms);
    duration_label_->setText("/ " + QString::fromStdString(format_time_ms(cur->duration_ms, fmt)));

    const auto stamped = [&](const char* prefix, const std::optional<int64_t>& ms) {
      const QString time = ms.has_value()
                               ? QString::fromStdString(format_time_ms(*ms, fmt))
                               : QStringLiteral("00:00");
      return QString("%1 [%2]").arg(QString::fromLatin1(prefix), time);
    };
    set_start_btn_->setText(stamped("Start", cur->start_ms));
    set_end_btn_->setText(stamped("End", cur->end_ms));
    ab_a_btn_->setText(stamped("Loop A", cur->ab_loop.a_ms));
    ab_b_btn_->setText(stamped("Loop B", cur->ab_loop.b_ms));
    go_start_btn_->setEnabled(cur->start_ms.has_value());
    go_end_btn_->setEnabled(cur->end_ms.has_value());

    const bool valid_range = session_.has_valid_range();
    const int64_t eff_ms = session_.effective_range_duration_ms();
    if (valid_range) {
      range_info_label_->setText(QString("Range: %1 (%2 cuts, %3 tags)")
                                     .arg(QString::fromStdString(format_duration_short(eff_ms)))
                                     .arg(cur->cuts.size())
                                     .arg(cur->tags.size()));
    } else {
      range_info_label_->setText(QString("No range (%1 cuts, %2 tags)")
                                     .arg(cur->cuts.size())
                                     .arg(cur->tags.size()));
    }
    emit range_changed(cur->start_ms.value_or(0), cur->end_ms.value_or(0), valid_range,
                       static_cast<qint64>(eff_ms));

    ab_toggle_btn_->setChecked(cur->ab_loop.is_active());
    ab_toggle_btn_->setEnabled(cur->ab_loop.a_ms.has_value() && cur->ab_loop.b_ms.has_value());

    // Sync speed combo.
    int best_idx = 0;
    double best_diff = 1e9;
    for (int i = 0; i < speed_combo_->count(); ++i) {
      const double diff = std::abs(speed_combo_->itemData(i).toDouble() - cur->speed);
      if (diff < best_diff) {
        best_diff = diff;
        best_idx = i;
      }
    }
    speed_combo_->setCurrentIndex(best_idx);

    mute_btn_->setChecked(cur->muted);
    mute_btn_->setText(cur->muted ? "Muted" : "Sound");
    volume_slider_->setValue(cur->volume);
  } else {
    scrub_->set_duration_ms(0);
    scrub_->set_position_ms(0);
    scrub_->set_range_ms(std::nullopt, std::nullopt);
    scrub_->set_ab_loop(AbLoopState{});
    scrub_->set_cuts({});
    scrub_->set_tags({});
    duration_label_->setText("/ 00:00:000");
    set_start_btn_->setText("Start [00:00]");
    set_end_btn_->setText("End [00:00]");
    ab_a_btn_->setText("Loop A [00:00]");
    ab_b_btn_->setText("Loop B [00:00]");
    go_start_btn_->setEnabled(false);
    go_end_btn_->setEnabled(false);
    ab_toggle_btn_->setChecked(false);
    ab_toggle_btn_->setEnabled(false);
    range_info_label_->setText("No video loaded");
  }
  updating_controls_ = false;
  if (player_size_combo_ && vertical_player_check_) {
    const bool prev = updating_controls_;
    updating_controls_ = true;
    const QString psize = QString::fromStdString(session_.preferences().player_size);
    int idx = player_size_combo_->findData(psize);
    if (idx < 0) idx = 0;  // Fit
    player_size_combo_->setCurrentIndex(idx);
    vertical_player_check_->setChecked(session_.preferences().vertical_player);
    updating_controls_ = prev;
    apply_player_viewport_size();
  }
  rebuild_chips_bar();
}

void ExtractPlayerWidget::rebuild_chips_bar() {
  if (!chips_bar_) return;
  auto* layout = qobject_cast<QHBoxLayout*>(chips_bar_->layout());
  if (!layout) return;
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  const auto* cur = session_.active();
  if (!cur || (cur->cuts.empty() && cur->tags.empty())) {
    chips_bar_->hide();
    return;
  }
  const auto fmt = session_.preferences().time_format;

  if (!cur->cuts.empty()) {
    layout->addWidget(new QLabel("Cuts:", chips_bar_));
    for (size_t i = 0; i < cur->cuts.size(); ++i) {
      const auto cut = cur->cuts[i];
      const QString txt = QString("[%1–%2]")
                              .arg(QString::fromStdString(format_time_ms(cut.start_ms, fmt)))
                              .arg(QString::fromStdString(format_time_ms(cut.end_ms, fmt)));
      auto* btn = new QPushButton(txt, chips_bar_);
      btn->setFocusPolicy(Qt::NoFocus);
      btn->setContextMenuPolicy(Qt::CustomContextMenu);
      btn->setToolTip("Click to jump to cut start; right-click to edit/delete");
      connect(btn, &QPushButton::clicked, this, [this, s = cut.start_ms]() { seek_to_ms(s, true); });
      connect(btn, &QPushButton::customContextMenuRequested, this,
              [this, btn, i, cut, fmt](const QPoint& pos) {
                QMenu menu(this);
                auto* act_js = menu.addAction("Jump to Start");
                auto* act_je = menu.addAction("Jump to End");
                auto* act_es = menu.addAction("Edit Start…");
                auto* act_ee = menu.addAction("Edit End…");
                menu.addSeparator();
                auto* act_del = menu.addAction("Delete Cut");
                QAction* chosen = menu.exec(btn->mapToGlobal(pos));
                if (chosen == act_js) {
                  seek_to_ms(cut.start_ms, true);
                } else if (chosen == act_je) {
                  seek_to_ms(cut.end_ms, true);
                } else if (chosen == act_es || chosen == act_ee) {
                  const bool editing_start = (chosen == act_es);
                  bool ok = false;
                  const QString cur_str = QString::fromStdString(
                      format_time_ms(editing_start ? cut.start_ms : cut.end_ms, fmt));
                  const QString entered = QInputDialog::getText(
                      this, editing_start ? "Edit Cut Start" : "Edit Cut End",
                      "Please use MM:SS:mmm, MM:SS, or SS formats:", QLineEdit::Normal, cur_str, &ok);
                  if (!ok) return;
                  auto parsed = parse_time_ms(entered.toStdString());
                  if (!parsed.has_value()) {
                    emit status_message("Please use MM:SS:mmm, MM:SS, or SS formats.");
                    return;
                  }
                  const auto res = session_.edit_cut(
                      i, editing_start ? *parsed : cut.start_ms,
                      editing_start ? cut.end_ms : *parsed);
                  if (!res.ok) {
                    emit status_message(QString::fromStdString(res.message));
                    return;
                  }
                  refresh_ui_from_session();
                  emit cuts_changed();
                } else if (chosen == act_del) {
                  if (session_.remove_cut(i)) {
                    refresh_ui_from_session();
                    emit cuts_changed();
                  }
                }
              });
      layout->addWidget(btn);
    }
    auto* clear_cuts_btn = new QPushButton("Clear Cuts", chips_bar_);
    clear_cuts_btn->setFocusPolicy(Qt::NoFocus);
    connect(clear_cuts_btn, &QPushButton::clicked, this, [this]() {
      session_.clear_cuts();
      refresh_ui_from_session();
      emit cuts_changed();
    });
    layout->addWidget(clear_cuts_btn);
  }

  if (!cur->tags.empty()) {
    layout->addWidget(new QLabel("Tags:", chips_bar_));
    for (size_t i = 0; i < cur->tags.size(); ++i) {
      const auto tag = cur->tags[i];
      const QString txt = QString("%1 (%2)")
                              .arg(QString::fromStdString(tag.label))
                              .arg(QString::fromStdString(format_time_ms(tag.time_ms, fmt)));
      auto* btn = new QPushButton(txt, chips_bar_);
      btn->setFocusPolicy(Qt::NoFocus);
      btn->setContextMenuPolicy(Qt::CustomContextMenu);
      btn->setToolTip("Click to jump to tag; right-click to edit/delete");
      connect(btn, &QPushButton::clicked, this, [this, t = tag.time_ms]() { seek_to_ms(t, true); });
      connect(btn, &QPushButton::customContextMenuRequested, this,
              [this, btn, i, tag, fmt](const QPoint& pos) {
                QMenu menu(this);
                auto* act_jump = menu.addAction("Jump");
                auto* act_edit = menu.addAction("Edit Tag…");
                menu.addSeparator();
                auto* act_del = menu.addAction("Delete Tag");
                QAction* chosen = menu.exec(btn->mapToGlobal(pos));
                if (chosen == act_jump) {
                  seek_to_ms(tag.time_ms, true);
                } else if (chosen == act_edit) {
                  bool ok1 = false;
                  const QString next_lbl = QInputDialog::getText(
                      this, "Edit Tag Label", "Tag label:", QLineEdit::Normal,
                      QString::fromStdString(tag.label), &ok1);
                  if (!ok1 || next_lbl.trimmed().isEmpty()) return;
                  bool ok2 = false;
                  const QString next_t = QInputDialog::getText(
                      this, "Edit Tag Time", "Please use MM:SS:mmm, MM:SS, or SS formats:",
                      QLineEdit::Normal, QString::fromStdString(format_time_ms(tag.time_ms, fmt)),
                      &ok2);
                  if (!ok2) return;
                  auto parsed = parse_time_ms(next_t.toStdString());
                  if (!parsed.has_value()) {
                    emit status_message("Please use MM:SS:mmm, MM:SS, or SS formats.");
                    return;
                  }
                  const auto res = session_.edit_tag(i, next_lbl.trimmed().toStdString(), *parsed);
                  if (!res.ok) {
                    emit status_message(QString::fromStdString(res.message));
                    return;
                  }
                  refresh_ui_from_session();
                  emit tags_changed();
                } else if (chosen == act_del) {
                  if (session_.remove_tag(i)) {
                    refresh_ui_from_session();
                    emit tags_changed();
                  }
                }
              });
      layout->addWidget(btn);
    }
    auto* clear_tags_btn = new QPushButton("Clear Tags", chips_bar_);
    clear_tags_btn->setFocusPolicy(Qt::NoFocus);
    connect(clear_tags_btn, &QPushButton::clicked, this, [this]() {
      session_.clear_tags();
      refresh_ui_from_session();
      emit tags_changed();
    });
    layout->addWidget(clear_tags_btn);
  }

  layout->addStretch(1);
  chips_bar_->show();
}

void ExtractPlayerWidget::show_context_menu(const QPoint& global_pos,
                                            std::optional<int64_t> at_ms) {
  const auto* cur = session_.active();
  if (!cur) return;
  const int64_t target_ms = at_ms.value_or(cur->current_ms);

  QMenu menu(this);
  if (!cur->tags.empty()) {
    QMenu* jump_menu = menu.addMenu("Jump to Tag");
    for (const auto& tag : cur->tags) {
      const QString lbl = QString("%1 (%2)")
                              .arg(QString::fromStdString(tag.label))
                              .arg(QString::fromStdString(format_time_ms(
                                  tag.time_ms, session_.preferences().time_format)));
      QAction* act = jump_menu->addAction(lbl);
      const int64_t t = tag.time_ms;
      connect(act, &QAction::triggered, this, [this, t]() { seek_to_ms(t, true); });
    }
    menu.addSeparator();
  }

  QAction* add_tag_act = menu.addAction("Add Tag Here");
  QAction* set_start_act = menu.addAction("Set Range Start");
  QAction* set_end_act = menu.addAction("Set Range End");
  menu.addSeparator();
  QAction* snap_act = menu.addAction("Snapshot Frame");
  QAction* extract_act = menu.addAction("Extract Video Range");
  extract_act->setEnabled(session_.has_valid_range());
  QAction* ext_player_act = menu.addAction("Open in External Player");

  QAction* chosen = menu.exec(global_pos);
  if (chosen == add_tag_act) {
    seek_to_ms(target_ms, true);
    add_tag_here();
  } else if (chosen == set_start_act) {
    session_.set_start_ms(target_ms);
    refresh_ui_from_session();
  } else if (chosen == set_end_act) {
    session_.set_end_ms(target_ms);
    refresh_ui_from_session();
  } else if (chosen == snap_act) {
    emit snapshot_requested(static_cast<qint64>(snap_to_frame_ms(target_ms, fps())));
  } else if (chosen == extract_act) {
    emit extract_range_requested();
  } else if (chosen == ext_player_act) {
    emit open_external_requested(active_video_path());
  }
}

bool ExtractPlayerWidget::is_text_input_widget(const QWidget* w) {
  if (!w) return false;
  return qobject_cast<const QLineEdit*>(w) != nullptr ||
         qobject_cast<const QAbstractSpinBox*>(w) != nullptr ||
         qobject_cast<const QTextEdit*>(w) != nullptr ||
         qobject_cast<const QPlainTextEdit*>(w) != nullptr ||
         qobject_cast<const QComboBox*>(w) != nullptr;
}

KeyCode ExtractPlayerWidget::map_qt_key(int qt_key) {
  switch (qt_key) {
    case Qt::Key_Space: return KeyCode::Space;
    case Qt::Key_Left: return KeyCode::Left;
    case Qt::Key_Right: return KeyCode::Right;
    case Qt::Key_Comma: return KeyCode::Comma;
    case Qt::Key_Period: return KeyCode::Period;
    case Qt::Key_BracketLeft: return KeyCode::BracketLeft;
    case Qt::Key_BracketRight: return KeyCode::BracketRight;
    case Qt::Key_Home: return KeyCode::Home;
    case Qt::Key_End: return KeyCode::End;
    case Qt::Key_Escape: return KeyCode::Escape;
    case Qt::Key_Return:
    case Qt::Key_Enter: return KeyCode::Return;
    case Qt::Key_Minus: return KeyCode::Minus;
    case Qt::Key_Plus: return KeyCode::Plus;
    case Qt::Key_Equal: return KeyCode::Equal;
    case Qt::Key_0: return KeyCode::Key0;
    case Qt::Key_A: return KeyCode::KeyA;
    case Qt::Key_B: return KeyCode::KeyB;
    case Qt::Key_C: return KeyCode::KeyC;
    case Qt::Key_F: return KeyCode::KeyF;
    case Qt::Key_L: return KeyCode::KeyL;
    case Qt::Key_M: return KeyCode::KeyM;
    case Qt::Key_S: return KeyCode::KeyS;
    case Qt::Key_T: return KeyCode::KeyT;
    case Qt::Key_W: return KeyCode::KeyW;
    default: return KeyCode::Unknown;
  }
}

bool ExtractPlayerWidget::dispatch_action(PlayerAction action) {
  const int64_t step_ms = session_.preferences().wheel_seek_ms;
  switch (action) {
    case PlayerAction::None:
      return false;
    case PlayerAction::TogglePlay:
      toggle_play();
      return true;
    case PlayerAction::SkipBack:
      mpv_->seek_relative_ms(-step_ms, true);
      return true;
    case PlayerAction::SkipForward:
      mpv_->seek_relative_ms(step_ms, true);
      return true;
    case PlayerAction::SkipBack10x:
      mpv_->seek_relative_ms(-step_ms * 10, true);
      return true;
    case PlayerAction::SkipForward10x:
      mpv_->seek_relative_ms(step_ms * 10, true);
      return true;
    case PlayerAction::FrameBack:
      frame_back_step();
      return true;
    case PlayerAction::FrameForward:
      frame_step();
      return true;
    case PlayerAction::SetRangeStart:
      set_range_start_here();
      return true;
    case PlayerAction::SetRangeEnd:
      set_range_end_here();
      return true;
    case PlayerAction::GoRangeStart:
      go_range_start();
      return true;
    case PlayerAction::GoRangeEnd:
      go_range_end();
      return true;
    case PlayerAction::SetAbLoopA:
      set_ab_a_here();
      return true;
    case PlayerAction::SetAbLoopB:
      set_ab_b_here();
      return true;
    case PlayerAction::ToggleAbLoop:
      toggle_ab_loop();
      return true;
    case PlayerAction::ClearAbLoop:
      clear_ab_loop();
      return true;
    case PlayerAction::Snapshot:
      emit snapshot_requested(static_cast<qint64>(snap_to_frame_ms(current_position_ms(), fps())));
      return true;
    case PlayerAction::ExtractRange:
      emit extract_range_requested();
      return true;
    case PlayerAction::ToggleMute:
      toggle_mute();
      return true;
    case PlayerAction::ToggleFullscreen:
      toggle_fullscreen();
      return true;
    case PlayerAction::ExitFullscreen:
      exit_fullscreen();
      return true;
    case PlayerAction::AddTag:
      add_tag_here();
      return true;
    case PlayerAction::AddCut:
      add_cut_from_range();
      return true;
    case PlayerAction::SpeedDown:
      set_playback_speed(step_playback_speed(
          session_.active() ? session_.active()->speed : 1.0, -1));
      return true;
    case PlayerAction::SpeedUp:
      set_playback_speed(step_playback_speed(
          session_.active() ? session_.active()->speed : 1.0, 1));
      return true;
    case PlayerAction::SpeedReset:
      set_playback_speed(1.0);
      return true;
    case PlayerAction::CloseActiveTab:
      if (session_.active_index() >= 0) {
        close_tab(session_.active_index());
      }
      return true;
  }
  return false;
}

bool ExtractPlayerWidget::eventFilter(QObject* watched, QEvent* event) {
  if (event->type() == QEvent::KeyPress && isVisible()) {
    auto* ke = static_cast<QKeyEvent*>(event);
    const QWidget* focus_w = QApplication::focusWidget();
    // Only handle keys belonging to our window.
    if (focus_w && focus_w->window() != window()) {
      return QWidget::eventFilter(watched, event);
    }

    KeyInput ki;
    ki.key = map_qt_key(ke->key());
    ki.shift = ke->modifiers().testFlag(Qt::ShiftModifier);
    ki.ctrl = ke->modifiers().testFlag(Qt::ControlModifier);
    ki.alt = ke->modifiers().testFlag(Qt::AltModifier);
    ki.meta = ke->modifiers().testFlag(Qt::MetaModifier);
    ki.in_text_input = is_text_input_widget(focus_w);
    ki.modal_open = (QApplication::activeModalWidget() != nullptr);
    ki.is_fullscreen = fullscreen_;

    const PlayerAction act = resolve_player_shortcut(ki);
    if (act != PlayerAction::None && dispatch_action(act)) {
      return true;
    }
  }
  return QWidget::eventFilter(watched, event);
}

void ExtractPlayerWidget::refresh_subtitle_tracks() {
  if (!subs_combo_) return;
  const auto tracks = mpv_->engine().subtitle_tracks();
  const qlonglong current = mpv_->engine().current_subtitle_track();
  subs_combo_->blockSignals(true);
  subs_combo_->clear();
  subs_combo_->addItem("Subs: off", QVariant::fromValue<qlonglong>(0));
  for (const auto& [id, label] : tracks) {
    subs_combo_->addItem(QString::fromStdString(label), QVariant::fromValue<qlonglong>(id));
  }
  const int sel = subs_combo_->findData(QVariant::fromValue<qlonglong>(current));
  subs_combo_->setCurrentIndex(sel >= 0 ? sel : 0);
  subs_combo_->setEnabled(!tracks.empty());
  subs_combo_->blockSignals(false);
}

}  // namespace rp::dashboard::extract
