#include "frame_picker_dialog.hpp"

#include "screens/extract/options/options_model.hpp"

#include <QByteArray>
#include <QHBoxLayout>
#include <QImage>
#include <QLabel>
#include <QMetaObject>
#include <QPixmap>
#include <QProcess>
#include <QPushButton>
#include <QSlider>
#include <QSpinBox>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::extract {

namespace {

constexpr int kPreviewWidth = 380;
constexpr int kPreviewHeight = 214;
constexpr int kDebounceMs = 180;

}  // namespace

FramePickerDialog::FramePickerDialog(const QString& video_path,
                                     int64_t duration_ms,
                                     double fps,
                                     int64_t initial_t_ms,
                                     QWidget* parent)
    : QDialog(parent),
      video_path_(video_path),
      duration_ms_(std::max<int64_t>(0, duration_ms)),
      fps_((fps > 0.1) ? fps : 24.0) {
    setWindowTitle("Snapshot Frame Picker");
    setMinimumWidth(440);

    total_frames_ = std::max(
        1, static_cast<int>(std::llround((static_cast<double>(duration_ms_) * fps_) / 1000.0)));
    const int init_idx = std::clamp(
        static_cast<int>(std::llround((static_cast<double>(std::max<int64_t>(0, initial_t_ms)) * fps_) / 1000.0)),
        0, total_frames_ - 1);

    auto* root = new QVBoxLayout(this);
    root->setSpacing(8);

    preview_label_ = new QLabel("Rendering frame preview…", this);
    preview_label_->setAlignment(Qt::AlignCenter);
    preview_label_->setFixedSize(kPreviewWidth, kPreviewHeight);
    preview_label_->setStyleSheet("background: #141216; border: 1px solid #443c48; color: #9aa7bd;");
    root->addWidget(preview_label_, 0, Qt::AlignHCenter);

    meta_label_ = new QLabel(this);
    meta_label_->setAlignment(Qt::AlignCenter);
    root->addWidget(meta_label_);

    frame_slider_ = new QSlider(Qt::Horizontal, this);
    frame_slider_->setRange(0, total_frames_ - 1);
    frame_slider_->setValue(init_idx);
    root->addWidget(frame_slider_);

    auto* controls = new QHBoxLayout();
    auto* back10 = new QPushButton("-10", this);
    auto* back1 = new QPushButton("-1", this);
    frame_spin_ = new QSpinBox(this);
    frame_spin_->setRange(0, total_frames_ - 1);
    frame_spin_->setValue(init_idx);
    frame_spin_->setPrefix("Frame ");
    auto* fwd1 = new QPushButton("+1", this);
    auto* fwd10 = new QPushButton("+10", this);

    controls->addWidget(back10);
    controls->addWidget(back1);
    controls->addWidget(frame_spin_, 1);
    controls->addWidget(fwd1);
    controls->addWidget(fwd10);
    root->addLayout(controls);

    auto* btn_row = new QHBoxLayout();
    btn_row->addStretch(1);
    auto* cancel_btn = new QPushButton("Cancel", this);
    select_btn_ = new QPushButton("Select Frame", this);
    select_btn_->setDefault(true);
    btn_row->addWidget(cancel_btn);
    btn_row->addWidget(select_btn_);
    root->addLayout(btn_row);

    debounce_timer_ = new QTimer(this);
    debounce_timer_->setSingleShot(true);
    debounce_timer_->setInterval(kDebounceMs);

    connect(frame_slider_, &QSlider::valueChanged, this, [this](int val) {
        if (frame_spin_->value() != val) {
            frame_spin_->blockSignals(true);
            frame_spin_->setValue(val);
            frame_spin_->blockSignals(false);
        }
        update_meta_label();
        schedule_preview();
    });
    connect(frame_spin_, qOverload<int>(&QSpinBox::valueChanged), this, [this](int val) {
        if (frame_slider_->value() != val) {
            frame_slider_->blockSignals(true);
            frame_slider_->setValue(val);
            frame_slider_->blockSignals(false);
        }
        update_meta_label();
        schedule_preview();
    });

    connect(back10, &QPushButton::clicked, this, [this]() { set_frame_index(selected_frame_index() - 10); });
    connect(back1, &QPushButton::clicked, this, [this]() { set_frame_index(selected_frame_index() - 1); });
    connect(fwd1, &QPushButton::clicked, this, [this]() { set_frame_index(selected_frame_index() + 1); });
    connect(fwd10, &QPushButton::clicked, this, [this]() { set_frame_index(selected_frame_index() + 10); });

    connect(cancel_btn, &QPushButton::clicked, this, &QDialog::reject);
    connect(select_btn_, &QPushButton::clicked, this, &QDialog::accept);
    connect(debounce_timer_, &QTimer::timeout, this, &FramePickerDialog::render_preview_now);

    update_meta_label();
    render_preview_now();
}

