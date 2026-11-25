#include "extract_screen.hpp"

#if RP_EXTRACT_HAS_CORE_SCREEN
#include "desk/core/settings_store.hpp"
#endif

#include <QDateTime>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QImage>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QMimeData>
#include <QPushButton>
#include <QSplitter>
#include <QTabWidget>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>

#include <ctime>

namespace rp::desk::extract {

namespace {

constexpr const char* kSettingsSessionKey = "extract.screen_session_v1";

QJsonObject parse_qjson_object(const QString& raw) {
    const auto doc = QJsonDocument::fromJson(raw.toUtf8());
    return doc.isObject() ? doc.object() : QJsonObject{};
}

}  // namespace

ExtractScreenWidget::ExtractScreenWidget(QWidget* parent) : QWidget(parent) {
    setAcceptDrops(true);
    build_ui();
    wire_signals();

    job_poll_timer_ = new QTimer(this);
    job_poll_timer_->setInterval(1500);
    connect(job_poll_timer_, &QTimer::timeout, this, &ExtractScreenWidget::poll_server_jobs);
}

ExtractScreenWidget::~ExtractScreenWidget() = default;

void ExtractScreenWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(6, 6, 6, 6);
    root->setSpacing(6);

    // Top source bar (Open Video / Open Folder / Probe / active source readout)
    auto* top_bar = new QHBoxLayout();
    auto* open_vid_btn = new QPushButton("Open Video…", this);
    auto* open_dir_btn = new QPushButton("Open Folder…", this);
    auto* probe_btn = new QPushButton("Probe", this);
    source_label_ = new QLabel("Drop a video file or folder here, or click Open Video…", this);
    source_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
    probe_label_ = new QLabel(this);
    probe_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);

    top_bar->addWidget(open_vid_btn);
    top_bar->addWidget(open_dir_btn);
    top_bar->addWidget(probe_btn);
    top_bar->addWidget(source_label_, 1);
    top_bar->addWidget(probe_label_);
    root->addLayout(top_bar);

    connect(open_vid_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_browse_video);
    connect(open_dir_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_browse_folder);
    connect(probe_btn, &QPushButton::clicked, this, &ExtractScreenWidget::on_probe_clicked);

    // Main horizontal splitter: Player (left) | Side panels (right)
    splitter_ = new QSplitter(Qt::Horizontal, this);

    player_ = new ExtractPlayerWidget(splitter_);
    splitter_->addWidget(player_);

    side_tabs_ = new QTabWidget(splitter_);
    options_panel_ = new ExtractOptionsPanel(side_tabs_);
    export_panel_ = new ExtractExportPanel(side_tabs_);
    queue_panel_ = new ExtractQueuePanel(side_tabs_);
    recents_panel_ = new ExtractRecentsPanel(side_tabs_);
    gallery_panel_ = new ExtractGalleryPanel(side_tabs_);

    side_tabs_->addTab(options_panel_, "Options");
    side_tabs_->addTab(export_panel_, "Export");
    side_tabs_->addTab(queue_panel_, "Queue");
    side_tabs_->addTab(recents_panel_, "Recents");
    side_tabs_->addTab(gallery_panel_, "Gallery");
    splitter_->addWidget(side_tabs_);

    splitter_->setStretchFactor(0, 6);
    splitter_->setStretchFactor(1, 4);
    root->addWidget(splitter_, 1);
}

