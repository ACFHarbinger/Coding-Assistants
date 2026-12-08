#include "dashboard/screens/cast/cast_widgets.hpp"

#include <QEvent>
#include <QHeaderView>
#include <QLabel>
#include <QPainter>
#include <QPixmap>
#include <QRegularExpression>
#include <QScrollArea>
#include <QScrollBar>
#include <QTableWidget>
#include <QTreeWidget>
#include <QTreeWidgetItemIterator>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <vector>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

namespace rp::dashboard::cast {
namespace {

const QString kWrapper = QStringLiteral("cast_wrap");
constexpr int kCellPadding = 14;

// The label note_empty put into the viewport; it keeps muted_label's object name, which
// carries the theme's colour, so it is told apart by a property.
QLabel* note_of(const QTableWidget* table) {
  for (QLabel* label : table->viewport()->findChildren<QLabel*>()) {
    if (label->property("emptyNote").toBool()) return label;
  }
  return nullptr;
}

// The narrowest a column can be and still wrap only between words.
int word_width(const QTableWidget* table, int column) {
  QFont bold = table->font();
  bold.setBold(true);  // the highlighted row is bold
  const QFontMetrics metrics(bold);
  static const QRegularExpression space(QStringLiteral("\\s+"));
  int widest = 0;
  for (int row = 0; row < table->rowCount(); ++row) {
    const auto* item = table->item(row, column);
    if (!item) continue;
    for (const QString& word : item->text().split(space, Qt::SkipEmptyParts)) {
      widest = std::max(widest, metrics.horizontalAdvance(word) + kCellPadding);
    }
  }
  return std::max(widest, table->horizontalHeader()->sectionSizeHint(column));
}

class LastColumnWrap : public QObject {
 public:
  LastColumnWrap(QTableWidget* table, int min_width, bool whole)
      : QObject(table), table_(table), min_width_(min_width), whole_(whole) {
    setObjectName(kWrapper);
    table->viewport()->installEventFilter(this);
  }

  void fit() {
    const int last = table_->columnCount() - 1;
    if (busy_ || last < 0) return;
    busy_ = true;
    const int room = table_->viewport()->width();
    std::vector<int> widths;
    std::vector<int> spare;  // how much each column can give up by wrapping
    int taken = 0;
    int spares = 0;
    for (int column = 0; column < last; ++column) {
      table_->resizeColumnToContents(column);
      widths.push_back(table_->columnWidth(column));
      spare.push_back(std::max(0, widths.back() - word_width(table_, column)));
      taken += widths.back();
      spares += spare.back();
    }
    const int excess = std::min(spares, taken + min_width_ - room);
    if (excess > 0) {
      taken = 0;
      for (int column = 0; column < last; ++column) {
        const auto i = static_cast<size_t>(column);
        const int width = widths[i] - (excess * spare[i] + spares - 1) / spares;
        table_->setColumnWidth(column, width);
        taken += table_->columnWidth(column);
      }
    }
    table_->setColumnWidth(last, std::max(min_width_, room - taken));
    table_->resizeRowsToContents();
    if (whole_) {
      int height = table_->horizontalHeader()->sizeHint().height() + 2 * table_->frameWidth();
      for (int row = 0; row < table_->rowCount(); ++row) height += table_->rowHeight(row);
      if (table_->rowCount() == 0) height += table_->verticalHeader()->defaultSectionSize();
      if (taken + min_width_ > table_->viewport()->width()) {
        height += table_->horizontalScrollBar()->sizeHint().height();
      }
      table_->setFixedHeight(height);
    }
    busy_ = false;
  }

  bool eventFilter(QObject* watched, QEvent* event) override {
    if (event->type() == QEvent::Resize) fit();
    return QObject::eventFilter(watched, event);
  }

