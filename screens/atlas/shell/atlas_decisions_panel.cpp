#include "dashboard/screens/atlas/shell/atlas_decisions_panel.hpp"

#include <QDate>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QVBoxLayout>

#include <algorithm>
#include <utility>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::atlas_shell {
namespace {

constexpr const char* kScreenId = "atlas";
constexpr const char* kEntityIdKey = "decisions_entity_id";
constexpr const char* kDateFromKey = "decisions_date_from";
constexpr const char* kDateToKey = "decisions_date_to";
constexpr const char* kCanonRulesOnlyKey = "decisions_canon_rules_only";
constexpr size_t kInitialRenderLimit = 30;
constexpr size_t kRenderPageStep = 30;

QString pill_btn_style() {
  return QStringLiteral(
      "QPushButton { background: #241913; color: #cbb6a2; border: 1px solid #4c3528; "
      "border-radius: 9px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #34231a; color: #f6d37b; border-color: #c89b44; }"
      "QPushButton:checked { background: #3a2b12; color: #f6d37b; border-color: #e5b254; }");
}

QString entity_chip_style() {
  return QStringLiteral(
      "QPushButton { background: #2c1e2f; color: #f0b8ff; border: 1px solid #764c8a; "
      "border-radius: 9px; padding: 2px 8px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #3f2a44; border-color: #e5b254; }");
}

QString elide_text(const QString& s, int max_chars) {
  if (s.size() <= max_chars) return s;
  return s.left(max_chars - 1) + QStringLiteral("…");
}

}  // namespace

AtlasDecisionsPanel::AtlasDecisionsPanel(QWidget* parent) : QWidget(parent) {
  build_ui();
  restore_persisted_filters();
}

void AtlasDecisionsPanel::set_api_client(rp::dashboard::ApiClient* api) { api_ = api; }

void AtlasDecisionsPanel::set_entity_display_resolver(
    std::function<QString(const QString& id)> resolver) {
  entity_resolver_ = std::move(resolver);
  refresh_entity_chip_row();
}

