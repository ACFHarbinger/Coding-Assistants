#include "dashboard/screens/atlas/shell/atlas_docs_health_panel.hpp"

#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QVBoxLayout>

namespace rp::dashboard::atlas_shell {
namespace {

constexpr size_t kInitialFindingsPerFile = 6;
constexpr size_t kInitialArchiveFileCards = 12;

QString kind_badge_style(const std::string& kind) {
  if (kind == "missing-file") {
    return QStringLiteral(
        "QLabel { background: #3b1c1f; color: #f6a4aa; border: 1px solid #c94e58; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  if (kind == "missing-art") {
    return QStringLiteral(
        "QLabel { background: #341d38; color: #eab2f7; border: 1px solid #a854bf; "
        "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
  }
  // missing-anchor (default amber)
  return QStringLiteral(
      "QLabel { background: #3c2312; color: #f7ba74; border: 1px solid #d98236; "
      "border-radius: 7px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
}

QPushButton* make_open_source_btn(QWidget* parent) {
  auto* btn = new QPushButton(QStringLiteral("Open Source"), parent);
  btn->setCursor(Qt::PointingHandCursor);
  btn->setToolTip(QStringLiteral("Open this markdown file at the exact broken-link line (read-only)"));
  btn->setStyleSheet(
      "QPushButton { background: #32231b; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 5px; padding: 2px 8px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #463125; border-color: #e5b254; color: #f6d37b; }");
  return btn;
}

}  // namespace

AtlasDocsHealthPanel::AtlasDocsHealthPanel(QWidget* parent) : QWidget(parent) { build_ui(); }

void AtlasDocsHealthPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(5);

  auto* hdr_bar = new QFrame(this);
  hdr_bar->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 7px; }");
  auto* hlay = new QHBoxLayout(hdr_bar);
  hlay->setContentsMargins(8, 5, 8, 5);
  hlay->setSpacing(5);

  header_label_ = new QLabel(QStringLiteral("Docs Health (0)"), hdr_bar);
  header_label_->setWordWrap(true);
  header_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  header_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #8ee2f7; font-weight: bold; "
      "font-size: 11px; }");
  hlay->addWidget(header_label_, 1);

  archive_toggle_btn_ = new QPushButton(QStringLiteral("Archive"), hdr_bar);
  archive_toggle_btn_->setCheckable(true);
  archive_toggle_btn_->setChecked(false);
  archive_toggle_btn_->setCursor(Qt::PointingHandCursor);
  archive_toggle_btn_->setToolTip(
      QStringLiteral("Show or hide broken links inside docs/archive/ (hidden by default)"));
  archive_toggle_btn_->setStyleSheet(
      "QPushButton { background: #261a14; color: #b8a391; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; color: #f2e6d6; }"
      "QPushButton:checked { background: #3c2312; color: #f7ba74; border-color: #e38b3b; }");
  connect(archive_toggle_btn_, &QPushButton::toggled, this,
          [this](bool on) { set_include_archive(on); });
  hlay->addWidget(archive_toggle_btn_);

  show_all_btn_ = new QPushButton(QStringLiteral("Show all"), hdr_bar);
  show_all_btn_->setCursor(Qt::PointingHandCursor);
  show_all_btn_->setToolTip(QStringLiteral("Clear entity filter and show all design/planning docs"));
  show_all_btn_->setStyleSheet(
      "QPushButton { background: #2d1f17; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 6px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; }");
  connect(show_all_btn_, &QPushButton::clicked, this, [this]() { clear_entity_filter(); });
  show_all_btn_->hide();
  hlay->addWidget(show_all_btn_);

