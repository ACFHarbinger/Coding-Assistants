#include "media_screen.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QEvent>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPixmap>
#include <QPointer>
#include <QPushButton>
#include <QResizeEvent>
#include <QShortcut>
#include <QSignalBlocker>
#include <QSizePolicy>
#include <QSpinBox>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cctype>

namespace rp::dashboard::media {

namespace {

// Path label whose size hint stays narrow. The full path is the tooltip;
// the painted text ellides in the middle so a deep folder cannot stretch the window.
class ElidedLabel : public QLabel {
  public:
    explicit ElidedLabel(const QString& text, QWidget* parent = nullptr) : QLabel(parent) {
        setObjectName(QStringLiteral("mutedLabel"));
        setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        setMinimumWidth(0);
        set_full_text(text, text);
    }

    void set_full_text(const QString& full, const QString& preferred = QString()) {
        full_ = full;
        preferred_ = preferred.isEmpty() ? full : preferred;
        setToolTip(full_);
        setAccessibleDescription(full_);
        apply_elision();
    }

    QString full_text() const { return full_; }

    QSize sizeHint() const override { return QSize(160, fontMetrics().height() + 4); }
    QSize minimumSizeHint() const override { return QSize(48, fontMetrics().height() + 4); }

  protected:
    void resizeEvent(QResizeEvent* event) override {
        QLabel::resizeEvent(event);
        apply_elision();
    }

    void changeEvent(QEvent* event) override {
        QLabel::changeEvent(event);
        if (event->type() == QEvent::FontChange || event->type() == QEvent::StyleChange) {
            apply_elision();
        }
    }

  private:
    void apply_elision() {
        if (applying_) return;
        applying_ = true;
        const int width_px = width();
        const int budget = width_px > 8 ? width_px - 4 : 220;
        const QString& source =
            (fontMetrics().horizontalAdvance(full_) <= budget) ? full_ : preferred_;
        const QString shown = fontMetrics().elidedText(source, Qt::ElideMiddle, std::max(1, budget));
        if (text() != shown) setText(shown);
        applying_ = false;
    }

    QString full_;
    QString preferred_;
    bool applying_{false};
};

}  // namespace

MediaWidget::MediaWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void MediaWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    auto* top_row = new QHBoxLayout();
    root_combo_ = new QComboBox(this);
    root_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    root_combo_->setMinimumContentsLength(10);
    for (const auto& r : all_media_root_ids()) {
        root_combo_->addItem(QString::fromStdString(r), QString::fromStdString(r));
    }
    root_combo_->setCurrentIndex(1);  // concepts
    up_btn_ = new QPushButton("Up", this);
    auto* refresh_btn = new QPushButton("Refresh", this);
    refresh_btn->setToolTip(QStringLiteral("Refresh this folder (F5)"));
    auto* mark_dir_btn = new QPushButton("Mark Folder Read", this);
    path_label_ = new ElidedLabel(QStringLiteral("concepts /"), this);

    top_row->addWidget(new QLabel(QStringLiteral("Root:"), this));
    top_row->addWidget(root_combo_);
    top_row->addWidget(up_btn_);
    top_row->addWidget(refresh_btn);
    top_row->addWidget(mark_dir_btn);
    top_row->addWidget(path_label_, 1);
    root->addLayout(top_row);

    auto* flt_row = new QHBoxLayout();
    kind_combo_ = new QComboBox(this);
    kind_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    kind_combo_->setMinimumContentsLength(8);
    kind_combo_->addItem("All kinds", "");
    kind_combo_->addItem("Image", "image");
    kind_combo_->addItem("Video", "video");
    kind_combo_->addItem("Model", "model");
    unrev_check_ = new QCheckBox("Unreviewed / Unseen only", this);
    search_edit_ = new QLineEdit(this);
    search_edit_->setPlaceholderText(QStringLiteral("Filter media files…"));
    search_edit_->setClearButtonEnabled(true);
    search_edit_->setMinimumWidth(120);
    search_edit_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    sort_combo_ = new QComboBox(this);
    sort_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    sort_combo_->setMinimumContentsLength(12);
    sort_combo_->addItem("Name (A–Z)", "name_asc");
    sort_combo_->addItem("Name (Z–A)", "name_desc");
    sort_combo_->addItem("Size (largest)", "size_desc");
    sort_combo_->addItem("Unreviewed first", "unreviewed");
    flt_row->addWidget(kind_combo_);
    flt_row->addWidget(unrev_check_);
    flt_row->addWidget(search_edit_, 1);
    flt_row->addWidget(new QLabel(QStringLiteral("Sort:"), this));
    flt_row->addWidget(sort_combo_);
    root->addLayout(flt_row);

