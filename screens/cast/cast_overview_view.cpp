#include "dashboard/screens/cast/cast_overview_view.hpp"

#include <QComboBox>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QTableWidget>
#include <QVBoxLayout>

#include <algorithm>

#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"

namespace rp::dashboard::cast {
namespace {

QString names(const View& view, const QStringList& ids, int most = 8) {
  QStringList out;
  for (const QString& id : ids.mid(0, most)) out << view.label(id);
  if (ids.size() > most) out << QStringLiteral("and %1 more").arg(ids.size() - most);
  return out.join(QStringLiteral(", "));
}

std::vector<BarSegment> segments(const QStringList& order, const QMap<QString, int>& by_category) {
  std::vector<BarSegment> out;
  for (int slot = 0; slot < order.size(); ++slot) {
    const int count = by_category.value(order.at(slot));
    if (count > 0) out.push_back({slot, count});
  }
  return out;
}

QMap<QString, QString> labels_of(const View& view) {
  QMap<QString, QString> out;
  for (const Record& r : view.records) out.insert(r.id, r.label);
  return out;
}

}  // namespace

OverviewView::OverviewView(QWidget* parent) : ViewBase(parent) {
  auto* page = new QWidget;
  auto* layout = new QVBoxLayout(page);
  layout->setSpacing(10);

  auto* tiles = new QHBoxLayout;
  const char* captions[5] = {"characters in view", "allowed values nobody has", "crowded values",
                             "flagged look-alike pairs",
                             "undecided fields on base cards"};
  for (int i = 0; i < 5; ++i) {
    auto* tile = new QFrame(page);
    tile->setObjectName(QStringLiteral("pipelineRow"));
    auto* box = new QVBoxLayout(tile);
    box->setContentsMargins(10, 6, 10, 6);
    tile_values_[i] = new QLabel(QStringLiteral("-"), tile);
    tile_values_[i]->setObjectName(QStringLiteral("statValue"));
    auto* caption = new QLabel(QString::fromLatin1(captions[i]), tile);
    caption->setObjectName(QStringLiteral("statCaption"));
    caption->setWordWrap(true);
    box->addWidget(tile_values_[i]);
    box->addWidget(caption);
    tiles->addWidget(tile, 1);
  }
  layout->addLayout(tiles);

  legend_ = new Legend(page);
  layout->addWidget(legend_);

  auto* top = new QHBoxLayout;
  top->setSpacing(18);
  QVBoxLayout* body = nullptr;
  auto* age_box = section(QStringLiteral("Age bands"), page, &body);
  ages_ = new BarChart(age_box);
  ages_->setAccessibleName(QStringLiteral("Characters per age band"));
  ages_note_ = muted_label(QString(), age_box);
  body->addWidget(ages_);
  body->addWidget(ages_note_);
  body->addStretch(1);
  top->addWidget(age_box, 1);

  auto* count_box = section(QStringLiteral("Counts"), page, &body);
  count_field_ = new QComboBox(count_box);
  count_field_->setAccessibleName(QStringLiteral("Field to count"));
  counts_ = new BarChart(count_box);
  counts_->setAccessibleName(QStringLiteral("Characters per value"));
  body->addWidget(count_field_);
  body->addWidget(counts_);
  body->addStretch(1);
  top->addWidget(count_box, 1);
  layout->addLayout(top);

  auto* gap_box = section(QStringLiteral("Gaps and crowding"), page, &body);
  gaps_ = make_table({"Field", "Crowded", "Nobody has"}, QStringLiteral("Gaps and crowding"),
                     gap_box);
  body->addWidget(gaps_);
  layout->addWidget(gap_box);

  auto* bottom = new QHBoxLayout;
  bottom->setSpacing(18);
  auto* diversity_box =
      section(QStringLiteral("Diversity (0 = everyone alike, 1 = evenly spread)"), page, &body);
  diversity_ = new BarChart(diversity_box);
  diversity_->setAccessibleName(QStringLiteral("Diversity per field"));
  body->addWidget(diversity_);
  body->addStretch(1);
  bottom->addWidget(diversity_box, 1);

  auto* next_box = section(QStringLiteral("What to design next"), page, &body);
  body->addWidget(muted_label(QStringLiteral("Take these (Enter sends one to the Designer)"),
                              next_box));
  take_ = make_table({"Field", "Gain", "Try"}, QStringLiteral("Values to take"), next_box);
  body->addWidget(take_);
  body->addWidget(muted_label(QStringLiteral("Avoid these, they are crowded"), next_box));
  avoid_ = make_table({"Field", "Value", "Held by"}, QStringLiteral("Values to avoid"), next_box);
  body->addWidget(avoid_);
  next_note_ = muted_label(QString(), next_box);
  body->addWidget(next_note_);
  body->addStretch(1);
  bottom->addWidget(next_box, 1);
  layout->addLayout(bottom);
  layout->addStretch(1);

  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  outer->addWidget(scroll_page(page, this));

  connect(count_field_, &QComboBox::currentIndexChanged, this, [this]() { fill_counts(); });
  for (BarChart* chart : {ages_, counts_}) {
    connect(chart, &Chart::character_picked, this, &ViewBase::character_picked);
    connect(chart, &Chart::character_opened, this, &ViewBase::character_opened);
  }
  connect(take_, &QTableWidget::itemActivated, this, [this](QTableWidgetItem* item) {
    const int row = item ? item->row() : -1;
    if (row < 0 || row >= static_cast<int>(view_.take.size())) return;
    const Take& take = view_.take[static_cast<size_t>(row)];
    if (!take.values.isEmpty()) emit sketch_requested(take.path, take.values.first());
  });
}

void OverviewView::set_data(const Meta& meta, const View& view) {
  const QString keep = count_field();
  meta_ = meta;
  view_ = view;
  const QStringList order = meta.category_order();
  legend_->set_categories(order, view.by_category.keys());

  int gaps = 0;
  int crowded = 0;
  for (const Coverage& c : view.coverage) {
    gaps += static_cast<int>(c.gaps.size());
    crowded += static_cast<int>(c.crowded.size());
  }
  const int values[5] = {view.n, gaps, crowded, static_cast<int>(view.flagged.size()),
                         view.tbd_total};
  for (int i = 0; i < 5; ++i) tile_values_[i]->setText(QString::number(values[i]));

  std::vector<Bar> bars;
  int estimated = 0;
  for (const AgeBand& band : view.ages) {
    Bar bar;
    bar.label = band.label;
    bar.segments = segments(order, band.by_category);
    bar.value_text = QString::number(band.count);
    bar.ids = band.ids;
    bar.tip = QStringLiteral("%1: %2 character(s)\n%3")
                  .arg(band.label)
                  .arg(band.count)
                  .arg(names(view, band.ids));
    estimated += band.estimated;
    bars.push_back(std::move(bar));
  }
  ages_->set_names(labels_of(view));
  ages_->set_bars(std::move(bars), BarChart::Mode::Stacked);
  ages_note_->setText(estimated ? QStringLiteral("%1 age(s) estimated from apparent age.")
                                      .arg(estimated)
                                : QString());

  {
    const QSignalBlocker block(count_field_);
    count_field_->clear();
    for (const Field& f : meta.fields) {
      if (f.path != QStringLiteral("category")) {
        count_field_->addItem(field_label(f.path), f.path);
      }
    }
  }
  set_count_field(keep.isEmpty() ? QStringLiteral("stats.hair_colour") : keep);
  fill_counts();
  fill_gaps();
  fill_diversity();
  fill_next();
}

QString OverviewView::count_field() const { return count_field_->currentData().toString(); }

void OverviewView::set_count_field(const QString& path) {
  const int index = count_field_->findData(path);
  if (index >= 0) count_field_->setCurrentIndex(index);
}

void OverviewView::fill_counts() {
  const QString path = count_field();
  const QStringList order = meta_.category_order();
  std::vector<Bar> bars;
  for (const FieldCounts& counts : view_.counts) {
    if (counts.path != path) continue;
    auto add = [&](const ValueCount& v, const QString& label) {
      Bar bar;
      bar.label = label;
      bar.segments = segments(order, v.by_category);
      bar.value_text = QString::number(v.count);
      bar.ids = v.ids;
      bar.tip = QStringLiteral("%1 %2: %3 of %4\n%5")
                    .arg(field_label(path), label)
                    .arg(v.count)
                    .arg(counts.n)
                    .arg(names(view_, v.ids));
      const QString swatch = swatch_for(label, meta_.swatches);
      if (is_colour_field(path) && !swatch.isEmpty()) bar.swatch = QColor(swatch);
      bars.push_back(std::move(bar));
    };
    for (const ValueCount& v : counts.values) {
      if (v.count > 0) add(v, v.value);
    }
    if (counts.tbd.count > 0) add(counts.tbd, QStringLiteral("TBD"));
    if (counts.unset.count > 0) add(counts.unset, QStringLiteral("not on card"));
  }
  counts_->set_names(labels_of(view_));
  counts_->set_bars(std::move(bars), BarChart::Mode::Stacked);
}

void OverviewView::fill_gaps() {
  gaps_->setRowCount(0);
  for (const Coverage& c : view_.coverage) {
    if (c.gaps.isEmpty() && c.crowded.empty()) continue;
    QStringList crowded;
    for (const Crowd& crowd : c.crowded) {
      crowded << QStringLiteral("%1 (%2)").arg(crowd.value).arg(crowd.count);
    }
    const int row = gaps_->rowCount();
    gaps_->insertRow(row);
    gaps_->setItem(row, 0, cell(field_label(c.path)));
    gaps_->setItem(row, 1, cell(crowded.join(QStringLiteral(", "))));
    gaps_->setItem(row, 2, cell(c.gaps.join(QStringLiteral(", "))));
  }
  fit_rows(gaps_, 8);
  note_empty(gaps_, QStringLiteral("No gaps or crowded values."));
}

void OverviewView::fill_diversity() {
  std::vector<Bar> bars;
  int unjudged = 0;
  for (const Diversity& d : view_.diversity) {
    if (!d.score) {
      ++unjudged;
      continue;
    }
    Bar bar;
    bar.label = field_label(d.path);
    bar.value = *d.score;
    bar.value_text = QString::number(*d.score, 'f', 2);
    bar.tip = QStringLiteral("%1: %2 of %3 values used, %4 character(s) decided")
                  .arg(bar.label)
                  .arg(d.used)
                  .arg(d.possible)
                  .arg(d.decided);
    bars.push_back(std::move(bar));
  }
  diversity_->set_bars(std::move(bars), BarChart::Mode::Share);
  diversity_->setToolTip(QString());
  diversity_->setAccessibleDescription(
      QStringLiteral("%1 field(s) have too few decided characters to score").arg(unjudged));
}

void OverviewView::fill_next() {
  take_->setRowCount(0);
  for (const Take& take : view_.take) {
    QStringList values;
    for (const auto& v : take.values) values << value_text(v);
    const int row = take_->rowCount();
    take_->insertRow(row);
    take_->setItem(row, 0, cell(field_label(take.path)));
    take_->setItem(row, 1, cell(QStringLiteral("+%1").arg(take.gain, 0, 'f', 2)));
    auto* item = cell(values.join(QStringLiteral(", ")), {},
                      (take.unused ? QStringLiteral("Unused: ") : QStringLiteral("Rare: ")) +
                          values.join(QStringLiteral(", ")));
    if (!values.isEmpty() && is_colour_field(take.path)) {
      set_swatch(item, values.first(), meta_.swatches);
    }
    take_->setItem(row, 2, item);
  }
  fit_rows(take_, 6);
  note_empty(take_, QStringLiteral("No value would raise diversity."));
  avoid_->setRowCount(0);
  for (const Avoid& avoid : view_.avoid) {
    const int row = avoid_->rowCount();
    avoid_->insertRow(row);
    avoid_->setItem(row, 0, cell(field_label(avoid.path)));
    auto* item = cell(avoid.value);
    if (is_colour_field(avoid.path)) {
      set_swatch(item, avoid.value, meta_.swatches);
    }
    avoid_->setItem(row, 1, item);
    avoid_->setItem(row, 2, cell(QStringLiteral("%1 (%2%)")
                                     .arg(avoid.count)
                                     .arg(qRound(avoid.share * 100))));
  }
  fit_rows(avoid_, 5);
  note_empty(avoid_, QStringLiteral("No value is crowded."));
  next_note_->setText(view_.empty_age_bands.isEmpty()
                          ? QString()
                          : QStringLiteral("Empty age bands: %1")
                                .arg(view_.empty_age_bands.join(QStringLiteral(", "))));
}

void OverviewView::set_selected(const QString& id) {
  ages_->set_selected(id);
  counts_->set_selected(id);
}

}  // namespace rp::dashboard::cast
