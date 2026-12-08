#include "dashboard/app/extract_screen.hpp"

#include "dashboard/screens/extract/export/frame_picker_dialog.hpp"

#include <QDateTime>
#include <QDesktopServices>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QFileDialog>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QImage>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMenu>
#include <QMimeData>
#include <QPushButton>
#include <QScrollArea>
#include <QSplitter>
#include <QTabWidget>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cstdlib>
#include <ctime>
#include <filesystem>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/settings_store.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard {

namespace {

constexpr const char* kSettingsSessionKey = "extract.screen_session_v1";
constexpr const char* kSettingsLastBrowseDirKey = "extract.last_browse_dir";

QJsonObject parse_qjson_object(const QString& raw) {
  const auto doc = QJsonDocument::fromJson(raw.toUtf8());
  return doc.isObject() ? doc.object() : QJsonObject{};
}

QString extract_job_id(const QJsonObject& obj) {
  QString id = obj.value("id").toString();
  if (id.isEmpty() && obj.value("job").isObject()) {
    id = obj.value("job").toObject().value("id").toString();
  }
  return id;
}

}  // namespace

ExtractScreenWidget::ExtractScreenWidget(QWidget* parent) : QWidget(parent) {
  setAcceptDrops(true);
  build_ui();
  wire_signals();

  job_poll_timer_ = new QTimer(this);
  job_poll_timer_->setInterval(1000);
  connect(job_poll_timer_, &QTimer::timeout, this, &ExtractScreenWidget::poll_server_jobs);
}

ExtractScreenWidget::~ExtractScreenWidget() = default;

void ExtractScreenWidget::build_ui() {
  auto* outer = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  outer->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { poll_server_jobs(); });
  outer->setContentsMargins(4, 4, 4, 4);
  outer->setSpacing(4);

  mode_tabs_ = new QTabWidget(this);
  auto* video_page = new QWidget(mode_tabs_);
  auto* root = new QVBoxLayout(video_page);
  root->setContentsMargins(6, 6, 6, 6);
  root->setSpacing(6);

  // Top source bar: Open Video / Open Folder / editable path + Load / Probe + probe readout.
  auto* top_bar = new QHBoxLayout();
  top_bar->setSpacing(6);
  auto* open_vid_btn = new QPushButton("Open Video…", video_page);
  auto* open_dir_btn = new QPushButton("Open Folder…", video_page);
  source_edit_ = new QLineEdit(video_page);
  source_edit_->setPlaceholderText("Drop a video or folder here, or paste a local path…");
  auto* load_btn = new QPushButton("Load", video_page);
  auto* probe_btn = new QPushButton("Probe", video_page);
  probe_label_ = new QLabel(video_page);
  probe_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);

  top_bar->addWidget(open_vid_btn);
  top_bar->addWidget(open_dir_btn);
  top_bar->addWidget(source_edit_, 1);
  top_bar->addWidget(load_btn);
  top_bar->addWidget(probe_btn);
  top_bar->addWidget(probe_label_);
  root->addLayout(top_bar);

  connect(open_vid_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_browse_video);
  connect(open_dir_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_browse_folder);
  connect(load_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_load_path_clicked);
  connect(source_edit_, &QLineEdit::returnPressed, this,
          &ExtractScreenWidget::on_load_path_clicked);
  connect(probe_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_probe_clicked);

  // Lane 31: Vertical drag-resizable splitter holding Available Media gallery (top)
  // and the main Player | Side Panels workspace (bottom), persisted via LayoutStore & session.
  gallery_splitter_ = new QSplitter(Qt::Vertical, video_page);
  gallery_splitter_->setHandleWidth(6);
  gallery_splitter_->setChildrenCollapsible(false);

  // Available Media thumbnail grid with off-UI-thread JPEG disk cache (rows 3, 4, 5, 6, 8; Lane 31).
  folder_media_grid_ = new extract::FolderMediaGridWidget(gallery_splitter_);
  folder_media_grid_->hide();
  gallery_splitter_->addWidget(folder_media_grid_);

  connect(folder_media_grid_, &extract::FolderMediaGridWidget::open_video_requested, this,
          [this](const QString& path) { open_video_file(path, true); });
  connect(folder_media_grid_, &extract::FolderMediaGridWidget::close_video_requested, this,
          [this](const QString& path) { player_->close_video_by_path(path); });
  connect(folder_media_grid_, &extract::FolderMediaGridWidget::open_external_requested, this,
          [this](const QString& path) {
            if (!path.isEmpty()) {
              QDesktopServices::openUrl(QUrl::fromLocalFile(path));
              set_status("Opened externally: " + path);
            }
          });

  // Main horizontal splitter: Player (left, #217) | Side panels (right, #218).
  // Wrapped in a frameless QScrollArea so the vertical gallery_splitter_ can
  // drag the Available Media gallery taller without being blocked by the
  // player/side-tabs minimumSizeHint on compact windows (Lane 31).
  auto* workspace_scroll = new QScrollArea(gallery_splitter_);
  workspace_scroll->setWidgetResizable(true);
  workspace_scroll->setFrameShape(QFrame::NoFrame);
  workspace_scroll->setMinimumHeight(220);

  splitter_ = new QSplitter(Qt::Horizontal, workspace_scroll);
  splitter_->setHandleWidth(6);

  player_ = new extract::ExtractPlayerWidget(splitter_);
  splitter_->addWidget(player_);

  side_tabs_ = new QTabWidget(splitter_);
  options_panel_ = new extract::ExtractOptionsPanel(side_tabs_);
  export_panel_ = new extract::ExtractExportPanel(side_tabs_);
  queue_panel_ = new extract::ExtractQueuePanel(side_tabs_);
  recents_panel_ = new extract::ExtractRecentsPanel(side_tabs_);
  gallery_panel_ = new extract::ExtractGalleryPanel(side_tabs_);

  side_tabs_->addTab(options_panel_, "Options");
  side_tabs_->addTab(export_panel_, "Export");
  side_tabs_->addTab(queue_panel_, "Queue");
  side_tabs_->addTab(recents_panel_, "Recents");
  side_tabs_->addTab(gallery_panel_, "Gallery");
  splitter_->addWidget(side_tabs_);

  splitter_->setStretchFactor(0, 6);
  splitter_->setStretchFactor(1, 4);
  workspace_scroll->setWidget(splitter_);
  gallery_splitter_->addWidget(workspace_scroll);
  gallery_splitter_->setStretchFactor(0, 1);
  gallery_splitter_->setStretchFactor(1, 2);

  common::LayoutStore::bind_splitter("extract", "gallery", gallery_splitter_, {280, 560});
  common::LayoutStore::bind_splitter("extract", "main", splitter_, {680, 480});
  connect(gallery_splitter_, &QSplitter::splitterMoved, this, [this](int, int) {
    if (!restoring_session_) emit session_dirty();
  });
  connect(splitter_, &QSplitter::splitterMoved, this, [this](int, int) {
    if (!restoring_session_) emit session_dirty();
  });
  root->addWidget(gallery_splitter_, 1);

  image_cutter_panel_ = new extract::ImageCutterPanel(mode_tabs_);
  image_cutter_panel_->set_default_out_root(resolve_effective_extract_root());

  mode_tabs_->addTab(video_page, "Video Extract");
  mode_tabs_->addTab(image_cutter_panel_, "Image Sheet");
  outer->addWidget(mode_tabs_, 1);
}