    auto* count_row = new QHBoxLayout();
    count_label_ = new QLabel(QStringLiteral("Showing 0 of 0 files"), this);
    count_label_->setObjectName(QStringLiteral("mutedLabel"));
    count_row->addWidget(count_label_);
    count_row->addStretch(1);
    root->addLayout(count_row);

    splitter_ = new QSplitter(Qt::Horizontal, this);
    auto* splitter = splitter_;

    auto* dir_box = new QGroupBox("Folders", splitter);
    dir_box->setMinimumWidth(140);
    auto* dir_lay = new QVBoxLayout(dir_box);
    dirs_list_ = new QListWidget(dir_box);
    dirs_list_->setTextElideMode(Qt::ElideMiddle);
    dirs_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    dir_lay->addWidget(dirs_list_, 1);
    splitter->addWidget(dir_box);

    auto* file_box = new QGroupBox("Files", splitter);
    file_box->setMinimumWidth(160);
    auto* file_lay = new QVBoxLayout(file_box);
    files_list_ = new QListWidget(file_box);
    files_list_->setTextElideMode(Qt::ElideMiddle);
    files_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    empty_label_ = new QLabel(file_box);
    empty_label_->setObjectName(QStringLiteral("mutedLabel"));
    empty_label_->setWordWrap(true);
    empty_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    empty_label_->setMinimumWidth(0);
    empty_label_->hide();
    file_lay->addWidget(files_list_, 1);
    file_lay->addWidget(empty_label_);
    splitter->addWidget(file_box);

