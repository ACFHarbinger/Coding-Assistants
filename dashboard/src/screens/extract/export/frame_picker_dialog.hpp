#pragma once

#include <QDialog>
#include <QString>

#include <atomic>
#include <cstdint>
#include <thread>

class QLabel;
class QPushButton;
class QSlider;
class QSpinBox;
class QTimer;

namespace rp::dashboard::extract {

// Snapshot Frame Picker dialog (parity row 60):
// Slider + spinbox by frame index, -10/-1/+1/+10 nudge, 180 ms debounced 380 px preview,
// Cancel / "Select Frame" buttons returning exact frame-snapped timestamp in ms.
class FramePickerDialog : public QDialog {
    Q_OBJECT

  public:
    FramePickerDialog(const QString& video_path,
                      int64_t duration_ms,
                      double fps,
                      int64_t initial_t_ms,
                      QWidget* parent = nullptr);
    ~FramePickerDialog() override;

    int selected_frame_index() const;
    int64_t selected_time_ms() const;
    bool has_preview_image() const { return has_preview_; }

    void set_frame_index(int frame_idx);

  private:
    void stop_worker();
    void schedule_preview();
    void render_preview_now();
    void update_meta_label();
    int64_t frame_to_ms(int frame_idx) const;

    QString video_path_;
    int64_t duration_ms_{0};
    double fps_{24.0};
    int total_frames_{1};
    bool has_preview_{false};

    QLabel* preview_label_{nullptr};
    QLabel* meta_label_{nullptr};
    QSlider* frame_slider_{nullptr};
    QSpinBox* frame_spin_{nullptr};
    QPushButton* select_btn_{nullptr};
    QTimer* debounce_timer_{nullptr};

    std::atomic<uint64_t> generation_{0};
    std::thread worker_;
};

}  // namespace rp::dashboard::extract
