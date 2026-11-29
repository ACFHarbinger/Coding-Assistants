#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"

#include <QApplication>
#include <QClipboard>
#include <QComboBox>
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
constexpr const char* kShowEntitylessKey = "changes_show_entityless";
constexpr const char* kEntityIdKey = "changes_entity_id";
constexpr const char* kEntityKindKey = "changes_entity_kind";
constexpr const char* kAuthorKey = "changes_author";
constexpr const char* kFileCategoryKey = "changes_file_category";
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

QString filter_pill_style() {
  return QStringLiteral(
      "QPushButton { background: #241913; color: #cbb6a2; border: 1px solid #4c3528; "
      "border-radius: 9px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #34231a; color: #f6d37b; border-color: #c89b44; }"
      "QPushButton:checked { background: #3a2b12; color: #f6d37b; border-color: #e5b254; }");
}

QString entityless_toggle_style() {
  return QStringLiteral(
      "QPushButton { background: #221712; color: #a7927e; border: 1px solid #463226; "
      "border-radius: 9px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #312119; color: #f0decb; border-color: #8f6b4b; }"
      "QPushButton:checked { background: #332515; color: #f7c97e; border-color: #d99b43; }");
}

QString elide_chip_text(const QString& text, int max_chars = 22) {
  if (text.size() <= max_chars) return text;
  return text.left(max_chars - 1) + QStringLiteral("…");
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
  refresh_entity_chip_row();
}

