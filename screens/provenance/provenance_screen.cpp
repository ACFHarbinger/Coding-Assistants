// Qt 6 Widgets Provenance screen (#229).
#include "provenance_screen.hpp"

#include <QComboBox>
#include <QHeaderView>
#include <QHBoxLayout>
#include <QLabel>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPushButton>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <utility>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::provenance {

ProvenanceWidget::ProvenanceWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void ProvenanceWidget::set_control_endpoint(const QString& base_url) {
  base_url_ = base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
}

std::vector<size_t> ProvenanceWidget::filtered_indices() const {
  return filter_row_indices(data_.rows, filter_edit_ ? filter_edit_->text().toStdString() : "");
}

void ProvenanceWidget::reload(int limit) {
  status_strip_->set_loading(QStringLiteral("Loading the provenance log…"));
  ++in_flight_;
  limit_ = limit;
  if (limit_combo_ && limit_combo_->currentData().toInt() != limit) {
    const int index = limit_combo_->findData(limit);
    if (index >= 0) limit_combo_->setCurrentIndex(index);
  }
  get_json(QStringLiteral("/provenance?limit=%1").arg(limit), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    ProvenanceData parsed;
    if (!parse_provenance_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /provenance"));
      return;
    }
    data_ = std::move(parsed);
    rebuild_table();
    emit rows_loaded(static_cast<int>(data_.rows.size()));
    if (data_.missing) {
      status_strip_->set_empty(QStringLiteral("No provenance log yet"),
                               QStringLiteral("A batch the overseer runs appends one row per asset; "
                                              "run a batch to see it here."));
    } else if (data_.rows.empty()) {
      status_strip_->set_empty(QStringLiteral("The provenance log is empty"),
                               QStringLiteral("Run a generation batch to append rows."));
    }
  });
}

void ProvenanceWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(limit_); });
  auto* toolbar = new QHBoxLayout();
  toolbar->addWidget(new QLabel(QStringLiteral("Filter:"), this));
  filter_edit_ = new QLineEdit(this);
  filter_edit_->setPlaceholderText(QStringLiteral("Filter by asset_id, workflow, seed, sha…"));
  filter_edit_->setClearButtonEnabled(true);
  toolbar->addWidget(filter_edit_, /*stretch*/ 1);
  toolbar->addWidget(new QLabel(QStringLiteral("Limit:"), this));
  limit_combo_ = new QComboBox(this);
  for (int value : {40, 100, 200}) {
    limit_combo_->addItem(QStringLiteral("%1 rows").arg(value), value);
  }
  limit_combo_->setCurrentIndex(0);
  toolbar->addWidget(limit_combo_);
  auto* refresh = new QPushButton(QStringLiteral("Refresh"), this);
  toolbar->addWidget(refresh);
  root->addLayout(toolbar);

  count_label_ = new QLabel(this);
  root->addWidget(count_label_);
  notice_label_ = new QLabel(this);
  notice_label_->setStyleSheet(QStringLiteral("color: #8a8078;"));
  root->addWidget(notice_label_);

  table_ = new QTableWidget(0, 4, this);
  table_->setHorizontalHeaderLabels({QStringLiteral("Asset & Seed"), QStringLiteral("Workflow"),
                                     QStringLiteral("Prompt SHA"), QStringLiteral("Recorded")});
  table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  root->addWidget(table_, /*stretch*/ 1);

  connect(filter_edit_, &QLineEdit::textChanged, this, [this] { rebuild_table(); });
  connect(limit_combo_, &QComboBox::currentIndexChanged, this, [this](int index) {
    Q_UNUSED(index);
    reload(limit_combo_->currentData().toInt());
  });
  connect(refresh, &QPushButton::clicked, this, [this] { reload(limit_); });
  connect(this, &ProvenanceWidget::error_occurred, this,
          [this](const QString& msg) { notice_label_->setText(msg); });
}

void ProvenanceWidget::rebuild_table() {
  const std::vector<size_t> indices = filtered_indices();
  table_->setRowCount(static_cast<int>(indices.size()));
  for (size_t row = 0; row < indices.size(); ++row) {
    const JsonValue& entry = data_.rows[indices[row]];
    auto* asset = new QTableWidgetItem(QString::fromStdString(format_asset(entry)));
    auto* workflow = new QTableWidgetItem(QString::fromStdString(format_workflow(entry)));
    auto* sha = new QTableWidgetItem(QString::fromStdString(format_prompt_sha(entry)));
    auto* recorded = new QTableWidgetItem(QString::fromStdString(format_recorded(entry)));
    table_->setItem(static_cast<int>(row), 0, asset);
    table_->setItem(static_cast<int>(row), 1, workflow);
    table_->setItem(static_cast<int>(row), 2, sha);
    table_->setItem(static_cast<int>(row), 3, recorded);
  }
  count_label_->setText(QStringLiteral("%1 / %2 rows").arg(indices.size()).arg(data_.rows.size()));
  if (data_.missing) {
    notice_label_->setText(
        QStringLiteral("No provenance log yet. A batch the overseer runs appends one row per asset."));
  } else if (data_.rows.empty()) {
    notice_label_->setText(QStringLiteral("The log is empty."));
  } else {
    notice_label_->setText(QString());
  }
}

void ProvenanceWidget::get_json(const QString& path, std::function<void(const QByteArray&)> on_ok) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  QNetworkReply* reply = nam_.get(request);
  connect(reply, &QNetworkReply::finished, this,
          [this, reply, path, on_ok = std::move(on_ok)] {
            const QByteArray body = reply->readAll();
            const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            reply->deleteLater();
            if (status >= 200 && status < 300) {
              on_ok(body);
            } else {
              in_flight_ = 0;
              const QString msg = status > 0
                  ? QStringLiteral("GET %1 failed (HTTP %2)").arg(path).arg(status)
                  : QStringLiteral("Cannot reach the control server (%1)").arg(reply->errorString());
              // Connection-level failures and 5xx paint the strip; plain 4xx on an
              // optional resource stays a local notice only (#252).
              if (status == 0 || status >= 500) status_strip_->set_error(msg);
              emit error_occurred(msg);
            }
          });
}

#if RP_PROVENANCE_HAS_SCREEN_IFACE
ProvenanceScreen::ProvenanceScreen(QWidget* parent) : widget_(new ProvenanceWidget(parent)) {}

rp::dashboard::ScreenDescriptor ProvenanceScreen::descriptor() const {
  return {"provenance", "Provenance", "Creation & Pipeline",
          "Read-only provenance log of the art runner."};
}

void ProvenanceScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  (void)ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
}

void ProvenanceScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  (void)request;
  widget_->reload(widget_->limit());
}
#endif

}  // namespace rp::dashboard::provenance
