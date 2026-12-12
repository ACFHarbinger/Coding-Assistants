#include "image_cutter_panel.hpp"

#include "screens/extract/options/options_model.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QFileDialog>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPainter>
#include <QPen>
#include <QProgressBar>
#include <QPushButton>
#include <QResizeEvent>
#include <QScrollArea>
#include <QSpinBox>
#include <QSplitter>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>
#include <ctime>
#include <filesystem>

namespace rp::dashboard::extract {

// ---------------------------------------------------------------------------
// SheetOverlayCanvas
// ---------------------------------------------------------------------------

SheetOverlayCanvas::SheetOverlayCanvas(QWidget* parent) : QWidget(parent) {
    setMinimumSize(320, 240);
}

void SheetOverlayCanvas::set_image(const QImage& image) {
    image_ = image;
    update_canvas_size(last_viewport_);
    update();
}

void SheetOverlayCanvas::set_rects(const std::vector<SheetCutRect>& rects) {
    rects_ = rects;
    update();
}

void SheetOverlayCanvas::set_fit_mode(bool fit, const QSize& viewport_size) {
    fit_mode_ = fit;
    if (viewport_size.isValid()) last_viewport_ = viewport_size;
    update_canvas_size(last_viewport_);
    update();
}

void SheetOverlayCanvas::set_zoom(double zoom) {
    fit_mode_ = false;
    zoom_ = std::clamp(zoom, 0.1, 8.0);
    update_canvas_size(last_viewport_);
    update();
}

void SheetOverlayCanvas::update_canvas_size(const QSize& viewport_size) {
    if (viewport_size.isValid()) last_viewport_ = viewport_size;
    if (image_.isNull()) {
        resize(std::max(320, last_viewport_.width()), std::max(240, last_viewport_.height()));
        return;
    }
    if (fit_mode_ && last_viewport_.width() > 24 && last_viewport_.height() > 24) {
        const double sx = static_cast<double>(last_viewport_.width() - 16) /
                          static_cast<double>(image_.width());
        const double sy = static_cast<double>(last_viewport_.height() - 16) /
                          static_cast<double>(image_.height());
        zoom_ = std::clamp(std::min(sx, sy), 0.05, 8.0);
    }
    const int cw = std::max(1, static_cast<int>(image_.width() * zoom_));
    const int ch = std::max(1, static_cast<int>(image_.height() * zoom_));
    resize(cw + 16, ch + 16);
}

void SheetOverlayCanvas::paintEvent(QPaintEvent* /*event*/) {
    QPainter p(this);
    p.fillRect(rect(), QColor(20, 18, 22));
    if (image_.isNull()) {
        p.setPen(QColor(154, 167, 189));
        p.drawText(rect(), Qt::AlignCenter,
                   "Load a strip or sprite-sheet image to preview cut grid overlay");
        return;
    }

    const QRectF dst(8.0, 8.0, image_.width() * zoom_, image_.height() * zoom_);
    p.setRenderHint(QPainter::SmoothPixmapTransform, zoom_ < 2.0);
    p.drawImage(dst, image_);

    QFont badge_font = p.font();
    badge_font.setPointSize(8);
    badge_font.setBold(true);
    p.setFont(badge_font);

    for (const auto& r : rects_) {
        const QRectF box(8.0 + r.x * zoom_, 8.0 + r.y * zoom_, r.w * zoom_, r.h * zoom_);
        QPen pen(r.partial ? QColor(245, 176, 65) : QColor(72, 209, 204));
        pen.setWidth(2);
        pen.setStyle(r.partial ? Qt::DashLine : Qt::SolidLine);
        p.setPen(pen);
        p.setBrush(Qt::NoBrush);
        p.drawRect(box);

        if (box.width() >= 28 && box.height() >= 18) {
            const QRectF tag(box.left() + 2, box.top() + 2, 30, 15);
            p.fillRect(tag, QColor(0, 0, 0, 170));
            p.setPen(Qt::white);
            p.drawText(tag, Qt::AlignCenter, QString("#%1").arg(r.index));
        }
    }
}

// ---------------------------------------------------------------------------
// ImageCutterPanel
// ---------------------------------------------------------------------------

ImageCutterPanel::ImageCutterPanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(6, 6, 6, 6);
    root->setSpacing(6);

