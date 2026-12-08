#include "dashboard/screens/atlas/shell/atlas_commit_diff_dialog.hpp"

#include <QApplication>
#include <QClipboard>
#include <QFontDatabase>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QTextBrowser>
#include <QTextDocument>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_model.hpp"

namespace rp::dashboard::atlas_shell {
namespace {

QString escape_html_diff(const std::string& raw) {
  QString s = QString::fromUtf8(raw.data(), static_cast<int>(raw.size()));
  s.replace('&', QStringLiteral("&amp;"));
  s.replace('<', QStringLiteral("&lt;"));
  s.replace('>', QStringLiteral("&gt;"));
  s.replace('\t', QStringLiteral("    "));
  return s;
}

QString build_hunk_html(const CommitDiffHunk& hunk) {
  QString html;
  html.reserve(512 + static_cast<int>(hunk.lines.size()) * 160);
  html += QStringLiteral(
      "<table cellspacing=\"0\" cellpadding=\"2\" width=\"100%\" "
      "style=\"border-collapse:collapse; font-family:monospace; font-size:11px;\">");

  for (const auto& line : hunk.lines) {
    QString row_bg = QStringLiteral("#17100c");
    QString text_fg = QStringLiteral("#dfd0bf");
    QString gutter_fg = QStringLiteral("#7f6c5d");
    QString prefix_fg = QStringLiteral("#7f6c5d");

    if (line.op == DiffLineOp::Add) {
      row_bg = QStringLiteral("#122b20");
      text_fg = QStringLiteral("#9cf5c7");
      gutter_fg = QStringLiteral("#56b888");
      prefix_fg = QStringLiteral("#5de2a4");
    } else if (line.op == DiffLineOp::Remove) {
      row_bg = QStringLiteral("#331618");
      text_fg = QStringLiteral("#f7a9ae");
      gutter_fg = QStringLiteral("#c96b72");
      prefix_fg = QStringLiteral("#ef747d");
    } else if (line.op == DiffLineOp::Meta) {
      row_bg = QStringLiteral("#1c1512");
      text_fg = QStringLiteral("#9c8774");
      gutter_fg = QStringLiteral("#6f5e50");
      prefix_fg = QStringLiteral("#9c8774");
    }

    const QString old_col =
        line.old_line.has_value() ? QString::number(*line.old_line) : QStringLiteral("&nbsp;");
    QString new_col = QStringLiteral("&nbsp;");
    if (line.new_line.has_value() && *line.new_line > 0) {
      const QString num = QString::number(*line.new_line);
      new_col = QStringLiteral(
                    "<a href=\"open:%1\" style=\"color:%2; text-decoration:none;\" "
                    "title=\"Open Source at line %1\">%1</a>")
                    .arg(num, gutter_fg);
    }

    const QString prefix =
        QString::fromStdString(format_diff_line_prefix(line.op))
            .replace(' ', QStringLiteral("&nbsp;"));
    const QString escaped_text = escape_html_diff(line.text);
    const QString rendered_text = escaped_text.isEmpty() ? QStringLiteral("&nbsp;") : escaped_text;

    html += QStringLiteral(
                "<tr style=\"background:%1;\">"
                "<td width=\"44\" align=\"right\" "
                "style=\"color:%2; padding:1px 6px 1px 4px; border-right:1px solid #2e2018; "
                "white-space:pre;\">%3</td>"
                "<td width=\"44\" align=\"right\" "
                "style=\"color:%2; padding:1px 6px 1px 4px; border-right:1px solid #2e2018; "
                "white-space:pre;\">%4</td>"
                "<td width=\"16\" align=\"center\" "
                "style=\"color:%5; font-weight:bold; padding:1px 2px; white-space:pre;\">%6</td>"
                "<td style=\"color:%7; padding:1px 8px 1px 4px; white-space:pre-wrap;\">%8</td>"
                "</tr>")
                .arg(row_bg, gutter_fg, old_col, new_col, prefix_fg, prefix, text_fg,
                     rendered_text);
  }

  html += QStringLiteral("</table>");
  return html;
}

QString compact_btn_style() {
  return QStringLiteral(
      "QPushButton { background: #261a14; color: #e2d1be; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 3px 9px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { background: #36241b; color: #f6d37b; border-color: #e5b254; }"
      "QPushButton:disabled { color: #6e5c4e; border-color: #36261d; }");
}

}  // namespace

AtlasCommitDiffDialog::AtlasCommitDiffDialog(QWidget* parent) : QDialog(parent) {
  setWindowTitle(QStringLiteral("Commit Diff Preview (Read-Only)"));
  setMinimumSize(820, 560);
  resize(980, 680);
  setStyleSheet(
      "QDialog { background: #140d0a; color: #f0e2d0; }"
      "QScrollArea { background: transparent; border: none; }");
  build_ui();
}

void AtlasCommitDiffDialog::set_api_client(rp::dashboard::ApiClient* api) { api_ = api; }

void AtlasCommitDiffDialog::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(12, 10, 12, 10);
  root->setSpacing(8);

