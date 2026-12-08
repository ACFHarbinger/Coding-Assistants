#include "dashboard/screens/cast/cast_characters_view.hpp"

#include <QHeaderView>
#include <QLineEdit>
#include <QSignalBlocker>
#include <QSplitter>
#include <QTableWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_profile_panel.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::cast {

CharactersView::CharactersView(QWidget* parent) : ViewBase(parent) {
  splitter_ = new QSplitter(Qt::Horizontal, this);
  auto* left = new QWidget(splitter_);
  auto* left_layout = new QVBoxLayout(left);
  left_layout->setContentsMargins(0, 0, 0, 0);
  filter_ = new QLineEdit(left);
  filter_->setPlaceholderText(QStringLiteral("Filter by name, id or trait..."));
  filter_->setClearButtonEnabled(true);
  filter_->setAccessibleName(QStringLiteral("Filter characters"));
  list_ = make_table({"Name", "Category", "Age", "Rarity"}, QStringLiteral("Characters"), left);
  list_->setSelectionBehavior(QAbstractItemView::SelectRows);
  list_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  list_->horizontalHeader()->setStretchLastSection(false);
  list_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  left_layout->addWidget(filter_);
  left_layout->addWidget(list_, 1);
  splitter_->addWidget(left);
  profile_ = new ProfilePanel(splitter_);
  splitter_->addWidget(profile_);
  auto* layout = new QVBoxLayout(this);
  layout->addWidget(splitter_);
  common::LayoutStore::bind_splitter("cast", "characters", splitter_, {360, 640});

  connect(filter_, &QLineEdit::textChanged, this, [this]() { fill(); });
  wire_selection(list_, this);
  connect(profile_, &ViewBase::character_picked, this, &ViewBase::character_picked);
  connect(profile_, &ViewBase::character_opened, this, &ViewBase::character_opened);
}

void CharactersView::reset_layout() { splitter_->setSizes({360, 640}); }

void CharactersView::focus_filter() {
  filter_->setFocus(Qt::ShortcutFocusReason);
  filter_->selectAll();
}

void CharactersView::set_data(const View& view) {
  view_ = view;
  fill();
}

void CharactersView::fill() {
  const QString needle = filter_->text().trimmed();
  const QSignalBlocker block(list_);
  list_->setRowCount(0);
  for (const Record& r : view_.records) {
    if (!needle.isEmpty()) {
      QString haystack = r.label + QLatin1Char(' ') + r.id + QLatin1Char(' ') + r.category;
      for (auto it = r.values.begin(); it != r.values.end(); ++it) {
        haystack += QLatin1Char(' ') + value_text(it.value());
      }
      if (!haystack.contains(needle, Qt::CaseInsensitive)) continue;
    }
    const int row = list_->rowCount();
    list_->insertRow(row);
    const QJsonValue age = r.values.value(QStringLiteral("age"));
    const QString apparent = r.values.value(QStringLiteral("apparent_age")).toString();
    list_->setItem(row, 0, cell(r.label, r.id));
    list_->setItem(row, 1, cell(r.category, r.id));
    list_->setItem(row, 2, cell(age.isDouble() ? value_text(age)
                                               : apparent.isEmpty() ? QStringLiteral("TBD")
                                                                    : apparent,
                                r.id));
    list_->setItem(row, 3, cell(view_.rarity.contains(r.id)
                                    ? QString::number(view_.rarity.value(r.id), 'f', 2)
                                    : QStringLiteral("-"),
                                r.id, QStringLiteral("Mean surprisal of the decided traits")));
  }
  note_empty(list_, needle.isEmpty() ? QStringLiteral("No characters in this view.")
                                     : QStringLiteral("No character matches the filter."));
  set_selected(selected_);
}

void CharactersView::set_selected(const QString& id) {
  selected_ = id;
  const QSignalBlocker block(list_);
  for (int row = 0; row < list_->rowCount(); ++row) {
    if (list_->item(row, 0)->data(kIdRole).toString() == id) {
      list_->setCurrentCell(row, 0);
      list_->scrollToItem(list_->item(row, 0));
    }
  }
  highlight_rows(list_, id);
  profile_->set_selected(id);
}

}  // namespace rp::dashboard::cast