void AtlasDecisionsPanel::set_current_selection(const QString& kind, const QString& id,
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

void AtlasDecisionsPanel::set_search_query(const QString& query) {
  const std::string cleaned = query.trimmed().toStdString();
  if (filter_opts_.search_query == cleaned) return;
  filter_opts_.search_query = cleaned;
  render_limit_ = kInitialRenderLimit;
  if (has_payload_) apply_filters_and_rebuild();
}

void AtlasDecisionsPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(6);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { refresh(); });
  root->addWidget(status_strip_);

  auto* filter_card = new QFrame(this);
  filter_card->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 8px; }");
  auto* flay = new QVBoxLayout(filter_card);
  flay->setContentsMargins(8, 7, 8, 7);
  flay->setSpacing(6);

  // Row 1: Date range (From / To YYYY-MM-DD) + Apply + Reload.
  auto* date_row = new QHBoxLayout();
  date_row->setSpacing(4);
  auto* from_lbl = new QLabel(QStringLiteral("From:"), filter_card);
  from_lbl->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #b8a391; font-size: 10px; "
      "font-weight: bold; }");
  date_row->addWidget(from_lbl);

  const QString date_edit_style = QStringLiteral(
      "QLineEdit { background: #120c09; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 5px; padding: 2px 5px; font-family: monospace; font-size: 10px; }");
  date_from_edit_ = new QLineEdit(filter_card);
  date_from_edit_->setPlaceholderText(QStringLiteral("YYYY-MM-DD"));
  date_from_edit_->setToolTip(QStringLiteral("Inclusive start date (ISO YYYY-MM-DD)"));
  date_from_edit_->setStyleSheet(date_edit_style);
  date_row->addWidget(date_from_edit_, 1);

  auto* to_lbl = new QLabel(QStringLiteral("To:"), filter_card);
  to_lbl->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #b8a391; font-size: 10px; "
      "font-weight: bold; }");
  date_row->addWidget(to_lbl);

  date_to_edit_ = new QLineEdit(filter_card);
  date_to_edit_->setPlaceholderText(QStringLiteral("YYYY-MM-DD"));
  date_to_edit_->setToolTip(QStringLiteral("Inclusive end date (ISO YYYY-MM-DD)"));
  date_to_edit_->setStyleSheet(date_edit_style);
  date_row->addWidget(date_to_edit_, 1);

  auto apply_date_inputs = [this]() {
    if (!date_from_edit_ || !date_to_edit_) return;
    set_date_range(date_from_edit_->text(), date_to_edit_->text());
  };
  connect(date_from_edit_, &QLineEdit::returnPressed, this, apply_date_inputs);
  connect(date_to_edit_, &QLineEdit::returnPressed, this, apply_date_inputs);

  apply_dates_btn_ = new QPushButton(QStringLiteral("Go"), filter_card);
  apply_dates_btn_->setCursor(Qt::PointingHandCursor);
  apply_dates_btn_->setToolTip(QStringLiteral("Apply From / To date range filter"));
  apply_dates_btn_->setStyleSheet(
      "QPushButton { background: #3a2b12; color: #f6d37b; border: 1px solid #e5b254; "
      "border-radius: 5px; padding: 2px 8px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #4d3917; }");
  connect(apply_dates_btn_, &QPushButton::clicked, this, apply_date_inputs);
  date_row->addWidget(apply_dates_btn_);

  reload_btn_ = new QPushButton(QStringLiteral("↻"), filter_card);
  reload_btn_->setFixedWidth(26);
  reload_btn_->setCursor(Qt::PointingHandCursor);
  reload_btn_->setToolTip(QStringLiteral("Reload canon decisions from GET /lore/decisions"));
  reload_btn_->setStyleSheet(
      "QPushButton { background: #261a14; color: #d8c6b2; border: 1px solid #4e3729; "
      "border-radius: 5px; padding: 2px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { color: #f6d37b; border-color: #e5b254; }");
  connect(reload_btn_, &QPushButton::clicked, this, &AtlasDecisionsPanel::refresh);
  date_row->addWidget(reload_btn_);
  flay->addLayout(date_row);

  // Row 2: Quick presets (All | 7d | 30d | §1 Rules).
  auto* preset_row = new QHBoxLayout();
  preset_row->setSpacing(4);
  auto make_preset = [&](const QString& label, const QString& tip, auto&& slot) {
    auto* btn = new QPushButton(label, filter_card);
    btn->setCheckable(true);
    btn->setCursor(Qt::PointingHandCursor);
    btn->setToolTip(tip);
    btn->setStyleSheet(pill_btn_style());
    connect(btn, &QPushButton::clicked, this, std::forward<decltype(slot)>(slot));
    preset_row->addWidget(btn);
    return btn;
  };
  preset_all_btn_ = make_preset(QStringLiteral("All dates"),
                                QStringLiteral("Show all dated decisions and §1 canon rules"),
                                [this]() {
                                  filter_opts_.canon_rules_only = false;
                                  set_date_range(QString(), QString());
                                });
  preset_7d_btn_ = make_preset(
      QStringLiteral("7d"), QStringLiteral("Decisions from the last 7 days"), [this]() {
        filter_opts_.canon_rules_only = false;
        const QDate today = QDate::currentDate();
        set_date_range(today.addDays(-7).toString(Qt::ISODate), today.toString(Qt::ISODate));
      });
  preset_30d_btn_ = make_preset(
      QStringLiteral("30d"), QStringLiteral("Decisions from the last 30 days"), [this]() {
        filter_opts_.canon_rules_only = false;
        const QDate today = QDate::currentDate();
        set_date_range(today.addDays(-30).toString(Qt::ISODate), today.toString(Qt::ISODate));
      });
  preset_rules_btn_ = make_preset(QStringLiteral("§1 Rules"),
                                  QStringLiteral("Show only undated lore_bible §1 canon rules"),
                                  [this]() { set_canon_rules_only(!filter_opts_.canon_rules_only); });
  preset_row->addStretch(1);
  flay->addLayout(preset_row);

  // Row 3: Entity filter chip from current selection + Clear filters.
  auto* ent_row = new QHBoxLayout();
  ent_row->setSpacing(5);

  active_entity_chip_ = new QPushButton(filter_card);
  active_entity_chip_->setCursor(Qt::PointingHandCursor);
  active_entity_chip_->setVisible(false);
  connect(active_entity_chip_, &QPushButton::clicked, this,
          &AtlasDecisionsPanel::clear_entity_filter);
  ent_row->addWidget(active_entity_chip_);

  selection_entity_chip_ = new QPushButton(filter_card);
  selection_entity_chip_->setCursor(Qt::PointingHandCursor);
  selection_entity_chip_->setVisible(false);
  connect(selection_entity_chip_, &QPushButton::clicked, this, [this]() {
    if (!current_selection_id_.isEmpty()) {
      set_entity_filter(current_selection_id_);
    }
  });
  ent_row->addWidget(selection_entity_chip_);

  entity_hint_label_ = new QLabel(
      QStringLiteral("Select a pin, building, or character to filter decisions by entity."),
      filter_card);
  entity_hint_label_->setWordWrap(true);
  entity_hint_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  entity_hint_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #7e6c5c; font-size: 10px; }");
  ent_row->addWidget(entity_hint_label_, 1);
  ent_row->addStretch(1);

  clear_filters_btn_ = new QPushButton(QStringLiteral("Clear filters"), filter_card);
  clear_filters_btn_->setCursor(Qt::PointingHandCursor);
  clear_filters_btn_->setToolTip(QStringLiteral("Clear entity and date-range filters"));
  clear_filters_btn_->setStyleSheet(
      "QPushButton { background: #2c1b16; color: #f4b4a8; border: 1px solid #6b3b32; "
      "border-radius: 8px; padding: 2px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #3f241d; border-color: #e06a5c; }");
  clear_filters_btn_->setVisible(false);
  connect(clear_filters_btn_, &QPushButton::clicked, this,
          &AtlasDecisionsPanel::clear_all_filters);
  ent_row->addWidget(clear_filters_btn_);
  flay->addLayout(ent_row);

  summary_label_ =
      new QLabel(QStringLiteral("Ready · open Decisions to load canon ledger."), filter_card);
  summary_label_->setWordWrap(true);
  summary_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  summary_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #9e8a78; font-size: 11px; }");
  flay->addWidget(summary_label_);
  root->addWidget(filter_card);

  // Scrollable list of decision cards.
  scroll_area_ = new QScrollArea(this);
  scroll_area_->setWidgetResizable(true);
  scroll_area_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll_area_->setStyleSheet("QScrollArea { background: transparent; border: none; }");

  cards_host_ = new QWidget(scroll_area_);
  cards_host_->setMinimumWidth(0);
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(0, 0, 4, 8);
  cards_layout_->setSpacing(8);
  cards_layout_->addStretch(1);
  scroll_area_->setWidget(cards_host_);
  root->addWidget(scroll_area_, 1);
}

