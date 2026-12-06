#include "blind_screen.hpp"

#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QKeySequence>
#include <QShortcut>
#include <QSizePolicy>
#include <QTabWidget>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::blind {

BlindWidget::BlindWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BlindWidget::build_ui() {
  auto* outer = new QVBoxLayout(this);
  auto* tabs = new QTabWidget(this);
  outer->addWidget(tabs);
  auto* pair_page = new QWidget(tabs);
  auto* layout = new QVBoxLayout(pair_page);
  tabs->addTab(pair_page, "A/B pairs");
  best_of_four_ = new BestOfFourWidget(tabs);
  tabs->addTab(best_of_four_, "Best of 4");
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload_packs(); });

  error_label_ = new QLabel(this);
  error_label_->setWordWrap(true);
  error_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  error_label_->setStyleSheet("color: #eb3b5a;");
  error_label_->hide();
  layout->addWidget(error_label_);

  auto* top = new QHBoxLayout();
  packs_box_ = new QComboBox(this);
  packs_box_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  packs_box_->setMinimumContentsLength(18);
  packs_box_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  reviewer_edit_ = new QLineEdit(this);
  reviewer_edit_->setPlaceholderText("reviewer name");
  top->addWidget(new QLabel("Pack", this));
  top->addWidget(packs_box_, 1);
  top->addWidget(new QLabel("Reviewer", this));
  top->addWidget(reviewer_edit_, 1);
  layout->addLayout(top);

  auto* nav_row = new QHBoxLayout();
  prev_pair_btn_ = new QPushButton("Prev pair", this);
  prev_pair_btn_->setToolTip("Previous pair (Alt+Up)");
  next_pair_btn_ = new QPushButton("Next pair", this);
  next_pair_btn_->setToolTip("Next pair (Alt+Down)");
  progress_label_ = new QLabel("Picked 0 / 0 pairs", this);
  progress_label_->setObjectName("mutedLabel");
  nav_row->addWidget(prev_pair_btn_);
  nav_row->addWidget(next_pair_btn_);
  nav_row->addStretch(1);
  nav_row->addWidget(progress_label_);
  layout->addLayout(nav_row);

  pairs_list_ = new QListWidget(this);
  pairs_list_->setMaximumHeight(160);
  pairs_list_->setTextElideMode(Qt::ElideMiddle);
  pairs_list_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred);
  layout->addWidget(pairs_list_);

  auto* pick_row = new QHBoxLayout();
  choice_box_ = new QComboBox(this);
  choice_box_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  choice_box_->setMinimumContentsLength(18);
  choice_box_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
  for (Choice c : kChoices) choice_box_->addItem(QString::fromStdString(choice_label(c)));
  note_edit_ = new QLineEdit(this);
  note_edit_->setPlaceholderText("note (optional)");
  pick_row->addWidget(new QLabel("Choice", this));
  pick_row->addWidget(choice_box_);
  pick_row->addWidget(note_edit_, 1);
  layout->addLayout(pick_row);

  auto* btn_row = new QHBoxLayout();
  save_btn_ = new QPushButton("Save draft", this);
  submit_btn_ = new QPushButton("Submit review", this);
  reveal_btn_ = new QPushButton("Reveal", this);
  btn_row->addWidget(save_btn_);
  btn_row->addWidget(submit_btn_);
  btn_row->addWidget(reveal_btn_);
  btn_row->addStretch();
  layout->addLayout(btn_row);

  status_label_ = new QLabel(this);
  status_label_->setObjectName("mutedLabel");
  status_label_->setWordWrap(true);
  status_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  layout->addWidget(status_label_);

  reveal_view_ = new QTextEdit(this);
  reveal_view_->setReadOnly(true);
  reveal_view_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
  layout->addWidget(reveal_view_);

  auto* prev_sc = new QShortcut(QKeySequence(Qt::ALT | Qt::Key_Up), this);
  prev_sc->setContext(Qt::WidgetWithChildrenShortcut);
  connect(prev_sc, &QShortcut::activated, this, &BlindWidget::select_prev_pair);

  auto* next_sc = new QShortcut(QKeySequence(Qt::ALT | Qt::Key_Down), this);
  next_sc->setContext(Qt::WidgetWithChildrenShortcut);
  connect(next_sc, &QShortcut::activated, this, &BlindWidget::select_next_pair);

  connect(prev_pair_btn_, &QPushButton::clicked, this, &BlindWidget::select_prev_pair);
  connect(next_pair_btn_, &QPushButton::clicked, this, &BlindWidget::select_next_pair);

  connect(packs_box_, &QComboBox::currentTextChanged, this, [this](const QString& name) {
    if (!name.isEmpty()) load_info(name.toStdString());
  });
  connect(pairs_list_, &QListWidget::currentItemChanged, this,
          [this](QListWidgetItem*, QListWidgetItem*) {
            sync_current_pair_controls();
            update_nav_buttons();
          });
  auto store_pick = [this] {
    if (syncing_pair_ui_) return;
    QListWidgetItem* item = pairs_list_->currentItem();
    const std::string pair = pair_id_for_item(item);
    if (pair.empty()) return;
    Pick p;
    p.choice = static_cast<Choice>(choice_box_->currentIndex());
    p.note = note_edit_->text().toStdString();
    picks_[pair] = p;
    refresh_pair_item(item);
    update_progress();
  };
  connect(choice_box_, &QComboBox::currentIndexChanged, this, [store_pick] { store_pick(); });
  connect(note_edit_, &QLineEdit::editingFinished, this, [store_pick] { store_pick(); });
  connect(save_btn_, &QPushButton::clicked, this, [this] { save(false); });
  connect(submit_btn_, &QPushButton::clicked, this, [this] { save(true); });
  connect(reveal_btn_, &QPushButton::clicked, this, [this] {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
    if (!api_ || pack_.empty()) return;
    // The route requires {"confirm": true}; an empty body is rejected with
    // "reveal needs confirm=true", which left the Reveal button permanently
    // broken (#245).
    api_->post_json(QString::fromStdString("/blind/" + pack_ + "/reveal"),
                    QJsonObject{{QStringLiteral("confirm"), true}},
                    [this](const ApiResponse& resp) {
                      if (!resp.ok) {
                        in_flight_ = 0;
                        status_strip_->set_error(resp.error.isEmpty() ?
                            QStringLiteral("Cannot reach the control server") : resp.error);
                        set_error_text("reveal failed: " + resp.error);
                        return;
                      }
                      rp::dashboard::json_lite::Value root;
                      if (!rp::dashboard::json_lite::parse(
                              resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
                        return;
                      }
                      Reveal r;
                      if (parse_reveal(root, r)) set_reveal(r);
                    });
#endif
  });

  update_nav_buttons();
}

