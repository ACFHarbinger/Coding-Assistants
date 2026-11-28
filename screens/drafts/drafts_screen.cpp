// Qt 6 Widgets Drafts screen (#229).
#include "drafts_screen.hpp"

#include <QColor>
#include <QHBoxLayout>
#include <QListWidgetItem>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <utility>

#include "../extract/options/json_util.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::drafts {

DraftsWidget::DraftsWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void DraftsWidget::set_control_endpoint(const QString& base_url) {
  base_url_ = base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
}

void DraftsWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading drafts…"));
  ++in_flight_;
  get_json(QStringLiteral("/workflows"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    workflows_.clear();
    // The workflows list is small and stable: reuse the JSON core parser via
    // a drafts-shaped parse would be wrong, so parse inline with json_util.
    rp::dashboard::extract::JsonValue root;
    if (rp::dashboard::extract::json_parse(QString::fromUtf8(body).toStdString(), root) &&
        root.is_object()) {
      if (const auto* list = root.find("workflows"); list != nullptr && list->is_array()) {
        for (const auto& entry : *list->as_array()) {
          if (entry.is_string()) workflows_.push_back(entry.as_string());
        }
      }
    }
    workflow_combo_->clear();
    for (const std::string& workflow : workflows_)
      workflow_combo_->addItem(QString::fromStdString(workflow));
  });
  ++in_flight_;
  get_json(QStringLiteral("/drafts"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    std::vector<Draft> parsed;
    if (!parse_drafts_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /drafts"));
      return;
    }
    drafts_ = std::move(parsed);
    rebuild_list();
    emit drafts_loaded(static_cast<int>(drafts_.size()));
    if (drafts_.empty()) {
      status_strip_->set_empty(QStringLiteral("No drafts yet"),
                               QStringLiteral("Write a title and prompt on the left and press "
                                              "\"Save draft\"; the local 9B model can assist with wording."));
    }
  });
}

