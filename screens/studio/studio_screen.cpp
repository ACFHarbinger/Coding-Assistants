#include "studio_screen.hpp"

#include <QComboBox>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPointer>
#include <QPushButton>
#include <QRandomGenerator>
#include <QSpinBox>
#include <QSplitter>
#include <QTextEdit>
#include <QUrl>
#include <QVBoxLayout>

namespace rp::dashboard::studio {

StudioWidget::StudioWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
    update_buttons();
}

void StudioWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    auto* splitter = new QSplitter(Qt::Horizontal, this);

    // Left: Asset board editor
    auto* left_box = new QGroupBox("Asset Studio (Human Accepts Every Prompt)", splitter);
    auto* form = new QFormLayout(left_box);
    form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);

    asset_edit_ = new QLineEdit(left_box);
    asset_edit_->setPlaceholderText("e.g. charlotte_portrait_01");
    form->addRow("Asset ID", asset_edit_);

    workflow_combo_ = new QComboBox(left_box);
    workflow_combo_->setEditable(true);
    workflow_combo_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    workflow_combo_->setMinimumContentsLength(22);
    form->addRow("Workflow", workflow_combo_);

    brief_edit_ = new QTextEdit(left_box);
    brief_edit_->setMaximumHeight(80);
    form->addRow("Brief", brief_edit_);

    auto* seed_row = new QHBoxLayout();
    seed_spin_ = new QSpinBox(left_box);
    seed_spin_->setRange(0, static_cast<int>(kMaxSeed));
    seed_spin_->setValue(1);
    auto* rand_btn = new QPushButton("Randomize", left_box);
    seed_row->addWidget(seed_spin_, 1);
    seed_row->addWidget(rand_btn);
    form->addRow("Seed", seed_row);

    prompt_edit_ = new QTextEdit(left_box);
    prompt_edit_->setMinimumHeight(110);
    form->addRow("Prompt", prompt_edit_);

    auto* btn_row1 = new QHBoxLayout();
    save_board_btn_ = new QPushButton("Save Board", left_box);
    save_var_btn_ = new QPushButton("Save Human Variant", left_box);
    assist_btn_ = new QPushButton("Assist", left_box);
    btn_row1->addWidget(save_board_btn_);
    btn_row1->addWidget(save_var_btn_);
    btn_row1->addWidget(assist_btn_);
    form->addRow("", btn_row1);

    auto* btn_row2 = new QHBoxLayout();
    accept_btn_ = new QPushButton("Accept Variant", left_box);
    accept_queue_btn_ = new QPushButton("Accept && Queue", left_box);
    btn_row2->addWidget(accept_btn_);
    btn_row2->addWidget(accept_queue_btn_);
    form->addRow("", btn_row2);

    job_label_ = new QLabel(left_box);
    form->addRow("Queued Job", job_label_);

    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    {
        auto* top_lay = qobject_cast<QVBoxLayout*>(layout());
        if (top_lay) top_lay->insertWidget(0, status_strip_);
    }
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { refresh_all(); });
    status_label_ = new QLabel(left_box);
    status_label_->setWordWrap(true);
    form->addRow("", status_label_);
    splitter->addWidget(left_box);

    // Right: Boards & Variants list
    auto* right_box = new QGroupBox("Boards && Variants", splitter);
    auto* right_lay = new QVBoxLayout(right_box);

    auto* flt_row = new QHBoxLayout();
    filter_edit_ = new QLineEdit(right_box);
    filter_edit_->setPlaceholderText("Filter boards by asset_id, workflow, status, brief…");
    auto* refresh_btn = new QPushButton("Refresh", right_box);
    flt_row->addWidget(filter_edit_, 1);
    flt_row->addWidget(refresh_btn);
    right_lay->addLayout(flt_row);

    boards_list_ = new QListWidget(right_box);
    right_lay->addWidget(boards_list_, 2);

    right_lay->addWidget(new QLabel("Variants (select to accept):", right_box));
    variants_list_ = new QListWidget(right_box);
    right_lay->addWidget(variants_list_, 1);
    splitter->addWidget(right_box);

    splitter->setStretchFactor(0, 5);
    splitter->setStretchFactor(1, 5);
    root->addWidget(splitter, 1);

    connect(rand_btn, &QPushButton::clicked, this, &StudioWidget::on_randomize_seed);
    connect(save_board_btn_, &QPushButton::clicked, this, &StudioWidget::on_save_board);
    connect(save_var_btn_, &QPushButton::clicked, this, &StudioWidget::on_save_variant);
    connect(assist_btn_, &QPushButton::clicked, this, &StudioWidget::on_assist);
    connect(accept_btn_, &QPushButton::clicked, this, [this]() { on_accept_variant(false); });
    connect(accept_queue_btn_, &QPushButton::clicked, this, [this]() { on_accept_variant(true); });
    connect(refresh_btn, &QPushButton::clicked, this, &StudioWidget::refresh_all);
    connect(filter_edit_, &QLineEdit::textChanged, this, &StudioWidget::on_filter_changed);
    connect(boards_list_, &QListWidget::currentRowChanged, this, &StudioWidget::on_board_selected);
    connect(variants_list_, &QListWidget::currentRowChanged, this, &StudioWidget::on_variant_selected);
}

void StudioWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_STUDIO_HAS_API_CLIENT
void StudioWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void StudioWidget::set_status(const QString& msg, bool is_error) {
    status_label_->setStyleSheet(is_error ? "color: #d9534f;" : "");
    status_label_->setText(msg);
    emit status_message(msg);
}

void StudioWidget::get_raw(const std::string& path,
                           std::function<void(bool, const QByteArray&, const QString&)> cb) {
    QPointer<StudioWidget> guard(this);
#if RP_STUDIO_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path), [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
            if (guard) cb(r.ok, r.raw_body, r.error);
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, bytes, err);
    });
}

void StudioWidget::post_json_val(const std::string& path, const JsonValue& payload,
                                 std::function<void(bool, const std::string&, const QString&)> cb) {
    const std::string raw = rp::dashboard::extract::json_stringify(payload);
    QPointer<StudioWidget> guard(this);
#if RP_STUDIO_HAS_API_CLIENT
    if (api_) {
        const auto doc = QJsonDocument::fromJson(QByteArray::fromStdString(raw));
        api_->post_json(QString::fromStdString(path), doc.object(),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body.toStdString(), r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.post(req, QByteArray::fromStdString(raw));
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string body = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, body, err);
    });
}

void StudioWidget::refresh_all() {
    status_strip_->set_loading(QStringLiteral("Loading studio boards…"));
    ++in_flight_;
    ++in_flight_;
    get_raw(workflows_list_path(), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            --in_flight_;
            return;  // the boards handler reports the strip error
        }
        if (!ok) {
            set_status("Failed to load workflows: " + err, true);
            return;
        }
        apply_workflows_json(bytes.toStdString());
    });
    get_raw(boards_list_path(), [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            in_flight_ = 0;
            set_status("Failed to load boards: " + err, true);
            status_strip_->set_error(QStringLiteral("Failed to load boards: %1").arg(err));
            return;
        }
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
        apply_boards_json(bytes.toStdString());
        set_status(QString("Loaded %1 studio board(s).").arg(boards_.size()));
        if (!pending_status_.isEmpty()) {
          set_status(pending_status_);
          pending_status_.clear();
        }
    });
}

void StudioWidget::apply_workflows_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    workflows_ = parse_workflows_response(v);
    rebuild_workflows_combo();
}

void StudioWidget::apply_boards_json(const std::string& body) {
    JsonValue v;
    if (!rp::dashboard::extract::json_parse(body, v)) return;
    boards_ = parse_boards_response(v);
    rebuild_boards_list();
    rebuild_variants_list();
    update_buttons();
}

void StudioWidget::rebuild_workflows_combo() {
    const std::string cur = workflow_combo_->currentText().trimmed().toStdString();
    const auto choices = effective_workflow_choices(workflows_, cur);
    workflow_combo_->blockSignals(true);
    workflow_combo_->clear();
    for (const auto& wf : choices) workflow_combo_->addItem(QString::fromStdString(wf));
    if (!cur.empty()) workflow_combo_->setCurrentText(QString::fromStdString(cur));
    else if (!choices.empty()) workflow_combo_->setCurrentIndex(0);
    workflow_combo_->blockSignals(false);
}

