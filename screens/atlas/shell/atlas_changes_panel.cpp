#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"

#include <QApplication>
#include <QClipboard>
#include <QDate>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QVBoxLayout>

#include <algorithm>
#include <array>
#include <utility>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

constexpr const char* kScreenId = "atlas";
constexpr const char* kSinceFilterKey = "changes_since";
constexpr const char* kDefaultSince = "HEAD~20";

constexpr std::array<const char*, 4> kDateWindowFallbacks = {
    "HEAD~200",
    "HEAD~50",
    "HEAD~10",
    "HEAD~1",
};

QString preset_btn_style() {
  return QStringLiteral(
      "QPushButton { background: #261a14; color: #d8c6b2; border: 1px solid #4e3729; "
      "border-radius: 9px; padding: 2px 7px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { background: #36241b; color: #f6d37b; border-color: #e5b254; }");
}

QString entity_chip_style(const std::string& kind) {
  if (kind == "character") {
    return QStringLiteral(
        "QPushButton { background: #2c1e2f; color: #f0b8ff; border: 1px solid #764c8a; "
        "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: bold; }"
        "QPushButton:hover { background: #3f2a44; border-color: #e5b254; }");
  }
  if (kind == "building") {
    return QStringLiteral(
        "QPushButton { background: #193136; color: #9ce6f5; border: 1px solid #3f8291; "
        "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: bold; }"
        "QPushButton:hover { background: #23454d; border-color: #e5b254; }");
  }
  if (kind == "faction") {
    return QStringLiteral(
        "QPushButton { background: #26291a; color: #d9e89b; border: 1px solid #6b7a34; "
        "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: bold; }"
        "QPushButton:hover { background: #373c24; border-color: #e5b254; }");
  }
  // Default: region
  return QStringLiteral(
      "QPushButton { background: #262038; color: #d2c4ff; border: 1px solid #625096; "
      "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { background: #352c4f; border-color: #e5b254; }");
}

}  // namespace

AtlasChangesPanel::AtlasChangesPanel(QWidget* parent) : QWidget(parent) {
  build_ui();
  restore_persisted_filter();
}

void AtlasChangesPanel::set_api_client(rp::dashboard::ApiClient* api) { api_ = api; }

void AtlasChangesPanel::set_entity_display_resolver(
    std::function<QString(const QString& kind, const QString& id)> resolver) {
  entity_resolver_ = std::move(resolver);
}

void AtlasChangesPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(6);

  // Shared ScreenStatusStrip for Loading / Empty / Error / Retry.
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { refresh(); });
  root->addWidget(status_strip_);

  // Filter card: revision/date input + quick presets + feed summary.
  auto* filter_card = new QFrame(this);
  filter_card->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 8px; }");
  auto* flay = new QVBoxLayout(filter_card);
  flay->setContentsMargins(8, 7, 8, 7);
  flay->setSpacing(6);

  auto* input_row = new QHBoxLayout();
  input_row->setSpacing(5);
  auto* since_lbl = new QLabel(QStringLiteral("Since:"), filter_card);
  since_lbl->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #d8c6b2; font-weight: bold; "
      "font-size: 11px; }");
  input_row->addWidget(since_lbl);

  since_edit_ = new QLineEdit(filter_card);
  since_edit_->setPlaceholderText(QStringLiteral("HEAD~20 or YYYY-MM-DD"));
  since_edit_->setToolTip(QStringLiteral(
      "Enter a git revision (e.g. HEAD~20, commit SHA) or an ISO date (YYYY-MM-DD)"));
  since_edit_->setStyleSheet(
      "QLineEdit { background: #120c09; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 3px 7px; font-family: monospace; font-size: 11px; }");
  connect(since_edit_, &QLineEdit::returnPressed, this, [this]() { refresh(); });
  input_row->addWidget(since_edit_, 1);

  refresh_btn_ = new QPushButton(QStringLiteral("Go"), filter_card);
  refresh_btn_->setCursor(Qt::PointingHandCursor);
  refresh_btn_->setStyleSheet(
      "QPushButton { background: #3a2b12; color: #f6d37b; border: 1px solid #e5b254; "
      "border-radius: 6px; padding: 3px 10px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { background: #4d3917; }");
  connect(refresh_btn_, &QPushButton::clicked, this, [this]() { refresh(); });
  input_row->addWidget(refresh_btn_);
  flay->addLayout(input_row);

  auto* preset_row = new QHBoxLayout();
  preset_row->setSpacing(4);
  auto add_preset = [&](const QString& label, const QString& tip, auto&& value_fn) {
    auto* btn = new QPushButton(label, filter_card);
    btn->setCursor(Qt::PointingHandCursor);
    btn->setToolTip(tip);
    btn->setStyleSheet(preset_btn_style());
    connect(btn, &QPushButton::clicked, this,
            [this, fn = std::forward<decltype(value_fn)>(value_fn)]() {
              set_since_input(fn(), true);
            });
    preset_row->addWidget(btn);
  };
  add_preset(QStringLiteral("HEAD~5"), QStringLiteral("Last 5 commits"),
             []() { return QStringLiteral("HEAD~5"); });
  add_preset(QStringLiteral("HEAD~20"), QStringLiteral("Last 20 commits"),
             []() { return QStringLiteral("HEAD~20"); });
  add_preset(QStringLiteral("HEAD~50"), QStringLiteral("Last 50 commits"),
             []() { return QStringLiteral("HEAD~50"); });
  add_preset(QStringLiteral("Today"), QStringLiteral("Lore commits from today (YYYY-MM-DD)"),
             []() { return QDate::currentDate().toString(Qt::ISODate); });
  add_preset(QStringLiteral("7d"), QStringLiteral("Lore commits in the last 7 days"),
             []() { return QDate::currentDate().addDays(-7).toString(Qt::ISODate); });
  preset_row->addStretch(1);
  flay->addLayout(preset_row);

  summary_label_ = new QLabel(QStringLiteral("Ready · click Go or a preset to load lore history."),
                              filter_card);
  summary_label_->setWordWrap(true);
  summary_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  summary_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #9e8a78; font-size: 11px; }");
  flay->addWidget(summary_label_);

  // Active single-commit highlight indicator bar (#303).
  selected_commit_bar_ = new QWidget(filter_card);
  selected_commit_bar_->setStyleSheet(
      "QWidget { background: #162b25; border: 1px solid #48e0a8; border-radius: 6px; }");
  auto* sel_row = new QHBoxLayout(selected_commit_bar_);
  sel_row->setContentsMargins(7, 4, 7, 4);
  sel_row->setSpacing(6);
  selected_commit_label_ = new QLabel(selected_commit_bar_);
  selected_commit_label_->setWordWrap(true);
  selected_commit_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  selected_commit_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #9ff5d3; font-size: 11px; "
      "font-weight: bold; }");
  sel_row->addWidget(selected_commit_label_, 1);
  clear_commit_btn_ = new QPushButton(QStringLiteral("All commits"), selected_commit_bar_);
  clear_commit_btn_->setCursor(Qt::PointingHandCursor);
  clear_commit_btn_->setToolTip(
      QStringLiteral("Clear single-commit map filter and highlight all commits since ref"));
  clear_commit_btn_->setStyleSheet(
      "QPushButton { background: #1e3d34; color: #d8fff0; border: 1px solid #48e0a8; "
      "border-radius: 5px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #285246; }");
  connect(clear_commit_btn_, &QPushButton::clicked, this,
          &AtlasChangesPanel::clear_selected_commit);
  sel_row->addWidget(clear_commit_btn_);
  selected_commit_bar_->setVisible(false);
  flay->addWidget(selected_commit_bar_);

  root->addWidget(filter_card);

  // Scrollable list of commit cards (never clips horizontally).
  scroll_area_ = new QScrollArea(this);
  scroll_area_->setWidgetResizable(true);
  scroll_area_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll_area_->setStyleSheet(
      "QScrollArea { background: transparent; border: none; }");

  cards_host_ = new QWidget(scroll_area_);
  cards_host_->setMinimumWidth(0);
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(0, 0, 4, 8);
  cards_layout_->setSpacing(8);
  cards_layout_->addStretch(1);
  scroll_area_->setWidget(cards_host_);
  root->addWidget(scroll_area_, 1);
}

