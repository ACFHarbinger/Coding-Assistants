#include "dashboard/screens/atlas/shell/atlas_mentions_section.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

namespace rp::dashboard::atlas_shell {
namespace {

constexpr size_t kInitialRowsPerFile = 5;

void clear_vbox(QVBoxLayout* lay) {
  if (!lay) return;
  while (auto* item = lay->takeAt(0)) {
    if (auto* w = item->widget()) w->deleteLater();
    delete item;
  }
}

QPushButton* make_open_source_btn(QWidget* parent) {
  auto* btn = new QPushButton(QStringLiteral("Open Source"), parent);
  btn->setCursor(Qt::PointingHandCursor);
  btn->setToolTip(QStringLiteral("Open this markdown line in the read-only source preview"));
  btn->setStyleSheet(
      "QPushButton { background: #32231b; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 5px; padding: 2px 8px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #463125; border-color: #e5b254; color: #f6d37b; }");
  return btn;
}

}  // namespace

AtlasMentionsSection::AtlasMentionsSection(QWidget* parent) : QFrame(parent) {
  setObjectName(QStringLiteral("atlasMentionsSection"));
  setFrameShape(QFrame::StyledPanel);
  setStyleSheet(
      "#atlasMentionsSection { background: #221712; border: 1px solid #463022; "
      "border-radius: 8px; }");

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(8, 6, 8, 8);
  root->setSpacing(6);

  header_btn_ = new QPushButton(QStringLiteral("▸ Mentions (0)"), this);
  header_btn_->setCursor(Qt::PointingHandCursor);
  header_btn_->setFlat(true);
  header_btn_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
  header_btn_->setStyleSheet(
      "QPushButton { text-align: left; background: transparent; color: #f2e6d6; border: none; "
      "padding: 4px 2px; font-weight: bold; font-size: 12px; }"
      "QPushButton:hover { color: #f6d37b; }");
  connect(header_btn_, &QPushButton::clicked, this, [this]() { set_expanded(!expanded_); });
  root->addWidget(header_btn_);

  body_widget_ = new QWidget(this);
  auto* body_lay = new QVBoxLayout(body_widget_);
  body_lay->setContentsMargins(0, 2, 0, 0);
  body_lay->setSpacing(6);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(body_widget_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          &AtlasMentionsSection::retry_requested);
  body_lay->addWidget(status_strip_);

  rows_layout_ = new QVBoxLayout();
  rows_layout_->setContentsMargins(0, 0, 0, 0);
  rows_layout_->setSpacing(6);
  body_lay->addLayout(rows_layout_);

  body_widget_->hide();
  root->addWidget(body_widget_);
}

void AtlasMentionsSection::set_loading() {
  loading_ = true;
  error_text_.clear();
  update_header();
  if (expanded_) rebuild_body();
}

void AtlasMentionsSection::set_error(const QString& message) {
  loading_ = false;
  has_data_ = false;
  error_text_ = message;
  mentions_ = {};
  expanded_files_.clear();
  update_header();
  if (expanded_) rebuild_body();
}

void AtlasMentionsSection::set_mentions(const ConcordanceEntityMentions& mentions) {
  const bool same_entity = (has_data_ && mentions_.entity_id == mentions.entity_id);
  loading_ = false;
  has_data_ = true;
  error_text_.clear();
  mentions_ = mentions;
  if (!same_entity) expanded_files_.clear();
  update_header();
  if (expanded_) rebuild_body();
}

void AtlasMentionsSection::clear_selection() {
  loading_ = false;
  has_data_ = false;
  error_text_.clear();
  mentions_ = {};
  expanded_files_.clear();
  clear_rows();
  if (status_strip_) status_strip_->clear();
  update_header();
}

void AtlasMentionsSection::set_expanded(bool expanded) {
  if (expanded_ == expanded) {
    if (expanded_) rebuild_body();
    return;
  }
  expanded_ = expanded;
  body_widget_->setVisible(expanded_);
  update_header();
  if (expanded_) rebuild_body();
  emit expanded_changed(expanded_);
}

void AtlasMentionsSection::expand_all_files() {
  for (const auto& fg : mentions_.file_groups) {
    expanded_files_.insert(QString::fromStdString(fg.file));
  }
  if (expanded_) rebuild_body();
}

QString AtlasMentionsSection::header_text() const {
  return header_btn_ ? header_btn_->text() : QString();
}

void AtlasMentionsSection::update_header() {
  if (!header_btn_) return;
  const bool has_err = !error_text_.isEmpty();
  const std::string text =
      format_mentions_header(mentions_.total_occurrences, warning_count(), expanded_, loading_,
                             has_err);
  header_btn_->setText(QString::fromStdString(text));
  if (has_err) {
    header_btn_->setStyleSheet(
        "QPushButton { text-align: left; background: transparent; color: #f7ba74; border: none; "
        "padding: 4px 2px; font-weight: bold; font-size: 12px; }"
        "QPushButton:hover { color: #ffd6a1; }");
  } else if (warning_count() > 0) {
    header_btn_->setStyleSheet(
        "QPushButton { text-align: left; background: transparent; color: #f6d37b; border: none; "
        "padding: 4px 2px; font-weight: bold; font-size: 12px; }"
        "QPushButton:hover { color: #ffe5a3; }");
  } else {
    header_btn_->setStyleSheet(
        "QPushButton { text-align: left; background: transparent; color: #f2e6d6; border: none; "
        "padding: 4px 2px; font-weight: bold; font-size: 12px; }"
        "QPushButton:hover { color: #f6d37b; }");
  }
}

void AtlasMentionsSection::clear_rows() { clear_vbox(rows_layout_); }

void AtlasMentionsSection::rebuild_body() {
  clear_rows();
  if (!status_strip_ || !rows_layout_) return;

  if (loading_) {
    status_strip_->set_loading(
        QStringLiteral("Loading concordance mentions from /lore/concordance…"));
    return;
  }
  if (!error_text_.isEmpty()) {
    status_strip_->set_error(error_text_);
    return;
  }
  if (!has_data_ || (mentions_.total_occurrences == 0 && warning_count() == 0)) {
    status_strip_->set_empty(QStringLiteral("No markdown mentions found for this entry."));
    return;
  }

  status_strip_->clear();

  // 1. Report-only advisory warning rows (near-miss: "possible misspelling", no edit actions).
  auto add_finding_row = [&](const ConcordanceFinding& f, const QString& badge_text) {
    auto* warn = new QFrame(body_widget_);
    warn->setObjectName(QStringLiteral("atlasMentionWarningRow"));
    warn->setStyleSheet(
        "#atlasMentionWarningRow { background: #2d1d11; border: 1px solid #c87c2b; "
        "border-radius: 6px; }");
    auto* wlay = new QVBoxLayout(warn);
    wlay->setContentsMargins(8, 6, 8, 6);
    wlay->setSpacing(4);

    auto* top = new QHBoxLayout();
    top->setSpacing(6);
    auto* badge = new QLabel(badge_text, warn);
    badge->setStyleSheet(
        "QLabel { background: #4a2a12; color: #f7ba74; border: 1px solid #e38b3b; "
        "border-radius: 8px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
    top->addWidget(badge);

    auto* word_lbl = new QLabel(QStringLiteral("\"%1\"").arg(QString::fromStdString(f.text)), warn);
    word_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #fde4b8; font-weight: bold; "
        "font-size: 11px; }");
    top->addWidget(word_lbl, 1);

    auto* open_btn = make_open_source_btn(warn);
    const QString frel = QString::fromStdString(f.file);
    const QString fanchor = QString::fromStdString(f.anchor);
    const int fline = f.line;
    connect(open_btn, &QPushButton::clicked, this,
            [this, frel, fanchor, fline]() { emit open_source_requested(frel, fanchor, fline); });
    top->addWidget(open_btn);
    wlay->addLayout(top);

    const QString loc_text = f.anchor.empty()
                                 ? QStringLiteral("%1 · L%2").arg(frel, QString::number(fline))
                                 : QStringLiteral("%1 · %2 · L%3").arg(frel, fanchor, QString::number(fline));
    auto* loc_lbl = new QLabel(loc_text, warn);
    loc_lbl->setWordWrap(true);
    loc_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    loc_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #d8a770; "
        "font-family: monospace; font-size: 10px; }");
    wlay->addWidget(loc_lbl);

    auto* ctx_lbl = new QLabel(
        QString::fromStdString(format_mentions_context_snippet(f.context, f.text, 130)), warn);
    ctx_lbl->setWordWrap(true);
    ctx_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    ctx_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #e8d5c0; font-size: 11px; }");
    wlay->addWidget(ctx_lbl);

    rows_layout_->addWidget(warn);
  };

