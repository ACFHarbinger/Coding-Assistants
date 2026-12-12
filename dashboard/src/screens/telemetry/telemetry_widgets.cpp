// Painted telemetry widgets: sparkline, heat strip, fan chart, 3D cloud, live log.

#include "telemetry_widgets.hpp"

#include <QColor>
#include <QFont>
#include <QPainter>
#include <QPainterPath>
#include <QPen>

#include <algorithm>
#include <cmath>

#include "telemetry_theme.hpp"

namespace rp::dashboard::telemetry {

namespace {

QColor qc(theme::Rgb c) { return QColor(c.r, c.g, c.b); }

void fill_panel(QPainter& p, const QRect& r) {
  p.fillRect(r, qc(theme::kPanel));
  p.setPen(QPen(qc(theme::kGrid), 1));
  for (int x = r.left(); x <= r.right(); x += 24) p.drawLine(x, r.top(), x, r.bottom());
  for (int y = r.top(); y <= r.bottom(); y += 24) p.drawLine(r.left(), y, r.right(), y);
}

}  // namespace

SparklineWidget::SparklineWidget(QWidget* parent) : QWidget(parent) {
  setMinimumHeight(64);
}

void SparklineWidget::set_series(std::vector<double> values, std::string label) {
  values_ = std::move(values);
  label_ = std::move(label);
  update();
}

void SparklineWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(6, 6, -6, -6);
  fill_panel(p, r);
  if (values_.size() < 2) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no data"));
    return;
  }
  double lo = values_.front(), hi = values_.front();
  for (double v : values_) {
    lo = std::min(lo, v);
    hi = std::max(hi, v);
  }
  const double span = hi - lo;
  const double sx = r.width() / static_cast<double>(values_.size() - 1);
  QPainterPath path;
  for (std::size_t i = 0; i < values_.size(); ++i) {
    const double x = r.left() + i * sx;
    const double t = span > 0 ? (values_[i] - lo) / span : 0.5;
    const double y = r.bottom() - t * r.height();
    if (i == 0) path.moveTo(x, y);
    else path.lineTo(x, y);
  }
  p.setPen(QPen(qc(theme::kCyan), 1.6));
  p.drawPath(path);
  p.setPen(qc(theme::kDimText));
  p.drawText(r.adjusted(4, 2, -4, -2), Qt::AlignTop | Qt::AlignLeft,
             QString::fromStdString(label_));
}

HeatStripWidget::HeatStripWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(40); }

void HeatStripWidget::set_bins(std::vector<double> bins) {
  bins_ = std::move(bins);
  update();
}

void HeatStripWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  const QRect r = rect().adjusted(6, 6, -6, -6);
  fill_panel(p, r);
  if (bins_.empty()) return;
  const double bw = r.width() / static_cast<double>(bins_.size());
  for (std::size_t i = 0; i < bins_.size(); ++i) {
    const theme::Rgb c = theme::blend(theme::kMagenta, theme::kPanel, bins_[i]);
    p.fillRect(QRectF(r.left() + i * bw, r.top(), bw - 1.0, r.height()), qc(c));
  }
}

FanChartWidget::FanChartWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(64); }

void FanChartWidget::set_bands(std::vector<FanBand> bands) {
  bands_ = std::move(bands);
  update();
}

void FanChartWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(6, 6, -6, -6);
  fill_panel(p, r);
  if (bands_.empty()) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no data"));
    return;
  }
  double lo = bands_.front().lo, hi = bands_.front().hi;
  for (const auto& b : bands_) {
    lo = std::min(lo, b.lo);
    hi = std::max(hi, b.hi);
  }
  const double span = hi - lo;
  auto y_of = [&](double v) {
    const double t = span > 0 ? (v - lo) / span : 0.5;
    return r.bottom() - t * r.height();
  };
  for (std::size_t i = bands_.size(); i-- > 0;) {
    const FanBand& b = bands_[i];
    const double alpha = 0.12 + 0.5 * (1.0 - static_cast<double>(i) / bands_.size());
    p.fillRect(QRectF(r.left(), y_of(b.hi), r.width(), y_of(b.lo) - y_of(b.hi)),
               QColor(qc(theme::kCyan).red(), qc(theme::kCyan).green(), qc(theme::kCyan).blue(),
                      static_cast<int>(alpha * 255)));
  }
  p.setPen(QPen(qc(theme::kAmber), 1.6));
  p.drawLine(QPointF(r.left(), y_of(bands_.back().mid)), QPointF(r.right(), y_of(bands_.back().mid)));
}