    auto* right_box = new QGroupBox("Preview && Verdict", splitter);
    auto* right_lay = new QVBoxLayout(right_box);
    preview_label_ = new QLabel("Select a media file", right_box);
    preview_label_->setMinimumSize(260, 260);
    preview_label_->setAlignment(Qt::AlignCenter);
    preview_label_->setWordWrap(true);
    preview_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Expanding);
    right_lay->addWidget(preview_label_, 1);

    info_label_ = new QLabel(right_box);
    info_label_->setObjectName(QStringLiteral("mutedLabel"));
    info_label_->setWordWrap(true);
    info_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    info_label_->setMinimumWidth(0);
    right_lay->addWidget(info_label_);

    auto* verdict_row = new QHBoxLayout();
    score_spin_ = new QSpinBox(right_box);
    score_spin_->setRange(0, 4);
    score_spin_->setValue(3);
    note_edit_ = new QLineEdit(right_box);
    note_edit_->setPlaceholderText("Verdict note…");
    note_edit_->setMinimumWidth(72);
    note_edit_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    auto* keep_btn = new QPushButton("Keep", right_box);
    auto* maybe_btn = new QPushButton("Maybe", right_box);
    auto* reject_btn = new QPushButton("Reject", right_box);
    auto* inspect_btn = new QPushButton("Open in Inspect", right_box);
    verdict_row->addWidget(new QLabel("Score:", right_box));
    verdict_row->addWidget(score_spin_);
    verdict_row->addWidget(note_edit_, 1);
    verdict_row->addWidget(keep_btn);
    verdict_row->addWidget(maybe_btn);
    verdict_row->addWidget(reject_btn);
    verdict_row->addWidget(inspect_btn);
    right_lay->addLayout(verdict_row);
    splitter->addWidget(right_box);

    splitter->setStretchFactor(0, 2);
    splitter->setStretchFactor(1, 3);
    splitter->setStretchFactor(2, 5);
    rp::dashboard::common::LayoutStore::bind_splitter("media", "main", splitter, {200, 260, 520});
    root->addWidget(splitter, 1);

    status_label_ = new QLabel(this);
    status_label_->setObjectName(QStringLiteral("mutedLabel"));
    status_label_->setWordWrap(true);
    status_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    status_label_->setMinimumWidth(0);
    root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->insertWidget(0, status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { load_dir(current_root_, current_dir_, worktree_); });

    // Restore persisted filter/sort/root choices before wiring auto-save signals.
    restoring_layout_ = true;
    {
        using rp::dashboard::common::LayoutStore;
        const QString saved_root = LayoutStore::load_filter_string("media", "root", "concepts");
        if (int idx = root_combo_->findData(saved_root); idx >= 0) {
            root_combo_->setCurrentIndex(idx);
            current_root_ = saved_root.toStdString();
        }
        const QString saved_kind = LayoutStore::load_filter_string("media", "kind", "");
        if (int idx = kind_combo_->findData(saved_kind); idx >= 0) {
            kind_combo_->setCurrentIndex(idx);
        }
        unrev_check_->setChecked(LayoutStore::load_filter_bool("media", "unreviewed", false));
        search_edit_->setText(LayoutStore::load_filter_string("media", "search", ""));
        const QString saved_sort = LayoutStore::load_sort_string("media", "order", "name_asc");
        if (int idx = sort_combo_->findData(saved_sort); idx >= 0) {
            sort_combo_->setCurrentIndex(idx);
        }
    }
    restoring_layout_ = false;

    connect(root_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &MediaWidget::on_root_changed);
    connect(up_btn_, &QPushButton::clicked, this, &MediaWidget::on_up_clicked);
    connect(refresh_btn, &QPushButton::clicked, this, &MediaWidget::refresh_roots_and_list);
    auto* refresh_sc = new QShortcut(QKeySequence(Qt::Key_F5), this);
    refresh_sc->setContext(Qt::WidgetWithChildrenShortcut);
    connect(refresh_sc, &QShortcut::activated, this, &MediaWidget::refresh_roots_and_list);
    connect(mark_dir_btn, &QPushButton::clicked, this, &MediaWidget::on_mark_dir_seen);
    connect(kind_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
        if (!restoring_layout_) {
            rp::dashboard::common::LayoutStore::save_filter_string("media", "kind",
                                                                   kind_combo_->currentData().toString());
        }
        rebuild_file_list();
    });
    connect(unrev_check_, &QCheckBox::toggled, this, [this](bool checked) {
        if (!restoring_layout_) {
            rp::dashboard::common::LayoutStore::save_filter_bool("media", "unreviewed", checked);
        }
        rebuild_file_list();
    });
    connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
        if (!restoring_layout_) {
            rp::dashboard::common::LayoutStore::save_filter_string("media", "search", text);
        }
        rebuild_file_list();
    });
    connect(sort_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
        if (!restoring_layout_) {
            rp::dashboard::common::LayoutStore::save_sort_string("media", "order",
                                                                 sort_combo_->currentData().toString());
        }
        rebuild_file_list();
    });
    connect(dirs_list_, &QListWidget::itemDoubleClicked, this, &MediaWidget::on_dir_activated);
    connect(dirs_list_, &QListWidget::itemActivated, this, &MediaWidget::on_dir_activated);
    connect(files_list_, &QListWidget::currentRowChanged, this, &MediaWidget::on_file_selected);
    connect(keep_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("keep"); });
    connect(maybe_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("maybe"); });
    connect(reject_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("reject"); });
    connect(inspect_btn, &QPushButton::clicked, this, &MediaWidget::on_send_to_inspect);
}

void MediaWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_MEDIA_HAS_API_CLIENT
void MediaWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void MediaWidget::set_status(const QString& msg) {
    status_label_->setText(msg);
    emit status_message(msg);
}

void MediaWidget::get_raw(const std::string& path,
                          std::function<void(bool, const QByteArray&, const QString&)> cb) {
    QPointer<MediaWidget> guard(this);
#if RP_MEDIA_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path), [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
            if (guard) cb(r.ok, r.raw_body, r.error);
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, bytes, err);
    });
}