void ExtractScreenWidget::wire_signals() {
    // Player -> Side panels
    connect(player_, &ExtractPlayerWidget::active_video_changed,
            this, &ExtractScreenWidget::on_player_video_changed);
    connect(player_, &ExtractPlayerWidget::position_changed,
            this, [this](qint64 ms) { export_panel_->set_current_time_ms(ms); });
    connect(player_, &ExtractPlayerWidget::duration_changed,
            this, [this](qint64 ms, double /*fps*/) { export_panel_->set_video_duration_ms(ms); });
    connect(player_, &ExtractPlayerWidget::range_changed,
            this, &ExtractScreenWidget::on_player_range_changed);
    connect(player_, &ExtractPlayerWidget::cuts_changed,
            this, &ExtractScreenWidget::on_player_cuts_changed);
    connect(player_, &ExtractPlayerWidget::snapshot_requested, this, [this](qint64 snapped_ms) {
        export_panel_->set_current_time_ms(snapped_ms);
        const auto opts = options_panel_->options();
        if (opts.source.empty()) return;
        const JsonValue payload = build_snapshot_payload(opts, snapped_ms, options_panel_->settings());
        on_snapshot_requested(QString::fromStdString(json_stringify(payload)));
    });
    connect(player_, &ExtractPlayerWidget::extract_range_requested, this, [this]() {
        const auto opts = options_panel_->options();
        if (opts.source.empty()) return;
        const JsonValue body = build_extract_job_body(opts, options_panel_->settings());
        on_extract_requested(QString::fromStdString(json_stringify(body)));
    });
    connect(player_, &ExtractPlayerWidget::hover_thumbnail_requested,
            this, &ExtractScreenWidget::on_hover_thumbnail_requested);
    connect(player_, &ExtractPlayerWidget::status_message, this, &ExtractScreenWidget::set_status);
    connect(player_, &ExtractPlayerWidget::error_message, this, &ExtractScreenWidget::set_status);

    // Options & Settings -> Export / Queue / Recents / Gallery
    connect(options_panel_, &ExtractOptionsPanel::options_changed,
            this, &ExtractScreenWidget::on_options_changed);
    connect(options_panel_, &ExtractOptionsPanel::out_dir_changed, this, [this](const QString& dir) {
        queue_panel_->retarget_hold_out_dir(dir.toStdString());
        emit session_dirty();
    });
    connect(options_panel_, &ExtractOptionsPanel::settings_applied,
            this, &ExtractScreenWidget::on_settings_applied);

    // Export -> API / Queue
    connect(export_panel_, &ExtractExportPanel::export_params_changed,
            this, [this](int gif_fps, double speed, bool keep_audio) {
                auto opts = options_panel_->options();
                opts.gif_fps = gif_fps;
                opts.export_speed = speed;
                opts.keep_audio = keep_audio;
                options_panel_->set_options(opts);
                emit session_dirty();
            });
    connect(export_panel_, &ExtractExportPanel::snapshot_requested,
            this, &ExtractScreenWidget::on_snapshot_requested);
    connect(export_panel_, &ExtractExportPanel::extract_requested,
            this, &ExtractScreenWidget::on_extract_requested);
    connect(export_panel_, &ExtractExportPanel::export_job_requested,
            this, &ExtractScreenWidget::on_export_job_requested);
    connect(export_panel_, &ExtractExportPanel::hold_current_requested,
            this, &ExtractScreenWidget::on_hold_current_requested);

    // Queue -> API / Options / Gallery
    connect(queue_panel_, &ExtractQueuePanel::start_hold_item_requested,
            this, &ExtractScreenWidget::on_start_hold_item);
    connect(queue_panel_, &ExtractQueuePanel::cancel_server_job_requested,
            this, &ExtractScreenWidget::on_cancel_server_job);
    connect(queue_panel_, &ExtractQueuePanel::load_job_config_requested,
            this, &ExtractScreenWidget::on_load_job_config);
    connect(queue_panel_, &ExtractQueuePanel::view_job_frames_requested,
            this, &ExtractScreenWidget::on_view_job_frames);
    connect(queue_panel_, &ExtractQueuePanel::queue_state_changed,
            this, &ExtractScreenWidget::session_dirty);

    // Recents -> Player / Options / Queue
    connect(recents_panel_, &ExtractRecentsPanel::load_recent_config_requested,
            this, &ExtractScreenWidget::on_load_recent_config);
    connect(recents_panel_, &ExtractRecentsPanel::add_recent_to_queue_requested,
            this, &ExtractScreenWidget::on_add_recent_to_queue);
    connect(recents_panel_, &ExtractRecentsPanel::recents_changed,
            this, &ExtractScreenWidget::session_dirty);

    // Gallery -> Player / API / Stitch
    connect(gallery_panel_, &ExtractGalleryPanel::jump_to_source_time_requested,
            this, [this](int64_t t_ms) { player_->seek_to_ms(t_ms, true); });
    connect(gallery_panel_, &ExtractGalleryPanel::reload_extraction_params_requested,
            this, [this](const QString& run_id) {
                if (auto opts = queue_panel_->model().load_config_from_job(run_id.toStdString())) {
                    on_load_job_config(*opts);
                }
            });
    connect(gallery_panel_, &ExtractGalleryPanel::delete_paths_requested,
            this, &ExtractScreenWidget::on_delete_paths_requested);
    connect(gallery_panel_, &ExtractGalleryPanel::send_to_stitch_requested,
            this, &ExtractScreenWidget::send_to_stitch_requested);
    connect(gallery_panel_, &ExtractGalleryPanel::thumbnail_size_changed, this, [this](int px) {
        auto s = options_panel_->settings();
        if (s.thumb_size != px) {
            s.thumb_size = px;
            options_panel_->set_settings(s);
            emit session_dirty();
        }
    });
    connect(gallery_panel_, &ExtractGalleryPanel::status_message, this, &ExtractScreenWidget::set_status);
}

