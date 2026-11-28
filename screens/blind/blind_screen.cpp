#include "blind_screen.hpp"

#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::blind {

BlindWidget::BlindWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BlindWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload_packs(); });
  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);

  auto* top = new QHBoxLayout();
  packs_box_ = new QComboBox(this);
  reviewer_edit_ = new QLineEdit(this);
  reviewer_edit_->setPlaceholderText("reviewer name");
  top->addWidget(new QLabel("Pack", this));
  top->addWidget(packs_box_, 1);
  top->addWidget(new QLabel("Reviewer", this));
  top->addWidget(reviewer_edit_, 1);
  layout->addLayout(top);

  pairs_list_ = new QListWidget(this);
  pairs_list_->setMaximumHeight(140);
  layout->addWidget(pairs_list_);

  auto* pick_row = new QHBoxLayout();
  choice_box_ = new QComboBox(this);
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
  layout->addWidget(status_label_);
  reveal_view_ = new QTextEdit(this);
  reveal_view_->setReadOnly(true);
  layout->addWidget(reveal_view_);

  connect(packs_box_, &QComboBox::currentTextChanged, this, [this](const QString& name) {
    if (!name.isEmpty()) load_info(name.toStdString());
  });
  connect(pairs_list_, &QListWidget::currentTextChanged, this, [this](const QString& pair) {
    if (pair.isEmpty()) return;
    const auto it = picks_.find(pair.toStdString());
    if (it != picks_.end()) {
      choice_box_->setCurrentIndex(static_cast<int>(it->second.choice));
      note_edit_->setText(QString::fromStdString(it->second.note));
    } else {
      choice_box_->setCurrentIndex(static_cast<int>(Choice::CannotTell));
      note_edit_->clear();
    }
  });
  auto store_pick = [this] {
    const auto pair = pairs_list_->currentItem() ? pairs_list_->currentItem()->text().toStdString() : "";
    if (pair.empty()) return;
    Pick p;
    p.choice = static_cast<Choice>(choice_box_->currentIndex());
    p.note = note_edit_->text().toStdString();
    picks_[pair] = p;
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
                        error_label_->setText("reveal failed: " + resp.error);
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
}

void BlindWidget::set_api(ApiClient* api) { api_ = api; }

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
      error_label_->setText("packs failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    error_label_->clear();
    std::vector<std::string> packs;
    if (parse_pack_list(root, packs)) {
      if (packs.empty()) {
        error_label_->setText("No blind packs yet: build one from Stitch (blind A/B) first.");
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
  pack_ = pack;
  reveal_view_->clear();
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json(QString::fromStdString("/blind/" + pack), [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      error_label_->setText("pack failed: " + resp.error);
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
  for (const auto& p : info.pairs) pairs_list_->addItem(QString::fromStdString(p));
  if (!info.pairs.empty()) pairs_list_->setCurrentRow(0);
  status_label_->setText(QString::fromStdString(
      std::to_string(info.pairs.size()) + " pairs · " +
      std::to_string(info.reviewers.size()) + " reviewers · " +
      (info.revealed ? "revealed" : "blind")));
}

void BlindWidget::set_pick(const std::string& pair, const Pick& pick) { picks_[pair] = pick; }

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
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_ || pack_.empty()) return;
  const std::string reviewer = reviewer_edit_->text().trimmed().toStdString();
  if (reviewer.empty()) {
    error_label_->setText("reviewer name required");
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
                      error_label_->setText("save failed: " + resp.error);
                      return;
                    }
                    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
                    error_label_->clear();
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
          "Blind A/B stitch comparison: pair picks, review drafts, reveal CSV"};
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
      {"Enter", "Commit note edit on the current pair", "Blind A/B"},
  };
}
#endif

}  // namespace rp::dashboard::blind
