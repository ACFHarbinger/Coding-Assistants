#include "dashboard/screens/cast/cast_lookalikes_view.hpp"

#include <QLabel>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::cast {
namespace {

QString shared_text(const LookPair& pair) {
  QStringList out;
  for (const SharedFeature& f : pair.features) {
    if (!f.shared.isEmpty()) {
      out << f.name + QStringLiteral(": ") + f.shared.join(QStringLiteral(", "));
    }
  }
  return out.join(QStringLiteral("; "));
}

}  // namespace

LookalikesView::LookalikesView(QWidget* parent) : ViewBase(parent) {
  splitter_ = new QSplitter(Qt::Horizontal, this);

  tabs_ = new QTabWidget(splitter_);
  auto* map_page = new QWidget(tabs_);
  auto* map_layout = new QVBoxLayout(map_page);
  legend_ = new Legend(map_page);
  map_ = new ScatterChart(map_page);
  map_->setAccessibleName(QStringLiteral("Cast map"));
  map_note_ = muted_label(QString(), map_page);
  map_layout->addWidget(legend_);
  map_layout->addWidget(map_, 1);
  map_layout->addWidget(map_note_);
  tabs_->addTab(map_page, QStringLiteral("Cast map"));
  auto* matrix_page = new QWidget(tabs_);
  auto* matrix_layout = new QVBoxLayout(matrix_page);
  matrix_ = new MatrixChart;
  matrix_->setAccessibleName(QStringLiteral("Similarity matrix"));
  key_ = new MatrixKey(matrix_page);
  matrix_layout->addWidget(key_);  // outside the scroll area, so it is always on screen
  matrix_layout->addWidget(scroll_page(matrix_, matrix_page), 1);
  tabs_->addTab(matrix_page, QStringLiteral("Similarity matrix"));
  splitter_->addWidget(tabs_);

  QVBoxLayout* body = nullptr;
  auto* box = section(QStringLiteral("Closest pairs"), splitter_, &body);
  pairs_ = make_table({"Character", "Looks like", "Score", "Connection", "Both have"},
                      QStringLiteral("Closest pairs"), box);
  wrap_last_column(pairs_, 150);
  body->addWidget(pairs_, 1);
  pairs_note_ = muted_label(QString(), box);
  body->addWidget(pairs_note_);
  splitter_->addWidget(box);

  auto* layout = new QVBoxLayout(this);
  layout->addWidget(splitter_);
  common::LayoutStore::bind_splitter("cast", "lookalikes", splitter_, {460, 540});

  for (Chart* chart : {static_cast<Chart*>(map_), static_cast<Chart*>(matrix_)}) {
    connect(chart, &Chart::character_picked, this, &ViewBase::character_picked);
    connect(chart, &Chart::character_opened, this, &ViewBase::character_opened);
  }
  wire_selection(pairs_, this);
}

void LookalikesView::reset_layout() { splitter_->setSizes({460, 540}); }

void LookalikesView::set_data(const Meta& meta, const View& view) {
  const QStringList order = meta.category_order();
  legend_->set_categories(order, view.by_category.keys());

  std::vector<Dot> dots;
  QMap<QString, QString> labels;
  for (const MapPoint& point : view.map) {
    const Record* record = view.record(point.id);
    Dot dot;
    dot.id = point.id;
    dot.label = record ? record->label : point.id;
    dot.slot = record ? static_cast<int>(order.indexOf(record->category)) : -1;
    dot.x = point.x;
    dot.y = point.y;
    QStringList tip{dot.label};
    if (record) tip << record->category;
    for (const LookPair& pair : view.closest) {
      if (pair.a != point.id && pair.b != point.id) continue;
      tip << QStringLiteral("like %1 (%2)")
                 .arg(pair.a == point.id ? pair.b_label : pair.a_label)
                 .arg(pair.score, 0, 'f', 2);
      if (tip.size() >= 5) break;
    }
    dot.tip = tip.join(QLatin1Char('\n'));
    labels.insert(dot.id, dot.label);
    dots.push_back(std::move(dot));
  }
  std::vector<Link> links;
  for (const LookPair& pair : view.flagged) links.push_back({pair.a, pair.b});
  map_->set_names(labels);
  map_->set_dots(std::move(dots), std::move(links));
  map_note_->setText(
      QStringLiteral("Closer means more alike; lines join flagged pairs.%1")
          .arg(view.explained ? QStringLiteral(" The map shows %1% of the differences.")
                                    .arg(qRound(*view.explained * 100))
                              : QString()));

  matrix_->set_names(labels);
  matrix_->set_matrix(view.matrix_ids, view.matrix_labels, view.matrix, view.cluster_order);
  key_->set_top(matrix_->top_score());

  pairs_->setRowCount(0);
  for (const LookPair& pair : view.closest) {
    const int row = pairs_->rowCount();
    pairs_->insertRow(row);
    const QString shared = shared_text(pair);
    pairs_->setItem(row, 0, cell(pair.a_label, pair.a));
    pairs_->setItem(row, 1, cell(pair.b_label, pair.b));
    pairs_->setItem(row, 2, cell(QStringLiteral("%1%2")
                                     .arg(pair.score, 0, 'f', 2)
                                     .arg(pair.flagged ? QStringLiteral("\nflagged")
                                                       : QString()),
                                 pair.a));
    pairs_->setItem(row, 3, cell(pair.contexts.join(QStringLiteral("\n")), pair.a));
    pairs_->setItem(row, 4, cell(shared, pair.a));
  }
  note_empty(pairs_, QStringLiteral("No pair in this view can be compared."));
  refit_wrapped(pairs_);
  pairs_note_->setText(
      QStringLiteral("%1 flagged: alike and sharing a place. %2 pair(s) not compared because too "
                     "much is undecided.")
          .arg(view.flagged.size())
          .arg(view.skipped_pairs));
}

void LookalikesView::set_selected(const QString& id) {
  map_->set_selected(id);
  matrix_->set_selected(id);
  highlight_rows(pairs_, id);
}

}  // namespace rp::dashboard::cast
