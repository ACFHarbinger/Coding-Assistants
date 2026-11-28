// Qt 6 Widgets Training screen (#229).
#include "training_screen.hpp"

#include <QApplication>
#include <QClipboard>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidgetItem>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QScrollArea>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <utility>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::training {

TrainingWidget::TrainingWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void TrainingWidget::set_control_endpoint(const QString& base_url) {
  base_url_ = base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
}

QString TrainingWidget::dataset_dir() const { return dataset_edit_->text(); }

void TrainingWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the pinned training plan…"));
  ++in_flight_;
  get_json(QStringLiteral("/training"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    TrainingPlan parsed;
    if (!parse_training_plan_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /training"));
      return;
    }
    plan_ = std::move(parsed);
    rebuild_plan_card();
    dataset_edit_->setText(QString::fromStdString(plan_.dataset_dir));
    load_browse(dataset_edit_->text());
    emit plan_loaded();
  });
  ++in_flight_;
  get_json(QStringLiteral("/training/networks"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    std::vector<NetworkVariant> parsed;
    if (!parse_networks_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /training/networks"));
      return;
    }
    networks_ = std::move(parsed);
    rebuild_network_cards();
    emit networks_loaded(static_cast<int>(networks_.size()));
    if (plan_.output_name.empty() && networks_.empty()) {
      status_strip_->set_empty(QStringLiteral("No pinned training plan"),
                               QStringLiteral("The plan comes from pipeline/src/train/lora; run a "
                                              "training setup to populate it."));
    }
  });
}

void TrainingWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  auto* intro = new QLabel(
      QStringLiteral("The dashboard does not launch training. These are pinned module plans only."),
      this);
  root->addWidget(intro);

  auto* columns = new QHBoxLayout();
  root->addLayout(columns, /*stretch*/ 1);

  auto* left_scroll = new QScrollArea(this);
  left_scroll->setWidgetResizable(true);
  auto* left = new QWidget(left_scroll);
  left->setLayout(new QVBoxLayout(left));
  networks_host_ = left;
  left_scroll->setWidget(left);
  columns->addWidget(left_scroll, /*stretch*/ 2);

  auto* right = new QWidget(this);
  auto* right_layout = new QVBoxLayout(right);
  plan_host_ = new QWidget(right);
  plan_host_->setLayout(new QVBoxLayout(plan_host_));
  right_layout->addWidget(plan_host_, /*stretch*/ 1);

  auto* dataset_group = new QFrame(right);
  dataset_group->setFrameShape(QFrame::StyledPanel);
  auto* dataset_layout = new QVBoxLayout(dataset_group);
  dataset_layout->addWidget(new QLabel(QStringLiteral("Dataset"), dataset_group));
  auto* dataset_row = new QHBoxLayout();
  dataset_edit_ = new QLineEdit(dataset_group);
  auto* browse_button = new QPushButton(QStringLiteral("Browse"), dataset_group);
  dataset_row->addWidget(dataset_edit_, /*stretch*/ 1);
  dataset_row->addWidget(browse_button);
  dataset_layout->addLayout(dataset_row);
  browse_path_label_ = new QLabel(dataset_group);
  browse_path_label_->setStyleSheet(QStringLiteral("color: #8a8078;"));
  dataset_layout->addWidget(browse_path_label_);
  directories_list_ = new QListWidget(dataset_group);
  dataset_layout->addWidget(directories_list_, /*stretch*/ 1);
  right_layout->addWidget(dataset_group, /*stretch*/ 1);
  columns->addWidget(right, /*stretch*/ 1);

  status_label_ = new QLabel(this);
  root->addWidget(status_label_);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->insertWidget(0, status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  connect(browse_button, &QPushButton::clicked, this, [this] {
    const QString path = dataset_edit_->text().isEmpty() ? browse_path_label_->text()
                                                         : dataset_edit_->text();
    load_browse(path);
  });
  connect(directories_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    const QString next =
        QString::fromStdString(join_browse_path(browse_path_label_->text().toStdString(),
                                                item->text().toStdString()));
    dataset_edit_->setText(next);
    load_browse(next);
  });
  connect(this, &TrainingWidget::error_occurred, this,
          [this](const QString& msg) { status_label_->setText(msg); });
}

