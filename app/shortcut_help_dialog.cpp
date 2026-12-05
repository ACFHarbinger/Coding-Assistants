#include "dashboard/app/shortcut_help_dialog.hpp"

#include <QColor>
#include <QEvent>
#include <QFont>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QPushButton>
#include <QShowEvent>

#include <algorithm>
#include <utility>

namespace rp::dashboard {

namespace {

struct HelpColors {
  QColor bg;
  QColor card_bg;
  QColor border;
  QColor text;
  QColor muted;
  QColor accent;
  QColor key_bg;
  QColor key_border;
};

HelpColors help_colors_for_theme(const std::string& theme_id) {
  if (theme_id == "parchment") {
    return {
        QColor("#f4ece0"),
        QColor("#fcf8f2"),
        QColor("#d4c3aa"),
        QColor("#261911"),
        QColor("#6e5b49"),
        QColor("#b33b2e"),
        QColor("#eadcc8"),
        QColor("#c7b296"),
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
        QColor("#232c40"),
        QColor("#435273"),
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
      QColor("#2f2018"),
      QColor("#634432"),
  };
}

}  // namespace

ShortcutHelpDialog::ShortcutHelpDialog(const std::string& active_screen_label,
                                       std::vector<ShortcutGroup> groups,
                                       const std::string& theme_id,
                                       QWidget* parent)
    : QDialog(parent),
      active_screen_label_(active_screen_label),
      all_groups_(std::move(groups)),
      theme_id_(theme_id) {
  setWindowTitle(QString("Keyboard Shortcuts — %1")
                     .arg(QString::fromStdString(active_screen_label_.empty()
                                                     ? "Dashboard"
                                                     : active_screen_label_)));
  setObjectName("shortcutHelpDialog");
  setWindowFlags(Qt::Dialog | Qt::WindowTitleHint | Qt::WindowCloseButtonHint);
  setMinimumSize(620, 440);
  resize(720, 540);

  const HelpColors c = help_colors_for_theme(theme_id_);
  setStyleSheet(QString(R"(
    QDialog#shortcutHelpDialog {
      background: %1;
      color: %2;
      border: 1px solid %3;
    }
    QLineEdit#shortcutFilter {
      background: %4;
      color: %2;
      border: 1px solid %3;
      border-radius: 5px;
      padding: 6px 28px 6px 10px;
      font-size: 13px;
    }
    QFrame#shortcutCard {
      background: %4;
      border: 1px solid %3;
      border-radius: 7px;
    }
    QLabel#keycapBadge {
      background: %5;
      color: %2;
      border: 1px solid %6;
      border-radius: 4px;
      padding: 3px 8px;
      font-family: monospace;
      font-weight: bold;
    }
  )")
                    .arg(c.bg.name(), c.text.name(), c.border.name(), c.card_bg.name(),
                         c.key_bg.name(), c.key_border.name()));

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(16, 14, 16, 14);
  root->setSpacing(10);

  auto* head = new QHBoxLayout();
  auto* title_col = new QVBoxLayout();
  title_col->setSpacing(2);
  auto* title = new QLabel(
      QString("Keyboard Shortcuts — %1")
          .arg(QString::fromStdString(active_screen_label_.empty() ? "Dashboard"
                                                                   : active_screen_label_)),
      this);
  QFont tf = title->font();
  tf.setBold(true);
  tf.setPointSize(tf.pointSize() + 3);
  title->setFont(tf);
  auto* subtitle = new QLabel(
      "Active screen shortcuts and global dashboard bindings. F1 closes. Esc clears the filter, then closes.",
      this);
  subtitle->setStyleSheet(QString("color: %1;").arg(c.muted.name()));
  title_col->addWidget(title);
  title_col->addWidget(subtitle);
  head->addLayout(title_col, 1);
  root->addLayout(head);

  filter_edit_ = new QLineEdit(this);
  filter_edit_->setObjectName("shortcutFilter");
  filter_edit_->setPlaceholderText("Filter shortcuts (e.g. keep, frame, zoom, palette)…");
  filter_edit_->setClearButtonEnabled(true);
  filter_edit_->installEventFilter(this);
  connect(filter_edit_, &QLineEdit::textChanged, this, [this](const QString&) { rebuild_body(); });
  root->addWidget(filter_edit_);

  scroll_ = new QScrollArea(this);
  scroll_->setWidgetResizable(true);
  scroll_->setFrameShape(QFrame::NoFrame);
  body_host_ = new QWidget(scroll_);
  body_layout_ = new QVBoxLayout(body_host_);
  body_layout_->setContentsMargins(0, 0, 4, 0);
  body_layout_->setSpacing(10);
  scroll_->setWidget(body_host_);
  root->addWidget(scroll_, 1);

  auto* foot = new QHBoxLayout();
  count_label_ = new QLabel(this);
  count_label_->setStyleSheet(QString("color: %1;").arg(c.muted.name()));
  foot->addWidget(count_label_, 1);

  auto* close_btn = new QPushButton("Close (Esc)", this);
  connect(close_btn, &QPushButton::clicked, this, &QDialog::accept);
  foot->addWidget(close_btn);
  root->addLayout(foot);

  rebuild_body();
}