void AtlasDecisionsPanel::restore_persisted_filters() {
  restoring_ = true;
  filter_opts_.entity_id = rp::dashboard::common::LayoutStore::load_filter_string(
                               kScreenId, kEntityIdKey, QString())
                               .trimmed()
                               .toStdString();
  filter_opts_.date_from = rp::dashboard::common::LayoutStore::load_filter_string(
                               kScreenId, kDateFromKey, QString())
                               .trimmed()
                               .toStdString();
  filter_opts_.date_to = rp::dashboard::common::LayoutStore::load_filter_string(
                             kScreenId, kDateToKey, QString())
                             .trimmed()
                             .toStdString();
  filter_opts_.canon_rules_only =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, kCanonRulesOnlyKey, false);
  refresh_filter_controls();
  refresh_entity_chip_row();
  restoring_ = false;
}

void AtlasDecisionsPanel::save_persisted_filters() {
  if (restoring_) return;
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kEntityIdKey, QString::fromStdString(filter_opts_.entity_id));
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kDateFromKey, QString::fromStdString(filter_opts_.date_from));
  rp::dashboard::common::LayoutStore::save_filter_string(
      kScreenId, kDateToKey, QString::fromStdString(filter_opts_.date_to));
  rp::dashboard::common::LayoutStore::save_filter_bool(
      kScreenId, kCanonRulesOnlyKey, filter_opts_.canon_rules_only);
}

void AtlasDecisionsPanel::ensure_loaded() {
  if (!loaded_once_) refresh();
}