CloudWidget::CloudWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(120); }

void CloudWidget::set_points(std::vector<Point2> points) {
  points_ = std::move(points);
  update();
}

void CloudWidget::rotate(double yaw_delta, double pitch_delta) {
  yaw_ += yaw_delta;
  pitch_ = std::clamp(pitch_ + pitch_delta, -1.5, 1.5);
  update();
}

void CloudWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(6, 6, -6, -6);
  fill_panel(p, r);
  if (points_.empty()) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no points"));
    return;
  }
  double max_abs = 0.0;
  for (const auto& pt : points_) max_abs = std::max(max_abs, std::max(std::abs(pt.x), std::abs(pt.y)));
  const double scale = max_abs > 0 ? std::min(r.width(), r.height()) * 0.45 / max_abs : 1.0;
  const double cx = r.center().x(), cy = r.center().y();
  std::vector<std::pair<double, Point2>> sorted;
  for (const auto& pt : points_) sorted.push_back({pt.depth, pt});
  std::sort(sorted.begin(), sorted.end(),
            [](const auto& a, const auto& b) { return a.first > b.first; });
  for (const auto& [depth, pt] : sorted) {
    const double t = std::clamp(0.5 + depth * 0.25, 0.05, 1.0);
    const QColor c = qc(theme::kCyan);
    p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), static_cast<int>(t * 255))));
    const double size = 1.5 + 2.5 * t;
    p.drawEllipse(QPointF(cx + pt.x * scale, cy + pt.y * scale), size, size);
  }
}

LiveLogWidget::LiveLogWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(80); }

void LiveLogWidget::set_events(std::vector<std::string> events) {
  events_ = std::move(events);
  update();
}

void LiveLogWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  const QRect r = rect().adjusted(6, 6, -6, -6);
  fill_panel(p, r);
  p.setFont(QFont(QStringLiteral("Monospace"), 9));
  const int line_h = p.fontMetrics().height() + 2;
  const int max_lines = std::max(1, r.height() / line_h);
  const std::size_t begin = events_.size() > static_cast<std::size_t>(max_lines)
                                  ? events_.size() - max_lines
                                  : 0;
  int y = r.top() + p.fontMetrics().ascent() + 2;
  for (std::size_t i = begin; i < events_.size(); ++i) {
    const bool stale = events_[i].find("STALE") != std::string::npos;
    p.setPen(qc(stale ? theme::kRed : theme::kText));
    p.drawText(r.left() + 4, y, QString::fromStdString(events_[i]));
    y += line_h;
  }
}

// --- lane 27 widgets --------------------------------------------------------

LineChartWidget::LineChartWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(110); }

void LineChartWidget::set_series(std::vector<PlotSeries> series, std::string x_label,
                                 std::string y_label) {
  series_ = std::move(series);
  x_label_ = std::move(x_label);
  y_label_ = std::move(y_label);
  update();
}

void LineChartWidget::set_scan(double phase) {
  scan_ = phase;
  update();
}

void LineChartWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(8, 8, -8, -8);
  fill_panel(p, r);
  bool any = false;
  double xlo = 0, xhi = 1, ylo = 0, yhi = 1;
  for (const auto& s : series_) {
    for (double x : s.xs) {
      if (!any) xlo = xhi = x;
      xlo = std::min(xlo, x);
      xhi = std::max(xhi, x);
      any = true;
    }
    for (double y : s.ys) {
      if (s.ys.size() == 0) continue;
      if (s.ys.size() == 1 && !any) ylo = yhi = y;
      ylo = std::min(ylo, y);
      yhi = std::max(yhi, y);
    }
  }
  if (!any) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no data"));
    return;
  }
  const double xspan = xhi > xlo ? xhi - xlo : 1.0;
  const double yspan = yhi > ylo ? yhi - ylo : 1.0;
  const double pad = yspan * 0.08;
  const auto x_of = [&](double x) { return r.left() + (x - xlo) / xspan * r.width(); };
  const auto y_of = [&](double y) { return r.bottom() - (y - ylo + pad) / (yspan + 2 * pad) * r.height(); };
  p.setFont(QFont(QStringLiteral("Monospace"), 7));
  p.setPen(QPen(qc(theme::kGrid), 1, Qt::DotLine));
  for (int i = 0; i <= 4; ++i) {
    const double fy = r.top() + r.height() * i / 4.0;
    p.drawLine(QPointF(r.left(), fy), QPointF(r.right(), fy));
  }
  p.setPen(qc(theme::kDimText));
  p.drawText(r.adjusted(2, 2, -2, -2), Qt::AlignTop | Qt::AlignLeft,
             QString::fromStdString(y_label_));
  p.drawText(r.adjusted(2, 2, -2, -2), Qt::AlignBottom | Qt::AlignRight,
             QString::fromStdString(x_label_));
  const double scan_x = scan_ >= 0.0 && scan_ <= 1.0 ? r.left() + scan_ * r.width() : -1.0;
  int legend = 0;
  for (const auto& s : series_) {
    const QColor c = qc(s.color);
    QPainterPath path;
    bool first = true;
    for (std::size_t i = 0; i < s.xs.size() && i < s.ys.size(); ++i) {
      const QPointF pt(x_of(s.xs[i]), y_of(s.ys[i]));
      if (first) {
        path.moveTo(pt);
        first = false;
      } else {
        path.lineTo(pt);
      }
    }
    p.setPen(QPen(c, 1.6));
    p.drawPath(path);
    p.setBrush(c);
    p.setPen(Qt::NoPen);
    for (std::size_t i = 0; i < s.xs.size() && i < s.ys.size(); ++i) {
      const QPointF pt(x_of(s.xs[i]), y_of(s.ys[i]));
      p.drawEllipse(pt, 2.2, 2.2);
      if (scan_x >= 0.0 && std::abs(pt.x() - scan_x) < 6.0) {
        p.setPen(QPen(qc(theme::kAmber), 1.0));
        p.setBrush(Qt::NoBrush);
        p.drawEllipse(pt, 4.5, 4.5);
        p.setBrush(c);
        p.setPen(Qt::NoPen);
      }
    }
    p.setBrush(Qt::NoBrush);
    // Legend chip.
    p.setPen(Qt::NoPen);
    p.setBrush(c);
    p.drawRect(QRectF(r.right() - 96, r.top() + 6 + legend * 12, 6, 6));
    p.setPen(qc(theme::kText));
    p.drawText(QRectF(r.right() - 86, r.top() + 2 + legend * 12, 86, 12), Qt::AlignLeft | Qt::AlignVCenter,
               QString::fromStdString(s.label));
    ++legend;
  }
  if (scan_x >= 0.0) {
    p.setPen(QPen(QColor(qc(theme::kCyan).red(), qc(theme::kCyan).green(),
                         qc(theme::kCyan).blue(), 110), 1.0));
    p.drawLine(QPointF(scan_x, r.top()), QPointF(scan_x, r.bottom()));
  }
}

BarChartWidget::BarChartWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(100); }

void BarChartWidget::set_bars(std::vector<Bar> bars) {
  bars_ = std::move(bars);
  update();
}

void BarChartWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(8, 8, -8, -8);
  fill_panel(p, r);
  if (bars_.empty()) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no parameter importance"));
    return;
  }
  double hi = 0.0;
  for (const auto& b : bars_) hi = std::max(hi, b.value);
  if (hi <= 0.0) hi = 1.0;
  p.setFont(QFont(QStringLiteral("Monospace"), 8));
  const int row_h = std::max(14, r.height() / static_cast<int>(bars_.size() + 1));
  const int label_w = std::min(r.width() / 2, 190);
  int y = r.top() + 2;
  for (std::size_t i = 0; i < bars_.size(); ++i) {
    const auto& b = bars_[i];
    const QColor c = qc(theme::blend(theme::kMagenta, theme::kCyan,
                                    static_cast<double>(i) / std::max<std::size_t>(1, bars_.size())));
    const int bar_x = r.left() + 4 + label_w;
    const int bar_w = std::max(2, r.width() - label_w - 64);
    p.setPen(qc(theme::kText));
    p.drawText(QRect(r.left() + 4, y, label_w, row_h), Qt::AlignLeft | Qt::AlignVCenter,
               QString::fromStdString(b.label));
    p.fillRect(QRect(bar_x, y + 3, bar_w, row_h - 7), qc(theme::blend(theme::kPanel, theme::kGrid, 0.6)));
    p.fillRect(QRect(bar_x, y + 3, static_cast<int>(bar_w * (b.value / hi)), row_h - 7), c);
    p.setPen(qc(theme::kDimText));
    p.drawText(QRect(bar_x + bar_w + 4, y, 56, row_h), Qt::AlignLeft | Qt::AlignVCenter,
               QString::number(b.value, 'f', 3));
    y += row_h;
  }
}