void StudioWidget::rebuild_boards_list() {
    filtered_boards_ = filter_boards(boards_, filter_edit_->text().toStdString());
    boards_list_->blockSignals(true);
    boards_list_->clear();
    int restore_row = -1;
    for (size_t i = 0; i < filtered_boards_.size(); ++i) {
        const auto& b = filtered_boards_[i];
        auto* item = new QListWidgetItem(
            QString("[%1] %2 · %3")
                .arg(QString::fromStdString(b.status),
                     QString::fromStdString(b.asset_id.empty() ? b.id : b.asset_id),
                     QString::fromStdString(b.workflow)),
            boards_list_);
        item->setData(Qt::UserRole, QString::fromStdString(b.id));
        if (b.id == selected_board_id_) restore_row = static_cast<int>(i);
    }
    boards_list_->blockSignals(false);
    if (restore_row >= 0) boards_list_->setCurrentRow(restore_row);
}

void StudioWidget::rebuild_variants_list() {
    variants_list_->blockSignals(true);
    variants_list_->clear();
    int restore_row = -1;
    const auto board = find_board(boards_, selected_board_id_);
    if (board.has_value()) {
        for (size_t i = 0; i < board->variants.size(); ++i) {
            const auto& var = board->variants[i];
            auto* item = new QListWidgetItem(
                QString("%1 · %2 · %3")
                    .arg(QString::fromStdString(var.source),
                         var.accepted ? "accepted" : "open",
                         QString::fromStdString(var.id.substr(0, std::min<size_t>(8, var.id.size())))),
                variants_list_);
            item->setData(Qt::UserRole, QString::fromStdString(var.id));
            item->setToolTip(QString::fromStdString(var.prompt));
            if (var.id == selected_variant_id_) restore_row = static_cast<int>(i);
        }
        if (restore_row < 0 && !board->variants.empty()) {
            restore_row = static_cast<int>(board->variants.size() - 1);
            selected_variant_id_ = board->variants.back().id;
        } else if (board->variants.empty()) {
            selected_variant_id_.clear();
        }
    } else {
        selected_variant_id_.clear();
    }
    variants_list_->blockSignals(false);
    if (restore_row >= 0) {
        variants_list_->blockSignals(true);
        variants_list_->setCurrentRow(restore_row);
        variants_list_->blockSignals(false);
    }
}

void StudioWidget::update_buttons() {
    const bool has_board = !selected_board_id_.empty();
    const bool has_var = !selected_variant_id_.empty();
    save_var_btn_->setEnabled(has_board);
    assist_btn_->setEnabled(has_board);
    accept_btn_->setEnabled(has_board && has_var);
    accept_queue_btn_->setEnabled(has_board && has_var);
}

void StudioWidget::on_randomize_seed() {
    seed_spin_->setValue(static_cast<int>(QRandomGenerator::global()->bounded(100000000, 999999999)));
}

void StudioWidget::on_save_board() {
    BoardDraft draft;
    draft.asset_id = asset_edit_->text().trimmed().toStdString();
    draft.workflow = workflow_combo_->currentText().trimmed().toStdString();
    draft.brief = brief_edit_->toPlainText().toStdString();
    draft.prompt = prompt_edit_->toPlainText().toStdString();
    draft.seed = seed_spin_->value();

    const std::string err = validate_board_draft(draft);
    if (!err.empty()) {
        set_status(QString::fromStdString(err), true);
        return;
    }

    post_json_val(create_board_path(), build_create_board_payload(draft),
                  [this](bool ok, const std::string& body, const QString& req_err) {
                      if (!ok) {
                          set_status("Save board failed: " + req_err, true);
                          return;
                      }
                      JsonValue v;
                      if (rp::dashboard::extract::json_parse(body, v)) {
                          const auto created = StudioBoard::from_json(v);
                          selected_board_id_ = created.id;
                          selected_variant_id_.clear();
                      }
                      job_label_->clear();
                      set_status("Board saved.");
                      refresh_all();
                  });
}

void StudioWidget::on_save_variant() {
    if (selected_board_id_.empty()) return;
    const std::string prompt = prompt_edit_->toPlainText().toStdString();
    const std::string err = validate_prompt_text(prompt);
    if (!err.empty()) {
        set_status(QString::fromStdString(err), true);
        return;
    }
    post_json_val(add_variant_path(selected_board_id_), build_add_variant_payload(prompt),
                  [this](bool ok, const std::string& body, const QString& req_err) {
                      if (!ok) {
                          set_status("Save human variant failed: " + req_err, true);
                          return;
                      }
                      selected_variant_id_.clear();
                      JsonValue v;
                      if (rp::dashboard::extract::json_parse(body, v)) {
                          const auto updated = StudioBoard::from_json(v);
                          if (!updated.id.empty() && !updated.variants.empty()) {
                              selected_variant_id_ = updated.variants.back().id;
                          }
                      }
                      // The boards reload overwrites the status line with
                      // "Loaded N studio board(s)."; queue the confirmation so
                      // it is re-applied after that refresh lands (#245).
                      pending_status_ = "Human variant saved.";
                      refresh_all();
                  });
}

