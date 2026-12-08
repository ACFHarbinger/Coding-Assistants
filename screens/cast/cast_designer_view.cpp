#include "dashboard/screens/cast/cast_designer_view.hpp"

#include <QComboBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QSignalBlocker>
#include <QSpinBox>
#include <QSplitter>
#include <QTableWidget>
#include <QTimer>
#include <QTreeWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::cast {
namespace {

// Bookkeeping fields are not things a sketch has.
bool is_trait(const Field& field) {
  return field.kind != QStringLiteral("tags") && field.path != QStringLiteral("category") &&
         field.path != QStringLiteral("status") && !field.path.startsWith(QStringLiteral("art."));
}

// To the two decimals shown, so a change that reads 0.00 draws no bar and no minus sign.
double shown(double change) { return qRound(change * 100) / 100.0; }

QString signed_text(double change) {
  return (change >= 0 ? QStringLiteral("+") : QString()) + QString::number(change, 'f', 2);
}

QString trait_lines(const std::vector<TraitValue>& values) {
  QStringList out;
  for (const TraitValue& v : values) out << field_label(v.path) + QStringLiteral(" ") + v.value;
  return out.isEmpty() ? QStringLiteral("none") : out.join(QStringLiteral(", "));
}

}  // namespace

DesignerView::DesignerView(QWidget* parent) : ViewBase(parent) {
  debounce_ = new QTimer(this);
  debounce_->setSingleShot(true);
  debounce_->setInterval(300);
  connect(debounce_, &QTimer::timeout, this, [this]() { flush_whatif(); });

  splitter_ = new QSplitter(Qt::Horizontal, this);
  splitter_->addWidget(build_pickers(splitter_));
  splitter_->addWidget(build_results(splitter_));
  auto* layout = new QVBoxLayout(this);
  layout->addWidget(splitter_, 1);
  status_ = muted_label(QString(), this);
  layout->addWidget(status_);
  common::LayoutStore::bind_splitter("cast", "designer", splitter_, {340, 660});
}

QWidget* DesignerView::build_pickers(QWidget* parent) {
  QVBoxLayout* body = nullptr;
  auto* box = section(QStringLiteral("Traits"), parent, &body);
  auto* page = new QWidget;
  form_ = new QFormLayout(page);
  form_->setLabelAlignment(Qt::AlignRight | Qt::AlignVCenter);
  body->addWidget(scroll_page(page, box), 1);

  auto* row = new QHBoxLayout;
  stub_category_ = new QComboBox(box);
  stub_category_->setAccessibleName(QStringLiteral("Category of the card stub"));
  auto* copy = new QPushButton(QStringLiteral("Copy card stub"), box);
  copy->setObjectName(QStringLiteral("cast_copy_stub"));
  copy->setToolTip(QStringLiteral("Copy a card with the traits picked above to the clipboard"));
  row->addWidget(stub_category_, 1);
  row->addWidget(copy);
  body->addLayout(row);
  auto* row2 = new QHBoxLayout;
  auto* clear = new QPushButton(QStringLiteral("Clear traits"), box);
  auto* explorer = new QPushButton(QStringLiteral("Open HTML explorer"), box);
  explorer->setObjectName(QStringLiteral("cast_open_html"));
  row2->addWidget(clear);
  row2->addWidget(explorer);
  body->addLayout(row2);

  connect(copy, &QPushButton::clicked, this, [this]() { copy_stub(); });
  connect(clear, &QPushButton::clicked, this, [this]() { set_traits({}); });
  connect(explorer, &QPushButton::clicked, this, &DesignerView::html_requested);
  return box;
}

