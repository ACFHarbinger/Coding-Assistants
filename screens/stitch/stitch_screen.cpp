#include "stitch_screen.hpp"

#include "workspace_model.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QClipboard>
#include <QComboBox>
#include <QFileDialog>
#include <QFileInfo>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPixmap>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QSpinBox>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <set>

namespace rp::dashboard::stitch {

StitchWidget::StitchWidget(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->addWidget(status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { refresh_recent_jobs(); });
    root->setContentsMargins(8, 8, 8, 8);
    root->setSpacing(6);

    auto* splitter = new QSplitter(Qt::Horizontal, this);

    // ======================== LEFT COLUMN: Inputs & Settings ========================
    auto* left_scroll = new QScrollArea(splitter);
    left_scroll->setWidgetResizable(true);
    left_scroll->setFrameShape(QFrame::NoFrame);
    auto* left_panel = new QWidget(left_scroll);
    auto* left_layout = new QVBoxLayout(left_panel);
    left_layout->setContentsMargins(0, 0, 6, 0);
    left_layout->setSpacing(8);

    // --- Inputs list ---
    auto* in_box = new QGroupBox("Stitch Inputs", left_panel);
    auto* in_layout = new QVBoxLayout(in_box);

    auto* add_row = new QHBoxLayout();
    path_draft_edit_ = new QLineEdit(in_box);
    path_draft_edit_->setPlaceholderText("Paste comma-separated image paths or Browse…");
    auto* add_draft_btn = new QPushButton("Add", in_box);
    auto* browse_imgs_btn = new QPushButton("Add Images…", in_box);
    add_row->addWidget(path_draft_edit_, 1);
    add_row->addWidget(add_draft_btn);
    add_row->addWidget(browse_imgs_btn);
    in_layout->addLayout(add_row);

    inputs_list_ = new QListWidget(in_box);
    inputs_list_->setMinimumHeight(130);
    inputs_list_->setTextElideMode(Qt::ElideMiddle);
    inputs_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    in_layout->addWidget(inputs_list_, 1);

    auto* order_row = new QHBoxLayout();
    auto* up_btn = new QPushButton("Up", in_box);
    auto* down_btn = new QPushButton("Down", in_box);
    auto* rev_btn = new QPushButton("Reverse", in_box);
    auto* rm_btn = new QPushButton("Remove", in_box);
    auto* clr_btn = new QPushButton("Clear", in_box);
    for (auto* b : {up_btn, down_btn, rev_btn, rm_btn, clr_btn}) order_row->addWidget(b);
    in_layout->addLayout(order_row);
    left_layout->addWidget(in_box, 1);

    // --- Parameters ---
    auto* form_box = new QGroupBox("Stitch Settings", left_panel);
    auto* form = new QFormLayout(form_box);
    form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);

    mode_combo_ = new QComboBox(form_box);
    mode_combo_->addItem("Canvas", QStringLiteral("canvas"));
    mode_combo_->addItem("Horizontal", QStringLiteral("horizontal"));
    mode_combo_->addItem("Vertical", QStringLiteral("vertical"));
    mode_combo_->addItem("Grid", QStringLiteral("grid"));
    mode_combo_->addItem("Panorama", QStringLiteral("panorama"));
    mode_combo_->addItem("Sequential", QStringLiteral("sequential"));
    mode_combo_->addItem("GIF", QStringLiteral("gif"));
    mode_combo_->setCurrentIndex(1);
    form->addRow("Mode", mode_combo_);

    spacing_spin_ = new QSpinBox(form_box);
    spacing_spin_->setRange(0, 4096);
    spacing_spin_->setSuffix(" px");
    form->addRow("Spacing", spacing_spin_);

    align_combo_ = new QComboBox(form_box);
    align_combo_->addItem("Default (Top/Center)", QStringLiteral("default"));
    align_combo_->addItem("Align Top/Left", QStringLiteral("top_left"));
    align_combo_->addItem("Align Bottom/Right", QStringLiteral("bottom_right"));
    align_combo_->addItem("Center", QStringLiteral("center"));
    align_combo_->addItem("Scaled (Grow Smallest)", QStringLiteral("scaled_grow"));
    align_combo_->addItem("Squish (Shrink Largest)", QStringLiteral("squish_shrink"));
    form->addRow("Alignment", align_combo_);

    gif_ms_spin_ = new QSpinBox(form_box);
    gif_ms_spin_->setRange(10, 10000);
    gif_ms_spin_->setValue(100);
    gif_ms_spin_->setSuffix(" ms");
    form->addRow("GIF frame delay", gif_ms_spin_);

