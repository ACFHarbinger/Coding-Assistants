#include "folder_media_grid.hpp"

#include <QColor>
#include <QFontMetrics>
#include <QHBoxLayout>
#include <QIcon>
#include <QImage>
#include <QLabel>
#include <QListWidget>
#include <QMenu>
#include <QMetaObject>
#include <QPainter>
#include <QPen>
#include <QPixmap>
#include <QProcess>
#include <QVBoxLayout>

#include <algorithm>
#include <filesystem>

namespace rp::dashboard::extract {

namespace {

constexpr int kThumbW = 120;
constexpr int kThumbH = 68;

bool generate_video_thumb_jpeg(const std::string& video_path,
                               const std::string& out_jpg) {
    namespace fs = std::filesystem;
    std::error_code ec;
    fs::create_directories(fs::path(out_jpg).parent_path(), ec);
    const std::string tmp_jpg = out_jpg + ".tmp.jpg";

    auto run_ffmpeg = [&](const QString& ss_sec) -> bool {
        QProcess proc;
        QStringList args = {
            "-nostdin", "-hide_banner", "-loglevel", "error",
            "-ss", ss_sec,
            "-i", QString::fromStdString(video_path),
            "-frames:v", "1",
            "-vf", "scale=240:-2:flags=fast_bilinear",
            "-q:v", "5",
            "-y", QString::fromStdString(tmp_jpg),
        };
        proc.start("ffmpeg", args);
        if (!proc.waitForFinished(12000)) {
            proc.kill();
            proc.waitForFinished(1000);
            return false;
        }
        return proc.exitCode() == 0 && fs::exists(tmp_jpg, ec) && !ec &&
               fs::file_size(tmp_jpg, ec) > 0;
    };

    bool ok = run_ffmpeg("3");
    if (!ok) ok = run_ffmpeg("0");
    if (!ok) {
        fs::remove(tmp_jpg, ec);
        return false;
    }
    fs::rename(tmp_jpg, out_jpg, ec);
    if (ec) {
        fs::copy_file(tmp_jpg, out_jpg, fs::copy_options::overwrite_existing, ec);
        fs::remove(tmp_jpg, ec);
    }
    return fs::exists(out_jpg, ec) && !ec;
}

}  // namespace

FolderMediaGridWidget::FolderMediaGridWidget(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(4, 2, 4, 2);
    root->setSpacing(3);

    auto* hdr = new QHBoxLayout();
    header_label_ = new QLabel("Available Media", this);
    header_label_->setStyleSheet("font-weight: 600;");
    thumb_status_label_ = new QLabel(this);
    thumb_status_label_->setStyleSheet("color: #9aa7bd;");
    hdr->addWidget(header_label_);
    hdr->addStretch(1);
    hdr->addWidget(thumb_status_label_);
    root->addLayout(hdr);

    grid_ = new QListWidget(this);
    grid_->setViewMode(QListView::IconMode);
    grid_->setResizeMode(QListView::Adjust);
    grid_->setMovement(QListView::Static);
    grid_->setWrapping(true);
    grid_->setUniformItemSizes(true);
    grid_->setIconSize(QSize(kThumbW, kThumbH));
    grid_->setGridSize(QSize(134, 108));
    grid_->setSpacing(4);
    grid_->setFixedHeight(124);
    grid_->setContextMenuPolicy(Qt::CustomContextMenu);
    root->addWidget(grid_);

    connect(grid_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
        if (!item) return;
        const QString path = item->data(Qt::UserRole).toString();
        if (!path.isEmpty()) emit open_video_requested(path);
    });

    connect(grid_, &QListWidget::customContextMenuRequested, this, [this](const QPoint& pos) {
        auto* item = grid_->itemAt(pos);
        if (!item) return;
        const QString path = item->data(Qt::UserRole).toString();
        if (path.isEmpty()) return;
        QMenu menu(this);
        auto* act_open = menu.addAction("Open Video");
        auto* act_close = menu.addAction("Close Video Tab");
        menu.addSeparator();
        auto* act_ext = menu.addAction("Open in External Player");
        QAction* chosen = menu.exec(grid_->viewport()->mapToGlobal(pos));
        if (chosen == act_open) {
            emit open_video_requested(path);
        } else if (chosen == act_close) {
            emit close_video_requested(path);
        } else if (chosen == act_ext) {
            emit open_external_requested(path);
        }
    });
}

FolderMediaGridWidget::~FolderMediaGridWidget() {
    stop_worker();
}

void FolderMediaGridWidget::stop_worker() {
    generation_.fetch_add(1);
    if (worker_.joinable()) {
        worker_.join();
    }
}

QPixmap FolderMediaGridWidget::build_tile_pixmap(const QImage& src, bool extracted) {
    QPixmap pm(kThumbW, kThumbH);
    pm.fill(QColor(24, 22, 26));
    QPainter p(&pm);
    p.setRenderHint(QPainter::SmoothPixmapTransform, true);
    if (!src.isNull()) {
        const QImage scaled =
            src.scaled(kThumbW, kThumbH, Qt::KeepAspectRatio, Qt::SmoothTransformation);
        const int x = (kThumbW - scaled.width()) / 2;
        const int y = (kThumbH - scaled.height()) / 2;
        p.drawImage(x, y, scaled);
    } else {
        p.setPen(QColor(130, 140, 158));
        p.drawText(pm.rect(), Qt::AlignCenter, "VIDEO");
    }
    if (extracted) {
        QPen pen(QColor(46, 204, 113));
        pen.setWidth(3);
        p.setPen(pen);
        p.drawRect(1, 1, kThumbW - 3, kThumbH - 3);
    } else {
        p.setPen(QColor(72, 64, 76));
        p.drawRect(0, 0, kThumbW - 1, kThumbH - 1);
    }
    return pm;
}

