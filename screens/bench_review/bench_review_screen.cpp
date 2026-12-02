#include "bench_review_screen.hpp"

#include <QAbstractItemView>
#include <QColor>
#include <QHeaderView>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QPainter>
#include <QPaintEvent>
#include <QPen>
#include <QPolygonF>
#include <QPushButton>
#include <QSizePolicy>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::bench_review {

namespace {

QString qs(const std::string& s) { return QString::fromStdString(s); }

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
QString encode_query(const QString& path, const std::vector<std::pair<QString, QString>>& pairs) {
  QUrl url(path);
  QString query;
  for (size_t i = 0; i < pairs.size(); ++i) {
    if (i) query += QLatin1Char('&');
    query += QString::fromUtf8(QUrl::toPercentEncoding(pairs[i].first));
    query += QLatin1Char('=');
    query += QString::fromUtf8(QUrl::toPercentEncoding(pairs[i].second));
  }
  url.setQuery(query);
  return url.toString(QUrl::FullyEncoded);
}
#endif

}  // namespace

class TrendChart : public QWidget {
 public:
  explicit TrendChart(QWidget* parent = nullptr) : QWidget(parent) {
    setMinimumHeight(140);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  }

  void set_series(const std::vector<TrendPoint>& dev, const std::vector<TrendPoint>& ev) {
    dev_ = dev;
    eval_ = ev;
    update();
  }

 protected:
  void paintEvent(QPaintEvent*) override {
    QPainter p(this);
    p.fillRect(rect(), QColor("#16131f"));
    p.setRenderHint(QPainter::Antialiasing, true);
    draw_line(p, dev_, QColor("#7ee787"));
    draw_line(p, eval_, QColor("#79c0ff"));
    p.setPen(QColor("#8f9bb3"));
    p.drawText(8, 16, QStringLiteral("DEV"));
    p.setPen(QColor("#79c0ff"));
    p.drawText(48, 16, QStringLiteral("EVAL"));
  }

 private:
  void draw_line(QPainter& p, const std::vector<TrendPoint>& pts, const QColor& color) {
    if (pts.size() < 2) return;
    double lo = pts[0].value, hi = pts[0].value;
    for (const auto& pt : pts) {
      lo = std::min(lo, pt.value);
      hi = std::max(hi, pt.value);
    }
    if (hi - lo < 1e-9) {
      hi += 0.01;
      lo -= 0.01;
    }
    const int n = static_cast<int>(pts.size());
    const QRect r = rect().adjusted(12, 24, -12, -12);
    QPolygonF poly;
    for (int i = 0; i < n; ++i) {
      const double x = r.left() + (r.width() * i) / static_cast<double>(n - 1);
      const double y = r.bottom() - (pts[static_cast<size_t>(i)].value - lo) / (hi - lo) * r.height();
      poly << QPointF(x, y);
    }
    p.setPen(QPen(color, 2));
    p.drawPolyline(poly);
  }

  std::vector<TrendPoint> dev_;
  std::vector<TrendPoint> eval_;
};

