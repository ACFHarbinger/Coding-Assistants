#include "crawl_screen.hpp"

#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::crawl {

CrawlWidget::CrawlWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void CrawlWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload_session(); });
  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);

  source_box_ = new QComboBox(this);
  source_box_->setEditable(true);
  source_box_->addItems({"danbooru", "gelbooru", "e621"});
  layout->addWidget(new QLabel("Source", this));
  layout->addWidget(source_box_);

  include_edit_ = new QLineEdit(this);
  include_edit_->setPlaceholderText("include tags (comma separated)");
  exclude_edit_ = new QLineEdit(this);
  exclude_edit_->setPlaceholderText("exclude tags (comma separated)");
  rating_edit_ = new QLineEdit(this);
  rating_edit_->setPlaceholderText("rating filter (optional, e.g. s)");
  layout->addWidget(new QLabel("Include", this));
  layout->addWidget(include_edit_);
  layout->addWidget(new QLabel("Exclude", this));
  layout->addWidget(exclude_edit_);
  layout->addWidget(new QLabel("Rating", this));
  layout->addWidget(rating_edit_);

  dry_run_box_ = new QCheckBox("Dry run (no download)", this);
  dry_run_box_->setChecked(true);
  layout->addWidget(dry_run_box_);

  enqueue_btn_ = new QPushButton("Queue dry-run crawl", this);
  message_ = new QLabel(this);
  layout->addWidget(enqueue_btn_);
  layout->addWidget(message_);
  layout->addStretch(1);
  connect(dry_run_box_, &QCheckBox::toggled, this, [this](bool dry) {
    enqueue_btn_->setText(dry ? "Queue dry-run crawl" : "Queue crawl (overseer)");
  });

  connect(enqueue_btn_, &QPushButton::clicked, this, [this] {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
    if (!api_) return;
    const bool dry = dry_run_box_->isChecked();
    const auto payload =
        build_enqueue_payload(source_box_->currentText().toStdString(), current_draft(), dry);
    const QJsonObject obj = QJsonDocument::fromJson(
                                QString::fromStdString(json_lite::dump(payload)).toUtf8())
                                .object();
    api_->post_json("/jobs/pipeline", obj, [this, dry](const ApiResponse& resp) {
      if (!resp.ok) {
        in_flight_ = 0;
        status_strip_->set_error(resp.error.isEmpty() ?
            QStringLiteral("Cannot reach the control server") : resp.error);
        error_label_->setText("enqueue failed: " + resp.error);
        return;
      }
      if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
      error_label_->clear();
      message_->setText((dry ? "Crawl dry-run queued: " : "Crawl queued (overseer): ") +
                        QString::fromStdString(resp.json.object().value("id").toString().toStdString().substr(0, 8)) +
                        "…");
    });
#endif
  });
}

void CrawlWidget::set_api(ApiClient* api) { api_ = api; }

void CrawlWidget::reload_session() {
  status_strip_->set_loading(QStringLiteral("Loading the crawl session…"));
  ++in_flight_;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json("/session", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      if (resp.status == 0 || resp.status >= 500) {
        in_flight_ = 0;
        status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                      : resp.error);
      } else if (in_flight_ > 0 && --in_flight_ == 0) {
        status_strip_->settle();  // no session configured is the default overseer state
      }
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
      return;
    }
    set_role(parse_session_role(root));
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
  });
#endif
}

TagQueryDraft CrawlWidget::current_draft() const {
  TagQueryDraft q = empty_query_draft();
  q.include = split_tags(include_edit_->text().toStdString());
  q.exclude = split_tags(exclude_edit_->text().toStdString());
  const std::string rating = rating_edit_->text().trimmed().toStdString();
  if (!rating.empty()) q.rating = rating;
  return q;
}

void CrawlWidget::set_draft(const TagQueryDraft& q) {
  auto join = [](const std::vector<std::string>& v) {
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) {
      if (i) out += ", ";
      out += v[i];
    }
    return out;
  };
  include_edit_->setText(QString::fromStdString(join(q.include)));
  exclude_edit_->setText(QString::fromStdString(join(q.exclude)));
  rating_edit_->setText(q.rating ? QString::fromStdString(*q.rating) : QString());
}

void CrawlWidget::set_role(DashboardRole role) {
  role_ = role;
  const bool partner = role == DashboardRole::Partner;
  dry_run_box_->setEnabled(!partner);
  enqueue_btn_->setEnabled(!partner);
  if (partner) dry_run_box_->setChecked(true);
  enqueue_btn_->setText(dry_run_box_->isChecked() ? "Queue dry-run crawl" : "Queue crawl (overseer)");
}

#if RP_DASHBOARD_CRAWL_HAS_SCREEN_IFACE
CrawlScreen::CrawlScreen(QWidget* parent) { widget_ = new CrawlWidget(parent); }

rp::dashboard::ScreenDescriptor CrawlScreen::descriptor() const {
  return {"crawl", "Crawl", "Dataset & Models",
          "Enqueue source crawls with a tag query; dry-run default, live needs overseer"};
}

void CrawlScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void CrawlScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload_session(); }
#endif

}  // namespace rp::dashboard::crawl