void DraftsWidget::build_ui() {
  auto* root = new QHBoxLayout(this);
  auto* strip_wrap = new QVBoxLayout();
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  strip_wrap->addWidget(status_strip_);
  root->addItem(strip_wrap);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  // Left: the draft form.
  auto* form = new QWidget(this);
  auto* form_layout = new QVBoxLayout(form);
  form_layout->addWidget(new QLabel(QStringLiteral("Draft"), form));
  auto* hint = new QLabel(
      QStringLiteral("Assist asks the local 9B server for wording and leaves it in the box. "
                     "Nothing is queued until you accept."),
      form);
  hint->setWordWrap(true);
  form_layout->addWidget(hint);
  form_layout->addWidget(new QLabel(QStringLiteral("Title"), form));
  title_edit_ = new QLineEdit(form);
  form_layout->addWidget(title_edit_);
  form_layout->addWidget(new QLabel(QStringLiteral("Workflow"), form));
  workflow_combo_ = new QComboBox(form);
  form_layout->addWidget(workflow_combo_);
  form_layout->addWidget(new QLabel(QStringLiteral("Asset id"), form));
  asset_edit_ = new QLineEdit(form);
  form_layout->addWidget(asset_edit_);
  form_layout->addWidget(new QLabel(QStringLiteral("Seed"), form));
  auto* seed_row = new QHBoxLayout();
  seed_spin_ = new QSpinBox(form);
  seed_spin_->setRange(0, 2147483647);
  seed_spin_->setValue(1);
  auto* randomize = new QPushButton(QStringLiteral("Randomize"), form);
  seed_row->addWidget(seed_spin_, /*stretch*/ 1);
  seed_row->addWidget(randomize);
  form_layout->addLayout(seed_row);
  form_layout->addWidget(new QLabel(QStringLiteral("Prompt"), form));
  prompt_edit_ = new QPlainTextEdit(form);
  prompt_edit_->setMinimumHeight(120);
  form_layout->addWidget(prompt_edit_);
  auto* buttons = new QHBoxLayout();
  save_btn_ = new QPushButton(QStringLiteral("Save draft"), form);
  assist_btn_ = new QPushButton(QStringLiteral("Assist"), form);
  accept_btn_ = new QPushButton(QStringLiteral("Accept into a job"), form);
  buttons->addWidget(save_btn_);
  buttons->addWidget(assist_btn_);
  buttons->addWidget(accept_btn_);
  form_layout->addLayout(buttons);
  status_label_ = new QLabel(form);
  status_label_->setWordWrap(true);
  form_layout->addWidget(status_label_);
  form_layout->addStretch(1);
  root->addWidget(form, /*stretch*/ 1);

  // Right: saved drafts.
  auto* saved = new QWidget(this);
  auto* saved_layout = new QVBoxLayout(saved);
  auto* saved_header = new QHBoxLayout();
  saved_header->addWidget(new QLabel(QStringLiteral("Saved"), saved));
  count_label_ = new QLabel(saved);
  saved_header->addWidget(count_label_);
  saved_header->addStretch(1);
  saved_layout->addLayout(saved_header);
  filter_edit_ = new QLineEdit(saved);
  filter_edit_->setPlaceholderText(QStringLiteral("Filter drafts by title, asset_id, workflow…"));
  filter_edit_->setClearButtonEnabled(true);
  saved_layout->addWidget(filter_edit_);
  drafts_list_ = new QListWidget(saved);
  saved_layout->addWidget(drafts_list_, /*stretch*/ 1);
  root->addWidget(saved, /*stretch*/ 1);

  connect(randomize, &QPushButton::clicked, this, [this] {
    seed_spin_->setValue(static_cast<int>(random_seed(rng_)));
  });
  connect(save_btn_, &QPushButton::clicked, this, [this] { save_draft(); });
  connect(assist_btn_, &QPushButton::clicked, this, [this] { assist(); });
  connect(accept_btn_, &QPushButton::clicked, this, [this] { accept_draft(); });
  connect(filter_edit_, &QLineEdit::textChanged, this, [this] { rebuild_list(); });
  connect(drafts_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    const std::string id = item->data(Qt::UserRole).toString().toStdString();
    for (const Draft& draft : drafts_) {
      if (draft.id == id) {
        selected_id_ = id;
        fill_form(draft);
        break;
      }
    }
  });
  connect(this, &DraftsWidget::error_occurred, this,
          [this](const QString& msg) { status_label_->setText(msg); });
  connect(this, &DraftsWidget::notice, this,
          [this](const QString& msg) { status_label_->setText(msg); });

  assist_btn_->setEnabled(false);
  accept_btn_->setEnabled(false);
}

void DraftsWidget::rebuild_list() {
  const std::vector<Draft> shown = filter_drafts(drafts_, filter_edit_->text().toStdString());
  drafts_list_->clear();
  for (const Draft& draft : shown) {
    auto* item = new QListWidgetItem(
        QStringLiteral("%1 · %2").arg(QString::fromStdString(draft.status),
                                      QString::fromStdString(draft.title)),
        drafts_list_);
    item->setData(Qt::UserRole, QString::fromStdString(draft.id));
    if (draft.status == QStringLiteral("accepted").toStdString())
      item->setForeground(QColor(QStringLiteral("#9ece6a")));
  }
  count_label_->setText(QStringLiteral("%1 / %2").arg(shown.size()).arg(drafts_.size()));
}

void DraftsWidget::fill_form(const Draft& draft) {
  title_edit_->setText(QString::fromStdString(draft.title));
  const int index = workflow_combo_->findText(QString::fromStdString(draft.workflow));
  if (index >= 0) workflow_combo_->setCurrentIndex(index);
  asset_edit_->setText(QString::fromStdString(draft.asset_id));
  seed_spin_->setValue(static_cast<int>(draft.seed));
  prompt_edit_->setPlainText(QString::fromStdString(draft.prompt));
  assist_btn_->setEnabled(true);
  accept_btn_->setEnabled(draft.status != QStringLiteral("accepted").toStdString());
}

void DraftsWidget::clear_form() {
  title_edit_->clear();
  asset_edit_->clear();
  seed_spin_->setValue(1);
  prompt_edit_->clear();
  selected_id_.clear();
  assist_btn_->setEnabled(false);
  accept_btn_->setEnabled(false);
}

