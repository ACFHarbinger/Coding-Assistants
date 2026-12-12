#include "screens/credit/credit_panel.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QVBoxLayout>
#include <limits>

#include "net/api_client.hpp"

namespace rp::dashboard {
CreditPanel::CreditPanel(ApiClient* api, QWidget* parent) : QWidget(parent), api_(api) {
  auto* layout = new QVBoxLayout(this);
  auto* header = new QHBoxLayout;
  balance_ = new QLabel(tr("Balance unavailable"), this);
  balance_->setObjectName("creditBalance");
  balance_->setTextFormat(Qt::PlainText);
  refresh_ = new QPushButton(tr("Refresh balance"), this);
  header->addWidget(balance_, 1);
  header->addWidget(refresh_);
  layout->addLayout(header);

  auto* form = new QFormLayout;
  image_ = new QLineEdit(this);
  image_->setObjectName("creditImage");
  image_->setPlaceholderText(tr("Server path to a registered T0 or T1 still"));
  brief_ = new QPlainTextEdit(this);
  brief_->setObjectName("creditBrief");
  brief_->setMaximumHeight(100);
  brief_->setPlaceholderText(tr("For example, check the silhouette and palette."));
  provider_ = new QComboBox(this);
  provider_->setObjectName("creditProvider");
  provider_->addItem("Anthropic", "anthropic");
  provider_->addItem("OpenAI", "openai");
  model_ = new QLineEdit(this);
  model_->setObjectName("creditModel");
  model_->setPlaceholderText(tr("Use the configured default"));
  effort_ = new QLineEdit(this);
  effort_->setObjectName("creditEffort");
  effort_->setPlaceholderText(tr("Provider default"));
  tokens_ = new QSpinBox(this);
  tokens_->setObjectName("creditTokens");
  tokens_->setRange(1, std::numeric_limits<int>::max());
  tokens_->setValue(800);
  form->addRow(tr("Image"), image_);
  form->addRow(tr("Brief"), brief_);
  form->addRow(tr("Provider"), provider_);
  form->addRow(tr("Model"), model_);
  form->addRow(tr("Reasoning effort"), effort_);
  form->addRow(tr("Maximum output tokens"), tokens_);
  layout->addLayout(form);

  auto* actions = new QHBoxLayout;
  paid_ = new QCheckBox(tr("Allow one paid call"), this);
  paid_->setObjectName("creditPaid");
  submit_ = new QPushButton(this);
  submit_->setObjectName("creditSubmit");
  actions->addWidget(paid_);
  actions->addStretch();
  actions->addWidget(submit_);
  layout->addLayout(actions);
  result_ = new QPlainTextEdit(this);
  result_->setObjectName("creditResult");
  result_->setReadOnly(true);
  layout->addWidget(result_, 1);

  connect(refresh_, &QPushButton::clicked, this, &CreditPanel::refresh_balance);
  connect(submit_, &QPushButton::clicked, this, &CreditPanel::submit);
  connect(image_, &QLineEdit::textChanged, this, &CreditPanel::update_actions);
  connect(brief_, &QPlainTextEdit::textChanged, this, &CreditPanel::update_actions);
  connect(paid_, &QCheckBox::toggled, this, &CreditPanel::update_actions);
  update_actions();
}

void CreditPanel::update_actions() {
  const bool ready = api_ && !reading_balance_ && !submitting_;
  refresh_->setEnabled(ready);
  paid_->setEnabled(ready);
  submit_->setText(paid_->isChecked() ? tr("Review paid call…") : tr("Plan critique"));
  submit_->setEnabled(ready && !image_->text().trimmed().isEmpty() &&
                      !brief_->toPlainText().trimmed().isEmpty());
}

void CreditPanel::show_balance(const QJsonObject& data) {
  if (!data["left_usd"].isDouble() || !data["spent_usd"].isDouble() ||
      !data["calls"].isDouble()) {
    balance_->setText(tr("Invalid balance response"));
    return;
  }
  QString summary = tr("$%1 remaining · $%2 estimated spend · %3 calls")
                        .arg(data["left_usd"].toDouble(), 0, 'f', 4)
                        .arg(data["spent_usd"].toDouble(), 0, 'f', 4)
                        .arg(data["calls"].toInt());
  if (data["pending"].toInt() > 0) {
    summary += tr(" · $%1 reserved for %2 pending").arg(data["reserved_usd"].toDouble(), 0, 'f', 4)
                   .arg(data["pending"].toInt());
  }
  balance_->setText(summary);
}

void CreditPanel::refresh_balance() {
  if (!api_ || reading_balance_ || submitting_) return;
  reading_balance_ = true;
  update_actions();
  ApiRequest request;
  request.path = "/credit/balance";
  request.timeout_ms = 15000;
  api_->send(request, this, [this](const ApiResponse& reply) {
    reading_balance_ = false;
    if (reply.ok) show_balance(reply.json.object());
    else balance_->setText(tr("Balance unavailable — %1").arg(reply.error));
    update_actions();
  });
}

void CreditPanel::submit() {
  if (!submit_->isEnabled()) return;
  const bool live = paid_->isChecked();
  const QString image = image_->text().trimmed();
  const QString provider = provider_->currentData().toString();
  const QString model = model_->text().trimmed();
  QJsonObject payload{{"image", image}, {"brief", brief_->toPlainText().trimmed()},
                      {"provider", provider}, {"max_tokens", tokens_->value()}, {"live", live}};
  if (!model.isEmpty()) payload["model"] = model;
  if (!effort_->text().trimmed().isEmpty()) payload["effort"] = effort_->text().trimmed();
  if (live) {
    paid_->setChecked(false);
    QMessageBox confirm(QMessageBox::Question, tr("Send paid critique?"),
                        tr("Send %1 and its brief to %2 (%3), with up to %4 output tokens? "
                           "This call can spend API credit.")
                            .arg(image, provider, model.isEmpty() ? tr("configured default") : model)
                            .arg(tokens_->value()),
                        QMessageBox::Yes | QMessageBox::Cancel, this);
    confirm.setTextFormat(Qt::PlainText);
    confirm.setDefaultButton(QMessageBox::Cancel);
    confirm.setEscapeButton(QMessageBox::Cancel);
    if (confirm.exec() != QMessageBox::Yes) return;
  }
  submitting_ = true;
  update_actions();
  result_->setPlainText(live ? tr("Waiting for the paid critique…") : tr("Preparing the plan…"));
  ApiRequest request;
  request.verb = "POST";
  request.path = "/credit/critique";
  request.content_type = "application/json";
  request.body = QJsonDocument(payload).toJson(QJsonDocument::Compact);
  request.timeout_ms = 150000;
  api_->send(request, this, [this, live](const ApiResponse& reply) {
    submitting_ = false;
    const auto data = reply.json.object();
    if (!reply.ok) {
      result_->setPlainText(live && reply.timed_out
          ? tr("The paid request timed out. Refresh the balance before sending it again.")
          : reply.error);
    } else if (!data["live"].isBool() || data["live"].toBool() != live ||
               !data["model"].isString()) {
      result_->setPlainText(tr("Unexpected critique response from the control server."));
    } else {
      show_balance(data["balance"].toObject());
      if (live) {
        result_->setPlainText(tr("%1 · estimated cost $%2\n\n%3")
            .arg(data["model"].toString())
            .arg(data["cost_usd"].toDouble(), 0, 'f', 6)
            .arg(data["text"].toString()));
      } else {
        result_->setPlainText(tr("Dry run · %1 · %2\n%3 · up to %4 output tokens")
            .arg(data["provider"].toString(), data["model"].toString(), data["image"].toString())
            .arg(data["max_tokens"].toInt()));
        const QString prompt = data["outbound_prompt"].toString();
        if (!prompt.isEmpty()) result_->appendPlainText("\n" + prompt);
      }
    }
    update_actions();
  });
}
}  // namespace rp::dashboard