void MediaWidget::post_json_val(const std::string& path, const JsonValue& payload,
                                std::function<void(bool, const std::string&, const QString&)> cb) {
    const std::string raw = rp::dashboard::extract::json_stringify(payload);
    QPointer<MediaWidget> guard(this);
#if RP_MEDIA_HAS_API_CLIENT
    if (api_) {
        const auto doc = QJsonDocument::fromJson(QByteArray::fromStdString(raw));
        api_->post_json(QString::fromStdString(path), doc.object(),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body.toStdString(), r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.post(req, QByteArray::fromStdString(raw));
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string body = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, body, err);
    });
}

void MediaWidget::refresh_roots_and_list() {
    get_raw(media_roots_url(), [this](bool ok, const QByteArray& bytes, const QString&) {
        if (ok) apply_roots_json(bytes.toStdString());
    });
    get_raw(media_unreviewed_url(worktree_), [this](bool ok, const QByteArray& bytes, const QString&) {
        if (ok) apply_unreviewed_json(bytes.toStdString());
    });
    load_dir(current_root_, current_dir_, worktree_);
}

void MediaWidget::load_dir(const std::string& root, const std::string& rel, const std::string& worktree) {
  status_strip_->set_loading(QStringLiteral("Loading media…"));
  ++in_flight_;
    const auto safe = sanitize_media_path(root, rel);
    if (!safe.has_value()) {
        set_status("Refused invalid media path.");
        return;
    }
    current_root_ = root;
    current_dir_ = *safe;
    worktree_ = worktree;
    if (int idx = root_combo_->findData(QString::fromStdString(current_root_)); idx >= 0 && root_combo_->currentIndex() != idx) {
        root_combo_->blockSignals(true);
        root_combo_->setCurrentIndex(idx);
        root_combo_->blockSignals(false);
    }

    get_raw(media_list_url(current_root_, current_dir_, worktree_),
            [this](bool ok, const QByteArray& bytes, const QString& err) {
                if (!ok) {
                    in_flight_ = 0;
                    set_status("Media list failed: " + err);
                    status_strip_->set_error(QStringLiteral("Media list failed: %1").arg(err));
                    return;
                }
                if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
                apply_listing_json(bytes.toStdString());
                set_status(QString("Loaded %1 folder(s), %2 file(s).")
                               .arg(listing_.dirs.size())
                               .arg(visible_files_.size()));
            });
}

void MediaWidget::apply_roots_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    roots_ = parse_media_roots(v);
}

void MediaWidget::apply_unreviewed_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    unreviewed_ = parse_media_unreviewed(v);
    for (int i = 0; i < root_combo_->count(); ++i) {
        const std::string id = root_combo_->itemData(i).toString().toStdString();
        const int cnt = unreviewed_.count(id) ? unreviewed_.at(id) : 0;
        root_combo_->setItemText(i, cnt > 0 ? QString("%1 (%2 new)").arg(QString::fromStdString(id)).arg(cnt)
                                            : QString::fromStdString(id));
    }
}

void MediaWidget::apply_listing_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    listing_ = parse_media_listing(v);
    listing_ready_ = true;
    current_root_ = listing_.root.empty() ? current_root_ : listing_.root;
    current_dir_ = listing_.path;
    const QString full_path = QString::fromStdString(media_path_label(current_root_, current_dir_));
    const QString preferred_path = QString::fromStdString(elide_media_path(current_root_, current_dir_, 96));
    if (auto* elided = static_cast<ElidedLabel*>(path_label_)) {
        elided->set_full_text(full_path, preferred_path);
    }
    up_btn_->setEnabled(!current_dir_.empty());

    dirs_list_->clear();
    for (const auto& d : listing_.dirs) dirs_list_->addItem(QString::fromStdString(d));
    rebuild_file_list();
}