void DraftsWidget::save_draft() {
  const std::string payload = build_create_draft_payload(
      title_edit_->text().toStdString(), workflow_combo_->currentText().toStdString(),
      asset_edit_->text().toStdString(), prompt_edit_->toPlainText().toStdString(),
      seed_spin_->value());
  post_json(QStringLiteral("/drafts"), payload, [this](const QByteArray& body) {
    Draft created;
    if (!parse_draft_json(QString::fromUtf8(body).toStdString(), created)) {
      emit error_occurred(QStringLiteral("could not parse the created draft"));
      return;
    }
    selected_id_ = created.id;
    emit notice(QStringLiteral("Draft saved."));
    reload();
  });
}

void DraftsWidget::assist() {
  if (selected_id_.empty()) return;
  const std::string payload =
      build_assist_payload(9933, prompt_edit_->toPlainText().toStdString());
  post_json(QStringLiteral("/drafts/%1/assist").arg(QString::fromStdString(selected_id_)),
            payload, [this](const QByteArray& body) {
              AssistResult result;
              if (!parse_assist_json(QString::fromUtf8(body).toStdString(), result)) {
                emit error_occurred(QStringLiteral("could not parse the assist reply"));
                return;
              }
              if (result.available && !result.text.empty())
                prompt_edit_->setPlainText(QString::fromStdString(result.text));
              emit notice(result.available
                              ? QStringLiteral(
                                    "Suggestion placed in the prompt. Save it if you want to keep it.")
                              : (result.error.empty()
                                     ? QStringLiteral("Local model is not answering.")
                                     : QString::fromStdString(result.error)));
            });
}

void DraftsWidget::accept_draft() {
  if (selected_id_.empty()) return;
  post_json(QStringLiteral("/drafts/%1/accept").arg(QString::fromStdString(selected_id_)),
            std::string("{}"),
            [this](const QByteArray& body) {
              AcceptResult result;
              if (!parse_accept_json(QString::fromUtf8(body).toStdString(), result)) {
                emit error_occurred(QStringLiteral("could not parse the accept reply"));
                return;
              }
              emit notice(QStringLiteral("Queued job %1.")
                              .arg(QString::fromStdString(result.job_id.substr(0, 8))));
              reload();
            });
}

void DraftsWidget::get_json(const QString& path, std::function<void(const QByteArray&)> on_ok) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  QNetworkReply* reply = nam_.get(request);
  connect(reply, &QNetworkReply::finished, this,
          [this, reply, path, on_ok = std::move(on_ok)] {
            const QByteArray body = reply->readAll();
            const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            reply->deleteLater();
            if (status >= 200 && status < 300) {
              on_ok(body);
            } else {
              in_flight_ = 0;
              const QString msg = status > 0
                  ? QStringLiteral("GET %1 failed (HTTP %2)").arg(path).arg(status)
                  : QStringLiteral("Cannot reach the control server (%1)").arg(reply->errorString());
              // Connection-level failures and 5xx paint the strip; plain 4xx on an
              // optional resource stays a local notice only (#252).
              if (status == 0 || status >= 500) status_strip_->set_error(msg);
              emit error_occurred(msg);
            }
          });
}

void DraftsWidget::post_json(const QString& path, const std::string& body,
                             std::function<void(const QByteArray&)> on_ok) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_.post(request, QByteArray::fromStdString(body));
  connect(reply, &QNetworkReply::finished, this,
          [this, reply, path, on_ok = std::move(on_ok)] {
            const QByteArray body_bytes = reply->readAll();
            const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            reply->deleteLater();
            if (status >= 200 && status < 300) {
              on_ok(body_bytes);
            } else {
              emit error_occurred(
                  QStringLiteral("%1 failed (%2)").arg(path).arg(status));
            }
          });
}

#if RP_DRAFTS_HAS_SCREEN_IFACE
DraftsScreen::DraftsScreen(QWidget* parent) : widget_(new DraftsWidget(parent)) {}

rp::dashboard::ScreenDescriptor DraftsScreen::descriptor() const {
  return {"drafts", "Drafts", "Creation & Pipeline",
          "Prompt drafts; the local 9B model may assist wording, the overseer accepts into a job."};
}

void DraftsScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  (void)ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
}

void DraftsScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  (void)request;
  widget_->reload();
}
#endif

}  // namespace rp::dashboard::drafts