    auto* grid_row = new QHBoxLayout();
    grid_rows_spin_ = new QSpinBox(form_box);
    grid_rows_spin_->setRange(0, 100);
    grid_rows_spin_->setSpecialValueText("Auto");
    grid_cols_spin_ = new QSpinBox(form_box);
    grid_cols_spin_->setRange(0, 100);
    grid_cols_spin_->setSpecialValueText("Auto");
    grid_row->addWidget(new QLabel("Rows:", form_box));
    grid_row->addWidget(grid_rows_spin_);
    grid_row->addWidget(new QLabel("Cols:", form_box));
    grid_row->addWidget(grid_cols_spin_);
    form->addRow("Grid layout", grid_row);

    pan_engine_combo_ = new QComboBox(form_box);
    pan_engine_combo_->addItem("ASP (default)", QStringLiteral("asp"));
    pan_engine_combo_->addItem("OpenCV Stitcher", QStringLiteral("opencv"));
    form->addRow("Panorama engine", pan_engine_combo_);

    pan_mode_combo_ = new QComboBox(form_box);
    pan_mode_combo_->addItem("Skip (non-adjacent overlap)", QStringLiteral("skip"));
    pan_mode_combo_->addItem("Adjacent (consecutive pairs)", QStringLiteral("adjacent"));
    form->addRow("Panorama matching", pan_mode_combo_);

    auto* out_row = new QHBoxLayout();
    out_dir_edit_ = new QLineEdit(form_box);
    out_dir_edit_->setPlaceholderText("Default: $ROGUE_PLAY_DATA/stitch");
    auto* browse_out_btn = new QPushButton("Browse…", form_box);
    out_row->addWidget(out_dir_edit_, 1);
    out_row->addWidget(browse_out_btn);
    form->addRow("Output folder", out_row);

    stem_edit_ = new QLineEdit(form_box);
    stem_edit_->setText("stitch");
    form->addRow("Output stem", stem_edit_);

    tier_combo_ = new QComboBox(form_box);
    tier_combo_->addItem("T0", QStringLiteral("T0"));
    tier_combo_->addItem("T1", QStringLiteral("T1"));
    tier_combo_->addItem("T2", QStringLiteral("T2"));
    form->addRow("Content tier", tier_combo_);

    catalog_check_ = new QCheckBox("Ingest into catalog", form_box);
    catalog_check_->setChecked(true);
    form->addRow("", catalog_check_);

    planned_label_ = new QLabel(form_box);
    form->addRow("Planned output", planned_label_);

    error_label_ = new QLabel(form_box);
    error_label_->setStyleSheet("color: #f87171;");
    error_label_->setWordWrap(true);
    error_label_->hide();
    form->addRow("", error_label_);

    left_layout->addWidget(form_box);

    // --- Actions ---
    auto* act_row = new QHBoxLayout();
    submit_btn_ = new QPushButton("Start Stitch", left_panel);
    cancel_btn_ = new QPushButton("Cancel", left_panel);
    cancel_btn_->setEnabled(false);
    workspace_btn_ = new QPushButton("Open in Stitch Workspace", left_panel);
    workspace_btn_->setEnabled(false);
    act_row->addWidget(submit_btn_);
    act_row->addWidget(cancel_btn_);
    act_row->addWidget(workspace_btn_);
    left_layout->addLayout(act_row);

    auto* act_row2 = new QHBoxLayout();
    inspect_btn_ = new QPushButton("Compare in Inspect", left_panel);
    inspect_btn_->setEnabled(false);
    copy_out_btn_ = new QPushButton("Copy Output Path", left_panel);
    copy_out_btn_->setEnabled(false);
    auto* refresh_recent_btn = new QPushButton("Refresh Recent", left_panel);
    act_row2->addWidget(inspect_btn_);
    act_row2->addWidget(copy_out_btn_);
    act_row2->addWidget(refresh_recent_btn);
    left_layout->addLayout(act_row2);

    left_scroll->setWidget(left_panel);
    splitter->addWidget(left_scroll);

    // ======================== RIGHT COLUMN: Output Preview & Recent Jobs ========================
    auto* right_panel = new QWidget(splitter);
    auto* right_layout = new QVBoxLayout(right_panel);
    right_layout->setContentsMargins(6, 0, 0, 0);
    right_layout->setSpacing(8);

