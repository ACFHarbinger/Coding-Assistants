#include "export_panel.hpp"

#include "screens/extract/queue/queue_model.hpp"

#include <QCheckBox>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QMessageBox>
#include <QPushButton>
#include <QSpinBox>
#include <QVBoxLayout>

namespace rp::dashboard::extract {

ExtractExportPanel::ExtractExportPanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);

    auto* actions_row = new QHBoxLayout();
    snapshot_btn_ = new QPushButton("Snapshot Frame", this);
    pick_frame_btn_ = new QPushButton("Pick Frame…", this);
    pick_frame_btn_->setToolTip("Open frame-accurate snapshot picker dialog");
    extract_btn_ = new QPushButton("Extract Full Video", this);
    hold_btn_ = new QPushButton("Hold to Queue", this);
    actions_row->addWidget(snapshot_btn_);
    actions_row->addWidget(pick_frame_btn_);
    actions_row->addWidget(extract_btn_, 1);
    actions_row->addWidget(hold_btn_);
    root->addLayout(actions_row);

    auto* export_form = new QFormLayout();
    fps_spin_ = new QSpinBox(this);
    fps_spin_->setRange(1, 60);
    fps_spin_->setValue(15);
    export_form->addRow("Export FPS", fps_spin_);

    speed_spin_ = new QDoubleSpinBox(this);
    speed_spin_->setRange(0.25, 4.0);
    speed_spin_->setSingleStep(0.25);
    speed_spin_->setValue(1.0);
    speed_spin_->setSuffix("x");
    export_form->addRow("Speed", speed_spin_);

    audio_check_ = new QCheckBox("Keep audio (MP4)", this);
    audio_check_->setChecked(true);
    export_form->addRow("", audio_check_);
    root->addLayout(export_form);

    auto* export_row = new QHBoxLayout();
    gif_btn_ = new QPushButton("Export GIF", this);
    mp4_btn_ = new QPushButton("Export MP4", this);
    export_row->addWidget(gif_btn_);
    export_row->addWidget(mp4_btn_);
    root->addLayout(export_row);

    summary_label_ = new QLabel(this);
    summary_label_->setWordWrap(true);
    root->addWidget(summary_label_);

    status_label_ = new QLabel(this);
    status_label_->setWordWrap(true);
    root->addWidget(status_label_);

    auto emit_params = [this]() {
        options_.gif_fps = fps_spin_->value();
        options_.export_speed = speed_spin_->value();
        options_.keep_audio = audio_check_->isChecked();
        emit export_params_changed(options_.gif_fps, options_.export_speed, options_.keep_audio);
        refresh_labels();
    };
    connect(fps_spin_, qOverload<int>(&QSpinBox::valueChanged), this, emit_params);
    connect(speed_spin_, qOverload<double>(&QDoubleSpinBox::valueChanged), this, emit_params);
    connect(audio_check_, &QCheckBox::toggled, this, emit_params);

    connect(snapshot_btn_, &QPushButton::clicked, this, &ExtractExportPanel::on_snapshot);
    connect(pick_frame_btn_, &QPushButton::clicked, this, &ExtractExportPanel::snapshot_picker_requested);
    connect(extract_btn_, &QPushButton::clicked, this, &ExtractExportPanel::on_extract);
    connect(hold_btn_, &QPushButton::clicked, this, [this]() { emit hold_current_requested(HoldKind::Extract); });
    connect(gif_btn_, &QPushButton::clicked, this, &ExtractExportPanel::on_export_gif);
    connect(mp4_btn_, &QPushButton::clicked, this, &ExtractExportPanel::on_export_mp4);

    refresh_labels();
}

void ExtractExportPanel::set_options(const ExtractOptionsState& opts) {
    options_ = opts;
    fps_spin_->blockSignals(true);
    speed_spin_->blockSignals(true);
    audio_check_->blockSignals(true);
    fps_spin_->setMaximum(std::clamp(settings_.fps_clamp, 1, 60));
    fps_spin_->setValue(clamp_export_fps(opts.gif_fps, settings_));
    speed_spin_->setValue(std::clamp(opts.export_speed, 0.25, 4.0));
    audio_check_->setChecked(opts.keep_audio);
    fps_spin_->blockSignals(false);
    speed_spin_->blockSignals(false);
    audio_check_->blockSignals(false);
    refresh_labels();
}