void AtlasDecisionsPanel::refresh() {
  if (!api_) {
    status_strip_->set_error(
        QStringLiteral("Control API client not attached; cannot fetch /lore/decisions."));
    summary_label_->setText(QStringLiteral("Offline — control API not attached."));
    emit decisions_load_completed(false);
    return;
  }

  loaded_once_ = true;
  const uint64_t gen = ++fetch_generation_;
  status_strip_->set_loading(QStringLiteral("Loading canon decisions from /lore/decisions…"));

  QPointer<AtlasDecisionsPanel> self(this);
  api_->get_json(QStringLiteral("/lore/decisions"),
                 [self, gen](const rp::dashboard::ApiResponse& resp) {
                   if (!self || gen != self->fetch_generation_) return;

                   if (!resp.ok || resp.status >= 400) {
                     const std::string body(resp.raw_body.constData(),
                                            static_cast<size_t>(resp.raw_body.size()));
                     const std::string msg = format_decisions_fetch_error(
                         resp.status, resp.error.toStdString(), body);
                     self->has_payload_ = false;
                     self->ledger_ = LoreDecisionsLedger{};
                     self->displayed_.clear();
                     self->clear_cards();
                     self->status_strip_->set_error(QString::fromStdString(msg));
                     self->summary_label_->setText(
                         QStringLiteral("Could not load canon decisions."));
                     emit self->decisions_load_completed(false);
                     return;
                   }

                   const std::string body(resp.raw_body.constData(),
                                          static_cast<size_t>(resp.raw_body.size()));
                   std::string parse_err;
                   if (!self->load_decisions_json(body, &parse_err)) {
                     self->status_strip_->set_error(
                         QStringLiteral("Invalid /lore/decisions payload: %1")
                             .arg(QString::fromStdString(parse_err)));
                     self->summary_label_->setText(
                         QStringLiteral("Invalid response from /lore/decisions."));
                     emit self->decisions_load_completed(false);
                     return;
                   }

                   emit self->decisions_load_completed(true);
                 });
}

bool AtlasDecisionsPanel::load_decisions_json(const std::string& json_text,
                                              std::string* error_out) {
  LoreDecisionsLedger parsed;
  if (!parse_lore_decisions_json(json_text, parsed, error_out)) {
    return false;
  }
  loaded_once_ = true;
  has_payload_ = true;
  ledger_ = std::move(parsed);
  render_limit_ = kInitialRenderLimit;
  apply_filters_and_rebuild();
  return true;
}

void AtlasDecisionsPanel::set_entity_filter(const QString& id) {
  const std::string cleaned = id.trimmed().toStdString();
  if (filter_opts_.entity_id == cleaned) {
    refresh_entity_chip_row();
    return;
  }
  filter_opts_.entity_id = cleaned;
  render_limit_ = kInitialRenderLimit;
  save_persisted_filters();
  if (has_payload_) {
    apply_filters_and_rebuild();
  } else {
    refresh_filter_controls();
    refresh_entity_chip_row();
  }
}

void AtlasDecisionsPanel::clear_entity_filter() { set_entity_filter(QString()); }

void AtlasDecisionsPanel::set_date_range(const QString& from_iso, const QString& to_iso) {
  const std::string f = from_iso.trimmed().toStdString();
  const std::string t = to_iso.trimmed().toStdString();
  filter_opts_.date_from = is_valid_decision_iso_date(f) ? f : std::string();
  filter_opts_.date_to = is_valid_decision_iso_date(t) ? t : std::string();
  if (!filter_opts_.date_from.empty() || !filter_opts_.date_to.empty()) {
    filter_opts_.canon_rules_only = false;
  }
  render_limit_ = kInitialRenderLimit;
  save_persisted_filters();
  if (has_payload_) {
    apply_filters_and_rebuild();
  } else {
    refresh_filter_controls();
    refresh_entity_chip_row();
  }
}

void AtlasDecisionsPanel::set_canon_rules_only(bool enabled) {
  filter_opts_.canon_rules_only = enabled;
  if (enabled) {
    filter_opts_.date_from.clear();
    filter_opts_.date_to.clear();
  }
  render_limit_ = kInitialRenderLimit;
  save_persisted_filters();
  if (has_payload_) {
    apply_filters_and_rebuild();
  } else {
    refresh_filter_controls();
    refresh_entity_chip_row();
  }
}

void AtlasDecisionsPanel::clear_all_filters() {
  const std::string keep_search = filter_opts_.search_query;
  filter_opts_ = DecisionsFilterOptions{};
  filter_opts_.search_query = keep_search;
  render_limit_ = kInitialRenderLimit;
  save_persisted_filters();
  if (has_payload_) {
    apply_filters_and_rebuild();
  } else {
    refresh_filter_controls();
    refresh_entity_chip_row();
  }
}