    auto* prev_box = new QGroupBox("Stitched Output Preview", right_panel);
    auto* prev_layout = new QVBoxLayout(prev_box);
    result_label_ = new QLabel("Add 2+ frames and click Start Stitch.", prev_box);
    result_label_->setWordWrap(true);
    prev_layout->addWidget(result_label_);

    preview_label_ = new QLabel("No stitch preview yet", prev_box);
    preview_label_->setAlignment(Qt::AlignCenter);
    preview_label_->setMinimumSize(360, 260);
    preview_label_->setStyleSheet("border: 1px solid rgba(255,255,255,0.12); background: rgba(0,0,0,0.25);");
    prev_layout->addWidget(preview_label_, 1);

    sidecar_label_ = new QLabel(prev_box);
    sidecar_label_->setWordWrap(true);
    sidecar_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
    prev_layout->addWidget(sidecar_label_);
    right_layout->addWidget(prev_box, 3);

    auto* rec_box = new QGroupBox("Recent Stitch Jobs", right_panel);
    auto* rec_layout = new QVBoxLayout(rec_box);
    recent_list_ = new QListWidget(rec_box);
    recent_list_->setTextElideMode(Qt::ElideRight);
    recent_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    recent_list_->setMinimumHeight(140);
    rec_layout->addWidget(recent_list_, 1);
    right_layout->addWidget(rec_box, 2);

    splitter->addWidget(right_panel);
    splitter->setStretchFactor(0, 5);
    splitter->setStretchFactor(1, 5);
    splitter->setSizes({520, 520});
    root->addWidget(splitter, 1);

    poll_timer_.setInterval(450);
    connect(&poll_timer_, &QTimer::timeout, this, &StitchWidget::on_poll_active_job);

    connect(browse_imgs_btn, &QPushButton::clicked, this, &StitchWidget::on_add_images);
    connect(add_draft_btn, &QPushButton::clicked, this, &StitchWidget::on_add_draft);
    connect(up_btn, &QPushButton::clicked, this, &StitchWidget::on_move_up);
    connect(down_btn, &QPushButton::clicked, this, &StitchWidget::on_move_down);
    connect(rev_btn, &QPushButton::clicked, this, &StitchWidget::on_reverse_inputs);
    connect(rm_btn, &QPushButton::clicked, this, &StitchWidget::on_remove_input);
    connect(clr_btn, &QPushButton::clicked, this, &StitchWidget::on_clear_inputs);
    connect(browse_out_btn, &QPushButton::clicked, this, &StitchWidget::on_browse_out_dir);

    connect(mode_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &StitchWidget::on_control_changed);
    connect(spacing_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &StitchWidget::on_control_changed);
    connect(align_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &StitchWidget::on_control_changed);
    connect(gif_ms_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &StitchWidget::on_control_changed);
    connect(grid_rows_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &StitchWidget::on_control_changed);
    connect(grid_cols_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &StitchWidget::on_control_changed);
    connect(pan_engine_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &StitchWidget::on_control_changed);
    connect(pan_mode_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &StitchWidget::on_control_changed);
    connect(out_dir_edit_, &QLineEdit::textChanged, this, &StitchWidget::on_control_changed);
    connect(stem_edit_, &QLineEdit::textEdited, this, [this]() {
        state_.stem_touched = true;
        on_control_changed();
    });
    connect(tier_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &StitchWidget::on_control_changed);
    connect(catalog_check_, &QCheckBox::toggled, this, &StitchWidget::on_control_changed);

    connect(submit_btn_, &QPushButton::clicked, this, &StitchWidget::on_submit);
    connect(cancel_btn_, &QPushButton::clicked, this, &StitchWidget::on_cancel);
    connect(workspace_btn_, &QPushButton::clicked, this, &StitchWidget::on_open_workspace);
    connect(inspect_btn_, &QPushButton::clicked, this, &StitchWidget::on_open_inspect);
    connect(copy_out_btn_, &QPushButton::clicked, this, &StitchWidget::on_copy_output_path);
    connect(refresh_recent_btn, &QPushButton::clicked, this, &StitchWidget::refresh_recent_jobs);
    connect(recent_list_, &QListWidget::currentRowChanged, this, &StitchWidget::on_recent_job_selected);

    refresh_ui();
}

void StitchWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_STITCH_HAS_API_CLIENT
void StitchWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void StitchWidget::get_raw(const std::string& path,
                           std::function<void(bool, const QByteArray&, const QString&)> cb) {
    QPointer<StitchWidget> guard(this);
#if RP_STITCH_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body, r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, bytes, err);
    });
}

