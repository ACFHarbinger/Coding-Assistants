#include "dashboard/screens/atlas/shell/atlas_open_questions_panel.hpp"

#include <QDate>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QPushButton>
#include <QScrollArea>
#include <QScrollBar>
#include <QVBoxLayout>

#include <algorithm>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

class QuestionRowFrame : public QFrame {
  Q_OBJECT

 public:
  explicit QuestionRowFrame(QWidget* parent = nullptr) : QFrame(parent) {
    setCursor(Qt::PointingHandCursor);
  }

 signals:
  void clicked();

 protected:
  void mouseReleaseEvent(QMouseEvent* ev) override {
    if (ev && ev->button() == Qt::LeftButton && rect().contains(ev->position().toPoint())) {
      emit clicked();
      ev->accept();
      return;
    }
    QFrame::mouseReleaseEvent(ev);
  }
};

QString marker_badge_style(const std::string& marker) {
  if (marker == "todo-overseer") {
    return QStringLiteral(
        "QLabel { background: #3c2312; color: #f7ba74; border: 1px solid #d98236; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  if (marker == "hypothesis") {
    return QStringLiteral(
        "QLabel { background: #152d36; color: #8ee2f7; border: 1px solid #48b6d4; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  if (marker == "open") {
    return QStringLiteral(
        "QLabel { background: #332712; color: #f6d37b; border: 1px solid #b58d3c; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  if (marker == "lint-gap") {
    return QStringLiteral(
        "QLabel { background: #361d24; color: #f2a7b8; border: 1px solid #a64b63; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  return QStringLiteral(
      "QLabel { background: #262038; color: #d2c4ff; border: 1px solid #6e5aa8; "
      "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
}

bool question_matches_query(const OpenQuestionGroup& g, const OpenQuestionEntry& q,
                            const QString& needle) {
  if (needle.isEmpty()) return true;
  if (QString::fromStdString(g.label).toLower().contains(needle) ||
      QString::fromStdString(g.id).toLower().contains(needle) ||
      QString::fromStdString(q.quote).toLower().contains(needle) ||
      QString::fromStdString(q.file).toLower().contains(needle) ||
      QString::fromStdString(q.anchor).toLower().contains(needle)) {
    return true;
  }
  for (const auto& m : q.markers) {
    if (QString::fromStdString(m).toLower().contains(needle) ||
        QString::fromStdString(format_marker_label(m)).toLower().contains(needle)) {
      return true;
    }
  }
  return false;
}

}  // namespace

AtlasOpenQuestionsPanel::AtlasOpenQuestionsPanel(QWidget* parent) : QWidget(parent) {
  build_ui();
}

void AtlasOpenQuestionsPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(5);

  auto* hdr_bar = new QFrame(this);
  hdr_bar->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 7px; }");
  auto* hlay = new QHBoxLayout(hdr_bar);
  hlay->setContentsMargins(8, 5, 8, 5);
  hlay->setSpacing(6);

  header_label_ = new QLabel(QStringLiteral("Open Questions (0)"), hdr_bar);
  header_label_->setWordWrap(true);
  header_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  header_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #f6d37b; font-weight: bold; "
      "font-size: 11px; }");
  hlay->addWidget(header_label_, 1);

  show_all_btn_ = new QPushButton(QStringLiteral("Show all"), hdr_bar);
  show_all_btn_->setCursor(Qt::PointingHandCursor);
  show_all_btn_->setStyleSheet(
      "QPushButton { background: #2d1f17; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 6px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; }");
  connect(show_all_btn_, &QPushButton::clicked, this, [this]() { clear_entity_focus(); });
  show_all_btn_->hide();
  hlay->addWidget(show_all_btn_);

  refresh_btn_ = new QPushButton(QStringLiteral("↻"), hdr_bar);
  refresh_btn_->setFixedWidth(26);
  refresh_btn_->setCursor(Qt::PointingHandCursor);
  refresh_btn_->setToolTip(QStringLiteral("Reload /lore/open-questions"));
  refresh_btn_->setStyleSheet(
      "QPushButton { background: #261a14; color: #d8c6b2; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px; font-weight: bold; }"
      "QPushButton:hover { color: #f6d37b; border-color: #e5b254; }");
  connect(refresh_btn_, &QPushButton::clicked, this, [this]() { emit retry_requested(); });
  hlay->addWidget(refresh_btn_);
  root->addWidget(hdr_bar);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { emit retry_requested(); });
  root->addWidget(status_strip_);

  scroll_area_ = new QScrollArea(this);
  scroll_area_->setWidgetResizable(true);
  scroll_area_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll_area_->setStyleSheet("QScrollArea { background: transparent; border: none; }");

  cards_host_ = new QWidget(scroll_area_);
  cards_host_->setMinimumWidth(0);
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(0, 0, 4, 8);
  cards_layout_->setSpacing(7);
  cards_layout_->addStretch(1);
  scroll_area_->setWidget(cards_host_);
  root->addWidget(scroll_area_, 1);
}

