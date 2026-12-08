#include "dashboard/screens/cast/cast_health_view.hpp"

#include <QHeaderView>
#include <QLabel>
#include <QSet>
#include <QStyle>
#include <QTableWidget>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"

namespace rp::dashboard::cast {

HealthView::HealthView(QWidget* parent) : ViewBase(parent) {
  auto* page = new QWidget;
  auto* layout = new QVBoxLayout(page);
  summary_ = heading(QString(), page);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  issues_ = make_table({"Severity", "Character", "Problem"}, QStringLiteral("Health issues"), page);
  layout->addWidget(issues_);
  layout->addWidget(heading(QStringLiteral("Art locks"), page));
  locks_ = make_table({"Character", "State", "Form / expression", "File"},
                      QStringLiteral("Art locks"), page);
  layout->addWidget(locks_);
  layout->addWidget(heading(QStringLiteral("Expression coverage"), page));
  expressions_ = make_table({"Character"}, QStringLiteral("Expression coverage"), page);
  layout->addWidget(expressions_);
  layout->addStretch(1);

  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  outer->addWidget(scroll_page(page, this));
  wire_selection(issues_, this);
  wire_selection(locks_, this);
  wire_selection(expressions_, this);
}

QString HealthView::summary() const { return summary_->text(); }

void HealthView::show_message(const QString& text) {
  summary_->setText(text);
  for (QTableWidget* table : {issues_, locks_, expressions_}) {
    table->setRowCount(0);
    fit_rows(table, 1);
    note_empty(table, {});  // a failed load is not "no problems"
  }
}

void HealthView::set_data(const Health& health, const QString& category) {
  const bool everyone = category.isEmpty() || category == QStringLiteral("all");
  QSet<QString> wanted;
  for (const ArtRow& art : health.art) {
    if (everyone || art.category == category) wanted.insert(art.id);
  }

  int errors = 0;
  int warnings = 0;
  issues_->setRowCount(0);
  for (const Issue& issue : health.issues) {
    if (!everyone && !wanted.contains(issue.id)) continue;
    const bool is_error = issue.severity == QStringLiteral("error");
    (is_error ? errors : warnings) += 1;
    const int row = issues_->rowCount();
    issues_->insertRow(row);
    auto* severity = cell(issue.severity, issue.id, issue.code);
    severity->setIcon(style()->standardIcon(is_error ? QStyle::SP_MessageBoxCritical
                                                     : QStyle::SP_MessageBoxWarning));
    issues_->setItem(row, 0, severity);
    issues_->setItem(row, 1, cell(issue.label, issue.id));
    issues_->setItem(row, 2, cell(issue.message, issue.id));
  }
  fit_rows(issues_, 8);
  note_empty(issues_, QStringLiteral("No errors or warnings."));

  locks_->setRowCount(0);
  int locks_ok = 0;
  const Colors colors = theme_colors(this);
  for (const ArtRow& art : health.art) {
    if (!wanted.contains(art.id)) continue;
    for (const ArtLock& lock : art.locks) {
      const int row = locks_->rowCount();
      locks_->insertRow(row);
      const bool ok = lock.state == QStringLiteral("ok");
      locks_ok += ok ? 1 : 0;
      locks_->setItem(row, 0, cell(art.label, art.id));
      auto* state = cell(lock.state, art.id);
      state->setForeground(ok ? colors.ok
                              : lock.state == QStringLiteral("unhashed") ? colors.warn
                                                                          : colors.error);
      locks_->setItem(row, 1, state);
      QStringList which;
      if (!lock.form.isEmpty()) which << lock.form;
      if (!lock.expression.isEmpty()) which << lock.expression;
      locks_->setItem(row, 2, cell(which.join(QStringLiteral(" / ")), art.id));
      locks_->setItem(row, 3, cell(lock.path, art.id));
    }
  }
  fit_rows(locks_, 8);
  note_empty(locks_, QStringLiteral("No art is locked."));

  expressions_->setRowCount(0);
  expressions_->setColumnCount(static_cast<int>(health.expressions.size()) + 1);
  QStringList headers{QStringLiteral("Character")};
  for (const QString& name : health.expressions) headers << field_label(name);
  expressions_->setHorizontalHeaderLabels(headers);
  for (const ArtRow& art : health.art) {
    if (!wanted.contains(art.id)) continue;
    const int row = expressions_->rowCount();
    expressions_->insertRow(row);
    expressions_->setItem(row, 0, cell(art.label, art.id));
    for (int i = 0; i < health.expressions.size(); ++i) {
      const bool have = art.expressions.contains(health.expressions.at(i));
      auto* item = cell(have ? QStringLiteral("yes") : QStringLiteral("-"), art.id,
                        QStringLiteral("%1: %2 %3")
                            .arg(art.label, health.expressions.at(i),
                                 have ? QStringLiteral("listed") : QStringLiteral("missing")));
      item->setTextAlignment(Qt::AlignCenter);
      item->setForeground(have ? colors.ok : colors.muted);
      expressions_->setItem(row, i + 1, item);
    }
  }
  fit_rows(expressions_, 10);
  note_empty(expressions_, QStringLiteral("No cards to show."));

  summary_->setText(QStringLiteral("%1 error(s), %2 warning(s). Art locks intact: %3 of %4.%5")
                        .arg(errors)
                        .arg(warnings)
                        .arg(locks_ok)
                        .arg(locks_->rowCount())
                        .arg(everyone ? QString()
                                      : QStringLiteral(" Category: %1.").arg(category)));
  set_selected(selected_);
}

void HealthView::set_selected(const QString& id) {
  selected_ = id;
  highlight_rows(issues_, id);
  highlight_rows(locks_, id);
  highlight_rows(expressions_, id);
}

}  // namespace rp::dashboard::cast