QWidget* DesignerView::build_results(QWidget* parent) {
  auto* column = new QSplitter(Qt::Vertical, parent);

  QVBoxLayout* body = nullptr;
  auto* what = section(QStringLiteral("What if they joined?"), column, &body);
  whatif_summary_ = muted_label(QStringLiteral("Pick a trait to see its effect."), what);
  body->addWidget(whatif_summary_);
  auto* split = new QHBoxLayout;
  neighbours_ = make_table({"Looks most like", "Score", "Both have"},
                           QStringLiteral("What-if look-alikes"), what);
  wrap_last_column(neighbours_, 140);
  split->addWidget(neighbours_, 3);
  deltas_ = new BarChart;
  deltas_->setAccessibleName(QStringLiteral("Change in diversity per field"));
  split->addWidget(scroll_page(deltas_, what), 2);
  body->addLayout(split, 1);
  wire_selection(neighbours_, this);
  column->addWidget(what);

  auto* ideas = section(QStringLiteral("Suggestions"), column, &body);
  auto* row = new QHBoxLayout;
  count_ = new QSpinBox(ideas);
  count_->setRange(1, 8);
  count_->setValue(3);
  count_->setAccessibleName(QStringLiteral("Number of suggestions"));
  seed_ = new QSpinBox(ideas);
  seed_->setRange(0, 999999999);
  seed_->setAccessibleName(QStringLiteral("Seed"));
  auto* suggest = new QPushButton(QStringLiteral("Suggest"), ideas);
  suggest->setObjectName(QStringLiteral("cast_suggest"));
  suggest->setToolTip(QStringLiteral("Trait sheets that keep the picked traits and fill gaps"));
  auto* again = new QPushButton(QStringLiteral("Reroll"), ideas);
  again->setObjectName(QStringLiteral("cast_reroll"));
  use_ = new QPushButton(QStringLiteral("Use in pickers"), ideas);
  use_->setEnabled(false);
  copy_suggestion_ = new QPushButton(QStringLiteral("Copy its stub"), ideas);
  copy_suggestion_->setObjectName(QStringLiteral("cast_copy_suggestion"));
  copy_suggestion_->setToolTip(
      QStringLiteral("Copy a card with the chosen suggestion's traits to the clipboard"));
  copy_suggestion_->setEnabled(false);
  row->addWidget(new QLabel(QStringLiteral("Count"), ideas));
  row->addWidget(count_);
  row->addWidget(new QLabel(QStringLiteral("Seed"), ideas));
  row->addWidget(seed_);
  row->addWidget(suggest);
  row->addWidget(again);
  row->addWidget(use_);
  row->addWidget(copy_suggestion_);
  row->addStretch(1);
  body->addLayout(row);
  suggest_note_ = muted_label(QStringLiteral("Press Suggest for trait sheets."), ideas);
  body->addWidget(suggest_note_);
  suggestions_ = new QTreeWidget(ideas);
  suggestions_->setAccessibleName(QStringLiteral("Suggestions"));
  suggestions_->setHeaderLabels({QStringLiteral("Suggestion"), QStringLiteral("Value")});
  suggestions_->header()->setSectionResizeMode(0, QHeaderView::ResizeToContents);
  body->addWidget(suggestions_, 1);
  column->addWidget(ideas);

  connect(suggest, &QPushButton::clicked, this, [this]() { request_suggestions(); });
  connect(again, &QPushButton::clicked, this, [this]() { reroll(); });
  connect(use_, &QPushButton::clicked, this, [this]() { use_suggestion(); });
  connect(copy_suggestion_, &QPushButton::clicked, this,
          [this]() { copy_suggestion_stub(); });
  connect(suggestions_, &QTreeWidget::currentItemChanged, this,
          [this]() { enable_suggestion_actions(); });
  return column;
}

void DesignerView::reset_layout() { splitter_->setSizes({340, 660}); }

void DesignerView::set_meta(const Meta& meta) {
  const QJsonObject keep = traits();
  const QString keep_category = stub_category_->currentText();
  meta_ = meta;
  while (form_->rowCount() > 0) form_->removeRow(0);
  singles_.clear();
  multis_.clear();
  for (const Field& field : meta.fields) {
    if (!is_trait(field)) continue;
    const QString label = field_label(field.path);
    if (field.kind == QStringLiteral("multi")) {
      auto* list = new QListWidget;
      list->setAccessibleName(label);
      for (const auto& value : field.values) {
        auto* item = new QListWidgetItem(value_text(value), list);
        item->setFlags(Qt::ItemIsEnabled | Qt::ItemIsUserCheckable | Qt::ItemIsSelectable);
        item->setData(Qt::UserRole, value.toVariant());
        item->setCheckState(Qt::Unchecked);
      }
      list->setFixedHeight(110);
      connect(list, &QListWidget::itemChanged, this, [this]() { traits_changed(); });
      form_->addRow(label, list);
      multis_.insert(field.path, list);
      continue;
    }
    auto* combo = new QComboBox;
    combo->setAccessibleName(label);
    combo->addItem(QStringLiteral("(any)"));
    for (const auto& value : field.values) {
      const QString text = value_text(value);
      combo->addItem(is_colour_field(field.path) ? swatch_icon(swatch_for(text, meta.swatches)) : QIcon(),
                     text, value.toVariant());
    }
    connect(combo, &QComboBox::currentIndexChanged, this, [this]() { traits_changed(); });
    form_->addRow(label, combo);
    singles_.insert(field.path, combo);
  }
  const QSignalBlocker block(stub_category_);
  stub_category_->clear();
  stub_category_->addItems(meta.category_order());
  if (!keep_category.isEmpty()) stub_category_->setCurrentText(keep_category);
  if (!keep.isEmpty()) set_traits(keep);
}

