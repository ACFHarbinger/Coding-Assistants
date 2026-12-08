#include "dashboard/screens/atlas/shell/atlas_retired_names_panel.hpp"

#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QScrollArea>
#include <QVBoxLayout>

namespace rp::dashboard::atlas_shell {
namespace {

constexpr size_t kInitialOccurrencesPerGroup = 6;

QPushButton* make_open_source_btn(QWidget* parent) {
  auto* btn = new QPushButton(QStringLiteral("Open Source"), parent);
  btn->setCursor(Qt::PointingHandCursor);
  btn->setToolTip(
      QStringLiteral("Open this markdown file at the exact retired-name line (read-only)"));
  btn->setStyleSheet(
      "QPushButton { background: #32231b; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 5px; padding: 2px 8px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #463125; border-color: #e5b254; color: #f6d37b; }");
  return btn;
}

}  // namespace

AtlasRetiredNamesPanel::AtlasRetiredNamesPanel(QWidget* parent) : QWidget(parent) { build_ui(); }

void AtlasRetiredNamesPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(5);

  auto* hdr_bar = new QFrame(this);
  hdr_bar->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 7px; }");
  auto* hlay = new QHBoxLayout(hdr_bar);
  hlay->setContentsMargins(8, 5, 8, 5);
  hlay->setSpacing(5);

  header_label_ = new QLabel(QStringLiteral("Retired Names (0)"), hdr_bar);
  header_label_->setWordWrap(true);
  header_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  header_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #cbb6e8; font-weight: bold; "
      "font-size: 11px; }");
  hlay->addWidget(header_label_, 1);

  refresh_btn_ = new QPushButton(QStringLiteral("↻"), hdr_bar);
  refresh_btn_->setFixedWidth(26);
  refresh_btn_->setCursor(Qt::PointingHandCursor);
  refresh_btn_->setToolTip(QStringLiteral("Reload retired-name occurrences from /lore/concordance"));
  refresh_btn_->setStyleSheet(
      "QPushButton { background: #261a14; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px; font-weight: bold; font-size: 11px; }"
      "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }");
  connect(refresh_btn_, &QPushButton::clicked, this, &AtlasRetiredNamesPanel::retry_requested);
  hlay->addWidget(refresh_btn_);
  root->addWidget(hdr_bar);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          &AtlasRetiredNamesPanel::retry_requested);
  root->addWidget(status_strip_);

  scroll_area_ = new QScrollArea(this);
  scroll_area_->setWidgetResizable(true);
  scroll_area_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll_area_->setStyleSheet(
      "QScrollArea { background: #1c130f; border: 1px solid #463022; border-radius: 8px; }");
  cards_host_ = new QWidget(scroll_area_);
  cards_host_->setMinimumWidth(0);
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(6, 6, 6, 8);
  cards_layout_->setSpacing(6);
  cards_layout_->addStretch(1);
  scroll_area_->setWidget(cards_host_);
  root->addWidget(scroll_area_, 1);
}

void AtlasRetiredNamesPanel::set_loading(const QString& message) {
  loading_ = true;
  error_text_.clear();
  if (status_strip_) {
    status_strip_->set_loading(
        message.isEmpty() ? QStringLiteral("Loading retired-name occurrences…") : message);
  }
  if (header_label_) header_label_->setText(QStringLiteral("Retired Names (loading…)"));
  if (!has_summary_) {
    clear_cards();
    if (scroll_area_) scroll_area_->hide();
  }
}

void AtlasRetiredNamesPanel::set_error(const QString& message) {
  loading_ = false;
  error_text_ = message;
  if (status_strip_) {
    status_strip_->set_error(
        message.isEmpty() ? QStringLiteral("Could not load retired-name concordance rows.") : message);
  }
  if (!has_summary_) {
    if (header_label_) header_label_->setText(QStringLiteral("Retired Names (error)"));
    clear_cards();
    if (scroll_area_) scroll_area_->hide();
  }
}

void AtlasRetiredNamesPanel::set_summary(const RetiredNamesSummary& summary) {
  summary_ = summary;
  has_summary_ = true;
  loading_ = false;
  error_text_.clear();
  rebuild_cards();
}

void AtlasRetiredNamesPanel::clear_summary() {
  summary_ = RetiredNamesSummary{};
  has_summary_ = false;
  loading_ = false;
  error_text_.clear();
  visible_group_count_ = 0;
  visible_occurrence_count_ = 0;
  visible_group_titles_.clear();
  clear_cards();
  if (header_label_) header_label_->setText(QStringLiteral("Retired Names (0)"));
  if (status_strip_) status_strip_->clear();
  if (scroll_area_) scroll_area_->hide();
}

void AtlasRetiredNamesPanel::set_search_query(const QString& query) {
  if (search_query_ == query) return;
  search_query_ = query;
  if (has_summary_) rebuild_cards();
}

QString AtlasRetiredNamesPanel::header_text() const {
  return header_label_ ? header_label_->text() : QString();
}

