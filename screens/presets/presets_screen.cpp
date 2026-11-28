// Qt 6 Widgets Presets screen (#229).
#include "presets_screen.hpp"

#include <QFrame>
#include <QLabel>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QScrollArea>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <utility>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::presets {

namespace {

QString join_context(const Preset& preset) {
  QString text = preset.files_present ? QStringLiteral("files on disk")
                                      : QStringLiteral("file missing");
  const QString ctx = QString::fromStdString(preset.ctx_size);
  const QString split = QString::fromStdString(preset.tensor_split);
  text += QStringLiteral(" · ctx ");
  text += ctx.isEmpty() ? QStringLiteral("—") : ctx;
  text += QStringLiteral(" · split ");
  text += split.isEmpty() ? QStringLiteral("one card") : split;
  return text;
}

}  // namespace

PresetsWidget::PresetsWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void PresetsWidget::set_control_endpoint(const QString& base_url) {
  base_url_ = base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
}

void PresetsWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading local presets…"));
  ++in_flight_;
  get_json(QStringLiteral("/presets"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    std::vector<Preset> parsed;
    if (!parse_presets_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /presets"));
      return;
    }
    presets_ = std::move(parsed);
    rebuild_presets_cards();
    emit presets_loaded(static_cast<int>(presets_.size()));
    if (presets_.empty()) {
      status_strip_->set_empty(QStringLiteral("No local model presets found"),
                               QStringLiteral("The dashboard reads pipeline/data/generation/llm/presets.ini; "
                                              "add a preset section to see it here."));
    }
  });
  ++in_flight_;
  get_json(QStringLiteral("/bible"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    Bible parsed;
    if (!parse_bible_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /bible"));
      return;
    }
    bible_ = std::move(parsed);
    rebuild_rules();
    emit bible_loaded(static_cast<int>(bible_.rules.size()));
  });
}

void PresetsWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  auto* intro = new QLabel(
      QStringLiteral("Local model presets. The 27B preset needs both GPUs and stays down while "
                     "ComfyUI is up. None of these approve an image."),
      this);
  intro->setWordWrap(true);
  root->addWidget(intro);

  auto* splitter = new QSplitter(Qt::Horizontal, this);
  auto* presets_scroll = new QScrollArea(splitter);
  presets_host_ = new QWidget(presets_scroll);
  presets_host_->setLayout(new QVBoxLayout(presets_host_));
  presets_scroll->setWidget(presets_host_);
  presets_scroll->setWidgetResizable(true);
  auto* rules_scroll = new QScrollArea(splitter);
  rules_host_ = new QWidget(rules_scroll);
  rules_host_->setLayout(new QVBoxLayout(rules_host_));
  rules_scroll->setWidget(rules_host_);
  rules_scroll->setWidgetResizable(true);
  splitter->addWidget(presets_scroll);
  splitter->addWidget(rules_scroll);
  root->addWidget(splitter, /*stretch*/ 1);

  status_label_ = new QLabel(this);
  root->addWidget(status_label_);
  connect(this, &PresetsWidget::error_occurred, this,
          [this](const QString& msg) { status_label_->setText(msg); });
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->insertWidget(0, status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
}

void PresetsWidget::rebuild_presets_cards() {
  QLayout* layout = presets_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Local models"), presets_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  for (const Preset& preset : presets_) {
    auto* card = new QFrame(presets_host_);
    card->setFrameShape(QFrame::StyledPanel);
    auto* card_layout = new QVBoxLayout(card);
    auto* header = new QLabel(QStringLiteral("<b>%1</b> — %2")
                                  .arg(QString::fromStdString(preset.name),
                                       preset.files_present ? QStringLiteral("files on disk")
                                                            : QStringLiteral("file missing")),
                              card);
    card_layout->addWidget(header);
    card_layout->addWidget(new QLabel(QString::fromStdString(preset.role), card));
    auto* meta = new QLabel(join_context(preset), card);
    meta->setStyleSheet(QStringLiteral("color: #8a8078;"));
    card_layout->addWidget(meta);
    layout->addWidget(card);
  }
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
  status_label_->setText(QStringLiteral("%1 presets loaded").arg(presets_.size()));
}

void PresetsWidget::rebuild_rules() {
  QLayout* layout = rules_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Dashboard rules"), rules_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  for (const std::string& rule : bible_.rules) {
    auto* row = new QLabel(QStringLiteral("• ") + QString::fromStdString(rule), rules_host_);
    row->setWordWrap(true);
    layout->addWidget(row);
  }
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
}

void PresetsWidget::get_json(const QString& path, std::function<void(const QByteArray&)> on_ok) {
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
                              : QStringLiteral("Cannot reach the control server at %1 (%2)")
                                    .arg(base_url_, reply->errorString());
      // Connection-level failures and 5xx paint the strip; plain 4xx on an
      // optional resource (e.g. the training dataset browser on a missing
      // folder) stays a local notice only (#252).
      if (status == 0 || status >= 500) // Connection-level failures and 5xx paint the strip; plain 4xx on an
 // optional resource stays a local notice only (#252).
 if (status == 0 || status >= 500) status_strip_->set_error(msg);
 emit error_occurred(msg);
    }
  });
}

#if RP_PRESETS_HAS_SCREEN_IFACE
PresetsScreen::PresetsScreen(QWidget* parent) : widget_(new PresetsWidget(parent)) {}

rp::dashboard::ScreenDescriptor PresetsScreen::descriptor() const {
  return {"presets", "Presets", "Creation & Pipeline",
          "Local model presets and the dashboard rules."};
}

void PresetsScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  (void)ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
}

void PresetsScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  (void)request;
  widget_->reload();
}
#endif

}  // namespace rp::dashboard::presets
