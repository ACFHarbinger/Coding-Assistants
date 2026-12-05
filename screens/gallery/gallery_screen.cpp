#include "gallery_screen.hpp"

#include <QComboBox>
#include <QEvent>
#include <QGroupBox>
#include <QHBoxLayout>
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
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cctype>

namespace rp::dashboard::gallery {

namespace {

// Path label whose size hint stays narrow. The full path is the tooltip;
// the painted text ellides in the middle once the layout gives it a width,
// so a deep pack path cannot stretch the window.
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

GalleryWidget::GalleryWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void GalleryWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    auto* top_row = new QHBoxLayout();
    up_btn_ = new QPushButton("Up", this);
    auto* refresh_btn = new QPushButton("Refresh", this);
    refresh_btn->setToolTip(QStringLiteral("Refresh this pack folder (F5)"));
    breadcrumb_label_ = new ElidedLabel(QStringLiteral("Packs"), this);
    search_edit_ = new QLineEdit(this);
    search_edit_->setPlaceholderText(QStringLiteral("Filter pack images…"));
    search_edit_->setClearButtonEnabled(true);
    search_edit_->setMinimumWidth(120);
    search_edit_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    sort_combo_ = new QComboBox(this);
    sort_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    sort_combo_->setMinimumContentsLength(11);
    sort_combo_->addItem("Name (A–Z)", "name_asc");
    sort_combo_->addItem("Name (Z–A)", "name_desc");
    top_row->addWidget(up_btn_);
    top_row->addWidget(refresh_btn);
    top_row->addWidget(breadcrumb_label_, 1);
    top_row->addWidget(search_edit_, 1);
    top_row->addWidget(new QLabel(QStringLiteral("Sort:"), this));
    top_row->addWidget(sort_combo_);
    root->addLayout(top_row);

    auto* count_row = new QHBoxLayout();
    count_label_ = new QLabel(QStringLiteral("Showing 0 of 0 images"), this);
    count_label_->setObjectName(QStringLiteral("mutedLabel"));
    count_row->addWidget(count_label_);
    count_row->addStretch(1);
    root->addLayout(count_row);

    splitter_ = new QSplitter(Qt::Horizontal, this);
    auto* splitter = splitter_;

    auto* folders_box = new QGroupBox("Pack Folders", splitter);
    auto* folders_lay = new QVBoxLayout(folders_box);
    folders_box->setMinimumWidth(140);
    dirs_list_ = new QListWidget(folders_box);
    dirs_list_->setTextElideMode(Qt::ElideMiddle);
    dirs_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    folders_lay->addWidget(dirs_list_, 1);
    splitter->addWidget(folders_box);

    auto* imgs_box = new QGroupBox("Images", splitter);
    imgs_box->setMinimumWidth(160);
    auto* imgs_lay = new QVBoxLayout(imgs_box);
    images_list_ = new QListWidget(imgs_box);
    images_list_->setTextElideMode(Qt::ElideMiddle);
    images_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    empty_label_ = new QLabel(imgs_box);
    empty_label_->setObjectName(QStringLiteral("mutedLabel"));
    empty_label_->setWordWrap(true);
    empty_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    empty_label_->setMinimumWidth(0);
    empty_label_->hide();
    imgs_lay->addWidget(images_list_, 1);
    imgs_lay->addWidget(empty_label_);
    splitter->addWidget(imgs_box);

    auto* view_box = new QGroupBox("Preview (Read-only Packs)", splitter);
    auto* view_lay = new QVBoxLayout(view_box);
    auto* nav_row = new QHBoxLayout();
    auto* prev_btn = new QPushButton("Prev", view_box);
    auto* next_btn = new QPushButton("Next", view_box);
    nav_row->addWidget(prev_btn);
    nav_row->addWidget(next_btn);
    nav_row->addStretch(1);
    view_lay->addLayout(nav_row);

    viewer_label_ = new QLabel("Select an image", view_box);
    viewer_label_->setMinimumSize(280, 280);
    viewer_label_->setAlignment(Qt::AlignCenter);
    viewer_label_->setWordWrap(true);
    viewer_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Expanding);
    view_lay->addWidget(viewer_label_, 1);

