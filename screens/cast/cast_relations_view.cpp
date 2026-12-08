#include "dashboard/screens/cast/cast_relations_view.hpp"

#include <QLabel>
#include <QSplitter>
#include <QTableWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::cast {

RelationsView::RelationsView(QWidget* parent) : ViewBase(parent) {
  splitter_ = new QSplitter(Qt::Horizontal, this);

  QVBoxLayout* body = nullptr;
  auto* graph_box = section(QStringLiteral("Pairing graph"), splitter_, &body);
  legend_ = new Legend(graph_box);
  graph_ = new GraphChart(graph_box);
  graph_->setAccessibleName(QStringLiteral("Pairing graph"));
  graph_note_ = muted_label(QString(), graph_box);
  body->addWidget(legend_);
  body->addWidget(graph_, 1);
  body->addWidget(graph_note_);
  splitter_->addWidget(graph_box);

  auto* tables = section(QStringLiteral("Pairings"), splitter_, &body);
  pairings_ = make_table({"Character", "With", "Gate", "Note"}, QStringLiteral("Pairings"), tables);
  body->addWidget(pairings_, 1);
  body->addWidget(heading(QStringLiteral("Palette clashes"), tables));
  clashes_ = make_table({"Character", "Clashes with", "Shared colours", "Same main", "Where"},
                        QStringLiteral("Palette clashes"), tables);
  body->addWidget(clashes_, 1);
  splitter_->addWidget(tables);

  auto* layout = new QVBoxLayout(this);
  layout->addWidget(splitter_);
  common::LayoutStore::bind_splitter("cast", "relations", splitter_, {460, 540});

  connect(graph_, &Chart::character_picked, this, &ViewBase::character_picked);
  connect(graph_, &Chart::character_opened, this, &ViewBase::character_opened);
  wire_selection(pairings_, this);
  wire_selection(clashes_, this);
}

void RelationsView::reset_layout() { splitter_->setSizes({460, 540}); }

void RelationsView::set_data(const Meta& meta, const View& view) {
  const QStringList order = meta.category_order();
  QMap<QString, QString> labels;
  std::vector<GraphNode> nodes;
  QStringList present;
  for (const RomanceNode& node : view.nodes) {
    labels.insert(node.id, node.label);
    if (node.degree == 0) continue;
    nodes.push_back({node.id, node.label, static_cast<int>(order.indexOf(node.category))});
    if (!present.contains(node.category)) present << node.category;
  }
  legend_->set_categories(order, present);

  pairings_->setRowCount(0);
  std::vector<GraphEdge> edges;
  for (const RomanceEdge& e : view.edges) {
    QStringList notes;
    if (!e.status.isEmpty()) notes << e.status;
    if (!e.mirrored) notes << QStringLiteral("on one card only");
    if (!e.gate_match) notes << QStringLiteral("the cards name different gates");
    const QString gate = e.gate.isEmpty() ? QStringLiteral("no gate") : e.gate;
    edges.push_back({e.a, e.b,
                     QStringLiteral("%1 and %2\ngate: %3%4")
                         .arg(e.a_label, e.b_label, gate,
                              notes.isEmpty() ? QString()
                                              : QStringLiteral("\n") +
                                                    notes.join(QStringLiteral(", "))),
                     !e.mirrored});
    const int row = pairings_->rowCount();
    pairings_->insertRow(row);
    pairings_->setItem(row, 0, cell(e.a_label, e.a));
    pairings_->setItem(row, 1, cell(e.b_label, e.b));
    pairings_->setItem(row, 2, cell(gate, e.a));
    pairings_->setItem(row, 3, cell(notes.join(QStringLiteral(", ")), e.a));
  }
  for (const Listing& missing : view.missing_targets) {
    const int row = pairings_->rowCount();
    pairings_->insertRow(row);
    pairings_->setItem(row, 0, cell(labels.value(missing.from, missing.from), missing.from));
    pairings_->setItem(row, 1, cell(missing.to, missing.from));
    pairings_->setItem(row, 2, cell(missing.gate, missing.from));
    pairings_->setItem(row, 3, cell(QStringLiteral("no card with this id"), missing.from));
  }
  graph_->set_names(labels);
  graph_->set_graph(std::move(nodes), std::move(edges));

  QStringList unpaired;
  for (const QString& id : view.unpaired) unpaired << labels.value(id, id);
  graph_note_->setText(unpaired.isEmpty()
                           ? QStringLiteral("Everyone in view has a pairing.")
                           : QStringLiteral("No pairing: %1")
                                 .arg(unpaired.join(QStringLiteral(", "))));

  clashes_->setRowCount(0);
  for (const PaletteClash& clash : view.clashes) {
    const int row = clashes_->rowCount();
    clashes_->insertRow(row);
    clashes_->setItem(row, 0, cell(clash.a_label, clash.a));
    clashes_->setItem(row, 1, cell(clash.b_label, clash.b));
    auto* shared = cell(clash.shared_named.join(QStringLiteral(", ")), clash.a);
    if (!clash.shared_named.isEmpty()) {
      set_swatch(shared, clash.shared_named.first(), meta.swatches);
    }
    clashes_->setItem(row, 2, shared);
    auto* main = cell(clash.same_main, clash.a);
    set_swatch(main, clash.same_main, meta.swatches);
    clashes_->setItem(row, 3, main);
    clashes_->setItem(row, 4, cell(clash.where.join(QStringLiteral(", ")), clash.a));
  }
}

void RelationsView::set_selected(const QString& id) {
  graph_->set_selected(id);
  highlight_rows(pairings_, id);
  highlight_rows(clashes_, id);
}

}  // namespace rp::dashboard::cast