  for (const auto& f : mentions_.near_miss_findings) {
    add_finding_row(f, QStringLiteral("possible misspelling"));
  }
  for (const auto& f : mentions_.other_findings) {
    add_finding_row(f, QStringLiteral("alias mismatch"));
  }

  // 2. Occurrences grouped by file.
  for (const auto& fg : mentions_.file_groups) {
    const QString file_q = QString::fromStdString(fg.file);
    auto* grp = new QFrame(body_widget_);
    grp->setObjectName(QStringLiteral("atlasMentionFileGroup"));
    grp->setStyleSheet(
        "#atlasMentionFileGroup { background: #19110d; border: 1px solid #3c291e; "
        "border-radius: 6px; }");
    auto* glay = new QVBoxLayout(grp);
    glay->setContentsMargins(8, 6, 8, 6);
    glay->setSpacing(5);

    auto* file_hdr =
        new QLabel(QStringLiteral("%1  (%2)").arg(file_q, QString::number(fg.occurrences.size())), grp);
    file_hdr->setWordWrap(true);
    file_hdr->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    file_hdr->setToolTip(file_q);
    file_hdr->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #e5b254; "
        "font-family: monospace; font-size: 11px; font-weight: bold; }");
    glay->addWidget(file_hdr);

    const bool show_all =
        expanded_files_.contains(file_q) || fg.occurrences.size() <= kInitialRowsPerFile;
    const size_t limit = show_all ? fg.occurrences.size() : kInitialRowsPerFile;