void AtlasChangesPanel::restore_persisted_filter() {
  restoring_ = true;
  const QString saved = rp::dashboard::common::LayoutStore::load_filter_string(
      kScreenId, kSinceFilterKey, QString::fromLatin1(kDefaultSince));
  if (since_edit_) {
    QSignalBlocker b(since_edit_);
    since_edit_->setText(saved.trimmed().isEmpty() ? QString::fromLatin1(kDefaultSince) : saved);
  }
  restoring_ = false;
}

void AtlasChangesPanel::set_since_input(const QString& value, bool trigger_fetch) {
  const QString cleaned = value.trimmed().isEmpty() ? QString::fromLatin1(kDefaultSince) : value.trimmed();
  if (since_edit_) {
    QSignalBlocker b(since_edit_);
    since_edit_->setText(cleaned);
  }
  if (!restoring_) {
    rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, kSinceFilterKey, cleaned);
  }
  if (trigger_fetch) refresh();
}

QString AtlasChangesPanel::since_input() const {
  return since_edit_ ? since_edit_->text().trimmed() : QString::fromLatin1(kDefaultSince);
}

void AtlasChangesPanel::reset_layout() {
  restoring_ = true;
  if (since_edit_) {
    QSignalBlocker b(since_edit_);
    since_edit_->setText(QString::fromLatin1(kDefaultSince));
  }
  restoring_ = false;
  rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, kSinceFilterKey,
                                                         QString::fromLatin1(kDefaultSince));
  clear_selected_commit();
}

QString AtlasChangesPanel::active_since_label() const {
  if (!active_date_cutoff_.trimmed().isEmpty()) return active_date_cutoff_.trimmed();
  const QString typed = since_input();
  if (!typed.isEmpty()) return typed;
  if (!last_feed_.since.empty()) return QString::fromStdString(last_feed_.since);
  return QString::fromLatin1(kDefaultSince);
}

void AtlasChangesPanel::set_selected_commit_sha(const QString& full_sha) {
  const QString cleaned = full_sha.trimmed();
  if (selected_commit_sha_ == cleaned) return;
  selected_commit_sha_ = cleaned;
  update_selected_commit_banner();
  rebuild_cards();
  emit commit_selected(selected_commit_sha_);
}

void AtlasChangesPanel::clear_selected_commit() {
  if (selected_commit_sha_.isEmpty()) return;
  selected_commit_sha_.clear();
  update_selected_commit_banner();
  rebuild_cards();
  emit commit_selected(QString());
}

void AtlasChangesPanel::update_selected_commit_banner() {
  if (!selected_commit_bar_ || !selected_commit_label_) return;
  if (selected_commit_sha_.isEmpty()) {
    selected_commit_bar_->setVisible(false);
    return;
  }
  const QString short_sha =
      QString::fromStdString(format_short_sha(selected_commit_sha_.toStdString()));
  selected_commit_label_->setText(
      QStringLiteral("Map highlight: commit %1 only").arg(short_sha));
  selected_commit_bar_->setVisible(true);
}

void AtlasChangesPanel::ensure_loaded() {
  if (!loaded_once_) refresh();
}

void AtlasChangesPanel::refresh() {
  const QString raw = since_input();
  const QString effective = raw.isEmpty() ? QString::fromLatin1(kDefaultSince) : raw;
  if (since_edit_ && raw.isEmpty()) {
    QSignalBlocker b(since_edit_);
    since_edit_->setText(effective);
  }
  if (!restoring_) {
    rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, kSinceFilterKey, effective);
  }

  active_plan_ = build_since_query_plan(effective.toStdString(), kDateWindowFallbacks[0]);

  if (!api_) {
    status_strip_->set_error(
        QStringLiteral("Control API client not attached; cannot fetch /lore/changes."));
    summary_label_->setText(QStringLiteral("Offline — control API not attached."));
    emit feed_load_completed(false);
    return;
  }

  loaded_once_ = true;
  status_strip_->set_loading(
      QStringLiteral("Loading lore changes since %1…").arg(QString::fromStdString(active_plan_.raw_input)));
  fetch_with_plan(active_plan_, 0);
}