void BlindWidget::set_error_text(const QString& text) {
  error_label_->setText(text);
  error_label_->setVisible(!text.isEmpty());
}

std::string BlindWidget::pair_id_for_item(const QListWidgetItem* item) const {
  if (!item) return "";
  const QVariant raw = item->data(Qt::UserRole);
  if (raw.isValid() && !raw.toString().isEmpty()) {
    return raw.toString().toStdString();
  }
  return item->text().toStdString();
}

void BlindWidget::refresh_pair_item(QListWidgetItem* item) {
  if (!item) return;
  const std::string pair = pair_id_for_item(item);
  const QString qpair = QString::fromStdString(pair);
  const auto it = picks_.find(pair);
  if (it != picks_.end()) {
    const QString choice = QString::fromStdString(choice_label(it->second.choice));
    item->setText(QString::fromUtf8("✓ %1 · %2").arg(qpair, choice));
    QString tip = QString("Pair %1 — Picked: %2").arg(qpair, choice);
    if (!it->second.note.empty()) {
      tip += QString("\nNote: %1").arg(QString::fromStdString(it->second.note));
    }
    item->setToolTip(tip);
  } else {
    item->setText(qpair);
    item->setToolTip(QString("Pair %1 — Unpicked").arg(qpair));
  }
}

void BlindWidget::refresh_all_pair_items() {
  for (int i = 0; i < pairs_list_->count(); ++i) {
    refresh_pair_item(pairs_list_->item(i));
  }
}

void BlindWidget::sync_current_pair_controls() {
  const std::string pair = pair_id_for_item(pairs_list_->currentItem());
  if (pair.empty()) return;
  syncing_pair_ui_ = true;
  const auto it = picks_.find(pair);
  if (it != picks_.end()) {
    choice_box_->setCurrentIndex(static_cast<int>(it->second.choice));
    note_edit_->setText(QString::fromStdString(it->second.note));
  } else {
    choice_box_->setCurrentIndex(static_cast<int>(Choice::CannotTell));
    note_edit_->clear();
  }
  syncing_pair_ui_ = false;
}

