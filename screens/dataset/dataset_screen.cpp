#include "dataset_screen.hpp"

#include <QGridLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPointer>
#include <QPushButton>
#include <QTableWidget>
#include <QUrl>
#include <QVBoxLayout>

namespace rp::dashboard::dataset {

DatasetWidget::DatasetWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void DatasetWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    auto* top_row = new QHBoxLayout();
    dataset_edit_ = new QLineEdit(this);
    dataset_edit_->setPlaceholderText("Optional dataset version id (blank = full catalog)");
    auto* refresh_btn = new QPushButton("Load Stats", this);
    top_row->addWidget(new QLabel("Dataset scope:", this));
    top_row->addWidget(dataset_edit_, 1);
    top_row->addWidget(refresh_btn);
    root->addLayout(top_row);

    scope_label_ = new QLabel("Catalog stats not loaded yet.", this);
    root->addWidget(scope_label_);

    pass_rate_banner_ = new QLabel(this);
    pass_rate_banner_->setWordWrap(true);
    pass_rate_banner_->hide();
    root->addWidget(pass_rate_banner_);

    allowlist_banner_ = new QLabel(this);
    allowlist_banner_->setWordWrap(true);
    allowlist_banner_->setStyleSheet("color: #d9534f; font-weight: bold;");
    allowlist_banner_->hide();
    root->addWidget(allowlist_banner_);

    summary_label_ = new QLabel(this);
    summary_label_->setWordWrap(true);
    root->addWidget(summary_label_);

    auto make_table = [this](const QString& col1) {
        auto* tbl = new QTableWidget(0, 2, this);
        tbl->setHorizontalHeaderLabels({col1, "Count"});
        tbl->verticalHeader()->setVisible(false);
        tbl->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
        tbl->horizontalHeader()->setSectionResizeMode(1, QHeaderView::ResizeToContents);
        tbl->setEditTriggers(QAbstractItemView::NoEditTriggers);
        return tbl;
    };

    auto* grid = new QGridLayout();
    auto wrap_box = [this](const QString& title, QTableWidget* tbl) {
        auto* box = new QGroupBox(title, this);
        auto* lay = new QVBoxLayout(box);
        lay->addWidget(tbl);
        return box;
    };

    review_table_ = make_table("Review State");
    tier_table_ = make_table("Content Tier");
    media_table_ = make_table("Media Type");
    tags_table_ = make_table("Tag");
    blockers_table_ = make_table("Blocking Tag");
    skip_table_ = make_table("Skip Rule");

    grid->addWidget(wrap_box("By Review State", review_table_), 0, 0);
    grid->addWidget(wrap_box("By Content Tier", tier_table_), 0, 1);
    grid->addWidget(wrap_box("By Media Type", media_table_), 0, 2);
    grid->addWidget(wrap_box("Top Tags", tags_table_), 1, 0);
    grid->addWidget(wrap_box("Blocking Tags", blockers_table_), 1, 1);
    grid->addWidget(wrap_box("Skip Log", skip_table_), 1, 2);
    root->addLayout(grid, 1);

    status_label_ = new QLabel(this);
    status_label_->setWordWrap(true);
    root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->insertWidget(0, status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { refresh(); });

    connect(refresh_btn, &QPushButton::clicked, this, &DatasetWidget::on_refresh_clicked);
    connect(dataset_edit_, &QLineEdit::returnPressed, this, &DatasetWidget::on_refresh_clicked);
}

void DatasetWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_DATASET_HAS_API_CLIENT
void DatasetWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void DatasetWidget::on_refresh_clicked() {
    refresh();
}

void DatasetWidget::refresh() {
    const std::string raw_ds = dataset_edit_->text().trimmed().toStdString();
    const std::optional<std::string> ds = raw_ds.empty() ? std::nullopt : std::optional<std::string>(raw_ds);
    const std::string path = catalog_stats_url(ds);

    QPointer<DatasetWidget> guard(this);
#if RP_DATASET_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path), [guard](const rp::dashboard::ApiResponse& r) {
            if (!guard) return;
            if (!r.ok) {
                guard->in_flight_ = 0;
                guard->status_label_->setText("Catalog stats unavailable: " + r.error);
                emit guard->status_message("Catalog stats unavailable: " + r.error);
                guard->status_strip_->set_error(
                    QStringLiteral("Catalog stats unavailable: %1").arg(r.error));
                return;
            }
            if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) guard->status_strip_->settle();
            if (!guard->apply_stats_json(r.raw_body.toStdString())) {
                guard->status_label_->setText("Invalid JSON from /catalog/stats.");
                return;
            }
            guard->status_label_->setText("Loaded catalog stats.");
            emit guard->status_message("Loaded catalog stats.");
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string body = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (!guard) return;
        if (!ok) {
            guard->status_label_->setText("Catalog stats unavailable: " + err);
            return;
        }
        guard->apply_stats_json(body);
        guard->status_label_->setText("Loaded catalog stats.");
    });
}