void ShortcutHelpDialog::set_filter(const QString& query) {
  if (filter_edit_) filter_edit_->setText(query);
}

QString ShortcutHelpDialog::filter() const {
  return filter_edit_ ? filter_edit_->text() : QString();
}

int ShortcutHelpDialog::visible_group_count() const {
  return static_cast<int>(visible_groups_.size());
}

int ShortcutHelpDialog::visible_shortcut_count() const {
  int total = 0;
  for (const auto& g : visible_groups_) total += static_cast<int>(g.items.size());
  return total;
}

QStringList ShortcutHelpDialog::visible_group_titles() const {
  QStringList out;
  for (const auto& g : visible_groups_) out << QString::fromStdString(g.title);
  return out;
}

QStringList ShortcutHelpDialog::rendered_keys() const {
  QStringList out;
  for (const auto& g : visible_groups_) {
    for (const auto& item : g.items) out << QString::fromStdString(item.keys);
  }
  return out;
}

void ShortcutHelpDialog::rebuild_body() {
  while (QLayoutItem* item = body_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }

  const std::string q = filter_edit_ ? filter_edit_->text().toStdString() : "";
  visible_groups_ = filter_shortcut_groups(all_groups_, q);

  const HelpColors c = help_colors_for_theme(theme_id_);

  if (visible_groups_.empty()) {
    auto* empty = new QLabel("No shortcuts match that filter.", body_host_);
    empty->setStyleSheet(QString("color: %1; padding: 16px;").arg(c.muted.name()));
    empty->setAlignment(Qt::AlignCenter);
    body_layout_->addWidget(empty);
  } else {
    for (const auto& group : visible_groups_) {
      auto* card = new QFrame(body_host_);
      card->setObjectName("shortcutCard");
      auto* cl = new QVBoxLayout(card);
      cl->setContentsMargins(12, 10, 12, 10);
      cl->setSpacing(8);

      auto* gtitle = new QLabel(QString::fromStdString(group.title), card);
      QFont gf = gtitle->font();
      gf.setBold(true);
      gf.setPointSize(gf.pointSize() + 1);
      gtitle->setFont(gf);
      gtitle->setStyleSheet(
          QString("background: transparent; border: none; color: %1;").arg(c.accent.name()));
      cl->addWidget(gtitle);

      auto* grid = new QGridLayout();
      grid->setHorizontalSpacing(14);
      grid->setVerticalSpacing(6);
      grid->setColumnStretch(0, 0);
      grid->setColumnStretch(1, 1);

      for (size_t i = 0; i < group.items.size(); ++i) {
        const auto& hint = group.items[i];
        auto* key_lbl = new QLabel(QString::fromStdString(hint.keys), card);
        key_lbl->setObjectName("keycapBadge");
        key_lbl->setAlignment(Qt::AlignCenter);
        key_lbl->setMinimumWidth(110);

        auto* desc_lbl = new QLabel(QString::fromStdString(hint.description), card);
        desc_lbl->setStyleSheet("background: transparent; border: none;");
        desc_lbl->setWordWrap(true);

        grid->addWidget(key_lbl, static_cast<int>(i), 0, Qt::AlignLeft | Qt::AlignVCenter);
        grid->addWidget(desc_lbl, static_cast<int>(i), 1, Qt::AlignVCenter);
      }

      cl->addLayout(grid);
      body_layout_->addWidget(card);
    }
  }

  body_layout_->addStretch(1);

  int total_all = 0;
  for (const auto& g : all_groups_) total_all += static_cast<int>(g.items.size());
  count_label_->setText(QString("%1 of %2 shortcuts shown across %3 group%4")
                            .arg(visible_shortcut_count())
                            .arg(total_all)
                            .arg(visible_group_count())
                            .arg(visible_group_count() == 1 ? "" : "s"));
}

void ShortcutHelpDialog::handle_escape() {
  if (filter_edit_ && !filter_edit_->text().isEmpty()) {
    filter_edit_->clear();
    return;
  }
  accept();
}

bool ShortcutHelpDialog::eventFilter(QObject* watched, QEvent* event) {
  if (watched == filter_edit_ && event->type() == QEvent::KeyPress) {
    auto* ke = static_cast<QKeyEvent*>(event);
    if (ke->key() == Qt::Key_Escape) {
      handle_escape();
      return true;
    }
  }
  return QDialog::eventFilter(watched, event);
}

void ShortcutHelpDialog::keyPressEvent(QKeyEvent* event) {
  if (event->key() == Qt::Key_Escape) {
    handle_escape();
    event->accept();
    return;
  }
  if (event->key() == Qt::Key_F1) {
    accept();
    return;
  }
  QDialog::keyPressEvent(event);
}

void ShortcutHelpDialog::center_over_parent() {
  if (QWidget* p = parentWidget()) {
    const QPoint center = p->mapToGlobal(p->rect().center());
    move(center.x() - width() / 2, std::max(24, center.y() - height() / 2 - 20));
  }
}

void ShortcutHelpDialog::showEvent(QShowEvent* event) {
  QDialog::showEvent(event);
  center_over_parent();
  if (filter_edit_) filter_edit_->setFocus(Qt::PopupFocusReason);
}

}  // namespace rp::dashboard