void DesignerView::set_filter_category(const QString& category) {
  if (stub_category_->findText(category) >= 0) stub_category_->setCurrentText(category);
}

QString DesignerView::stub_category() const { return stub_category_->currentText(); }

QJsonObject DesignerView::traits() const {
  QJsonObject out;
  for (auto it = singles_.begin(); it != singles_.end(); ++it) {
    if (it.value()->currentIndex() > 0) {
      out.insert(it.key(), QJsonValue::fromVariant(it.value()->currentData()));
    }
  }
  for (auto it = multis_.begin(); it != multis_.end(); ++it) {
    QJsonArray values;
    for (int i = 0; i < it.value()->count(); ++i) {
      const QListWidgetItem* item = it.value()->item(i);
      if (item->checkState() == Qt::Checked) {
        values.append(QJsonValue::fromVariant(item->data(Qt::UserRole)));
      }
    }
    if (!values.isEmpty()) out.insert(it.key(), values);
  }
  return out;
}

void DesignerView::set_trait(const QString& path, const QJsonValue& value) {
  if (QComboBox* combo = singles_.value(path)) {
    int index = 0;
    for (int i = 1; i < combo->count(); ++i) {
      if (combo->itemText(i) == value_text(value)) index = i;
    }
    combo->setCurrentIndex(index);
  } else if (QListWidget* list = multis_.value(path)) {
    QStringList wanted;
    for (const auto& v : value.toArray()) wanted << value_text(v);
    if (value.isString()) wanted << value.toString();
    for (int i = 0; i < list->count(); ++i) {
      list->item(i)->setCheckState(wanted.contains(list->item(i)->text()) ? Qt::Checked
                                                                         : Qt::Unchecked);
    }
  }
}

void DesignerView::set_traits(const QJsonObject& traits) {
  for (auto it = singles_.cbegin(); it != singles_.cend(); ++it) {
    set_trait(it.key(), traits.value(it.key()));
  }
  for (auto it = multis_.cbegin(); it != multis_.cend(); ++it) {
    set_trait(it.key(), traits.value(it.key()));
  }
}

void DesignerView::traits_changed() { debounce_->start(); }

void DesignerView::flush_whatif() {
  debounce_->stop();
  emit whatif_requested(traits());  // empty too: it supersedes a request still on its way
}

int DesignerView::seed() const { return seed_->value(); }

void DesignerView::request_suggestions() {
  suggest_note_->setText(QStringLiteral("Working..."));
  emit suggest_requested(traits(), count_->value(), seed_->value());
}

void DesignerView::reroll() {
  seed_->setValue(seed_->value() >= seed_->maximum() ? 0 : seed_->value() + 1);
  request_suggestions();
}

int DesignerView::chosen_suggestion() const {
  QTreeWidgetItem* item = suggestions_->currentItem();
  while (item && item->parent()) item = item->parent();
  const int index = item ? suggestions_->indexOfTopLevelItem(item) : -1;
  return index < static_cast<int>(sketches_.size()) ? index : -1;
}

void DesignerView::use_suggestion() {
  const int index = chosen_suggestion();
  if (index >= 0) set_traits(sketches_[static_cast<size_t>(index)].traits);
}

void DesignerView::enable_suggestion_actions() {
  const bool chosen = chosen_suggestion() >= 0;
  use_->setEnabled(chosen);
  copy_suggestion_->setEnabled(chosen);
}

void DesignerView::copy_stub() {
  const QJsonObject picked = traits();
  const QString what = picked.isEmpty()
                           ? QStringLiteral("a blank card (no trait is picked)")
                           : QStringLiteral("the %1 picked trait(s)").arg(picked.size());
  show_status(QStringLiteral("Asking for the stub of %1...").arg(what));
  emit stub_requested(picked, stub_category(), what);
}