BenchReviewWidget::BenchReviewWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BenchReviewWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  auto* top = new QHBoxLayout();
  metric_ = new QComboBox(this);
  base_ = new QComboBox(this);
  auto* reload_btn = new QPushButton(QStringLiteral("Reload"), this);
  connect(reload_btn, &QPushButton::clicked, this, [this] { reload(); });
  connect(metric_, &QComboBox::currentTextChanged, this, [this](const QString&) { request_trends(); });
  connect(base_, &QComboBox::currentTextChanged, this, [this](const QString&) { request_deltas(); });
  top->addWidget(new QLabel(QStringLiteral("Metric"), this));
  top->addWidget(metric_);
  top->addWidget(new QLabel(QStringLiteral("Base"), this));
  top->addWidget(base_);
  top->addWidget(reload_btn);
  top->addStretch();
  layout->addLayout(top);

  auto* split = new QSplitter(Qt::Horizontal, this);
  run_table_ = new QTableWidget(0, 5, this);
  run_table_->setHorizontalHeaderLabels(
      {QStringLiteral("Run"), QStringLiteral("DEV"), QStringLiteral("EVAL"),
       QStringLiteral("Sheets"), QStringLiteral("Base")});
  run_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  run_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  run_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  run_table_->horizontalHeader()->setStretchLastSection(true);
  connect(run_table_, &QTableWidget::itemSelectionChanged, this, [this] { on_run_selected(); });
  split->addWidget(run_table_);

  tabs_ = new QTabWidget(this);
  auto* trend_page = new QWidget(tabs_);
  auto* trend_layout = new QVBoxLayout(trend_page);
  chart_ = new TrendChart(trend_page);
  trend_table_ = new QTableWidget(0, 4, trend_page);
  trend_table_->setHorizontalHeaderLabels(
      {QStringLiteral("Run"), QStringLiteral("Split"), QStringLiteral("Value"), QStringLiteral("Order")});
  trend_table_->horizontalHeader()->setStretchLastSection(true);
  trend_layout->addWidget(chart_);
  trend_layout->addWidget(trend_table_);
  tabs_->addTab(trend_page, QStringLiteral("Trends"));

  delta_table_ = new QTableWidget(0, 6, tabs_);
  delta_table_->setHorizontalHeaderLabels(
      {QStringLiteral("Split"), QStringLiteral("Shot"), QStringLiteral("File"), QStringLiteral("Run"),
       QStringLiteral("Base"), QStringLiteral("Δ dino_cos")});
  delta_table_->horizontalHeader()->setStretchLastSection(true);
  tabs_->addTab(delta_table_, QStringLiteral("dino_cos deltas"));

  auto* sheet_page = new QWidget(tabs_);
  auto* sheet_layout = new QHBoxLayout(sheet_page);
  sheet_list_ = new QListWidget(sheet_page);
  sheet_view_ = new QLabel(sheet_page);
  sheet_view_->setAlignment(Qt::AlignCenter);
  sheet_view_->setMinimumSize(320, 180);
  sheet_view_->setStyleSheet(QStringLiteral("background:#111; color:#8f9bb3;"));
  sheet_view_->setText(QStringLiteral("Select a sheet"));
  connect(sheet_list_, &QListWidget::currentTextChanged, this,
          [this](const QString& file) { if (!file.isEmpty()) request_sheet(file); });
  sheet_layout->addWidget(sheet_list_, 1);
  sheet_layout->addWidget(sheet_view_, 3);
  tabs_->addTab(sheet_page, QStringLiteral("Sheets"));

  split->addWidget(tabs_);
  split->setStretchFactor(0, 1);
  split->setStretchFactor(1, 2);
  layout->addWidget(split);
}

void BenchReviewWidget::set_api(ApiClient* api) { api_ = api; }

void BenchReviewWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Loading runs…"));
  ++in_flight_;
  api_->get_json(QStringLiteral("/bench-review/runs"), [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      return;
    }
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      status_strip_->set_error(QStringLiteral("Invalid runs JSON"));
      return;
    }
    RunList list;
    if (!parse_run_list(root, list)) {
      status_strip_->set_error(QStringLiteral("Unexpected runs payload"));
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    set_runs(list);
    if (list.runs.empty()) {
      status_strip_->set_empty(QStringLiteral("No scored runs"),
                               QStringLiteral("Style-lab folders live under temp/ref-frames/runs/."));
    }
  });
#endif
}