  // Header card: commit SHA, date, author, subject, stats, and read-only toolbar.
  auto* header_card = new QFrame(this);
  header_card->setStyleSheet(
      "QFrame { background: #1d130f; border: 1px solid #4b3425; border-radius: 9px; }");
  auto* hlay = new QVBoxLayout(header_card);
  hlay->setContentsMargins(12, 10, 12, 10);
  hlay->setSpacing(6);

  auto* top_row = new QHBoxLayout();
  top_row->setSpacing(8);

  sha_btn_ = new QPushButton(QStringLiteral("?"), header_card);
  sha_btn_->setCursor(Qt::PointingHandCursor);
  sha_btn_->setStyleSheet(
      "QPushButton { background: #16100d; color: #5ac6e4; border: 1px solid #3c5864; "
      "border-radius: 6px; padding: 2px 8px; font-family: monospace; font-size: 12px; "
      "font-weight: bold; }"
      "QPushButton:hover { background: #1f2b31; border-color: #5ac6e4; }");
  connect(sha_btn_, &QPushButton::clicked, this, &AtlasCommitDiffDialog::copy_sha_to_clipboard);
  top_row->addWidget(sha_btn_);

  meta_label_ = new QLabel(header_card);
  meta_label_->setWordWrap(true);
  meta_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  meta_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #b8a391; font-size: 12px; }");
  top_row->addWidget(meta_label_, 1);

  auto* ro_badge = new QLabel(QStringLiteral("Read-Only Diff"), header_card);
  ro_badge->setStyleSheet(
      "QLabel { background: #261c16; color: #d4bfa8; border: 1px solid #594132; "
      "border-radius: 9px; padding: 2px 8px; font-size: 10px; font-weight: bold; }");
  top_row->addWidget(ro_badge);
  hlay->addLayout(top_row);