void StitchWidget::post_json_raw(const std::string& path, const std::string& body,
                                 std::function<void(bool, const std::string&, const QString&)> cb) {
    QPointer<StitchWidget> guard(this);
#if RP_STITCH_HAS_API_CLIENT
    if (api_) {
        const auto doc = QJsonDocument::fromJson(QByteArray::fromStdString(body));
        api_->post_json(QString::fromStdString(path), doc.object(),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body.toStdString(), r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.post(req, QByteArray::fromStdString(body));
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string resp = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, resp, err);
    });
}

StitchFormState StitchWidget::form_state() const {
    return state_;
}

void StitchWidget::set_form_state(const StitchFormState& state) {
    syncing_ = true;
    state_ = state;
    if (int idx = mode_combo_->findData(QString::fromStdString(to_string(state.mode))); idx >= 0) mode_combo_->setCurrentIndex(idx);
    spacing_spin_->setValue(state.spacing);
    if (int idx = align_combo_->findData(QString::fromStdString(to_string(state.alignment))); idx >= 0) align_combo_->setCurrentIndex(idx);
    gif_ms_spin_->setValue(state.gif_ms);
    grid_rows_spin_->setValue(state.grid_rows.value_or(0));
    grid_cols_spin_->setValue(state.grid_cols.value_or(0));
    if (int idx = pan_engine_combo_->findData(QString::fromStdString(to_string(state.pan_engine))); idx >= 0) pan_engine_combo_->setCurrentIndex(idx);
    if (int idx = pan_mode_combo_->findData(QString::fromStdString(to_string(state.pan_mode))); idx >= 0) pan_mode_combo_->setCurrentIndex(idx);
    out_dir_edit_->setText(QString::fromStdString(state.out_dir));
    stem_edit_->setText(QString::fromStdString(state.stem));
    if (int idx = tier_combo_->findData(QString::fromStdString(to_string(state.content_tier))); idx >= 0) tier_combo_->setCurrentIndex(idx);
    catalog_check_->setChecked(state.catalog);
    syncing_ = false;
    rebuild_inputs_list();
    refresh_ui();
}

void StitchWidget::apply_inputs_param(const std::string& inputs_param) {
    const ParsedStitchInputs parsed = parse_stitch_inputs_param(inputs_param);
    if (parsed.mode.has_value()) {
        state_.mode = *parsed.mode;
        if (int idx = mode_combo_->findData(QString::fromStdString(to_string(state_.mode))); idx >= 0) {
            syncing_ = true;
            mode_combo_->setCurrentIndex(idx);
            syncing_ = false;
        }
    }
    if (!parsed.extract_run_id.empty()) {
        QStringList ids;
        for (const auto& fid : parsed.frame_ids) ids << QString::fromStdString(fid);
        emit fetch_extract_run_frames_requested(QString::fromStdString(parsed.extract_run_id), ids);
        fetch_extract_run_frames_http(parsed.extract_run_id, parsed.frame_ids);
        return;
    }
    if (!parsed.direct_paths.empty()) {
        const bool had = !state_.inputs.empty();
        std::vector<StitchInputItem> incoming;
        for (const auto& p : parsed.direct_paths) incoming.push_back({p, std::nullopt, "", std::nullopt});
        state_.inputs = merge_stitch_inputs(state_.inputs, incoming);
        if (!had && !state_.stem_touched) {
            state_.stem = derive_stem_from_inputs(parsed.direct_paths);
            syncing_ = true;
            stem_edit_->setText(QString::fromStdString(state_.stem));
            syncing_ = false;
        }
        rebuild_inputs_list();
        refresh_ui();
    }
}

void StitchWidget::fetch_extract_run_frames_http(const std::string& run_id,
                                                 const std::vector<std::string>& frame_ids) {
    const std::string url = "/extract/runs/" + rp::dashboard::extract::url_encode(run_id) + "/frames";
    get_raw(url, [this, run_id, frame_ids](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            emit status_message("Failed to load extract run frames: " + err);
            return;
        }
        apply_extract_run_frames_json(run_id, frame_ids, bytes.toStdString());
        emit status_message(QString("Loaded %1 frame(s) from extract run %2.")
                                .arg(state_.inputs.size())
                                .arg(QString::fromStdString(run_id)));
    });
}