void ExtractScreenWidget::open_video_file(const QString& path, bool start_paused) {
    const QString clean = path.trimmed();
    if (clean.isEmpty()) return;
    active_is_folder_ = false;
    active_folder_path_.clear();
    player_->open_video(clean, start_paused);
    on_player_video_changed(clean);
}

void ExtractScreenWidget::open_episode_folder(const QString& folder_path) {
    const QString clean = folder_path.trimmed();
    if (clean.isEmpty()) return;
    active_is_folder_ = true;
    active_folder_path_ = clean.toStdString();
    source_label_->setText("Folder: " + clean);
    options_panel_->set_source_path(active_folder_path_, true);
    export_panel_->set_options(options_panel_->options());
    set_status("Selected episode folder: " + clean);
    emit session_dirty();
}

void ExtractScreenWidget::open_dropped_paths(const QStringList& local_paths) {
    std::vector<std::string> raw;
    raw.reserve(static_cast<size_t>(local_paths.size()));
    for (const auto& p : local_paths) raw.push_back(p.toStdString());

    const auto classified = classify_dropped_paths(raw);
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

ExtractScreenSession ExtractScreenWidget::capture_session() const {
    ExtractScreenSession s;
    s.active_video_is_folder = active_is_folder_;
    s.active_video_path = active_is_folder_ ? active_folder_path_ : player_->active_video_path().toStdString();
    s.active_position_ms = player_->current_position_ms();
    s.active_duration_ms = player_->duration_ms();
    s.player_session_json = player_->save_session_json().toStdString();
    s.options = options_panel_->options();
    s.settings = options_panel_->settings();
    s.queue_state_json = queue_panel_->model().save_state_json();
    s.recents_json = recents_panel_->model().save_json();
    s.active_run_id = active_run_id_;
    s.right_tab_index = side_tabs_->currentIndex();
    const auto sizes = splitter_->sizes();
    if (sizes.size() == 2 && (sizes[0] + sizes[1]) > 0) {
        s.splitter_ratio = static_cast<double>(sizes[0]) / static_cast<double>(sizes[0] + sizes[1]);
    }
    s.sanitize();
    return s;
}

void ExtractScreenWidget::restore_session(const ExtractScreenSession& session) {
    ExtractScreenSession clean = session;
    clean.sanitize();

    options_panel_->set_settings(clean.settings);
    export_panel_->set_settings(clean.settings);
    gallery_panel_->set_thumbnail_size(clean.settings.thumb_size);

    options_panel_->set_options(clean.options);
    export_panel_->set_options(clean.options);

    queue_panel_->model().load_state_json(clean.queue_state_json);
    queue_panel_->refresh_ui();

    recents_panel_->model().load_json(clean.recents_json, clean.settings.recents_limit);
    recents_panel_->refresh_ui();

    active_run_id_ = clean.active_run_id;
    side_tabs_->setCurrentIndex(clean.right_tab_index);

    if (!clean.player_session_json.empty()) {
        player_->restore_session_json(QString::fromStdString(clean.player_session_json));
    }

    if (clean.active_video_is_folder && !clean.active_video_path.empty()) {
        open_episode_folder(QString::fromStdString(clean.active_video_path));
    } else if (!clean.active_video_path.empty()) {
        active_is_folder_ = false;
        active_folder_path_.clear();
        if (player_->active_video_path().toStdString() != clean.active_video_path) {
            player_->open_video(QString::fromStdString(clean.active_video_path), true);
        }
        source_label_->setText(QString::fromStdString(clean.active_video_path));
        options_panel_->set_source_path(clean.active_video_path, false);
        export_panel_->set_options(options_panel_->options());
        export_panel_->set_video_duration_ms(clean.active_duration_ms);
        export_panel_->set_current_time_ms(clean.active_position_ms);
    }
}

QString ExtractScreenWidget::active_source_path() const {
    return active_is_folder_ ? QString::fromStdString(active_folder_path_) : player_->active_video_path();
}

#if RP_EXTRACT_HAS_API_CLIENT
void ExtractScreenWidget::set_api_client(rp::desk::ApiClient* api) {
    api_ = api;
    if (api_) poll_server_jobs();
}
#endif

void ExtractScreenWidget::dragEnterEvent(QDragEnterEvent* event) {
    if (!event->mimeData()->hasUrls()) {
        event->ignore();
        return;
    }
    std::vector<std::string> paths;
    for (const auto& url : event->mimeData()->urls()) {
        if (url.isLocalFile()) paths.push_back(url.toLocalFile().toStdString());
    }
    if (classify_dropped_paths(paths).has_usable_media()) {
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
    const QString file = QFileDialog::getOpenFileName(
        this, "Open Video for Extraction", QString(),
        "Videos (*.mp4 *.mkv *.webm *.mov *.avi *.m4v *.ts *.ogv);;All Files (*)");
    if (!file.isEmpty()) open_video_file(file, true);
}

void ExtractScreenWidget::on_browse_folder() {
    const QString dir = QFileDialog::getExistingDirectory(this, "Open Episode Folder for Extraction");
    if (!dir.isEmpty()) open_episode_folder(dir);
}

void ExtractScreenWidget::on_probe_clicked() {
    const QString src = active_source_path();
    if (src.isEmpty()) return;
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) {
        set_status("Control API not connected — cannot probe.");
        return;
    }
    QJsonObject payload;
    payload["source"] = src;
    api_->post_json("/extract/probe", payload, [this](const rp::desk::ApiResponse& resp) {
        if (!resp.ok) {
            set_status("Probe failed: " + resp.error);
            return;
        }
        const auto obj = resp.json.object();
        const int w = obj.value("width").toInt();
        const int h = obj.value("height").toInt();
        const double fps = obj.value("fps").toDouble();
        const qint64 dur = static_cast<qint64>(obj.value("duration_ms").toDouble());
        if (dur > 0) export_panel_->set_video_duration_ms(dur);
        probe_label_->setText(
            QString("%1×%2 · %3 fps · %4")
                .arg(w)
                .arg(h)
                .arg(fps, 0, 'f', 2)
                .arg(QString::fromStdString(format_time_ms(dur, TimeDisplayFormat::MsMs))));
        set_status("Probe complete.");
    });
#else
    set_status("Probe requested for " + src);
#endif
}

void ExtractScreenWidget::on_player_video_changed(const QString& path) {
    if (path.isEmpty()) return;
    active_is_folder_ = false;
    active_folder_path_.clear();
    source_label_->setText(path);
    options_panel_->set_source_path(path.toStdString(), false);
    export_panel_->set_options(options_panel_->options());
    sync_cuts_from_player();
    emit session_dirty();
}

void ExtractScreenWidget::on_player_range_changed(qint64 start_ms, qint64 end_ms, bool valid, qint64 /*effective_ms*/) {
    if (valid && end_ms > start_ms) {
        options_panel_->set_range(TimeRangeMs{start_ms, end_ms});
    } else {
        options_panel_->set_range(std::nullopt);
    }
    export_panel_->set_options(options_panel_->options());
    emit session_dirty();
}

void ExtractScreenWidget::on_player_cuts_changed() {
    sync_cuts_from_player();
    emit session_dirty();
}

void ExtractScreenWidget::sync_cuts_from_player() {
    std::vector<CutSegmentMs> cuts;
    if (const auto* tab = player_->session().active()) {
        for (const auto& c : tab->cuts) {
            if (c.end_ms > c.start_ms) cuts.push_back({c.start_ms, c.end_ms});
        }
    }
    options_panel_->set_cuts(cuts);
    export_panel_->set_options(options_panel_->options());
}

void ExtractScreenWidget::on_options_changed(const ExtractOptionsState& opts) {
    export_panel_->set_options(opts);
    emit session_dirty();
}

void ExtractScreenWidget::on_settings_applied(const ExtractSettings& settings) {
    export_panel_->set_settings(settings);
    gallery_panel_->set_thumbnail_size(settings.thumb_size);
    recents_panel_->apply_recents_limit(settings.recents_limit);
    set_status("Extract settings applied.");
    emit session_dirty();
}

void ExtractScreenWidget::on_snapshot_requested(const QString& json_payload) {
    recents_panel_->record_run(RecentRunKind::Snapshot,
                               options_panel_->options(),
                               options_panel_->settings(),
                               current_iso_utc(),
                               player_->current_position_ms(),
                               player_->duration_ms());
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->post_json("/extract/snapshot", parse_qjson_object(json_payload),
                    [this](const rp::desk::ApiResponse& resp) {
                        if (!resp.ok) {
                            set_status("Snapshot failed: " + resp.error);
                            return;
                        }
                        const QString out = resp.json.object().value("output_path").toString();
                        export_panel_->set_status_text("Snapshot saved: " + out);
                        set_status("Snapshot saved: " + out);
                    });
#else
    (void)json_payload;
#endif
}

void ExtractScreenWidget::on_extract_requested(const QString& json_body) {
    recents_panel_->record_run(RecentRunKind::Extract,
                               options_panel_->options(),
                               options_panel_->settings(),
                               current_iso_utc(),
                               0,
                               player_->duration_ms());
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->post_json("/jobs/pipeline", parse_qjson_object(json_body),
                    [this](const rp::desk::ApiResponse& resp) {
                        if (!resp.ok) {
                            set_status("Extract enqueue failed: " + resp.error);
                            return;
                        }
                        const QString id = resp.json.object().value("id").toString();
                        active_run_id_ = id.toStdString();
                        export_panel_->set_status_text("Queued extract job: " + id);
                        set_status("Queued extract job " + id);
                        job_poll_timer_->start();
                        poll_server_jobs();
                    });
#else
    (void)json_body;
#endif
}

void ExtractScreenWidget::on_export_job_requested(const QString& format, const QString& json_payload) {
    const auto kind = (format == "gif") ? RecentRunKind::Gif : RecentRunKind::Mp4;
    recents_panel_->record_run(kind,
                               options_panel_->options(),
                               options_panel_->settings(),
                               current_iso_utc(),
                               0,
                               player_->duration_ms());
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->post_json("/extract/export-job", parse_qjson_object(json_payload),
                    [this, format](const rp::desk::ApiResponse& resp) {
                        if (!resp.ok) {
                            set_status("Export " + format + " failed: " + resp.error);
                            return;
                        }
                        const QString id = resp.json.object().value("id").toString();
                        export_panel_->set_status_text("Queued " + format.toUpper() + " export: " + id);
                        set_status("Queued " + format.toUpper() + " export " + id);
                        job_poll_timer_->start();
                        poll_server_jobs();
                    });
#else
    (void)json_payload;
#endif
}

void ExtractScreenWidget::on_hold_current_requested(HoldKind kind) {
    queue_panel_->add_hold_item(options_panel_->options(), kind, player_->duration_ms(), current_iso_utc());
    set_status("Added current settings to On Hold queue.");
}

void ExtractScreenWidget::on_start_hold_item(const HoldItem& item) {
    const auto settings = options_panel_->settings();
    if (item.kind == HoldKind::Extract) {
        on_extract_requested(QString::fromStdString(json_stringify(build_extract_job_body(item.options, settings))));
    } else {
        const auto fmt = (item.kind == HoldKind::ExportGif) ? ExportFormat::Gif : ExportFormat::Mp4;
        on_export_job_requested(
            QString::fromStdString(to_string(fmt)),
            QString::fromStdString(json_stringify(build_export_job_payload(item.options, fmt, item.video_duration_ms, settings))));
    }
}

void ExtractScreenWidget::on_cancel_server_job(const QString& job_id) {
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->post_json("/jobs/pipeline/" + job_id + "/cancel", QJsonObject{},
                    [this, job_id](const rp::desk::ApiResponse& resp) {
                        if (!resp.ok) set_status("Cancel failed: " + resp.error);
                        else set_status("Cancelled job " + job_id);
                        poll_server_jobs();
                    });
#else
    (void)job_id;
#endif
}

void ExtractScreenWidget::on_load_job_config(const ExtractOptionsState& opts) {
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
    active_run_id_ = job_id.toStdString();
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->get_json("/extract/runs/" + job_id + "/frames", [this, job_id](const rp::desk::ApiResponse& resp) {
        if (!resp.ok) {
            set_status("Failed to load run frames: " + resp.error);
            return;
        }
        JsonValue parsed;
        if (json_parse(resp.raw_body.toStdString(), parsed)) {
            const auto items = parse_run_frames_response(parsed);
            gallery_panel_->set_items(items, job_id.toStdString());
            side_tabs_->setCurrentWidget(gallery_panel_);
            set_status(QString("Loaded %1 frame(s) from run %2.").arg(items.size()).arg(job_id.left(8)));
        }
    });
#else
    (void)job_id;
#endif
}

void ExtractScreenWidget::on_load_recent_config(const LoadedRecentConfig& cfg) {
    on_load_job_config(cfg.options);
    if (cfg.seek_to_ms.has_value()) {
        player_->seek_to_ms(*cfg.seek_to_ms, true);
    }
}

void ExtractScreenWidget::on_add_recent_to_queue(const RecentEntry& entry) {
    HoldKind kind = HoldKind::Extract;
    if (entry.kind == RecentRunKind::Gif) kind = HoldKind::ExportGif;
    else if (entry.kind == RecentRunKind::Mp4) kind = HoldKind::ExportMp4;
    queue_panel_->add_hold_item(entry.options, kind, entry.video_duration_ms, current_iso_utc());
}

void ExtractScreenWidget::on_delete_paths_requested(const QString& json_payload) {
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->post_json("/extract/delete", parse_qjson_object(json_payload),
                    [this](const rp::desk::ApiResponse& resp) {
                        if (!resp.ok) {
                            set_status("Delete failed: " + resp.error);
                            return;
                        }
                        gallery_panel_->apply_delete_response_json(resp.raw_body.toStdString());
                    });
#else
    (void)json_payload;
#endif
}

void ExtractScreenWidget::on_hover_thumbnail_requested(qint64 ts_ms, int width) {
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_ || active_is_folder_) return;
    const QString src = player_->active_video_path();
    if (src.isEmpty()) return;
    QJsonObject payload;
    payload["source"] = src;
    payload["t_ms"] = static_cast<qint64>(ts_ms);
    payload["width"] = width;
    api_->post_json("/extract/still", payload, [this, ts_ms](const rp::desk::ApiResponse& resp) {
        if (!resp.ok) return;
        const QString img_path = resp.json.object().value("path").toString();
        if (!img_path.isEmpty()) {
            QImage img(img_path);
            if (!img.isNull()) player_->set_hover_thumbnail(ts_ms, img);
        }
    });
#else
    (void)ts_ms;
    (void)width;
#endif
}

