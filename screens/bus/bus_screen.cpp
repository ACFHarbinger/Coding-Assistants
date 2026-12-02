#include "bus_screen.hpp"

#include <QBrush>
#include <QColor>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::bus {

namespace {

QString qs(const std::string& s) { return QString::fromStdString(s); }

QTableWidgetItem* cell(const QString& text, bool highlight) {
  auto* item = new QTableWidgetItem(text);
  item->setFlags(item->flags() & ~Qt::ItemIsEditable);
  if (highlight) {
    // Explicit foreground so the warning row stays readable in light and dark themes.
    item->setBackground(QBrush(QColor(255, 214, 214)));
    item->setForeground(QBrush(QColor(80, 0, 0)));
  }
  return item;
}

}  // namespace

BusWidget::BusWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BusWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  auto* top = new QHBoxLayout();
  refresh_btn_ = new QPushButton("Refresh", this);
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { reload(); });
  top->addWidget(refresh_btn_);
  top->addStretch();
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);
  summary_ = new QLabel("Not loaded yet.", this);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  layout->addWidget(new QLabel("GPU slots", this));
  gpu_table_ = new QTableWidget(0, 5, this);
  gpu_table_->setHorizontalHeaderLabels({"Slot", "State", "Held by", "Since", "Claim"});
  gpu_table_->horizontalHeader()->setStretchLastSection(true);
  gpu_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  gpu_table_->setMaximumHeight(140);
  layout->addWidget(gpu_table_);

  layout->addWidget(new QLabel("Open claims (stale ones highlighted)", this));
  claims_table_ = new QTableWidget(0, 6, this);
  claims_table_->setHorizontalHeaderLabels({"Since", "Age", "Agent", "GPU", "Claim", "Line"});
  claims_table_->horizontalHeader()->setStretchLastSection(true);
  claims_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  layout->addWidget(claims_table_, 1);
}

void BusWidget::set_api(ApiClient* api) { api_ = api; }

void BusWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Reading the agent bus…"));
  api_->get_json("/bus/claims", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      error_label_->setText("bus failed: " + resp.error);
      return;
    }
    rp::dashboard::bus::json_lite::Value root;
    if (!rp::dashboard::bus::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      status_strip_->settle();
      error_label_->setText("bus: invalid JSON");
      return;
    }
    Report report;
    if (!parse_report(root, report)) {
      status_strip_->settle();
      error_label_->setText("bus: unexpected shape");
      return;
    }
    status_strip_->settle();
    error_label_->clear();
    set_report(report);
  });
#endif
}

void BusWidget::set_report(const Report& report) {
  report_ = report;
  loaded_ = true;
  render();
}

void BusWidget::render() {
  if (!loaded_) return;
  summary_->setText(qs(summary_line(report_) + " · " + report_.bus_path_name + ", " +
                       std::to_string(report_.posts) + " posts · stale after " +
                       format_age(report_.stale_after_minutes)));

  gpu_table_->setRowCount(static_cast<int>(report_.gpu_slots.size()));
  for (int i = 0; i < static_cast<int>(report_.gpu_slots.size()); ++i) {
    const auto& s = report_.gpu_slots[static_cast<size_t>(i)];
    gpu_table_->setItem(i, 0, cell(QString::number(s.slot), s.stale));
    gpu_table_->setItem(i, 1, cell(s.held ? "held" : "free", s.stale));
    gpu_table_->setItem(i, 2, cell(qs(s.holder), s.stale));
    gpu_table_->setItem(i, 3, cell(s.held ? qs(s.since + " (" + format_age(s.age_minutes) + ")") : "", s.stale));
    gpu_table_->setItem(i, 4, cell(qs(s.title), s.stale));
  }

  claims_table_->setRowCount(static_cast<int>(report_.open_claims.size()));
  for (int i = 0; i < static_cast<int>(report_.open_claims.size()); ++i) {
    const auto& c = report_.open_claims[static_cast<size_t>(i)];
    claims_table_->setItem(i, 0, cell(qs(c.ts) + (c.time_known ? "" : " (date only)"), c.stale));
    claims_table_->setItem(i, 1, cell(qs(format_age(c.age_minutes)) + (c.stale ? " STALE" : ""), c.stale));
    claims_table_->setItem(i, 2, cell(qs(c.agent_label.empty() ? c.agent : c.agent_label), c.stale));
    claims_table_->setItem(i, 3, cell(qs(slots_text(c.gpu_slot_ids)), c.stale));
    claims_table_->setItem(i, 4, cell(qs(c.title), c.stale));
    claims_table_->setItem(i, 5, cell(QString::number(c.line), c.stale));
  }
}

#if RP_DASHBOARD_BUS_HAS_SCREEN_IFACE
BusScreen::BusScreen(QWidget* parent) { widget_ = new BusWidget(parent); }

rp::dashboard::ScreenDescriptor BusScreen::descriptor() const {
  return {"bus", "Agent Bus", "Command & Telemetry",
          "Open claims, GPU slots and stale claims from the agent bus (read-only)"};
}

void BusScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void BusScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::bus