void BenchReviewWidget::set_runs(const RunList& list) {
  runs_ = list;
  const QString keep_metric = metric_->currentText();
  const QString keep_base = base_->currentText();
  metric_->blockSignals(true);
  base_->blockSignals(true);
  metric_->clear();
  base_->clear();
  if (runs_.metrics.empty()) {
    metric_->addItem(QStringLiteral("composite_score"));
    metric_->addItem(QStringLiteral("dino_cos"));
  } else {
    for (const auto& m : runs_.metrics) metric_->addItem(qs(m));
  }
  const int mi = metric_->findText(keep_metric);
  if (mi >= 0) metric_->setCurrentIndex(mi);
  base_->addItem(QString());
  for (const auto& row : runs_.runs) base_->addItem(qs(row.name));
  const int bi = base_->findText(keep_base);
  if (bi >= 0) base_->setCurrentIndex(bi);
  metric_->blockSignals(false);
  base_->blockSignals(false);
  fill_run_table();
  request_trends();
  if (run_table_->rowCount() > 0 && run_table_->selectedItems().isEmpty()) {
    run_table_->selectRow(0);
  }
}

void BenchReviewWidget::fill_run_table() {
  run_table_->setRowCount(static_cast<int>(runs_.runs.size()));
  for (int i = 0; i < static_cast<int>(runs_.runs.size()); ++i) {
    const auto& row = runs_.runs[static_cast<size_t>(i)];
    auto* name = new QTableWidgetItem(qs(row.name));
    name->setData(Qt::UserRole, qs(row.name));
    run_table_->setItem(i, 0, name);
    run_table_->setItem(i, 1, new QTableWidgetItem(qs(format_score(row.dev.get("composite_score")))));
    run_table_->setItem(i, 2, new QTableWidgetItem(qs(format_score(row.eval.get("composite_score")))));
    run_table_->setItem(i, 3, new QTableWidgetItem(QString::number(row.n_sheets)));
    run_table_->setItem(i, 4, new QTableWidgetItem(qs(row.base)));
  }
}

void BenchReviewWidget::set_trends(const TrendSeries& series) {
  trends_ = series;
  chart_->set_series(trends_.dev, trends_.eval);
  fill_trend_table();
}

void BenchReviewWidget::fill_trend_table() {
  const int n = static_cast<int>(trends_.dev.size() + trends_.eval.size());
  trend_table_->setRowCount(n);
  int r = 0;
  auto add = [&](const std::vector<TrendPoint>& pts, const QString& split) {
    for (size_t i = 0; i < pts.size(); ++i) {
      trend_table_->setItem(r, 0, new QTableWidgetItem(qs(pts[i].name)));
      trend_table_->setItem(r, 1, new QTableWidgetItem(split));
      trend_table_->setItem(r, 2, new QTableWidgetItem(qs(format_score(pts[i].value))));
      trend_table_->setItem(r, 3, new QTableWidgetItem(QString::number(static_cast<int>(i) + 1)));
      ++r;
    }
  };
  add(trends_.dev, QStringLiteral("dev"));
  add(trends_.eval, QStringLiteral("eval"));
}

void BenchReviewWidget::set_deltas(const DeltaTable& table) {
  deltas_ = table;
  fill_delta_table();
}

void BenchReviewWidget::fill_delta_table() {
  const int n = static_cast<int>(deltas_.dev.size() + deltas_.eval.size());
  delta_table_->setRowCount(n);
  int r = 0;
  auto add = [&](const std::vector<DeltaRow>& rows, const QString& split) {
    for (const auto& row : rows) {
      delta_table_->setItem(r, 0, new QTableWidgetItem(split));
      delta_table_->setItem(r, 1, new QTableWidgetItem(qs(row.shot)));
      delta_table_->setItem(r, 2, new QTableWidgetItem(qs(row.file)));
      delta_table_->setItem(r, 3, new QTableWidgetItem(qs(format_score(row.run))));
      delta_table_->setItem(r, 4, new QTableWidgetItem(qs(format_score(row.base))));
      delta_table_->setItem(r, 5, new QTableWidgetItem(qs(format_delta(row.delta))));
      ++r;
    }
  };
  add(deltas_.dev, QStringLiteral("dev"));
  add(deltas_.eval, QStringLiteral("eval"));
}

void BenchReviewWidget::fill_sheet_list() {
  sheet_list_->clear();
  for (const auto& item : sheets_.sheets) sheet_list_->addItem(qs(item.file));
  if (sheet_list_->count() == 0) {
    sheet_view_->setPixmap(QPixmap());
    sheet_view_->setText(QStringLiteral("No comparison sheets in this run"));
  }
}