void AtlasChangesPanel::set_current_selection(const QString& kind,
                                              const QString& id,
                                              const QString& display_label) {
  const QString k = kind.trimmed();
  const QString i = id.trimmed();
  const QString lbl = display_label.trimmed().isEmpty() ? i : display_label.trimmed();
  if (current_selection_kind_ == k && current_selection_id_ == i &&
      current_selection_label_ == lbl) {
    return;
  }
  current_selection_kind_ = k;
  current_selection_id_ = i;
  current_selection_label_ = lbl;
  refresh_entity_chip_row();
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

  // Row 3: File category filter pills (#308).
  auto* file_row = new QHBoxLayout();
  file_row->setSpacing(4);
  auto make_file_pill = [&](const QString& label, const QString& tip, ChangeFileCategory cat) {
    auto* btn = new QPushButton(label, filter_card);
    btn->setCheckable(true);
    btn->setCursor(Qt::PointingHandCursor);
    btn->setToolTip(tip);
    btn->setStyleSheet(filter_pill_style());
    connect(btn, &QPushButton::clicked, this, [this, cat]() { set_file_category_filter(cat); });
    file_row->addWidget(btn);
    return btn;
  };
  file_all_btn_ = make_file_pill(QStringLiteral("All"),
                                 QStringLiteral("Show commits touching any lore file"),
                                 ChangeFileCategory::All);
  file_bible_btn_ = make_file_pill(QStringLiteral("Lore bible"),
                                   QStringLiteral("Show commits touching docs/design/bibles/*"),
                                   ChangeFileCategory::LoreBible);
  file_briefs_btn_ = make_file_pill(QStringLiteral("Briefs"),
                                    QStringLiteral("Show commits touching docs/design/characters/*"),
                                    ChangeFileCategory::Briefs);
  file_wmap_btn_ = make_file_pill(QStringLiteral("world_map.json"),
                                  QStringLiteral("Show commits touching game/data/world_map/world_map.json"),
                                  ChangeFileCategory::WorldMap);
  file_row->addStretch(1);
  flay->addLayout(file_row);

  // Row 4: Author dropdown + entity-less commit toggle (#308).
  auto* author_row = new QHBoxLayout();
  author_row->setSpacing(5);
  auto* author_lbl = new QLabel(QStringLiteral("Author:"), filter_card);
  author_lbl->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #b8a391; font-size: 11px; "
      "font-weight: bold; }");
  author_row->addWidget(author_lbl);

  author_combo_ = new QComboBox(filter_card);
  author_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  author_combo_->setMinimumContentsLength(8);
  author_combo_->setToolTip(QStringLiteral("Filter lore commits by git commit author"));
  author_combo_->setStyleSheet(
      "QComboBox { background: #120c09; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px 6px; font-size: 11px; }"
      "QComboBox::drop-down { border: none; width: 18px; }"
      "QComboBox QAbstractItemView { background: #1c130f; color: #f2e6d6; "
      "selection-background-color: #3a2b12; selection-color: #f6d37b; }");
  author_combo_->addItem(QStringLiteral("All authors"), QString());
  connect(author_combo_, &QComboBox::currentIndexChanged, this, [this](int idx) {
    if (restoring_ || !author_combo_) return;
    set_author_filter(idx >= 0 ? author_combo_->itemData(idx).toString() : QString());
  });
  author_row->addWidget(author_combo_, 1);

  show_entityless_btn_ = new QPushButton(QStringLiteral("Entity-less"), filter_card);
  show_entityless_btn_->setCheckable(true);
  show_entityless_btn_->setChecked(false);
  show_entityless_btn_->setCursor(Qt::PointingHandCursor);
  show_entityless_btn_->setToolTip(QStringLiteral(
      "Show commits with no touched lore entities (e.g. merge commits). Hidden by default."));
  show_entityless_btn_->setStyleSheet(entityless_toggle_style());
  connect(show_entityless_btn_, &QPushButton::toggled, this, [this](bool checked) {
    if (restoring_) return;
    set_show_entityless(checked);
  });
  author_row->addWidget(show_entityless_btn_);
  flay->addLayout(author_row);

  // Row 5: Entity filter chip (from current Atlas selection) + Clear filters (#308).
  entity_filter_bar_ = new QWidget(filter_card);
  entity_filter_bar_->setStyleSheet("QWidget { background: transparent; border: none; }");
  auto* ent_row = new QHBoxLayout(entity_filter_bar_);
  ent_row->setContentsMargins(0, 0, 0, 0);
  ent_row->setSpacing(5);

  active_entity_chip_ = new QPushButton(entity_filter_bar_);
  active_entity_chip_->setCursor(Qt::PointingHandCursor);
  active_entity_chip_->setVisible(false);
  connect(active_entity_chip_, &QPushButton::clicked, this,
          &AtlasChangesPanel::clear_entity_filter);
  ent_row->addWidget(active_entity_chip_);

  selection_entity_chip_ = new QPushButton(entity_filter_bar_);
  selection_entity_chip_->setCursor(Qt::PointingHandCursor);
  selection_entity_chip_->setVisible(false);
  connect(selection_entity_chip_, &QPushButton::clicked, this, [this]() {
    if (!current_selection_id_.isEmpty()) {
      set_entity_filter(current_selection_kind_, current_selection_id_);
    }
  });
  ent_row->addWidget(selection_entity_chip_);

  entity_hint_label_ =
      new QLabel(QStringLiteral("Select a pin, building, or character to filter by entity."),
                 entity_filter_bar_);
  entity_hint_label_->setWordWrap(true);
  entity_hint_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  entity_hint_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #7e6c5c; font-size: 10px; }");
  ent_row->addWidget(entity_hint_label_, 1);

  ent_row->addStretch(1);

  clear_filters_btn_ = new QPushButton(QStringLiteral("Clear filters"), entity_filter_bar_);
  clear_filters_btn_->setCursor(Qt::PointingHandCursor);
  clear_filters_btn_->setToolTip(
      QStringLiteral("Clear entity, author, file, and entity-less filters"));
  clear_filters_btn_->setStyleSheet(
      "QPushButton { background: #2c1b16; color: #f4b4a8; border: 1px solid #6b3b32; "
      "border-radius: 8px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #3f241d; border-color: #e06a5c; }");
  clear_filters_btn_->setVisible(false);
  connect(clear_filters_btn_, &QPushButton::clicked, this,
          &AtlasChangesPanel::clear_all_filters);
  ent_row->addWidget(clear_filters_btn_);
  flay->addWidget(entity_filter_bar_);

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
  filter_opts_.show_entityless =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, kShowEntitylessKey, false);
  filter_opts_.entity_id = rp::dashboard::common::LayoutStore::load_filter_string(
                               kScreenId, kEntityIdKey, QString())
                               .trimmed()
                               .toStdString();
  filter_opts_.entity_kind = rp::dashboard::common::LayoutStore::load_filter_string(
                                 kScreenId, kEntityKindKey, QString())
                                 .trimmed()
                                 .toStdString();
  filter_opts_.author = rp::dashboard::common::LayoutStore::load_filter_string(
                            kScreenId, kAuthorKey, QString())
                            .trimmed()
                            .toStdString();
  filter_opts_.file_category = parse_change_file_category(
      rp::dashboard::common::LayoutStore::load_filter_string(kScreenId, kFileCategoryKey,
                                                             QStringLiteral("all"))
          .toStdString());
  refresh_filter_controls();
  refresh_author_combo();
  refresh_entity_chip_row();
  restoring_ = false;
}

