#include "curate_screen.hpp"

#include <QBuffer>
#include <QCheckBox>
#include <QComboBox>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QImage>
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
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextEdit>
#include <QUrl>
#include <QVBoxLayout>

namespace rp::dashboard::curate {

namespace {

std::vector<std::string> split_tags(const QString& raw) {
    std::vector<std::string> out;
    for (const QString& part : raw.split(',', Qt::SkipEmptyParts)) {
        const QString clean = part.trimmed();
        if (!clean.isEmpty()) out.push_back(clean.toStdString());
    }
    return out;
}

}  // namespace

CurateWidget::CurateWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void CurateWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    tabs_ = new QTabWidget(this);

    // =========================================================================
    // Tab 1: Art Sets (/sets)
    // =========================================================================
    auto* sets_page = new QWidget(tabs_);
    auto* sets_root = new QVBoxLayout(sets_page);

    auto* create_row = new QHBoxLayout();
    new_set_name_ = new QLineEdit(sets_page);
    new_set_name_->setPlaceholderText("New art set name…");
    auto* create_btn = new QPushButton("Create Set", sets_page);
    auto* refresh_sets_btn = new QPushButton("Refresh", sets_page);
    create_row->addWidget(new_set_name_, 1);
    create_row->addWidget(create_btn);
    create_row->addWidget(refresh_sets_btn);
    sets_root->addLayout(create_row);

    auto* splitter = new QSplitter(Qt::Horizontal, sets_page);

    // Left: Sets list
    auto* left_box = new QGroupBox("Art Sets", splitter);
    auto* left_layout = new QVBoxLayout(left_box);
    sets_list_ = new QListWidget(left_box);
    left_layout->addWidget(sets_list_, 1);
    splitter->addWidget(left_box);

    // Middle: Images in selected set
    auto* mid_box = new QGroupBox("Set Images", splitter);
    auto* mid_layout = new QVBoxLayout(mid_box);
    auto* filter_row = new QHBoxLayout();
    bucket_filter_combo_ = new QComboBox(mid_box);
    bucket_filter_combo_->addItem("All", "all");
    bucket_filter_combo_->addItem("Inbox", "inbox");
    bucket_filter_combo_->addItem("Kept", "kept");
    bucket_filter_combo_->addItem("Rejected", "rejected");
    auto* upload_btn = new QPushButton("Upload PNG…", mid_box);
    filter_row->addWidget(new QLabel("Bucket:", mid_box));
    filter_row->addWidget(bucket_filter_combo_);
    filter_row->addWidget(upload_btn);
    mid_layout->addLayout(filter_row);

    images_list_ = new QListWidget(mid_box);
    mid_layout->addWidget(images_list_, 1);

    auto* diag_row = new QHBoxLayout();
    auto* warn_btn = new QPushButton("Warnings", mid_box);
    auto* div_btn = new QPushButton("Diversity", mid_box);
    promote_adult_check_ = new QCheckBox("Adult confirmed", mid_box);
    auto* promote_btn = new QPushButton("Promote Kept", mid_box);
    diag_row->addWidget(warn_btn);
    diag_row->addWidget(div_btn);
    diag_row->addWidget(promote_adult_check_);
    diag_row->addWidget(promote_btn);
    mid_layout->addLayout(diag_row);

    analysis_label_ = new QLabel(mid_box);
    analysis_label_->setWordWrap(true);
    mid_layout->addWidget(analysis_label_);
    splitter->addWidget(mid_box);

    // Right: Image preview + Caption/Tags/Rating/Bucket editor
    auto* right_box = new QGroupBox("Inspector", splitter);
    auto* right_layout = new QVBoxLayout(right_box);
    preview_label_ = new QLabel("Select an image", right_box);
    preview_label_->setMinimumSize(220, 220);
    preview_label_->setAlignment(Qt::AlignCenter);
    right_layout->addWidget(preview_label_);

    image_meta_label_ = new QLabel(right_box);
    image_meta_label_->setWordWrap(true);
    right_layout->addWidget(image_meta_label_);

