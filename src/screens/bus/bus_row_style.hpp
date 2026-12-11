#pragma once

// Agent fills (lane D1) for the bus screen's tables and kanban cards. Colours come
// from core/agent_colors; nothing here picks a hex value of its own.

#include <QColor>
#include <QString>
#include <QStyledItemDelegate>
#include <string>

class QTableWidget;

namespace rp::dashboard::bus {

// Item data role: true on every cell of a stale row.
inline constexpr int kStaleRole = Qt::UserRole + 41;

// Paints the 3 px red left edge and a "STALE" badge in column 0 of stale rows.
class StaleRowDelegate : public QStyledItemDelegate {
 public:
  using QStyledItemDelegate::QStyledItemDelegate;
  void paint(QPainter* painter, const QStyleOptionViewItem& option,
             const QModelIndex& index) const override;
};

// Installs StaleRowDelegate on the table.
void install_row_style(QTableWidget* table);

// Fills every cell of `row` (except `skip_column`) with the agent's colour and its text
// colour, and tags the row stale. Cross / unknown agents keep the theme background.
void style_row(QTableWidget* table, int row, const std::string& agent, bool stale,
               int skip_column = -1);

// Object-name-scoped style sheet for a kanban card frame (objectName "kanbanCard").
QString card_style_sheet(const std::string& agent, bool stale);

// Style sheet for the "STALE" badge label.
QString stale_badge_style_sheet();

}  // namespace rp::dashboard::bus