void AtlasChangesPanel::save_persisted_filters() {
  if (restoring_) return;
  rp::dashboard::common::LayoutStore::save_filter_bool(
      kScreenId, kShowEntitylessKey, filter_opts_.show_entityless);
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kEntityIdKey, QString::fromStdString(filter_opts_.entity_id));
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kEntityKindKey, QString::fromStdString(filter_opts_.entity_kind));
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kAuthorKey, QString::fromStdString(filter_opts_.author));
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kFileCategoryKey,
      QString::fromStdString(change_file_category_id(filter_opts_.file_category)));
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

void AtlasChangesPanel::set_show_entityless(bool show) {
  if (filter_opts_.show_entityless == show) {
    refresh_filter_controls();
    return;
  }
  filter_opts_.show_entityless = show;
  save_persisted_filters();
  apply_filters_and_rebuild();
}

void AtlasChangesPanel::set_entity_filter(const QString& kind, const QString& id) {
  const std::string new_id = id.trimmed().toStdString();
  const std::string new_kind = new_id.empty() ? std::string() : kind.trimmed().toStdString();
  if (filter_opts_.entity_id == new_id && filter_opts_.entity_kind == new_kind) {
    refresh_entity_chip_row();
    return;
  }
  filter_opts_.entity_id = new_id;
  filter_opts_.entity_kind = new_kind;
  save_persisted_filters();
  apply_filters_and_rebuild();
}

void AtlasChangesPanel::clear_entity_filter() { set_entity_filter(QString(), QString()); }

void AtlasChangesPanel::set_author_filter(const QString& author) {
  const std::string cleaned = author.trimmed().toStdString();
  if (filter_opts_.author == cleaned) {
    refresh_author_combo();
    return;
  }
  filter_opts_.author = cleaned;
  save_persisted_filters();
  apply_filters_and_rebuild();
}

void AtlasChangesPanel::set_file_category_filter(ChangeFileCategory category) {
  if (filter_opts_.file_category == category) {
    refresh_filter_controls();
    return;
  }
  filter_opts_.file_category = category;
  save_persisted_filters();
  apply_filters_and_rebuild();
}

void AtlasChangesPanel::clear_all_filters() {
  filter_opts_ = ChangesFilterOptions{};
  save_persisted_filters();
  apply_filters_and_rebuild();
}

void AtlasChangesPanel::reset_layout() {
  restoring_ = true;
  if (since_edit_) {
    QSignalBlocker b(since_edit_);
    since_edit_->setText(QString::fromLatin1(kDefaultSince));
  }
  filter_opts_ = ChangesFilterOptions{};
  restoring_ = false;
  rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, kSinceFilterKey,
                                                         QString::fromLatin1(kDefaultSince));
  save_persisted_filters();
  selected_commit_sha_.clear();
  update_selected_commit_banner();
  apply_filters_and_rebuild();
}