QString BenchReviewWidget::selected_run() const {
  const auto items = run_table_->selectedItems();
  if (items.isEmpty()) return {};
  const auto* cell = run_table_->item(items.first()->row(), 0);
  return cell ? cell->data(Qt::UserRole).toString() : QString();
}

QString BenchReviewWidget::selected_base() const { return base_->currentText(); }

QString BenchReviewWidget::selected_metric() const {
  const QString m = metric_->currentText();
  return m.isEmpty() ? QStringLiteral("composite_score") : m;
}

void BenchReviewWidget::on_run_selected() {
  const QString run = selected_run();
  if (run.isEmpty()) return;
  if (selected_base().isEmpty()) {
    for (const auto& row : runs_.runs) {
      if (qs(row.name) == run && !row.base.empty()) {
        const int i = base_->findText(qs(row.base));
        if (i >= 0) {
          base_->setCurrentIndex(i);
          break;
        }
      }
    }
  }
  request_deltas();
  request_sheets();
}

void BenchReviewWidget::request_trends() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const QString path = encode_query(QStringLiteral("/bench-review/trends"),
                                    {{QStringLiteral("metric"), selected_metric()},
                                     {QStringLiteral("split"), QStringLiteral("both")}});
  api_->get_json(path, [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    TrendSeries series;
    if (parse_trends(root, series)) set_trends(series);
  });
#endif
}

void BenchReviewWidget::request_deltas() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const QString run = selected_run();
  const QString base = selected_base();
  if (run.isEmpty() || base.isEmpty() || run == base) {
    set_deltas({});
    return;
  }
  const QString path = encode_query(QStringLiteral("/bench-review/deltas"),
                                    {{QStringLiteral("run"), run}, {QStringLiteral("base"), base}});
  api_->get_json(path, [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    DeltaTable table;
    if (parse_deltas(root, table)) set_deltas(table);
  });
#endif
}

void BenchReviewWidget::request_sheets() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const QString run = selected_run();
  if (run.isEmpty()) {
    sheets_ = {};
    fill_sheet_list();
    return;
  }
  const QString path = encode_query(QStringLiteral("/bench-review/sheets"), {{QStringLiteral("run"), run}});
  api_->get_json(path, [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    SheetList list;
    if (parse_sheets(root, list)) {
      sheets_ = list;
      fill_sheet_list();
    }
  });
#endif
}

void BenchReviewWidget::request_sheet(const QString& file) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const QString run = selected_run();
  if (run.isEmpty() || file.isEmpty()) return;
  const QString path = encode_query(QStringLiteral("/bench-review/sheet"),
                                    {{QStringLiteral("run"), run}, {QStringLiteral("file"), file}});
  api_->get_bytes(path, [this](const ApiResponse& resp) {
    if (!resp.ok) {
      sheet_view_->setPixmap(QPixmap());
      sheet_view_->setText(QStringLiteral("Sheet failed to load"));
      return;
    }
    QPixmap pm;
    if (!pm.loadFromData(resp.raw_body)) {
      sheet_view_->setText(QStringLiteral("Not an image"));
      return;
    }
    sheet_view_->setPixmap(pm.scaled(sheet_view_->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation));
  });
#else
  (void)file;
#endif
}

#if RP_DASHBOARD_BENCH_REVIEW_HAS_SCREEN_IFACE
BenchReviewScreen::BenchReviewScreen(QWidget* parent) { widget_ = new BenchReviewWidget(parent); }

rp::dashboard::ScreenDescriptor BenchReviewScreen::descriptor() const {
  return {"bench-review", "Bench Review", "Creation & Pipeline",
          "Read-only style-lab run browser: score trends, per-shot dino_cos deltas, sheets"};
}

void BenchReviewScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  widget_->set_api(ctx.api);
}

void BenchReviewScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::bench_review
