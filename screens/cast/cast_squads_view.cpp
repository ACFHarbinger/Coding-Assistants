#include "dashboard/screens/cast/cast_squads_view.hpp"

#include <QHeaderView>
#include <QLabel>
#include <QMap>
#include <QSplitter>
#include <QTreeWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::cast {
namespace {

const char* const kScope = "All base characters; the category and forms filters do not apply here.";

QTreeWidgetItem* node(QTreeWidgetItem* parent, const QString& text, const QString& id = {}) {
  auto* item = new QTreeWidgetItem(parent, {text});
  item->setData(0, kIdRole, id);
  item->setToolTip(0, text);
  return item;
}

QTreeWidget* tree(const QString& name, QWidget* parent) {
  auto* out = new QTreeWidget(parent);
  out->setObjectName(name);
  out->setAccessibleName(name);
  out->setHeaderHidden(true);
  out->header()->setSectionResizeMode(QHeaderView::ResizeToContents);
  out->header()->setStretchLastSection(false);
  return out;
}

}  // namespace

SquadsView::SquadsView(QWidget* parent) : ViewBase(parent) {
  auto* layout = new QVBoxLayout(this);
  note_ = muted_label(QString::fromLatin1(kScope), this);
  layout->addWidget(note_);
  splitter_ = new QSplitter(Qt::Horizontal, this);
  QVBoxLayout* body = nullptr;
  auto* squad_box = section(QStringLiteral("Squads"), splitter_, &body);
  squads_ = tree(QStringLiteral("Squads"), squad_box);
  body->addWidget(squads_);
  splitter_->addWidget(squad_box);
  auto* wing_box = section(QStringLiteral("Wings"), splitter_, &body);
  wings_ = tree(QStringLiteral("Wings"), wing_box);
  body->addWidget(wings_);
  splitter_->addWidget(wing_box);
  layout->addWidget(splitter_, 1);
  common::LayoutStore::bind_splitter("cast", "squads", splitter_, {560, 440});
  wire_selection(squads_, this);
  wire_selection(wings_, this);
}

void SquadsView::reset_layout() { splitter_->setSizes({560, 440}); }

void SquadsView::show_message(const QString& text) {
  squads_->clear();
  wings_->clear();
  note_->setText(text);
}

void SquadsView::set_data(const Composition& composition) {
  note_->setText(QString::fromLatin1(kScope));
  squads_->clear();
  for (const Squad& squad : composition.squads) {
    QMap<QString, QString> labels;
    auto* top = new QTreeWidgetItem(squads_, {QStringLiteral("Squad %1").arg(squad.squad)});
    auto* members = node(top, QStringLiteral("Members (%1)").arg(squad.members.size()));
    for (const CharacterRef& member : squad.members) {
      labels.insert(member.id, member.label);
      node(members, member.label, member.id);
    }
    members->setExpanded(true);
    for (const KitField& kit : squad.fields) {
      auto* field = node(top, field_label(kit.path));
      for (const Held& held : kit.held) {
        auto* value = node(field, QStringLiteral("%1 (%2)").arg(held.value).arg(held.ids.size()));
        for (const QString& id : held.ids) node(value, labels.value(id, id), id);
        value->setExpanded(true);
      }
      if (!kit.undecided.isEmpty()) {
        auto* undecided = node(field, QStringLiteral("undecided"));
        for (const QString& id : kit.undecided) node(undecided, labels.value(id, id), id);
        undecided->setExpanded(true);
      }
      if (!kit.missing.isEmpty()) {
        node(field, QStringLiteral("nobody has: %1")
                        .arg(kit.missing.join(QStringLiteral(", "))));
      }
      field->setExpanded(true);
    }
    top->setExpanded(true);
  }
  if (composition.squads.empty()) {
    new QTreeWidgetItem(squads_, {QStringLiteral("No card names a squad")});
  }

  wings_->clear();
  for (const Wing& wing : composition.wings) {
    auto* top = new QTreeWidgetItem(
        wings_, {QStringLiteral("%1 (%2 card(s))").arg(wing.name).arg(wing.cards.size())});
    for (const CharacterRef& card : wing.cards) node(top, card.label, card.id);
    if (!wing.residents_without_card.isEmpty()) {
      node(top, QStringLiteral("residents without a card: %1")
                    .arg(wing.residents_without_card.join(QStringLiteral(", "))));
    }
    top->setExpanded(true);
  }
  if (composition.wings.empty()) {
    new QTreeWidgetItem(wings_, {QStringLiteral("The game's hub data lists no wings")});
  }
  set_selected(selected_);
}

void SquadsView::set_selected(const QString& id) {
  selected_ = id;
  highlight_items(squads_, id);
  highlight_items(wings_, id);
}

}  // namespace rp::dashboard::cast