    auto* ed_form = new QFormLayout();
    caption_edit_ = new QTextEdit(right_box);
    caption_edit_->setMaximumHeight(80);
    auto* save_cap_btn = new QPushButton("Save Caption", right_box);
    ed_form->addRow("Caption", caption_edit_);
    ed_form->addRow("", save_cap_btn);

    auto* tags_row = new QHBoxLayout();
    tags_edit_ = new QLineEdit(right_box);
    tags_edit_->setPlaceholderText("comma, separated, tags");
    auto* save_tags_btn = new QPushButton("Save Tags", right_box);
    tags_row->addWidget(tags_edit_, 1);
    tags_row->addWidget(save_tags_btn);
    ed_form->addRow("Tags", tags_row);

    auto* rate_row = new QHBoxLayout();
    rating_spin_ = new QSpinBox(right_box);
    rating_spin_->setRange(1, 5);
    rating_spin_->setValue(3);
    auto* save_rate_btn = new QPushButton("Save Rating", right_box);
    rate_row->addWidget(rating_spin_);
    rate_row->addWidget(save_rate_btn);
    ed_form->addRow("Overseer Rating", rate_row);
    right_layout->addLayout(ed_form);

    auto* move_row = new QHBoxLayout();
    auto* to_inbox_btn = new QPushButton("-> Inbox", right_box);
    auto* to_kept_btn = new QPushButton("-> Kept", right_box);
    auto* to_rej_btn = new QPushButton("-> Rejected", right_box);
    move_row->addWidget(to_inbox_btn);
    move_row->addWidget(to_kept_btn);
    move_row->addWidget(to_rej_btn);
    right_layout->addLayout(move_row);
    right_layout->addStretch(1);
    splitter->addWidget(right_box);

    splitter->setStretchFactor(0, 2);
    splitter->setStretchFactor(1, 3);
    splitter->setStretchFactor(2, 4);
    sets_root->addWidget(splitter, 1);

    status_label_ = new QLabel(sets_page);
    status_label_->setWordWrap(true);
    sets_root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    sets_root->insertWidget(sets_root->indexOf(status_label_), status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { refresh_all(); });

    tabs_->addTab(sets_page, "Art Sets");

    // =========================================================================
    // Tab 2: Catalog Curate (/catalog/images, /catalog/datasets)
    // =========================================================================
    auto* cat_page = new QWidget(tabs_);
    auto* cat_root = new QVBoxLayout(cat_page);

    auto* cat_top = new QHBoxLayout();
    role_label_ = new QLabel("Role: overseer", cat_page);
    catalog_state_combo_ = new QComboBox(cat_page);
    catalog_state_combo_->addItem("All states", "");
    catalog_state_combo_->addItem("pending", "pending");
    catalog_state_combo_->addItem("approved", "approved");
    catalog_state_combo_->addItem("rejected", "rejected");
    auto* cat_refresh_btn = new QPushButton("Refresh Catalog", cat_page);
    cat_top->addWidget(role_label_);
    cat_top->addWidget(catalog_state_combo_);
    cat_top->addWidget(cat_refresh_btn);
    cat_top->addStretch(1);
    cat_root->addLayout(cat_top);

    catalog_table_ = new QTableWidget(0, 6, cat_page);
    catalog_table_->setHorizontalHeaderLabels(
        {"ID", "Review State", "Tier", "Source", "Aesthetic v3", "Age Signal"});
    catalog_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
    catalog_table_->setSelectionMode(QAbstractItemView::ExtendedSelection);
    catalog_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    catalog_table_->horizontalHeader()->setStretchLastSection(true);
    cat_root->addWidget(catalog_table_, 1);

    auto* cat_actions = new QHBoxLayout();
    auto* adult_ok_btn = new QPushButton("Approve Adult Review", cat_page);
    auto* adult_rej_btn = new QPushButton("Reject Adult Review", cat_page);
    cat_actions->addWidget(adult_ok_btn);
    cat_actions->addWidget(adult_rej_btn);
    cat_actions->addStretch(1);
    cat_root->addLayout(cat_actions);