QString AtlasChangesPanel::active_since_label() const {
  if (!active_date_cutoff_.trimmed().isEmpty()) return active_date_cutoff_.trimmed();
  const QString typed = since_input();
  if (!typed.isEmpty()) return typed;
  if (!last_feed_.since.empty()) return QString::fromStdString(last_feed_.since);
  return QString::fromLatin1(kDefaultSince);
}

QString AtlasChangesPanel::display_label_for_entity_filter() const {
  if (filter_opts_.entity_id.empty()) return {};
  const QString qid = QString::fromStdString(filter_opts_.entity_id);
  const QString qkind = QString::fromStdString(filter_opts_.entity_kind);
  if (entity_resolver_) {
    const QString resolved = entity_resolver_(qkind, qid);
    if (!resolved.isEmpty()) return resolved;
  }
  if (!current_selection_id_.isEmpty() &&
      current_selection_id_.compare(qid, Qt::CaseInsensitive) == 0 &&
      !current_selection_label_.isEmpty()) {
    return current_selection_label_;
  }
  return qid;
}

QString AtlasChangesPanel::active_highlight_label() const {
  const std::string since_lbl = active_since_label().toStdString();
  const std::string entity_lbl = display_label_for_entity_filter().toStdString();
  return QString::fromStdString(
      format_changes_highlight_label(since_lbl, filter_opts_, entity_lbl));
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
      last_feed_ = LoreRecentChangesFeed{};
      displayed_changes_.clear();
      raw_feed_json_.clear();
      filtered_feed_json_.clear();
      total_in_window_ = 0;
      entityless_in_window_ = 0;
      hidden_entityless_ = 0;
      selected_commit_sha_.clear();
      update_selected_commit_banner();
      refresh_filter_controls();
      refresh_author_combo();
      refresh_entity_chip_row();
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
  apply_filters_and_rebuild();
  return true;
}

void AtlasChangesPanel::apply_filters_and_rebuild() {
  refresh_filter_controls();
  refresh_author_combo();
  refresh_entity_chip_row();

  if (raw_feed_json_.empty()) {
    displayed_changes_.clear();
    filtered_feed_json_.clear();
    total_in_window_ = 0;
    entityless_in_window_ = 0;
    hidden_entityless_ = 0;
    rebuild_cards();
    emit feed_changed();
    return;
  }

  const std::string cutoff = active_date_cutoff_.toStdString();
  const ChangesFilterResult res = filter_lore_changes(last_feed_.changes, filter_opts_, cutoff);
  total_in_window_ = res.total_in_window;
  entityless_in_window_ = res.entityless_in_window;
  hidden_entityless_ = res.hidden_entityless;
  displayed_changes_ = res.entries;
  filtered_feed_json_ =
      serialize_changes_for_map_highlight_json(last_feed_, displayed_changes_, filter_opts_);

  // Refresh toggle label with live entity-less count in the active date window.
  refresh_filter_controls();

  // Clear stale commit selection if the newly filtered set no longer contains it.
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
  const QString hidden_note =
      hidden_entityless_ > 0
          ? QStringLiteral(" · %1 entity-less hidden").arg(hidden_entityless_)
          : QString();

  if (displayed_changes_.empty()) {
    if (total_in_window_ > 0) {
      status_strip_->set_empty(
          QStringLiteral("No commits match the active Changes filters (%1)").arg(filter_desc),
          QStringLiteral("Clear a filter, toggle 'Entity-less', or widen the Since range."));
    } else {
      status_strip_->set_empty(
          QStringLiteral("No lore changes %1").arg(filter_desc),
          QStringLiteral("Try an earlier revision (e.g. HEAD~50) or date, or click Reload after committing lore edits."));
    }
    summary_label_->setText(
        QStringLiteral("0 lore commits%1 · %2 · HEAD %3").arg(hidden_note, filter_desc, head_short));
  } else {
    status_strip_->clear();
    summary_label_->setText(
        QStringLiteral("%1 lore commit%2%3 · %4 · HEAD %5")
            .arg(displayed_changes_.size())
            .arg(displayed_changes_.size() == 1 ? QString() : QStringLiteral("s"))
            .arg(hidden_note, filter_desc, head_short));
  }

  rebuild_cards();
  emit feed_changed();
}