void StitchWidget::apply_extract_run_frames_json(const std::string& run_id,
                                                 const std::vector<std::string>& frame_ids,
                                                 const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    const auto refs = parse_extract_run_frames(parsed);
    const auto selected = select_frames_by_ids(refs, frame_ids);
    const bool had = !state_.inputs.empty();
    state_.inputs = merge_stitch_inputs(state_.inputs, selected);
    if (!had && !state_.stem_touched && !selected.empty()) {
        std::vector<std::string> paths;
        for (const auto& s : selected) paths.push_back(s.path);
        const std::string src = parsed.find("source") ? parsed.find("source")->as_string() : run_id;
        state_.stem = derive_stem_from_inputs(paths, src);
        syncing_ = true;
        stem_edit_->setText(QString::fromStdString(state_.stem));
        syncing_ = false;
    }
    rebuild_inputs_list();
    refresh_ui();
}

void StitchWidget::set_known_output_paths(const std::vector<std::string>& paths) {
    known_outputs_ = paths;
    refresh_ui();
}

void StitchWidget::apply_job_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    const JsonValue* job_val = parsed.find("job");
    active_job_ = StitchJobRecord::from_json(job_val && job_val->is_object() ? *job_val : parsed);
    if (active_job_->result.has_value() && !active_job_->result->output_path.empty()) {
        if (std::find(known_outputs_.begin(), known_outputs_.end(), active_job_->result->output_path) ==
            known_outputs_.end()) {
            known_outputs_.push_back(active_job_->result->output_path);
        }
    }
    if (active_job_->is_terminal()) {
        poll_timer_.stop();
    }
    refresh_ui();
    update_preview_pixmap();
}

void StitchWidget::apply_recent_jobs_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    const JsonValue* arr = parsed.is_array() ? &parsed : parsed.find("jobs");
    if (!arr || !arr->is_array()) return;
    recent_jobs_.clear();
    std::set<std::string> known(known_outputs_.begin(), known_outputs_.end());
    for (const auto& item : *arr->as_array()) {
        if (!item.is_object()) continue;
        auto rec = StitchJobRecord::from_json(item);
        if (rec.kind != "stitch") continue;
        if (rec.result.has_value() && !rec.result->output_path.empty()) {
            known.insert(rec.result->output_path);
        }
        recent_jobs_.push_back(std::move(rec));
    }
    known_outputs_.assign(known.begin(), known.end());
    rebuild_recent_jobs_list();
    refresh_ui();
}

void StitchWidget::refresh_recent_jobs() {
    status_strip_->set_loading(QStringLiteral("Checking recent stitch jobs…"));
    ++in_flight_;
    get_raw("/jobs/pipeline?limit=50", [this](bool ok, const QByteArray& bytes, const QString& poll_err) {
        if (!ok) {
            in_flight_ = 0;
            status_strip_->set_error(QStringLiteral("Job poll failed: %1").arg(poll_err));
            return;
        }
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
        apply_recent_jobs_json(bytes.toStdString());
    });
}

void StitchWidget::submit_current_job() {
    on_submit();
}

void StitchWidget::submit_stitch_job_http(const std::string& json_body) {
    post_json_raw("/jobs/pipeline", json_body,
                  [this](bool ok, const std::string& resp, const QString& err) {
                      if (!ok) {
                          result_label_->setText("Stitch submit failed: " + err);
                          emit status_message("Stitch submit failed: " + err);
                          return;
                      }
                      apply_job_json(resp);
                      if (active_job_.has_value() && !active_job_->is_terminal()) {
                          poll_timer_.start();
                          emit status_message("Stitch job queued: " + QString::fromStdString(active_job_->id));
                      } else {
                          refresh_recent_jobs();
                      }
                  });
}

void StitchWidget::cancel_stitch_job_http(const std::string& job_id) {
    post_json_raw("/jobs/pipeline/" + rp::dashboard::extract::url_encode(job_id) + "/cancel", "{}",
                  [this](bool ok, const std::string& resp, const QString& err) {
                      if (!ok) {
                          emit status_message("Cancel failed: " + err);
                          return;
                      }
                      if (!resp.empty()) apply_job_json(resp);
                      refresh_recent_jobs();
                  });
}

void StitchWidget::on_poll_active_job() {
    if (!active_job_.has_value() || active_job_->id.empty() || active_job_->is_terminal()) {
        poll_timer_.stop();
        return;
    }
    const std::string id = active_job_->id;
    get_raw("/jobs/pipeline/" + rp::dashboard::extract::url_encode(id),
            [this](bool ok, const QByteArray& bytes, const QString&) {
                if (!ok) return;
                apply_job_json(bytes.toStdString());
                if (active_job_.has_value() && active_job_->is_terminal()) {
                    poll_timer_.stop();
                    refresh_recent_jobs();
                    if (active_job_->state == "succeeded" && active_job_->result.has_value()) {
                        emit status_message("Stitch succeeded: " +
                                            QString::fromStdString(active_job_->result->output_path));
                    } else {
                        emit status_message("Stitch finished with state: " +
                                            QString::fromStdString(active_job_->state));
                    }
                }
            });
}