    auto* exp_box = new QGroupBox("Export Catalog Dataset", cat_page);
    auto* exp_form = new QFormLayout(exp_box);
    export_name_edit_ = new QLineEdit(exp_box);
    export_name_edit_->setPlaceholderText("Optional dataset name");
    trigger_edit_ = new QLineEdit(exp_box);
    trigger_edit_->setPlaceholderText("character_slug");
    trigger_preview_label_ = new QLabel(QString::fromStdString(trigger_preview("")), exp_box);
    purpose_combo_ = new QComboBox(exp_box);
    purpose_combo_->addItem("character_lora");
    purpose_combo_->addItem("style_lora");
    purpose_combo_->addItem("eval");
    export_adult_check_ = new QCheckBox("Overseer confirmed all T1/T2 subjects are adult-coded", exp_box);
    auto* export_btn = new QPushButton("Export Selected to Dataset", exp_box);
    exp_form->addRow("Dataset name", export_name_edit_);
    exp_form->addRow("Trigger base", trigger_edit_);
    exp_form->addRow("Trigger preview", trigger_preview_label_);
    exp_form->addRow("Purpose", purpose_combo_);
    exp_form->addRow("", export_adult_check_);
    exp_form->addRow("", export_btn);
    cat_root->addWidget(exp_box);

    catalog_status_label_ = new QLabel(cat_page);
    catalog_status_label_->setWordWrap(true);
    cat_root->addWidget(catalog_status_label_);

    tabs_->addTab(cat_page, "Catalog Curate");
    root->addWidget(tabs_, 1);

    // Signals
    connect(create_btn, &QPushButton::clicked, this, &CurateWidget::on_create_set);
    connect(refresh_sets_btn, &QPushButton::clicked, this, &CurateWidget::refresh_all);
    connect(sets_list_, &QListWidget::currentRowChanged, this, &CurateWidget::on_set_selected);
    connect(bucket_filter_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &CurateWidget::rebuild_images_list);
    connect(upload_btn, &QPushButton::clicked, this, &CurateWidget::on_upload_png);
    connect(images_list_, &QListWidget::currentRowChanged, this, &CurateWidget::on_image_selected);
    connect(save_cap_btn, &QPushButton::clicked, this, &CurateWidget::on_save_caption);
    connect(save_tags_btn, &QPushButton::clicked, this, &CurateWidget::on_save_tags);
    connect(save_rate_btn, &QPushButton::clicked, this, &CurateWidget::on_save_rating);
    connect(to_inbox_btn, &QPushButton::clicked, this, [this]() { on_move_bucket(0); });
    connect(to_kept_btn, &QPushButton::clicked, this, [this]() { on_move_bucket(1); });
    connect(to_rej_btn, &QPushButton::clicked, this, [this]() { on_move_bucket(2); });
    connect(warn_btn, &QPushButton::clicked, this, &CurateWidget::on_check_warnings);
    connect(div_btn, &QPushButton::clicked, this, &CurateWidget::on_check_diversity);
    connect(promote_btn, &QPushButton::clicked, this, &CurateWidget::on_promote_set);

    connect(cat_refresh_btn, &QPushButton::clicked, this, &CurateWidget::on_refresh_catalog);
    connect(catalog_state_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &CurateWidget::on_refresh_catalog);
    connect(adult_ok_btn, &QPushButton::clicked, this, [this]() { on_adult_review("approved"); });
    connect(adult_rej_btn, &QPushButton::clicked, this, [this]() { on_adult_review("rejected"); });
    connect(trigger_edit_, &QLineEdit::textChanged, this, [this](const QString& t) {
        trigger_preview_label_->setText(QString::fromStdString(trigger_preview(t.toStdString())));
    });
    connect(export_btn, &QPushButton::clicked, this, &CurateWidget::on_export_dataset);
}

void CurateWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_CURATE_HAS_API_CLIENT
void CurateWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void CurateWidget::set_status(const QString& msg) {
    status_label_->setText(msg);
    emit status_message(msg);
}

