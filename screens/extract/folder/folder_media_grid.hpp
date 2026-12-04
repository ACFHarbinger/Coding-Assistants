#pragma once

#include "folder_thumb_cache.hpp"

#include <QWidget>

#include <atomic>
#include <string>
#include <thread>
#include <vector>

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;

namespace rp::dashboard::extract {

// Thumbnail gallery of all videos in the opened episode folder (parity rows 3, 4, 5, 6; Lane 31):
// - Resizable responsive wrapping grid (no fixed height cap — lives inside Extract's vertical QSplitter)
// - Selectable thumbnail width (120 / 160 / 200 px), inline filename filter, Extracted-only toggle
// - Natural sort + "[extracted]" green border + active-video accent highlight
// - Off-UI-thread JPEG thumbnail generation & disk cache under `$ROGUE_PLAY_DATA/extract/_thumbs/`
// - Click opens video in tab; right-click Open / Close / Open External.
class FolderMediaGridWidget : public QWidget {
    Q_OBJECT

  public:
    explicit FolderMediaGridWidget(QWidget* parent = nullptr);
    ~FolderMediaGridWidget() override;

    void set_folder(const std::string& folder_path,
                    const std::string& out_root,
                    const std::string& thumb_cache_dir);
    void clear_folder();

    void set_active_video_path(const QString& path);
    void set_thumbnail_width(int width_px);
    int thumbnail_width() const { return thumb_w_; }
    void set_filter_text(const QString& text);
    void set_extracted_only(bool enabled);

    int video_count() const { return static_cast<int>(entries_.size()); }
    int visible_video_count() const;
    int cached_thumb_count() const { return cached_count_; }
    const std::vector<FolderVideoEntry>& entries() const { return entries_; }
    QListWidget* list_widget() const { return grid_; }

  signals:
    void open_video_requested(const QString& path);
    void close_video_requested(const QString& path);
    void open_external_requested(const QString& path);

  private:
    void stop_worker();
    void start_thumb_worker(std::vector<FolderVideoEntry> jobs, uint64_t gen);
    void apply_thumb_for_index(int index, const QString& thumb_path, uint64_t gen);
    void apply_filter();
    void refresh_item_pixmap(int index);
    static QPixmap build_tile_pixmap(const QImage& src, int w, int h, bool extracted, bool active);

    std::vector<FolderVideoEntry> entries_;
    std::string thumb_cache_dir_;
    QString active_video_path_;
    int thumb_w_{120};
    int cached_count_{0};

    QLabel* header_label_{nullptr};
    QLineEdit* filter_edit_{nullptr};
    QCheckBox* extracted_only_chk_{nullptr};
    QComboBox* size_combo_{nullptr};
    QLabel* thumb_status_label_{nullptr};
    QListWidget* grid_{nullptr};

    std::atomic<uint64_t> generation_{0};
    std::thread worker_;
};

}  // namespace rp::dashboard::extract
