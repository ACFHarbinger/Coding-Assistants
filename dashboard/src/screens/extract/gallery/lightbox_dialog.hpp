#pragma once

#include "gallery_model.hpp"

#include <QDialog>
#include <QPixmap>

class QLabel;
class QMovie;
class QScrollArea;

namespace rp::dashboard::extract {

class LightboxDialog : public QDialog {
    Q_OBJECT

  public:
    explicit LightboxDialog(QWidget* parent = nullptr);

    void open_items(const std::vector<GalleryItem>& items, size_t start_index);
    const LightboxState& state() const { return state_; }
    bool is_independent_window() const {
      return windowFlags().testFlag(Qt::Window) && windowModality() == Qt::NonModal;
    }

  signals:
    void jump_to_source_time_requested(int64_t t_ms);
    void delete_item_requested(const QString& path);

  protected:
    void keyPressEvent(QKeyEvent* event) override;
    void resizeEvent(QResizeEvent* event) override;
    void wheelEvent(QWheelEvent* event) override;
    void apply_fullscreen_state();

  private:
    void load_current();
    void render_pixmap();
    void copy_current_image();
    void copy_current_path();

    std::vector<GalleryItem> items_;
    LightboxState state_;
    QPixmap source_pixmap_;
    QMovie* movie_{nullptr};

    QScrollArea* scroll_area_{nullptr};
    QLabel* image_label_{nullptr};
    QLabel* info_label_{nullptr};
};

}  // namespace rp::dashboard::extract