void ExtractScreenWidget::poll_server_jobs() {
#if RP_EXTRACT_HAS_API_CLIENT
    if (!api_) return;
    api_->get_json("/jobs/pipeline", [this](const rp::desk::ApiResponse& resp) {
        if (!resp.ok) return;
        const double now_s = static_cast<double>(std::time(nullptr));
        queue_panel_->sync_server_jobs_json(resp.raw_body.toStdString(), now_s);
        if (queue_panel_->model().active_jobs().empty()) {
            job_poll_timer_->stop();
            if (!active_run_id_.empty()) {
                if (auto job = queue_panel_->model().find_job(active_run_id_);
                    job.has_value() && job->state == "succeeded") {
                    const std::string run = active_run_id_;
                    active_run_id_.clear();
                    on_view_job_frames(QString::fromStdString(run));
                }
            }
        }
    });
#endif
}

std::string ExtractScreenWidget::current_iso_utc() {
    return QDateTime::currentDateTimeUtc().toString(Qt::ISODate).toStdString();
}

void ExtractScreenWidget::set_status(const QString& msg) {
    emit status_message(msg);
}

#if RP_EXTRACT_HAS_CORE_SCREEN
ExtractScreen::ExtractScreen(QWidget* parent) : parent_(parent) {}

rp::desk::ScreenDescriptor ExtractScreen::descriptor() const {
    return {
        "extract",
        "Extract",
        "Dataset & Models",
        "Native libmpv video/folder extraction, frame step, range, snapshots, export, and gallery",
    };
}

