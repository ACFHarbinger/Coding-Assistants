#include "desk/app/extract_screen.hpp"

#include <QDateTime>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLineEdit>
#include <QPushButton>
#include <QSplitter>
#include <QTabWidget>
#include <QVBoxLayout>

#include <utility>

#include "desk/core/api/api_client.hpp"

namespace rp::desk {

namespace {

std::string now_iso_minute() {
  return QDateTime::currentDateTime().toString("yyyy-MM-dd HH:mm").toStdString();
}

}  // namespace

ExtractScreen::ExtractScreen(QWidget* parent) : root_(new QWidget(parent)) {
  auto* outer = new QVBoxLayout(root_.data());
  outer->setContentsMargins(8, 8, 8, 8);
  outer->setSpacing(6);

  // Compact source bar: open local video directly in libmpv or pick an episode folder.
  auto* bar = new QHBoxLayout();
  bar->setSpacing(6);
  auto* open_video_btn = new QPushButton("Open Video...", root_.data());
  auto* open_folder_btn = new QPushButton("Open Folder...", root_.data());
  source_edit_ = new QLineEdit(root_.data());
  source_edit_->setPlaceholderText("Local video file or episode folder path...");
  auto* load_btn = new QPushButton("Load", root_.data());
  bar->addWidget(open_video_btn);
  bar->addWidget(open_folder_btn);
  bar->addWidget(source_edit_, 1);
  bar->addWidget(load_btn);
  outer->addLayout(bar);

  // Main splitter: left libmpv player (#217), right side panels (#218).
  auto* splitter = new QSplitter(Qt::Horizontal, root_.data());
  player_ = new extract::ExtractPlayerWidget(splitter);

  side_tabs_ = new QTabWidget(splitter);
  options_ = new extract::ExtractOptionsPanel(side_tabs_);
  export_ = new extract::ExtractExportPanel(side_tabs_);
  queue_ = new extract::ExtractQueuePanel(side_tabs_);
  recents_ = new extract::ExtractRecentsPanel(side_tabs_);
  gallery_ = new extract::ExtractGalleryPanel(side_tabs_);

  side_tabs_->addTab(options_, "Options");
  side_tabs_->addTab(export_, "Export");
  side_tabs_->addTab(queue_, "Queue");
  side_tabs_->addTab(recents_, "Recents");
  side_tabs_->addTab(gallery_, "Gallery");

  splitter->addWidget(player_);
  splitter->addWidget(side_tabs_);
  splitter->setStretchFactor(0, 3);
  splitter->setStretchFactor(1, 2);
  outer->addWidget(splitter, 1);

  QObject::connect(open_video_btn, &QPushButton::clicked, root_.data(), [this]() {
    const QString path = QFileDialog::getOpenFileName(
        root_.data(), "Open Video", source_edit_->text(),
        "Videos (*.mkv *.mp4 *.webm *.mov *.avi *.m4v);;All Files (*)");
    if (!path.isEmpty()) open_video(path, true);
  });
  QObject::connect(open_folder_btn, &QPushButton::clicked, root_.data(), [this]() {
    const QString dir = QFileDialog::getExistingDirectory(
        root_.data(), "Open Episode Folder", source_edit_->text());
    if (!dir.isEmpty()) open_folder(dir);
  });
  QObject::connect(load_btn, &QPushButton::clicked, root_.data(), [this]() {
    const QString p = source_edit_->text().trimmed();
    if (!p.isEmpty()) open_video(p, true);
  });
  QObject::connect(source_edit_, &QLineEdit::returnPressed, root_.data(), [this]() {
    const QString p = source_edit_->text().trimmed();
    if (!p.isEmpty()) open_video(p, true);
  });

  wire_panels();
}

ExtractScreen::~ExtractScreen() {
  delete root_.data();
}

ScreenDescriptor ExtractScreen::descriptor() const {
  return {"extract", "Extract", "Dataset & Models",
          "Native libmpv video/folder extraction, frame step, range, snapshots, and export"};
}

void ExtractScreen::attach(const ScreenContext& ctx) {
  ctx_ = ctx;
}

void ExtractScreen::on_activated(const NavigationRequest& request) {
  for (const char* key : {"video", "source", "path"}) {
    const auto it = request.params.find(key);
    if (it != request.params.end() && !it->second.empty()) {
      open_video(QString::fromStdString(it->second), true);
      break;
    }
  }
}

void ExtractScreen::on_deactivated() {
  if (player_) {
    // Pause playback on screen switch while preserving active video, tabs, range, and cuts.
    player_->pause_playback();
  }
}

void ExtractScreen::open_video(const QString& path, bool start_paused) {
  if (path.isEmpty()) return;
  source_edit_->setText(path);
  player_->open_video(path, start_paused);
  options_->set_source_path(path.toStdString(), false);
  export_->set_options(options_->options());
  if (ctx_.set_status) {
    ctx_.set_status("Opened video: " + path.toStdString());
  }
}

void ExtractScreen::open_folder(const QString& dir_path) {
  if (dir_path.isEmpty()) return;
  source_edit_->setText(dir_path);
  options_->set_source_path(dir_path.toStdString(), true);
  export_->set_options(options_->options());
  if (ctx_.set_status) {
    ctx_.set_status("Selected episode folder: " + dir_path.toStdString());
  }
}

void ExtractScreen::wire_panels() {
  // Player -> Side panels
  QObject::connect(player_, &extract::ExtractPlayerWidget::active_video_changed, root_.data(),
                   [this](const QString& path) {
                     if (!path.isEmpty()) {
                       source_edit_->setText(path);
                       options_->set_source_path(path.toStdString(), false);
                       export_->set_options(options_->options());
                       sync_range_and_cuts_to_side();
                     }
                   });
  QObject::connect(player_, &extract::ExtractPlayerWidget::position_changed, root_.data(),
                   [this](qint64 ms) { export_->set_current_time_ms(ms); });
  QObject::connect(player_, &extract::ExtractPlayerWidget::duration_changed, root_.data(),
                   [this](qint64 ms, double) { export_->set_video_duration_ms(ms); });
  QObject::connect(player_, &extract::ExtractPlayerWidget::range_changed, root_.data(),
                   [this](qint64, qint64, bool, qint64) { sync_range_and_cuts_to_side(); });
  QObject::connect(player_, &extract::ExtractPlayerWidget::cuts_changed, root_.data(),
                   [this]() { sync_range_and_cuts_to_side(); });
  QObject::connect(player_, &extract::ExtractPlayerWidget::status_message, root_.data(),
                   [this](const QString& msg) {
                     if (ctx_.set_status) ctx_.set_status(msg.toStdString());
                   });
  QObject::connect(player_, &extract::ExtractPlayerWidget::error_message, root_.data(),
                   [this](const QString& msg) {
                     if (ctx_.set_status) ctx_.set_status("Extract error: " + msg.toStdString());
                   });

  // Options -> Export / Queue / Recents / Gallery
  QObject::connect(options_, &extract::ExtractOptionsPanel::options_changed, root_.data(),
                   [this](const extract::ExtractOptionsState& opts) { export_->set_options(opts); });
  QObject::connect(options_, &extract::ExtractOptionsPanel::out_dir_changed, root_.data(),
                   [this](const QString& dir) { queue_->retarget_hold_out_dir(dir.toStdString()); });
  QObject::connect(options_, &extract::ExtractOptionsPanel::settings_applied, root_.data(),
                   [this](const extract::ExtractSettings& s) {
                     export_->set_settings(s);
                     gallery_->set_thumbnail_size(s.thumb_size);
                     recents_->apply_recents_limit(s.recents_limit);
                     if (ctx_.set_status) ctx_.set_status("Extract settings applied.");
                   });

  // Export -> Control API + Queue + Recents
  QObject::connect(export_, &extract::ExtractExportPanel::snapshot_requested, root_.data(),
                   [this](const QString& json_payload) {
                     recents_->record_run(extract::RecentRunKind::Snapshot, options_->options(),
                                          options_->settings(), now_iso_minute(),
                                          player_->current_position_ms(), player_->duration_ms());
                     post_json_raw("/extract/snapshot", json_payload, "Snapshot");
                   });
  QObject::connect(export_, &extract::ExtractExportPanel::extract_requested, root_.data(),
                   [this](const QString& json_body) {
                     recents_->record_run(extract::RecentRunKind::Extract, options_->options(),
                                          options_->settings(), now_iso_minute(), 0,
                                          player_->duration_ms());
                     post_json_raw("/jobs/pipeline", json_body, "Extract job");
                   });
  QObject::connect(export_, &extract::ExtractExportPanel::export_job_requested, root_.data(),
                   [this](const QString& format, const QString& json_payload) {
                     const auto kind = (format == "mp4") ? extract::RecentRunKind::Mp4
                                                         : extract::RecentRunKind::Gif;
                     recents_->record_run(kind, options_->options(), options_->settings(),
                                          now_iso_minute(), 0, player_->duration_ms());
                     post_json_raw("/extract/export-job", json_payload, "Export " + format);
                   });
  QObject::connect(export_, &extract::ExtractExportPanel::hold_current_requested, root_.data(),
                   [this](extract::HoldKind kind) {
                     queue_->add_hold_item(options_->options(), kind, player_->duration_ms(),
                                           now_iso_minute());
                     side_tabs_->setCurrentWidget(queue_);
                   });

  // Queue -> Control API / Options
  QObject::connect(queue_, &extract::ExtractQueuePanel::cancel_server_job_requested, root_.data(),
                   [this](const QString& job_id) {
                     post_json_raw("/jobs/pipeline/" + job_id + "/cancel", "{}", "Cancel job");
                   });
  QObject::connect(queue_, &extract::ExtractQueuePanel::load_job_config_requested, root_.data(),
                   [this](const extract::ExtractOptionsState& opts) {
                     options_->set_options(opts);
                     if (!opts.source.empty() && !opts.source_is_folder) {
                       open_video(QString::fromStdString(opts.source), true);
                     }
                   });
  QObject::connect(queue_, &extract::ExtractQueuePanel::view_job_frames_requested, root_.data(),
                   [this](const QString& job_id) {
                     if (!ctx_.api) return;
                     ctx_.api->get_json("/extract/runs/" + job_id + "/frames",
                                        [this, job_id](const ApiResponse& res) {
                                          if (!res.ok) {
                                            if (ctx_.set_status) {
                                              ctx_.set_status(res.error.toStdString());
                                            }
                                            return;
                                          }
                                          extract::JsonValue parsed;
                                          if (!extract::json_parse(res.raw_body.toStdString(),
                                                                   parsed)) {
                                            return;
                                          }
                                          const auto items =
                                              extract::parse_run_frames_response(parsed);
                                          gallery_->set_items(items, job_id.toStdString());
                                          side_tabs_->setCurrentWidget(gallery_);
                                        });
                   });

  // Recents -> Options / Queue
  QObject::connect(recents_, &extract::ExtractRecentsPanel::load_recent_config_requested,
                   root_.data(), [this](const extract::LoadedRecentConfig& cfg) {
                     options_->set_options(cfg.options);
                     if (!cfg.options.source.empty() && !cfg.options.source_is_folder) {
                       open_video(QString::fromStdString(cfg.options.source), true);
                     }
                   });
  QObject::connect(recents_, &extract::ExtractRecentsPanel::add_recent_to_queue_requested,
                   root_.data(), [this](const extract::RecentEntry& entry) {
                     queue_->add_hold_item(entry.options, extract::HoldKind::Extract,
                                           entry.video_duration_ms, now_iso_minute());
                     side_tabs_->setCurrentWidget(queue_);
                   });

  // Gallery -> Player / Control API / Stitch handoff
  QObject::connect(gallery_, &extract::ExtractGalleryPanel::jump_to_source_time_requested,
                   root_.data(), [this](int64_t t_ms) { player_->seek_to_ms(t_ms, true); });
  QObject::connect(gallery_, &extract::ExtractGalleryPanel::delete_paths_requested, root_.data(),
                   [this](const QString& json_payload) {
                     post_json_raw("/extract/delete", json_payload, "Delete",
                                   [this](const QByteArray& raw) {
                                     gallery_->apply_delete_response_json(raw.toStdString());
                                   });
                   });
  QObject::connect(gallery_, &extract::ExtractGalleryPanel::send_to_stitch_requested, root_.data(),
                   [this](const QString& inputs_param) {
                     if (ctx_.navigate) {
                       ctx_.navigate(NavigationRequest{
                           "stitch", {{"inputs", inputs_param.toStdString()}}});
                     }
                   });
  QObject::connect(gallery_, &extract::ExtractGalleryPanel::status_message, root_.data(),
                   [this](const QString& msg) {
                     if (ctx_.set_status) ctx_.set_status(msg.toStdString());
                   });
}

void ExtractScreen::sync_range_and_cuts_to_side() {
  const auto* active = player_->session().active();
  if (!active) return;

  if (active->start_ms.has_value() && active->end_ms.has_value() &&
      *active->end_ms > *active->start_ms) {
    options_->set_range(extract::TimeRangeMs{*active->start_ms, *active->end_ms});
  } else {
    options_->set_range(std::nullopt);
  }

  std::vector<extract::CutSegmentMs> cuts;
  cuts.reserve(active->cuts.size());
  for (const auto& c : active->cuts) {
    cuts.push_back(extract::CutSegmentMs{c.start_ms, c.end_ms});
  }
  options_->set_cuts(cuts);
  export_->set_options(options_->options());
}

void ExtractScreen::post_json_raw(const QString& path,
                                  const QString& raw_json,
                                  const QString& ok_prefix,
                                  std::function<void(const QByteArray&)> on_ok) {
  if (!ctx_.api) {
    export_->set_status_text(ok_prefix + ": control client not connected");
    return;
  }
  QJsonParseError err {};
  const QJsonDocument doc = QJsonDocument::fromJson(raw_json.toUtf8(), &err);
  const QJsonObject obj = doc.isObject() ? doc.object() : QJsonObject{};
  export_->set_status_text(ok_prefix + ": sending...");
  ctx_.api->post_json(path, obj, [this, ok_prefix, cb = std::move(on_ok)](const ApiResponse& res) {
    if (res.ok) {
      export_->set_status_text(ok_prefix + ": OK");
      if (ctx_.set_status) ctx_.set_status((ok_prefix + " succeeded").toStdString());
      if (cb) cb(res.raw_body);
    } else {
      const QString msg = ok_prefix + " failed: " + res.error;
      export_->set_status_text(msg);
      if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    }
  });
}

}  // namespace rp::desk