  subject_label_ = new QLabel(header_card);
  subject_label_->setWordWrap(true);
  subject_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  subject_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #f6e8d7; font-size: 14px; "
      "font-weight: bold; }");
  hlay->addWidget(subject_label_);

  auto* ctrl_row = new QHBoxLayout();
  ctrl_row->setSpacing(6);

  stats_label_ = new QLabel(QStringLiteral("Waiting for lore diff…"), header_card);
  stats_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #c7b29e; font-size: 11px; "
      "font-weight: bold; }");
  ctrl_row->addWidget(stats_label_, 1);

  expand_all_btn_ = new QPushButton(QStringLiteral("Expand all"), header_card);
  expand_all_btn_->setCursor(Qt::PointingHandCursor);
  expand_all_btn_->setStyleSheet(compact_btn_style());
  expand_all_btn_->setEnabled(false);
  connect(expand_all_btn_, &QPushButton::clicked, this, &AtlasCommitDiffDialog::expand_all_files);
  ctrl_row->addWidget(expand_all_btn_);

  collapse_all_btn_ = new QPushButton(QStringLiteral("Collapse all"), header_card);
  collapse_all_btn_->setCursor(Qt::PointingHandCursor);
  collapse_all_btn_->setStyleSheet(compact_btn_style());
  collapse_all_btn_->setEnabled(false);
  connect(collapse_all_btn_, &QPushButton::clicked, this,
          &AtlasCommitDiffDialog::collapse_all_files);
  ctrl_row->addWidget(collapse_all_btn_);

  reload_btn_ = new QPushButton(QStringLiteral("Reload"), header_card);
  reload_btn_->setCursor(Qt::PointingHandCursor);
  reload_btn_->setStyleSheet(compact_btn_style());
  connect(reload_btn_, &QPushButton::clicked, this, &AtlasCommitDiffDialog::refresh);
  ctrl_row->addWidget(reload_btn_);

  auto* close_btn = new QPushButton(QStringLiteral("Close"), header_card);
  close_btn->setCursor(Qt::PointingHandCursor);
  close_btn->setStyleSheet(
      "QPushButton { background: #3a2b12; color: #f6d37b; border: 1px solid #e5b254; "
      "border-radius: 6px; padding: 3px 12px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { background: #4d3917; }");
  connect(close_btn, &QPushButton::clicked, this, &QDialog::accept);
  ctrl_row->addWidget(close_btn);
  hlay->addLayout(ctrl_row);

  root->addWidget(header_card);

  // Shared ScreenStatusStrip for Loading / Empty / Error / Retry.
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { refresh(); });
  root->addWidget(status_strip_);

  // Truncation notice banner (visible only when server size cap truncated the diff).
  truncation_banner_ = new QFrame(this);
  truncation_banner_->setStyleSheet(
      "QFrame { background: #2c2010; border: 1px solid #c99238; border-radius: 7px; }");
  auto* tlay = new QHBoxLayout(truncation_banner_);
  tlay->setContentsMargins(10, 6, 10, 6);
  truncation_label_ = new QLabel(
      QStringLiteral("Diff truncated by server size cap — use Open Source to inspect full lore files."),
      truncation_banner_);
  truncation_label_->setWordWrap(true);
  truncation_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #f7cf86; font-size: 11px; "
      "font-weight: bold; }");
  tlay->addWidget(truncation_label_, 1);
  truncation_banner_->setVisible(false);
  root->addWidget(truncation_banner_);

  // Scrollable list of per-file diff cards.
  scroll_area_ = new QScrollArea(this);
  scroll_area_->setWidgetResizable(true);
  scroll_area_->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);

  cards_host_ = new QWidget(scroll_area_);
  cards_host_->setStyleSheet("QWidget { background: transparent; }");
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(0, 0, 4, 8);
  cards_layout_->setSpacing(10);
  cards_layout_->addStretch(1);
  scroll_area_->setWidget(cards_host_);
  root->addWidget(scroll_area_, 1);
}

void AtlasCommitDiffDialog::load_commit(const QString& full_sha,
                                        const QString& date_iso,
                                        const QString& author,
                                        const QString& subject,
                                        bool trigger_fetch) {
  commit_sha_ = full_sha.trimmed();
  commit_date_ = date_iso.trimmed();
  commit_author_ = author.trimmed();
  commit_subject_ = subject.trimmed();
  payload_ = CommitDiffPayload{};
  clear_file_cards();
  if (truncation_banner_) truncation_banner_->setVisible(false);
  update_header();
  if (trigger_fetch) {
    refresh();
  }
}