bool DatasetWidget::apply_stats_json(const std::string& body) {
    CatalogStats parsed;
    if (!catalog_stats_from_json(body, parsed)) return false;
    stats_ = std::move(parsed);
    has_stats_ = true;
    render_stats();
    return true;
}

void DatasetWidget::fill_count_table(QTableWidget* table,
                                     const std::vector<std::pair<std::string, long long>>& rows) {
    table->setRowCount(static_cast<int>(rows.size()));
    for (size_t i = 0; i < rows.size(); ++i) {
        table->setItem(static_cast<int>(i), 0, new QTableWidgetItem(QString::fromStdString(rows[i].first)));
        table->setItem(static_cast<int>(i), 1, new QTableWidgetItem(QString::number(rows[i].second)));
    }
}

void DatasetWidget::fill_tag_table(QTableWidget* table, const std::vector<TagCount>& rows) {
    table->setRowCount(static_cast<int>(rows.size()));
    for (size_t i = 0; i < rows.size(); ++i) {
        table->setItem(static_cast<int>(i), 0, new QTableWidgetItem(QString::fromStdString(rows[i].tag)));
        table->setItem(static_cast<int>(i), 1, new QTableWidgetItem(QString::number(rows[i].count)));
    }
}

void DatasetWidget::render_stats() {
    scope_label_->setText(
        QString("%1: %2 · %3 images · filter list %4")
            .arg(QString::fromStdString(scope_label(stats_)),
                 QString::fromStdString(scope_meta(stats_)))
            .arg(stats_.images)
            .arg(QString::fromStdString(stats_.list_version.empty() ? "—" : stats_.list_version)));

    const QString pct = QString::fromStdString(pass_rate_percent(stats_.filter_pass_rate));
    if (pass_rate_below_alarm(stats_.filter_pass_rate)) {
        pass_rate_banner_->setStyleSheet("color: #d9534f; font-weight: bold;");
        pass_rate_banner_->setText("ALARM: Filter pass rate " + pct + " is below 90.0% threshold.");
    } else {
        pass_rate_banner_->setStyleSheet("color: #2ea043; font-weight: bold;");
        pass_rate_banner_->setText("Filter pass rate: " + pct + " (healthy >= 90.0%)");
    }
    pass_rate_banner_->show();

    if (has_allowlist_defect(stats_)) {
        QStringList items;
        for (const auto& t : stats_.allowlist_as_blocker) items << QString::fromStdString(t);
        allowlist_banner_->setText("DEFECT: Allowlist tags appearing as blockers: " + items.join(", "));
        allowlist_banner_->show();
    } else {
        allowlist_banner_->hide();
    }

    QString summary = QString("Missing captions: %1 · Near-dup clusters: %2")
                          .arg(stats_.missing_captions)
                          .arg(stats_.near_dup_clusters);
    if (stats_.widths.has_value()) {
        summary += QString(" · Width range: %1–%2 px")
                       .arg(stats_.widths->first)
                       .arg(stats_.widths->second);
    }
    if (stats_.aesthetic_waifu_v3.has_value()) {
        summary += QString(" · Waifu v3 mean: %1")
                       .arg(QString::fromStdString(fixed2(stats_.aesthetic_waifu_v3->mean)));
    }
    if (stats_.aesthetic_v25.has_value()) {
        summary += QString(" · Aesthetic v2.5 mean: %1")
                       .arg(QString::fromStdString(fixed2(stats_.aesthetic_v25->mean)));
    }
    summary_label_->setText(summary);

    fill_count_table(review_table_, sorted_counts(stats_.by_review_state));
    fill_count_table(tier_table_, sorted_counts(stats_.by_content_tier));
    fill_count_table(media_table_, sorted_counts(stats_.by_media_type));
    fill_tag_table(tags_table_, stats_.tag_histogram);
    fill_tag_table(blockers_table_, stats_.blocking_tags);
    fill_count_table(skip_table_, sorted_counts(stats_.skip_log_by_rule));
}

#if RP_DATASET_HAS_CORE_SCREEN
DatasetScreen::DatasetScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor DatasetScreen::descriptor() const {
    return {
        "dataset",
        "Dataset",
        "Dataset & Models",
        "Catalog stats histograms, aesthetic summaries, and dataset gate pass rate",
    };
}

QWidget* DatasetScreen::widget() {
    if (!widget_) widget_ = new DatasetWidget(parent_);
    return widget_;
}

void DatasetScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new DatasetWidget(parent_);
#if RP_DATASET_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &DatasetWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void DatasetScreen::on_activated(const rp::dashboard::NavigationRequest& /*request*/) {
    if (!widget_) return;
#if RP_DATASET_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    widget_->refresh();
}

void DatasetScreen::on_deactivated() {}
#endif

}  // namespace rp::dashboard::dataset
