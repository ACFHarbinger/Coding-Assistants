#include "dashboard/app/command_palette_dialog.hpp"

#include <QApplication>
#include <QColor>
#include <QEvent>
#include <QFont>
#include <QFontMetrics>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QPainter>
#include <QPushButton>
#include <QRect>
#include <QShowEvent>
#include <QStyledItemDelegate>
#include <QVBoxLayout>

#include <algorithm>
#include <utility>

namespace rp::dashboard {

namespace {

constexpr int kRoleCategory = Qt::UserRole + 1;
constexpr int kRoleShortcut = Qt::UserRole + 2;
constexpr int kRoleKind = Qt::UserRole + 3;

struct PaletteColors {
  QColor bg;
  QColor surface;
  QColor border;
  QColor text;
  QColor muted;
  QColor accent;
  QColor accent_text;
  QColor badge_bg;
  QColor badge_border;
  QColor action_tint;
};

PaletteColors colors_for_theme(const std::string& theme_id) {
  if (theme_id == "parchment") {
    return {
        QColor("#f4ece0"),
        QColor("#fcf8f2"),
        QColor("#d4c3aa"),
        QColor("#261911"),
        QColor("#6e5b49"),
        QColor("#b33b2e"),
        QColor("#fcf8f2"),
        QColor("#eadcc8"),
        QColor("#c7b296"),
        QColor("#8c2d23"),
    };
  }
  if (theme_id == "obsidian") {
    return {
        QColor("#0d1017"),
        QColor("#171d2b"),
        QColor("#2d374d"),
        QColor("#edf2fa"),
        QColor("#8f9bb3"),
        QColor("#c06cf5"),
        QColor("#0d1017"),
        QColor("#232c40"),
        QColor("#3c4966"),
        QColor("#d89bff"),
    };
  }
  // Default: velvet
  return {
      QColor("#140d0a"),
      QColor("#221711"),
      QColor("#463022"),
      QColor("#f0e2d0"),
      QColor("#a68f7d"),
      QColor("#d15648"),
      QColor("#180f0a"),
      QColor("#2f2018"),
      QColor("#5c3f2e"),
      QColor("#f0a46b"),
  };
}

class PaletteItemDelegate final : public QStyledItemDelegate {
 public:
  explicit PaletteItemDelegate(PaletteColors colors, QObject* parent = nullptr)
      : QStyledItemDelegate(parent), colors_(colors) {}

  QSize sizeHint(const QStyleOptionViewItem& option, const QModelIndex& index) const override {
    QSize s = QStyledItemDelegate::sizeHint(option, index);
    s.setHeight(std::max(36, s.height() + 12));
    return s;
  }