void AtlasDecisionsPanel::reset_layout() {
  restoring_ = true;
  filter_opts_ = DecisionsFilterOptions{};
  restoring_ = false;
  save_persisted_filters();
  render_limit_ = kInitialRenderLimit;
  if (has_payload_) {
    apply_filters_and_rebuild();
  } else {
    refresh_filter_controls();
    refresh_entity_chip_row();
  }
}

QString AtlasDecisionsPanel::summary_text() const {
  return summary_label_ ? summary_label_->text() : QString();
}

void AtlasDecisionsPanel::apply_filters_and_rebuild() {
  refresh_filter_controls();
  refresh_entity_chip_row();

  if (!has_payload_) {
    displayed_.clear();
    clear_cards();
    return;
  }

  displayed_ = filter_lore_decisions(ledger_, filter_opts_);

  if (displayed_.empty()) {
    if (!ledger_.decisions.empty()) {
      status_strip_->set_empty(
          QStringLiteral("No canon decisions match the active filters"),
          QStringLiteral("Clear the entity or date-range filter, or clear the Atlas search query."));
    } else {
      status_strip_->set_empty(
          QStringLiteral("No canon decisions found"),
          QStringLiteral("GET /lore/decisions returned 0 dated decisions."));
    }
    summary_label_->setText(QStringLiteral("0 of %1 decisions").arg(ledger_.decisions.size()));
  } else {
    status_strip_->clear();
    const bool filtered = has_active_decision_filters(filter_opts_) ||
                          !filter_opts_.search_query.empty();
    const QString newest = displayed_.front().date.has_value()
                               ? QString::fromStdString(*displayed_.front().date)
                               : QStringLiteral("§1 rules");
    if (filtered) {
      summary_label_->setText(
          QStringLiteral("%1 of %2 decisions · newest %3")
              .arg(displayed_.size())
              .arg(ledger_.decisions.size())
              .arg(newest));
    } else {
      summary_label_->setText(
          QStringLiteral("%1 decisions (%2 dated · %3 §1 rules) · newest %4")
              .arg(ledger_.decisions.size())
              .arg(ledger_.dated_count())
              .arg(ledger_.canon_rule_count())
              .arg(newest));
    }
  }

  rebuild_cards();
}

void AtlasDecisionsPanel::refresh_filter_controls() {
  if (date_from_edit_) {
    QSignalBlocker b(date_from_edit_);
    date_from_edit_->setText(QString::fromStdString(filter_opts_.date_from));
  }
  if (date_to_edit_) {
    QSignalBlocker b(date_to_edit_);
    date_to_edit_->setText(QString::fromStdString(filter_opts_.date_to));
  }

  const bool has_dates =
      !filter_opts_.date_from.empty() || !filter_opts_.date_to.empty();
  auto sync_checked = [](QPushButton* btn, bool checked) {
    if (!btn) return;
    QSignalBlocker b(btn);
    btn->setChecked(checked);
  };
  sync_checked(preset_all_btn_, !has_dates && !filter_opts_.canon_rules_only);
  sync_checked(preset_rules_btn_, filter_opts_.canon_rules_only);
  const QDate today = QDate::currentDate();
  const QString today_s = today.toString(Qt::ISODate);
  sync_checked(preset_7d_btn_,
               !filter_opts_.canon_rules_only &&
                   filter_opts_.date_from == today.addDays(-7).toString(Qt::ISODate).toStdString() &&
                   filter_opts_.date_to == today_s.toStdString());
  sync_checked(preset_30d_btn_,
               !filter_opts_.canon_rules_only &&
                   filter_opts_.date_from == today.addDays(-30).toString(Qt::ISODate).toStdString() &&
                   filter_opts_.date_to == today_s.toStdString());

  if (clear_filters_btn_) {
    clear_filters_btn_->setVisible(has_active_decision_filters(filter_opts_));
  }
}