void CurateWidget::get_raw(const std::string& path,
                           std::function<void(bool, const QByteArray&, const QString&)> cb) {
    QPointer<CurateWidget> guard(this);
#if RP_CURATE_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path), [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
            if (!guard) return;
            cb(r.ok, r.raw_body, r.error);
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

void CurateWidget::post_json_str(const std::string& path, const std::string& json_body,
                                 std::function<void(bool, const std::string&, const QString&)> cb) {
    QPointer<CurateWidget> guard(this);
#if RP_CURATE_HAS_API_CLIENT
    if (api_) {
        const auto doc = QJsonDocument::fromJson(QByteArray::fromStdString(json_body));
        api_->post_json(QString::fromStdString(path), doc.object(),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (!guard) return;
                            cb(r.ok, r.raw_body.toStdString(), r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.post(req, QByteArray::fromStdString(json_body));
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string body = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, body, err);
    });
}

void CurateWidget::refresh_all() {
    status_strip_->set_loading(QStringLiteral("Loading art sets…"));
    ++in_flight_;
    get_raw(sets_url(), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            in_flight_ = 0;
            status_strip_->set_error(QStringLiteral("Failed to load sets: %1").arg(err));
        }
        if (!ok) {
            set_status("Failed to load sets: " + err);
            return;
        }
        apply_sets_json(bytes.toStdString());
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
        set_status(QString("Loaded %1 art set(s).").arg(sets_.size()));
        if (sets_.empty()) {
            status_strip_->set_empty(QStringLiteral("No art sets yet"),
                                     QStringLiteral("Create a set to organise and caption images."));
        }
    });
    get_raw("/me", [this](bool ok, const QByteArray& bytes, const QString&) {
        if (!ok) return;
        role_ = dashboard_role_from_json(bytes.toStdString());
        role_label_->setText(role_ == DashboardRole::Overseer ? "Role: overseer" : "Role: partner (read-only adult gate)");
    });
    on_refresh_catalog();
}

void CurateWidget::apply_sets_json(const std::string& body) {
    sets_ = sets_from_json(body);
    rebuild_sets_list();
}

void CurateWidget::apply_art_set_json(const std::string& body) {
    current_set_ = art_set_from_json(body);
    rebuild_images_list();
}

void CurateWidget::apply_warnings_json(const std::string& body) {
    warnings_ = warnings_from_json(body);
    if (warnings_.empty()) {
        analysis_label_->setText("Warnings: none");
    } else {
        QStringList lines;
        for (const auto& w : warnings_) {
            lines << QString("[%1] %2: %3")
                         .arg(QString::fromStdString(w.code),
                              QString::fromStdString(w.image),
                              QString::fromStdString(w.message));
        }
        analysis_label_->setText(lines.join("\n"));
    }
}

void CurateWidget::apply_diversity_json(const std::string& body) {
    diversity_ = diversity_from_json(body);
    analysis_label_->setText(QString::fromStdString(diversity_summary(*diversity_)));
}

void CurateWidget::apply_catalog_images_json(const std::string& body) {
    catalog_images_ = catalog_images_from_json(body);
    rebuild_catalog_table();
}

void CurateWidget::rebuild_sets_list() {
    const std::string keep_id = current_set_.has_value() ? current_set_->id : "";
    sets_list_->blockSignals(true);
    sets_list_->clear();
    int restore_row = -1;
    for (size_t i = 0; i < sets_.size(); ++i) {
        const auto& s = sets_[i];
        const auto counts = sorted_counts(s.counts);
        QStringList badges;
        for (const auto& [b, n] : counts) {
            badges << QString("%1:%2").arg(QString::fromStdString(bucket_id(b))).arg(n);
        }
        auto* item = new QListWidgetItem(
            QString("%1 (%2)").arg(QString::fromStdString(s.name), badges.join(" ")), sets_list_);
        item->setData(Qt::UserRole, QString::fromStdString(s.id));
        if (s.id == keep_id) restore_row = static_cast<int>(i);
    }
    sets_list_->blockSignals(false);
    if (restore_row >= 0) sets_list_->setCurrentRow(restore_row);
    else if (!sets_.empty()) sets_list_->setCurrentRow(0);
}