void FolderMediaGridWidget::set_folder(const std::string& folder_path,
                                       const std::string& out_root,
                                       const std::string& thumb_cache_dir) {
    stop_worker();
    const uint64_t gen = generation_.fetch_add(1) + 1;

    thumb_cache_dir_ = thumb_cache_dir;
    entries_ = scan_folder_videos(folder_path, out_root, thumb_cache_dir);
    cached_count_ = 0;
    grid_->clear();

    if (entries_.empty()) {
        header_label_->setText("Available Media (0 videos)");
        thumb_status_label_->clear();
        hide();
        return;
    }

    const QPixmap placeholder_normal = build_tile_pixmap(QImage(), false);
    const QPixmap placeholder_extracted = build_tile_pixmap(QImage(), true);
    const QFontMetrics fm(grid_->font());

    std::vector<FolderVideoEntry> pending;
    namespace fs = std::filesystem;
    std::error_code ec;

    for (size_t i = 0; i < entries_.size(); ++i) {
        const auto& e = entries_[i];
        const QString full_name = QString::fromStdString(e.filename);
        const QString elided = fm.elidedText(
            (e.extracted ? "[✓] " : "") + full_name, Qt::ElideMiddle, 124);

        QPixmap tile = e.extracted ? placeholder_extracted : placeholder_normal;
        bool has_cached = false;
        if (!e.thumb_cache_path.empty() && fs::exists(e.thumb_cache_path, ec) && !ec) {
            QImage img(QString::fromStdString(e.thumb_cache_path));
            if (!img.isNull()) {
                tile = build_tile_pixmap(img, e.extracted);
                has_cached = true;
                ++cached_count_;
            }
        }
        if (!has_cached && !e.thumb_cache_path.empty()) {
            pending.push_back(e);
        }

        auto* lw = new QListWidgetItem(QIcon(tile), elided, grid_);
        lw->setData(Qt::UserRole, QString::fromStdString(e.path));
        lw->setToolTip(QString::fromStdString(
            e.extracted ? (e.path + "\n(Already extracted)") : e.path));
    }

    header_label_->setText(QString("Available Media (%1 video%2 — click to open)")
                               .arg(entries_.size())
                               .arg(entries_.size() == 1 ? "" : "s"));
    thumb_status_label_->setText(
        QString("Thumbnails: %1/%2 cached").arg(cached_count_).arg(entries_.size()));
    show();

    if (!pending.empty()) {
        start_thumb_worker(std::move(pending), gen);
    }
}

void FolderMediaGridWidget::clear_folder() {
    stop_worker();
    entries_.clear();
    cached_count_ = 0;
    grid_->clear();
    hide();
}

void FolderMediaGridWidget::start_thumb_worker(std::vector<FolderVideoEntry> jobs, uint64_t gen) {
    // Cap initial background thumbnail pass to 48 videos so giant 300+ dirs stay snappy
    // while still caching real thumbnails off the UI thread.
    if (jobs.size() > 48) jobs.resize(48);

    // Map path -> grid index for fast UI update
    std::vector<std::pair<int, FolderVideoEntry>> indexed;
    indexed.reserve(jobs.size());
    for (const auto& j : jobs) {
        for (size_t i = 0; i < entries_.size(); ++i) {
            if (entries_[i].path == j.path) {
                indexed.emplace_back(static_cast<int>(i), j);
                break;
            }
        }
    }

    worker_ = std::thread([this, indexed = std::move(indexed), gen]() {
        for (const auto& [idx, entry] : indexed) {
            if (generation_.load() != gen) return;
            if (generate_video_thumb_jpeg(entry.path, entry.thumb_cache_path)) {
                if (generation_.load() != gen) return;
                const QString qthumb = QString::fromStdString(entry.thumb_cache_path);
                QMetaObject::invokeMethod(
                    this,
                    [this, idx, qthumb, gen]() { apply_thumb_for_index(idx, qthumb, gen); },
                    Qt::QueuedConnection);
            }
        }
    });
}

void FolderMediaGridWidget::apply_thumb_for_index(int index, const QString& thumb_path, uint64_t gen) {
    if (generation_.load() != gen) return;
    if (index < 0 || index >= grid_->count() || static_cast<size_t>(index) >= entries_.size()) return;
    QImage img(thumb_path);
    if (img.isNull()) return;
    const bool extracted = entries_[static_cast<size_t>(index)].extracted;
    grid_->item(index)->setIcon(QIcon(build_tile_pixmap(img, extracted)));
    ++cached_count_;
    thumb_status_label_->setText(
        QString("Thumbnails: %1/%2 cached").arg(cached_count_).arg(entries_.size()));
}

}  // namespace rp::dashboard::extract
