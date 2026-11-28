#include "economy_screen.hpp"

#include <QDate>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QJsonObject>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::economy {

EconomyWidget::EconomyWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void EconomyWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  auto* top = new QHBoxLayout();
  auto* reload_btn = new QPushButton("Reload /economy", this);
  connect(reload_btn, &QPushButton::clicked, this, [this] { reload(); });
  top->addWidget(reload_btn);
  top->addStretch();
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);
  summary_ = new QLabel(this);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  entries_table_ = new QTableWidget(0, 6, this);
  entries_table_->setHorizontalHeaderLabels({"Date", "SKU", "Kind", "Units", "Price", "Note"});
  entries_table_->horizontalHeader()->setStretchLastSection(true);
  layout->addWidget(entries_table_);

  layout->addWidget(new QLabel("Record an entry (POST /economy/entries)", this));
  sku_box_ = new QComboBox(this);
  sku_box_->addItems({"base", "ao_dlc", "steam_direct", "other"});
  kind_box_ = new QComboBox(this);
  kind_box_->addItems({"sale", "cost"});
  date_edit_ = new QLineEdit(QDate::currentDate().toString(Qt::ISODate), this);
  units_edit_ = new QLineEdit("1", this);
  dollars_edit_ = new QLineEdit("0.00", this);
  note_edit_ = new QLineEdit(this);
  auto* record_btn = new QPushButton("Record", this);
  form_message_ = new QLabel(this);
  layout->addWidget(sku_box_);
  layout->addWidget(kind_box_);
  layout->addWidget(date_edit_);
  layout->addWidget(units_edit_);
  layout->addWidget(dollars_edit_);
  layout->addWidget(note_edit_);
  layout->addWidget(record_btn);
  layout->addWidget(form_message_);

  connect(record_btn, &QPushButton::clicked, this, [this] {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
    if (!api_) return;
    bool ok = false;
    const int64_t units = units_edit_->text().toLongLong(&ok);
    const auto payload = build_entry_payload(sku_box_->currentText().toStdString(),
                                             kind_box_->currentText().toStdString(),
                                             date_edit_->text().toStdString(), ok ? units : 1,
                                             dollars_edit_->text().toStdString(),
                                             note_edit_->text().toStdString());
    const QJsonObject obj = QJsonDocument::fromJson(
                                QString::fromStdString(json_lite::dump(payload)).toUtf8())
                                .object();
    api_->post_json("/economy/entries", obj, [this](const ApiResponse& resp) {
      if (!resp.ok) {
        form_message_->setText("entry failed: " + resp.error);
        return;
      }
      form_message_->setText("Entry recorded.");
      reload();
    });
#endif
  });
}

void EconomyWidget::set_api(ApiClient* api) { api_ = api; }

void EconomyWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Loading the cost ledger…"));
  ++in_flight_;
  api_->get_json("/economy", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      error_label_->setText("ledger failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      error_label_->setText("economy: invalid JSON");
      return;
    }
    Ledger ledger;
    if (!parse_ledger(root, ledger)) {
      error_label_->setText("economy: unexpected shape");
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    error_label_->clear();
    set_ledger(ledger);
  });
#endif
}

void EconomyWidget::set_ledger(const Ledger& ledger) {
  ledger_ = ledger;
  loaded_ = true;
  render();
}

void EconomyWidget::render() {
  if (!loaded_) return;
  summary_->setText(QString::fromStdString(
      "Gross " + money(ledger_.gross_cents) + " · cost " + money(ledger_.cost_cents) +
      " · net " + money(ledger_.net_cents) + " · " + std::to_string(ledger_.entries.size()) +
      " entries · " + std::to_string(ledger_.by_sku.size()) + " active SKUs"));
  entries_table_->setRowCount(static_cast<int>(ledger_.entries.size()));
  for (int i = 0; i < static_cast<int>(ledger_.entries.size()); ++i) {
    const auto& e = ledger_.entries[i];
    entries_table_->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(e.date)));
    entries_table_->setItem(i, 1, new QTableWidgetItem(QString::fromStdString(e.sku)));
    entries_table_->setItem(i, 2, new QTableWidgetItem(QString::fromStdString(e.kind)));
    entries_table_->setItem(i, 3, new QTableWidgetItem(QString::number(e.units)));
    entries_table_->setItem(i, 4, new QTableWidgetItem(QString::fromStdString(money(e.price_cents))));
    entries_table_->setItem(i, 5, new QTableWidgetItem(QString::fromStdString(e.note)));
  }
}

#if RP_DASHBOARD_ECONOMY_HAS_SCREEN_IFACE
EconomyScreen::EconomyScreen(QWidget* parent) { widget_ = new EconomyWidget(parent); }

rp::dashboard::ScreenDescriptor EconomyScreen::descriptor() const {
  return {"economy", "Economy", "Command & Telemetry",
          "Monetization ledger: gross/cost/net, SKU bars, manual entries"};
}

void EconomyScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void EconomyScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::economy