void AtlasChangesPanel::fetch_with_plan(const SinceQueryPlan& plan, int fallback_step) {
  if (!api_) return;
  const uint64_t gen = ++fetch_generation_;
  const QString route = QString::fromStdString(plan.route);

  api_->get_json(route, [this, gen, plan, fallback_step](const rp::dashboard::ApiResponse& resp) {
    if (gen != fetch_generation_) return;

    // On tiny/shallow repos, HEAD~200 may return HTTP 400; step down automatically
    // when filtering by an ISO calendar date.
    if (plan.kind == SinceQueryKind::IsoDate && resp.status == 400 &&
        fallback_step + 1 < static_cast<int>(kDateWindowFallbacks.size())) {
      const int next_step = fallback_step + 1;
      const SinceQueryPlan next_plan =
          build_since_query_plan(plan.raw_input, kDateWindowFallbacks[static_cast<size_t>(next_step)]);
      active_plan_ = next_plan;
      fetch_with_plan(next_plan, next_step);
      return;
    }

    if (!resp.ok || resp.status >= 400) {
      const std::string body(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
      const std::string msg =
          format_changes_fetch_error(resp.status, resp.error.toStdString(), body, plan.raw_input);
      displayed_changes_.clear();
      raw_feed_json_.clear();
      selected_commit_sha_.clear();
      update_selected_commit_banner();
      rebuild_cards();
      status_strip_->set_error(QString::fromStdString(msg));
      summary_label_->setText(
          resp.status == 400
              ? QStringLiteral("Invalid revision — enter a valid git ref or YYYY-MM-DD date, or pick a preset.")
              : QStringLiteral("Control server unavailable — start the server and click Retry."));
      emit feed_changed();
      emit feed_load_completed(false);
      return;
    }

    const std::string body(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
    std::string parse_err;
    if (!load_recent_changes_json(body, QString::fromStdString(plan.date_cutoff), &parse_err)) {
      status_strip_->set_error(
          QStringLiteral("Invalid /lore/changes payload: %1").arg(QString::fromStdString(parse_err)));
      summary_label_->setText(QStringLiteral("Invalid response from /lore/changes."));
      emit feed_load_completed(false);
      return;
    }

    emit feed_load_completed(true);
  });
}

bool AtlasChangesPanel::load_recent_changes_json(const std::string& json_text,
                                                 const QString& date_cutoff,
                                                 std::string* error_out) {
  LoreRecentChangesFeed parsed;
  if (!parse_lore_recent_changes_json(json_text, parsed, error_out)) {
    return false;
  }
  loaded_once_ = true;
  last_feed_ = std::move(parsed);
  raw_feed_json_ = json_text;
  active_date_cutoff_ = date_cutoff.trimmed();

  const std::string cutoff = active_date_cutoff_.toStdString();
  if (!cutoff.empty()) {
    displayed_changes_ = filter_changes_since_date(last_feed_.changes, cutoff);
  } else {
    displayed_changes_ = last_feed_.changes;
  }

  // Clear stale commit selection if the newly loaded window no longer contains it.
  if (!selected_commit_sha_.isEmpty()) {
    const std::string want = selected_commit_sha_.toStdString();
    const bool still_present = std::any_of(
        displayed_changes_.begin(), displayed_changes_.end(),
        [&](const LoreChangeEntry& e) { return e.commit == want; });
    if (!still_present) {
      selected_commit_sha_.clear();
    }
  }
  update_selected_commit_banner();

  const QString head_short = QString::fromStdString(format_short_sha(last_feed_.head));
  const QString filter_desc =
      !cutoff.empty()
          ? QStringLiteral("since %1 (window %2)")
                .arg(QString::fromStdString(cutoff),
                     QString::fromStdString(last_feed_.since.empty() ? active_plan_.request_since
                                                                     : last_feed_.since))
          : QStringLiteral("since %1")
                .arg(QString::fromStdString(last_feed_.since.empty() ? active_plan_.raw_input
                                                                     : last_feed_.since));

  if (displayed_changes_.empty()) {
    status_strip_->set_empty(
        QStringLiteral("No lore changes %1").arg(filter_desc),
        QStringLiteral("Try an earlier revision (e.g. HEAD~50) or date, or click Reload after committing lore edits."));
    summary_label_->setText(
        QStringLiteral("0 lore commits · %1 · HEAD %2").arg(filter_desc, head_short));
  } else {
    status_strip_->clear();
    summary_label_->setText(
        QStringLiteral("%1 lore commit%2 · %3 · HEAD %4")
            .arg(displayed_changes_.size())
            .arg(displayed_changes_.size() == 1 ? QString() : QStringLiteral("s"))
            .arg(filter_desc, head_short));
  }

  rebuild_cards();
  emit feed_changed();
  return true;
}

void AtlasChangesPanel::simulate_error(int http_status, const QString& message) {
  ++fetch_generation_;
  const std::string msg =
      format_changes_fetch_error(http_status, message.toStdString(), "", since_input().toStdString());
  status_strip_->set_error(QString::fromStdString(msg));
  summary_label_->setText(QStringLiteral("Could not load lore changes."));
}

QString AtlasChangesPanel::feed_summary() const {
  return summary_label_ ? summary_label_->text() : QString();
}

void AtlasChangesPanel::clear_cards() {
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

void AtlasChangesPanel::copy_sha_to_clipboard(const QString& full_sha) {
  if (full_sha.isEmpty()) return;
  last_copied_sha_ = full_sha;
  if (auto* cb = QApplication::clipboard()) {
    cb->setText(full_sha);
  }
  emit commit_hash_copied(full_sha);
}

QString AtlasChangesPanel::display_label_for_entity(const LoreChangedEntityRef& ref) const {
  const QString qkind = QString::fromStdString(ref.kind);
  const QString qid = QString::fromStdString(ref.id);
  if (entity_resolver_) {
    const QString resolved = entity_resolver_(qkind, qid);
    if (!resolved.isEmpty()) return resolved;
  }
  return qid;
}

void AtlasChangesPanel::rebuild_cards() {
  clear_cards();
  if (!cards_layout_) return;

  for (const auto& entry : displayed_changes_) {
    const QString full_sha = QString::fromStdString(entry.commit);
    const bool is_selected_commit =
        !selected_commit_sha_.isEmpty() && full_sha == selected_commit_sha_;

    auto* card = new QFrame(cards_host_);
    card->setStyleSheet(
        is_selected_commit
            ? QStringLiteral(
                  "QFrame { background: #192924; border: 1.5px solid #48e0a8; border-radius: 8px; }")
            : QStringLiteral(
                  "QFrame { background: #221712; border: 1px solid #4d3627; border-radius: 8px; }"));
    auto* clay = new QVBoxLayout(card);
    clay->setContentsMargins(10, 8, 10, 8);
    clay->setSpacing(5);

    // Row 1: clickable short SHA pill + date + author + "Highlight on map" toggle (#303).
    auto* meta_row = new QHBoxLayout();
    meta_row->setSpacing(6);

    const QString short_sha = QString::fromStdString(format_short_sha(entry.commit));
    auto* sha_btn = new QPushButton(short_sha, card);
    sha_btn->setCursor(Qt::PointingHandCursor);
    sha_btn->setToolTip(
        full_sha.isEmpty()
            ? QStringLiteral("Commit SHA unavailable")
            : QStringLiteral("Click to copy full commit SHA: %1").arg(full_sha));
    sha_btn->setStyleSheet(
        "QPushButton { background: #16100d; color: #5ac6e4; border: 1px solid #3c5864; "
        "border-radius: 6px; padding: 1px 6px; font-family: monospace; font-size: 11px; "
        "font-weight: bold; }"
        "QPushButton:hover { background: #1f2b31; border-color: #5ac6e4; }");
    connect(sha_btn, &QPushButton::clicked, this, [this, full_sha]() {
      copy_sha_to_clipboard(full_sha);
    });
    meta_row->addWidget(sha_btn);

    const QString date_str = QString::fromStdString(format_commit_date_short(entry.date));
    const QString author_str =
        entry.author.empty() ? QStringLiteral("?") : QString::fromStdString(entry.author);
    auto* meta_lbl = new QLabel(QStringLiteral("%1 · %2").arg(date_str, author_str), card);
    meta_lbl->setWordWrap(true);
    meta_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    meta_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #b8a391; font-size: 11px; }");
    meta_row->addWidget(meta_lbl, 1);

    if (!full_sha.isEmpty()) {
      auto* map_btn = new QPushButton(
          is_selected_commit ? QStringLiteral("On Map ✓") : QStringLiteral("Map"), card);
      map_btn->setCursor(Qt::PointingHandCursor);
      map_btn->setToolTip(
          is_selected_commit
              ? QStringLiteral("Click to clear single-commit filter and show all commits since ref")
              : QStringLiteral("Highlight only this commit's pins and buildings on the map (#303)"));
      map_btn->setStyleSheet(
          is_selected_commit
              ? QStringLiteral(
                    "QPushButton { background: #1f4d3e; color: #d8fff0; border: 1px solid #48e0a8; "
                    "border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
                    "QPushButton:hover { background: #296350; }")
              : QStringLiteral(
                    "QPushButton { background: #261a14; color: #a8e8ce; border: 1px solid #3c6958; "
                    "border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
                    "QPushButton:hover { background: #1c362d; border-color: #48e0a8; }"));
      connect(map_btn, &QPushButton::clicked, this, [this, full_sha, is_selected_commit]() {
        if (is_selected_commit) {
          clear_selected_commit();
        } else {
          set_selected_commit_sha(full_sha);
        }
      });
      meta_row->addWidget(map_btn);
    }

    clay->addLayout(meta_row);

    // Row 2: commit subject.
    auto* subj_lbl = new QLabel(
        entry.subject.empty() ? QStringLiteral("?") : QString::fromStdString(entry.subject), card);
    subj_lbl->setWordWrap(true);
    subj_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    subj_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #f2e6d6; font-weight: bold; "
        "font-size: 12px; }");
    clay->addWidget(subj_lbl);

    // Row 3: clickable affected-entity chips (grouped cleanly so nothing clips horizontally).
    if (!entry.entities.empty()) {
      constexpr size_t kMaxChips = 6;
      constexpr size_t kPerRow = 2;
      const size_t show_count = std::min(entry.entities.size(), kMaxChips);
      for (size_t i = 0; i < show_count; i += kPerRow) {
        auto* chip_row = new QHBoxLayout();
        chip_row->setSpacing(5);
        for (size_t j = i; j < std::min(i + kPerRow, show_count); ++j) {
          const auto& ref = entry.entities[j];
          const QString kind_q = QString::fromStdString(ref.kind);
          const QString id_q = QString::fromStdString(ref.id);
          const QString label = display_label_for_entity(ref);
          auto* chip = new QPushButton(label, card);
          chip->setCursor(Qt::PointingHandCursor);
          chip->setToolTip(QStringLiteral("Jump to %1: %2").arg(kind_q, id_q));
          chip->setStyleSheet(entity_chip_style(ref.kind));
          connect(chip, &QPushButton::clicked, this,
                  [this, kind_q, id_q]() { emit entity_selected(kind_q, id_q); });
          chip_row->addWidget(chip);
        }
        chip_row->addStretch(1);
        clay->addLayout(chip_row);
      }
      if (entry.entities.size() > kMaxChips) {
        const size_t extra = entry.entities.size() - kMaxChips;
        QStringList rest_names;
        for (size_t i = kMaxChips; i < entry.entities.size(); ++i) {
          rest_names << display_label_for_entity(entry.entities[i]);
        }
        auto* more_lbl =
            new QLabel(QStringLiteral("+%1 more entities (%2)")
                           .arg(extra)
                           .arg(rest_names.mid(0, 4).join(QStringLiteral(", ")) +
                                (rest_names.size() > 4 ? QStringLiteral(", …") : QString())),
                       card);
        more_lbl->setWordWrap(true);
        more_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        more_lbl->setToolTip(rest_names.join(QStringLiteral(", ")));
        more_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #9e8a78; font-size: 10px; }");
        clay->addWidget(more_lbl);
      }
    }

    // Row 4: touched lore files.
    if (!entry.files.empty()) {
      QStringList files_q;
      for (const auto& f : entry.files) files_q << QString::fromStdString(f);
      auto* files_lbl = new QLabel(files_q.join(QStringLiteral(" · ")), card);
      files_lbl->setWordWrap(true);
      files_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
      files_lbl->setStyleSheet(
          "QLabel { background: transparent; border: none; color: #8c7868; "
          "font-family: monospace; font-size: 10px; }");
      clay->addWidget(files_lbl);
    }

    cards_layout_->addWidget(card);
  }

  cards_layout_->addStretch(1);
}

}  // namespace rp::dashboard::atlas_shell