    viewer_meta_ = new QLabel(view_box);
    viewer_meta_->setObjectName(QStringLiteral("mutedLabel"));
    viewer_meta_->setWordWrap(true);
    viewer_meta_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    viewer_meta_->setMinimumWidth(0);
    view_lay->addWidget(viewer_meta_);
    splitter->addWidget(view_box);

    splitter->setStretchFactor(0, 2);
    splitter->setStretchFactor(1, 3);
    splitter->setStretchFactor(2, 5);
    rp::dashboard::common::LayoutStore::bind_splitter("gallery", "main", splitter, {200, 260, 520});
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
            [this] { load_dir(browser_.current_path(), worktree_); });

    restoring_layout_ = true;
    {
        using rp::dashboard::common::LayoutStore;
        const QString saved_q = LayoutStore::load_filter_string("gallery", "search", "");
        search_edit_->setText(saved_q);
        browser_.set_query(saved_q.toStdString());
        const QString saved_sort = LayoutStore::load_sort_string("gallery", "order", "name_asc");
        if (int idx = sort_combo_->findData(saved_sort); idx >= 0) {
            sort_combo_->setCurrentIndex(idx);
        }
    }
    restoring_layout_ = false;

    connect(up_btn_, &QPushButton::clicked, this, &GalleryWidget::on_up_clicked);
    connect(refresh_btn, &QPushButton::clicked, this, &GalleryWidget::refresh_current);
    auto* refresh_sc = new QShortcut(QKeySequence(Qt::Key_F5), this);
    refresh_sc->setContext(Qt::WidgetWithChildrenShortcut);
    connect(refresh_sc, &QShortcut::activated, this, &GalleryWidget::refresh_current);
    connect(search_edit_, &QLineEdit::textChanged, this, &GalleryWidget::on_query_changed);
    connect(sort_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
        if (!restoring_layout_) {
            rp::dashboard::common::LayoutStore::save_sort_string(
                "gallery", "order", sort_combo_->currentData().toString());
        }
        rebuild_views();
    });
    connect(dirs_list_, &QListWidget::itemDoubleClicked, this, &GalleryWidget::on_dir_activated);
    connect(dirs_list_, &QListWidget::itemActivated, this, &GalleryWidget::on_dir_activated);
    connect(images_list_, &QListWidget::currentRowChanged, this, &GalleryWidget::on_image_selected);
    connect(prev_btn, &QPushButton::clicked, this, &GalleryWidget::on_prev_image);
    connect(next_btn, &QPushButton::clicked, this, &GalleryWidget::on_next_image);
}

void GalleryWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_GALLERY_HAS_API_CLIENT
void GalleryWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void GalleryWidget::set_status(const QString& msg) {
    status_label_->setText(msg);
    emit status_message(msg);
}

void GalleryWidget::load_dir(const std::string& rel, const std::string& worktree) {
  status_strip_->set_loading(QStringLiteral("Loading the gallery…"));
  ++in_flight_;
    worktree_ = worktree;
    const auto safe = sanitize_gallery_path(rel);
    if (!safe.has_value()) {
        in_flight_ = 0;
        status_strip_->set_error(QStringLiteral("Refused invalid gallery path."));
        set_status("Refused invalid gallery path.");
        return;
    }
    const std::string url = gallery_list_url(*safe, worktree_);

    QPointer<GalleryWidget> guard(this);
#if RP_GALLERY_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(url), [guard](const rp::dashboard::ApiResponse& r) {
            if (!guard) return;
            if (!r.ok) {
                guard->in_flight_ = 0;
                // A missing pack folder (404) is an empty gallery, not an outage.
                if (r.status == 0 || r.status >= 500) {
                    guard->status_strip_->set_error(
                        QStringLiteral("Gallery load failed: %1").arg(r.error));
                    guard->set_status("Gallery load failed: " + r.error);
                } else {
                    guard->status_strip_->set_empty(
                        QStringLiteral("No pack art found"),
                        QStringLiteral("The pack art folder is missing or empty. Generate or sync "
                                       "pack art, then press Refresh."));
                    guard->set_status("No pack art found.");
                }
                return;
            }
            if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) guard->status_strip_->settle();
            guard->apply_listing_json(r.raw_body.toStdString());
            guard->set_status(QString("Loaded %1 folder(s), %2 image(s).")
                                  .arg(guard->browser_.dirs().size())
                                  .arg(guard->browser_.visible_images().size()));
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + url)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string body = reply->readAll().toStdString();
        const QString err = reply->errorString();
        const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
        reply->deleteLater();
        if (!guard) return;
        if (!ok) {
            guard->in_flight_ = 0;
            if (status == 0 || status >= 500) {
                guard->status_strip_->set_error(
                    QStringLiteral("Gallery load failed: %1").arg(err));
                guard->set_status("Gallery load failed: " + err);
            } else {
                guard->status_strip_->set_empty(
                    QStringLiteral("No pack art found"),
                    QStringLiteral("The pack art folder is missing or empty. Generate or sync "
                                   "pack art, then press Refresh."));
                guard->set_status("No pack art found.");
            }
            return;
        }
        guard->apply_listing_json(body);
    });
}