void AtlasCommitDiffDialog::update_header() {
  const std::string sha_std =
      !payload_.commit.empty() ? payload_.commit : commit_sha_.toStdString();
  const QString short_sha = QString::fromStdString(format_short_sha(sha_std));
  setWindowTitle(QStringLiteral("Commit Diff Preview — %1 (Read-Only)").arg(short_sha));

  if (sha_btn_) {
    sha_btn_->setText(short_sha);
    sha_btn_->setToolTip(
        sha_std.empty()
            ? QStringLiteral("Commit SHA unavailable")
            : QStringLiteral("Click to copy full commit SHA: %1")
                  .arg(QString::fromStdString(sha_std)));
  }

  const std::string dt_raw =
      !payload_.date.empty() ? payload_.date : commit_date_.toStdString();
  const std::string auth_raw =
      !payload_.author.empty() ? payload_.author : commit_author_.toStdString();
  const std::string subj_raw =
      !payload_.subject.empty() ? payload_.subject : commit_subject_.toStdString();

  const QString dt_str = QString::fromStdString(format_commit_date_short(dt_raw));
  const QString auth_str =
      auth_raw.empty() ? QStringLiteral("?") : QString::fromStdString(auth_raw);
  if (meta_label_) {
    meta_label_->setText(QStringLiteral("%1 · %2").arg(dt_str, auth_str));
  }
  if (subject_label_) {
    subject_label_->setText(
        subj_raw.empty() ? QStringLiteral("?") : QString::fromStdString(subj_raw));
  }
}