    // Top bar: source image + output dir + Cut / Cancel
    auto* top = new QHBoxLayout();
    auto* open_btn = new QPushButton("Open Sheet Image…", this);
    source_edit_ = new QLineEdit(this);
    source_edit_->setPlaceholderText("Path to strip or grid sheet image (.png, .jpg, .webp)…");
    auto* load_btn = new QPushButton("Load", this);
    top->addWidget(open_btn);
    top->addWidget(source_edit_, 1);
    top->addWidget(load_btn);
    root->addLayout(top);

    auto* splitter = new QSplitter(Qt::Horizontal, this);

    // Left controls pane
    auto* left_box = new QGroupBox("Sheet Cut Settings", splitter);
    auto* left_v = new QVBoxLayout(left_box);
    auto* form = new QFormLayout();

    arrangement_combo_ = new QComboBox(left_box);
    arrangement_combo_->addItem("Grid (Row-major)", static_cast<int>(SheetArrangement::Grid));
    arrangement_combo_->addItem("Vertical Strip", static_cast<int>(SheetArrangement::Vertical));
    arrangement_combo_->addItem("Horizontal Strip", static_cast<int>(SheetArrangement::Horizontal));
    form->addRow("Arrangement", arrangement_combo_);

    auto make_spin = [&](int lo, int hi, int val) {
        auto* sp = new QSpinBox(left_box);
        sp->setRange(lo, hi);
        sp->setValue(val);
        sp->setSuffix(" px");
        return sp;
    };

    frame_w_spin_ = make_spin(1, 16384, 256);
    frame_h_spin_ = make_spin(1, 16384, 256);
    offset_x_spin_ = make_spin(0, 16384, 0);
    offset_y_spin_ = make_spin(0, 16384, 0);
    spacing_x_spin_ = make_spin(0, 4096, 0);
    spacing_y_spin_ = make_spin(0, 4096, 0);
    partial_check_ = new QCheckBox("Include partial edge frames", left_box);

    form->addRow("Frame width", frame_w_spin_);
    form->addRow("Frame height", frame_h_spin_);
    form->addRow("Offset X", offset_x_spin_);
    form->addRow("Offset Y", offset_y_spin_);
    form->addRow("Spacing X", spacing_x_spin_);
    form->addRow("Spacing Y", spacing_y_spin_);
    form->addRow("", partial_check_);

    auto* out_row = new QHBoxLayout();
    out_dir_edit_ = new QLineEdit(left_box);
    out_dir_edit_->setPlaceholderText("Default: $ROGUE_PLAY_DATA/extract/<stem>_sheet");
    auto* out_browse = new QPushButton("Browse…", left_box);
    out_row->addWidget(out_dir_edit_, 1);
    out_row->addWidget(out_browse);
    form->addRow("Output folder", out_row);

    left_v->addLayout(form);

    summary_label_ = new QLabel("No image loaded.", left_box);
    summary_label_->setWordWrap(true);
    left_v->addWidget(summary_label_);

    auto* run_row = new QHBoxLayout();
    cut_btn_ = new QPushButton("Cut Frames", left_box);
    cancel_btn_ = new QPushButton("Cancel", left_box);
    cancel_btn_->setEnabled(false);
    run_row->addWidget(cut_btn_, 1);
    run_row->addWidget(cancel_btn_);
    left_v->addLayout(run_row);

    progress_bar_ = new QProgressBar(left_box);
    progress_bar_->setRange(0, 100);
    progress_bar_->setValue(0);
    left_v->addWidget(progress_bar_);
    left_v->addStretch(1);

    splitter->addWidget(left_box);

    // Right overlay canvas + zoom toolbar
    auto* right_w = new QWidget(splitter);
    auto* right_v = new QVBoxLayout(right_w);
    right_v->setContentsMargins(0, 0, 0, 0);