void AtlasChangesPanel::refresh_filter_controls() {
  auto sync_checked = [](QPushButton* btn, bool checked) {
    if (!btn) return;
    QSignalBlocker b(btn);
    btn->setChecked(checked);
  };
  sync_checked(file_all_btn_, filter_opts_.file_category == ChangeFileCategory::All);
  sync_checked(file_bible_btn_, filter_opts_.file_category == ChangeFileCategory::LoreBible);
  sync_checked(file_briefs_btn_, filter_opts_.file_category == ChangeFileCategory::Briefs);
  sync_checked(file_wmap_btn_, filter_opts_.file_category == ChangeFileCategory::WorldMap);

  if (show_entityless_btn_) {
    QSignalBlocker b(show_entityless_btn_);
    show_entityless_btn_->setChecked(filter_opts_.show_entityless);
    if (entityless_in_window_ > 0) {
      show_entityless_btn_->setText(
          QStringLiteral("Entity-less (%1)").arg(entityless_in_window_));
    } else {
      show_entityless_btn_->setText(QStringLiteral("Entity-less"));
    }
  }

  if (clear_filters_btn_) {
    const bool any_non_default =
        has_active_changes_filters(filter_opts_) || filter_opts_.show_entityless;
    clear_filters_btn_->setVisible(any_non_default);
  }
}

void AtlasChangesPanel::refresh_author_combo() {
  if (!author_combo_) return;
  QSignalBlocker b(author_combo_);

  const std::string cutoff = active_date_cutoff_.toStdString();
  const auto windowed = is_iso_date_string(cutoff)
                            ? filter_changes_since_date(last_feed_.changes, cutoff)
                            : last_feed_.changes;
  std::vector<std::string> authors = collect_distinct_authors(windowed);

  const QString active_author = QString::fromStdString(filter_opts_.author).trimmed();
  bool found_active = active_author.isEmpty();
  for (const auto& a : authors) {
    if (QString::fromStdString(a).compare(active_author, Qt::CaseInsensitive) == 0) {
      found_active = true;
      break;
    }
  }

  author_combo_->clear();
  author_combo_->addItem(QStringLiteral("All authors"), QString());
  int select_idx = 0;
  for (const auto& a : authors) {
    const QString qa = QString::fromStdString(a);
    author_combo_->addItem(qa, qa);
    if (!active_author.isEmpty() && qa.compare(active_author, Qt::CaseInsensitive) == 0) {
      select_idx = author_combo_->count() - 1;
    }
  }
  if (!found_active && !active_author.isEmpty()) {
    author_combo_->addItem(QStringLiteral("%1 (0 in window)").arg(active_author), active_author);
    select_idx = author_combo_->count() - 1;
  }
  author_combo_->setCurrentIndex(select_idx);
}

