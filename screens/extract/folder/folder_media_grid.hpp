#pragma once

#include "folder_thumb_cache.hpp"

#include <QWidget>

#include <atomic>
#include <string>
#include <thread>
#include <vector>

class QLabel;
class QListWidget;

namespace rp::dashboard::extract {

// Thumbnail gallery of all videos in the opened episode folder (parity rows 3, 4, 5, 6):
// - 120 px thumbnails in a responsive wrapping grid (up to 12 cols), elided labels + tooltips
// - Natural sort + "[extracted]" coloured border when `<out>/<stem>` has files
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

    int video_count() const { return static_cast<int>(entries_.size()); }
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
    static QPixmap build_tile_pixmap(const QImage& src, bool extracted);

    std::vector<FolderVideoEntry> entries_;
    std::string thumb_cache_dir_;
    int cached_count_{0};

    QLabel* header_label_{nullptr};
    QLabel* thumb_status_label_{nullptr};
    QListWidget* grid_{nullptr};

    std::atomic<uint64_t> generation_{0};
    std::thread worker_;
};

}  // namespace rp::dashboard::extract