void AtlasOpenQuestionsPanel::set_reference_date_override(const QString& iso_yyyy_mm_dd) {
  ref_date_override_ = iso_yyyy_mm_dd.trimmed();
  if (has_report_) rebuild_cards();
}

QString AtlasOpenQuestionsPanel::effective_reference_date() const {
  if (!ref_date_override_.isEmpty()) return ref_date_override_;
  return QDate::currentDate().toString(Qt::ISODate);
}

void AtlasOpenQuestionsPanel::set_loading(const QString& message) {
  status_strip_->set_loading(
      message.isEmpty() ? QStringLiteral("Loading open questions from /lore/open-questions…")
                        : message);
}

void AtlasOpenQuestionsPanel::set_error(const QString& message) {
  clear_cards();
  visible_group_count_ = 0;
  visible_question_row_count_ = 0;
  status_strip_->set_error(message);
  header_label_->setText(QStringLiteral("Open Questions — unavailable"));
}

void AtlasOpenQuestionsPanel::clear_report() {
  report_ = {};
  has_report_ = false;
  focused_group_id_.clear();
  expanded_groups_.clear();
  show_all_groups_.clear();
  show_all_btn_->hide();
  clear_cards();
  visible_group_count_ = 0;
  visible_question_row_count_ = 0;
  header_label_->setText(QStringLiteral("Open Questions (0)"));
}

void AtlasOpenQuestionsPanel::set_report(const OpenQuestionsReport& report) {
  report_ = report;
  has_report_ = true;

  // Expand the 3 oldest groups on first load for immediate scannability without heavy widget cost.
  if (expanded_groups_.isEmpty()) {
    const size_t initial_expand = std::min<size_t>(3, report_.groups.size());
    for (size_t i = 0; i < initial_expand; ++i) {
      expanded_groups_.insert(QString::fromStdString(report_.groups[i].id));
    }
  }
  rebuild_cards();
}

void AtlasOpenQuestionsPanel::set_search_query(const QString& query) {
  const QString norm = query.trimmed().toLower();
  if (search_query_ == norm) return;
  search_query_ = norm;
  if (has_report_) rebuild_cards();
}

void AtlasOpenQuestionsPanel::focus_entity_group(const QString& group_id) {
  focused_group_id_ = group_id.trimmed();
  if (!focused_group_id_.isEmpty()) {
    expanded_groups_.insert(focused_group_id_);
    show_all_groups_.insert(focused_group_id_);
  }
  if (has_report_) rebuild_cards();
  if (scroll_area_ && scroll_area_->verticalScrollBar()) {
    scroll_area_->verticalScrollBar()->setValue(0);
  }
}

void AtlasOpenQuestionsPanel::clear_entity_focus() {
  if (focused_group_id_.isEmpty()) return;
  focused_group_id_.clear();
  if (has_report_) rebuild_cards();
}

QString AtlasOpenQuestionsPanel::summary_text() const {
  return header_label_ ? header_label_->text() : QString();
}

void AtlasOpenQuestionsPanel::clear_cards() {
  if (!cards_layout_) return;
  while (cards_layout_->count() > 0) {
    QLayoutItem* item = cards_layout_->takeAt(0);
    if (QWidget* w = item->widget()) {
      w->hide();
      w->setParent(nullptr);
      w->deleteLater();
    }
    delete item;
  }
}