void MediaWidget::rebuild_file_list() {
    const QString kdata = kind_combo_->currentData().toString();
    std::optional<MediaKind> kind_filter;
    if (!kdata.isEmpty()) kind_filter = parse_media_kind(kdata.toStdString());

    visible_files_ = filter_media_files(listing_.files, kind_filter, unrev_check_->isChecked(),
                                        search_edit_->text().toStdString());
    const QString sort_id = sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("name_asc");
    auto lower_name = [](const std::string& s) {
        std::string out = s;
        std::transform(out.begin(), out.end(), out.begin(),
                       [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
        return out;
    };
    if (sort_id == "name_desc") {
        std::stable_sort(visible_files_.begin(), visible_files_.end(),
                         [&](const MediaFileEntry& a, const MediaFileEntry& b) {
                             return lower_name(a.name) > lower_name(b.name);
                         });
    } else if (sort_id == "size_desc") {
        std::stable_sort(visible_files_.begin(), visible_files_.end(),
                         [](const MediaFileEntry& a, const MediaFileEntry& b) {
                             return a.size_bytes > b.size_bytes;
                         });
    } else if (sort_id == "unreviewed") {
        std::stable_sort(visible_files_.begin(), visible_files_.end(),
                         [&](const MediaFileEntry& a, const MediaFileEntry& b) {
                             const int pa = (!a.seen && !a.reviewed) ? 0 : (!a.reviewed ? 1 : 2);
                             const int pb = (!b.seen && !b.reviewed) ? 0 : (!b.reviewed ? 1 : 2);
                             if (pa != pb) return pa < pb;
                             return lower_name(a.name) < lower_name(b.name);
                         });
    } else {
        std::stable_sort(visible_files_.begin(), visible_files_.end(),
                         [&](const MediaFileEntry& a, const MediaFileEntry& b) {
                             return lower_name(a.name) < lower_name(b.name);
                         });
    }
    files_list_->blockSignals(true);
    files_list_->clear();
    for (const auto& f : visible_files_) {
        QString label = QString("[%1] %2").arg(QString::fromStdString(to_string(f.kind)),
                                               QString::fromStdString(f.name));
        if (!f.seen && !f.reviewed) label += " [NEW]";
        else if (f.reviewed) label += " [REV]";
        if (!f.worktree.empty()) label += QString(" (%1)").arg(QString::fromStdString(f.worktree));
        files_list_->addItem(label);
    }
    files_list_->blockSignals(false);
    const std::size_t shown = visible_files_.size();
    const std::size_t total = listing_.files.size();
    if (count_label_) {
        count_label_->setText(QString::fromStdString(format_showing_count(shown, total, "files")));
    }
    const bool filter_active = (search_edit_ && !search_edit_->text().trimmed().isEmpty()) ||
                               (kind_combo_ && !kind_combo_->currentData().toString().isEmpty()) ||
                               (unrev_check_ && unrev_check_->isChecked());
    const QString empty = (listing_ready_ && shown == 0)
                              ? QString::fromStdString(media_empty_sentence(total, filter_active || total > 0))
                              : QString();
    if (empty_label_) {
        empty_label_->setText(empty);
        empty_label_->setVisible(!empty.isEmpty());
    }
    if (!visible_files_.empty()) {
        files_list_->setCurrentRow(0);
        on_file_selected();
    } else {
        preview_label_->setPixmap(QPixmap());
        preview_label_->setText(empty.isEmpty() ? QStringLiteral("Select a media file") : empty);
        info_label_->clear();
    }
}

std::optional<MediaFileEntry> MediaWidget::selected_file() const {
    const int row = files_list_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= visible_files_.size()) return std::nullopt;
    return visible_files_[static_cast<size_t>(row)];
}

void MediaWidget::fetch_file_preview_and_info(const MediaFileEntry& entry) {
    info_label_->setText(
        QString("%1 · %2 bytes · seen=%3 · reviewed=%4")
            .arg(QString::fromStdString(entry.rel_path))
            .arg(entry.size_bytes)
            .arg(entry.seen ? "yes" : "no")
            .arg(entry.reviewed ? "yes" : "no"));

    if (entry.kind == MediaKind::Image) {
        get_raw(media_file_url(entry.root, entry.rel_path, entry.worktree),
                [this](bool ok, const QByteArray& bytes, const QString&) {
                    if (!ok) return;
                    QPixmap px;
                    if (px.loadFromData(bytes)) {
                        preview_label_->setPixmap(px.scaled(480, 480, Qt::KeepAspectRatio, Qt::SmoothTransformation));
                    }
                });
    } else {
        preview_label_->setPixmap(QPixmap());
        preview_label_->setText(QString("%1 asset: %2")
                                    .arg(QString::fromStdString(to_string(entry.kind)),
                                         QString::fromStdString(entry.name)));
    }

    get_raw(media_info_url(entry.root, entry.rel_path, entry.worktree),
            [this](bool ok, const QByteArray& bytes, const QString&) {
                if (!ok) return;
                JsonValue v;
                if (rp::dashboard::extract::json_parse(bytes.toStdString(), v)) {
                    const auto info = parse_media_info(v);
                    if (info.has_record) {
                        info_label_->setText(info_label_->text() + " · has take record");
                    }
                }
            });
}

void MediaWidget::mark_file_seen(const MediaFileEntry& entry) {
    if (entry.seen) return;
    post_json_val(media_seen_path(), build_media_seen_payload(entry.root, entry.rel_path, entry.worktree),
                  [](bool, const std::string&, const QString&) {});
}

void MediaWidget::on_root_changed() {
    current_root_ = root_combo_->currentData().toString().toStdString();
    if (!restoring_layout_) {
        rp::dashboard::common::LayoutStore::save_filter_string(
            "media", "root", QString::fromStdString(current_root_));
    }
    current_dir_.clear();
    load_dir(current_root_, "", worktree_);
}

void MediaWidget::reset_layout_state() {
    restoring_layout_ = true;
    {
        const QSignalBlocker b1(root_combo_);
        const QSignalBlocker b2(kind_combo_);
        const QSignalBlocker b3(unrev_check_);
        const QSignalBlocker b4(search_edit_);
        const QSignalBlocker b5(sort_combo_);
        if (int idx = root_combo_->findData("concepts"); idx >= 0) root_combo_->setCurrentIndex(idx);
        current_root_ = "concepts";
        kind_combo_->setCurrentIndex(0);
        unrev_check_->setChecked(false);
        search_edit_->clear();
        sort_combo_->setCurrentIndex(0);
    }
    if (splitter_) splitter_->setSizes({200, 260, 520});
    restoring_layout_ = false;
    rebuild_file_list();
}

QString MediaWidget::current_kind_filter() const {
    return kind_combo_ ? kind_combo_->currentData().toString() : QString();
}
bool MediaWidget::current_unreviewed_only() const {
    return unrev_check_ && unrev_check_->isChecked();
}
QString MediaWidget::current_search_filter() const {
    return search_edit_ ? search_edit_->text() : QString();
}
QString MediaWidget::current_sort_order() const {
    return sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("name_asc");
}

void MediaWidget::set_filters_and_sort(const QString& kind, bool unreviewed_only, const QString& search,
                                       const QString& sort_order) {
    if (int idx = kind_combo_->findData(kind); idx >= 0) kind_combo_->setCurrentIndex(idx);
    unrev_check_->setChecked(unreviewed_only);
    search_edit_->setText(search);
    if (int idx = sort_combo_->findData(sort_order); idx >= 0) sort_combo_->setCurrentIndex(idx);
}

QString MediaWidget::showing_count_text() const {
    return count_label_ ? count_label_->text() : QString();
}

QString MediaWidget::empty_state_text() const {
    return empty_label_ ? empty_label_->text() : QString();
}

QString MediaWidget::path_text() const {
    return path_label_ ? path_label_->text() : QString();
}

QString MediaWidget::path_full_text() const {
    const auto* elided = static_cast<const ElidedLabel*>(path_label_);
    return elided ? elided->full_text() : QString();
}

void MediaWidget::on_up_clicked() {
    const size_t slash = current_dir_.find_last_of('/');
    const std::string parent = (slash == std::string::npos) ? "" : current_dir_.substr(0, slash);
    load_dir(current_root_, parent, worktree_);
}

void MediaWidget::on_dir_activated() {
    auto* item = dirs_list_->currentItem();
    if (!item) return;
    const std::string child = item->text().toStdString();
    const std::string next = current_dir_.empty() ? child : (current_dir_ + "/" + child);
    load_dir(current_root_, next, worktree_);
}

void MediaWidget::on_file_selected() {
    const auto f = selected_file();
    if (!f.has_value()) return;
    fetch_file_preview_and_info(*f);
    mark_file_seen(*f);
}

void MediaWidget::on_mark_dir_seen() {
    post_json_val(media_seen_dir_path(),
                  build_media_seen_dir_payload(current_root_, current_dir_, true, worktree_),
                  [this](bool ok, const std::string& body, const QString& err) {
                      if (!ok) {
                          set_status("Mark folder read failed: " + err);
                          return;
                      }
                      JsonValue v;
                      if (rp::dashboard::extract::json_parse(body, v)) {
                          const auto res = parse_media_seen_dir(v);
                          set_status(QString("Marked %1 new of %2 file(s) read across %3 folder(s).")
                                         .arg(res.marked)
                                         .arg(res.files)
                                         .arg(res.folders));
                      }
                      refresh_roots_and_list();
                  });
}

void MediaWidget::on_submit_verdict(const QString& verdict) {
    const auto f = selected_file();
    if (!f.has_value()) return;
    post_json_val(media_verdict_path(),
                  build_media_verdict_payload(f->root, f->rel_path, verdict.toStdString(),
                                              note_edit_->text().toStdString(),
                                              score_spin_->value(), true, f->worktree),
                  [this, verdict](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Verdict failed: " + err);
                      else {
                          set_status("Saved verdict: " + verdict);
                          refresh_roots_and_list();
                      }
                  });
}

void MediaWidget::on_send_to_inspect() {
    const auto f = selected_file();
    if (!f.has_value()) return;
    const QString ref = QString::fromStdString(f->root + ":" + f->rel_path);
    emit open_in_inspect_requested(ref, QString::fromStdString(f->worktree));
}

#if RP_MEDIA_HAS_CORE_SCREEN
MediaScreen::MediaScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor MediaScreen::descriptor() const {
    return {
        "media",
        "Media",
        "Art Review",
        "Direct 6-root read-only media browser (clips, concepts, ui, models, art_models, outfits)",
    };
}

QWidget* MediaScreen::widget() {
    if (!widget_) widget_ = new MediaWidget(parent_);
    return widget_;
}

void MediaScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new MediaWidget(parent_);
#if RP_MEDIA_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &MediaWidget::open_in_inspect_requested, widget_,
                     [this](const QString& ref_a, const QString& wt) {
                         if (ctx_.navigate) {
                             std::map<std::string, std::string> params{{"a", ref_a.toStdString()}};
                             if (!wt.isEmpty()) params["worktree"] = wt.toStdString();
                             ctx_.navigate(rp::dashboard::NavigationRequest{"inspect", std::move(params)});
                         }
                     });
    QObject::connect(widget_, &MediaWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void MediaScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
    if (!widget_) return;
#if RP_MEDIA_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    if (auto it = request.params.find("root"); it != request.params.end() && is_known_media_root(it->second)) {
        std::string dir;
        std::string wt;
        if (auto dit = request.params.find("dir"); dit != request.params.end()) dir = dit->second;
        if (auto wit = request.params.find("worktree"); wit != request.params.end()) wt = wit->second;
        widget_->load_dir(it->second, dir, wt);
    } else {
        widget_->refresh_roots_and_list();
    }
}

void MediaScreen::on_deactivated() {}

void MediaScreen::on_layout_reset() {
    if (widget_) widget_->reset_layout_state();
}

std::vector<rp::dashboard::ShortcutHint> MediaScreen::shortcuts() const {
    return {{"F5", "Refresh the current media folder", "Media"}};
}
#endif

}  // namespace rp::dashboard::media
