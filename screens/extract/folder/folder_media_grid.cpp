#include "folder_media_grid.hpp"

#include <QCheckBox>
#include <QColor>
#include <QComboBox>
#include <QFontMetrics>
#include <QHBoxLayout>
#include <QIcon>
#include <QImage>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMenu>
#include <QMetaObject>
#include <QPainter>
#include <QPen>
#include <QPixmap>
#include <QProcess>
#include <QSizePolicy>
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
    setMinimumHeight(140);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(4, 4, 4, 4);
    root->setSpacing(4);

    auto* hdr = new QHBoxLayout();
    hdr->setSpacing(8);
    header_label_ = new QLabel("Available Media", this);
    header_label_->setStyleSheet("font-weight: 600;");
    filter_edit_ = new QLineEdit(this);
    filter_edit_->setPlaceholderText("Filter media…");
    filter_edit_->setClearButtonEnabled(true);
    filter_edit_->setMaximumWidth(200);
    extracted_only_chk_ = new QCheckBox("Extracted only", this);
    size_combo_ = new QComboBox(this);
    size_combo_->addItem("120 px", 120);
    size_combo_->addItem("160 px", 160);
    size_combo_->addItem("200 px", 200);
    size_combo_->setToolTip("Thumbnail size");
    thumb_status_label_ = new QLabel(this);
    thumb_status_label_->setObjectName("mutedLabel");
    hdr->addWidget(header_label_);
    hdr->addWidget(filter_edit_);
    hdr->addWidget(extracted_only_chk_);
    hdr->addWidget(size_combo_);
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
    grid_->setGridSize(QSize(kThumbW + 14, kThumbH + 40));
    grid_->setSpacing(4);
    grid_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    grid_->setContextMenuPolicy(Qt::CustomContextMenu);
    root->addWidget(grid_, 1);

    connect(filter_edit_, &QLineEdit::textChanged, this, [this](const QString&) { apply_filter(); });
    connect(extracted_only_chk_, &QCheckBox::toggled, this, [this](bool) { apply_filter(); });
    connect(size_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int idx) {
        if (idx >= 0) set_thumbnail_width(size_combo_->itemData(idx).toInt());
    });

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

QPixmap FolderMediaGridWidget::build_tile_pixmap(const QImage& src, int w, int h, bool extracted,
                                                 bool active) {
    QPixmap pm(w, h);
    pm.fill(QColor(24, 22, 26));
    QPainter p(&pm);
    p.setRenderHint(QPainter::SmoothPixmapTransform, true);
    if (!src.isNull()) {
        const QImage scaled =
            src.scaled(w, h, Qt::KeepAspectRatio, Qt::SmoothTransformation);
        const int x = (w - scaled.width()) / 2;
        const int y = (h - scaled.height()) / 2;
        p.drawImage(x, y, scaled);
    } else {
        p.setPen(QColor(130, 140, 158));
        p.drawText(pm.rect(), Qt::AlignCenter, "VIDEO");
    }
    if (active) {
        QPen pen(QColor(209, 86, 72));  // Velvet accent highlight for open video
        pen.setWidth(3);
        p.setPen(pen);
        p.drawRect(1, 1, w - 3, h - 3);
    } else if (extracted) {
        QPen pen(QColor(46, 204, 113));
        pen.setWidth(3);
        p.setPen(pen);
        p.drawRect(1, 1, w - 3, h - 3);
    } else {
        p.setPen(QColor(72, 64, 76));
        p.drawRect(0, 0, w - 1, h - 1);
    }
    return pm;
}

void FolderMediaGridWidget::set_active_video_path(const QString& path) {
    if (active_video_path_ == path) return;
    active_video_path_ = path;
    for (int i = 0; i < static_cast<int>(entries_.size()); ++i) {
        refresh_item_pixmap(i);
    }
}

void FolderMediaGridWidget::set_thumbnail_width(int width_px) {
    const int clamped = std::clamp(width_px, 100, 240);
    if (clamped == thumb_w_) return;
    thumb_w_ = clamped;
    const int thumb_h = std::max(56, (thumb_w_ * 9) / 16);
    grid_->setIconSize(QSize(thumb_w_, thumb_h));
    grid_->setGridSize(QSize(thumb_w_ + 16, thumb_h + 40));
    if (size_combo_) {
        const int idx = size_combo_->findData(thumb_w_);
        if (idx >= 0 && size_combo_->currentIndex() != idx) {
            size_combo_->blockSignals(true);
            size_combo_->setCurrentIndex(idx);
            size_combo_->blockSignals(false);
        }
    }
    const QFontMetrics fm(grid_->font());
    for (int i = 0; i < static_cast<int>(entries_.size()); ++i) {
        if (auto* item = grid_->item(i)) {
            const auto& e = entries_[static_cast<size_t>(i)];
            const QString full_name = QString::fromStdString(e.filename);
            item->setText(fm.elidedText((e.extracted ? "[✓] " : "") + full_name, Qt::ElideMiddle,
                                        thumb_w_ + 6));
        }
        refresh_item_pixmap(i);
    }
}