void CurateWidget::rebuild_images_list() {
    images_list_->blockSignals(true);
    images_list_->clear();
    visible_images_.clear();
    if (current_set_.has_value()) {
        auto flt = parse_bucket_filter(bucket_filter_combo_->currentData().toString().toStdString())
                       .value_or(BucketFilter::All);
        visible_images_ = filter_images(current_set_->images, flt);
        for (const auto& img : visible_images_) {
            QString text = QString("[%1] %2").arg(
                QString::fromStdString(bucket_id(img.bucket)),
                QString::fromStdString(img.name));
            if (img.has_overseer_rating) text += QString(" ★%1").arg(img.overseer_rating);
            images_list_->addItem(text);
        }
    }
    images_list_->blockSignals(false);
    if (!visible_images_.empty()) images_list_->setCurrentRow(0);
    else {
        preview_label_->setPixmap(QPixmap());
        preview_label_->setText("No images in this bucket");
        image_meta_label_->clear();
    }
}

void CurateWidget::rebuild_catalog_table() {
    catalog_table_->setRowCount(static_cast<int>(catalog_images_.size()));
    for (size_t i = 0; i < catalog_images_.size(); ++i) {
        const auto& c = catalog_images_[i];
        const int r = static_cast<int>(i);
        catalog_table_->setItem(r, 0, new QTableWidgetItem(QString::fromStdString(c.id)));
        catalog_table_->setItem(r, 1, new QTableWidgetItem(QString::fromStdString(c.review_state)));
        catalog_table_->setItem(r, 2, new QTableWidgetItem(QString::fromStdString(c.content_tier.value_or("—"))));
        catalog_table_->setItem(r, 3, new QTableWidgetItem(QString::fromStdString(c.source_site.value_or("—"))));
        catalog_table_->setItem(
            r, 4,
            new QTableWidgetItem(c.aesthetic_waifu_v3.has_value()
                                     ? QString::number(*c.aesthetic_waifu_v3, 'f', 2)
                                     : "—"));
        catalog_table_->setItem(r, 5, new QTableWidgetItem(QString::fromStdString(c.age_signal.value_or("—"))));
    }
}

void CurateWidget::load_set_detail(const std::string& set_id) {
    get_raw(set_url(set_id), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            set_status("Failed to load set detail: " + err);
            return;
        }
        apply_art_set_json(bytes.toStdString());
    });
}

void CurateWidget::load_image_preview(const SetImage& img) {
    if (!current_set_.has_value()) return;
    get_raw(set_image_png_url(current_set_->id, img.name, img.bucket),
            [this](bool ok, const QByteArray& bytes, const QString&) {
                if (!ok) {
                    preview_label_->setText("Preview unavailable");
                    return;
                }
                QPixmap px;
                if (px.loadFromData(bytes)) {
                    preview_label_->setPixmap(px.scaled(300, 300, Qt::KeepAspectRatio, Qt::SmoothTransformation));
                }
            });
}

std::optional<SetImage> CurateWidget::selected_image() const {
    const int row = images_list_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= visible_images_.size()) return std::nullopt;
    return visible_images_[static_cast<size_t>(row)];
}

void CurateWidget::on_create_set() {
    const std::string name = new_set_name_->text().trimmed().toStdString();
    if (name.empty()) return;
    post_json_str(sets_url(), create_set_request_json(name),
                  [this](bool ok, const std::string& body, const QString& err) {
                      if (!ok) {
                          set_status("Create set failed: " + err);
                          return;
                      }
                      new_set_name_->clear();
                      apply_art_set_json(body);
                      refresh_all();
                  });
}

void CurateWidget::on_set_selected() {
    auto* item = sets_list_->currentItem();
    if (!item) return;
    load_set_detail(item->data(Qt::UserRole).toString().toStdString());
}

void CurateWidget::on_upload_png() {
    if (!current_set_.has_value()) return;
    const QString path = QFileDialog::getOpenFileName(this, "Upload PNG to Set", QString(), "PNG Images (*.png)");
    if (path.isEmpty()) return;
    upload_png_file(path);
}