void BlindWidget::update_progress() {
  if (!progress_label_) return;
  const size_t total = info_.pairs.size();
  size_t picked = 0;
  for (const auto& pair : info_.pairs) {
    if (picks_.find(pair) != picks_.end()) ++picked;
  }
  progress_label_->setText(QString("Picked %1 / %2 pairs").arg(picked).arg(total));
}

void BlindWidget::update_nav_buttons() {
  const int count = pairs_list_ ? pairs_list_->count() : 0;
  const int row = pairs_list_ ? pairs_list_->currentRow() : -1;
  if (prev_pair_btn_) prev_pair_btn_->setEnabled(count > 0 && row > 0);
  if (next_pair_btn_) next_pair_btn_->setEnabled(count > 0 && row >= 0 && row + 1 < count);
}

void BlindWidget::select_prev_pair() {
  if (!pairs_list_ || pairs_list_->count() == 0) return;
  const int row = pairs_list_->currentRow();
  if (row > 0) {
    pairs_list_->setCurrentRow(row - 1);
  }
}

void BlindWidget::select_next_pair() {
  if (!pairs_list_ || pairs_list_->count() == 0) return;
  const int row = pairs_list_->currentRow();
  if (row >= 0 && row + 1 < pairs_list_->count()) {
    pairs_list_->setCurrentRow(row + 1);
  } else if (row < 0) {
    pairs_list_->setCurrentRow(0);
  }
}

int BlindWidget::current_pair_row() const {
  return pairs_list_ ? pairs_list_->currentRow() : -1;
}

std::string BlindWidget::current_pair_id() const {
  return pairs_list_ ? pair_id_for_item(pairs_list_->currentItem()) : "";
}

QString BlindWidget::progress_text() const {
  return progress_label_ ? progress_label_->text() : QString();
}

void BlindWidget::set_api(ApiClient* api) {
  api_ = api;
  if (best_of_four_) best_of_four_->set_api(api);
}

void BlindWidget::reload_packs() {
  status_strip_->set_loading(QStringLiteral("Loading blind packs…"));
  ++in_flight_;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json("/blind", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      set_error_text("packs failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    set_error_text(QString());
    std::vector<std::string> packs;
    if (parse_pack_list(root, packs)) {
      if (packs.empty()) {
        set_error_text("No blind packs yet: build one from Stitch (blind A/B) first.");
        status_strip_->set_empty(QStringLiteral("No blind packs yet"),
                                 QStringLiteral("Build one from the Stitch screen (Blind A/B) first."));
      }
      const std::string selected =
          std::find(packs.begin(), packs.end(), "overseer-pack-v2") != packs.end()
              ? "overseer-pack-v2"
              : (packs.empty() ? "" : packs.front());
      set_packs(packs, selected);
    }
  });
#endif
}

void BlindWidget::set_packs(const std::vector<std::string>& packs, const std::string& selected) {
  packs_box_->clear();
  for (const auto& p : packs) packs_box_->addItem(QString::fromStdString(p));
  if (!selected.empty()) {
    packs_box_->setCurrentText(QString::fromStdString(selected));
    load_info(selected);
  }
}

void BlindWidget::load_info(const std::string& pack) {
  if (pack != pack_) {
    picks_.clear();
  }
  pack_ = pack;
  reveal_view_->clear();
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json(QString::fromStdString("/blind/" + pack), [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      set_error_text("pack failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      return;
    }
    PackInfo info;
    if (parse_pack_info(root, info)) set_info(info);
  });
#endif
}

void BlindWidget::set_info(const PackInfo& info) {
  info_ = info;
  pairs_list_->clear();
  for (const auto& p : info.pairs) {
    auto* item = new QListWidgetItem(QString::fromStdString(p), pairs_list_);
    item->setData(Qt::UserRole, QString::fromStdString(p));
    refresh_pair_item(item);
  }
  if (!info.pairs.empty()) {
    pairs_list_->setCurrentRow(0);
    sync_current_pair_controls();
  }
  update_progress();
  update_nav_buttons();
  status_label_->setText(QString::fromStdString(
      std::to_string(info.pairs.size()) + " pairs · " +
      std::to_string(info.reviewers.size()) + " reviewers · " +
      (info.revealed ? "revealed" : "blind")));
}

