#pragma once

#include "image_cutter_model.hpp"
#include "screens/extract/gallery/gallery_model.hpp"

#include <QImage>
#include <QWidget>

#include <string>
#include <vector>

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QProgressBar;
class QPushButton;
class QScrollArea;
class QSpinBox;
class QTimer;

namespace rp::dashboard::extract {

// Interactive QPainter canvas showing the loaded sheet image + numbered cut grid overlay.
class SheetOverlayCanvas : public QWidget {
    Q_OBJECT

  public:
    explicit SheetOverlayCanvas(QWidget* parent = nullptr);

    void set_image(const QImage& image);
    void set_rects(const std::vector<SheetCutRect>& rects);
    void set_fit_mode(bool fit, const QSize& viewport_size = QSize());
    void set_zoom(double zoom);
    double zoom() const { return zoom_; }
    bool fit_mode() const { return fit_mode_; }

  protected:
    void paintEvent(QPaintEvent* event) override;

  private:
    void update_canvas_size(const QSize& viewport_size = QSize());

    QImage image_;
    std::vector<SheetCutRect> rects_;
    double zoom_{1.0};
    bool fit_mode_{true};
    QSize last_viewport_;
};

// Native Image Sheet Cutter sub-tab (parity row 115):
// Load a strip / grid image, Vertical / Horizontal / Grid arrangement, frame W/H,
// offset X/Y, spacing X/Y, include partial, Fit / 1:1 / Zoom overlay canvas,
// exports `{stem}_f{NNN}.png` with live progress bar + Cancel, persisted config.
class ImageCutterPanel : public QWidget {
    Q_OBJECT

  public:
    explicit ImageCutterPanel(QWidget* parent = nullptr);

    ImageCutterConfig config() const;
    void set_config(const ImageCutterConfig& cfg);
    void set_default_out_root(const std::string& root) { default_out_root_ = root; }

    bool load_image_file(const QString& path);
    void start_cut_now();
    void cancel_cut();
    bool is_running() const { return running_; }
    size_t planned_rect_count() const { return planned_rects_.size(); }

  signals:
    void config_changed();
    void cut_completed(const std::vector<rp::dashboard::extract::GalleryItem>& items);
    void status_message(const QString& msg);

  protected:
    void resizeEvent(QResizeEvent* event) override;

  private slots:
    void on_browse_image();
    void on_browse_out_dir();
    void on_params_changed();
    void on_cut_step();

  private:
    void refresh_overlay();
    std::string resolve_target_out_dir() const;
    void finish_cut(bool cancelled);

    ImageCutterConfig config_;
    std::string default_out_root_;
    QImage source_image_;
    std::vector<SheetCutRect> planned_rects_;

    QLineEdit* source_edit_{nullptr};
    QLineEdit* out_dir_edit_{nullptr};
    QComboBox* arrangement_combo_{nullptr};
    QSpinBox* frame_w_spin_{nullptr};
    QSpinBox* frame_h_spin_{nullptr};
    QSpinBox* offset_x_spin_{nullptr};
    QSpinBox* offset_y_spin_{nullptr};
    QSpinBox* spacing_x_spin_{nullptr};
    QSpinBox* spacing_y_spin_{nullptr};
    QCheckBox* partial_check_{nullptr};
    QLabel* summary_label_{nullptr};
    QLabel* zoom_label_{nullptr};
    QPushButton* cut_btn_{nullptr};
    QPushButton* cancel_btn_{nullptr};
    QProgressBar* progress_bar_{nullptr};
    QScrollArea* scroll_area_{nullptr};
    SheetOverlayCanvas* canvas_{nullptr};

    QTimer* cut_timer_{nullptr};
    bool running_{false};
    size_t cut_cursor_{0};
    std::string active_out_dir_;
    std::vector<GalleryItem> produced_items_;
    bool updating_ui_{false};
};

}  // namespace rp::dashboard::extract
