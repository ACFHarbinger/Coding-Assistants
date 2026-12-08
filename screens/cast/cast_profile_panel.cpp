#include "dashboard/screens/cast/cast_profile_panel.hpp"

#include <QDialog>
#include <QHBoxLayout>
#include <QLabel>
#include <QScrollBar>
#include <QStackedWidget>
#include <QStyle>
#include <QTableWidget>
#include <QToolButton>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"

namespace rp::dashboard::cast {
namespace {

constexpr int kThumbWidth = 130;
constexpr int kThumbHeight = 170;

void clear_layout(QLayout* layout) {
  while (QLayoutItem* item = layout->takeAt(0)) {
    if (QWidget* widget = item->widget()) {
      widget->hide();
      widget->deleteLater();
    }
    delete item;
  }
}

QString label_for(const Meta& meta, const QString& id) {
  for (const CharacterRef& c : meta.characters) {
    if (c.id == id) return c.label;
  }
  return id;
}

}  // namespace

ProfilePanel::ProfilePanel(QWidget* parent) : ViewBase(parent) {
  stack_ = new QStackedWidget(this);

  auto* message = new QWidget(stack_);
  auto* message_layout = new QVBoxLayout(message);
  message_title_ = heading(QString(), message);
  message_title_->setAlignment(Qt::AlignCenter);
  message_title_->setWordWrap(true);
  message_detail_ = muted_label(QString(), message);
  message_detail_->setAlignment(Qt::AlignCenter);
  message_layout->addStretch(1);
  message_layout->addWidget(message_title_);
  message_layout->addWidget(message_detail_);
  message_layout->addStretch(2);
  stack_->addWidget(message);

  auto* page = new QWidget;
  auto* layout = new QVBoxLayout(page);
  title_ = heading(QString(), page);
  QFont big = title_->font();
  big.setPointSizeF(big.pointSizeF() * 1.35);
  title_->setFont(big);
  title_->setTextFormat(Qt::PlainText);
  subtitle_ = muted_label(QString(), page);
  layout->addWidget(title_);
  layout->addWidget(subtitle_);
  forms_ = new QHBoxLayout;
  layout->addLayout(forms_);

  layout->addWidget(heading(QStringLiteral("Locked art"), page));
  art_note_ = muted_label(QString(), page);
  layout->addWidget(art_note_);
  auto* strip = new QWidget(page);
  art_row_ = new QHBoxLayout(strip);
  art_row_->setContentsMargins(0, 0, 0, 0);
  art_row_->setAlignment(Qt::AlignLeft);
  art_scroll_ = scroll_page(strip, page);
  art_scroll_->setFixedHeight(kThumbHeight + 62);
  layout->addWidget(art_scroll_);

  layout->addWidget(heading(QStringLiteral("Nearest look-alikes"), page));
  neighbours_ = make_table({"Character", "Score", "Connection", "Both have"},
                           QStringLiteral("Nearest look-alikes"), page);
  wrap_last_column(neighbours_, 160, true);
  layout->addWidget(neighbours_);
  layout->addWidget(heading(QStringLiteral("Pairs"), page));
  pairs_ = make_table({"With", "Gate", "Status"}, QStringLiteral("Pairs"), page);
  layout->addWidget(pairs_);
  layout->addWidget(heading(QStringLiteral("Health issues"), page));
  issues_ = make_table({"Severity", "Problem"}, QStringLiteral("Issues on this card"), page);
  layout->addWidget(issues_);
  layout->addWidget(heading(QStringLiteral("Undecided"), page));
  undecided_ = muted_label(QString(), page);
  layout->addWidget(undecided_);
  layout->addWidget(heading(QStringLiteral("Traits"), page));
  traits_ = make_table({"Field", "Value"}, QStringLiteral("Traits"), page);
  layout->addWidget(traits_);
  layout->addStretch(1);
  scroll_ = scroll_page(page, stack_);
  stack_->addWidget(scroll_);

  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  outer->addWidget(stack_);

  // Only a deliberate activation moves away from the profile being read.
  for (QTableWidget* table : {neighbours_, pairs_}) {
    connect(table, &QTableWidget::itemActivated, this, [this](QTableWidgetItem* item) {
      const QString id = item ? item->data(kIdRole).toString() : QString();
      if (!id.isEmpty()) emit character_opened(id);
    });
  }
  show_message(QStringLiteral("No character selected"),
               QStringLiteral("Pick one in the list, or select a mark in any view."));
}

QString ProfilePanel::message() const { return message_title_->text(); }

QString ProfilePanel::undecided_text() const { return undecided_->text(); }

void ProfilePanel::show_message(const QString& title, const QString& detail) {
  profile_id_.clear();
  message_title_->setText(title);
  message_detail_->setText(detail);
  stack_->setCurrentIndex(0);
}

void ProfilePanel::show_profile(const Profile& profile, const Meta& meta) {
  profile_id_ = profile.id;
  title_->setText(profile.label);
  QStringList parts{profile.category, profile.file};
  const QString role = profile.card.value(QStringLiteral("role")).toString();
  if (!role.isEmpty()) parts.insert(1, role);
  if (profile.rarity_bits) {
    parts << QStringLiteral("rarity %1 bits (rarest: %2)")
                 .arg(*profile.rarity_bits, 0, 'f', 2)
                 .arg(profile.rarest);
  }
  subtitle_->setText(parts.join(QStringLiteral("  |  ")));
  fill_forms(profile);
  fill_traits(profile, meta);
  fill_tables(profile, meta);
  stack_->setCurrentIndex(1);
  fill_art(profile);
  // Another character starts at the top; a reload of the same one keeps the place.
  if (scrolled_id_ != profile.id) {
    scroll_->verticalScrollBar()->setValue(0);
    scroll_->horizontalScrollBar()->setValue(0);
    art_scroll_->horizontalScrollBar()->setValue(0);
    scrolled_id_ = profile.id;
  }
}

void ProfilePanel::fill_forms(const Profile& profile) {
  clear_layout(forms_);
  if (profile.forms.empty()) return;
  const QString base = base_id_of(profile.id);
  auto add = [this, &profile](const QString& text, const QString& id) {
    auto* button = new QToolButton;
    button->setText(text);
    button->setCheckable(true);
    button->setChecked(id == profile.id);
    connect(button, &QToolButton::clicked, this, [this, id]() { emit character_opened(id); });
    forms_->addWidget(button);
  };
  add(QStringLiteral("Base card"), base);
  for (const FormRef& form : profile.forms) {
    add(QStringLiteral("%1 (%2)").arg(form.label, form.kind), form.id);
  }
  forms_->addStretch(1);
}

void ProfilePanel::fill_art(const Profile& profile) {
  clear_layout(art_row_);
  art_.clear();
  pixmaps_.clear();
  if (!profile.art || profile.art->locks.empty()) {
    art_note_->setText(QStringLiteral("No art is locked for this character yet."));
    return;
  }
  const ArtRow art = *profile.art;
  art_note_->setText(art.status.isEmpty() ? QString()
                                          : QStringLiteral("Art status: %1").arg(art.status));
  for (size_t i = 0; i < art.locks.size(); ++i) {
    const ArtLock& lock = art.locks[i];
    auto* button = new QToolButton;
    button->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
    button->setIconSize({kThumbWidth, kThumbHeight});
    button->setIcon(style()->standardIcon(QStyle::SP_FileIcon));
    QStringList caption{lock.state};
    if (!lock.form.isEmpty()) caption << lock.form;
    if (!lock.expression.isEmpty()) caption << lock.expression;
    button->setText(caption.join(QStringLiteral(", ")));
    button->setToolTip(lock.path);
    button->setAccessibleName(lock.path);
    const int index = static_cast<int>(i);
    connect(button, &QToolButton::clicked, this, [this, index]() { enlarge(index); });
    art_row_->addWidget(button);
    art_.push_back(button);
    pixmaps_.emplace_back();
  }
  // Ask only once every button exists: an answer may arrive immediately.
  for (size_t i = 0; i < art.locks.size(); ++i) {
    const QString& state = art.locks[i].state;
    if (state != QStringLiteral("missing") && state != QStringLiteral("outside")) {
      emit art_needed(art.id, static_cast<int>(i));
    }
  }
}

void ProfilePanel::set_art(int index, const QByteArray& bytes) {
  if (index < 0 || index >= art_count()) return;
  QPixmap pixmap;
  if (!pixmap.loadFromData(bytes)) {
    art_[static_cast<size_t>(index)]->setText(art_[static_cast<size_t>(index)]->text() +
                                              QStringLiteral(" (no preview)"));
    return;
  }
  pixmaps_[static_cast<size_t>(index)] = pixmap;
  art_[static_cast<size_t>(index)]->setIcon(QIcon(pixmap.scaled(
      kThumbWidth, kThumbHeight, Qt::KeepAspectRatio, Qt::SmoothTransformation)));
}

bool ProfilePanel::art_loaded(int index) const {
  return index >= 0 && index < art_count() && !pixmaps_[static_cast<size_t>(index)].isNull();
}

void ProfilePanel::enlarge(int index) {
  if (!art_loaded(index)) return;
  auto* dialog = new QDialog(this);
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->setWindowTitle(art_[static_cast<size_t>(index)]->toolTip());
  auto* layout = new QVBoxLayout(dialog);
  auto* image = new QLabel(dialog);
  image->setPixmap(pixmaps_[static_cast<size_t>(index)].scaled(
      900, 640, Qt::KeepAspectRatio, Qt::SmoothTransformation));
  layout->addWidget(image);
  dialog->show();
}

void ProfilePanel::fill_traits(const Profile& profile, const Meta& meta) {
  traits_->setRowCount(0);
  for (const auto& [path, value] : card_traits(profile.card)) {
    const int row = traits_->rowCount();
    traits_->insertRow(row);
    traits_->setItem(row, 0, cell(field_label(path), {}, path));
    const QString text = value_text(value);
    auto* item = cell(text);
    if (path.contains(QStringLiteral("colour")) || path.contains(QStringLiteral("palette"))) {
      set_swatch(item, value.isArray() ? value.toArray().first().toString() : text, meta.swatches);
    }
    traits_->setItem(row, 1, item);
  }
  fit_rows(traits_, traits_->rowCount());
}

void ProfilePanel::fill_tables(const Profile& profile, const Meta& meta) {
  neighbours_->setRowCount(0);
  for (const Neighbour& n : profile.neighbours) {
    const int row = neighbours_->rowCount();
    neighbours_->insertRow(row);
    neighbours_->setItem(row, 0, cell(n.label, n.id));
    neighbours_->setItem(row, 1, cell(QString::number(n.score, 'f', 2), n.id));
    neighbours_->setItem(row, 2, cell(n.contexts.join(QStringLiteral("\n")), n.id));
    neighbours_->setItem(row, 3, cell(n.shared.join(QStringLiteral("; ")), n.id,
                                      n.shared.join(QStringLiteral("\n"))));
  }
  note_empty(neighbours_, QStringLiteral("Nobody to compare looks with."));
  refit_wrapped(neighbours_);

  pairs_->setRowCount(0);
  for (const Pairing& p : profile.pairs) {
    const int row = pairs_->rowCount();
    pairs_->insertRow(row);
    pairs_->setItem(row, 0, cell(label_for(meta, p.with), p.with));
    pairs_->setItem(row, 1, cell(p.gate.isEmpty() ? QStringLiteral("no gate") : p.gate, p.with));
    pairs_->setItem(row, 2, cell(p.status, p.with));
  }
  fit_rows(pairs_, 4);
  note_empty(pairs_, QStringLiteral("No pairs on this card."));

  issues_->setRowCount(0);
  for (const Issue& issue : profile.issues) {
    const int row = issues_->rowCount();
    issues_->insertRow(row);
    auto* severity = cell(issue.severity, {}, issue.code);
    severity->setIcon(style()->standardIcon(issue.severity == QStringLiteral("error")
                                                ? QStyle::SP_MessageBoxCritical
                                                : QStyle::SP_MessageBoxWarning));
    issues_->setItem(row, 0, severity);
    issues_->setItem(row, 1, cell(issue.message));
  }
  fit_rows(issues_, 4);
  note_empty(issues_, QStringLiteral("No health issues on this card."));

  if (!profile.undecided_known) {
    undecided_->setText(profile.id == base_id_of(profile.id)
                            ? QStringLiteral("The service sends no list for this card.")
                            : QStringLiteral("Not worked out for forms. The base card lists "
                                             "what is open."));
    return;
  }
  QStringList lines;
  if (!profile.undecided.isEmpty()) lines << profile.undecided.join(QStringLiteral(", "));
  if (!profile.open_with_value.isEmpty()) {
    lines << QStringLiteral("Has a value but listed as open: %1")
                 .arg(profile.open_with_value.join(QStringLiteral(", ")));
  }
  undecided_->setText(lines.isEmpty() ? QStringLiteral("Nothing is undecided.")
                                      : lines.join(QStringLiteral("\n")));
}

void ProfilePanel::set_selected(const QString& id) {
  highlight_rows(neighbours_, id);
  highlight_rows(pairs_, id);
}

}  // namespace rp::dashboard::cast