    auto* zoom_bar = new QHBoxLayout();
    auto* fit_btn = new QPushButton("Fit", right_w);
    auto* one_btn = new QPushButton("1:1", right_w);
    auto* zout_btn = new QPushButton("Zoom -", right_w);
    auto* zin_btn = new QPushButton("Zoom +", right_w);
    zoom_label_ = new QLabel("Fit", right_w);
    zoom_bar->addWidget(fit_btn);
    zoom_bar->addWidget(one_btn);
    zoom_bar->addWidget(zout_btn);
    zoom_bar->addWidget(zin_btn);
    zoom_bar->addStretch(1);
    zoom_bar->addWidget(zoom_label_);
    right_v->addLayout(zoom_bar);

    scroll_area_ = new QScrollArea(right_w);
    scroll_area_->setWidgetResizable(false);
    canvas_ = new SheetOverlayCanvas(scroll_area_);
    scroll_area_->setWidget(canvas_);
    right_v->addWidget(scroll_area_, 1);

    splitter->addWidget(right_w);
    splitter->setStretchFactor(0, 3);
    splitter->setStretchFactor(1, 7);
    root->addWidget(splitter, 1);

    cut_timer_ = new QTimer(this);
    cut_timer_->setInterval(10);
    connect(cut_timer_, &QTimer::timeout, this, &ImageCutterPanel::on_cut_step);

    connect(open_btn, &QPushButton::clicked, this, &ImageCutterPanel::on_browse_image);
    connect(load_btn, &QPushButton::clicked, this, [this]() { load_image_file(source_edit_->text()); });
    connect(source_edit_, &QLineEdit::returnPressed, this, [this]() { load_image_file(source_edit_->text()); });
    connect(out_browse, &QPushButton::clicked, this, &ImageCutterPanel::on_browse_out_dir);
    connect(out_dir_edit_, &QLineEdit::textChanged, this, &ImageCutterPanel::on_params_changed);

