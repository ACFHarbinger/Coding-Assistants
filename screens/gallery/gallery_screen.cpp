#include "gallery_screen.hpp"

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
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

namespace rp::dashboard::gallery {

GalleryWidget::GalleryWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void GalleryWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    auto* top_row = new QHBoxLayout();
    up_btn_ = new QPushButton("Up", this);
    auto* refresh_btn = new QPushButton("Refresh", this);
    breadcrumb_label_ = new QLabel("Packs", this);
    search_edit_ = new QLineEdit(this);
    search_edit_->setPlaceholderText("Filter pack images…");
    top_row->addWidget(up_btn_);
    top_row->addWidget(refresh_btn);
    top_row->addWidget(breadcrumb_label_, 1);
    top_row->addWidget(search_edit_, 1);
    root->addLayout(top_row);

    auto* splitter = new QSplitter(Qt::Horizontal, this);

    auto* folders_box = new QGroupBox("Pack Folders", splitter);
    auto* folders_lay = new QVBoxLayout(folders_box);
    dirs_list_ = new QListWidget(folders_box);
    folders_lay->addWidget(dirs_list_, 1);
    splitter->addWidget(folders_box);

    auto* imgs_box = new QGroupBox("Images", splitter);
    auto* imgs_lay = new QVBoxLayout(imgs_box);
    images_list_ = new QListWidget(imgs_box);
    imgs_lay->addWidget(images_list_, 1);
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
    view_lay->addWidget(viewer_label_, 1);

    viewer_meta_ = new QLabel(view_box);
    viewer_meta_->setWordWrap(true);
    view_lay->addWidget(viewer_meta_);
    splitter->addWidget(view_box);

    splitter->setStretchFactor(0, 2);
    splitter->setStretchFactor(1, 3);
    splitter->setStretchFactor(2, 5);
    root->addWidget(splitter, 1);

    status_label_ = new QLabel(this);
    root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->insertWidget(0, status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { load_dir(browser_.current_path(), worktree_); });

    connect(up_btn_, &QPushButton::clicked, this, &GalleryWidget::on_up_clicked);
    connect(refresh_btn, &QPushButton::clicked, this, [this]() { load_dir(browser_.current_path(), worktree_); });
    connect(search_edit_, &QLineEdit::textChanged, this, &GalleryWidget::on_query_changed);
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
    rebuild_views();
}

void GalleryWidget::rebuild_views() {
    QStringList crumbs;
    for (const auto& b : gallery_breadcrumbs(browser_.current_path())) {
        crumbs << QString::fromStdString(b.label);
    }
    breadcrumb_label_->setText(crumbs.join(" / "));
    up_btn_->setEnabled(!browser_.current_path().empty());

    dirs_list_->clear();
    for (const auto& d : browser_.dirs()) {
        dirs_list_->addItem(QString::fromStdString(d));
    }

    images_list_->blockSignals(true);
    images_list_->clear();
    for (const auto& img : browser_.visible_images()) {
        QString label = QString::fromStdString(img.name);
        if (!img.worktree.empty()) label += QString(" [%1]").arg(QString::fromStdString(img.worktree));
        images_list_->addItem(label);
    }
    images_list_->blockSignals(false);
    if (!browser_.visible_images().empty()) {
        images_list_->setCurrentRow(0);
        browser_.open_index(0);
        fetch_current_image();
    } else {
        viewer_label_->setPixmap(QPixmap());
        viewer_label_->setText("No images in this folder");
        viewer_meta_->clear();
    }
}

void GalleryWidget::fetch_current_image() {
    const auto img = browser_.current_image();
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
    browser_.set_query(text.toStdString());
    rebuild_views();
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
#endif

}  // namespace rp::dashboard::gallery