QWidget* ExtractScreen::widget() {
    if (!widget_) {
        widget_ = new ExtractScreenWidget(parent_);
    }
    return widget_;
}

void ExtractScreen::attach(const rp::desk::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new ExtractScreenWidget(parent_);
#if RP_EXTRACT_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &ExtractScreenWidget::send_to_stitch_requested, widget_,
                     [this](const QString& inputs_param) {
                         if (ctx_.navigate) {
                             ctx_.navigate(rp::desk::NavigationRequest{
                                 "stitch",
                                 {{"inputs", inputs_param.toStdString()}},
                             });
                         }
                     });
    QObject::connect(widget_, &ExtractScreenWidget::status_message, widget_,
                     [this](const QString& msg) {
                         if (ctx_.set_status) ctx_.set_status(msg.toStdString());
                     });
    QObject::connect(widget_, &ExtractScreenWidget::session_dirty, widget_,
                     [this]() { persist_session(); });

    load_persisted_session_once();
}

void ExtractScreen::on_activated(const rp::desk::NavigationRequest& request) {
    if (!widget_) return;
    load_persisted_session_once();

    // Never wipe existing open video or tabs when switching back to Extract;
    // only open a new source when explicitly requested via deep-link params.
    auto check_param = [&](const char* key) -> std::string {
        auto it = request.params.find(key);
        return (it == request.params.end()) ? std::string() : it->second;
    };
    const std::string video = !check_param("video").empty() ? check_param("video") : check_param("source");
    if (!video.empty()) {
        widget_->open_video_file(QString::fromStdString(video), true);
    }
    const std::string folder = check_param("folder");
    if (!folder.empty()) {
        widget_->open_episode_folder(QString::fromStdString(folder));
    }
}

void ExtractScreen::on_deactivated() {
    if (!widget_) return;
    // Pause playback gently when leaving Extract, while keeping the loaded video,
    // all open tabs, position, range, cuts, options, queue, recents, and gallery intact!
    widget_->player()->pause_playback();
    persist_session();
}

bool ExtractScreen::can_close() {
    persist_session();
    return true;
}

void ExtractScreen::persist_session() {
    if (!widget_ || !ctx_.settings) return;
    ctx_.settings->set_string(kSettingsSessionKey, widget_->capture_session().serialize());
    ctx_.settings->save();
}

void ExtractScreen::load_persisted_session_once() {
    if (session_loaded_ || !widget_ || !ctx_.settings) return;
    session_loaded_ = true;
    const std::string raw = ctx_.settings->get_string(kSettingsSessionKey, "");
    if (raw.empty()) return;
    ExtractScreenSession restored;
    if (ExtractScreenSession::deserialize(raw, restored)) {
        widget_->restore_session(restored);
    }
}
#endif

}  // namespace rp::desk::extract