  void paint(QPainter* painter,
             const QStyleOptionViewItem& option,
             const QModelIndex& index) const override {
    painter->save();
    painter->setRenderHint(QPainter::Antialiasing, true);

    const bool selected = (option.state & QStyle::State_Selected) != 0;
    const QRect r = option.rect.adjusted(4, 2, -4, -2);

    if (selected) {
      painter->setBrush(colors_.accent);
      painter->setPen(Qt::NoPen);
      painter->drawRoundedRect(r, 6, 6);
    } else if (option.state & QStyle::State_MouseOver) {
      painter->setBrush(colors_.badge_bg);
      painter->setPen(Qt::NoPen);
      painter->drawRoundedRect(r, 6, 6);
    }

    const QString label = index.data(Qt::DisplayRole).toString();
    const QString category = index.data(kRoleCategory).toString();
    const QString shortcut = index.data(kRoleShortcut).toString();
    const int kind_int = index.data(kRoleKind).toInt();
    const bool is_screen_action = (kind_int == static_cast<int>(PaletteKind::ScreenAction));

    int left = r.left() + 10;
    int right = r.right() - 10;

    // Right-aligned shortcut keycap pill.
    if (!shortcut.isEmpty()) {
      QFont mono = option.font;
      mono.setFamily("Monospace");
      mono.setStyleHint(QFont::Monospace);
      mono.setPointSize(std::max(8, option.font.pointSize() - 1));
      QFontMetrics fm(mono);
      const int pill_w = fm.horizontalAdvance(shortcut) + 14;
      const int pill_h = std::min(r.height() - 8, fm.height() + 6);
      const QRect pill(right - pill_w, r.center().y() - pill_h / 2, pill_w, pill_h);

      painter->setFont(mono);
      if (selected) {
        QColor sel_pill = colors_.accent_text;
        sel_pill.setAlpha(45);
        painter->setBrush(sel_pill);
        painter->setPen(QPen(colors_.accent_text, 1.0));
      } else {
        painter->setBrush(colors_.badge_bg);
        painter->setPen(QPen(colors_.badge_border, 1.0));
      }
      painter->drawRoundedRect(pill, 4, 4);
      painter->setPen(selected ? colors_.accent_text : colors_.text);
      painter->drawText(pill, Qt::AlignCenter, shortcut);
      right = pill.left() - 10;
    }

    // Left category chip.
    if (!category.isEmpty()) {
      QFont cat_font = option.font;
      cat_font.setPointSize(std::max(8, option.font.pointSize() - 1));
      cat_font.setBold(is_screen_action);
      QFontMetrics cfm(cat_font);
      const int chip_w = std::min(150, cfm.horizontalAdvance(category) + 14);
      const int chip_h = std::min(r.height() - 10, cfm.height() + 4);
      const QRect chip(left, r.center().y() - chip_h / 2, chip_w, chip_h);

      painter->setFont(cat_font);
      if (selected) {
        QColor sel_chip = colors_.accent_text;
        sel_chip.setAlpha(38);
        painter->setBrush(sel_chip);
        painter->setPen(Qt::NoPen);
      } else {
        painter->setBrush(colors_.badge_bg);
        painter->setPen(QPen(colors_.badge_border, 1.0));
      }
      painter->drawRoundedRect(chip, 4, 4);
      painter->setPen(selected ? colors_.accent_text
                               : (is_screen_action ? colors_.action_tint : colors_.muted));
      painter->drawText(chip.adjusted(5, 0, -5, 0), Qt::AlignCenter,
                        cfm.elidedText(category, Qt::ElideRight, chip_w - 10));
      left = chip.right() + 10;
    }

    // Main command label.
    QFont label_font = option.font;
    label_font.setBold(selected || is_screen_action);
    painter->setFont(label_font);
    painter->setPen(selected ? colors_.accent_text : colors_.text);
    const QRect label_rect(left, r.top(), std::max(40, right - left), r.height());
    QFontMetrics lfm(label_font);
    painter->drawText(label_rect, Qt::AlignVCenter | Qt::AlignLeft,
                      lfm.elidedText(label, Qt::ElideRight, label_rect.width()));

    painter->restore();
  }