void FolderMediaGridWidget::set_filter_text(const QString& text) {
    if (filter_edit_) filter_edit_->setText(text);
    apply_filter();
}

void FolderMediaGridWidget::set_extracted_only(bool enabled) {
    if (extracted_only_chk_) extracted_only_chk_->setChecked(enabled);
    apply_filter();
}

int FolderMediaGridWidget::visible_video_count() const {
    if (!grid_) return 0;
    int count = 0;
    for (int i = 0; i < grid_->count(); ++i) {
        if (auto* item = grid_->item(i); item && !item->isHidden()) ++count;
    }
    return count;
}

void FolderMediaGridWidget::apply_filter() {
    if (!grid_) return;
    const QString query = filter_edit_ ? filter_edit_->text().trimmed().toLower() : QString();
    const bool ext_only = extracted_only_chk_ && extracted_only_chk_->isChecked();
    for (int i = 0; i < grid_->count() && i < static_cast<int>(entries_.size()); ++i) {
        const auto& e = entries_[static_cast<size_t>(i)];
        bool match = true;
        if (ext_only && !e.extracted) match = false;
        if (match && !query.isEmpty()) {
            const QString fname = QString::fromStdString(e.filename).toLower();
            if (!fname.contains(query)) match = false;
        }
        grid_->item(i)->setHidden(!match);
    }
}

void FolderMediaGridWidget::refresh_item_pixmap(int index) {
    if (index < 0 || index >= static_cast<int>(entries_.size()) || index >= grid_->count()) return;
    const auto& e = entries_[static_cast<size_t>(index)];
    const int thumb_h = std::max(56, (thumb_w_ * 9) / 16);
    const bool is_active =
        !active_video_path_.isEmpty() && active_video_path_.toStdString() == e.path;
    QImage img;
    namespace fs = std::filesystem;
    std::error_code ec;
    if (!e.thumb_cache_path.empty() && fs::exists(e.thumb_cache_path, ec) && !ec) {
        img.load(QString::fromStdString(e.thumb_cache_path));
    }
    grid_->item(index)->setIcon(
        QIcon(build_tile_pixmap(img, thumb_w_, thumb_h, e.extracted, is_active)));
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

    const int thumb_h = std::max(56, (thumb_w_ * 9) / 16);
    const QPixmap placeholder_normal = build_tile_pixmap(QImage(), thumb_w_, thumb_h, false, false);
    const QPixmap placeholder_extracted =
        build_tile_pixmap(QImage(), thumb_w_, thumb_h, true, false);
    const QFontMetrics fm(grid_->font());

    std::vector<FolderVideoEntry> pending;
    namespace fs = std::filesystem;
    std::error_code ec;

    for (size_t i = 0; i < entries_.size(); ++i) {
        const auto& e = entries_[i];
        const QString full_name = QString::fromStdString(e.filename);
        const QString elided = fm.elidedText(
            (e.extracted ? "[✓] " : "") + full_name, Qt::ElideMiddle, thumb_w_ + 6);
        const bool is_active =
            !active_video_path_.isEmpty() && active_video_path_.toStdString() == e.path;

        QPixmap tile = is_active ? build_tile_pixmap(QImage(), thumb_w_, thumb_h, e.extracted, true)
                                 : (e.extracted ? placeholder_extracted : placeholder_normal);
        bool has_cached = false;
        if (!e.thumb_cache_path.empty() && fs::exists(e.thumb_cache_path, ec) && !ec) {
            QImage img(QString::fromStdString(e.thumb_cache_path));
            if (!img.isNull()) {
                tile = build_tile_pixmap(img, thumb_w_, thumb_h, e.extracted, is_active);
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
    apply_filter();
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
    const auto& entry = entries_[static_cast<size_t>(index)];
    const int thumb_h = std::max(56, (thumb_w_ * 9) / 16);
    const bool is_active =
        !active_video_path_.isEmpty() && active_video_path_.toStdString() == entry.path;
    grid_->item(index)->setIcon(
        QIcon(build_tile_pixmap(img, thumb_w_, thumb_h, entry.extracted, is_active)));
    ++cached_count_;
    thumb_status_label_->setText(
        QString("Thumbnails: %1/%2 cached").arg(cached_count_).arg(entries_.size()));
}

}  // namespace rp::dashboard::extract