  refresh_btn_ = new QPushButton(QStringLiteral("↻"), hdr_bar);
  refresh_btn_->setFixedWidth(26);
  refresh_btn_->setCursor(Qt::PointingHandCursor);
  refresh_btn_->setToolTip(QStringLiteral("Reload docs link health from /lore/docs-links"));
  refresh_btn_->setStyleSheet(
      "QPushButton { background: #261a14; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px; font-weight: bold; font-size: 11px; }"
      "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }");
  connect(refresh_btn_, &QPushButton::clicked, this, &AtlasDocsHealthPanel::retry_requested);
  hlay->addWidget(refresh_btn_);
  root->addWidget(hdr_bar);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          &AtlasDocsHealthPanel::retry_requested);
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

void AtlasDocsHealthPanel::set_loading(const QString& message) {
  loading_ = true;
  error_text_.clear();
  clear_cards();
  visible_file_count_ = 0;
  visible_finding_count_ = 0;
  if (status_strip_) {
    status_strip_->set_loading(
        message.isEmpty() ? QStringLiteral("Loading docs link health from /lore/docs-links…")
                          : message);
  }
  sync_header_controls();
}

void AtlasDocsHealthPanel::set_error(const QString& message) {
  loading_ = false;
  has_report_ = false;
  error_text_ = message;
  clear_cards();
  visible_file_count_ = 0;
  visible_finding_count_ = 0;
  hidden_archive_count_ = 0;
  if (status_strip_) status_strip_->set_error(message);
  sync_header_controls();
}

void AtlasDocsHealthPanel::set_report(const DocsHealthReport& report) {
  report_ = report;
  has_report_ = true;
  loading_ = false;
  error_text_.clear();
  rebuild_cards();
}

void AtlasDocsHealthPanel::clear_report() {
  report_ = {};
  has_report_ = false;
  loading_ = false;
  error_text_.clear();
  clear_cards();
  visible_file_count_ = 0;
  visible_finding_count_ = 0;
  hidden_archive_count_ = 0;
  if (status_strip_) status_strip_->clear();
  sync_header_controls();
}

void AtlasDocsHealthPanel::set_include_archive(bool include) {
  if (include_archive_ == include) return;
  include_archive_ = include;
  show_all_archive_files_ = false;
  if (archive_toggle_btn_) {
    QSignalBlocker blocker(archive_toggle_btn_);
    archive_toggle_btn_->setChecked(include_archive_);
  }
  if (has_report_) rebuild_cards();
  else sync_header_controls();
  emit include_archive_changed(include_archive_);
}

void AtlasDocsHealthPanel::set_search_query(const QString& query) {
  const QString q = query.trimmed();
  if (search_query_ == q) return;
  search_query_ = q;
  if (has_report_) rebuild_cards();
}

void AtlasDocsHealthPanel::set_entity_filter(const QString& entity_id, const QString& entity_label,
                                             const std::vector<std::string>& mentioned_files) {
  entity_filter_active_ = !entity_id.trimmed().isEmpty();
  entity_filter_id_ = entity_id.trimmed();
  entity_filter_label_ = entity_label.trimmed().isEmpty() ? entity_filter_id_ : entity_label.trimmed();
  entity_mentioned_files_ = mentioned_files;
  if (has_report_) rebuild_cards();
  else sync_header_controls();
}

void AtlasDocsHealthPanel::clear_entity_filter() {
  if (!entity_filter_active_) return;
  entity_filter_active_ = false;
  entity_filter_id_.clear();
  entity_filter_label_.clear();
  entity_mentioned_files_.clear();
  if (has_report_) rebuild_cards();
  else sync_header_controls();
}

QString AtlasDocsHealthPanel::header_text() const {
  return header_label_ ? header_label_->text() : QString();
}

void AtlasDocsHealthPanel::clear_cards() {
  if (!cards_layout_) return;
  while (cards_layout_->count() > 1) {
    auto* item = cards_layout_->takeAt(0);
    if (auto* w = item->widget()) w->deleteLater();
    delete item;
  }
}

void AtlasDocsHealthPanel::sync_header_controls() {
  if (show_all_btn_) show_all_btn_->setVisible(entity_filter_active_);

  if (archive_toggle_btn_) {
    if (!include_archive_ && hidden_archive_count_ > 0) {
      archive_toggle_btn_->setText(QStringLiteral("Archive (%1)").arg(hidden_archive_count_));
    } else if (include_archive_) {
      archive_toggle_btn_->setText(QStringLiteral("Archive: ON"));
    } else {
      archive_toggle_btn_->setText(QStringLiteral("Archive"));
    }
  }

  if (!header_label_) return;
  if (loading_) {
    header_label_->setText(QStringLiteral("Docs Health (…)"));
    return;
  }
  if (!error_text_.isEmpty()) {
    header_label_->setText(QStringLiteral("Docs Health (!)"));
    return;
  }
  QString hdr = QStringLiteral("Docs Health (%1)").arg(visible_finding_count_);
  if (entity_filter_active_ && !entity_filter_label_.isEmpty()) {
    hdr += QStringLiteral(" · %1").arg(entity_filter_label_);
  }
  header_label_->setText(hdr);
}

void AtlasDocsHealthPanel::rebuild_cards() {
  clear_cards();
  visible_file_count_ = 0;
  visible_finding_count_ = 0;
  hidden_archive_count_ = 0;

  if (!has_report_ || !cards_layout_ || !status_strip_) {
    sync_header_controls();
    return;
  }

  DocsHealthFilter filter;
  filter.include_archive = include_archive_;
  filter.search_query = search_query_.toStdString();
  filter.filter_by_files = entity_filter_active_;
  filter.allowed_files = entity_mentioned_files_;

  const DocsHealthView view = build_docs_health_view(report_, filter);
  visible_file_count_ = static_cast<int>(view.file_groups.size());
  visible_finding_count_ = static_cast<int>(view.total_findings);
  hidden_archive_count_ = static_cast<int>(view.hidden_archive_findings);
  sync_header_controls();

  if (view.file_groups.empty()) {
    if (entity_filter_active_) {
      status_strip_->set_empty(
          QStringLiteral("No broken links in docs mentioning %1.").arg(entity_filter_label_));
    } else if (!search_query_.isEmpty()) {
      status_strip_->set_empty(
          QStringLiteral("No broken doc links matching \"%1\".").arg(search_query_));
    } else {
      status_strip_->set_empty(
          QStringLiteral("No broken links or anchors in docs/design/ or docs/planning/."));
    }
    return;
  }

  status_strip_->clear();

  size_t archive_cards_rendered = 0;
  size_t archive_cards_skipped = 0;

  for (const auto& grp : view.file_groups) {
    if (grp.is_archive && !show_all_archive_files_ &&
        archive_cards_rendered >= kInitialArchiveFileCards) {
      ++archive_cards_skipped;
      continue;
    }
    if (grp.is_archive) ++archive_cards_rendered;

    const QString file_q = QString::fromStdString(grp.source);
    const bool collapsed = collapsed_files_.contains(file_q);

    auto* card = new QFrame(cards_host_);
    card->setObjectName(QStringLiteral("atlasDocsHealthFileCard"));
    card->setStyleSheet(
        grp.is_archive
            ? "#atlasDocsHealthFileCard { background: #17120f; border: 1px solid #3c3027; "
              "border-radius: 6px; }"
            : "#atlasDocsHealthFileCard { background: #1b130f; border: 1px solid #493326; "
              "border-radius: 6px; }");
    auto* clay = new QVBoxLayout(card);
    clay->setContentsMargins(7, 5, 7, 6);
    clay->setSpacing(4);

    auto* hdr_row = new QHBoxLayout();
    hdr_row->setSpacing(6);
    auto* toggle_btn = new QPushButton(
        QStringLiteral("%1 %2  (%3)")
            .arg(collapsed ? QStringLiteral("▸") : QStringLiteral("▾"), file_q,
                 QString::number(grp.findings.size())),
        card);
    toggle_btn->setFlat(true);
    toggle_btn->setCursor(Qt::PointingHandCursor);
    toggle_btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
    toggle_btn->setToolTip(file_q);
    toggle_btn->setStyleSheet(
        grp.is_archive
            ? "QPushButton { text-align: left; background: transparent; color: #b8a391; "
              "border: none; padding: 2px 0; font-family: monospace; font-size: 11px; "
              "font-weight: bold; }"
              "QPushButton:hover { color: #f2e6d6; }"
            : "QPushButton { text-align: left; background: transparent; color: #e5b254; "
              "border: none; padding: 2px 0; font-family: monospace; font-size: 11px; "
              "font-weight: bold; }"
              "QPushButton:hover { color: #f6d37b; }");
    connect(toggle_btn, &QPushButton::clicked, this, [this, file_q]() {
      if (collapsed_files_.contains(file_q)) collapsed_files_.remove(file_q);
      else collapsed_files_.insert(file_q);
      rebuild_cards();
    });
    hdr_row->addWidget(toggle_btn, 1);

    if (grp.is_archive) {
      auto* arc_pill = new QLabel(QStringLiteral("archive"), card);
      arc_pill->setStyleSheet(
          "QLabel { background: #2b211b; color: #b8a391; border: 1px solid #594436; "
          "border-radius: 7px; padding: 1px 6px; font-size: 9px; font-weight: bold; }");
      hdr_row->addWidget(arc_pill);
    }
    clay->addLayout(hdr_row);

    if (!collapsed) {
      const bool show_all =
          expanded_long_files_.contains(file_q) || grp.findings.size() <= kInitialFindingsPerFile;
      const size_t limit = show_all ? grp.findings.size() : kInitialFindingsPerFile;

      for (size_t i = 0; i < limit; ++i) {
        const auto& f = grp.findings[i];
        auto* row = new QFrame(card);
        row->setStyleSheet(
            "QFrame { background: #231813; border: 1px solid #39271d; border-radius: 5px; }");
        auto* rlay = new QVBoxLayout(row);
        rlay->setContentsMargins(6, 4, 6, 4);
        rlay->setSpacing(3);

        auto* top = new QHBoxLayout();
        top->setSpacing(5);

        auto* kind_lbl =
            new QLabel(QString::fromStdString(format_docs_health_kind_label(f.kind)), row);
        kind_lbl->setStyleSheet(kind_badge_style(f.kind));
        top->addWidget(kind_lbl);

        if (!f.baseline) {
          auto* new_lbl = new QLabel(QStringLiteral("NEW"), row);
          new_lbl->setStyleSheet(
              "QLabel { background: #4a1f16; color: #ff8e72; border: 1px solid #e05a3f; "
              "border-radius: 7px; padding: 1px 5px; font-size: 9px; font-weight: bold; }");
          top->addWidget(new_lbl);
        }

        auto* line_lbl = new QLabel(QStringLiteral("L%1").arg(f.line), row);
        line_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #5ac6e4; "
            "font-family: monospace; font-size: 10px; font-weight: bold; }");
        top->addWidget(line_lbl);
        top->addStretch(1);

        auto* open_btn = make_open_source_btn(row);
        const int fline = f.line;
        connect(open_btn, &QPushButton::clicked, this,
                [this, file_q, fline]() { emit open_source_requested(file_q, fline); });
        top->addWidget(open_btn);
        rlay->addLayout(top);

        auto* target_lbl = new QLabel(QString::fromStdString(f.target), row);
        target_lbl->setWordWrap(true);
        target_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        target_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #e2d1be; "
            "font-family: monospace; font-size: 10px; }");
        rlay->addWidget(target_lbl);

        clay->addWidget(row);
      }

      if (!show_all) {
        const size_t remaining = grp.findings.size() - limit;
        const QString base_q = QString::fromStdString(concordance_file_basename(grp.source));
        auto* more_btn = new QPushButton(
            QStringLiteral("Show %1 more in %2…").arg(remaining).arg(base_q), card);
        more_btn->setCursor(Qt::PointingHandCursor);
        more_btn->setStyleSheet(
            "QPushButton { background: transparent; color: #e5b254; border: 1px dashed #6b4e38; "
            "border-radius: 5px; padding: 3px 8px; font-size: 10px; font-weight: bold; }"
            "QPushButton:hover { background: #2c2019; border-color: #e5b254; }");
        connect(more_btn, &QPushButton::clicked, this, [this, file_q]() {
          expanded_long_files_.insert(file_q);
          rebuild_cards();
        });
        clay->addWidget(more_btn);
      }
    }

    cards_layout_->insertWidget(cards_layout_->count() - 1, card);
  }

  if (archive_cards_skipped > 0) {
    auto* more_arc = new QPushButton(
        QStringLiteral("Show %1 more archive files…").arg(archive_cards_skipped), cards_host_);
    more_arc->setCursor(Qt::PointingHandCursor);
    more_arc->setStyleSheet(
        "QPushButton { background: #261a14; color: #f7ba74; border: 1px dashed #8a5a32; "
        "border-radius: 6px; padding: 5px 10px; font-size: 10px; font-weight: bold; }"
        "QPushButton:hover { background: #36241b; border-color: #e5b254; }");
    connect(more_arc, &QPushButton::clicked, this, [this]() {
      show_all_archive_files_ = true;
      rebuild_cards();
    });
    cards_layout_->insertWidget(cards_layout_->count() - 1, more_arc);
  }
}

}  // namespace rp::dashboard::atlas_shell
