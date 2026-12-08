#include "dashboard/screens/cast/cast_charts.hpp"

#include <QPainter>

#include <algorithm>

#include "dashboard/screens/cast/cast_model.hpp"

namespace rp::dashboard::cast {
namespace {

constexpr double kMinCell = 22;  // the smallest cell whose score can be read
constexpr double kMaxCell = 34;
constexpr int kMaxLabel = 220;
constexpr double kRampFloor = 0.2;
constexpr int kRampWidth = 90;

// Dark or light text, whichever reads better on `fill`.
QColor ink_on(const QColor& fill) {
  const double luma = 0.299 * fill.red() + 0.587 * fill.green() + 0.114 * fill.blue();
  return luma > 135 ? QColor("#191919") : QColor("#f5f5f5");
}

}  // namespace

QColor matrix_color(const Colors& colors, double score, double top) {
  const double share = top > 0 ? std::clamp(score / top, 0.0, 1.0) : 0.0;
  return ramp_color(colors, kRampFloor + (1.0 - kRampFloor) * share);
}

MatrixKey::MatrixKey(QWidget* parent) : QWidget(parent) {
  setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
  setAccessibleName(QStringLiteral("Similarity scale"));
  setToolTip(QStringLiteral("Colour runs up to the highest score in this view. "
                            "An outlined cell was not compared."));
}

void MatrixKey::set_top(double top) {
  top_ = top;
  setAccessibleDescription(text());
  updateGeometry();
  update();
}

QString MatrixKey::text() const {
  return QStringLiteral("0.00 to %1 (highest here); outline: not compared").arg(top_, 0, 'f', 2);
}

QSize MatrixKey::sizeHint() const {
  return {kRampWidth + fontMetrics().horizontalAdvance(text()) + 40,
          std::max(14, fontMetrics().height() + 2)};
}

void MatrixKey::paintEvent(QPaintEvent*) {
  const Colors colors = theme_colors(this);
  QPainter painter(this);
  const double h = height() - 4;
  for (int x = 0; x < kRampWidth; ++x) {
    painter.fillRect(QRectF(x, 2, 1, h), matrix_color(colors, x, kRampWidth - 1));
  }
  painter.setPen(QPen(colors.border, 1));
  painter.setBrush(Qt::NoBrush);
  painter.drawRect(QRectF(kRampWidth + 8, 2, h - 1, h - 1));
  painter.setPen(colors.muted);
  painter.drawText(QRectF(kRampWidth + h + 16, 0, width() - kRampWidth - h - 16, height()),
                   Qt::AlignLeft | Qt::AlignVCenter, text());
}

MatrixChart::MatrixChart(QWidget* parent) : Chart(parent) {}

void MatrixChart::set_matrix(const QStringList& ids, const QStringList& labels,
                             const std::vector<std::vector<std::optional<double>>>& matrix,
                             const QStringList& order) {
  std::vector<int> index;
  for (const QString& id : order) {
    const int at = static_cast<int>(ids.indexOf(id));
    if (at >= 0) index.push_back(at);
  }
  if (index.size() != static_cast<size_t>(ids.size())) {
    index.clear();
    for (int i = 0; i < ids.size(); ++i) index.push_back(i);
  }
  ids_.clear();
  labels_.clear();
  matrix_.clear();
  top_ = 0.0;
  for (const int row : index) {
    ids_ << ids.at(row);
    labels_ << labels.value(row, ids.at(row));
    std::vector<std::optional<double>> cells;
    for (const int column : index) {
      const bool known = row < static_cast<int>(matrix.size()) &&
                         column < static_cast<int>(matrix[static_cast<size_t>(row)].size());
      cells.push_back(known ? matrix[static_cast<size_t>(row)][static_cast<size_t>(column)]
                            : std::nullopt);
      if (row != column && cells.back()) top_ = std::max(top_, *cells.back());
    }
    matrix_.push_back(std::move(cells));
  }
  updateGeometry();
  setMinimumSize(minimumSizeHint());
  invalidate();
}

int MatrixChart::label_width() const {
  QFont bold = font();
  bold.setBold(true);  // the selected name is drawn bold
  const QFontMetrics metrics(bold);
  int widest = 40;
  for (const QString& label : labels_) {
    widest = std::max(widest, metrics.horizontalAdvance(label) + 10);
  }
  return std::min(widest, kMaxLabel);
}

QSize MatrixChart::minimumSizeHint() const {
  const int side = static_cast<int>(ids_.size() * kMinCell) + label_width() + 2;
  return {side, side};
}

QSize MatrixChart::sizeHint() const {
  const int side = static_cast<int>(ids_.size() * kMaxCell) + label_width() + 2;
  return {side, side};
}

double MatrixChart::cell_size() const {
  const double room = std::min(width(), height()) - label_width() - 2;
  return std::clamp(room / std::max<qsizetype>(1, ids_.size()), kMinCell, kMaxCell);
}

std::vector<Mark> MatrixChart::layout_marks() const {
  std::vector<Mark> out;
  const double cell = cell_size();
  const double origin = label_width();
  for (int row = 0; row < ids_.size(); ++row) {
    Mark name;
    name.hit = QRectF(0, origin + row * cell, origin - 2, cell);
    name.tip = labels_.at(row);
    name.ids = {ids_.at(row)};
    name.row = row;
    name.column = -1;
    out.push_back(name);
    for (int column = 0; column < ids_.size(); ++column) {
      if (row == column) continue;
      const auto& score = matrix_[static_cast<size_t>(row)][static_cast<size_t>(column)];
      // The service never compares a character with their own forms.
      const bool same = base_id_of(ids_.at(row)) == base_id_of(ids_.at(column));
      const QString why = same ? QStringLiteral("not compared: the same character")
                               : QStringLiteral("not compared: too much is undecided");
      Mark mark;
      mark.hit = QRectF(origin + column * cell, origin + row * cell, cell, cell);
      mark.tip = QStringLiteral("%1 and %2\n%3")
                     .arg(labels_.at(row), labels_.at(column),
                          score ? QStringLiteral("similarity %1").arg(*score, 0, 'f', 2) : why);
      mark.primary = ids_.at(row);
      mark.ids = {ids_.at(row), ids_.at(column)};
      mark.row = row;
      mark.column = column;
      out.push_back(mark);
    }
  }
  return out;
}

int MatrixChart::step_mark(int from, int key) const {
  if (laid_.empty()) return -1;
  if (from < 0 || key == Qt::Key_Home || key == Qt::Key_End) return Chart::step_mark(from, key);
  int row = laid_[static_cast<size_t>(from)].row;
  int column = laid_[static_cast<size_t>(from)].column;
  const int n = static_cast<int>(ids_.size());
  const int dr = key == Qt::Key_Down ? 1 : key == Qt::Key_Up ? -1 : 0;
  const int dc = key == Qt::Key_Right ? 1 : key == Qt::Key_Left ? -1 : 0;
  row += dr;
  column += dc;
  if (dc != 0 && column == row) column += dc;  // skip the diagonal
  if (dr != 0 && column == row) row += dr;
  if (row < 0 || row >= n || column < -1 || column >= n) return from;
  for (size_t i = 0; i < laid_.size(); ++i) {
    if (laid_[i].row == row && laid_[i].column == column) return static_cast<int>(i);
  }
  return from;
}

void MatrixChart::paint_chart(QPainter& painter, const Colors& colors) {
  if (ids_.isEmpty()) {
    painter.setPen(colors.muted);
    painter.drawText(rect(), Qt::AlignCenter, QStringLiteral("No characters to compare"));
    return;
  }
  const double cell = cell_size();
  const double origin = label_width();
  for (int i = 0; i < ids_.size(); ++i) {
    const bool chosen = is_selected(ids_.at(i));
    QFont font = painter.font();
    font.setBold(chosen);
    painter.setFont(font);
    painter.setPen(colors.text);
    const QString text = QFontMetrics(font).elidedText(labels_.at(i), Qt::ElideRight,
                                                       static_cast<int>(origin) - 6);
    painter.drawText(QRectF(0, origin + i * cell, origin - 6, cell),
                     Qt::AlignRight | Qt::AlignVCenter, text);
    painter.save();
    painter.translate(origin + i * cell, origin - 4);
    painter.rotate(-90);
    painter.drawText(QRectF(0, 0, origin - 6, cell), Qt::AlignLeft | Qt::AlignVCenter, text);
    painter.restore();
  }
  painter.setRenderHint(QPainter::Antialiasing, false);
  for (int row = 0; row < ids_.size(); ++row) {
    for (int column = 0; column < ids_.size(); ++column) {
      const QRectF r(origin + column * cell, origin + row * cell, cell - 1, cell - 1);
      const auto& score = matrix_[static_cast<size_t>(row)][static_cast<size_t>(column)];
      if (row == column) {
        painter.fillRect(r, colors.border);
        continue;
      }
      if (!score) {
        painter.setPen(QPen(colors.border, 1));
        painter.setBrush(Qt::NoBrush);
        painter.drawRect(r.adjusted(0, 0, -1, -1));
        continue;
      }
      const QColor fill = matrix_color(colors, *score, top_);
      painter.fillRect(r, fill);
      QFont small = font();
      small.setBold(false);
      small.setPixelSize(std::clamp(static_cast<int>(cell * 0.38), 8, 12));
      painter.setFont(small);
      painter.setPen(ink_on(fill));
      painter.drawText(r, Qt::AlignCenter, QString::number(*score, 'f', 2));
    }
  }
  painter.setBrush(Qt::NoBrush);
  painter.setPen(QPen(colors.text, 2));
  for (int i = 0; i < ids_.size(); ++i) {
    if (!is_selected(ids_.at(i))) continue;
    painter.drawRect(QRectF(origin, origin + i * cell, ids_.size() * cell - 1, cell - 1));
    painter.drawRect(QRectF(origin + i * cell, origin, cell - 1, ids_.size() * cell - 1));
  }
}

}  // namespace rp::dashboard::cast
