#include "options_panel.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QFileDialog>
#include <QFormLayout>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSpinBox>
#include <QTabWidget>
#include <QVBoxLayout>

namespace rp::dashboard::extract {

ExtractOptionsPanel::ExtractOptionsPanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);
    auto* tabs = new QTabWidget(this);

    // --- Tab 1: Extract Options ---
    auto* opts_page = new QWidget(tabs);
    auto* form = new QFormLayout(opts_page);

    mode_combo_ = new QComboBox(opts_page);
    mode_combo_->addItem("Extractor v0 (SBD + hold dedup)", QStringLiteral("v0"));
    mode_combo_->addItem("Frame Interval", QStringLiteral("interval"));
    mode_combo_->addItem("Smart Extract — mpdecimate", QStringLiteral("mpdecimate"));
    mode_combo_->addItem("Smart Extract — scene", QStringLiteral("scene"));
    form->addRow("Mode", mode_combo_);

    interval_spin_ = new QSpinBox(opts_page);
    interval_spin_->setRange(1, 1000);
    interval_spin_->setValue(1);
    interval_spin_->setToolTip("Every N frames (stackable with mpdecimate / scene)");
    form->addRow("Frame interval", interval_spin_);

    scene_thresh_combo_ = new QComboBox(opts_page);
    scene_thresh_combo_->addItem("0.1 (very sensitive)", 0.1);
    scene_thresh_combo_->addItem("0.2 (sensitive)", 0.2);
    scene_thresh_combo_->addItem("0.4 (balanced)", 0.4);
    scene_thresh_combo_->addItem("0.6 (major cuts)", 0.6);
    scene_thresh_combo_->setCurrentIndex(2);
    form->addRow("Scene threshold", scene_thresh_combo_);

    size_combo_ = new QComboBox(opts_page);
    size_combo_->addItem("Native", QStringLiteral("native"));
    size_combo_->addItem("Player", QStringLiteral("player"));
    size_combo_->addItem("480p", QStringLiteral("480p"));
    size_combo_->addItem("720p", QStringLiteral("720p"));
    size_combo_->addItem("1080p", QStringLiteral("1080p"));
    size_combo_->addItem("1440p", QStringLiteral("1440p"));
    size_combo_->addItem("4K", QStringLiteral("4k"));
    form->addRow("Output size", size_combo_);

    vertical_check_ = new QCheckBox("Vertical (portrait scale)", opts_page);
    form->addRow("", vertical_check_);

    bit_depth_combo_ = new QComboBox(opts_page);
    bit_depth_combo_->addItem("8-bit PNG", 8);
    bit_depth_combo_->addItem("16-bit PNG", 16);
    form->addRow("Bit depth", bit_depth_combo_);

    max_frames_spin_ = new QSpinBox(opts_page);
    max_frames_spin_->setRange(0, 100000);
    max_frames_spin_->setSpecialValueText("Unlimited");
    max_frames_spin_->setValue(0);
    form->addRow("Max frames", max_frames_spin_);

    tier_combo_ = new QComboBox(opts_page);
    tier_combo_->addItem("T0 (Safe)", QStringLiteral("T0"));
    tier_combo_->addItem("T1 (Stylized)", QStringLiteral("T1"));
    tier_combo_->addItem("T2 (Mature)", QStringLiteral("T2"));
    form->addRow("Content tier", tier_combo_);

    catalog_check_ = new QCheckBox("Ingest into catalog", opts_page);
    catalog_check_->setChecked(true);
    form->addRow("", catalog_check_);

    auto* out_row = new QHBoxLayout();
    out_dir_edit_ = new QLineEdit(opts_page);
    out_dir_edit_->setPlaceholderText("Default: $ROGUE_PLAY_DATA/extract/<stem>");
    out_dir_browse_ = new QPushButton("Browse…", opts_page);
    auto* out_dir_open_btn = new QPushButton("Open", opts_page);
    out_dir_open_btn->setToolTip("Open output folder in file manager");
    out_row->addWidget(out_dir_edit_, 1);
    out_row->addWidget(out_dir_browse_);
    out_row->addWidget(out_dir_open_btn);
    form->addRow("Output folder", out_row);

    mode_summary_label_ = new QLabel(opts_page);
    mode_summary_label_->setWordWrap(true);
    mode_summary_label_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Minimum);
    form->addRow("Active mode", mode_summary_label_);

    out_dir_error_label_ = new QLabel(opts_page);
    out_dir_error_label_->setWordWrap(true);
    out_dir_error_label_->setStyleSheet("color: #d9534f;");
    out_dir_error_label_->hide();
    form->addRow("", out_dir_error_label_);

    auto* opts_scroll = new QScrollArea(tabs);
    opts_scroll->setWidgetResizable(true);
    opts_scroll->setFrameShape(QFrame::NoFrame);
    opts_scroll->setWidget(opts_page);
    tabs->addTab(opts_scroll, "Options");

    // --- Tab 2: Extract Settings (applied live) ---
    auto* settings_page = new QWidget(tabs);
    auto* sform = new QFormLayout(settings_page);

    seek_step_spin_ = new QSpinBox(settings_page);
    seek_step_spin_->setRange(100, 600000);
    seek_step_spin_->setSingleStep(500);
    seek_step_spin_->setSuffix(" ms");
    seek_step_spin_->setValue(settings_.seek_step_ms);
    sform->addRow("Seek step", seek_step_spin_);

    gif_colors_spin_ = new QSpinBox(settings_page);
    gif_colors_spin_->setRange(16, 256);
    gif_colors_spin_->setValue(settings_.gif_colors);
    sform->addRow("GIF palette colors", gif_colors_spin_);

    fps_clamp_spin_ = new QSpinBox(settings_page);
    fps_clamp_spin_->setRange(1, 120);
    fps_clamp_spin_->setValue(settings_.fps_clamp);
    sform->addRow("Max export FPS", fps_clamp_spin_);

    threads_spin_ = new QSpinBox(settings_page);
    threads_spin_->setRange(0, 64);
    threads_spin_->setSpecialValueText("Auto");
    threads_spin_->setValue(settings_.threads);
    sform->addRow("Worker threads", threads_spin_);

    thumb_size_spin_ = new QSpinBox(settings_page);
    thumb_size_spin_->setRange(64, 512);
    thumb_size_spin_->setSingleStep(16);
    thumb_size_spin_->setSuffix(" px");
    thumb_size_spin_->setValue(settings_.thumb_size);
    sform->addRow("Gallery thumbnail size", thumb_size_spin_);

    recents_limit_spin_ = new QSpinBox(settings_page);
    recents_limit_spin_->setRange(1, 100);
    recents_limit_spin_->setValue(settings_.recents_limit);
    sform->addRow("Recents limit", recents_limit_spin_);

    auto* def_row = new QHBoxLayout();
    default_out_dir_edit_ = new QLineEdit(settings_page);
    default_out_dir_edit_->setPlaceholderText("Leave blank for $ROGUE_PLAY_DATA/extract");
    default_out_browse_ = new QPushButton("Browse…", settings_page);
    def_row->addWidget(default_out_dir_edit_, 1);
    def_row->addWidget(default_out_browse_);
    sform->addRow("Default output folder", def_row);

    apply_settings_btn_ = new QPushButton("Apply Settings", settings_page);
    sform->addRow("", apply_settings_btn_);

    auto* settings_scroll = new QScrollArea(tabs);
    settings_scroll->setWidgetResizable(true);
    settings_scroll->setFrameShape(QFrame::NoFrame);
    settings_scroll->setWidget(settings_page);
    tabs->addTab(settings_scroll, "Settings");
    root->addWidget(tabs);

    connect(out_dir_open_btn, &QPushButton::clicked, this, [this]() {
        const QString dir = out_dir_edit_->text().trimmed();
        emit open_out_dir_requested(dir.isEmpty() ? QString::fromStdString(settings_.default_out_dir) : dir);
    });

    connect(mode_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(interval_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(scene_thresh_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(size_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(vertical_check_, &QCheckBox::toggled, this, &ExtractOptionsPanel::on_control_changed);
    connect(bit_depth_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(max_frames_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(tier_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractOptionsPanel::on_control_changed);
    connect(catalog_check_, &QCheckBox::toggled, this, &ExtractOptionsPanel::on_control_changed);
    connect(out_dir_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
        on_control_changed();
        if (!syncing_) emit out_dir_changed(text.trimmed());
    });
    connect(out_dir_browse_, &QPushButton::clicked, this, &ExtractOptionsPanel::on_browse_out_dir);
    connect(default_out_browse_, &QPushButton::clicked, this, &ExtractOptionsPanel::on_browse_default_out_dir);
    connect(apply_settings_btn_, &QPushButton::clicked, this, &ExtractOptionsPanel::on_apply_settings);

    update_validation_ui();
}

ExtractOptionsState ExtractOptionsPanel::options() const {
    return state_;
}

void ExtractOptionsPanel::set_options(const ExtractOptionsState& opts) {
    syncing_ = true;
    state_ = opts;
    if (int idx = mode_combo_->findData(QString::fromStdString(to_string(opts.mode))); idx >= 0) {
        mode_combo_->setCurrentIndex(idx);
    }
    interval_spin_->setValue(opts.interval);
    if (int idx = scene_thresh_combo_->findData(sanitize_scene_threshold(opts.scene_threshold)); idx >= 0) {
        scene_thresh_combo_->setCurrentIndex(idx);
    }
    if (int idx = size_combo_->findData(QString::fromStdString(to_string(opts.size))); idx >= 0) {
        size_combo_->setCurrentIndex(idx);
    }
    vertical_check_->setChecked(opts.vertical);
    if (int idx = bit_depth_combo_->findData(sanitize_bit_depth(opts.bit_depth)); idx >= 0) {
        bit_depth_combo_->setCurrentIndex(idx);
    }
    max_frames_spin_->setValue(opts.max_frames.value_or(0));
    if (int idx = tier_combo_->findData(QString::fromStdString(to_string(opts.content_tier))); idx >= 0) {
        tier_combo_->setCurrentIndex(idx);
    }
    catalog_check_->setChecked(opts.catalog);
    out_dir_edit_->setText(QString::fromStdString(opts.out_dir));
    syncing_ = false;
    update_validation_ui();
}

ExtractSettings ExtractOptionsPanel::settings() const {
    return settings_;
}

void ExtractOptionsPanel::set_settings(const ExtractSettings& settings) {
    settings_ = settings;
    settings_.sanitize();
    seek_step_spin_->setValue(settings_.seek_step_ms);
    gif_colors_spin_->setValue(settings_.gif_colors);
    fps_clamp_spin_->setValue(settings_.fps_clamp);
    threads_spin_->setValue(settings_.threads);
    thumb_size_spin_->setValue(settings_.thumb_size);
    recents_limit_spin_->setValue(settings_.recents_limit);
    default_out_dir_edit_->setText(QString::fromStdString(settings_.default_out_dir));
}

void ExtractOptionsPanel::set_source_path(const std::string& path, bool is_folder) {
    state_.source = path;
    state_.source_is_folder = is_folder;
    update_validation_ui();
    emit options_changed(state_);
}

void ExtractOptionsPanel::set_range(const std::optional<TimeRangeMs>& range) {
    state_.range = range;
    emit options_changed(state_);
}

void ExtractOptionsPanel::set_cuts(const std::vector<CutSegmentMs>& cuts) {
    state_.cuts_ms = cuts;
    emit options_changed(state_);
}

void ExtractOptionsPanel::on_browse_out_dir() {
    const QString chosen = QFileDialog::getExistingDirectory(this, "Select Extract Output Folder", out_dir_edit_->text());
    if (!chosen.isEmpty()) out_dir_edit_->setText(chosen);
}

void ExtractOptionsPanel::on_browse_default_out_dir() {
    const QString chosen = QFileDialog::getExistingDirectory(this, "Select Default Extract Folder", default_out_dir_edit_->text());
    if (!chosen.isEmpty()) default_out_dir_edit_->setText(chosen);
}

void ExtractOptionsPanel::on_control_changed() {
    if (syncing_) return;
    if (auto m = parse_extract_mode(mode_combo_->currentData().toString().toStdString())) state_.mode = *m;
    state_.interval = interval_spin_->value();
    state_.scene_threshold = sanitize_scene_threshold(scene_thresh_combo_->currentData().toDouble());
    if (auto s = parse_extract_size(size_combo_->currentData().toString().toStdString())) state_.size = *s;
    state_.vertical = vertical_check_->isChecked();
    state_.bit_depth = sanitize_bit_depth(bit_depth_combo_->currentData().toInt());
    state_.max_frames = max_frames_spin_->value() > 0 ? std::optional<int>(max_frames_spin_->value()) : std::nullopt;
    if (auto t = parse_content_tier(tier_combo_->currentData().toString().toStdString())) state_.content_tier = *t;
    state_.catalog = catalog_check_->isChecked();
    state_.out_dir = out_dir_edit_->text().trimmed().toStdString();
    update_validation_ui();
    emit options_changed(state_);
}

void ExtractOptionsPanel::on_apply_settings() {
    settings_.seek_step_ms = seek_step_spin_->value();
    settings_.gif_colors = gif_colors_spin_->value();
    settings_.fps_clamp = fps_clamp_spin_->value();
    settings_.threads = threads_spin_->value();
    settings_.thumb_size = thumb_size_spin_->value();
    settings_.recents_limit = recents_limit_spin_->value();
    settings_.default_out_dir = default_out_dir_edit_->text().trimmed().toStdString();
    settings_.sanitize();

    apply_settings_to_options(state_, settings_);
    set_options(state_);
    emit settings_applied(settings_);
    emit options_changed(state_);
}

void ExtractOptionsPanel::update_validation_ui() {
    scene_thresh_combo_->setEnabled(state_.mode == ExtractMode::Scene);
    interval_spin_->setEnabled(state_.mode != ExtractMode::V0);
    QString summary = QString::fromStdString(describe_active_mode(state_));
    if (state_.vertical && (state_.mode == ExtractMode::V0 || state_.size == ExtractSize::Native ||
                            state_.size == ExtractSize::Player)) {
        summary += " (note: Vertical applies to 480p–4K presets)";
    }
    mode_summary_label_->setText(summary);

    const std::string err = validate_extract_output_dir(state_.out_dir, state_.source);
    if (err.empty()) {
        out_dir_error_label_->hide();
    } else {
        out_dir_error_label_->setText(QString::fromStdString(err));
        out_dir_error_label_->show();
    }
}

}  // namespace rp::dashboard::extract