void AtlasRetiredNamesPanel::clear_cards() {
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
  cards_layout_->addStretch(1);
}

void AtlasRetiredNamesPanel::rebuild_cards() {
  clear_cards();
  visible_group_count_ = 0;
  visible_occurrence_count_ = 0;
  visible_group_titles_.clear();

  if (!has_summary_) {
    if (scroll_area_) scroll_area_->hide();
    return;
  }

  const RetiredNamesSummary filtered =
      filter_retired_names_summary(summary_, search_query_.toStdString());
  visible_group_count_ = static_cast<int>(filtered.groups.size());
  visible_occurrence_count_ = static_cast<int>(filtered.total_occurrences);

  if (header_label_) {
    header_label_->setText(
        QStringLiteral("Retired Names (%1 row%2 · %3 name%4)")
            .arg(visible_occurrence_count_)
            .arg(QString(visible_occurrence_count_ == 1 ? "" : "s"), QString::number(visible_group_count_),
                 QString(visible_group_count_ == 1 ? "" : "s")));
  }

  if (filtered.groups.empty()) {
    if (scroll_area_) scroll_area_->hide();
    if (status_strip_) {
      if (!search_query_.trimmed().isEmpty()) {
        status_strip_->set_empty(
            QStringLiteral("No retired names match \"%1\".").arg(search_query_.trimmed()));
      } else {
        status_strip_->set_empty(QStringLiteral("No retired names reported in the lore index."));
      }
    }
    return;
  }

  if (status_strip_) status_strip_->clear();
  if (scroll_area_) scroll_area_->show();

  // Remove trailing stretch while inserting cards.
  if (cards_layout_->count() > 0) {
    delete cards_layout_->takeAt(cards_layout_->count() - 1);
  }

  for (const auto& g : filtered.groups) {
    const QString group_key = QString::fromStdString(fold_retired_search_text(g.retired_name));
    const QString title_q = QString::fromStdString(g.group_title);
    visible_group_titles_.push_back(title_q);
    const bool collapsed = collapsed_groups_.contains(group_key);

    auto* card = new QFrame(cards_host_);
    card->setStyleSheet(
        "QFrame { background: #231820; border: 1px solid #4c374f; border-radius: 7px; }");
    auto* clay = new QVBoxLayout(card);
    clay->setContentsMargins(7, 6, 7, 6);
    clay->setSpacing(5);

    // Card header: collapse chevron + "Lady Séraphine → now Aster Kensington" + count pill + jump.
    auto* hdr_row = new QHBoxLayout();
    hdr_row->setSpacing(5);

    auto* toggle_btn = new QPushButton(
        QStringLiteral("%1 %2").arg(collapsed ? QStringLiteral("▸") : QStringLiteral("▾"), title_q),
        card);
    toggle_btn->setCursor(Qt::PointingHandCursor);
    toggle_btn->setToolTip(QString::fromStdString(g.search_subtitle));
    toggle_btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    toggle_btn->setStyleSheet(
        "QPushButton { background: transparent; border: none; color: #d8c6f0; text-align: left; "
        "font-weight: bold; font-size: 11px; padding: 1px 2px; }"
        "QPushButton:hover { color: #f6d37b; }");
    connect(toggle_btn, &QPushButton::clicked, this, [this, group_key]() {
      if (collapsed_groups_.contains(group_key)) {
        collapsed_groups_.remove(group_key);
      } else {
        collapsed_groups_.insert(group_key);
      }
      rebuild_cards();
    });
    hdr_row->addWidget(toggle_btn, 1);

    auto* count_pill = new QLabel(QString::number(g.occurrences.size()), card);
    count_pill->setToolTip(QStringLiteral("%1 document occurrence(s)").arg(g.occurrences.size()));
    count_pill->setStyleSheet(
        "QLabel { background: #33243b; color: #cbb6e8; border: 1px solid #6b4e7d; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
    hdr_row->addWidget(count_pill);

    if (!g.former_of_id.empty() && !g.current_entity_kind.empty()) {
      const QString kind_q = QString::fromStdString(g.current_entity_kind);
      const QString id_q = QString::fromStdString(g.former_of_id);
      const QString cur_q = QString::fromStdString(g.current_entity_name);
      auto* jump_btn = new QPushButton(QStringLiteral("→ %1").arg(cur_q), card);
      jump_btn->setCursor(Qt::PointingHandCursor);
      jump_btn->setToolTip(
          QStringLiteral("Jump to current entity %1 (retired name never resolves as an alias)")
              .arg(cur_q));
      jump_btn->setStyleSheet(
          "QPushButton { background: #2d1f2a; color: #e8dccb; border: 1px solid #6b4e73; "
          "border-radius: 5px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
          "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }");
      connect(jump_btn, &QPushButton::clicked, this, [this, kind_q, id_q]() {
        emit entity_jump_requested(kind_q, id_q);
      });
      hdr_row->addWidget(jump_btn);
    }
    clay->addLayout(hdr_row);

    if (!collapsed) {
      if (g.occurrences.empty()) {
        auto* empty_row = new QHBoxLayout();
        empty_row->setSpacing(6);
        auto* note = new QLabel(
            QStringLiteral("0 doc occurrences (canon rule: %1)")
                .arg(QString::fromStdString(g.rule_source.file.empty()
                                                ? std::string("lore_bible.md #1-canon-rules")
                                                : concordance_file_basename(g.rule_source.file))),
            card);
        note->setWordWrap(true);
        note->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #9c8da8; font-size: 10px; "
            "font-style: italic; }");
        empty_row->addWidget(note, 1);
        if (!g.rule_source.file.empty()) {
          auto* open_btn = make_open_source_btn(card);
          const QString frel = QString::fromStdString(g.rule_source.file);
          const QString anch = QString::fromStdString(g.rule_source.anchor);
          const int ln = g.rule_source.line;
          connect(open_btn, &QPushButton::clicked, this, [this, frel, anch, ln]() {
            emit open_source_requested(frel, anch, ln);
          });
          empty_row->addWidget(open_btn);
        }
        clay->addLayout(empty_row);
      } else {
        const bool show_all = expanded_long_groups_.contains(group_key);
        const size_t limit = show_all ? g.occurrences.size()
                                      : std::min(g.occurrences.size(), kInitialOccurrencesPerGroup);
        for (size_t i = 0; i < limit; ++i) {
          const auto& occ = g.occurrences[i];
          auto* row_frame = new QFrame(card);
          row_frame->setStyleSheet(
              "QFrame { background: #1a1219; border: 1px solid #3c2a3f; border-radius: 5px; }");
          auto* rlay = new QVBoxLayout(row_frame);
          rlay->setContentsMargins(6, 5, 6, 5);
          rlay->setSpacing(3);

          auto* top_row = new QHBoxLayout();
          top_row->setSpacing(5);

          const QString base_q = QString::fromStdString(concordance_file_basename(occ.file));
          auto* file_lbl = new QLabel(base_q, row_frame);
          file_lbl->setToolTip(QString::fromStdString(occ.file));
          file_lbl->setStyleSheet(
              "QLabel { background: transparent; border: none; color: #f2e6d6; font-weight: bold; "
              "font-size: 10px; }");
          top_row->addWidget(file_lbl);

          if (occ.line > 0) {
            auto* line_lbl = new QLabel(QStringLiteral(":%1").arg(occ.line), row_frame);
            line_lbl->setStyleSheet(
                "QLabel { background: #2d1f33; color: #cbb6e8; border: 1px solid #594162; "
                "border-radius: 4px; padding: 0px 5px; font-size: 10px; font-family: monospace; }");
            top_row->addWidget(line_lbl);
          }

          if (!occ.anchor.empty()) {
            auto* anch_lbl = new QLabel(QString::fromStdString(occ.anchor), row_frame);
            anch_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
            anch_lbl->setStyleSheet(
                "QLabel { background: transparent; border: none; color: #9c8da8; "
                "font-size: 10px; }");
            top_row->addWidget(anch_lbl, 1);
          } else {
            top_row->addStretch(1);
          }

          auto* open_btn = make_open_source_btn(row_frame);
          const QString frel = QString::fromStdString(occ.file);
          const QString anch = QString::fromStdString(occ.anchor);
          const int ln = occ.line;
          connect(open_btn, &QPushButton::clicked, this, [this, frel, anch, ln]() {
            emit open_source_requested(frel, anch, ln);
          });
          top_row->addWidget(open_btn);
          rlay->addLayout(top_row);

          if (!occ.context.empty()) {
            const std::string snippet = format_mentions_context_snippet(occ.context, occ.text, 130);
            auto* ctx_lbl = new QLabel(QString::fromStdString(snippet), row_frame);
            ctx_lbl->setWordWrap(true);
            ctx_lbl->setStyleSheet(
                "QLabel { background: transparent; border: none; color: #c4b3cb; "
                "font-size: 10px; }");
            rlay->addWidget(ctx_lbl);
          }
          clay->addWidget(row_frame);
        }

        if (!show_all && g.occurrences.size() > limit) {
          const size_t rem = g.occurrences.size() - limit;
          auto* more_btn = new QPushButton(
              QStringLiteral("Show %1 more occurrence%2…").arg(rem).arg(rem == 1 ? "" : "s"), card);
          more_btn->setCursor(Qt::PointingHandCursor);
          more_btn->setStyleSheet(
              "QPushButton { background: #2b1e2e; color: #cbb6e8; border: 1px solid #594162; "
              "border-radius: 5px; padding: 3px 8px; font-size: 10px; font-weight: bold; }"
              "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }");
          connect(more_btn, &QPushButton::clicked, this, [this, group_key]() {
            expanded_long_groups_.insert(group_key);
            rebuild_cards();
          });
          clay->addWidget(more_btn);
        }
      }
    }

    cards_layout_->addWidget(card);
  }

  cards_layout_->addStretch(1);
}

}  // namespace rp::dashboard::atlas_shell