void DesignerView::copy_suggestion_stub() {
  const int index = chosen_suggestion();
  if (index < 0) return;
  const QString what = QStringLiteral("suggestion %1").arg(index + 1);
  show_status(QStringLiteral("Asking for the stub of %1...").arg(what));
  emit stub_requested(sketches_[static_cast<size_t>(index)].traits, stub_category(), what);
}

void DesignerView::show_status(const QString& text) { status_->setText(text); }

QString DesignerView::status() const { return status_->text(); }

QString DesignerView::whatif_summary() const { return whatif_summary_->text(); }

void DesignerView::show_whatif_message(const QString& text) {
  whatif_summary_->setText(text);
  neighbours_->setRowCount(0);
  note_empty(neighbours_, {});  // the line above says why there is nothing
  deltas_->set_bars({}, BarChart::Mode::Change);
}

void DesignerView::show_whatif(const Sketch& sketch) {
  whatif_summary_->setText(
      QStringLiteral("Diversity %1. Fills gaps: %2. Joins crowds: %3.")
          .arg(signed_text(shown(sketch.total_gain)), trait_lines(sketch.fills_gaps),
               trait_lines(sketch.adds_to_crowded)));
  if (sketch.neighbours.empty()) {
    whatif_summary_->setText(whatif_summary_->text() +
                             QStringLiteral(" Too little is decided to compare looks with anyone; "
                                            "pick more traits."));
  }
  neighbours_->setRowCount(0);
  for (const Neighbour& n : sketch.neighbours) {
    const int row = neighbours_->rowCount();
    neighbours_->insertRow(row);
    neighbours_->setItem(row, 0, cell(n.label, n.id));
    neighbours_->setItem(row, 1, cell(QString::number(n.score, 'f', 2), n.id));
    neighbours_->setItem(row, 2, cell(n.shared.join(QStringLiteral("; ")), n.id,
                                      n.shared.join(QStringLiteral("\n"))));
  }
  note_empty(neighbours_, QStringLiteral("Nobody to compare looks with."));
  std::vector<Bar> bars;
  for (const DiversityDelta& d : sketch.diversity) {
    Bar bar;
    bar.label = field_label(d.path);
    bar.value = shown(d.delta);
    bar.value_text = signed_text(bar.value);
    bar.tip = QStringLiteral("%1: diversity %2 to %3")
                  .arg(bar.label)
                  .arg(d.before, 0, 'f', 2)
                  .arg(d.after, 0, 'f', 2);
    bars.push_back(std::move(bar));
  }
  deltas_->set_bars(std::move(bars), BarChart::Mode::Change);
  set_selected(selected_);
}

void DesignerView::show_suggest_message(const QString& text) { suggest_note_->setText(text); }

void DesignerView::show_suggestions(const Suggestions& suggestions) {
  sketches_ = suggestions.sketches;
  suggest_note_->setText(sketches_.empty()
                             ? QStringLiteral("No suggestion satisfies these traits.")
                             : QStringLiteral("Seed %1. The same seed gives the same list.")
                                   .arg(suggestions.seed));
  suggestions_->clear();
  for (size_t i = 0; i < sketches_.size(); ++i) {
    const Sketch& sketch = sketches_[i];
    const QString closest =
        sketch.neighbours.empty()
            ? QStringLiteral("nobody to compare with")
            : QStringLiteral("closest: %1 %2")
                  .arg(sketch.neighbours.front().label)
                  .arg(sketch.neighbours.front().score, 0, 'f', 2);
    auto* top = new QTreeWidgetItem(
        suggestions_,
        {QStringLiteral("%1. score %2").arg(i + 1).arg(sketch.score.value_or(0), 0, 'f', 2),
         QStringLiteral("%1; fills %2 gap(s)").arg(closest).arg(sketch.fills_gaps.size())});
    for (auto it = sketch.traits.begin(); it != sketch.traits.end(); ++it) {
      const QString text = value_text(it.value());
      auto* child = new QTreeWidgetItem(top, {field_label(it.key()), text});
      if (is_colour_field(it.key())) child->setIcon(1, swatch_icon(swatch_for(text, meta_.swatches)));
    }
    top->setExpanded(i == 0);
  }
  if (suggestions_->topLevelItemCount() > 0) {
    suggestions_->setCurrentItem(suggestions_->topLevelItem(0));
  }
  enable_suggestion_actions();
}

void DesignerView::set_selected(const QString& id) {
  selected_ = id;
  highlight_rows(neighbours_, id);
}

}  // namespace rp::dashboard::cast
