#include "compare_view.hpp"

#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QPainter>
#include <QPainterPath>
#include <QPointer>
#include <QPushButton>
#include <QVBoxLayout>

#include <algorithm>

#include "../common/screen_status_strip.hpp"
#include "qt_json.hpp"

namespace rp::dashboard::playtests {

ChartWidget::ChartWidget(QWidget* parent) : QWidget(parent) {
  setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
}

void ChartWidget::set_points(std::vector<ChartPoint> points, const QString& title) {
  points_ = std::move(points);
  title_ = title;
  update();
}

void ChartWidget::set_kind(Kind kind) {
  kind_ = kind;
  update();
}

void ChartWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing);
  const QPalette& pal = palette();
  p.fillRect(rect(), pal.base());
  p.setPen(pal.text().color());
  p.drawText(QRect(8, 4, width() - 16, 20), Qt::AlignLeft | Qt::AlignVCenter, title_);
  if (points_.empty()) {
    p.drawText(rect(), Qt::AlignCenter, tr("No data to chart"));
    return;
  }
  const int left = 36, right = 16, top = 30, bottom = 44;
  const QRectF plot(left, top, width() - left - right, height() - top - bottom);
  if (plot.width() < 20 || plot.height() < 20) return;
  const double vmax = 10.0;
  auto y_of = [&](double v) { return plot.bottom() - (std::clamp(v, 0.0, vmax) / vmax) * plot.height(); };

  QColor grid = pal.text().color();
  grid.setAlpha(50);
  for (int g = 0; g <= 10; g += 2) {
    const double y = y_of(g);
    p.setPen(grid);
    p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y));
    p.setPen(pal.text().color());
    p.drawText(QRectF(0, y - 8, left - 4, 16), Qt::AlignRight | Qt::AlignVCenter,
               QString::number(g));
  }

  const int n = static_cast<int>(points_.size());
  const double slot = plot.width() / n;
  const QColor accent = pal.highlight().color();
  auto x_of = [&](int i) { return plot.left() + slot * (i + 0.5); };

  if (kind_ == Kind::Bar) {
    const double bw = std::min(48.0, slot * 0.6);
    p.setPen(Qt::NoPen);
    p.setBrush(accent);
    for (int i = 0; i < n; ++i) {
      const double y = y_of(points_[i].value);
      p.drawRect(QRectF(x_of(i) - bw / 2, y, bw, plot.bottom() - y));
    }
  } else {
    QPainterPath path;
    for (int i = 0; i < n; ++i) {
      const QPointF pt(x_of(i), y_of(points_[i].value));
      if (i == 0) path.moveTo(pt); else path.lineTo(pt);
    }
    p.setPen(QPen(accent, 2));
    p.setBrush(Qt::NoBrush);
    p.drawPath(path);
    p.setBrush(accent);
    for (int i = 0; i < n; ++i) p.drawEllipse(QPointF(x_of(i), y_of(points_[i].value)), 4, 4);
  }

  p.setPen(pal.text().color());
  for (int i = 0; i < n; ++i) {
    const double x = x_of(i);
    p.drawText(QRectF(x - slot / 2, y_of(points_[i].value) - 20, slot, 16), Qt::AlignCenter,
               QString::number(points_[i].value, 'f', 1));
    const QString label = QFontMetrics(font()).elidedText(QString::fromStdString(points_[i].label),
                                                          Qt::ElideRight, static_cast<int>(slot));
    p.drawText(QRectF(x - slot / 2, plot.bottom() + 4, slot, 16), Qt::AlignCenter, label);
    p.drawText(QRectF(x - slot / 2, plot.bottom() + 20, slot, 16), Qt::AlignCenter,
               QStringLiteral("n=%1").arg(points_[i].n));
  }
}

CompareView::CompareView(QWidget* parent) : QWidget(parent) {
  auto* layout = new QVBoxLayout(this);
  status_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_);
  connect(status_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  auto* bar = new QHBoxLayout();
  bar->addWidget(new QLabel(tr("Group by"), this));
  group_box_ = new QComboBox(this);
  group_box_->addItem(tr("Build"), "build");
  group_box_->addItem(tr("Prototype"), "prototype");
  bar->addWidget(group_box_);
  bar->addWidget(new QLabel(tr("Metric"), this));
  metric_box_ = new QComboBox(this);
  metric_box_->addItem(tr("Average"), "avg");
  for (const char* name : kScoreNames) metric_box_->addItem(QString(name), QString(name));
  bar->addWidget(metric_box_);
  kind_box_ = new QComboBox(this);
  kind_box_->addItem(tr("Line"));
  kind_box_->addItem(tr("Bar"));
  bar->addWidget(kind_box_);
  auto* refresh = new QPushButton(tr("Refresh"), this);
  bar->addWidget(refresh);
  bar->addStretch();
  layout->addLayout(bar);

  chart_ = new ChartWidget(this);
  layout->addWidget(chart_, 1);

  connect(refresh, &QPushButton::clicked, this, [this] { reload(); });
  connect(group_box_, &QComboBox::currentIndexChanged, this, [this] { reload(); });
  connect(metric_box_, &QComboBox::currentIndexChanged, this, [this] { reload(); });
  connect(kind_box_, &QComboBox::currentIndexChanged, this, [this] {
    chart_->set_kind(kind_box_->currentIndex() == 1 ? ChartWidget::Kind::Bar
                                                    : ChartWidget::Kind::Line);
  });
}

void CompareView::reload() {
  if (!api_) return;
  const int gen = ++generation_;
  status_->set_loading(tr("Loading comparison..."));
  QPointer<CompareView> self(this);
  const std::string path = build_compare_path(group_box_->currentData().toString().toStdString(),
                                              metric_box_->currentData().toString().toStdString());
  api_->get_json(QString::fromStdString(path), [self, gen](const rp::dashboard::ApiResponse& r) {
    if (!self || gen != self->generation_) return;
    if (!r.ok) {
      self->status_->set_error(error_text(r));
      return;
    }
    json_lite::Value root;
    std::vector<CompareGroup> groups;
    if (!response_value(r, root) || !parse_compare(root, groups)) {
      self->status_->set_error(tr("Unexpected compare response"));
      return;
    }
    self->status_->clear();
    self->set_groups(groups);
    if (groups.empty()) {
      self->status_->set_empty(tr("No playtest sessions to compare yet"),
                               tr("Create sessions with scores to see trends."));
    }
  });
}

void CompareView::set_groups(const std::vector<CompareGroup>& groups) {
  groups_ = groups;
  rerender();
}

void CompareView::rerender() {
  const std::string metric = metric_box_->currentData().toString().toStdString();
  chart_->set_points(chart_points(groups_, metric),
                     tr("Mean %1 by %2").arg(metric_box_->currentText().toLower(),
                                             group_box_->currentText().toLower()));
}

}  // namespace rp::dashboard::playtests