void CurateWidget::upload_png_file(const QString& path) {
    if (!current_set_.has_value() || path.isEmpty()) return;
    QByteArray png_bytes;
    QImage img(path);
    if (!img.isNull()) {
        // Normalize to 8-bit RGB/RGBA PNG so 16-bit HEVC-extracted or indexed PNGs
        // pass the stdlib control server's 8-bit PNG decoder cleanly.
        const QImage norm = img.convertToFormat(
            img.hasAlphaChannel() ? QImage::Format_RGBA8888 : QImage::Format_RGB888);
        QBuffer buf(&png_bytes);
        buf.open(QIODevice::WriteOnly);
        norm.save(&buf, "PNG");
    } else {
        QFile fh(path);
        if (!fh.open(QIODevice::ReadOnly)) {
            set_status("Could not open PNG file.");
            return;
        }
        png_bytes = fh.readAll();
    }
    const std::string safe_name = sanitize_upload_name(QFileInfo(path).fileName().toStdString());
    const std::string set_id = current_set_->id;

    // Server reads X-Image-Name header with raw image/png bytes (control/src/artlab/server.py).
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + set_image_upload_url(set_id))));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "image/png");
    req.setRawHeader(kImageNameHeaderTitle, QByteArray::fromStdString(safe_name));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));

    QPointer<CurateWidget> guard(this);
    auto* reply = nam_.post(req, png_bytes);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, set_id]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray resp_body = reply->readAll();
        QString err = ok ? QString() : reply->errorString();
        if (!ok && !resp_body.isEmpty()) {
            const auto doc = QJsonDocument::fromJson(resp_body);
            if (doc.isObject() && doc.object().contains("error")) {
                err = doc.object().value("error").toString(err);
            }
        }
        reply->deleteLater();
        if (!guard) return;
        if (!ok) {
            guard->set_status("PNG upload failed: " + err);
            return;
        }
        guard->set_status("Uploaded PNG into set.");
        guard->load_set_detail(set_id);
        guard->refresh_all();
    });
}

void CurateWidget::on_image_selected() {
    const auto img = selected_image();
    if (!img.has_value()) return;
    image_meta_label_->setText(
        QString("%1 · %2×%3 · bucket=%4")
            .arg(QString::fromStdString(img->name))
            .arg(img->width)
            .arg(img->height)
            .arg(QString::fromStdString(bucket_id(img->bucket))));
    caption_edit_->setPlainText(QString::fromStdString(img->caption));
    QStringList tlist;
    for (const auto& t : img->tags) tlist << QString::fromStdString(t);
    tags_edit_->setText(tlist.join(", "));
    rating_spin_->setValue(img->has_overseer_rating ? img->overseer_rating : 3);
    load_image_preview(*img);
}

void CurateWidget::on_save_caption() {
    const auto img = selected_image();
    if (!current_set_.has_value() || !img.has_value()) return;
    const std::string set_id = current_set_->id;
    post_json_str(set_url(set_id) + "/caption",
                  caption_request_json(img->name, caption_edit_->toPlainText().toStdString()),
                  [this, set_id](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Caption save failed: " + err);
                      else {
                          set_status("Caption saved.");
                          load_set_detail(set_id);
                      }
                  });
}

void CurateWidget::on_save_tags() {
    const auto img = selected_image();
    if (!current_set_.has_value() || !img.has_value()) return;
    const std::string set_id = current_set_->id;
    post_json_str(set_url(set_id) + "/tags",
                  tags_request_json(img->name, split_tags(tags_edit_->text())),
                  [this, set_id](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Tags save failed: " + err);
                      else {
                          set_status("Tags saved.");
                          load_set_detail(set_id);
                      }
                  });
}

void CurateWidget::on_save_rating() {
    const auto img = selected_image();
    if (!current_set_.has_value() || !img.has_value()) return;
    const int rating = rating_spin_->value();
    if (!is_valid_rating(rating)) return;
    const std::string set_id = current_set_->id;
    post_json_str(set_url(set_id) + "/rating",
                  rating_request_json(img->name, rating),
                  [this, set_id](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Rating save failed: " + err);
                      else {
                          set_status("Overseer rating saved.");
                          load_set_detail(set_id);
                      }
                  });
}

void CurateWidget::on_move_bucket(int bucket_idx) {
    const auto img = selected_image();
    if (!current_set_.has_value() || !img.has_value()) return;
    const Bucket target = (bucket_idx == 1) ? Bucket::Kept : (bucket_idx == 2 ? Bucket::Rejected : Bucket::Inbox);
    const std::string set_id = current_set_->id;
    post_json_str(set_url(set_id) + "/move",
                  move_request_json(img->name, target),
                  [this, set_id, target](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Move failed: " + err);
                      else {
                          set_status("Moved image to " + QString::fromStdString(bucket_id(target)));
                          load_set_detail(set_id);
                      }
                  });
}

