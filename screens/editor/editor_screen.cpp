#include "editor_screen.hpp"

#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPixmap>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::editor {

EditorWidget::EditorWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void EditorWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload_lists(); });
  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);

  auto* pick_row = new QHBoxLayout();
  job_box_ = new QComboBox(this);
  set_box_ = new QComboBox(this);
  pick_row->addWidget(new QLabel("Review job", this));
  pick_row->addWidget(job_box_, 1);
  pick_row->addWidget(new QLabel("Curation set", this));
  pick_row->addWidget(set_box_, 1);
  layout->addLayout(pick_row);

  images_table_ = new QTableWidget(0, 4, this);
  images_table_->setHorizontalHeaderLabels({"Name", "Bucket", "W", "H"});
  images_table_->horizontalHeader()->setStretchLastSection(true);
  layout->addWidget(images_table_);
  connect(images_table_, &QTableWidget::currentCellChanged, this, [this](int row, int) {
    if (row >= 0 && row < static_cast<int>(detail_.images.size())) {
      image_name_edit_->setText(QString::fromStdString(detail_.images[row].name));
    }
  });

  image_name_edit_ = new QLineEdit(this);
  image_name_edit_->setPlaceholderText("image name in the set");
  layout->addWidget(image_name_edit_);

  auto* crop_row = new QHBoxLayout();
  x_edit_ = new QLineEdit(this);
  y_edit_ = new QLineEdit(this);
  w_edit_ = new QLineEdit(this);
  h_edit_ = new QLineEdit(this);
  rotate_edit_ = new QLineEdit(this);
  for (auto* e : {x_edit_, y_edit_, w_edit_, h_edit_, rotate_edit_}) e->setMaximumWidth(80);
  crop_row->addWidget(new QLabel("x", this));
  crop_row->addWidget(x_edit_);
  crop_row->addWidget(new QLabel("y", this));
  crop_row->addWidget(y_edit_);
  crop_row->addWidget(new QLabel("w", this));
  crop_row->addWidget(w_edit_);
  crop_row->addWidget(new QLabel("h", this));
  crop_row->addWidget(h_edit_);
  crop_row->addWidget(new QLabel("rotate°", this));
  crop_row->addWidget(rotate_edit_);
  crop_row->addStretch();
  layout->addLayout(crop_row);

  auto* preset_row = new QHBoxLayout();
  auto add_preset = [&](const char* label, int64_t rw, int64_t rh) {
    auto* btn = new QPushButton(label, this);
    preset_row->addWidget(btn);
    connect(btn, &QPushButton::clicked, this, [this, rw, rh] {
      int64_t bw = 1024, bh = 1024;
      if (!detail_.images.empty()) {
        bw = detail_.images.front().width;
        bh = detail_.images.front().height;
      }
      set_crop_fields(aspect_preset(bw, bh, rw, rh));
    });
  };
  add_preset("1:1", 1, 1);
  add_preset("16:9", 16, 9);
  add_preset("9:16", 9, 16);
  add_preset("4:3", 4, 3);
  preset_row->addStretch();
  layout->addLayout(preset_row);

  auto* btn_row = new QHBoxLayout();
  auto* apply_btn = new QPushButton("Apply edit", this);
  auto* undo_btn = new QPushButton("Undo", this);
  btn_row->addWidget(apply_btn);
  btn_row->addWidget(undo_btn);
  btn_row->addStretch();
  layout->addLayout(btn_row);
  status_label_ = new QLabel(this);
  layout->addWidget(status_label_);

  preview_label_ = new QLabel("(no preview)", this);
  layout->addWidget(preview_label_);

  connect(set_box_, &QComboBox::currentTextChanged, this, [this](const QString& id) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
    if (api_ && !id.isEmpty()) {
      api_->get_json(QString::fromStdString("/sets/" + id.toStdString()), [this](const ApiResponse& resp) {
        if (!resp.ok) return;
        rp::dashboard::json_lite::Value root;
        if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
        ArtSetDetail d;
        if (parse_set_detail(root, d)) set_set_detail(d);
      });
    }
#endif
  });
  connect(apply_btn, &QPushButton::clicked, this, [this] { apply_edit(); });
  connect(undo_btn, &QPushButton::clicked, this, [this] { undo(); });
}

void EditorWidget::set_api(ApiClient* api) { api_ = api; }

void EditorWidget::reload_lists() {
  status_strip_->set_loading(QStringLiteral("Loading jobs and curation sets…"));
  in_flight_ += 2;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json("/jobs", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      std::vector<Job> jobs;
      if (parse_jobs(root, jobs)) set_jobs(jobs);
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
  });
  api_->get_json("/sets", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      std::vector<ArtSet> sets;
      if (parse_sets(root, sets)) set_sets(sets);
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
  });
#endif
}

void EditorWidget::set_jobs(const std::vector<Job>& jobs) {
  jobs_ = jobs;
  job_box_->clear();
  job_box_->addItem("None");
  for (const auto& j : editable_jobs(jobs)) {
    job_box_->addItem(QString::fromStdString((j.asset_id.empty() ? j.workflow : j.asset_id) + " · " +
                                             j.id.substr(0, 8)));
  }
}