void StitchWidget::on_add_images() {
    const QStringList files = QFileDialog::getOpenFileNames(
        this, "Select Images to Stitch", QString(),
        "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*)");
    if (files.isEmpty()) return;
    const bool had = !state_.inputs.empty();
    std::vector<StitchInputItem> incoming;
    std::vector<std::string> raw_paths;
    for (const auto& f : files) {
        incoming.push_back({f.toStdString(), std::nullopt, "", std::nullopt});
        raw_paths.push_back(f.toStdString());
    }
    state_.inputs = merge_stitch_inputs(state_.inputs, incoming);
    if (!had && !state_.stem_touched) {
        state_.stem = derive_stem_from_inputs(raw_paths);
        syncing_ = true;
        stem_edit_->setText(QString::fromStdString(state_.stem));
        syncing_ = false;
    }
    rebuild_inputs_list();
    refresh_ui();
}

void StitchWidget::on_add_draft() {
    const QString raw = path_draft_edit_->text().trimmed();
    if (raw.isEmpty()) return;
    apply_inputs_param(raw.toStdString());
    path_draft_edit_->clear();
}

void StitchWidget::on_move_up() {
    int row = inputs_list_->currentRow();
    if (row > 0 && move_stitch_input(state_.inputs, static_cast<size_t>(row), -1)) {
        rebuild_inputs_list();
        inputs_list_->setCurrentRow(row - 1);
    }
}

void StitchWidget::on_move_down() {
    int row = inputs_list_->currentRow();
    if (row >= 0 && move_stitch_input(state_.inputs, static_cast<size_t>(row), 1)) {
        rebuild_inputs_list();
        inputs_list_->setCurrentRow(row + 1);
    }
}

void StitchWidget::on_remove_input() {
    int row = inputs_list_->currentRow();
    if (row >= 0 && static_cast<size_t>(row) < state_.inputs.size()) {
        state_.inputs.erase(state_.inputs.begin() + row);
        rebuild_inputs_list();
        refresh_ui();
    }
}

void StitchWidget::on_reverse_inputs() {
    std::reverse(state_.inputs.begin(), state_.inputs.end());
    rebuild_inputs_list();
}

void StitchWidget::on_clear_inputs() {
    state_.inputs.clear();
    state_.stem = "stitch";
    state_.stem_touched = false;
    syncing_ = true;
    stem_edit_->setText("stitch");
    syncing_ = false;
    rebuild_inputs_list();
    refresh_ui();
}

void StitchWidget::on_browse_out_dir() {
    const QString dir = QFileDialog::getExistingDirectory(this, "Select Stitch Output Folder", out_dir_edit_->text());
    if (!dir.isEmpty()) out_dir_edit_->setText(dir);
}

void StitchWidget::on_control_changed() {
    if (syncing_) return;
    if (auto m = parse_stitch_mode(mode_combo_->currentData().toString().toStdString())) state_.mode = *m;
    state_.spacing = spacing_spin_->value();
    if (auto a = parse_stitch_alignment(align_combo_->currentData().toString().toStdString())) state_.alignment = *a;
    state_.gif_ms = gif_ms_spin_->value();
    state_.grid_rows = grid_rows_spin_->value() > 0 ? std::optional<int>(grid_rows_spin_->value()) : std::nullopt;
    state_.grid_cols = grid_cols_spin_->value() > 0 ? std::optional<int>(grid_cols_spin_->value()) : std::nullopt;
    if (auto e = parse_pan_engine(pan_engine_combo_->currentData().toString().toStdString())) state_.pan_engine = *e;
    if (auto pm = parse_pan_mode(pan_mode_combo_->currentData().toString().toStdString())) state_.pan_mode = *pm;
    state_.out_dir = out_dir_edit_->text().trimmed().toStdString();
    state_.stem = stem_edit_->text().trimmed().toStdString();
    if (auto t = parse_content_tier(tier_combo_->currentData().toString().toStdString())) state_.content_tier = *t;
    state_.catalog = catalog_check_->isChecked();
    refresh_ui();
}