void CurateWidget::on_check_warnings() {
    if (!current_set_.has_value()) return;
    get_raw(set_warnings_url(current_set_->id), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) set_status("Warnings request failed: " + err);
        else apply_warnings_json(bytes.toStdString());
    });
}

void CurateWidget::on_check_diversity() {
    if (!current_set_.has_value()) return;
    get_raw(set_diversity_url(current_set_->id), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) set_status("Diversity request failed: " + err);
        else apply_diversity_json(bytes.toStdString());
    });
}

void CurateWidget::on_promote_set() {
    if (!current_set_.has_value()) return;
    post_json_str(set_url(current_set_->id) + "/promote",
                  promote_request_json(promote_adult_check_->isChecked()),
                  [this](bool ok, const std::string&, const QString& err) {
                      if (!ok) set_status("Promote failed: " + err);
                      else set_status("Promoted kept images to training manifest.");
                  });
}

void CurateWidget::on_refresh_catalog() {
    const std::string state_filter = catalog_state_combo_->currentData().toString().toStdString();
    get_raw(catalog_images_url(state_filter, 200),
            [this](bool ok, const QByteArray& bytes, const QString& err) {
                if (!ok) {
                    catalog_status_label_->setText("Catalog unavailable (broker offline or empty): " + err);
                    return;
                }
                apply_catalog_images_json(bytes.toStdString());
                catalog_status_label_->setText(
                    QString("Loaded %1 catalog image(s).").arg(catalog_images_.size()));
            });
}

void CurateWidget::on_adult_review(const QString& state) {
    const int row = catalog_table_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= catalog_images_.size()) return;
    const std::string id = catalog_images_[static_cast<size_t>(row)].id;
    post_json_str(catalog_adult_review_url(id), adult_review_request_json(state.toStdString()),
                  [this, state](bool ok, const std::string&, const QString& err) {
                      if (!ok) catalog_status_label_->setText("Adult review failed: " + err);
                      else {
                          catalog_status_label_->setText("Adult review set to " + state);
                          on_refresh_catalog();
                      }
                  });
}

void CurateWidget::on_export_dataset() {
    std::vector<std::string> ids;
    for (const auto& idx : catalog_table_->selectionModel()->selectedRows()) {
        if (idx.row() >= 0 && static_cast<size_t>(idx.row()) < catalog_images_.size()) {
            ids.push_back(catalog_images_[static_cast<size_t>(idx.row())].id);
        }
    }
    if (ids.empty()) {
        catalog_status_label_->setText("Select one or more catalog rows to export.");
        return;
    }
    const std::string name_raw = export_name_edit_->text().trimmed().toStdString();
    const std::optional<std::string> name_opt = name_raw.empty() ? std::nullopt : std::optional<std::string>(name_raw);
    post_json_str(catalog_datasets_url(),
                  dataset_export_request_json(ids,
                                              purpose_combo_->currentText().toStdString(),
                                              name_opt,
                                              trigger_edit_->text().trimmed().toStdString(),
                                              export_adult_check_->isChecked()),
                  [this](bool ok, const std::string&, const QString& err) {
                      if (!ok) catalog_status_label_->setText("Dataset export failed: " + err);
                      else catalog_status_label_->setText("Dataset export requested.");
                  });
}

#if RP_CURATE_HAS_CORE_SCREEN
CurateScreen::CurateScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor CurateScreen::descriptor() const {
    return {
        "curate",
        "Curate",
        "Creation & Pipeline",
        "Art sets inbox/kept/rejected triage, captions, ratings, promote, and catalog curation",
    };
}

QWidget* CurateScreen::widget() {
    if (!widget_) widget_ = new CurateWidget(parent_);
    return widget_;
}

void CurateScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new CurateWidget(parent_);
#if RP_CURATE_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &CurateWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void CurateScreen::on_activated(const rp::dashboard::NavigationRequest& /*request*/) {
    if (!widget_) return;
#if RP_CURATE_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    widget_->refresh_all();
}

void CurateScreen::on_deactivated() {}
#endif

}  // namespace rp::dashboard::curate
