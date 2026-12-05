#include "crawl_screen.hpp"

#include <QFrame>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSizePolicy>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::crawl {

namespace query_chips = rp::dashboard::query_chips;
namespace query_desk = rp::dashboard::query_desk;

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
  exclude_chips_host_ = new QWidget(this);
  auto* chips_layout = new QHBoxLayout(exclude_chips_host_);
  chips_layout->setContentsMargins(0, 0, 0, 0);
  layout->addWidget(new QLabel("Include", this));
  layout->addWidget(include_edit_);
  layout->addWidget(new QLabel("Exclude", this));
  layout->addWidget(exclude_edit_);
  layout->addWidget(new QLabel("Effective excludes", this));
  layout->addWidget(exclude_chips_host_);
  layout->addWidget(new QLabel("Rating", this));
  layout->addWidget(rating_edit_);
  connect(exclude_edit_, &QLineEdit::textChanged, this, [this] { rebuild_exclude_chips(); });
  rebuild_exclude_chips();

  dry_run_box_ = new QCheckBox("Dry run (no download)", this);
  dry_run_box_->setChecked(true);
  layout->addWidget(dry_run_box_);

  auto add_metric = [this, layout](QLabel*& slot, const char* name, const QString& text) {
    slot = new QLabel(text, this);
    slot->setObjectName(QString::fromLatin1(name));
    slot->setWordWrap(true);
    layout->addWidget(slot);
  };
  add_metric(rate_label_, "desk-rate", QStringLiteral("Rate budget: unknown"));
  add_metric(paid_label_, "desk-paid", QStringLiteral("Paid tier: unknown"));
  add_metric(pass_label_, "desk-pass", QStringLiteral("Pass rate: —"));
  add_metric(hits_label_, "desk-hits", QStringLiteral("Character hits: none"));
  add_metric(samples_label_, "desk-samples", QStringLiteral("Preview samples: none"));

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
  rebuild_exclude_chips();
}

void CrawlWidget::show_source_status(const std::string& source, const std::string& sources_json) {
  const query_desk::SourceStatus status = query_desk::source_status_from_json(sources_json, source);
  rate_label_->setText(QString::fromStdString(status.rate_line));
  paid_label_->setText(QString::fromStdString(status.paid_line));
  paid_label_->setToolTip(QString::fromStdString(status.paid_notes));
}

void CrawlWidget::show_preview_metrics(const std::string& preview_json) {
  const query_desk::PreviewMetrics metrics = query_desk::preview_metrics_from_json(preview_json);
  pass_label_->setText(QString::fromStdString(metrics.pass_line));
  hits_label_->setText(QString::fromStdString(metrics.character_line));
  samples_label_->setText(QString::fromStdString(metrics.samples_line));
}

void CrawlWidget::set_preview_chips(const std::vector<query_chips::ChipView>& chips) {
  preview_chips_ = chips;
  rebuild_exclude_chips();
}

void CrawlWidget::remove_shown_chip(const query_chips::ChipView& chip) {
  const bool partner = role_ == DashboardRole::Partner;
  if (!query_chips::chip_remove_allowed(chip, partner)) return;
  TagQueryDraft draft = current_draft();
  query_chips::try_remove_transient(draft.exclude, chip, partner);
  preview_chips_.erase(std::remove_if(preview_chips_.begin(), preview_chips_.end(),
                                      [&](const query_chips::ChipView& item) {
                                        return item.tag == chip.tag &&
                                               !query_chips::chip_is_permanent(item);
                                      }),
                       preview_chips_.end());
  set_draft(draft);
}

void CrawlWidget::rebuild_exclude_chips() {
  QLayout* layout = exclude_chips_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  const bool partner = role_ == DashboardRole::Partner;
  const std::vector<query_chips::ChipView> chips =
      query_chips::merge_exclude_chips(preview_chips_, current_draft().exclude);
  for (const query_chips::ChipView& chip : chips) {
    auto* frame = new QFrame(exclude_chips_host_);
    frame->setObjectName(QStringLiteral("crawl-chip"));
    frame->setProperty("chipTag", QString::fromStdString(chip.tag));
    frame->setProperty("chipBadge", QString::fromStdString(chip.badge));
    frame->setToolTip(QString::fromStdString(chip.reason));
    auto* row = new QHBoxLayout(frame);
    row->setContentsMargins(6, 2, 6, 2);
    const QString label = QStringLiteral("[%1] %2")
                              .arg(QString::fromStdString(chip.badge),
                                   QString::fromStdString(chip.tag));
    row->addWidget(new QLabel(label, frame));
    if (query_chips::chip_remove_allowed(chip, partner)) {
      auto* remove = new QPushButton(QStringLiteral("×"), frame);
      remove->setObjectName(QStringLiteral("crawl-chip-remove"));
      remove->setProperty("chipTag", QString::fromStdString(chip.tag));
      remove->setFlat(true);
      remove->setToolTip(QString::fromStdString(chip.reason));
      row->addWidget(remove);
      connect(remove, &QPushButton::clicked, this, [this, chip] { remove_shown_chip(chip); });
    }
    layout->addWidget(frame);
  }
  layout->addItem(new QSpacerItem(0, 0, QSizePolicy::Expanding, QSizePolicy::Minimum));
}

void CrawlWidget::set_role(DashboardRole role) {
  role_ = role;
  const bool partner = role == DashboardRole::Partner;
  dry_run_box_->setEnabled(!partner);
  enqueue_btn_->setEnabled(!partner);
  source_box_->setEnabled(!partner);
  include_edit_->setEnabled(!partner);
  exclude_edit_->setEnabled(!partner);
  rating_edit_->setEnabled(!partner);
  if (partner) dry_run_box_->setChecked(true);
  enqueue_btn_->setText(dry_run_box_->isChecked() ? "Queue dry-run crawl" : "Queue crawl (overseer)");
  rebuild_exclude_chips();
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