void StitchWidget::on_submit() {
    if (static_cast<int>(state_.inputs.size()) < state_.min_inputs()) return;
    if (!validate_stitch_output_dir(state_.out_dir).empty()) return;
    const JsonValue body = build_stitch_job_body(state_);
    const std::string body_str = rp::dashboard::extract::json_stringify(body);
    emit submit_stitch_job_requested(QString::fromStdString(body_str));
    submit_stitch_job_http(body_str);
}

void StitchWidget::on_cancel() {
    if (active_job_.has_value() && !active_job_->is_terminal()) {
        emit cancel_stitch_job_requested(QString::fromStdString(active_job_->id));
        cancel_stitch_job_http(active_job_->id);
    }
}

void StitchWidget::on_copy_output_path() {
    if (active_job_.has_value() && active_job_->result.has_value() && QApplication::clipboard()) {
        QApplication::clipboard()->setText(QString::fromStdString(active_job_->result->output_path));
        emit status_message("Copied stitch output path to clipboard.");
    }
}

void StitchWidget::on_open_workspace() {
    if (active_job_.has_value() && can_open_in_workspace(active_job_->result)) {
        emit open_workspace_requested(QString::fromStdString(active_job_->result->output_path));
    }
}

void StitchWidget::on_open_inspect() {
    if (!active_job_.has_value() || !active_job_->result.has_value()) return;
    const std::string cur = active_job_->result->output_path;
    std::string other;
    for (const auto& j : recent_jobs_) {
        if (j.result.has_value() && !j.result->output_path.empty() && j.result->output_path != cur) {
            other = j.result->output_path;
            break;
        }
    }
    if (other.empty()) other = cur;
    const std::string uri = inspect_local_ab_target(cur, other);
    if (!uri.empty()) emit open_inspect_requested(QString::fromStdString(uri));
}

void StitchWidget::on_recent_job_selected() {
    const int row = recent_list_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= recent_jobs_.size()) return;
    active_job_ = recent_jobs_[static_cast<size_t>(row)];
    refresh_ui();
    update_preview_pixmap();
}

void StitchWidget::rebuild_inputs_list() {
    inputs_list_->clear();
    for (size_t i = 0; i < state_.inputs.size(); ++i) {
        inputs_list_->addItem(QString("%1. %2").arg(i + 1).arg(QString::fromStdString(state_.inputs[i].path)));
    }
}

void StitchWidget::rebuild_recent_jobs_list() {
    recent_list_->blockSignals(true);
    recent_list_->clear();
    for (const auto& j : recent_jobs_) {
        QString label = QString("[%1] %2").arg(QString::fromStdString(j.state), QString::fromStdString(j.id.substr(0, std::min<size_t>(10, j.id.size()))));
        if (j.result.has_value()) {
            const QFileInfo fi(QString::fromStdString(j.result->output_path));
            const QString eng = QString::fromStdString(j.result->engine_used.empty() ? j.result->mode : j.result->engine_used);
            label += QString(" · %1 (%2×%3, %4)")
                         .arg(fi.fileName())
                         .arg(j.result->width)
                         .arg(j.result->height)
                         .arg(eng);
        } else if (!j.error.empty()) {
            label += " · " + QString::fromStdString(j.error);
        }
        recent_list_->addItem(label);
    }
    recent_list_->blockSignals(false);
}