void GalleryWidget::apply_listing_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    browser_.apply_listing(parse_gallery_listing(v));
    listing_ready_ = true;
    rebuild_views();
}

void GalleryWidget::refresh_current() {
    load_dir(browser_.current_path(), worktree_);
}

void GalleryWidget::rebuild_views() {
    const auto crumbs = gallery_breadcrumbs(browser_.current_path());
    QStringList parts;
    for (const auto& b : crumbs) parts << QString::fromStdString(b.label);
    const QString full = parts.join(QStringLiteral(" / "));
    const QString preferred = QString::fromStdString(elide_breadcrumb_label(crumbs, 96));
    if (auto* elided = static_cast<ElidedLabel*>(breadcrumb_label_)) {
        elided->set_full_text(full, preferred);
    }
    up_btn_->setEnabled(!browser_.current_path().empty());

    dirs_list_->clear();
    for (const auto& d : browser_.dirs()) {
        dirs_list_->addItem(QString::fromStdString(d));
    }

    displayed_images_ = browser_.visible_images();
    if (sort_combo_ && sort_combo_->currentData().toString() == "name_desc") {
        std::reverse(displayed_images_.begin(), displayed_images_.end());
    }

    images_list_->blockSignals(true);
    images_list_->clear();
    for (const auto& img : displayed_images_) {
        QString label = QString::fromStdString(img.name);
        if (!img.worktree.empty()) label += QString(" [%1]").arg(QString::fromStdString(img.worktree));
        images_list_->addItem(label);
    }
    images_list_->blockSignals(false);
    const std::size_t shown = displayed_images_.size();
    const std::size_t total = browser_.image_total();
    if (count_label_) {
        count_label_->setText(QString::fromStdString(format_showing_count(shown, total, "images")));
    }
    const bool filter_active = search_edit_ && !search_edit_->text().trimmed().isEmpty();
    const QString empty = (listing_ready_ && shown == 0)
                              ? QString::fromStdString(gallery_empty_sentence(total, filter_active || total > 0))
                              : QString();
    if (empty_label_) {
        empty_label_->setText(empty);
        empty_label_->setVisible(!empty.isEmpty());
    }
    if (!displayed_images_.empty()) {
        images_list_->setCurrentRow(0);
        browser_.open_index(0);
        fetch_current_image();
    } else {
        viewer_label_->setPixmap(QPixmap());
        viewer_label_->setText(empty.isEmpty() ? QStringLiteral("Select an image") : empty);
        viewer_meta_->clear();
    }
}

void GalleryWidget::fetch_current_image() {
    const int row = images_list_->currentRow();
    std::optional<GalleryImageEntry> img;
    if (row >= 0 && static_cast<size_t>(row) < displayed_images_.size()) {
        img = displayed_images_[static_cast<size_t>(row)];
    } else {
        img = browser_.current_image();
    }
    if (!img.has_value()) return;
    viewer_meta_->setText(QString::fromStdString(img->rel_path));
    const std::string url = gallery_image_url(img->rel_path, img->worktree);

    QPointer<GalleryWidget> guard(this);
#if RP_GALLERY_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(url), [guard](const rp::dashboard::ApiResponse& r) {
            if (!guard || !r.ok) return;
            QPixmap px;
            if (px.loadFromData(r.raw_body)) {
                guard->viewer_label_->setPixmap(
                    px.scaled(guard->viewer_label_->size().boundedTo(QSize(720, 720)),
                              Qt::KeepAspectRatio, Qt::SmoothTransformation));
            }
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + url)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        reply->deleteLater();
        if (!guard || !ok) return;
        QPixmap px;
        if (px.loadFromData(bytes)) {
            guard->viewer_label_->setPixmap(px.scaled(480, 480, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        }
    });
}