    for (size_t i = 0; i < limit; ++i) {
      const auto& occ = fg.occurrences[i];
      auto* row = new QFrame(grp);
      row->setStyleSheet(
          "QFrame { background: #211712; border: 1px solid #35241a; border-radius: 5px; }");
      auto* rlay = new QVBoxLayout(row);
      rlay->setContentsMargins(7, 5, 7, 5);
      rlay->setSpacing(3);

      auto* meta = new QHBoxLayout();
      meta->setSpacing(6);
      const QString anchor_q =
          occ.anchor.empty() ? QStringLiteral("L%1").arg(occ.line)
                             : QStringLiteral("%1 · L%2")
                                   .arg(QString::fromStdString(occ.anchor), QString::number(occ.line));
      auto* anchor_lbl = new QLabel(anchor_q, row);
      anchor_lbl->setWordWrap(true);
      anchor_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
      anchor_lbl->setStyleSheet(
          "QLabel { background: transparent; border: none; color: #5ac6e4; "
          "font-family: monospace; font-size: 10px; }");
      meta->addWidget(anchor_lbl, 1);

      auto* open_btn = make_open_source_btn(row);
      const QString oanchor = QString::fromStdString(occ.anchor);
      const int oline = occ.line;
      connect(open_btn, &QPushButton::clicked, this,
              [this, file_q, oanchor, oline]() {
                emit open_source_requested(file_q, oanchor, oline);
              });
      meta->addWidget(open_btn);
      rlay->addLayout(meta);

      auto* ctx_lbl = new QLabel(
          QString::fromStdString(format_mentions_context_snippet(occ.context, occ.text, 130)), row);
      ctx_lbl->setWordWrap(true);
      ctx_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
      ctx_lbl->setStyleSheet(
          "QLabel { background: transparent; border: none; color: #d8c6b2; font-size: 11px; }");
      rlay->addWidget(ctx_lbl);

      glay->addWidget(row);
    }

    if (!show_all) {
      const size_t remaining = fg.occurrences.size() - limit;
      const QString base_q = QString::fromStdString(concordance_file_basename(fg.file));
      auto* more_btn = new QPushButton(
          QStringLiteral("Show %1 more in %2…").arg(remaining).arg(base_q), grp);
      more_btn->setCursor(Qt::PointingHandCursor);
      more_btn->setStyleSheet(
          "QPushButton { background: transparent; color: #e5b254; border: 1px dashed #6b4e38; "
          "border-radius: 5px; padding: 3px 8px; font-size: 10px; font-weight: bold; }"
          "QPushButton:hover { background: #2c2019; border-color: #e5b254; }");
      connect(more_btn, &QPushButton::clicked, this, [this, file_q]() {
        expanded_files_.insert(file_q);
        rebuild_body();
      });
      glay->addWidget(more_btn);
    }

    rows_layout_->addWidget(grp);
  }
}

}  // namespace rp::dashboard::atlas_shell