void EditorWidget::set_sets(const std::vector<ArtSet>& sets) {
  sets_ = sets;
  set_box_->clear();
  set_box_->addItem("None");
  for (const auto& s : sets) set_box_->addItem(QString::fromStdString(s.name));
}

void EditorWidget::set_set_detail(const ArtSetDetail& detail) {
  detail_ = detail;
  images_table_->setRowCount(static_cast<int>(detail.images.size()));
  for (int i = 0; i < static_cast<int>(detail.images.size()); ++i) {
    const auto& im = detail.images[i];
    images_table_->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(im.name)));
    images_table_->setItem(i, 1, new QTableWidgetItem(QString::fromStdString(im.bucket)));
    images_table_->setItem(i, 2, new QTableWidgetItem(QString::number(im.width)));
    images_table_->setItem(i, 3, new QTableWidgetItem(QString::number(im.height)));
  }
}

json_lite::Value EditorWidget::current_payload() const {
  return build_edit_payload(x_edit_->text().toStdString(), y_edit_->text().toStdString(),
                            w_edit_->text().toStdString(), h_edit_->text().toStdString(),
                            rotate_edit_->text().toStdString());
}

void EditorWidget::set_crop_fields(const Crop& c) {
  x_edit_->setText(QString::number(c.x));
  y_edit_->setText(QString::number(c.y));
  w_edit_->setText(QString::number(c.w));
  h_edit_->setText(QString::number(c.h));
}

void EditorWidget::apply_edit() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const std::string job_id = job_box_->currentIndex() > 0 && job_box_->currentIndex() - 1 < static_cast<int>(jobs_.size())
                                 ? jobs_[job_box_->currentIndex() - 1].id
                                 : "";
  // editable_jobs filters, so map back through the editable list
  const auto editable = editable_jobs(jobs_);
  const std::string jid = job_box_->currentIndex() > 0 && job_box_->currentIndex() - 1 < static_cast<int>(editable.size())
                              ? editable[job_box_->currentIndex() - 1].id
                              : "";
  (void)job_id;
  const std::string sid = set_box_->currentIndex() > 0 && set_box_->currentIndex() - 1 < static_cast<int>(sets_.size())
                              ? sets_[set_box_->currentIndex() - 1].id
                              : "";
  QJsonObject obj = QJsonDocument::fromJson(
                        QString::fromStdString(json_lite::dump(current_payload())).toUtf8())
                        .object();
  const QString path = !jid.empty()
                           ? QString::fromStdString("/jobs/" + jid + "/edit")
                           : QString::fromStdString("/sets/" + sid + "/edit");
  if (path.endsWith("/edit") && (jid.empty() && sid.empty())) {
    error_label_->setText("pick a review job or a curation set first");
    return;
  }
  // The sets route keys the edit by image + bucket (jobs carry a single
  // current.png and take neither); without them the server rejects every
  // edit with "image name is not a png token" (#245).
  if (jid.empty() && !sid.empty()) {
    obj[QStringLiteral("image")] = image_name_edit_->text();
    const int row = images_table_->currentRow();
    if (QTableWidgetItem* bucket = images_table_->item(row, 1)) {
      obj[QStringLiteral("bucket")] = bucket->text();
    }
  }
  api_->post_json(path, obj, [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      error_label_->setText("edit failed: " + resp.error);
      return;
    }
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    status_label_->setText("Edit applied.");
  });
#endif
}

void EditorWidget::undo() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const auto editable = editable_jobs(jobs_);
  const std::string jid = job_box_->currentIndex() > 0 && job_box_->currentIndex() - 1 < static_cast<int>(editable.size())
                              ? editable[job_box_->currentIndex() - 1].id
                              : "";
  const std::string sid = set_box_->currentIndex() > 0 && set_box_->currentIndex() - 1 < static_cast<int>(sets_.size())
                              ? sets_[set_box_->currentIndex() - 1].id
                              : "";
  const QString path = !jid.empty() ? QString::fromStdString("/jobs/" + jid + "/undo")
                                    : QString::fromStdString("/sets/" + sid + "/undo");
  QJsonObject body;
  if (jid.empty() && !sid.empty()) {
    // Sets undo is keyed by image + bucket, like the edit.
    body[QStringLiteral("image")] = image_name_edit_->text();
    const int row = images_table_->currentRow();
    if (QTableWidgetItem* bucket = images_table_->item(row, 1)) {
      body[QStringLiteral("bucket")] = bucket->text();
    }
  }
  api_->post_json(path, body, [this](const ApiResponse& resp) {
    status_label_->setText(resp.ok ? "Undone." : "undo failed: " + resp.error);
  });
#endif
}

#if RP_DASHBOARD_EDITOR_HAS_SCREEN_IFACE
EditorScreen::EditorScreen(QWidget* parent) { widget_ = new EditorWidget(parent); }

rp::dashboard::ScreenDescriptor EditorScreen::descriptor() const {
  return {"editor", "Editor", "Art Review",
          "Crop/rotate review-job or curation-set PNGs with aspect presets"};
}

void EditorScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void EditorScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload_lists(); }
#endif

}  // namespace rp::dashboard::editor
