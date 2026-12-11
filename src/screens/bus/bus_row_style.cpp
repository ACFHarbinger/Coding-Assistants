#include "bus_row_style.hpp"

#include <QBrush>
#include <QFontMetrics>
#include <QPainter>
#include <QTableWidget>
#include <QTableWidgetItem>

#include "core/agent_colors.hpp"

namespace rp::dashboard::bus {

namespace {

QColor hex(const char* h) { return QColor(QString::fromLatin1(h)); }
QColor hex(const std::string& h) { return QColor(QString::fromStdString(h)); }

const QString kBadge = QStringLiteral("STALE");

}  // namespace

void StaleRowDelegate::paint(QPainter* painter, const QStyleOptionViewItem& option,
                             const QModelIndex& index) const {
  const bool stale = index.data(kStaleRole).toBool();
  if (!stale || index.column() != 0) {
    QStyledItemDelegate::paint(painter, option, index);
    return;
  }
  QFont badge_font = option.font;
  badge_font.setBold(true);
  if (badge_font.pixelSize() > 0) {  // the app style sheet sets sizes in px
    badge_font.setPixelSize(qMax(8, badge_font.pixelSize() * 4 / 5));
  } else if (badge_font.pointSizeF() > 0) {
    badge_font.setPointSizeF(badge_font.pointSizeF() * 0.8);
  }
  const QFontMetrics fm(badge_font);
  const int badge_w = fm.horizontalAdvance(kBadge) + 8;
  const int badge_h = fm.height() + 2;

  // Paint the cell's own fill over the whole rect, then the text in what is left.
  const QVariant bg = index.data(Qt::BackgroundRole);
  if (bg.canConvert<QBrush>()) painter->fillRect(option.rect, bg.value<QBrush>());
  QStyleOptionViewItem text_opt = option;
  text_opt.rect.adjust(kStaleEdgePx + 2, 0, -(badge_w + 4), 0);
  QStyledItemDelegate::paint(painter, text_opt, index);

  painter->save();
  painter->fillRect(QRect(option.rect.left(), option.rect.top(), kStaleEdgePx,
                          option.rect.height()),
                    hex(kStaleEdge));
  const QRect badge(option.rect.right() - badge_w - 2,
                    option.rect.top() + (option.rect.height() - badge_h) / 2, badge_w, badge_h);
  painter->setRenderHint(QPainter::Antialiasing, true);
  painter->setPen(Qt::NoPen);
  painter->setBrush(hex(kStaleEdge));
  painter->drawRoundedRect(badge, 3, 3);
  painter->setPen(hex(kStaleBadgeText));
  painter->setFont(badge_font);
  painter->drawText(badge, Qt::AlignCenter, kBadge);
  painter->restore();
}

void install_row_style(QTableWidget* table) {
  table->setItemDelegate(new StaleRowDelegate(table));
}

void style_row(QTableWidget* table, int row, const std::string& agent, bool stale,
               int skip_column) {
  const AgentStyle style = agent_style(agent);
  for (int col = 0; col < table->columnCount(); ++col) {
    QTableWidgetItem* item = table->item(row, col);
    if (!item) continue;
    item->setData(kStaleRole, stale);
    if (stale && col == 0) item->setData(Qt::AccessibleTextRole, "STALE, " + item->text());
    if (col == skip_column || !style.has_fill) continue;
    item->setBackground(QBrush(hex(style.fill)));
    item->setForeground(QBrush(hex(style.text)));
  }
}

QString card_style_sheet(const std::string& agent, bool stale) {
  const AgentStyle style = agent_style(agent);
  QString qss = QStringLiteral("QFrame#kanbanCard { border: 1px solid palette(mid); "
                               "border-radius: 4px; padding: 4px; ");
  if (style.has_fill) {
    qss += QStringLiteral("background: %1; ").arg(QString::fromStdString(style.fill));
  }
  if (stale) {
    qss += QStringLiteral("border-left: %1px solid %2; ")
               .arg(kStaleEdgePx)
               .arg(QString::fromLatin1(kStaleEdge));
  }
  qss += QStringLiteral("}");
  if (style.has_fill) {
    qss += QStringLiteral(" QFrame#kanbanCard QLabel { background: transparent; color: %1; }")
               .arg(QString::fromStdString(style.text));
  } else {
    qss += QStringLiteral(" QFrame#kanbanCard QLabel { background: transparent; }");
  }
  return qss;
}

QString stale_badge_style_sheet() {
  return QStringLiteral(
             "QLabel#kanbanStaleBadge { background: %1; color: %2; border-radius: 3px; "
             "padding: 0 4px; font-weight: bold; }")
      .arg(QString::fromLatin1(kStaleEdge), QString::fromLatin1(kStaleBadgeText));
}

}  // namespace rp::dashboard::bus