FramePickerDialog::~FramePickerDialog() {
    stop_worker();
}

void FramePickerDialog::stop_worker() {
    generation_.fetch_add(1);
    if (worker_.joinable()) {
        worker_.join();
    }
}

int FramePickerDialog::selected_frame_index() const {
    return frame_spin_->value();
}

int64_t FramePickerDialog::frame_to_ms(int frame_idx) const {
    const int clamped = std::clamp(frame_idx, 0, total_frames_ - 1);
    return static_cast<int64_t>(std::llround((static_cast<double>(clamped) * 1000.0) / fps_));
}

int64_t FramePickerDialog::selected_time_ms() const {
    return frame_to_ms(selected_frame_index());
}

void FramePickerDialog::set_frame_index(int frame_idx) {
    const int clamped = std::clamp(frame_idx, 0, total_frames_ - 1);
    frame_spin_->setValue(clamped);
}

void FramePickerDialog::update_meta_label() {
    const int idx = selected_frame_index();
    const int64_t ms = frame_to_ms(idx);
    meta_label_->setText(QString("Frame %1 / %2 · %3 (%4 ms · %5 fps)")
                             .arg(idx)
                             .arg(total_frames_ - 1)
                             .arg(QString::fromStdString(format_time_ms(ms)))
                             .arg(ms)
                             .arg(fps_, 0, 'f', 2));
}

void FramePickerDialog::schedule_preview() {
    debounce_timer_->start();
}

void FramePickerDialog::render_preview_now() {
    if (video_path_.isEmpty()) return;
    stop_worker();
    const uint64_t gen = generation_.fetch_add(1) + 1;
    const double sec = static_cast<double>(selected_time_ms()) / 1000.0;
    const QString vpath = video_path_;

    worker_ = std::thread([this, vpath, sec, gen]() {
        QProcess proc;
        QStringList args = {
            "-nostdin", "-hide_banner", "-loglevel", "error",
            "-ss", QString::number(sec, 'f', 3),
            "-i", vpath,
            "-frames:v", "1",
            "-vf", QString("scale=%1:-2:flags=lanczos").arg(kPreviewWidth),
            "-f", "image2pipe",
            "-vcodec", "png",
            "-",
        };
        proc.start("ffmpeg", args);
        if (!proc.waitForFinished(10000)) {
            proc.kill();
            proc.waitForFinished(1000);
            return;
        }
        if (generation_.load() != gen || proc.exitCode() != 0) return;
        const QByteArray bytes = proc.readAllStandardOutput();
        QImage img;
        if (!img.loadFromData(bytes, "PNG") || img.isNull()) return;
        if (generation_.load() != gen) return;

        QMetaObject::invokeMethod(
            this,
            [this, img, gen]() {
                if (generation_.load() != gen) return;
                const QPixmap pm = QPixmap::fromImage(img).scaled(
                    preview_label_->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation);
                preview_label_->setPixmap(pm);
                has_preview_ = true;
            },
            Qt::QueuedConnection);
    });
}

}  // namespace rp::dashboard::extract
