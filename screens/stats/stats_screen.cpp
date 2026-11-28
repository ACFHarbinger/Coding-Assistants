#include "stats_screen.hpp"

#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QJsonObject>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::stats {

StatsWidget::StatsWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void StatsWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  auto* top = new QHBoxLayout();
  auto* reload_btn = new QPushButton("Reload /stats", this);
  connect(reload_btn, &QPushButton::clicked, this, [this] { reload(); });
  top->addWidget(reload_btn);
  top->addStretch();
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);
  summary_ = new QLabel(this);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  auto add_table = [&](const QString& title, QTableWidget** out) {
    auto* label = new QLabel(title, this);
    layout->addWidget(label);
    *out = new QTableWidget(0, 2, this);
    (*out)->setHorizontalHeaderLabels({"Label", "Count"});
    (*out)->horizontalHeader()->setStretchLastSection(true);
    layout->addWidget(*out);
  };
  add_table("Cards", &cards_table_);
  add_table("Allure bands", &bands_table_);

  encounters_table_ = new QTableWidget(0, 4, this);
  encounters_table_->setHorizontalHeaderLabels({"Encounter", "Wins", "Losses", "Win rate"});
  encounters_table_->horizontalHeader()->setStretchLastSection(true);
  layout->addWidget(new QLabel("Encounters", this));
  layout->addWidget(encounters_table_);

  layout->addWidget(new QLabel("Ingest telemetry (POST /stats/ingest)", this));
  ingest_text_ = new QLineEdit(this);
  ingest_text_->setPlaceholderText("pasted JSONL line(s) — optional");
  ingest_path_ = new QLineEdit(this);
  ingest_path_->setPlaceholderText("or local .jsonl path — optional");
  auto* ingest_btn = new QPushButton("Ingest", this);
  ingest_message_ = new QLabel(this);
  layout->addWidget(ingest_text_);
  layout->addWidget(ingest_path_);
  layout->addWidget(ingest_btn);
  layout->addWidget(ingest_message_);
  connect(ingest_btn, &QPushButton::clicked, this, [this] {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
    if (!api_) return;
    const auto payload = build_ingest_payload(ingest_text_->text().toStdString(),
                                              ingest_path_->text().toStdString());
    const QJsonObject obj = QJsonDocument::fromJson(
                                QString::fromStdString(json_lite::dump(payload)).toUtf8())
                                .object();
    api_->post_json("/stats/ingest", obj, [this](const ApiResponse& resp) {
      if (!resp.ok) {
        ingest_message_->setText("ingest failed: " + resp.error);
        return;
      }
      ingest_message_->setText("Telemetry ingested.");
      reload();
    });
#endif
  });
}

void StatsWidget::set_api(ApiClient* api) { api_ = api; }

void StatsWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Loading stats…"));
  ++in_flight_;
  api_->get_json("/stats", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      error_label_->setText("stats failed: " + resp.error);
      return;
    }
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      error_label_->setText("stats: invalid JSON");
      return;
    }
    StatsReport report;
    if (!parse_stats_report(root, report)) {
      error_label_->setText("stats: unexpected shape");
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    set_report(report);
    if (report.runs == 0 && report.events == 0) {
      status_strip_->set_empty(QStringLiteral("No telemetry yet"),
                               QStringLiteral("Ingest JSONL with \"just stats-ingest\" or wait for a playtest run."));
    }
  });
#endif
}

void StatsWidget::set_report(const StatsReport& report) {
  report_ = report;
  loaded_ = true;
  render();
}

void StatsWidget::render() {
  if (!loaded_) return;
  summary_->setText(
      QString::fromStdString(std::to_string(report_.runs) + " runs · " +
                             std::to_string(report_.wins) + "W / " +
                             std::to_string(report_.losses) + "L · " +
                             std::to_string(report_.fights) + " fights · win rate " +
                             format_win_rate(report_.win_rate) + " · " +
                             std::to_string(report_.events) + " events (" +
                             std::to_string(report_.rejected_lines) + " rejected) · source " +
                             report_.source));
  auto fill = [](QTableWidget* table, const std::vector<std::pair<QString, QString>>& rows) {
    table->setRowCount(static_cast<int>(rows.size()));
    for (int i = 0; i < static_cast<int>(rows.size()); ++i) {
      table->setItem(i, 0, new QTableWidgetItem(rows[i].first));
      table->setItem(i, 1, new QTableWidgetItem(rows[i].second));
    }
  };
  std::vector<std::pair<QString, QString>> cards;
  for (const auto& c : report_.cards) {
    cards.emplace_back(QString::fromStdString(c.id), QString::number(c.count));
  }
  fill(cards_table_, cards);
  std::vector<std::pair<QString, QString>> bands;
  for (const auto& b : report_.bands) {
    bands.emplace_back("band " + QString::number(b.band), QString::number(b.count));
  }
  fill(bands_table_, bands);
  encounters_table_->setRowCount(static_cast<int>(report_.encounters.size()));
  for (int i = 0; i < static_cast<int>(report_.encounters.size()); ++i) {
    const auto& e = report_.encounters[i];
    encounters_table_->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(e.id)));
    encounters_table_->setItem(i, 1, new QTableWidgetItem(QString::number(e.wins)));
    encounters_table_->setItem(i, 2, new QTableWidgetItem(QString::number(e.losses)));
    encounters_table_->setItem(
        i, 3, new QTableWidgetItem(QString::fromStdString(format_encounter_rate(e.wins, e.losses))));
  }
}

#if RP_DASHBOARD_STATS_HAS_SCREEN_IFACE
StatsScreen::StatsScreen(QWidget* parent) {
  widget_ = new StatsWidget(parent);
}

rp::dashboard::ScreenDescriptor StatsScreen::descriptor() const {
  return {"stats", "Stats", "Command & Telemetry",
          "Local telemetry report: runs, win rate, cards, bands, encounters, ingest"};
}

void StatsScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void StatsScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::stats