void ExtractScreenWidget::wire_signals() {
  // Player -> Side panels
  connect(player_, &extract::ExtractPlayerWidget::active_video_changed, this,
          &ExtractScreenWidget::on_player_video_changed);
  connect(player_, &extract::ExtractPlayerWidget::position_changed, this,
          [this](qint64 ms) {
            const int64_t snapped = extract::snap_to_frame_ms(ms, player_->fps());
            export_panel_->set_current_time_ms(snapped);
          });
  connect(player_, &extract::ExtractPlayerWidget::duration_changed, this,
          [this](qint64 ms, double /*fps*/) { export_panel_->set_video_duration_ms(ms); });
  connect(player_, &extract::ExtractPlayerWidget::range_changed, this,
          &ExtractScreenWidget::on_player_range_changed);
  connect(player_, &extract::ExtractPlayerWidget::cuts_changed, this,
          &ExtractScreenWidget::on_player_cuts_changed);
  connect(player_, &extract::ExtractPlayerWidget::snapshot_requested, this,
          [this](qint64 snapped_ms) {
            export_panel_->set_current_time_ms(snapped_ms);
            const auto opts = options_panel_->options();
            if (opts.source.empty()) return;
            const auto payload =
                extract::build_snapshot_payload(opts, snapped_ms, options_panel_->settings());
            on_snapshot_requested(QString::fromStdString(json_util::json_stringify(payload)));
          });
  connect(player_, &extract::ExtractPlayerWidget::extract_range_requested, this, [this]() {
    submit_extract_now();
  });
  connect(player_, &extract::ExtractPlayerWidget::hover_thumbnail_requested, this,
          &ExtractScreenWidget::on_hover_thumbnail_requested);
  connect(player_, &extract::ExtractPlayerWidget::open_external_requested, this,
          [this](const QString& path) {
            if (!path.isEmpty()) {
              QDesktopServices::openUrl(QUrl::fromLocalFile(path));
              set_status("Opened externally: " + path);
            }
          });
  connect(player_, &extract::ExtractPlayerWidget::status_message, this,
          &ExtractScreenWidget::set_status);
  connect(player_, &extract::ExtractPlayerWidget::error_message, this, [this](const QString& msg) {
    set_status("Extract error: " + msg);
  });

  // Options & Settings -> Export / Queue / Recents / Gallery
  connect(options_panel_, &extract::ExtractOptionsPanel::options_changed, this,
          &ExtractScreenWidget::on_options_changed);
  connect(options_panel_, &extract::ExtractOptionsPanel::out_dir_changed, this,
          [this](const QString& dir) {
            queue_panel_->retarget_hold_out_dir(dir.toStdString());
            if (!dir.isEmpty()) {
              std::error_code ec;
              if (std::filesystem::is_directory(std::filesystem::path(dir.toStdString()), ec) &&
                  !ec) {
                load_output_folder_gallery(dir);
              }
            }
            if (!restoring_session_) emit session_dirty();
          });
  connect(options_panel_, &extract::ExtractOptionsPanel::open_out_dir_requested, this,
          [this](const QString& dir) {
            const QString target = dir.isEmpty()
                                       ? QString::fromStdString(resolve_effective_extract_root())
                                       : dir;
            if (!target.isEmpty()) {
              std::error_code ec;
              std::filesystem::create_directories(std::filesystem::path(target.toStdString()), ec);
              QDesktopServices::openUrl(QUrl::fromLocalFile(target));
              set_status("Opened output folder: " + target);
            }
          });
  connect(options_panel_, &extract::ExtractOptionsPanel::settings_applied, this,
          &ExtractScreenWidget::on_settings_applied);

  // Export -> API / Queue
  connect(export_panel_, &extract::ExtractExportPanel::export_params_changed, this,
          [this](int gif_fps, double speed, bool keep_audio) {
            auto opts = options_panel_->options();
            opts.gif_fps = gif_fps;
            opts.export_speed = speed;
            opts.keep_audio = keep_audio;
            options_panel_->set_options(opts);
            if (!restoring_session_) emit session_dirty();
          });
  connect(export_panel_, &extract::ExtractExportPanel::snapshot_requested, this,
          &ExtractScreenWidget::on_snapshot_requested);
  connect(export_panel_, &extract::ExtractExportPanel::snapshot_picker_requested, this,
          &ExtractScreenWidget::open_snapshot_frame_picker);
  connect(export_panel_, &extract::ExtractExportPanel::extract_requested, this,
          &ExtractScreenWidget::on_extract_requested);
  connect(export_panel_, &extract::ExtractExportPanel::export_job_requested, this,
          &ExtractScreenWidget::on_export_job_requested);
  connect(export_panel_, &extract::ExtractExportPanel::hold_current_requested, this,
          &ExtractScreenWidget::on_hold_current_requested);

  // Queue -> API / Options / Gallery
  connect(queue_panel_, &extract::ExtractQueuePanel::start_hold_item_requested, this,
          &ExtractScreenWidget::on_start_hold_item);
  connect(queue_panel_, &extract::ExtractQueuePanel::cancel_server_job_requested, this,
          &ExtractScreenWidget::on_cancel_server_job);
  connect(queue_panel_, &extract::ExtractQueuePanel::load_job_config_requested, this,
          &ExtractScreenWidget::on_load_job_config);
  connect(queue_panel_, &extract::ExtractQueuePanel::view_job_frames_requested, this,
          &ExtractScreenWidget::on_view_job_frames);
  connect(queue_panel_, &extract::ExtractQueuePanel::queue_state_changed, this, [this]() {
    if (!restoring_session_) emit session_dirty();
  });

  // Recents -> Player / Options / Queue
  connect(recents_panel_, &extract::ExtractRecentsPanel::load_recent_config_requested, this,
          &ExtractScreenWidget::on_load_recent_config);
  connect(recents_panel_, &extract::ExtractRecentsPanel::add_recent_to_queue_requested, this,
          &ExtractScreenWidget::on_add_recent_to_queue);
  connect(recents_panel_, &extract::ExtractRecentsPanel::recents_changed, this, [this]() {
    if (!restoring_session_) emit session_dirty();
  });

  // Gallery -> Player / API / Stitch
  connect(gallery_panel_, &extract::ExtractGalleryPanel::jump_to_source_time_requested, this,
          [this](int64_t t_ms) { player_->seek_to_ms(t_ms, true); });
  connect(gallery_panel_, &extract::ExtractGalleryPanel::reload_extraction_params_requested, this,
          [this](const QString& run_id) {
            if (auto opts = queue_panel_->model().load_config_from_job(run_id.toStdString())) {
              on_load_job_config(*opts);
            }
          });
  connect(gallery_panel_, &extract::ExtractGalleryPanel::delete_paths_requested, this,
          &ExtractScreenWidget::on_delete_paths_requested);
  connect(gallery_panel_, &extract::ExtractGalleryPanel::send_to_stitch_requested, this,
          &ExtractScreenWidget::send_to_stitch_requested);
  connect(gallery_panel_, &extract::ExtractGalleryPanel::compare_selected_requested, this,
          &ExtractScreenWidget::compare_in_inspect_requested);
  connect(gallery_panel_, &extract::ExtractGalleryPanel::load_output_dir_requested, this,
          [this]() {
            const auto opts = options_panel_->options();
            const std::string chosen =
                !opts.out_dir.empty()
                    ? opts.out_dir
                    : (!options_panel_->settings().default_out_dir.empty()
                           ? options_panel_->settings().default_out_dir
                           : resolve_effective_extract_root());
            load_output_folder_gallery(QString::fromStdString(chosen));
          });
  connect(gallery_panel_, &extract::ExtractGalleryPanel::open_video_requested, this,
          [this](const QString& path) {
            if (!path.isEmpty()) open_video_file(path, false);
          });
  connect(gallery_panel_, &extract::ExtractGalleryPanel::thumbnail_size_changed, this,
          [this](int px) {
            auto s = options_panel_->settings();
            if (s.thumb_size != px) {
              s.thumb_size = px;
              options_panel_->set_settings(s);
              if (!restoring_session_) emit session_dirty();
            }
          });
  connect(gallery_panel_, &extract::ExtractGalleryPanel::status_message, this,
          &ExtractScreenWidget::set_status);

  connect(side_tabs_, &QTabWidget::currentChanged, this, [this](int) {
    if (!restoring_session_) emit session_dirty();
  });
  connect(mode_tabs_, &QTabWidget::currentChanged, this, [this](int) {
    if (!restoring_session_) emit session_dirty();
  });
  connect(image_cutter_panel_, &extract::ImageCutterPanel::config_changed, this, [this]() {
    if (!restoring_session_) emit session_dirty();
  });
  connect(image_cutter_panel_, &extract::ImageCutterPanel::status_message, this,
          &ExtractScreenWidget::set_status);
  connect(image_cutter_panel_, &extract::ImageCutterPanel::cut_completed, this,
          [this](const std::vector<extract::GalleryItem>& items) {
            if (items.empty()) return;
            gallery_panel_->set_items(items, "");
            side_tabs_->setCurrentWidget(gallery_panel_);
          });
}