void TrainingWidget::rebuild_network_cards() {
  QLayout* layout = networks_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Network plans"), networks_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  for (const NetworkVariant& variant : networks_) {
    auto* card = new QFrame(networks_host_);
    card->setFrameShape(QFrame::StyledPanel);
    auto* card_layout = new QVBoxLayout(card);
    auto* header = new QLabel(
        QStringLiteral("<b>%1</b> — %2")
            .arg(QString::fromStdString(variant.id),
                 variant.available ? QStringLiteral("available")
                                   : QStringLiteral("unavailable")),
        card);
    card_layout->addWidget(header);
    card_layout->addWidget(new QLabel(QStringLiteral("%1 · dim %2 / alpha %3")
                                          .arg(QString::fromStdString(variant.module))
                                          .arg(variant.dim)
                                          .arg(variant.alpha),
                                      card));
    if (!variant.available)
      card_layout->addWidget(new QLabel(QString::fromStdString(variant.reason), card));
    auto* command = new QPlainTextEdit(QString::fromStdString(variant.command), card);
    command->setReadOnly(true);
    command->setMaximumHeight(56);
    card_layout->addWidget(command);
    auto* copy = new QPushButton(QStringLiteral("Copy command"), card);
    card_layout->addWidget(copy);
    connect(copy, &QPushButton::clicked, this, [this, variant] {
      QApplication::clipboard()->setText(QString::fromStdString(variant.command));
      status_label_->setText(QStringLiteral("Copied %1 command.").arg(QString::fromStdString(variant.id)));
    });
    card_layout->addWidget(new QLabel(QString::fromStdString(variant.note), card));
    layout->addWidget(card);
  }
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
}

void TrainingWidget::rebuild_plan_card() {
  QLayout* layout = plan_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Plan"), plan_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  layout->addWidget(new QLabel(
      QStringLiteral("<b>%1</b> · %2px · %3 epochs · %4 repeats")
          .arg(QString::fromStdString(plan_.output_name))
          .arg(plan_.resolution)
          .arg(plan_.epochs)
          .arg(plan_.repeats),
      plan_host_));
  auto* badges = new QLabel(
      QStringLiteral("checkpoint: %1 · trainer: %2 · dataset: %3 · sd-scripts %4")
          .arg(plan_.checkpoint_present ? QStringLiteral("on disk")
                                        : QStringLiteral("missing"))
          .arg(plan_.trainer_present ? QStringLiteral("present") : QStringLiteral("missing"))
          .arg(plan_.dataset_present ? QStringLiteral("present") : QStringLiteral("missing"))
          .arg(QString::fromStdString(plan_.sd_scripts_commit.substr(0, 12))),
      plan_host_);
  layout->addWidget(badges);
  auto* command = new QPlainTextEdit(QString::fromStdString(plan_.command), plan_host_);
  command->setReadOnly(true);
  command->setMaximumHeight(56);
  layout->addWidget(command);
  auto* copy = new QPushButton(QStringLiteral("Copy plan command"), plan_host_);
  layout->addWidget(copy);
  connect(copy, &QPushButton::clicked, this, [this] {
    QApplication::clipboard()->setText(QString::fromStdString(plan_.command));
    status_label_->setText(QStringLiteral("Copied pinned plan command."));
  });
  for (const std::string& note : plan_.notes) {
    auto* row = new QLabel(QStringLiteral("• ") + QString::fromStdString(note), plan_host_);
    row->setWordWrap(true);
    layout->addWidget(row);
  }
  layout->addWidget(new QLabel(QStringLiteral("This screen does not start training."), plan_host_));
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
}

void TrainingWidget::rebuild_browse_list() {
  directories_list_->clear();
  for (const std::string& directory : browse_.directories)
    directories_list_->addItem(QString::fromStdString(directory));
  browse_path_label_->setText(QString::fromStdString(browse_.path));
}

void TrainingWidget::load_browse(const QString& path) {
  get_json(QString::fromStdString(browse_url(path.toStdString())), [this](const QByteArray& body) {
    BrowseResult parsed;
    if (!parse_browse_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /browse"));
      return;
    }
    browse_ = std::move(parsed);
    rebuild_browse_list();
    emit browse_loaded(static_cast<int>(browse_.directories.size()));
  });
}

void TrainingWidget::get_json(const QString& path, std::function<void(const QByteArray&)> on_ok) {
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

#if RP_TRAINING_HAS_SCREEN_IFACE
TrainingScreen::TrainingScreen(QWidget* parent) : widget_(new TrainingWidget(parent)) {}

rp::dashboard::ScreenDescriptor TrainingScreen::descriptor() const {
  return {"training", "Training", "Creation & Pipeline",
          "Pinned LoRA training plan and network variants; the dashboard never starts a run."};
}

void TrainingScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  (void)ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
}

void TrainingScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  (void)request;
  widget_->reload();
}
#endif

}  // namespace rp::dashboard::training