    connect(arrangement_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ImageCutterPanel::on_params_changed);
    connect(frame_w_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(frame_h_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(offset_x_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(offset_y_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(spacing_x_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(spacing_y_spin_, qOverload<int>(&QSpinBox::valueChanged), this, &ImageCutterPanel::on_params_changed);
    connect(partial_check_, &QCheckBox::toggled, this, &ImageCutterPanel::on_params_changed);

    connect(fit_btn, &QPushButton::clicked, this, [this]() {
        canvas_->set_fit_mode(true, scroll_area_->viewport()->size());
        zoom_label_->setText("Fit");
    });
    connect(one_btn, &QPushButton::clicked, this, [this]() {
        canvas_->set_zoom(1.0);
        zoom_label_->setText("100%");
    });
    connect(zout_btn, &QPushButton::clicked, this, [this]() {
        canvas_->set_zoom(canvas_->zoom() / 1.25);
        zoom_label_->setText(QString("%1%").arg(static_cast<int>(canvas_->zoom() * 100.0)));
    });
    connect(zin_btn, &QPushButton::clicked, this, [this]() {
        canvas_->set_zoom(canvas_->zoom() * 1.25);
        zoom_label_->setText(QString("%1%").arg(static_cast<int>(canvas_->zoom() * 100.0)));
    });

    connect(cut_btn_, &QPushButton::clicked, this, &ImageCutterPanel::start_cut_now);
    connect(cancel_btn_, &QPushButton::clicked, this, &ImageCutterPanel::cancel_cut);

    refresh_overlay();
}

ImageCutterConfig ImageCutterPanel::config() const {
    return config_;
}

void ImageCutterPanel::set_config(const ImageCutterConfig& raw_cfg) {
    ImageCutterConfig cfg = raw_cfg;
    cfg.sanitize();
    config_ = cfg;

    updating_ui_ = true;
    source_edit_->setText(QString::fromStdString(cfg.source_path));
    out_dir_edit_->setText(QString::fromStdString(cfg.out_dir));
    const int idx = arrangement_combo_->findData(static_cast<int>(cfg.arrangement));
    if (idx >= 0) arrangement_combo_->setCurrentIndex(idx);
    frame_w_spin_->setValue(cfg.frame_w);
    frame_h_spin_->setValue(cfg.frame_h);
    offset_x_spin_->setValue(cfg.offset_x);
    offset_y_spin_->setValue(cfg.offset_y);
    spacing_x_spin_->setValue(cfg.spacing_x);
    spacing_y_spin_->setValue(cfg.spacing_y);
    partial_check_->setChecked(cfg.include_partial);
    updating_ui_ = false;

    if (!cfg.source_path.empty()) {
        load_image_file(QString::fromStdString(cfg.source_path));
    } else {
        refresh_overlay();
    }
}

bool ImageCutterPanel::load_image_file(const QString& path) {
    const QString clean = path.trimmed();
    if (clean.isEmpty()) return false;
    QImage img(clean);
    if (img.isNull()) {
        summary_label_->setText("Failed to load image: " + clean);
        emit status_message("Image Sheet: failed to load " + clean);
        return false;
    }
    source_image_ = img;
    config_.source_path = clean.toStdString();
    updating_ui_ = true;
    source_edit_->setText(clean);
    updating_ui_ = false;
    canvas_->set_image(source_image_);
    canvas_->set_fit_mode(true, scroll_area_->viewport()->size());
    zoom_label_->setText("Fit");
    refresh_overlay();
    emit config_changed();
    return true;
}

void ImageCutterPanel::resizeEvent(QResizeEvent* event) {
    QWidget::resizeEvent(event);
    if (canvas_ && canvas_->fit_mode()) {
        canvas_->set_fit_mode(true, scroll_area_->viewport()->size());
    }
}

void ImageCutterPanel::on_browse_image() {
    const QString file = QFileDialog::getOpenFileName(
        this, "Open Strip / Grid Sheet Image", source_edit_->text(),
        "Images (*.png *.jpg *.jpeg *.bmp *.webp);;All Files (*)");
    if (!file.isEmpty()) load_image_file(file);
}

void ImageCutterPanel::on_browse_out_dir() {
    const QString dir = QFileDialog::getExistingDirectory(
        this, "Select Output Folder for Cut Frames", out_dir_edit_->text());
    if (!dir.isEmpty()) out_dir_edit_->setText(dir);
}

void ImageCutterPanel::on_params_changed() {
    if (updating_ui_) return;
    config_.out_dir = out_dir_edit_->text().trimmed().toStdString();
    config_.arrangement =
        static_cast<SheetArrangement>(arrangement_combo_->currentData().toInt());
    config_.frame_w = frame_w_spin_->value();
    config_.frame_h = frame_h_spin_->value();
    config_.offset_x = offset_x_spin_->value();
    config_.offset_y = offset_y_spin_->value();
    config_.spacing_x = spacing_x_spin_->value();
    config_.spacing_y = spacing_y_spin_->value();
    config_.include_partial = partial_check_->isChecked();
    config_.sanitize();
    refresh_overlay();
    emit config_changed();
}

std::string ImageCutterPanel::resolve_target_out_dir() const {
    if (!config_.out_dir.empty()) return config_.out_dir;
    const std::string stem = stem_from_path(config_.source_path);
    const std::string base = default_out_root_.empty() ? "extract" : default_out_root_;
    return (std::filesystem::path(base) / ((stem.empty() ? "sheet" : stem) + "_sheet")).string();
}

void ImageCutterPanel::refresh_overlay() {
    if (source_image_.isNull()) {
        planned_rects_.clear();
        canvas_->set_rects({});
        cut_btn_->setEnabled(false);
        return;
    }
    planned_rects_ =
        compute_sheet_cut_rects(source_image_.width(), source_image_.height(), config_);
    canvas_->set_rects(planned_rects_);

    const std::string target_out = resolve_target_out_dir();
    const std::string err = validate_extract_output_dir(target_out, config_.source_path);
    if (!err.empty()) {
        summary_label_->setText("Output blocked: " + QString::fromStdString(err));
        cut_btn_->setEnabled(false);
        return;
    }

    int partial_count = 0;
    for (const auto& r : planned_rects_) {
        if (r.partial) ++partial_count;
    }
    summary_label_->setText(
        QString("Sheet %1×%2 · %3 frame(s)%4 · Output: %5")
            .arg(source_image_.width())
            .arg(source_image_.height())
            .arg(planned_rects_.size())
            .arg(partial_count > 0 ? QString(" (%1 partial)").arg(partial_count) : QString(),
                 QString::fromStdString(target_out)));
    cut_btn_->setEnabled(!running_ && !planned_rects_.empty());
}

void ImageCutterPanel::start_cut_now() {
    if (running_ || source_image_.isNull() || planned_rects_.empty()) return;
    active_out_dir_ = resolve_target_out_dir();
    const std::string err = validate_extract_output_dir(active_out_dir_, config_.source_path);
    if (!err.empty()) {
        emit status_message("Image Sheet output refused: " + QString::fromStdString(err));
        return;
    }
    std::error_code ec;
    std::filesystem::create_directories(std::filesystem::path(active_out_dir_), ec);
    if (ec) {
        emit status_message("Image Sheet failed to create output folder.");
        return;
    }

    running_ = true;
    cut_cursor_ = 0;
    produced_items_.clear();
    produced_items_.reserve(planned_rects_.size());
    progress_bar_->setValue(0);
    cut_btn_->setEnabled(false);
    cancel_btn_->setEnabled(true);
    cut_timer_->start();
}

void ImageCutterPanel::cancel_cut() {
    if (!running_) return;
    finish_cut(true);
}

void ImageCutterPanel::on_cut_step() {
    if (!running_) return;
    namespace fs = std::filesystem;
    constexpr size_t kChunk = 8;
    const size_t end = std::min(planned_rects_.size(), cut_cursor_ + kChunk);
    const double now_s = static_cast<double>(std::time(nullptr));

    for (size_t i = cut_cursor_; i < end; ++i) {
        const auto& r = planned_rects_[i];
        const QImage crop = source_image_.copy(r.x, r.y, r.w, r.h);
        const fs::path out_file = fs::path(active_out_dir_) / r.filename;
        if (crop.save(QString::fromStdString(out_file.string()), "PNG")) {
            std::error_code ec;
            GalleryItem item;
            item.id = r.filename;
            item.index = r.index - 1;
            item.name = r.filename;
            item.path = out_file.string();
            item.kind = "image";
            item.mode = "sheet_cut";
            item.mtime = now_s;
            if (fs::exists(out_file, ec) && !ec) {
                item.size_bytes = static_cast<int64_t>(fs::file_size(out_file, ec));
            }
            produced_items_.push_back(std::move(item));
        }
    }
    cut_cursor_ = end;
    const int pct = static_cast<int>((cut_cursor_ * 100) / std::max<size_t>(1, planned_rects_.size()));
    progress_bar_->setValue(pct);
    if (cut_cursor_ >= planned_rects_.size()) {
        finish_cut(false);
    }
}

void ImageCutterPanel::finish_cut(bool cancelled) {
    cut_timer_->stop();
    running_ = false;
    cancel_btn_->setEnabled(false);
    cut_btn_->setEnabled(!planned_rects_.empty());

    if (cancelled) {
        summary_label_->setText(
            QString("Cancelled after %1 / %2 frame(s).").arg(produced_items_.size()).arg(planned_rects_.size()));
        emit status_message(summary_label_->text());
    } else {
        progress_bar_->setValue(100);
        summary_label_->setText(
            QString("Cut %1 frame(s) into %2").arg(produced_items_.size()).arg(QString::fromStdString(active_out_dir_)));
        emit status_message(summary_label_->text());
    }
    if (!produced_items_.empty()) {
        emit cut_completed(produced_items_);
    }
}

}  // namespace rp::dashboard::extract