void ExtractScreenWidget::open_video_file(const QString& path, bool start_paused) {
  const QString clean = path.trimmed();
  if (clean.isEmpty()) return;
  const auto parent_dir = std::filesystem::path(clean.toStdString()).parent_path().string();
  if (folder_media_grid_->isVisible() && !active_folder_path_.empty() &&
      parent_dir != active_folder_path_) {
    folder_media_grid_->clear_folder();
    active_folder_path_.clear();
  }
  active_is_folder_ = false;
  source_edit_->setText(clean);
  player_->open_video(clean, start_paused);
  on_player_video_changed(clean);
}

void ExtractScreenWidget::open_episode_folder(const QString& folder_path) {
  const QString clean = folder_path.trimmed();
  if (clean.isEmpty()) return;
  active_is_folder_ = true;
  active_folder_path_ = clean.toStdString();
  last_browse_dir_ = clean;
  source_edit_->setText(clean);
  options_panel_->set_source_path(active_folder_path_, true);
  export_panel_->set_options(options_panel_->options());
  scan_folder_media(clean);
  const int n_videos = folder_media_grid_->video_count();
  probe_label_->setText(
      QString("%1 video%2 (folder)").arg(n_videos).arg(n_videos == 1 ? "" : "s"));
  if (api_ && !restoring_session_ && n_videos > 0 && n_videos <= 32) {
    on_probe_clicked();
  }
  set_status("Selected episode folder: " + clean);
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::open_dropped_paths(const QStringList& local_paths) {
  std::vector<std::string> raw;
  raw.reserve(static_cast<size_t>(local_paths.size()));
  for (const auto& p : local_paths) raw.push_back(p.toStdString());

  const auto classified = extract::classify_dropped_paths(raw);
  if (!classified.has_usable_media()) {
    set_status("Dropped files contained no supported video files or folders.");
    return;
  }
  if (!classified.video_files.empty()) {
    for (const auto& vf : classified.video_files) {
      open_video_file(QString::fromStdString(vf), true);
    }
    return;
  }
  if (!classified.folders.empty()) {
    open_episode_folder(QString::fromStdString(classified.folders.front()));
  }
}

void ExtractScreenWidget::probe_active_source() {
  on_probe_clicked();
}

extract::ExtractScreenSession ExtractScreenWidget::capture_session() const {
  extract::ExtractScreenSession s;
  s.active_video_is_folder = active_is_folder_;
  s.active_video_path =
      active_is_folder_ ? active_folder_path_ : player_->active_video_path().toStdString();
  s.active_position_ms = player_->current_position_ms();
  s.active_duration_ms = player_->duration_ms();
  s.player_session_json = player_->save_session_json().toStdString();
  s.options = options_panel_->options();
  s.settings = options_panel_->settings();
  s.queue_state_json = queue_panel_->model().save_state_json();
  s.recents_json = recents_panel_->model().save_json();
  s.image_cutter_json = image_cutter_panel_->config().to_json();
  s.active_run_id = active_run_id_;
  s.top_tab_index = mode_tabs_->currentIndex();
  s.right_tab_index = side_tabs_->currentIndex();
  const auto sizes = splitter_->sizes();
  if (sizes.size() == 2 && (sizes[0] + sizes[1]) > 0) {
    s.splitter_ratio =
        static_cast<double>(sizes[0]) / static_cast<double>(sizes[0] + sizes[1]);
  }
  if (gallery_splitter_) {
    const auto gsizes = gallery_splitter_->sizes();
    if (gsizes.size() == 2 && gsizes[0] > 0 && (gsizes[0] + gsizes[1]) > 0) {
      s.gallery_splitter_ratio =
          static_cast<double>(gsizes[0]) / static_cast<double>(gsizes[0] + gsizes[1]);
    }
  }
  s.sanitize();
  return s;
}

void ExtractScreenWidget::restore_session(const extract::ExtractScreenSession& session) {
  extract::ExtractScreenSession clean = session;
  clean.sanitize();

  restoring_session_ = true;
  options_panel_->set_settings(clean.settings);
  export_panel_->set_settings(clean.settings);
  gallery_panel_->set_thumbnail_size(clean.settings.thumb_size);
  player_->set_seek_step_ms(clean.settings.seek_step_ms);

  options_panel_->set_options(clean.options);
  export_panel_->set_options(clean.options);

  queue_panel_->model().load_state_json(clean.queue_state_json);
  queue_panel_->refresh_ui();

  recents_panel_->model().load_json(clean.recents_json, clean.settings.recents_limit);
  recents_panel_->refresh_ui();

  if (clean.image_cutter_json.is_object() && clean.image_cutter_json.find("frame_w")) {
    image_cutter_panel_->set_config(extract::ImageCutterConfig::from_json(clean.image_cutter_json));
  }

  active_run_id_ = clean.active_run_id;
  mode_tabs_->setCurrentIndex(clean.top_tab_index);
  side_tabs_->setCurrentIndex(clean.right_tab_index);
  const int total_w = std::max(1000, splitter_->width());
  const int left_w = static_cast<int>(total_w * clean.splitter_ratio);
  splitter_->setSizes({left_w, std::max(200, total_w - left_w)});

  if (!clean.player_session_json.empty()) {
    player_->restore_session_json(QString::fromStdString(clean.player_session_json));
  }

  if (clean.active_video_is_folder && !clean.active_video_path.empty()) {
    active_is_folder_ = true;
    active_folder_path_ = clean.active_video_path;
    source_edit_->setText(QString::fromStdString(clean.active_video_path));
    options_panel_->set_source_path(clean.active_video_path, true);
    export_panel_->set_options(options_panel_->options());
    scan_folder_media(QString::fromStdString(clean.active_video_path));
  } else if (!clean.active_video_path.empty()) {
    active_is_folder_ = false;
    active_folder_path_.clear();
    if (player_->active_video_path().toStdString() != clean.active_video_path) {
      player_->open_video(QString::fromStdString(clean.active_video_path), true);
    }
    source_edit_->setText(QString::fromStdString(clean.active_video_path));
    options_panel_->set_source_path(clean.active_video_path, false);
    export_panel_->set_options(options_panel_->options());
    export_panel_->set_video_duration_ms(clean.active_duration_ms);
    export_panel_->set_current_time_ms(clean.active_position_ms);
  }
  if (gallery_splitter_ && folder_media_grid_ && folder_media_grid_->isVisible()) {
    const int total_h =
        gallery_splitter_->height() > 0 ? gallery_splitter_->height() : 840;
    const int top_h = std::max(140, static_cast<int>(total_h * clean.gallery_splitter_ratio));
    gallery_splitter_->setSizes({top_h, std::max(220, total_h - top_h)});
  }
  restoring_session_ = false;
}

QString ExtractScreenWidget::active_source_path() const {
  return active_is_folder_ ? QString::fromStdString(active_folder_path_)
                           : player_->active_video_path();
}

void ExtractScreenWidget::set_api_client(ApiClient* api) {
  api_ = api;
  if (api_) poll_server_jobs();
}

void ExtractScreenWidget::set_data_root(std::string data_root) {
  data_root_ = std::move(data_root);
  if (image_cutter_panel_) {
    image_cutter_panel_->set_default_out_root(resolve_effective_extract_root());
  }
}

void ExtractScreenWidget::submit_snapshot_now() {
  const auto opts = options_panel_->options();
  if (opts.source.empty()) return;
  const int64_t snapped_ms =
      extract::snap_to_frame_ms(player_->current_position_ms(), player_->fps());
  const auto payload =
      extract::build_snapshot_payload(opts, snapped_ms, options_panel_->settings());
  on_snapshot_requested(QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractScreenWidget::open_snapshot_frame_picker() {
  const auto opts = options_panel_->options();
  if (opts.source.empty() || opts.source_is_folder) return;
  extract::FramePickerDialog dlg(QString::fromStdString(opts.source), player_->duration_ms(),
                                 player_->fps(), player_->current_position_ms(), this);
  if (dlg.exec() == QDialog::Accepted) {
    const int64_t picked_ms = dlg.selected_time_ms();
    player_->seek_to_ms(picked_ms, true);
    export_panel_->set_current_time_ms(picked_ms);
    const auto payload =
        extract::build_snapshot_payload(opts, picked_ms, options_panel_->settings());
    on_snapshot_requested(QString::fromStdString(json_util::json_stringify(payload)));
  }
}

void ExtractScreenWidget::submit_extract_now() {
  const auto opts = options_panel_->options();
  if (opts.source.empty()) return;
  const auto body = extract::build_extract_job_body(opts, options_panel_->settings());
  on_extract_requested(QString::fromStdString(json_util::json_stringify(body)));
}

void ExtractScreenWidget::submit_export_now(extract::ExportFormat format) {
  const auto opts = options_panel_->options();
  if (opts.source.empty()) return;
  const auto payload = extract::build_export_job_payload(
      opts, format, player_->duration_ms(), options_panel_->settings());
  on_export_job_requested(QString::fromStdString(extract::to_string(format)),
                          QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractScreenWidget::load_run_frames(const QString& job_id) {
  on_view_job_frames(job_id);
}

void ExtractScreenWidget::browse_video_dialog() { on_browse_video(); }

void ExtractScreenWidget::browse_folder_dialog() { on_browse_folder(); }

void ExtractScreenWidget::load_default_output_folder_gallery() {
  const auto opts = options_panel_->options();
  const std::string chosen =
      !opts.out_dir.empty()
          ? opts.out_dir
          : (!options_panel_->settings().default_out_dir.empty()
                 ? options_panel_->settings().default_out_dir
                 : resolve_effective_extract_root());
  load_output_folder_gallery(QString::fromStdString(chosen));
}

void ExtractScreenWidget::load_output_folder_gallery(const QString& dir_path) {
  const QString clean = dir_path.trimmed();
  if (clean.isEmpty()) return;
  if (!api_) {
    set_status("Control API not connected — cannot load output folder.");
    return;
  }
  const QString encoded = QString::fromUtf8(QUrl::toPercentEncoding(clean));
  QPointer<ExtractScreenWidget> self(this);
  api_->get_json("/extract/outputs?dir=" + encoded, [self, clean](const ApiResponse& resp) {
    if (!self) return;
    if (!resp.ok) {
      self->set_status("Failed to load output folder: " + resp.error);
      return;
    }
    json_util::JsonValue parsed;
    if (json_util::json_parse(resp.raw_body.toStdString(), parsed)) {
      const auto items = extract::parse_outputs_response(parsed);
      self->gallery_panel_->set_items(items, "");
      self->side_tabs_->setCurrentWidget(self->gallery_panel_);
      self->set_status(QString("Loaded %1 file(s) from %2.").arg(items.size()).arg(clean));
    }
  });
}

void ExtractScreenWidget::scan_folder_media(const QString& folder_path) {
  const auto opts = options_panel_->options();
  const std::string extract_root = resolve_effective_extract_root();
  const std::string out_root =
      !opts.out_dir.empty()
          ? opts.out_dir
          : (!options_panel_->settings().default_out_dir.empty()
                 ? options_panel_->settings().default_out_dir
                 : extract_root);
  const std::string thumb_cache = (std::filesystem::path(extract_root) / "_thumbs").string();
  folder_media_grid_->set_folder(folder_path.toStdString(), out_root, thumb_cache);
  if (folder_media_grid_->isVisible() && gallery_splitter_) {
    const bool restored =
        common::LayoutStore::restore_splitter("extract", "gallery", gallery_splitter_);
    const auto sz = gallery_splitter_->sizes();
    if (!restored || sz.size() < 2 || sz[0] < 200) {
      const int total = std::max(gallery_splitter_->height(), 840);
      const int top_h = std::max(260, static_cast<int>(total * 0.34));
      gallery_splitter_->setSizes({top_h, std::max(220, total - top_h)});
    }
  }
}

std::string ExtractScreenWidget::resolve_effective_extract_root() const {
  if (!data_root_.empty()) {
    return (std::filesystem::path(data_root_) / "extract").string();
  }
  if (const char* env_data = std::getenv("ROGUE_PLAY_DATA"); env_data && *env_data) {
    return (std::filesystem::path(env_data) / "extract").string();
  }
  if (const char* home = std::getenv("HOME"); home && *home) {
    return (std::filesystem::path(home) / "RoguePlay-Data" / "extract").string();
  }
  return "extract";
}

void ExtractScreenWidget::dragEnterEvent(QDragEnterEvent* event) {
  if (!event->mimeData()->hasUrls()) {
    event->ignore();
    return;
  }
  std::vector<std::string> paths;
  for (const auto& url : event->mimeData()->urls()) {
    if (url.isLocalFile()) paths.push_back(url.toLocalFile().toStdString());
  }
  if (extract::classify_dropped_paths(paths).has_usable_media()) {
    event->acceptProposedAction();
  } else {
    event->ignore();
  }
}

void ExtractScreenWidget::dropEvent(QDropEvent* event) {
  QStringList paths;
  for (const auto& url : event->mimeData()->urls()) {
    if (url.isLocalFile()) paths << url.toLocalFile();
  }
  if (!paths.isEmpty()) {
    open_dropped_paths(paths);
    event->acceptProposedAction();
  }
}

void ExtractScreenWidget::on_browse_video() {
  const QString start_dir =
      !last_browse_dir_.isEmpty() ? last_browse_dir_ : source_edit_->text();
  const QString file = QFileDialog::getOpenFileName(
      this, "Open Video for Extraction", start_dir,
      "Videos (*.mp4 *.mkv *.webm *.mov *.avi *.m4v *.ts *.ogv);;All Files (*)");
  if (!file.isEmpty()) {
    last_browse_dir_ = QString::fromStdString(
        std::filesystem::path(file.toStdString()).parent_path().string());
    open_video_file(file, true);
  }
}

void ExtractScreenWidget::on_browse_folder() {
  const QString start_dir =
      !last_browse_dir_.isEmpty() ? last_browse_dir_ : source_edit_->text();
  const QString dir =
      QFileDialog::getExistingDirectory(this, "Open Episode Folder", start_dir);
  if (!dir.isEmpty()) {
    last_browse_dir_ = dir;
    open_episode_folder(dir);
  }
}

void ExtractScreenWidget::on_load_path_clicked() {
  const QString raw = source_edit_->text().trimmed();
  if (raw.isEmpty()) return;
  std::error_code ec;
  if (std::filesystem::is_directory(std::filesystem::path(raw.toStdString()), ec) && !ec) {
    open_episode_folder(raw);
  } else {
    open_video_file(raw, true);
  }
}

void ExtractScreenWidget::on_probe_clicked() {
  const QString src = active_source_path();
  if (src.isEmpty()) return;
  if (!api_) {
    set_status("Control API not connected — cannot probe.");
    return;
  }
  QJsonObject payload;
  payload["source"] = src;
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/extract/probe", payload, [self](const ApiResponse& resp) {
    if (!self) return;
    if (!resp.ok) {
      self->set_status("Probe failed: " + resp.error);
      return;
    }
    const auto obj = resp.json.object();
    if (obj.contains("video_count")) {
      const int n = obj.value("video_count").toInt();
      const qint64 dur = static_cast<qint64>(obj.value("total_duration_ms").toDouble());
      self->probe_label_->setText(
          QString("%1 videos · %2")
              .arg(n)
              .arg(QString::fromStdString(
                  extract::format_time_ms(dur, extract::TimeDisplayFormat::MsMs))));
    } else {
      const int w = obj.value("width").toInt();
      const int h = obj.value("height").toInt();
      const double fps = obj.value("fps").toDouble();
      const qint64 dur = static_cast<qint64>(obj.value("duration_ms").toDouble());
      if (dur > 0) self->export_panel_->set_video_duration_ms(dur);
      self->probe_label_->setText(
          QString("%1×%2 · %3 fps · %4")
              .arg(w)
              .arg(h)
              .arg(fps, 0, 'f', 2)
              .arg(QString::fromStdString(
                  extract::format_time_ms(dur, extract::TimeDisplayFormat::MsMs))));
    }
    self->set_status("Probe complete.");
  });
}

void ExtractScreenWidget::on_player_video_changed(const QString& path) {
  if (path.isEmpty()) return;
  active_is_folder_ = false;
  source_edit_->setText(path);
  if (folder_media_grid_) {
    folder_media_grid_->set_active_video_path(path);
  }
  options_panel_->set_source_path(path.toStdString(), false);
  export_panel_->set_options(options_panel_->options());
  sync_cuts_from_player();
  if (api_ && !restoring_session_) on_probe_clicked();
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::on_player_range_changed(qint64 start_ms,
                                                  qint64 end_ms,
                                                  bool valid,
                                                  qint64 /*effective_ms*/) {
  if (valid && end_ms > start_ms) {
    options_panel_->set_range(extract::TimeRangeMs{start_ms, end_ms});
  } else {
    options_panel_->set_range(std::nullopt);
  }
  export_panel_->set_options(options_panel_->options());
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::on_player_cuts_changed() {
  sync_cuts_from_player();
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::sync_cuts_from_player() {
  std::vector<extract::CutSegmentMs> cuts;
  if (const auto* tab = player_->session().active()) {
    for (const auto& c : tab->cuts) {
      if (c.end_ms > c.start_ms) cuts.push_back({c.start_ms, c.end_ms});
    }
  }
  options_panel_->set_cuts(cuts);
  export_panel_->set_options(options_panel_->options());
}

void ExtractScreenWidget::on_options_changed(const extract::ExtractOptionsState& opts) {
  export_panel_->set_options(opts);
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::on_settings_applied(const extract::ExtractSettings& settings) {
  export_panel_->set_settings(settings);
  gallery_panel_->set_thumbnail_size(settings.thumb_size);
  recents_panel_->apply_recents_limit(settings.recents_limit);
  player_->set_seek_step_ms(settings.seek_step_ms);
  set_status("Extract settings applied.");
  if (!restoring_session_) emit session_dirty();
}

void ExtractScreenWidget::on_snapshot_requested(const QString& json_payload) {
  const int64_t snap_t_ms =
      extract::snap_to_frame_ms(player_->current_position_ms(), player_->fps());
  recents_panel_->record_run(extract::RecentRunKind::Snapshot, options_panel_->options(),
                             options_panel_->settings(), current_iso_utc(),
                             snap_t_ms, player_->duration_ms());
  if (!api_) {
    export_panel_->set_status_text("Snapshot: control API not connected");
    return;
  }
  export_panel_->set_status_text("Snapshot: capturing...");
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/extract/snapshot", parse_qjson_object(json_payload),
                  [self, snap_t_ms](const ApiResponse& resp) {
                    if (!self) return;
                    if (!resp.ok) {
                      self->export_panel_->set_status_text("Snapshot failed: " + resp.error);
                      self->set_status("Snapshot failed: " + resp.error);
                      return;
                    }
                    const QString out = resp.json.object().value("output_path").toString();
                    self->last_snapshot_path_ = out.toStdString();
                    if (!out.isEmpty()) {
                      std::filesystem::path p(self->last_snapshot_path_);
                      std::error_code ec;
                      extract::GalleryItem item;
                      item.id = p.filename().string();
                      item.name = p.filename().string();
                      item.path = self->last_snapshot_path_;
                      item.kind = "image";
                      item.mode = "snapshot";
                      item.t_ms = snap_t_ms;
                      item.mtime = static_cast<double>(std::time(nullptr));
                      if (std::filesystem::exists(p, ec) && !ec) {
                        item.size_bytes = static_cast<int64_t>(std::filesystem::file_size(p, ec));
                      }
                      self->gallery_panel_->append_item(item);
                    }
                    self->export_panel_->set_status_text("Snapshot saved: " + out);
                    self->set_status("Snapshot saved: " + out);
                  });
}

void ExtractScreenWidget::on_extract_requested(const QString& json_body) {
  recents_panel_->record_run(extract::RecentRunKind::Extract, options_panel_->options(),
                             options_panel_->settings(), current_iso_utc(), 0,
                             player_->duration_ms());
  if (!api_) {
    export_panel_->set_status_text("Extract: control API not connected");
    return;
  }
  export_panel_->set_status_text("Extract: queueing job...");
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/jobs/pipeline", parse_qjson_object(json_body),
                  [self](const ApiResponse& resp) {
                    if (!self) return;
                    if (!resp.ok) {
                      self->export_panel_->set_status_text("Extract enqueue failed: " + resp.error);
                      self->set_status("Extract enqueue failed: " + resp.error);
                      return;
                    }
                    const QString id = extract_job_id(resp.json.object());
                    self->active_run_id_ = id.toStdString();
                    self->last_extract_job_id_ = self->active_run_id_;
                    self->export_panel_->set_status_text("Queued extract job: " + id);
                    self->set_status("Queued extract job " + id);
                    self->job_poll_timer_->start();
                    self->poll_server_jobs();
                  });
}

void ExtractScreenWidget::on_export_job_requested(const QString& format,
                                                  const QString& json_payload) {
  const auto kind =
      (format == "gif") ? extract::RecentRunKind::Gif : extract::RecentRunKind::Mp4;
  recents_panel_->record_run(kind, options_panel_->options(), options_panel_->settings(),
                             current_iso_utc(), 0, player_->duration_ms());
  if (!api_) {
    export_panel_->set_status_text("Export " + format.toUpper() + ": control API not connected");
    return;
  }
  export_panel_->set_status_text("Exporting " + format.toUpper() + "...");
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/extract/export-job", parse_qjson_object(json_payload),
                  [self, format](const ApiResponse& resp) {
                    if (!self) return;
                    if (!resp.ok) {
                      self->export_panel_->set_status_text("Export " + format + " failed: " +
                                                           resp.error);
                      self->set_status("Export " + format + " failed: " + resp.error);
                      return;
                    }
                    const QString id = extract_job_id(resp.json.object());
                    self->active_export_id_ = id.toStdString();
                    self->last_export_job_id_ = self->active_export_id_;
                    self->export_panel_->set_status_text("Queued " + format.toUpper() +
                                                         " export: " + id);
                    self->set_status("Queued " + format.toUpper() + " export " + id);
                    self->job_poll_timer_->start();
                    self->poll_server_jobs();
                  });
}

void ExtractScreenWidget::on_hold_current_requested(extract::HoldKind kind) {
  queue_panel_->add_hold_item(options_panel_->options(), kind, player_->duration_ms(),
                              current_iso_utc());
  side_tabs_->setCurrentWidget(queue_panel_);
  set_status("Added current settings to On Hold queue.");
}

void ExtractScreenWidget::on_start_hold_item(const extract::HoldItem& item) {
  const auto settings = options_panel_->settings();
  if (item.kind == extract::HoldKind::Extract) {
    on_extract_requested(QString::fromStdString(
        json_util::json_stringify(extract::build_extract_job_body(item.options, settings))));
  } else {
    const auto fmt = (item.kind == extract::HoldKind::ExportGif) ? extract::ExportFormat::Gif
                                                                 : extract::ExportFormat::Mp4;
    on_export_job_requested(
        QString::fromStdString(extract::to_string(fmt)),
        QString::fromStdString(json_util::json_stringify(
            extract::build_export_job_payload(item.options, fmt, item.video_duration_ms, settings))));
  }
}

void ExtractScreenWidget::on_cancel_server_job(const QString& job_id) {
  if (!api_) return;
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/jobs/pipeline/" + job_id + "/cancel", QJsonObject{},
                  [self, job_id](const ApiResponse& resp) {
                    if (!self) return;
                    if (!resp.ok) self->set_status("Cancel failed: " + resp.error);
                    else self->set_status("Cancelled job " + job_id);
                    self->poll_server_jobs();
                  });
}

void ExtractScreenWidget::on_load_job_config(const extract::ExtractOptionsState& opts) {
  options_panel_->set_options(opts);
  export_panel_->set_options(opts);
  if (!opts.source.empty()) {
    if (opts.source_is_folder) open_episode_folder(QString::fromStdString(opts.source));
    else open_video_file(QString::fromStdString(opts.source), true);
  }
  if (opts.range.has_value() && opts.range->valid()) {
    player_->seek_to_ms(opts.range->start_ms, true);
  }
  set_status("Loaded job configuration into Extract controls.");
}

void ExtractScreenWidget::on_view_job_frames(const QString& job_id) {
  if (!api_ || job_id.isEmpty()) return;
  QPointer<ExtractScreenWidget> self(this);
  api_->get_json("/extract/runs/" + job_id + "/frames", [self, job_id](const ApiResponse& resp) {
    if (!self) return;
    if (!resp.ok) {
      self->set_status("Failed to load run frames: " + resp.error);
      return;
    }
    json_util::JsonValue parsed;
    if (json_util::json_parse(resp.raw_body.toStdString(), parsed)) {
      const auto items = extract::parse_run_frames_response(parsed);
      self->gallery_panel_->set_items(items, job_id.toStdString());
      self->side_tabs_->setCurrentWidget(self->gallery_panel_);
      self->set_status(QString("Loaded %1 frame(s) from run %2.")
                           .arg(items.size())
                           .arg(job_id.left(8)));
    }
  });
}

void ExtractScreenWidget::on_load_recent_config(const extract::LoadedRecentConfig& cfg) {
  on_load_job_config(cfg.options);
  if (cfg.seek_to_ms.has_value()) {
    player_->seek_to_ms(*cfg.seek_to_ms, true);
  }
}

void ExtractScreenWidget::on_add_recent_to_queue(const extract::RecentEntry& entry) {
  extract::HoldKind kind = extract::HoldKind::Extract;
  if (entry.kind == extract::RecentRunKind::Gif) kind = extract::HoldKind::ExportGif;
  else if (entry.kind == extract::RecentRunKind::Mp4) kind = extract::HoldKind::ExportMp4;
  queue_panel_->add_hold_item(entry.options, kind, entry.video_duration_ms, current_iso_utc());
  side_tabs_->setCurrentWidget(queue_panel_);
}

void ExtractScreenWidget::on_delete_paths_requested(const QString& json_payload) {
  if (!api_) return;
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/extract/delete", parse_qjson_object(json_payload),
                  [self](const ApiResponse& resp) {
                    if (!self) return;
                    if (!resp.ok) {
                      self->set_status("Delete failed: " + resp.error);
                      return;
                    }
                    self->gallery_panel_->apply_delete_response_json(resp.raw_body.toStdString());
                  });
}

void ExtractScreenWidget::on_hover_thumbnail_requested(qint64 ts_ms, int width) {
  if (!api_ || active_is_folder_) return;
  const QString src = player_->active_video_path();
  if (src.isEmpty()) return;
  QJsonObject payload;
  payload["source"] = src;
  payload["t_ms"] = static_cast<qint64>(ts_ms);
  payload["width"] = std::clamp(width, 16, 3840);
  QPointer<ExtractScreenWidget> self(this);
  api_->post_json("/extract/still", payload, [self, ts_ms](const ApiResponse& resp) {
    if (!self || !resp.ok) return;
    const QString img_path = resp.json.object().value("path").toString();
    if (!img_path.isEmpty()) {
      QImage img(img_path);
      if (!img.isNull()) self->player_->set_hover_thumbnail(ts_ms, img);
    }
  });
}

void ExtractScreenWidget::poll_server_jobs() {
  if (!api_) return;
  if (status_strip_ && status_strip_->state() == rp::dashboard::common::ScreenStatusStrip::State::Error)
    status_strip_->clear();
  QPointer<ExtractScreenWidget> self(this);
  api_->get_json("/jobs/pipeline", [self](const ApiResponse& resp) {
    if (!self) return;
    if (!resp.ok) {
      if (self->status_strip_ && self->status_strip_->state() !=
              rp::dashboard::common::ScreenStatusStrip::State::Error) {
        self->status_strip_->set_error(resp.error.isEmpty()
                                           ? QStringLiteral("Cannot reach the control server")
                                           : resp.error);
      }
      return;
    }
    if (self->status_strip_ && self->status_strip_->state() ==
                                   rp::dashboard::common::ScreenStatusStrip::State::Error) {
      self->status_strip_->clear();
    }
    const double now_s = static_cast<double>(std::time(nullptr));
    self->queue_panel_->sync_server_jobs_json(resp.raw_body.toStdString(), now_s);

    if (!self->active_run_id_.empty()) {
      if (auto job = self->queue_panel_->model().find_job(self->active_run_id_);
          job.has_value() && job->is_terminal()) {
        const std::string run = self->active_run_id_;
        self->active_run_id_.clear();
        if (job->state == "succeeded") {
          self->export_panel_->set_status_text(
              "Extract finished: " + QString::fromStdString(run).left(8));
          self->on_view_job_frames(QString::fromStdString(run));
        } else {
          const QString err = QString::fromStdString(job->error.empty() ? job->state : job->error);
          self->export_panel_->set_status_text("Extract " + err);
          self->set_status("Extract job ended: " + err);
        }
      }
    }

    if (!self->active_export_id_.empty()) {
      if (auto job = self->queue_panel_->model().find_job(self->active_export_id_);
          job.has_value() && job->is_terminal()) {
        const std::string eid = self->active_export_id_;
        self->active_export_id_.clear();
        if (job->state == "succeeded") {
          self->last_export_output_path_ = job->result_output_path;
          const QString out = QString::fromStdString(job->result_output_path);
          self->export_panel_->set_status_text(
              out.isEmpty() ? "Export finished." : "Export saved: " + out);
          self->set_status(out.isEmpty() ? "Export finished." : "Export saved: " + out);
        } else {
          const QString err = QString::fromStdString(job->error.empty() ? job->state : job->error);
          self->export_panel_->set_status_text("Export " + err);
          self->set_status("Export job " + QString::fromStdString(eid).left(8) + " ended: " + err);
        }
      }
    }

    if (self->queue_panel_->model().active_jobs().empty() && self->active_run_id_.empty() &&
        self->active_export_id_.empty()) {
      self->job_poll_timer_->stop();
    }
  });
}

std::string ExtractScreenWidget::current_iso_utc() {
  return QDateTime::currentDateTimeUtc().toString(Qt::ISODate).toStdString();
}

void ExtractScreenWidget::reset_layout_state() {
  if (gallery_splitter_) {
    gallery_splitter_->setSizes({280, 560});
    common::LayoutStore::save_splitter("extract", "gallery", gallery_splitter_);
  }
  if (splitter_) {
    splitter_->setSizes({680, 480});
    common::LayoutStore::save_splitter("extract", "main", splitter_);
  }
  if (folder_media_grid_) {
    folder_media_grid_->set_filter_text(QString());
    folder_media_grid_->set_extracted_only(false);
    folder_media_grid_->set_thumbnail_width(120);
  }
}

void ExtractScreenWidget::set_status(const QString& msg) {
  emit status_message(msg);
}

// ---------------------------------------------------------------------------
// ExtractScreen (rp::dashboard::Screen adapter)
// ---------------------------------------------------------------------------

ExtractScreen::ExtractScreen(QWidget* parent) : widget_(new ExtractScreenWidget(parent)) {}

ExtractScreen::~ExtractScreen() {
  delete widget_.data();
}

ScreenDescriptor ExtractScreen::descriptor() const {
  return {"extract", "Extract", "Dataset & Models",
          "Native libmpv video/folder extraction, frame step, range, snapshots, export, and gallery"};
}

void ExtractScreen::attach(const ScreenContext& ctx) {
  ctx_ = ctx;
  if (!widget_) widget_ = new ExtractScreenWidget();
  widget_->set_data_root(ctx_.data_root);
  widget_->set_api_client(ctx_.api);

  QObject::connect(widget_.data(), &ExtractScreenWidget::send_to_stitch_requested, widget_.data(),
                   [this](const QString& inputs_param) {
                     if (ctx_.navigate) {
                       ctx_.navigate(
                           NavigationRequest{"stitch", {{"inputs", inputs_param.toStdString()}}});
                     }
                   });
  QObject::connect(widget_.data(), &ExtractScreenWidget::compare_in_inspect_requested,
                   widget_.data(), [this](const QString& path_a, const QString& path_b) {
                     if (ctx_.navigate) {
                       ctx_.navigate(NavigationRequest{
                           "inspect",
                           {{"a", path_a.toStdString()}, {"b", path_b.toStdString()}}});
                     }
                   });
  QObject::connect(widget_.data(), &ExtractScreenWidget::status_message, widget_.data(),
                   [this](const QString& msg) {
                     if (ctx_.set_status) ctx_.set_status(msg.toStdString());
                   });
  QObject::connect(widget_.data(), &ExtractScreenWidget::session_dirty, widget_.data(),
                   [this]() { persist_session(); });

  load_persisted_session_once();
}

void ExtractScreen::on_activated(const NavigationRequest& request) {
  if (!widget_) return;
  load_persisted_session_once();

  // Never wipe existing open video or tabs when switching back to Extract;
  // only open a new source when explicitly requested via deep-link params.
  for (const char* key : {"video", "source", "path"}) {
    const auto it = request.params.find(key);
    if (it != request.params.end() && !it->second.empty()) {
      widget_->open_video_file(QString::fromStdString(it->second), true);
      return;
    }
  }
  const auto fit = request.params.find("folder");
  if (fit != request.params.end() && !fit->second.empty()) {
    widget_->open_episode_folder(QString::fromStdString(fit->second));
  }
}

void ExtractScreen::on_deactivated() {
  if (!widget_) return;
  // Pause playback gently while keeping the loaded video, tabs, range, cuts,
  // options, queue, recents, and gallery intact across screen switches.
  widget_->player()->pause_playback();
  persist_session();
}

bool ExtractScreen::can_close() {
  persist_session();
  return true;
}

std::vector<ScreenCommand> ExtractScreen::commands() {
  std::vector<ScreenCommand> cmds;
  if (!widget_) return cmds;
  QPointer<ExtractScreenWidget> w = widget_;
  cmds.push_back({"extract.load_output_folder", "Load Output Folder (Gallery)", "Extract", "",
                  "load folder gallery frames output directory",
                  [w]() { if (w) w->load_default_output_folder_gallery(); }});
  cmds.push_back({"extract.open_video", "Open Video File…", "Extract", "",
                  "browse open video mp4 mkv",
                  [w]() { if (w) w->browse_video_dialog(); }});
  cmds.push_back({"extract.open_folder", "Open Episode Folder…", "Extract", "",
                  "browse open folder directory episodes",
                  [w]() { if (w) w->browse_folder_dialog(); }});
  cmds.push_back({"extract.probe", "Probe Active Source", "Extract", "",
                  "ffprobe metadata fps resolution duration",
                  [w]() { if (w) w->probe_active_source(); }});
  cmds.push_back({"extract.toggle_play", "Play / Pause Video", "Extract", "Space",
                  "play pause playback toggle video",
                  [w]() { if (w && w->player()) w->player()->toggle_play(); }});
  cmds.push_back({"extract.snapshot", "Snapshot Current Frame", "Extract", "S",
                  "capture frame png still screenshot",
                  [w]() { if (w) w->submit_snapshot_now(); }});
  cmds.push_back({"extract.snapshot_picker", "Pick Snapshot Frame…", "Extract", "",
                  "frame picker still capture",
                  [w]() { if (w) w->open_snapshot_frame_picker(); }});
  cmds.push_back({"extract.clear_range", "Clear Extraction Range", "Extract", "",
                  "reset range start end in out",
                  [w]() { if (w && w->player()) w->player()->clear_range(); }});
  cmds.push_back({"extract.compare_gallery", "Compare Selected Gallery Frames", "Extract", "C",
                  "inspect compare diff two frames gallery",
                  [w]() { if (w && w->gallery_panel()) w->gallery_panel()->trigger_compare_selected(); }});
  cmds.push_back({"extract.poll_jobs", "Poll Extract Jobs", "Extract", "",
                  "refresh queue jobs status",
                  [w]() { if (w) w->poll_server_jobs(); }});
  return cmds;
}

std::vector<ShortcutHint> ExtractScreen::shortcuts() const {
  return {
      {"Space", "Play / Pause video", "Player"},
      {"← / →", "Skip backward / forward (Alt for 10×; Shift steps one frame)", "Player"},
      {", / .", "Step backward / forward one frame", "Player"},
      {"[ / ]", "Set extraction range Start / End at playhead", "Player"},
      {"Home / End", "Jump to extraction Start / End", "Player"},
      {"A / B", "Set playback-loop in / out (times show on Loop A / Loop B)", "Player"},
      {"L", "Toggle playback loop", "Player"},
      {"Shift+A or Shift+L", "Clear playback loop", "Player"},
      {"S", "Snapshot current frame", "Player"},
      {"Enter", "Start extracting current range (player focused)", "Player"},
      {"M", "Mute / unmute audio", "Player"},
      {"F", "Toggle fullscreen player (Esc exits)", "Player"},
      {"- / + / 0", "Decrease / increase / reset playback speed", "Player"},
      {"T", "Add tag at playhead", "Player"},
      {"C", "Add cut from extraction range (player) / Compare 2 gallery frames", "Player + Gallery"},
      {"Ctrl+W", "Close active video tab", "Player"},
      {"F2", "Rename selected gallery frame", "Gallery"},
      {"Ctrl+E", "Export selected gallery paths list", "Gallery"},
      {"Ctrl+Shift+C", "Copy selected gallery paths to clipboard", "Gallery"},
      {"Del", "Delete selected gallery items", "Gallery"},
      {"Enter / Space", "Open selected gallery frame in the preview window", "Gallery"},
      {"Esc", "Exit preview fullscreen, then close the preview window", "Preview"},
      {"F / F11", "Toggle preview-window fullscreen", "Preview"},
  };
}

void ExtractScreen::open_video(const QString& path, bool start_paused) {
  if (widget_) widget_->open_video_file(path, start_paused);
}

void ExtractScreen::open_folder(const QString& dir_path) {
  if (widget_) widget_->open_episode_folder(dir_path);
}

void ExtractScreen::open_dropped_paths(const QStringList& local_paths) {
  if (widget_) widget_->open_dropped_paths(local_paths);
}

void ExtractScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout_state();
}

void ExtractScreen::persist_session() {
  if (!widget_ || !ctx_.settings) return;
  ctx_.settings->set_string(kSettingsSessionKey, widget_->capture_session().serialize());
  if (!widget_->last_browse_dir().isEmpty()) {
    ctx_.settings->set_string(kSettingsLastBrowseDirKey, widget_->last_browse_dir().toStdString());
  }
  ctx_.settings->save();
}

void ExtractScreen::load_persisted_session_once() {
  if (session_loaded_ || !widget_ || !ctx_.settings) return;
  session_loaded_ = true;
  const std::string last_dir = ctx_.settings->get_string(kSettingsLastBrowseDirKey, "");
  if (!last_dir.empty()) {
    widget_->set_last_browse_dir(QString::fromStdString(last_dir));
  }
  const std::string raw = ctx_.settings->get_string(kSettingsSessionKey, "");
  if (raw.empty()) return;
  extract::ExtractScreenSession restored;
  if (extract::ExtractScreenSession::deserialize(raw, restored)) {
    widget_->restore_session(restored);
  }
}

}  // namespace rp::dashboard