void AtlasOpenQuestionsPanel::rebuild_cards() {
  clear_cards();
  visible_group_count_ = 0;
  visible_question_row_count_ = 0;
  if (!cards_layout_ || !has_report_) return;

  const std::string ref_iso = effective_reference_date().toStdString();
  const bool has_focus = !focused_group_id_.isEmpty();
  show_all_btn_->setVisible(has_focus);

  int matched_questions = 0;
  QString focused_label;

  for (const auto& group : report_.groups) {
    const QString gid = QString::fromStdString(group.id);
    if (has_focus && gid.compare(focused_group_id_, Qt::CaseInsensitive) != 0) {
      continue;
    }

    std::vector<const OpenQuestionEntry*> matched;
    for (const auto& q : group.questions) {
      if (question_matches_query(group, q, search_query_)) {
        matched.push_back(&q);
      }
    }
    if (matched.empty()) continue;

    ++visible_group_count_;
    matched_questions += static_cast<int>(matched.size());
    if (has_focus && focused_label.isEmpty()) {
      focused_label = QString::fromStdString(group.label);
    }

    auto* group_card = new QFrame(cards_host_);
    group_card->setStyleSheet(
        "QFrame { background: #221712; border: 1px solid #4d3627; border-radius: 8px; }");
    auto* glay = new QVBoxLayout(group_card);
    glay->setContentsMargins(8, 6, 8, 7);
    glay->setSpacing(5);

    const bool expanded = has_focus || !search_query_.isEmpty() || expanded_groups_.contains(gid);
    const QString oldest_age = QString::fromStdString(format_question_age(group.oldest, ref_iso));
    const QString caret = expanded ? QStringLiteral("▾") : QStringLiteral("▸");
    const QString gtitle =
        QStringLiteral("%1 %2 — %3 open (oldest %4)")
            .arg(caret, QString::fromStdString(group.label), QString::number(matched.size()), oldest_age);

    auto* toggle_btn = new QPushButton(gtitle, group_card);
    toggle_btn->setCursor(Qt::PointingHandCursor);
    toggle_btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    toggle_btn->setStyleSheet(
        "QPushButton { text-align: left; background: transparent; color: #f6d37b; border: none; "
        "padding: 2px 2px; font-weight: bold; font-size: 12px; }"
        "QPushButton:hover { color: #ffe5a3; }");
    connect(toggle_btn, &QPushButton::clicked, this, [this, gid]() {
      if (expanded_groups_.contains(gid)) {
        expanded_groups_.remove(gid);
      } else {
        expanded_groups_.insert(gid);
      }
      rebuild_cards();
    });
    glay->addWidget(toggle_btn);

    if (expanded) {
      constexpr size_t kInitialPerGroup = 6;
      const bool show_all = show_all_groups_.contains(gid) || !search_query_.isEmpty();
      const size_t limit = show_all ? matched.size() : std::min(matched.size(), kInitialPerGroup);

      for (size_t i = 0; i < limit; ++i) {
        const auto& q = *matched[i];
        ++visible_question_row_count_;

        auto* row = new QuestionRowFrame(group_card);
        row->setStyleSheet(
            "QuestionRowFrame { background: #1a110d; border: 1px solid #3c291e; border-radius: 6px; }"
            "QuestionRowFrame:hover { background: #281b14; border-color: #e5b254; }");
        auto* rlay = new QVBoxLayout(row);
        rlay->setContentsMargins(7, 5, 7, 5);
        rlay->setSpacing(4);

        // Top meta row: age pill + marker badges + Open Source button.
        auto* meta = new QHBoxLayout();
        meta->setSpacing(4);

        const QString age_str = QString::fromStdString(
            format_question_age(q.age.has_value() ? q.age->date : std::string(), ref_iso));
        auto* age_lbl = new QLabel(age_str, row);
        age_lbl->setStyleSheet(
            "QLabel { background: #120c09; color: #f0e2d0; border: 1px solid #593e2e; "
            "border-radius: 7px; padding: 1px 6px; font-family: monospace; font-size: 10px; "
            "font-weight: bold; }");
        if (q.age.has_value() && !q.age->date.empty()) {
          age_lbl->setToolTip(
              QStringLiteral("Introduced %1 (%2) — %3")
                  .arg(QString::fromStdString(q.age->date.substr(0, std::min<size_t>(10, q.age->date.size()))),
                       QString::fromStdString(q.age->commit),
                       QString::fromStdString(q.age->subject)));
        }
        meta->addWidget(age_lbl);

        const size_t max_badges = std::min<size_t>(2, q.markers.size());
        for (size_t mi = 0; mi < max_badges; ++mi) {
          const auto& mk = q.markers[mi];
          auto* mlbl = new QLabel(QString::fromStdString(format_marker_label(mk)), row);
          mlbl->setStyleSheet(marker_badge_style(mk));
          meta->addWidget(mlbl);
        }
        meta->addStretch(1);

        if (!q.file.empty()) {
          auto* open_btn = new QPushButton(QStringLiteral("Open Source"), row);
          open_btn->setCursor(Qt::PointingHandCursor);
          open_btn->setToolTip(
              q.line > 0
                  ? QStringLiteral("Open %1:%2 (read-only)").arg(QString::fromStdString(q.file), QString::number(q.line))
                  : QStringLiteral("Open %1 (read-only)").arg(QString::fromStdString(q.file)));
          open_btn->setStyleSheet(
              "QPushButton { background: #2c2019; color: #8ee2f7; border: 1px solid #426673; "
              "border-radius: 5px; padding: 1px 6px; font-size: 10px; font-weight: bold; }"
              "QPushButton:hover { background: #1f333b; border-color: #5ac6e4; }");
          const QString f_q = QString::fromStdString(q.file);
          const QString a_q = QString::fromStdString(q.anchor);
          const QString qt_q = QString::fromStdString(q.quote);
          const int ln = q.line;
          connect(open_btn, &QPushButton::clicked, this, [this, f_q, a_q, qt_q, ln]() {
            emit open_source_requested(f_q, a_q, qt_q, ln);
          });
          meta->addWidget(open_btn);
        }
        rlay->addLayout(meta);

        // Quote text (cleaned of raw ** display markers, never mutating source).
        const QString clean_quote = QString::fromStdString(
            q.quote.empty() ? "?" : clean_lore_prose_for_display(q.quote));
        auto* q_lbl = new QLabel(clean_quote, row);
        q_lbl->setWordWrap(true);
        q_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        q_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #e8dac9; font-size: 11px; }");
        rlay->addWidget(q_lbl);

        // Compact muted file:line location line.
        if (!q.file.empty()) {
          const QString loc =
              q.line > 0
                  ? QStringLiteral("%1:%2%3")
                        .arg(QString::fromStdString(q.file), QString::number(q.line),
                             q.anchor.empty() ? QString()
                                              : QStringLiteral(" · ") + QString::fromStdString(q.anchor))
                  : QString::fromStdString(q.file);
          auto* loc_lbl = new QLabel(loc, row);
          loc_lbl->setWordWrap(true);
          loc_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
          loc_lbl->setStyleSheet(
              "QLabel { background: transparent; border: none; color: #8c7868; "
              "font-family: monospace; font-size: 10px; }");
          rlay->addWidget(loc_lbl);
        }

        const QString glabel_q = QString::fromStdString(group.label);
        const QString qanchor_q = QString::fromStdString(q.anchor);
        connect(row, &QuestionRowFrame::clicked, this, [this, gid, glabel_q, qanchor_q]() {
          emit question_row_clicked(gid, glabel_q, qanchor_q);
        });
        glay->addWidget(row);
      }

      if (matched.size() > limit) {
        const size_t remaining = matched.size() - limit;
        auto* more_btn = new QPushButton(
            QStringLiteral("Show %1 more in %2…")
                .arg(remaining)
                .arg(QString::fromStdString(group.label)),
            group_card);
        more_btn->setCursor(Qt::PointingHandCursor);
        more_btn->setStyleSheet(
            "QPushButton { text-align: left; background: #261a14; color: #b8a391; "
            "border: 1px solid #4e3729; border-radius: 5px; padding: 3px 8px; font-size: 11px; }"
            "QPushButton:hover { color: #f6d37b; border-color: #e5b254; }");
        connect(more_btn, &QPushButton::clicked, this, [this, gid]() {
          show_all_groups_.insert(gid);
          rebuild_cards();
        });
        glay->addWidget(more_btn);
      }
    }

    cards_layout_->addWidget(group_card);
  }

  cards_layout_->addStretch(1);

  if (visible_group_count_ == 0) {
    if (has_focus) {
      header_label_->setText(QStringLiteral("Open Questions — 0 for %1").arg(focused_group_id_));
      status_strip_->set_empty(
          QStringLiteral("No open questions for %1").arg(focused_group_id_),
          QStringLiteral("Click Show all to browse open questions across the rest of the lore."));
    } else if (!search_query_.isEmpty()) {
      header_label_->setText(QStringLiteral("Open Questions (0 matching)"));
      status_strip_->set_empty(
          QStringLiteral("No open questions match \"%1\"").arg(search_query_),
          QStringLiteral("Clear the search bar to see all open questions."));
    } else {
      header_label_->setText(QStringLiteral("Open Questions (0)"));
      status_strip_->set_empty(
          QStringLiteral("No open questions recorded"),
          QStringLiteral("All lore docs and world_map entries are free of open-question markers."));
    }
  } else {
    status_strip_->clear();
    if (has_focus) {
      header_label_->setText(
          QStringLiteral("Open Questions: %1 (%2)")
              .arg(focused_label.isEmpty() ? focused_group_id_ : focused_label,
                   QString::number(matched_questions)));
    } else {
      header_label_->setText(
          QStringLiteral("Open Questions (%1 · %2 group%3)")
              .arg(matched_questions)
              .arg(visible_group_count_)
              .arg(visible_group_count_ == 1 ? QString() : QStringLiteral("s")));
    }
  }
}

}  // namespace rp::dashboard::atlas_shell

#include "atlas_open_questions_panel.moc"