 private:
  QTableWidget* table_;
  int min_width_;
  bool whole_;
  bool busy_ = false;
};

}  // namespace

QLabel* heading(const QString& text, QWidget* parent) {
  auto* label = new QLabel(text, parent);
  QFont font = label->font();
  font.setBold(true);
  label->setFont(font);
  return label;
}

PickerBox::PickerBox(QWidget* parent) : QComboBox(parent) {
  setFocusPolicy(Qt::StrongFocus);  // the default also takes focus from the wheel
}

void PickerBox::wheelEvent(QWheelEvent* event) { event->ignore(); }

QLabel* muted_label(const QString& text, QWidget* parent) {
  auto* label = new QLabel(text, parent);
  label->setObjectName(QStringLiteral("mutedLabel"));
  label->setTextFormat(Qt::PlainText);
  label->setWordWrap(true);
  return label;
}

QWidget* section(const QString& title, QWidget* parent, QVBoxLayout** body) {
  auto* box = new QWidget(parent);
  auto* layout = new QVBoxLayout(box);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->setSpacing(4);
  layout->addWidget(heading(title, box));
  *body = layout;
  return box;
}

QScrollArea* scroll_page(QWidget* content, QWidget* parent) {
  auto* area = new QScrollArea(parent);
  area->setWidgetResizable(true);
  area->setFrameShape(QFrame::NoFrame);
  area->setWidget(content);
  return area;
}

QTableWidget* make_table(const QStringList& headers, const QString& name, QWidget* parent) {
  auto* table = new QTableWidget(0, static_cast<int>(headers.size()), parent);
  table->setObjectName(name);
  table->setAccessibleName(name);
  table->setHorizontalHeaderLabels(headers);
  table->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table->setSelectionMode(QAbstractItemView::SingleSelection);
  table->setTabKeyNavigation(false);  // Tab leaves the table
  table->setWordWrap(false);
  table->verticalHeader()->setVisible(false);
  table->verticalHeader()->setDefaultSectionSize(table->fontMetrics().height() + 10);
  table->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  table->horizontalHeader()->setStretchLastSection(true);
  table->horizontalHeader()->setHighlightSections(false);
  return table;
}

QTableWidgetItem* cell(const QString& text, const QString& id, const QString& tip) {
  auto* item = new QTableWidgetItem(text);
  item->setData(kIdRole, id);
  item->setToolTip(tip.isEmpty() ? text : tip);
  return item;
}

QIcon swatch_icon(const QString& hex) {
  if (hex.isEmpty()) return {};
  QPixmap pixmap(12, 12);
  pixmap.fill(QColor(0x8a, 0x8a, 0x8a));
  QPainter painter(&pixmap);
  painter.fillRect(1, 1, 10, 10, QColor(hex));
  painter.end();
  return QIcon(pixmap);
}

void set_swatch(QTableWidgetItem* item, const QString& word,
                const QMap<QString, QString>& swatches) {
  const QString hex = swatch_for(word, swatches);
  if (!hex.isEmpty()) item->setIcon(swatch_icon(hex));
}

void fit_rows(QTableWidget* table, int rows) {
  const int shown = std::max(1, std::min(rows, table->rowCount()));
  const int row = table->verticalHeader()->defaultSectionSize();
  table->setMinimumHeight(table->horizontalHeader()->sizeHint().height() + shown * row + 20);
  // Without rows a table must not stand there as a large blank box.
  table->setMaximumHeight(table->rowCount() == 0 ? table->minimumHeight() : QWIDGETSIZE_MAX);
}

void note_empty(QTableWidget* table, const QString& none) {
  QLabel* note = note_of(table);
  if (!note) {
    note = muted_label(QString(), table->viewport());
    note->setAlignment(Qt::AlignCenter);
    auto* layout = new QVBoxLayout(table->viewport());
    layout->setContentsMargins(6, 0, 6, 0);
    layout->addWidget(note);
    note->setProperty("emptyNote", true);
  }
  note->setText(none);
  note->setVisible(table->rowCount() == 0 && !none.isEmpty());
}

QString empty_note(const QTableWidget* table) {
  const QLabel* note = note_of(table);
  return note && !note->isHidden() ? note->text() : QString();
}

void wrap_last_column(QTableWidget* table, int min_width, bool whole) {
  table->setWordWrap(true);
  table->horizontalHeader()->setStretchLastSection(false);
  table->horizontalHeader()->setSectionResizeMode(QHeaderView::Interactive);
  table->setHorizontalScrollMode(QAbstractItemView::ScrollPerPixel);
  table->setVerticalScrollMode(QAbstractItemView::ScrollPerPixel);
  new LastColumnWrap(table, min_width, whole);
}

void refit_wrapped(QTableWidget* table) {
  if (auto* wrap = table->findChild<QObject*>(kWrapper, Qt::FindDirectChildrenOnly)) {
    static_cast<LastColumnWrap*>(wrap)->fit();
  }
}

void wire_selection(QTableWidget* table, ViewBase* view) {
  auto pick = [view](QTableWidgetItem* item) {
    const QString id = item ? item->data(kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_picked(id);
  };
  QObject::connect(table, &QTableWidget::currentItemChanged, view,
                   [pick](QTableWidgetItem* current, QTableWidgetItem*) { pick(current); });
  QObject::connect(table, &QTableWidget::itemClicked, view, pick);
  QObject::connect(table, &QTableWidget::itemActivated, view, [view](QTableWidgetItem* item) {
    const QString id = item ? item->data(kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_opened(id);
  });
}

void wire_selection(QTreeWidget* tree, ViewBase* view) {
  auto pick = [view](QTreeWidgetItem* item) {
    const QString id = item ? item->data(0, kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_picked(id);
  };
  QObject::connect(tree, &QTreeWidget::currentItemChanged, view,
                   [pick](QTreeWidgetItem* current, QTreeWidgetItem*) { pick(current); });
  QObject::connect(tree, &QTreeWidget::itemClicked, view,
                   [pick](QTreeWidgetItem* item, int) { pick(item); });
  QObject::connect(tree, &QTreeWidget::itemActivated, view,
                   [view](QTreeWidgetItem* item, int) {
                     const QString id = item ? item->data(0, kIdRole).toString() : QString();
                     if (!id.isEmpty()) emit view->character_opened(id);
                   });
}

void highlight_rows(QTableWidget* table, const QString& selected) {
  const QColor tint = selection_tint(theme_colors(table));
  for (int row = 0; row < table->rowCount(); ++row) {
    bool match = false;
    for (int column = 0; column < table->columnCount(); ++column) {
      const auto* item = table->item(row, column);
      match = match || (item && matches_selection(selected, item->data(kIdRole).toString()));
    }
    for (int column = 0; column < table->columnCount(); ++column) {
      auto* item = table->item(row, column);
      if (!item) continue;
      if (match) {
        QFont font = table->font();
        font.setBold(true);
        item->setFont(font);
        item->setBackground(QBrush(tint));
      } else {
        item->setData(Qt::FontRole, QVariant());
        item->setData(Qt::BackgroundRole, QVariant());
      }
    }
  }
  refit_wrapped(table);  // bold text is wider
}

void highlight_items(QTreeWidget* tree, const QString& selected) {
  const QColor tint = selection_tint(theme_colors(tree));
  for (QTreeWidgetItemIterator it(tree); *it; ++it) {
    const bool match = matches_selection(selected, (*it)->data(0, kIdRole).toString());
    QFont font = tree->font();
    font.setBold(match);
    (*it)->setFont(0, font);
    (*it)->setBackground(0, match ? QBrush(tint) : QBrush());
  }
}

}  // namespace rp::dashboard::cast