void GalleryWidget::on_up_clicked() {
    load_dir(parent_gallery_path(browser_.current_path()), worktree_);
}

void GalleryWidget::on_dir_activated() {
    auto* item = dirs_list_->currentItem();
    if (!item) return;
    load_dir(join_gallery_path(browser_.current_path(), item->text().toStdString()), worktree_);
}

void GalleryWidget::on_image_selected() {
    const int row = images_list_->currentRow();
    if (row < 0) return;
    browser_.open_index(static_cast<size_t>(row));
    fetch_current_image();
}

void GalleryWidget::on_prev_image() {
    browser_.prev_image();
    if (auto idx = browser_.open_index()) {
        images_list_->setCurrentRow(static_cast<int>(*idx));
        fetch_current_image();
    }
}

void GalleryWidget::on_next_image() {
    browser_.next_image();
    if (auto idx = browser_.open_index()) {
        images_list_->setCurrentRow(static_cast<int>(*idx));
        fetch_current_image();
    }
}

void GalleryWidget::on_query_changed(const QString& text) {
    if (!restoring_layout_) {
        rp::dashboard::common::LayoutStore::save_filter_string("gallery", "search", text);
    }
    browser_.set_query(text.toStdString());
    rebuild_views();
}

void GalleryWidget::reset_layout_state() {
    restoring_layout_ = true;
    {
        const QSignalBlocker b1(search_edit_);
        const QSignalBlocker b2(sort_combo_);
        search_edit_->clear();
        sort_combo_->setCurrentIndex(0);
    }
    browser_.set_query("");
    if (splitter_) splitter_->setSizes({200, 260, 520});
    restoring_layout_ = false;
    rebuild_views();
}

QString GalleryWidget::current_search_filter() const {
    return search_edit_ ? search_edit_->text() : QString();
}
QString GalleryWidget::current_sort_order() const {
    return sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("name_asc");
}
void GalleryWidget::set_filter_and_sort(const QString& search, const QString& sort_order) {
    search_edit_->setText(search);
    if (int idx = sort_combo_->findData(sort_order); idx >= 0) sort_combo_->setCurrentIndex(idx);
}

QString GalleryWidget::showing_count_text() const {
    return count_label_ ? count_label_->text() : QString();
}

QString GalleryWidget::empty_state_text() const {
    return empty_label_ ? empty_label_->text() : QString();
}

QString GalleryWidget::breadcrumb_text() const {
    return breadcrumb_label_ ? breadcrumb_label_->text() : QString();
}

QString GalleryWidget::breadcrumb_full_text() const {
    const auto* elided = static_cast<const ElidedLabel*>(breadcrumb_label_);
    return elided ? elided->full_text() : QString();
}

#if RP_GALLERY_HAS_CORE_SCREEN
GalleryScreen::GalleryScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor GalleryScreen::descriptor() const {
    return {
        "gallery",
        "Gallery",
        "Art Review",
        "Read-only pack gallery browser (game/build/art_samples; excludes PRIVATE/reviews)",
    };
}

QWidget* GalleryScreen::widget() {
    if (!widget_) widget_ = new GalleryWidget(parent_);
    return widget_;
}

void GalleryScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new GalleryWidget(parent_);
#if RP_GALLERY_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &GalleryWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void GalleryScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
    if (!widget_) return;
#if RP_GALLERY_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    std::string dir;
    std::string wt;
    if (auto it = request.params.find("dir"); it != request.params.end()) dir = it->second;
    else if (auto it2 = request.params.find("path"); it2 != request.params.end()) dir = it2->second;
    if (auto it = request.params.find("worktree"); it != request.params.end()) wt = it->second;
    widget_->load_dir(dir, wt);
}

void GalleryScreen::on_deactivated() {}

void GalleryScreen::on_layout_reset() {
    if (widget_) widget_->reset_layout_state();
}

std::vector<rp::dashboard::ShortcutHint> GalleryScreen::shortcuts() const {
    return {{"F5", "Refresh the current pack folder", "Gallery"}};
}
#endif

}  // namespace rp::dashboard::gallery