ScatterWidget::ScatterWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(110); }

void ScatterWidget::set_points(std::vector<Point> points, std::string x_label,
                               std::string y_label) {
  points_ = std::move(points);
  x_label_ = std::move(x_label);
  y_label_ = std::move(y_label);
  update();
}

void ScatterWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(8, 8, -8, -8);
  fill_panel(p, r);
  if (points_.empty()) {
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no pareto front"));
    return;
  }
  double xlo = points_[0].x, xhi = points_[0].x, ylo = points_[0].y, yhi = points_[0].y;
  for (const auto& pt : points_) {
    xlo = std::min(xlo, pt.x);
    xhi = std::max(xhi, pt.x);
    ylo = std::min(ylo, pt.y);
    yhi = std::max(yhi, pt.y);
  }
  const double xspan = xhi > xlo ? xhi - xlo : 1.0;
  const double yspan = yhi > ylo ? yhi - ylo : 1.0;
  const auto x_of = [&](double x) { return r.left() + (x - xlo) / xspan * r.width(); };
  const auto y_of = [&](double y) { return r.bottom() - (y - ylo) / yspan * r.height(); };
  p.setPen(QPen(qc(theme::kGrid), 1, Qt::DotLine));
  for (int i = 0; i <= 4; ++i) {
    const double fx = r.left() + r.width() * i / 4.0;
    const double fy = r.top() + r.height() * i / 4.0;
    p.drawLine(QPointF(fx, r.top()), QPointF(fx, r.bottom()));
    p.drawLine(QPointF(r.left(), fy), QPointF(r.right(), fy));
  }
  p.setFont(QFont(QStringLiteral("Monospace"), 7));
  p.setPen(qc(theme::kDimText));
  p.drawText(r.adjusted(2, 2, -2, -2), Qt::AlignTop | Qt::AlignLeft,
             QString::fromStdString(y_label_));
  p.drawText(r.adjusted(2, 2, -2, -2), Qt::AlignBottom | Qt::AlignRight,
             QString::fromStdString(x_label_));
  for (const auto& pt : points_) {
    const QPointF pos(x_of(pt.x), y_of(pt.y));
    if (pt.highlight) {
      p.setPen(QPen(qc(theme::kAmber), 1.2));
      p.setBrush(QColor(qc(theme::kCyan).red(), qc(theme::kCyan).green(),
                        qc(theme::kCyan).blue(), 190));
      p.drawEllipse(pos, 4.0, 4.0);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(pos, 6.5, 6.5);
      p.setPen(qc(theme::kText));
      p.drawText(QPointF(pos.x() + 8, pos.y() - 4), QString::fromStdString(pt.label));
    } else {
      p.setPen(Qt::NoPen);
      p.setBrush(QColor(qc(theme::kMagenta).red(), qc(theme::kMagenta).green(),
                        qc(theme::kMagenta).blue(), 120));
      p.drawEllipse(pos, 2.5, 2.5);
    }
  }
}

SlotCardsWidget::SlotCardsWidget(QWidget* parent) : QWidget(parent) { setMinimumHeight(80); }

void SlotCardsWidget::set_slots(std::vector<GpuSlot> rows) {
  slots_ = std::move(rows);
  update();
}

void SlotCardsWidget::set_pulse(double phase) {
  pulse_ = std::clamp(phase, 0.0, 1.0);
  update();
}

void SlotCardsWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRect r = rect().adjusted(4, 4, -4, -4);
  if (slots_.empty()) {
    fill_panel(p, r);
    p.setPen(qc(theme::kDimText));
    p.drawText(r, Qt::AlignCenter, QStringLiteral("no GPU slot data"));
    return;
  }
  const int n = static_cast<int>(slots_.size());
  const int card_w = std::max(90, r.width() / n);
  for (int i = 0; i < n; ++i) {
    const auto& slot = slots_[static_cast<std::size_t>(i)];
    QRect card(r.left() + i * card_w, r.top(), card_w - 4, r.height());
    const QColor edge = qc(slot.held ? theme::kAmber : theme::kGreen);
    p.fillRect(card, qc(theme::kPanel));
    p.setPen(QPen(edge, slot.held ? 1.4 + 1.2 * pulse_ : 1.0));
    p.setBrush(Qt::NoBrush);
    p.drawRect(card);
    p.setFont(QFont(QStringLiteral("Monospace"), 8));
    p.setPen(qc(theme::kText));
    p.drawText(card.adjusted(5, 3, -4, 0), Qt::AlignTop | Qt::AlignLeft,
               QStringLiteral("SLOT %1").arg(slot.index));
    p.setPen(qc(slot.held ? theme::kAmber : theme::kGreen));
    p.drawText(card.adjusted(5, 3, -4, 0), Qt::AlignTop | Qt::AlignRight,
               slot.held ? QStringLiteral("HELD") : QStringLiteral("FREE"));
    p.setPen(qc(theme::kDimText));
    QString where = QStringLiteral("cuda %1").arg(QString::fromStdString(slot.remote ? "remote" : "?"));
    if (!slot.remote) where = QStringLiteral("local");
    p.drawText(card.adjusted(5, 18, -4, 0), Qt::AlignTop | Qt::AlignLeft, where);
    // Utilisation bar.
    const QRect bar(card.left() + 5, card.top() + 36, card.width() - 10, 7);
    p.fillRect(bar, qc(theme::blend(theme::kPanel, theme::kGrid, 0.6)));
    if (slot.gpu_use >= 0.0) {
      const double t = std::clamp(slot.gpu_use / 100.0, 0.0, 1.0);
      p.fillRect(QRectF(bar.left(), bar.top(), bar.width() * t, bar.height()),
                 qc(theme::blend(theme::kGreen, theme::kAmber, t)));
    }
    p.setPen(qc(theme::kText));
    p.drawText(card.adjusted(5, 45, -4, 0), Qt::AlignTop | Qt::AlignLeft,
               slot.gpu_use < 0.0 ? QStringLiteral("GPU ?")
                                  : QStringLiteral("GPU %1%").arg(QString::number(slot.gpu_use, 'f', 0)));
    p.setPen(qc(theme::kDimText));
    QString who = slot.held
                      ? QStringLiteral("%1 %2")
                            .arg(QString::fromStdString(slot.holder.empty() ? "unknown" : slot.holder),
                                 QString::fromStdString(format_age(slot.age_minutes)))
                      : QStringLiteral("ready");
    if (slot.held && !slot.purpose.empty())
      who += QStringLiteral(" · ") + QString::fromStdString(slot.purpose);
    p.drawText(card.adjusted(5, 58, -4, -2), Qt::AlignTop | Qt::AlignLeft, who);
  }
}

PulseDot::PulseDot(QWidget* parent) : QWidget(parent) {
  setMinimumSize(18, 18);
  setMaximumSize(18, 18);
}

void PulseDot::set_active(bool active) {
  active_ = active;
  update();
}

void PulseDot::set_phase(double phase) {
  phase_ = std::clamp(phase, 0.0, 1.0);
  update();
}

void PulseDot::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  const QPointF c = rect().center();
  const double t = active_ ? 0.35 + 0.65 * (0.5 + 0.5 * std::sin(phase_ * 2.0 * M_PI)) : 0.25;
  const QColor base = qc(active_ ? theme::kCyan : theme::kDimText);
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(base.red(), base.green(), base.blue(), static_cast<int>(70 * t)));
  p.drawEllipse(c, 7.5, 7.5);
  p.setBrush(QColor(base.red(), base.green(), base.blue(), static_cast<int>(235 * t + 20)));
  p.drawEllipse(c, 3.5, 3.5);
}

}  // namespace rp::dashboard::telemetry