 private:
  PaletteColors colors_;
};

}  // namespace

CommandPaletteDialog::CommandPaletteDialog(std::vector<PaletteEntry> entries,
                                           ExecuteCallback on_execute,
                                           const std::string& theme_id,
                                           QWidget* parent)
    : QDialog(parent),
      all_entries_(std::move(entries)),
      on_execute_(std::move(on_execute)),
      theme_id_(theme_id) {
  setWindowTitle("Command Palette");
  setObjectName("commandPaletteDialog");
  setWindowFlags(Qt::Dialog | Qt::WindowTitleHint | Qt::WindowCloseButtonHint);
  setMinimumSize(580, 380);
  resize(650, 440);

  const PaletteColors c = colors_for_theme(theme_id_);
  setStyleSheet(QString(R"(
    QDialog#commandPaletteDialog {
      background: %1;
      color: %2;
      border: 1px solid %3;
    }
    QLineEdit#paletteSearch {
      background: %4;
      color: %2;
      border: 2px solid %5;
      border-radius: 6px;
      padding: 8px 28px 8px 10px;
      font-size: 14px;
    }
    QLabel#paletteEmpty {
      background: %4;
      color: %6;
      border: 1px solid %3;
      border-radius: 6px;
      padding: 24px;
      font-size: 14px;
    }
    QListWidget#paletteList {
      background: %4;
      color: %2;
      border: 1px solid %3;
      border-radius: 6px;
      outline: 0;
      padding: 4px;
    }
  )")
                    .arg(c.bg.name(), c.text.name(), c.border.name(), c.surface.name(),
                         c.accent.name(), c.muted.name()));

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(14, 12, 14, 12);
  root->setSpacing(10);

  auto* head = new QHBoxLayout();
  auto* title = new QLabel("Command Palette", this);
  QFont tf = title->font();
  tf.setBold(true);
  tf.setPointSize(tf.pointSize() + 2);
  title->setFont(tf);
  head->addWidget(title);
  head->addStretch(1);

  auto* hint = new QLabel("↑/↓ select · Enter run · Esc close", this);
  hint->setStyleSheet(QString("color: %1;").arg(c.muted.name()));
  head->addWidget(hint);
  root->addLayout(head);

  search_edit_ = new QLineEdit(this);
  search_edit_->setObjectName("paletteSearch");
  search_edit_->setPlaceholderText(
      "Jump to screen or run a command (e.g. Review, Load Folder, Reveal)…");
  search_edit_->setClearButtonEnabled(true);
  search_edit_->installEventFilter(this);
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString&) { rebuild_results(); });
  root->addWidget(search_edit_);

  list_ = new QListWidget(this);
  list_->setObjectName("paletteList");
  list_->setSelectionMode(QAbstractItemView::SingleSelection);
  list_->setMouseTracking(true);
  list_->setUniformItemSizes(true);
  list_->setItemDelegate(new PaletteItemDelegate(c, list_));
  connect(list_, &QListWidget::itemActivated, this, [this](QListWidgetItem*) { execute_selected(); });
  connect(list_, &QListWidget::itemDoubleClicked, this,
          [this](QListWidgetItem*) { execute_selected(); });
  root->addWidget(list_, 1);

  empty_label_ = new QLabel(QStringLiteral("No matching screens or commands."), this);
  empty_label_->setObjectName(QStringLiteral("paletteEmpty"));
  empty_label_->setAlignment(Qt::AlignCenter);
  empty_label_->setWordWrap(true);
  empty_label_->hide();
  root->addWidget(empty_label_, 1);

  auto* foot = new QHBoxLayout();
  count_label_ = new QLabel(this);
  count_label_->setStyleSheet(QString("color: %1;").arg(c.muted.name()));
  foot->addWidget(count_label_, 1);

  auto* run_btn = new QPushButton("Run", this);
  connect(run_btn, &QPushButton::clicked, this, [this]() { execute_selected(); });
  foot->addWidget(run_btn);

  auto* close_btn = new QPushButton("Close", this);
  connect(close_btn, &QPushButton::clicked, this, &QDialog::reject);
  foot->addWidget(close_btn);
  root->addLayout(foot);

  rebuild_results();
}

void CommandPaletteDialog::set_query(const QString& query) {
  if (search_edit_) search_edit_->setText(query);
}

QString CommandPaletteDialog::query() const {
  return search_edit_ ? search_edit_->text() : QString();
}

int CommandPaletteDialog::result_count() const {
  return static_cast<int>(filtered_.size());
}

QStringList CommandPaletteDialog::result_labels() const {
  QStringList out;
  out.reserve(static_cast<int>(filtered_.size()));
  for (const auto& r : filtered_) {
    out << QString::fromStdString(r.entry.label);
  }
  return out;
}

std::string CommandPaletteDialog::selected_entry_id() const {
  if (!list_) return {};
  const int row = list_->currentRow();
  if (row < 0 || static_cast<size_t>(row) >= filtered_.size()) return {};
  return filtered_[static_cast<size_t>(row)].entry.id;
}