void StitchWidget::update_preview_pixmap() {
    if (!active_job_.has_value() || !active_job_->result.has_value() ||
        active_job_->result->output_path.empty()) {
        preview_label_->setPixmap(QPixmap());
        preview_label_->setText("No stitch preview yet");
        sidecar_label_->clear();
        return;
    }
    const QString path = QString::fromStdString(active_job_->result->output_path);
    QPixmap pm(path);
    if (!pm.isNull()) {
        const QSize target = preview_label_->size().expandedTo(QSize(420, 260));
        preview_label_->setPixmap(pm.scaled(target, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        preview_label_->setText(QString());
    } else {
        preview_label_->setPixmap(QPixmap());
        preview_label_->setText("Output file not readable locally: " + path);
    }

    QStringList sc;
    const auto& r = *active_job_->result;
    if (!r.poses_path.empty()) sc << "poses: " + QFileInfo(QString::fromStdString(r.poses_path)).fileName();
    if (!r.match_graph_path.empty()) sc << "match_graph: " + QFileInfo(QString::fromStdString(r.match_graph_path)).fileName();
    if (!r.adjustments_path.empty()) sc << "adjustments: " + QFileInfo(QString::fromStdString(r.adjustments_path)).fileName();
    if (sc.isEmpty() && r.engine_used == "opencv") {
        sc << "OpenCV Stitcher output (Stitch Workspace is ASP-only).";
    }
    sidecar_label_->setText(sc.join("  |  "));
}

void StitchWidget::refresh_ui() {
    spacing_spin_->setEnabled(mode_uses_spacing(state_.mode));
    align_combo_->setEnabled(mode_uses_alignment(state_.mode));
    gif_ms_spin_->setEnabled(state_.mode == StitchMode::Gif);
    grid_rows_spin_->setEnabled(state_.mode == StitchMode::Grid);
    grid_cols_spin_->setEnabled(state_.mode == StitchMode::Grid);
    pan_engine_combo_->setEnabled(state_.mode == StitchMode::Panorama);
    pan_mode_combo_->setEnabled(state_.mode == StitchMode::Panorama && state_.pan_engine == PanEngine::Asp);

    const int next_n = compute_lowest_unused_n(known_outputs_, state_.stem, output_extension_for_mode(state_.mode));
    planned_label_->setText(QString::fromStdString(format_planned_output_name(state_.stem, state_.mode, next_n)));

    const std::string err = validate_stitch_output_dir(state_.out_dir);
    if (err.empty()) {
        error_label_->hide();
    } else {
        error_label_->setText(QString::fromStdString(err));
        error_label_->show();
    }

    submit_btn_->setEnabled(static_cast<int>(state_.inputs.size()) >= state_.min_inputs() && err.empty());
    cancel_btn_->setEnabled(active_job_.has_value() && !active_job_->is_terminal());

    const bool has_res = active_job_.has_value() && active_job_->result.has_value();
    copy_out_btn_->setEnabled(has_res);
    inspect_btn_->setEnabled(has_res);
    workspace_btn_->setEnabled(active_job_.has_value() && can_open_in_workspace(active_job_->result));

    if (active_job_.has_value()) {
        if (has_res) {
            result_label_->setText(
                QString("Output: %1 (%2×%3, engine=%4)")
                    .arg(QString::fromStdString(active_job_->result->output_path))
                    .arg(active_job_->result->width)
                    .arg(active_job_->result->height)
                    .arg(QString::fromStdString(active_job_->result->engine_used.empty()
                                                    ? active_job_->result->mode
                                                    : active_job_->result->engine_used)));
        } else {
            result_label_->setText(
                QString("Job %1: %2 %3")
                    .arg(QString::fromStdString(active_job_->id))
                    .arg(QString::fromStdString(active_job_->state))
                    .arg(QString::fromStdString(active_job_->error.empty() ? active_job_->status_text : active_job_->error)));
        }
    }
}

#if RP_DASHBOARD_HAS_CORE_SCREEN
rp::dashboard::ScreenDescriptor StitchScreen::descriptor() const {
    return {"stitch", "Stitch", "Dataset & Models",
            "Join frames or stitch overlapping panoramas (ASP / OpenCV)"};
}

QWidget* StitchScreen::widget() {
    if (!widget_) widget_ = new StitchWidget();
    return widget_;
}

void StitchScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new StitchWidget();
#if RP_STITCH_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &StitchWidget::open_workspace_requested, widget_, [this](const QString& path) {
        if (ctx_.navigate) {
            ctx_.navigate(rp::dashboard::NavigationRequest{"stitch-workspace", {{"path", path.toStdString()}}});
        }
    });
    QObject::connect(widget_, &StitchWidget::open_inspect_requested, widget_, [this](const QString& uri) {
        if (ctx_.navigate) {
            ctx_.navigate(rp::dashboard::parse_navigation_uri(uri.toStdString()));
        }
    });
    QObject::connect(widget_, &StitchWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void StitchScreen::on_activated(const rp::dashboard::NavigationRequest& req) {
    if (!widget_) return;
#if RP_STITCH_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    widget_->refresh_recent_jobs();
    auto it = req.params.find("inputs");
    if (it != req.params.end() && !it->second.empty()) {
        widget_->apply_inputs_param(it->second);
    }
}

void StitchScreen::on_deactivated() {}

std::vector<rp::dashboard::ScreenCommand> StitchScreen::commands() {
    if (!widget_) return {};
    return {
        {"stitch.refresh_recent", "Refresh Recent Stitch Jobs", "Stitch", "F5",
         "reload recent stitch panorama jobs",
         [this]() { if (widget_) widget_->refresh_recent_jobs(); }},
        {"stitch.submit", "Submit Stitch Job", "Stitch", "",
         "run merge panorama layout gif",
         [this]() { if (widget_) widget_->submit_current_job(); }},
    };
}
#endif

}  // namespace rp::dashboard::stitch