void AtlasDecisionsPanel::refresh_entity_chip_row() {
  if (!active_entity_chip_ || !selection_entity_chip_ || !entity_hint_label_) return;

  const bool has_active = !filter_opts_.entity_id.empty();
  const QString active_id = QString::fromStdString(filter_opts_.entity_id);
  const QString active_name = display_label_for_entity(filter_opts_.entity_id);

  if (has_active) {
    active_entity_chip_->setText(
        QStringLiteral("Entity: %1 ×").arg(elide_text(active_name, 18)));
    active_entity_chip_->setToolTip(
        QStringLiteral("Filtering decisions touching %1. Click to clear.").arg(active_name));
    active_entity_chip_->setStyleSheet(entity_chip_style());
    active_entity_chip_->setVisible(true);
  } else {
    active_entity_chip_->setVisible(false);
  }

  const bool has_sel = !current_selection_id_.isEmpty();
  const bool sel_differs =
      has_sel && (!has_active || current_selection_id_.compare(active_id, Qt::CaseInsensitive) != 0);
  if (sel_differs) {
    const QString sel_name =
        current_selection_label_.isEmpty() ? current_selection_id_ : current_selection_label_;
    selection_entity_chip_->setText(
        QStringLiteral("Filter: %1").arg(elide_text(sel_name, has_active ? 14 : 22)));
    selection_entity_chip_->setToolTip(
        QStringLiteral("Filter canon decisions touching %1").arg(sel_name));
    selection_entity_chip_->setStyleSheet(entity_chip_style());
    selection_entity_chip_->setVisible(true);
  } else {
    selection_entity_chip_->setVisible(false);
  }

  entity_hint_label_->setVisible(!has_active && !sel_differs);
  if (clear_filters_btn_) {
    clear_filters_btn_->setVisible(has_active_decision_filters(filter_opts_));
  }
}

QString AtlasDecisionsPanel::display_label_for_entity(const std::string& id) const {
  if (id.empty()) return {};
  const QString qid = QString::fromStdString(id);
  if (entity_resolver_) {
    const QString resolved = entity_resolver_(qid);
    if (!resolved.isEmpty()) return resolved;
  }
  if (!current_selection_id_.isEmpty() &&
      current_selection_id_.compare(qid, Qt::CaseInsensitive) == 0 &&
      !current_selection_label_.isEmpty()) {
    return current_selection_label_;
  }
  return qid;
}

