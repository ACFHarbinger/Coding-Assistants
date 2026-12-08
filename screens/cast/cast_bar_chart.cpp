#include "dashboard/screens/cast/cast_charts.hpp"

#include <QPainter>
#include <QPainterPath>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::cast {
namespace {

constexpr int kSwatch = 11;
constexpr int kGap = 6;

// A bar with a 4 px rounded data end and a square baseline end.
void draw_bar(QPainter& painter, const QRectF& rect, const QColor& color, bool round_right) {
  painter.setPen(Qt::NoPen);
  painter.setBrush(color);
  if (!round_right || rect.width() < 5) {
    painter.drawRect(rect);
    return;
  }
  QPainterPath path;
  path.setFillRule(Qt::WindingFill);
  path.addRoundedRect(rect, 4, 4);
  path.addRect(QRectF(rect.left(), rect.top(), rect.width() - 4, rect.height()));
  painter.drawPath(path.simplified());
}

}  // namespace

BarChart::BarChart(QWidget* parent) : Chart(parent) {
  setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
}

void BarChart::set_bars(std::vector<Bar> bars, Mode mode) {
  bars_ = std::move(bars);
  mode_ = mode;
  setFixedHeight(sizeHint().height());
  invalidate();
}

int BarChart::row_height() const { return std::max(18, fontMetrics().height() + 5); }

QSize BarChart::sizeHint() const {
  return {260, std::max(1, static_cast<int>(bars_.size())) * row_height() + 4};
}

int BarChart::label_width() const {
  QFont bold = font();
  bold.setBold(true);  // a chosen label is drawn bold
  const QFontMetrics metrics(bold);
  int widest = 40;
  for (const Bar& bar : bars_) {
    const int swatch = bar.swatch.isValid() ? kSwatch + 4 : 0;
    widest = std::max(widest, metrics.horizontalAdvance(bar.label) + swatch);
  }
  // A few spare pixels: a rect of exactly the measured width can still elide the label.
  return std::min(widest + 6, std::max(60, width() * 2 / 5));
}

int BarChart::value_width() const {
  int widest = 16;
  for (const Bar& bar : bars_) {
    widest = std::max(widest, fontMetrics().horizontalAdvance(bar.value_text));
  }
  return widest;
}

std::vector<Mark> BarChart::layout_marks() const {
  std::vector<Mark> out;
  for (size_t i = 0; i < bars_.size(); ++i) {
    Mark mark;
    mark.hit = QRectF(0, 2 + static_cast<double>(i) * row_height(), width(), row_height());
    mark.tip = bars_[i].tip;
    mark.ids = bars_[i].ids;
    mark.index = static_cast<int>(i);
    out.push_back(mark);
  }
  return out;
}

void BarChart::paint_chart(QPainter& painter, const Colors& colors) {
  if (bars_.empty()) {
    painter.setPen(colors.muted);
    painter.drawText(rect(), Qt::AlignLeft | Qt::AlignVCenter, QStringLiteral("Nothing to show"));
    return;
  }
  const int labels = label_width();
  const int values = value_width();
  const double left = labels + kGap;
  const double span = std::max(10.0, static_cast<double>(width()) - left - values - 2 * kGap);

  double largest = 0.0;
  for (const Bar& bar : bars_) {
    int total = 0;
    for (const BarSegment& s : bar.segments) total += s.count;
    largest = std::max(largest, mode_ == Mode::Stacked ? static_cast<double>(total)
                                                        : std::fabs(bar.value));
  }
  if (mode_ == Mode::Share) largest = 1.0;
  if (largest <= 0.0) largest = 1.0;
  const double zero = mode_ == Mode::Change ? left + span / 2 : left;

  for (const Mark& mark : laid_) {
    const Bar& bar = bars_[static_cast<size_t>(mark.index)];
    const bool chosen = mark_is_selected(mark);
    if (chosen) painter.fillRect(mark.hit, selection_tint(colors));

    double label_left = 0;
    if (bar.swatch.isValid()) {
      const QRectF sw(0, mark.hit.center().y() - kSwatch / 2.0, kSwatch, kSwatch);
      painter.setPen(QPen(colors.muted, 1));
      painter.setBrush(bar.swatch);
      painter.drawRect(sw);
      label_left = kSwatch + 4;
    }
    QFont font = painter.font();
    font.setBold(chosen);
    painter.setFont(font);
    painter.setPen(colors.text);
    const QRectF label_rect(label_left, mark.hit.top(), labels - label_left, mark.hit.height());
    painter.drawText(label_rect, Qt::AlignLeft | Qt::AlignVCenter,
                     QFontMetrics(font).elidedText(bar.label, Qt::ElideRight,
                                                   static_cast<int>(label_rect.width())));

    const double top = mark.hit.top() + 3;
    const double thick = mark.hit.height() - 6;
    if (mode_ == Mode::Stacked) {
      double x = left;
      for (size_t i = 0; i < bar.segments.size(); ++i) {
        const double w = span * bar.segments[i].count / largest;
        if (w <= 0) continue;
        const bool last = i + 1 == bar.segments.size();
        draw_bar(painter, QRectF(x, top, std::max(1.0, w - (last ? 0 : 2)), thick),
                 series_color(colors, bar.segments[i].slot), last);
        x += w;
      }
    } else if (mode_ == Mode::Share) {
      draw_bar(painter, QRectF(left, top, std::max(1.0, span * bar.value / largest), thick),
               colors.accent, true);
    } else {
      const double w = span / 2 * std::fabs(bar.value) / largest;
      const QRectF r(bar.value >= 0 ? zero : zero - w, top, w, thick);
      draw_bar(painter, r, bar.value >= 0 ? colors.info : colors.warn, false);
    }
    painter.setPen(colors.muted);
    painter.drawText(QRectF(width() - values - 2, mark.hit.top(), values + 2, mark.hit.height()),
                     Qt::AlignRight | Qt::AlignVCenter, bar.value_text);
  }
  painter.setPen(QPen(colors.border, 1));
  painter.drawLine(QPointF(zero - 1, 2), QPointF(zero - 1, height() - 2));
}

}  // namespace rp::dashboard::cast