void AtlasCommitDiffDialog::refresh() {
  const std::string route = build_commit_diff_route(commit_sha_.toStdString());
  if (route.empty()) {
    ++fetch_generation_;
    payload_ = CommitDiffPayload{};
    clear_file_cards();
    status_strip_->set_error(
        QStringLiteral("Invalid commit SHA '%1' — expected 4–64 hexadecimal characters.")
            .arg(commit_sha_));
    stats_label_->setText(QStringLiteral("Invalid commit SHA."));
    emit diff_load_completed(false);
    return;
  }

  if (!api_) {
    status_strip_->set_error(
        QStringLiteral("Control API client not attached; cannot fetch %1.")
            .arg(QString::fromStdString(route)));
    stats_label_->setText(QStringLiteral("Offline — control API not attached."));
    emit diff_load_completed(false);
    return;
  }

  const uint64_t gen = ++fetch_generation_;
  const QString short_sha = QString::fromStdString(format_short_sha(commit_sha_.toStdString()));
  status_strip_->set_loading(QStringLiteral("Loading lore diff for %1…").arg(short_sha));
  stats_label_->setText(QStringLiteral("Fetching %1…").arg(QString::fromStdString(route)));

  QPointer<AtlasCommitDiffDialog> self(this);
  api_->get_json(QString::fromStdString(route), [self, gen](const rp::dashboard::ApiResponse& resp) {
    if (!self || gen != self->fetch_generation_) return;

    if (!resp.ok || resp.status >= 400) {
      const std::string body(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
      const std::string msg = format_commit_diff_error(
          resp.status, resp.error.toStdString(), body, self->commit_sha_.toStdString());
      self->payload_ = CommitDiffPayload{};
      self->clear_file_cards();
      if (self->truncation_banner_) self->truncation_banner_->setVisible(false);
      self->status_strip_->set_error(QString::fromStdString(msg));
      self->stats_label_->setText(QStringLiteral("Could not load commit diff."));
      emit self->diff_load_completed(false);
      return;
    }

    const std::string body(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
    std::string parse_err;
    if (!self->load_diff_json(body, &parse_err)) {
      self->status_strip_->set_error(
          QStringLiteral("Invalid /lore/changes/<sha>/diff payload: %1")
              .arg(QString::fromStdString(parse_err)));
      self->stats_label_->setText(QStringLiteral("Invalid diff response."));
      emit self->diff_load_completed(false);
      return;
    }

    emit self->diff_load_completed(true);
  });
}

bool AtlasCommitDiffDialog::load_diff_json(const std::string& json_text, std::string* error_out) {
  CommitDiffPayload parsed;
  if (!parse_commit_diff_json(json_text, parsed, error_out)) {
    return false;
  }
  payload_ = std::move(parsed);
  if (!payload_.commit.empty() && commit_sha_.isEmpty()) {
    commit_sha_ = QString::fromStdString(payload_.commit);
  }
  update_header();

  if (truncation_banner_) {
    truncation_banner_->setVisible(payload_.truncated);
    if (payload_.truncated && payload_.cap_bytes > 0 && truncation_label_) {
      truncation_label_->setText(
          QStringLiteral("Diff truncated at %1 KB server cap — use Open Source to inspect full lore files.")
              .arg(std::max(1, payload_.cap_bytes / 1024)));
    }
  }

  const QString short_sha = QString::fromStdString(
      format_short_sha(!payload_.commit.empty() ? payload_.commit : commit_sha_.toStdString()));

  if (payload_.empty()) {
    clear_file_cards();
    status_strip_->set_empty(
        QStringLiteral("No lore file changes in commit %1").arg(short_sha),
        QStringLiteral("Merge commits and non-lore commits have no lore bible, brief, or world_map.json hunks."));
    stats_label_->setText(QStringLiteral("0 lore files changed"));
    return true;
  }

  status_strip_->clear();
  stats_label_->setText(
      QStringLiteral("%1 lore file%2 · +%3 / -%4 (%5 diff lines)")
          .arg(payload_.files.size())
          .arg(payload_.files.size() == 1 ? QString() : QStringLiteral("s"),
               QString::number(payload_.total_added()), QString::number(payload_.total_removed()),
               QString::number(payload_.total_diff_lines())));
  rebuild_file_cards();
  return true;
}

void AtlasCommitDiffDialog::clear_file_cards() {
  file_cards_.clear();
  if (expand_all_btn_) expand_all_btn_->setEnabled(false);
  if (collapse_all_btn_) collapse_all_btn_->setEnabled(false);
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

void AtlasCommitDiffDialog::rebuild_file_cards() {
  clear_file_cards();
  if (!cards_layout_) return;

  const size_t nfiles = payload_.files.size();
  if (expand_all_btn_) expand_all_btn_->setEnabled(nfiles > 0);
  if (collapse_all_btn_) collapse_all_btn_->setEnabled(nfiles > 0);

  for (size_t idx = 0; idx < nfiles; ++idx) {
    const auto& file = payload_.files[idx];
    const QString file_path = QString::fromStdString(file.path);
    const bool start_collapsed = should_diff_file_start_collapsed(payload_, idx);

    auto* card = new QFrame(cards_host_);
    card->setStyleSheet(
        "QFrame { background: #1c130f; border: 1px solid #4a3426; border-radius: 8px; }");
    auto* clay = new QVBoxLayout(card);
    clay->setContentsMargins(0, 0, 0, 0);
    clay->setSpacing(0);

    // File header row: collapsible toggle + stats + read-only Open Source.
    auto* hdr = new QWidget(card);
    hdr->setStyleSheet(
        "QWidget { background: #261a14; border-bottom: 1px solid #463022; "
        "border-top-left-radius: 7px; border-top-right-radius: 7px; }");
    auto* hdr_lay = new QHBoxLayout(hdr);
    hdr_lay->setContentsMargins(10, 7, 10, 7);
    hdr_lay->setSpacing(8);

    auto* toggle_btn = new QPushButton(hdr);
    toggle_btn->setCursor(Qt::PointingHandCursor);
    toggle_btn->setStyleSheet(
        "QPushButton { background: transparent; border: none; color: #f4e4d0; "
        "font-family: monospace; font-size: 12px; font-weight: bold; text-align: left; "
        "padding: 2px 4px; }"
        "QPushButton:hover { color: #f6d37b; }");
    hdr_lay->addWidget(toggle_btn, 1);

    if (file.added > 0) {
      auto* add_pill = new QLabel(QStringLiteral("+%1").arg(file.added), hdr);
      add_pill->setStyleSheet(
          "QLabel { background: #143225; color: #8af0bd; border: 1px solid #2e6b50; "
          "border-radius: 6px; padding: 1px 6px; font-family: monospace; font-size: 11px; "
          "font-weight: bold; }");
      hdr_lay->addWidget(add_pill);
    }
    if (file.removed > 0) {
      auto* rem_pill = new QLabel(QStringLiteral("-%1").arg(file.removed), hdr);
      rem_pill->setStyleSheet(
          "QLabel { background: #38181b; color: #f59da4; border: 1px solid #75343b; "
          "border-radius: 6px; padding: 1px 6px; font-family: monospace; font-size: 11px; "
          "font-weight: bold; }");
      hdr_lay->addWidget(rem_pill);
    }

    const int first_line = file.first_open_source_line();
    auto* open_file_btn = new QPushButton(QStringLiteral("Open Source"), hdr);
    open_file_btn->setCursor(Qt::PointingHandCursor);
    open_file_btn->setToolTip(
        QStringLiteral("Open read-only source preview for %1 at line %2")
            .arg(file_path, QString::number(first_line)));
    open_file_btn->setStyleSheet(
        "QPushButton { background: #1b2830; color: #9cd9f0; border: 1px solid #3c6578; "
        "border-radius: 6px; padding: 2px 8px; font-size: 11px; font-weight: bold; }"
        "QPushButton:hover { background: #243844; border-color: #6bc6e8; }");
    connect(open_file_btn, &QPushButton::clicked, this, [this, file_path, first_line]() {
      emit open_source_requested(file_path, first_line);
    });
    hdr_lay->addWidget(open_file_btn);
    clay->addWidget(hdr);

    // Collapsible file body holding unified hunks.
    auto* body = new QWidget(card);
    body->setStyleSheet("QWidget { background: #160f0c; border: none; }");
    auto* body_lay = new QVBoxLayout(body);
    body_lay->setContentsMargins(0, 0, 0, 4);
    body_lay->setSpacing(4);

    if (file.truncated) {
      auto* ftrunc = new QLabel(
          QStringLiteral("File diff truncated by server size cap."), body);
      ftrunc->setStyleSheet(
          "QLabel { background: #2c2010; color: #f7cf86; padding: 4px 10px; font-size: 11px; }");
      body_lay->addWidget(ftrunc);
    }

    for (const auto& hunk : file.hunks) {
      const int hunk_line = hunk.open_source_line();

      auto* hunk_bar = new QWidget(body);
      hunk_bar->setStyleSheet(
          "QWidget { background: #1f1b2b; border-top: 1px solid #352b47; "
          "border-bottom: 1px solid #352b47; }");
      auto* hbl = new QHBoxLayout(hunk_bar);
      hbl->setContentsMargins(10, 4, 10, 4);
      hbl->setSpacing(8);

      auto* hunk_lbl = new QLabel(QString::fromStdString(hunk.header), hunk_bar);
      hunk_lbl->setWordWrap(true);
      hunk_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
      hunk_lbl->setStyleSheet(
          "QLabel { background: transparent; border: none; color: #b9a7f5; "
          "font-family: monospace; font-size: 11px; }");
      hbl->addWidget(hunk_lbl, 1);

      auto* hunk_open_btn =
          new QPushButton(QStringLiteral("Open Source :%1").arg(hunk_line), hunk_bar);
      hunk_open_btn->setCursor(Qt::PointingHandCursor);
      hunk_open_btn->setToolTip(
          QStringLiteral("Open read-only source preview at new line %1 of %2")
              .arg(hunk_line)
              .arg(file_path));
      hunk_open_btn->setStyleSheet(
          "QPushButton { background: #231e33; color: #cbbdff; border: 1px solid #594b82; "
          "border-radius: 5px; padding: 1px 7px; font-family: monospace; font-size: 10px; "
          "font-weight: bold; }"
          "QPushButton:hover { background: #312a47; border-color: #9e87e8; }");
      connect(hunk_open_btn, &QPushButton::clicked, this, [this, file_path, hunk_line]() {
        emit open_source_requested(file_path, hunk_line);
      });
      hbl->addWidget(hunk_open_btn);
      body_lay->addWidget(hunk_bar);

      auto* diff_view = new QTextBrowser(body);
      diff_view->setReadOnly(true);
      diff_view->setOpenLinks(false);
      diff_view->setOpenExternalLinks(false);
      diff_view->setFrameShape(QFrame::NoFrame);
      diff_view->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
      diff_view->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
      diff_view->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
      diff_view->setStyleSheet(
          "QTextBrowser { background: #160f0c; color: #dfd0bf; border: none; padding: 0px; }");
      diff_view->setHtml(build_hunk_html(hunk));

      // Size vertically to fit all hunk lines cleanly without nested scrollbars.
      diff_view->document()->setTextWidth(860.0);
      const int doc_h = static_cast<int>(std::ceil(diff_view->document()->size().height()));
      const int min_h = std::max(32, static_cast<int>(hunk.lines.size()) * 19 + 8);
      diff_view->setFixedHeight(std::max(min_h, doc_h + 6));

      connect(diff_view, &QTextBrowser::anchorClicked, this, [this, file_path](const QUrl& url) {
        const QString s = url.toString();
        if (s.startsWith(QStringLiteral("open:"))) {
          bool ok = false;
          const int ln = s.mid(5).toInt(&ok);
          if (ok && ln > 0) {
            emit open_source_requested(file_path, ln);
          }
        }
      });
      body_lay->addWidget(diff_view);
    }

    clay->addWidget(body);
    cards_layout_->addWidget(card);

    FileCardWidgets entry;
    entry.toggle_btn = toggle_btn;
    entry.body_widget = body;
    entry.collapsed = start_collapsed;
    entry.path = file_path;
    entry.added = file.added;
    entry.removed = file.removed;
    entry.hunk_count = static_cast<int>(file.hunks.size());
    file_cards_.push_back(entry);

    connect(toggle_btn, &QPushButton::clicked, this, [this, idx]() {
      if (idx < file_cards_.size()) {
        set_file_collapsed(idx, !file_cards_[idx].collapsed);
      }
    });
    sync_file_card_visual(idx);
  }

  cards_layout_->addStretch(1);
}

void AtlasCommitDiffDialog::sync_file_card_visual(size_t index) {
  if (index >= file_cards_.size()) return;
  auto& fc = file_cards_[index];
  if (fc.body_widget) {
    fc.body_widget->setVisible(!fc.collapsed);
  }
  if (fc.toggle_btn) {
    const QString chevron = fc.collapsed ? QStringLiteral("▸") : QStringLiteral("▾");
    const QString hint =
        fc.collapsed
            ? QStringLiteral("  (%1 hunk%2 · click to expand)")
                  .arg(fc.hunk_count)
                  .arg(fc.hunk_count == 1 ? QString() : QStringLiteral("s"))
            : QStringLiteral("  (%1 hunk%2)")
                  .arg(fc.hunk_count)
                  .arg(fc.hunk_count == 1 ? QString() : QStringLiteral("s"));
    fc.toggle_btn->setText(QStringLiteral("%1 %2%3").arg(chevron, fc.path, hint));
  }
}

void AtlasCommitDiffDialog::set_file_collapsed(size_t index, bool collapsed) {
  if (index >= file_cards_.size()) return;
  file_cards_[index].collapsed = collapsed;
  sync_file_card_visual(index);
}

bool AtlasCommitDiffDialog::is_file_collapsed(size_t index) const {
  if (index >= file_cards_.size()) return false;
  return file_cards_[index].collapsed;
}

void AtlasCommitDiffDialog::expand_all_files() {
  for (size_t i = 0; i < file_cards_.size(); ++i) {
    set_file_collapsed(i, false);
  }
}

void AtlasCommitDiffDialog::collapse_all_files() {
  for (size_t i = 0; i < file_cards_.size(); ++i) {
    set_file_collapsed(i, true);
  }
}

void AtlasCommitDiffDialog::copy_sha_to_clipboard() {
  const QString sha =
      !payload_.commit.empty() ? QString::fromStdString(payload_.commit) : commit_sha_;
  if (sha.isEmpty()) return;
  last_copied_sha_ = sha;
  if (auto* cb = QApplication::clipboard()) {
    cb->setText(sha);
  }
  emit commit_hash_copied(sha);
}

}  // namespace rp::dashboard::atlas_shell