void AtlasDecisionsPanel::clear_cards() {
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

void AtlasDecisionsPanel::rebuild_cards() {
  clear_cards();
  if (!cards_layout_) return;

  const size_t limit = std::min(displayed_.size(), render_limit_);
  for (size_t idx = 0; idx < limit; ++idx) {
    const auto& d = displayed_[idx];
    const QString file_q = QString::fromStdString(d.file);
    const QString anchor_q = QString::fromStdString(d.anchor);
    const int line_no = d.line;

    auto* card = new QFrame(cards_host_);
    card->setStyleSheet(
        d.is_superseded()
            ? QStringLiteral(
                  "QFrame { background: #211614; border: 1px solid #6b4536; border-radius: 8px; }")
            : QStringLiteral(
                  "QFrame { background: #221712; border: 1px solid #4d3627; border-radius: 8px; }"));
    auto* clay = new QVBoxLayout(card);
    clay->setContentsMargins(10, 8, 10, 8);
    clay->setSpacing(5);

    // Row 1: Date / Canon Rule pill + superseded / retired marks + Open Source.
    auto* top_row = new QHBoxLayout();
    top_row->setSpacing(5);

    auto* date_pill = new QLabel(
        d.date.has_value() ? QString::fromStdString(*d.date) : QStringLiteral("Canon Rule §1"),
        card);
    date_pill->setStyleSheet(
        d.date.has_value()
            ? QStringLiteral(
                  "QLabel { background: #2e2212; color: #f6d37b; border: 1px solid #755926; "
                  "border-radius: 6px; padding: 1px 6px; font-family: monospace; font-size: 10px; "
                  "font-weight: bold; }")
            : QStringLiteral(
                  "QLabel { background: #261e36; color: #d6c5ff; border: 1px solid #625096; "
                  "border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: bold; }"));
    top_row->addWidget(date_pill);

    if (d.is_superseded()) {
      auto* sup_badge = new QLabel(QStringLiteral("Superseded"), card);
      QStringList by_list;
      for (const auto& s : d.superseded_by) by_list << QString::fromStdString(s);
      sup_badge->setToolTip(QStringLiteral("Superseded by: %1").arg(by_list.join(QStringLiteral(", "))));
      sup_badge->setStyleSheet(
          "QLabel { background: #3b1c1a; color: #f6a69d; border: 1px solid #8c453e; "
          "border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
      top_row->addWidget(sup_badge);
    }

    if (d.has_supersedes()) {
      auto* s_badge =
          new QLabel(QStringLiteral("Supersedes %1").arg(d.supersedes.size()), card);
      QStringList refs;
      for (const auto& r : d.supersedes) refs << QString::fromStdString(r);
      s_badge->setToolTip(QStringLiteral("Supersedes: %1").arg(refs.join(QStringLiteral(", "))));
      s_badge->setStyleSheet(
          "QLabel { background: #332411; color: #f6c97a; border: 1px solid #8a6429; "
          "border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
      top_row->addWidget(s_badge);
    }

    if (d.mentions_retired) {
      auto* ret_badge = new QLabel(QStringLiteral("Retired"), card);
      ret_badge->setToolTip(QStringLiteral("Documents retired fiction / retired naming"));
      ret_badge->setStyleSheet(
          "QLabel { background: #261f2e; color: #c7b4de; border: 1px solid #63517a; "
          "border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: bold; }");
      top_row->addWidget(ret_badge);
    }

    top_row->addStretch(1);

    auto* open_btn = new QPushButton(QStringLiteral("Open Source"), card);
    open_btn->setCursor(Qt::PointingHandCursor);
    open_btn->setToolTip(
        QStringLiteral("Open read-only source preview at %1:%2").arg(file_q, QString::number(line_no)));
    open_btn->setStyleSheet(
        "QPushButton { background: #1b2830; color: #9cd9f0; border: 1px solid #3c6578; "
        "border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
        "QPushButton:hover { background: #243844; border-color: #6bc6e8; }");
    connect(open_btn, &QPushButton::clicked, this, [this, file_q, anchor_q, line_no]() {
      emit open_source_requested(file_q, anchor_q, line_no);
    });
    top_row->addWidget(open_btn);
    clay->addLayout(top_row);

    // Row 2: Decision text (with progressive More/Less toggle for long paragraphs).
    const QString full_text = QString::fromStdString(d.text.empty() ? d.quote : d.text);
    const std::string excerpt_std = format_decision_excerpt(d.text.empty() ? d.quote : d.text, 230);
    const QString short_text = QString::fromStdString(excerpt_std);
    const bool is_long = full_text.size() > short_text.size() + 8;

    auto* text_lbl = new QLabel(is_long ? short_text : full_text, card);
    text_lbl->setWordWrap(true);
    text_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    text_lbl->setStyleSheet(
        d.is_superseded()
            ? QStringLiteral(
                  "QLabel { background: transparent; border: none; color: #bfa999; "
                  "font-size: 11px; }")
            : QStringLiteral(
                  "QLabel { background: transparent; border: none; color: #f2e6d6; "
                  "font-size: 11px; }"));
    clay->addWidget(text_lbl);

    if (is_long) {
      auto* more_btn = new QPushButton(QStringLiteral("Show full decision…"), card);
      more_btn->setCursor(Qt::PointingHandCursor);
      more_btn->setCheckable(true);
      more_btn->setStyleSheet(
          "QPushButton { background: transparent; border: none; color: #d6b26f; "
          "font-size: 10px; font-weight: bold; text-align: left; padding: 0px; }"
          "QPushButton:hover { color: #f6d37b; }");
      connect(more_btn, &QPushButton::toggled, this,
              [text_lbl, more_btn, full_text, short_text](bool expanded) {
                text_lbl->setText(expanded ? full_text : short_text);
                more_btn->setText(expanded ? QStringLiteral("Show less")
                                           : QStringLiteral("Show full decision…"));
              });
      clay->addWidget(more_btn);
    }

    // Row 3: Clickable touched-entity chips (2 per row so narrow drawers never clip).
    if (!d.entity_ids.empty()) {
      constexpr size_t kMaxChips = 6;
      constexpr size_t kPerRow = 2;
      const size_t show_n = std::min(d.entity_ids.size(), kMaxChips);
      for (size_t i = 0; i < show_n; i += kPerRow) {
        auto* chip_row = new QHBoxLayout();
        chip_row->setSpacing(4);
        for (size_t j = i; j < std::min(i + kPerRow, show_n); ++j) {
          const std::string& eid = d.entity_ids[j];
          const QString eid_q = QString::fromStdString(eid);
          const QString label = display_label_for_entity(eid);
          auto* chip = new QPushButton(elide_text(label, 18), card);
          chip->setCursor(Qt::PointingHandCursor);
          chip->setToolTip(QStringLiteral("Jump to entity: %1 (%2)").arg(label, eid_q));
          chip->setStyleSheet(entity_chip_style());
          connect(chip, &QPushButton::clicked, this, [this, eid_q]() {
            emit entity_selected(eid_q);
          });
          chip_row->addWidget(chip);
        }
        chip_row->addStretch(1);
        clay->addLayout(chip_row);
      }
      if (d.entity_ids.size() > kMaxChips) {
        auto* extra_lbl =
            new QLabel(QStringLiteral("+%1 more entities").arg(d.entity_ids.size() - kMaxChips),
                       card);
        extra_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #9e8a78; font-size: 10px; }");
        clay->addWidget(extra_lbl);
      }
    }

    // Row 4: Superseded-by / Supersedes jump link (first target) + exact source citation.
    if (!d.superseded_by.empty()) {
      std::string sf;
      int sl = 0;
      if (parse_decision_source_ref(d.superseded_by.front(), sf, sl)) {
        const QString sf_q = QString::fromStdString(sf);
        auto* jump = new QPushButton(
            QStringLiteral("Superseded by %1%2")
                .arg(QString::fromStdString(format_decision_source_short(sf, sl)),
                     d.superseded_by.size() > 1
                         ? QStringLiteral(" (+%1)").arg(d.superseded_by.size() - 1)
                         : QString()),
            card);
        jump->setCursor(Qt::PointingHandCursor);
        jump->setStyleSheet(
            "QPushButton { background: transparent; border: none; color: #f09e94; "
            "font-family: monospace; font-size: 10px; text-align: left; padding: 0px; }"
            "QPushButton:hover { color: #ffd0ca; }");
        connect(jump, &QPushButton::clicked, this, [this, sf_q, sl]() {
          emit open_source_requested(sf_q, QString(), sl);
        });
        clay->addWidget(jump);
      }
    } else if (!d.supersedes.empty()) {
      std::string sf;
      int sl = 0;
      if (parse_decision_source_ref(d.supersedes.front(), sf, sl)) {
        const QString sf_q = QString::fromStdString(sf);
        auto* jump = new QPushButton(
            QStringLiteral("Supersedes %1%2")
                .arg(QString::fromStdString(format_decision_source_short(sf, sl)),
                     d.supersedes.size() > 1
                         ? QStringLiteral(" (+%1)").arg(d.supersedes.size() - 1)
                         : QString()),
            card);
        jump->setCursor(Qt::PointingHandCursor);
        jump->setStyleSheet(
            "QPushButton { background: transparent; border: none; color: #e8be74; "
            "font-family: monospace; font-size: 10px; text-align: left; padding: 0px; }"
            "QPushButton:hover { color: #ffe0a3; }");
        connect(jump, &QPushButton::clicked, this, [this, sf_q, sl]() {
          emit open_source_requested(sf_q, QString(), sl);
        });
        clay->addWidget(jump);
      }
    }

    const QString src_line =
        d.anchor.empty()
            ? QStringLiteral("%1:%2").arg(file_q, QString::number(line_no))
            : QStringLiteral("%1:%2 · %3").arg(file_q, QString::number(line_no), anchor_q);
    auto* src_lbl = new QLabel(src_line, card);
    src_lbl->setWordWrap(true);
    src_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    src_lbl->setStyleSheet(
        "QLabel { background: transparent; border: none; color: #8c7868; "
        "font-family: monospace; font-size: 10px; }");
    clay->addWidget(src_lbl);

    cards_layout_->addWidget(card);
  }

  if (displayed_.size() > limit) {
    const size_t remaining = displayed_.size() - limit;
    auto* more_page = new QPushButton(
        QStringLiteral("Show %1 more decisions (%2 remaining)…")
            .arg(std::min(remaining, kRenderPageStep))
            .arg(remaining),
        cards_host_);
    more_page->setCursor(Qt::PointingHandCursor);
    more_page->setStyleSheet(
        "QPushButton { background: #261a14; color: #f6d37b; border: 1px solid #6b522c; "
        "border-radius: 7px; padding: 6px 10px; font-size: 11px; font-weight: bold; }"
        "QPushButton:hover { background: #3a2b12; border-color: #e5b254; }");
    connect(more_page, &QPushButton::clicked, this, [this]() {
      render_limit_ += kRenderPageStep;
      rebuild_cards();
    });
    cards_layout_->addWidget(more_page);
  }

  cards_layout_->addStretch(1);
}

}  // namespace rp::dashboard::atlas_shell