void AtlasChangesPanel::refresh_entity_chip_row() {
  if (!active_entity_chip_ || !selection_entity_chip_ || !entity_hint_label_) return;

  const bool has_active_entity = !filter_opts_.entity_id.empty();
  const QString active_id = QString::fromStdString(filter_opts_.entity_id);
  const QString active_kind = QString::fromStdString(filter_opts_.entity_kind);
  const QString active_name = display_label_for_entity_filter();

  if (has_active_entity) {
    active_entity_chip_->setText(
        QStringLiteral("Entity: %1 ×").arg(elide_chip_text(active_name, 18)));
    active_entity_chip_->setToolTip(
        QStringLiteral("Filtering commits touching %1 (%2). Click to clear.")
            .arg(active_name, active_kind.isEmpty() ? QStringLiteral("entity") : active_kind));
    active_entity_chip_->setStyleSheet(entity_chip_style(filter_opts_.entity_kind));
    active_entity_chip_->setVisible(true);
  } else {
    active_entity_chip_->setVisible(false);
  }

  const bool has_selection = !current_selection_id_.isEmpty();
  const bool selection_differs =
      has_selection &&
      (!has_active_entity ||
       current_selection_id_.compare(active_id, Qt::CaseInsensitive) != 0);

  if (selection_differs) {
    const QString sel_name =
        current_selection_label_.isEmpty() ? current_selection_id_ : current_selection_label_;
    selection_entity_chip_->setText(
        QStringLiteral("Filter: %1").arg(elide_chip_text(sel_name, has_active_entity ? 14 : 22)));
    selection_entity_chip_->setToolTip(
        QStringLiteral("Filter Changes & map highlights to commits touching %1 (%2)")
            .arg(sel_name, current_selection_kind_));
    selection_entity_chip_->setStyleSheet(
        entity_chip_style(current_selection_kind_.toStdString()));
    selection_entity_chip_->setVisible(true);
  } else {
    selection_entity_chip_->setVisible(false);
  }

  entity_hint_label_->setVisible(!has_active_entity && !selection_differs);
  if (clear_filters_btn_) {
    const bool any_non_default =
        has_active_changes_filters(filter_opts_) || filter_opts_.show_entityless;
    clear_filters_btn_->setVisible(any_non_default);
  }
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
    const QString date_iso = QString::fromStdString(entry.date);
    const QString raw_author = QString::fromStdString(entry.author);
    const QString raw_subject = QString::fromStdString(entry.subject);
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
      auto* diff_btn = new QPushButton(QStringLiteral("Diff"), card);
      diff_btn->setCursor(Qt::PointingHandCursor);
      diff_btn->setToolTip(
          QStringLiteral("Open read-only unified lore diff preview for %1 (#314)").arg(short_sha));
      diff_btn->setStyleSheet(
          "QPushButton { background: #261a14; color: #f4d896; border: 1px solid #6b522c; "
          "border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
          "QPushButton:hover { background: #3a2b12; border-color: #e5b254; }");
      connect(diff_btn, &QPushButton::clicked, this,
              [this, full_sha, date_iso, raw_author, raw_subject]() {
                emit commit_diff_requested(full_sha, date_iso, raw_author, raw_subject);
              });
      meta_row->addWidget(diff_btn);
    }

    if (!full_sha.isEmpty() && !is_entityless_change(entry)) {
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
    } else if (is_entityless_change(entry)) {
      auto* empty_badge = new QLabel(QStringLiteral("no lore entities"), card);
      empty_badge->setStyleSheet(
          "QLabel { background: #281e18; color: #9c8774; border: 1px solid #4a372a; "
          "border-radius: 6px; padding: 1px 6px; font-size: 10px; }");
      meta_row->addWidget(empty_badge);
    }

    clay->addLayout(meta_row);

    // Row 2: clickable commit subject (opens read-only lore diff preview #314).
    const QString subj_text =
        entry.subject.empty() ? QStringLiteral("?") : QString::fromStdString(entry.subject);
    auto* subj_lbl = new QLabel(card);
    subj_lbl->setWordWrap(true);
    subj_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    if (!full_sha.isEmpty()) {
      subj_lbl->setTextFormat(Qt::RichText);
      subj_lbl->setTextInteractionFlags(Qt::TextBrowserInteraction);
      subj_lbl->setOpenExternalLinks(false);
      subj_lbl->setCursor(Qt::PointingHandCursor);
      subj_lbl->setToolTip(
          QStringLiteral("Click to open read-only lore diff preview for %1 (#314)").arg(short_sha));
      subj_lbl->setText(
          QStringLiteral("<a href=\"diff\" style=\"color:#f2e6d6; text-decoration:none;\">%1</a>")
              .arg(subj_text.toHtmlEscaped()));
      connect(subj_lbl, &QLabel::linkActivated, this,
              [this, full_sha, date_iso, raw_author, raw_subject](const QString&) {
                emit commit_diff_requested(full_sha, date_iso, raw_author, raw_subject);
              });
    } else {
      subj_lbl->setText(subj_text);
    }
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