void CommandPaletteDialog::select_row(int row) {
  if (!list_ || filtered_.empty()) return;
  const int clamped = std::clamp(row, 0, static_cast<int>(filtered_.size()) - 1);
  list_->setCurrentRow(clamped);
}

bool CommandPaletteDialog::execute_selected() {
  if (!list_) return false;
  int row = list_->currentRow();
  if (row < 0 && !filtered_.empty()) row = 0;
  return execute_row(row);
}

bool CommandPaletteDialog::execute_row(int row) {
  if (row < 0 || static_cast<size_t>(row) >= filtered_.size()) return false;
  const PaletteEntry chosen = filtered_[static_cast<size_t>(row)].entry;
  const auto cb = on_execute_;
  accept();
  if (cb) cb(chosen);
  return true;
}

void CommandPaletteDialog::rebuild_results() {
  const std::string q = search_edit_ ? search_edit_->text().toStdString() : "";
  filtered_ = filter_palette_entries(all_entries_, q);

  list_->clear();
  for (const auto& r : filtered_) {
    auto* item = new QListWidgetItem(QString::fromStdString(r.entry.label), list_);
    item->setData(kRoleCategory, QString::fromStdString(r.entry.category));
    item->setData(kRoleShortcut, QString::fromStdString(r.entry.shortcut));
    item->setData(kRoleKind, static_cast<int>(r.entry.kind));
    if (!r.entry.keywords.empty()) {
      item->setToolTip(QString::fromStdString(r.entry.category + " — " + r.entry.label));
    }
  }

  const bool any = !filtered_.empty();
  if (any) {
    list_->setCurrentRow(0);
    count_label_->setText(
        QString("Showing %1 of %2 commands").arg(filtered_.size()).arg(all_entries_.size()));
  } else {
    count_label_->setText(QStringLiteral("No matching screens or commands"));
  }
  list_->setVisible(any);
  if (empty_label_) empty_label_->setVisible(!any);
}

void CommandPaletteDialog::move_selection(int delta) {
  if (!list_ || filtered_.empty()) return;
  const int count = static_cast<int>(filtered_.size());
  int cur = list_->currentRow();
  if (cur < 0) cur = 0;
  const int next = (cur + delta % count + count) % count;
  list_->setCurrentRow(next);
  list_->scrollToItem(list_->item(next));
}

bool CommandPaletteDialog::eventFilter(QObject* watched, QEvent* event) {
  if (watched == search_edit_ && event->type() == QEvent::KeyPress) {
    auto* ke = static_cast<QKeyEvent*>(event);
    if (ke->key() == Qt::Key_Down) {
      move_selection(1);
      return true;
    }
    if (ke->key() == Qt::Key_Up) {
      move_selection(-1);
      return true;
    }
    if (ke->key() == Qt::Key_PageDown) {
      move_selection(6);
      return true;
    }
    if (ke->key() == Qt::Key_PageUp) {
      move_selection(-6);
      return true;
    }
    if (ke->key() == Qt::Key_Return || ke->key() == Qt::Key_Enter) {
      execute_selected();
      return true;
    }
    if (ke->key() == Qt::Key_Escape) {
      reject();
      return true;
    }
    if ((ke->modifiers() & Qt::ControlModifier) && ke->key() == Qt::Key_K) {
      reject();
      return true;
    }
  }
  return QDialog::eventFilter(watched, event);
}

void CommandPaletteDialog::center_over_parent() {
  if (QWidget* p = parentWidget()) {
    const QPoint center = p->mapToGlobal(p->rect().center());
    move(center.x() - width() / 2, std::max(24, center.y() - height() / 2 - 40));
  }
}

void CommandPaletteDialog::showEvent(QShowEvent* event) {
  QDialog::showEvent(event);
  center_over_parent();
  if (search_edit_) {
    search_edit_->setFocus(Qt::PopupFocusReason);
    search_edit_->selectAll();
  }
}

}  // namespace rp::dashboard