void ExtractExportPanel::set_settings(const ExtractSettings& settings) {
    settings_ = settings;
    settings_.sanitize();
    fps_spin_->setMaximum(std::clamp(settings_.fps_clamp, 1, 60));
    if (fps_spin_->value() > fps_spin_->maximum()) {
        fps_spin_->setValue(fps_spin_->maximum());
    }
    refresh_labels();
}

void ExtractExportPanel::set_video_duration_ms(int64_t duration_ms) {
    duration_ms_ = std::max<int64_t>(0, duration_ms);
    refresh_labels();
}

void ExtractExportPanel::set_current_time_ms(int64_t t_ms) {
    current_t_ms_ = std::max<int64_t>(0, t_ms);
}

void ExtractExportPanel::set_status_text(const QString& text) {
    status_label_->setText(text);
}

bool ExtractExportPanel::confirm_if_needed(const LongRunConfirmation& check, const QString& title) {
    if (!check.needed) return true;
    const auto reply = QMessageBox::question(
        this, title, QString::fromStdString(check.reason),
        QMessageBox::Yes | QMessageBox::No, QMessageBox::No);
    return reply == QMessageBox::Yes;
}

void ExtractExportPanel::on_snapshot() {
    if (options_.source.empty() || !validate_extract_output_dir(options_.out_dir, options_.source).empty()) return;
    const json_util::JsonValue payload = build_snapshot_payload(options_, current_t_ms_, settings_);
    emit snapshot_requested(QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractExportPanel::on_extract() {
    if (options_.source.empty() || !validate_extract_output_dir(options_.out_dir, options_.source).empty()) return;
    if (!confirm_if_needed(check_extract_confirmation(options_, duration_ms_), "Confirm Long Extraction")) return;
    const json_util::JsonValue body = build_extract_job_body(options_, settings_);
    emit extract_requested(QString::fromStdString(json_util::json_stringify(body)));
}

void ExtractExportPanel::on_export_gif() {
    if (options_.source.empty() || !validate_extract_output_dir(options_.out_dir, options_.source).empty()) return;
    if (!confirm_if_needed(check_export_confirmation(options_, ExportFormat::Gif, duration_ms_), "Confirm Long GIF Export")) return;
    const json_util::JsonValue payload = build_export_job_payload(options_, ExportFormat::Gif, duration_ms_, settings_);
    emit export_job_requested("gif", QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractExportPanel::on_export_mp4() {
    if (options_.source.empty() || !validate_extract_output_dir(options_.out_dir, options_.source).empty()) return;
    if (!confirm_if_needed(check_export_confirmation(options_, ExportFormat::Mp4, duration_ms_), "Confirm Long MP4 Export")) return;
    const json_util::JsonValue payload = build_export_job_payload(options_, ExportFormat::Mp4, duration_ms_, settings_);
    emit export_job_requested("mp4", QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractExportPanel::refresh_labels() {
    const bool has_source = !options_.source.empty();
    const bool valid_out = validate_extract_output_dir(options_.out_dir, options_.source).empty();
    const bool ready = has_source && valid_out;

    extract_btn_->setText(QString::fromStdString(format_extract_button_label(options_)));
    snapshot_btn_->setEnabled(ready && !options_.source_is_folder);
    pick_frame_btn_->setEnabled(ready && !options_.source_is_folder);
    extract_btn_->setEnabled(ready);
    hold_btn_->setEnabled(ready);
    gif_btn_->setEnabled(ready && !options_.source_is_folder);
    mp4_btn_->setEnabled(ready && !options_.source_is_folder);

    const int64_t eff_ms = compute_effective_duration_ms(options_.range, duration_ms_, options_.cuts_ms);
    summary_label_->setText(
        QString("Effective clip: %1 · GIF colors: %2 · FPS cap: %3")
            .arg(QString::fromStdString(format_time_ms(eff_ms)), QString::number(settings_.gif_colors),
                 QString::number(clamp_export_fps(options_.gif_fps, settings_))));
}

}  // namespace rp::dashboard::extract