void BlindWidget::set_pick(const std::string& pair, const Pick& pick) {
  picks_[pair] = pick;
  for (int i = 0; i < pairs_list_->count(); ++i) {
    QListWidgetItem* item = pairs_list_->item(i);
    if (pair_id_for_item(item) == pair) {
      refresh_pair_item(item);
      if (item == pairs_list_->currentItem()) {
        sync_current_pair_controls();
      }
      break;
    }
  }
  update_progress();
}

void BlindWidget::trigger_save_draft() {
  if (save_btn_) save_btn_->click();
}

void BlindWidget::trigger_submit() {
  if (submit_btn_) submit_btn_->click();
}

void BlindWidget::trigger_reveal() {
  if (reveal_btn_) reveal_btn_->click();
}

void BlindWidget::set_reveal(const Reveal& reveal) {
  QString text = QString::fromStdString(reveal.note + "\n");
  for (const auto& p : reveal.pairs) {
    text += QString::fromStdString(p.pair + ": left_is=" + p.left_is + " variant=" + p.variant +
                                   " seed=" + p.seed) +
            "\n";
  }
  text += QString::fromStdString(reveal.csv);
  reveal_view_->setPlainText(text);
}

void BlindWidget::save(bool submit) {
  (void)submit;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_ || pack_.empty()) return;
  const std::string reviewer = reviewer_edit_->text().trimmed().toStdString();
  if (reviewer.empty()) {
    set_error_text("reviewer name required");
    return;
  }
  const auto payload = build_review_payload(reviewer, info_.choices, picks_, submit);
  const QJsonObject obj = QJsonDocument::fromJson(
                              QString::fromStdString(json_lite::dump(payload)).toUtf8())
                              .object();
  api_->post_json(QString::fromStdString("/blind/" + pack_ + "/review"), obj,
                  [this, submit](const ApiResponse& resp) {
                    if (!resp.ok) {
                      in_flight_ = 0;
                      status_strip_->set_error(resp.error.isEmpty() ?
                          QStringLiteral("Cannot reach the control server") : resp.error);
                      set_error_text("save failed: " + resp.error);
                      return;
                    }
                    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
                    set_error_text(QString());
                    sealed_ = resp.json.object().value("submitted").toBool();
                    status_label_->setText(submit ? "Review submitted and locked."
                                                  : "Draft saved.");
                  });
#endif
}

#if RP_DASHBOARD_BLIND_HAS_SCREEN_IFACE
BlindScreen::BlindScreen(QWidget* parent) { widget_ = new BlindWidget(parent); }

rp::dashboard::ScreenDescriptor BlindScreen::descriptor() const {
  return {"blind", "Blind", "Art Review",
          "Blind A/B comparisons and randomized best-of-4 pick sheets"};
}

void BlindScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void BlindScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload_packs(); }

std::vector<rp::dashboard::ScreenCommand> BlindScreen::commands() {
  if (!widget_) return {};
  return {
      {"blind.reload", "Reload Blind Packs", "Blind", "F5", "refresh packs list",
       [this]() { if (widget_) widget_->reload_packs(); }},
      {"blind.save_draft", "Save Blind Draft", "Blind", "", "draft save picks",
       [this]() { if (widget_) widget_->trigger_save_draft(); }},
      {"blind.submit", "Submit Blind Review", "Blind", "", "submit seal lock review",
       [this]() { if (widget_) widget_->trigger_submit(); }},
      {"blind.reveal", "Reveal Pack", "Blind", "", "reveal unblind csv results",
       [this]() { if (widget_) widget_->trigger_reveal(); }},
  };
}

std::vector<rp::dashboard::ShortcutHint> BlindScreen::shortcuts() const {
  return {
      {"↑ / ↓", "Move between pairs in the active blind pack", "Blind A/B"},
      {"Alt+↑ / Alt+↓", "Previous / next pair from any control on Blind", "Blind A/B"},
      {"Enter", "Commit note edit on the current pair", "Blind A/B"},
  };
}
#endif

}  // namespace rp::dashboard::blind