void StudioWidget::on_assist() {
    if (selected_board_id_.empty()) return;
    post_json_val(assist_board_path(selected_board_id_), build_assist_payload(),
                  [this](bool ok, const std::string& body, const QString& req_err) {
                      if (!ok) {
                          set_status("Assist failed: " + req_err, true);
                          return;
                      }
                      JsonValue v;
                      if (rp::dashboard::extract::json_parse(body, v)) {
                          const auto reply = AssistReply::from_json(v);
                          if (!reply.suggestion.text.empty()) {
                              prompt_edit_->setPlainText(QString::fromStdString(reply.suggestion.text));
                          }
                          if (reply.suggestion.available) {
                              set_status("Suggestion placed in prompt. Save or accept it if you want to keep it.");
                          } else {
                              set_status(QString::fromStdString(
                                             reply.suggestion.error.empty()
                                                 ? "Local model is not answering."
                                                 : reply.suggestion.error),
                                         true);
                          }
                      }
                      refresh_all();
                  });
}

void StudioWidget::on_accept_variant(bool queue) {
    if (selected_board_id_.empty() || selected_variant_id_.empty()) return;
    post_json_val(accept_variant_path(selected_board_id_),
                  build_accept_payload(selected_variant_id_, queue),
                  [this, queue](bool ok, const std::string& body, const QString& req_err) {
                      if (!ok) {
                          set_status("Accept variant failed: " + req_err, true);
                          return;
                      }
                      JsonValue v;
                      if (rp::dashboard::extract::json_parse(body, v)) {
                          const auto reply = AcceptReply::from_json(v);
                          job_label_->setText(QString::fromStdString(reply.job_id));
                          set_status(queue && !reply.job_id.empty() ? "Accepted and queued."
                                                                    : "Variant accepted.");
                      }
                      refresh_all();
                  });
}

void StudioWidget::on_board_selected() {
    auto* item = boards_list_->currentItem();
    if (!item) return;
    selected_board_id_ = item->data(Qt::UserRole).toString().toStdString();
    selected_variant_id_.clear();
    if (const auto board = find_board(boards_, selected_board_id_)) {
        asset_edit_->setText(QString::fromStdString(board->asset_id));
        rebuild_workflows_combo();
        workflow_combo_->setCurrentText(QString::fromStdString(board->workflow));
        brief_edit_->setPlainText(QString::fromStdString(board->brief));
        prompt_edit_->setPlainText(QString::fromStdString(board->prompt));
        seed_spin_->setValue(static_cast<int>(std::clamp<int64_t>(board->seed, 0, kMaxSeed)));
        job_label_->setText(QString::fromStdString(board->job_id));
    }
    rebuild_variants_list();
    update_buttons();
}

void StudioWidget::on_variant_selected() {
    auto* item = variants_list_->currentItem();
    if (!item) return;
    selected_variant_id_ = item->data(Qt::UserRole).toString().toStdString();
    if (const auto board = find_board(boards_, selected_board_id_)) {
        for (const auto& var : board->variants) {
            if (var.id == selected_variant_id_) {
                prompt_edit_->setPlainText(QString::fromStdString(var.prompt));
                break;
            }
        }
    }
    update_buttons();
}

void StudioWidget::on_filter_changed() {
    rebuild_boards_list();
}

#if RP_STUDIO_HAS_CORE_SCREEN
StudioScreen::StudioScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor StudioScreen::descriptor() const {
    return {
        "studio",
        "Studio",
        "Creation & Pipeline",
        "Asset prompt boards, human variants, optional local-model assist, and accept/queue",
    };
}

QWidget* StudioScreen::widget() {
    if (!widget_) widget_ = new StudioWidget(parent_);
    return widget_;
}

void StudioScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new StudioWidget(parent_);
#if RP_STUDIO_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &StudioWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void StudioScreen::on_activated(const rp::dashboard::NavigationRequest& /*request*/) {
    if (!widget_) return;
#if RP_STUDIO_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    widget_->refresh_all();
}

void StudioScreen::on_deactivated() {}
#endif

}  // namespace rp::dashboard::studio
