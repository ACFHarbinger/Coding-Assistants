#include "best_of_four_widget.hpp"

#include <QGridLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QImage>
#include <QIntValidator>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSizePolicy>
#include <QVBoxLayout>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::blind {

BestOfFourWidget::BestOfFourWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BestOfFourWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  auto* explanation = new QLabel(
      "Choose the best of all four candidates. Slot order is randomized; recipes, seeds and scores stay hidden. "
      "Sheets come from images you have T1-checked in Research > Runs.",
      this);
  explanation->setWordWrap(true);
  layout->addWidget(explanation);

  auto* queue_row = new QHBoxLayout();
  progress_label_ = new QLabel("Picked 0 / 0 sheets", this);
  next_button_ = new QPushButton("Next unpicked sheet", this);
  queue_button_ = new QPushButton("Add sheets from T1-checked runs", this);
  manual_button_ = new QPushButton("Manual sheet…", this);
  manual_button_->setCheckable(true);
  queue_row->addWidget(progress_label_, 1);
  queue_row->addWidget(next_button_);
  queue_row->addWidget(queue_button_);
  queue_row->addWidget(manual_button_);
  layout->addLayout(queue_row);

  auto* top = new QHBoxLayout();
  reviewer_edit_ = new QLineEdit(this);
  reviewer_edit_->setPlaceholderText("name for pick log");
  set_id_edit_ = new QLineEdit(this);
  set_id_edit_->setPlaceholderText("anonymous set id");
  top->addWidget(new QLabel("Reviewer", this));
  top->addWidget(reviewer_edit_);
  top->addWidget(new QLabel("Set", this));
  top->addWidget(set_id_edit_);
  layout->addLayout(top);

  setup_box_ = new QGroupBox("Four T1-checked run images", this);
  auto* setup = new QGridLayout(setup_box_);
  const QStringList headings = {"Run", "Image file", "Recipe", "Seed", "Composite score"};
  for (int column = 0; column < headings.size(); ++column) {
    setup->addWidget(new QLabel(headings[column], setup_box_), 0, column);
  }
  for (int row = 0; row < 4; ++row) {
    auto& editor = editors_[row];
    editor.run = new QLineEdit(setup_box_);
    editor.file = new QLineEdit(setup_box_);
    editor.recipe = new QLineEdit(setup_box_);
    editor.seed = new QLineEdit(setup_box_);
    editor.seed->setValidator(new QIntValidator(0, 2147483647, editor.seed));
    editor.seed->setMaximumWidth(90);
    editor.score = new QDoubleSpinBox(setup_box_);
    editor.score->setRange(-1000.0, 1000.0);
    editor.score->setDecimals(6);
    editor.score->setSingleStep(0.001);
    editor.score->setMaximumWidth(120);
    setup->addWidget(editor.run, row + 1, 0);
    setup->addWidget(editor.file, row + 1, 1);
    setup->addWidget(editor.recipe, row + 1, 2);
    setup->addWidget(editor.seed, row + 1, 3);
    setup->addWidget(editor.score, row + 1, 4);
  }
  create_button_ = new QPushButton("Create randomized blind sheet", setup_box_);
  setup->addWidget(create_button_, 5, 0, 1, 5);
  setup_box_->hide();  // the queue is the normal flow; this form shows recipes while you type them
  layout->addWidget(setup_box_);

  reset_button_ = new QPushButton("Start another sheet", this);
  reset_button_->hide();
  layout->addWidget(reset_button_);

  auto* grid = new QGridLayout();
  for (int index = 0; index < 4; ++index) {
    auto* box = new QGroupBox(QString("Candidate %1").arg(index + 1), this);
    auto* column = new QVBoxLayout(box);
    image_labels_[index] = new QLabel("No sheet loaded", box);
    image_labels_[index]->setAlignment(Qt::AlignCenter);
    image_labels_[index]->setMinimumSize(260, 200);
    image_labels_[index]->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Expanding);
    pick_buttons_[index] = new QPushButton(QString("Pick %1").arg(index + 1), box);
    pick_buttons_[index]->setEnabled(false);
    column->addWidget(image_labels_[index], 1);
    column->addWidget(pick_buttons_[index]);
    grid->addWidget(box, index / 2, index % 2);
  }
  layout->addLayout(grid, 1);

  auto* reject_row = new QHBoxLayout();
  reject_reason_box_ = new QComboBox(this);
  reject_reason_box_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  reject_button_ = new QPushButton("Reject all", this);
  reject_button_->setEnabled(false);
  reject_row->addWidget(new QLabel("Reject-all reason", this));
  reject_row->addWidget(reject_reason_box_);
  reject_row->addWidget(reject_button_);
  layout->addLayout(reject_row);

  status_label_ = new QLabel("Load four candidates to begin.", this);
  status_label_->setWordWrap(true);
  layout->addWidget(status_label_);

  connect(create_button_, &QPushButton::clicked, this, &BestOfFourWidget::create_sheet);
  connect(next_button_, &QPushButton::clicked, this, &BestOfFourWidget::trigger_next);
  connect(queue_button_, &QPushButton::clicked, this, &BestOfFourWidget::trigger_queue);
  connect(manual_button_, &QPushButton::toggled, this, [this](bool on) {
    if (!active_) setup_box_->setVisible(on);
  });
  connect(reset_button_, &QPushButton::clicked, this, [this] {
    active_ = false;
    sheet_ = FourSheet{};
    setup_box_->setVisible(manual_button_->isChecked());
    reset_button_->hide();
    for (int index = 0; index < 4; ++index) {
      image_labels_[index]->clear();
      image_labels_[index]->setText("No sheet loaded");
      pick_buttons_[index]->setEnabled(false);
    }
    reject_button_->setEnabled(false);
    status_label_->setText("Load four candidates to begin.");
  });
  for (int index = 0; index < 4; ++index) {
    connect(pick_buttons_[index], &QPushButton::clicked, this,
            [this, index] { submit_pick(index + 1); });
  }
  connect(reject_button_, &QPushButton::clicked, this, [this] { submit_pick(0); });
}

void BestOfFourWidget::set_api(ApiClient* api) {
  api_ = api;
  if (api_ && !active_) fetch_next(QString());
}

void BestOfFourWidget::trigger_create() { create_sheet(); }

void BestOfFourWidget::trigger_next() { fetch_next(QString()); }

void BestOfFourWidget::trigger_queue() { build_queue(); }

QString BestOfFourWidget::progress_text() const { return progress_label_->text(); }

bool BestOfFourWidget::manual_form_hidden() const { return setup_box_->isHidden(); }

void BestOfFourWidget::set_next(const FourNext& next, const QString& note) {
  progress_label_->setText(QString::fromStdString(format_four_progress(next.progress)));
  if (!next.has_sheet) {
    active_ = false;
    sheet_ = FourSheet{};
    reset_button_->hide();
    for (int index = 0; index < 4; ++index) {
      image_labels_[index]->clear();
      image_labels_[index]->setText("No sheet loaded");
      pick_buttons_[index]->setEnabled(false);
    }
    reject_button_->setEnabled(false);
    setup_box_->setVisible(manual_button_->isChecked());
    const QString state = next.progress.total == 0
        ? QString("The queue is empty. T1-check images in Research > Runs, then add sheets.")
        : QString("All %1 sheets are picked.").arg(next.progress.total);
    status_label_->setText(note.isEmpty() ? state : note + " " + state);
    return;
  }
  if (active_ && sheet_.sheet_id == next.sheet.sheet_id) {
    if (!note.isEmpty()) status_label_->setText(note);
    return;
  }
  set_sheet(next.sheet);
  if (!note.isEmpty()) status_label_->setText(note + " " + status_label_->text());
}

void BestOfFourWidget::fetch_next(const QString& note) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) {
    set_error("Control server is offline.");
    return;
  }
  next_button_->setEnabled(false);
  api_->get_json("/blind4/next", [this, note](const ApiResponse& response) {
    next_button_->setEnabled(true);
    if (!response.ok) {
      set_error("Could not load the next sheet: " + response.error);
      return;
    }
    json_lite::Value root;
    FourNext parsed;
    if (!json_lite::parse(response.json.toJson(QJsonDocument::Compact).toStdString(), root) ||
        !parse_four_next(root, parsed)) {
      set_error("Could not read the next sheet.");
      return;
    }
    set_next(parsed, note);
  });
#else
  Q_UNUSED(note)
#endif
}

void BestOfFourWidget::build_queue() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) {
    set_error("Control server is offline.");
    return;
  }
  queue_button_->setEnabled(false);
  set_error("Adding sheets from T1-checked runs…");
  api_->post_json("/blind4/queue", QJsonObject{{"limit", 200}}, [this](const ApiResponse& response) {
    queue_button_->setEnabled(true);
    if (!response.ok) {
      set_error("Could not add sheets: " + response.error);
      return;
    }
    json_lite::Value root;
    std::string summary;
    if (!json_lite::parse(response.json.toJson(QJsonDocument::Compact).toStdString(), root) ||
        !format_four_queue_result(root, summary)) {
      set_error("Could not read the queue result.");
      return;
    }
    fetch_next(QString::fromStdString(summary));
  });
#endif
}

void BestOfFourWidget::trigger_pick(int selected_slot) { submit_pick(selected_slot); }

QString BestOfFourWidget::sheet_id() const {
  return active_ ? QString::fromStdString(sheet_.sheet_id) : QString();
}

QString BestOfFourWidget::status_text() const { return status_label_->text(); }

int BestOfFourWidget::displayed_candidate_count() const { return active_ ? 4 : 0; }

void BestOfFourWidget::set_error(const QString& text) { status_label_->setText(text); }

void BestOfFourWidget::set_sheet(const FourSheet& sheet) {
  sheet_ = sheet;
  active_ = true;
  last_selected_slot_ = -1;
  setup_box_->hide();
  reset_button_->show();
  reject_reason_box_->clear();
  for (const auto& reason : sheet.reject_reasons) {
    const QString value = QString::fromStdString(reason);
    QString label = value;
    label.replace('_', ' ');
    reject_reason_box_->addItem(label, value);
  }
  for (int index = 0; index < 4; ++index) {
    image_labels_[index]->setText(QString("Candidate %1\nLoading image…").arg(index + 1));
    pick_buttons_[index]->setEnabled(true);
  }
  reject_button_->setEnabled(reject_reason_box_->count() > 0);
  status_label_->setText("Pick one candidate, or reject all with a reason.");
  load_images();
}

void BestOfFourWidget::set_slot_image(int slot, const QPixmap& image) {
  if (slot < 1 || slot > 4 || image.isNull()) return;
  image_labels_[slot - 1]->setPixmap(image.scaled(520, 360, Qt::KeepAspectRatio, Qt::SmoothTransformation));
}

void BestOfFourWidget::create_sheet() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) {
    set_error("Control server is offline.");
    return;
  }
  std::array<FourCandidate, 4> candidates;
  for (size_t index = 0; index < 4; ++index) {
    const auto& editor = editors_[index];
    candidates[index] = FourCandidate{
        editor.run->text().trimmed().toStdString(),
        editor.file->text().trimmed().toStdString(),
        editor.recipe->text().trimmed().toStdString(),
        editor.seed->text().toLongLong(),
        editor.score->value(),
    };
  }
  const auto payload = build_four_sheet_payload(set_id_edit_->text().trimmed().toStdString(), candidates);
  const auto object = QJsonDocument::fromJson(QString::fromStdString(json_lite::dump(payload)).toUtf8()).object();
  set_error("Creating blind sheet…");
  api_->post_json("/blind4/sheet", object, [this](const ApiResponse& response) {
    if (!response.ok) {
      set_error("Could not create sheet: " + response.error);
      return;
    }
    json_lite::Value root;
    if (!json_lite::parse(response.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      set_error("Could not read the new sheet.");
      return;
    }
    FourSheet parsed;
    if (parse_four_sheet(root, parsed)) set_sheet(parsed);
  });
#endif
}

void BestOfFourWidget::load_images() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_ || !active_) return;
  const QString sheet = QString::fromStdString(sheet_.sheet_id);
  for (int slot = 1; slot <= 4; ++slot) {
    api_->get_bytes(QString("/blind4/image?sheet=%1&slot=%2").arg(sheet, QString::number(slot)),
                    [this, sheet, slot](const ApiResponse& response) {
                      if (!active_ || sheet_id() != sheet) return;
                      if (!response.ok) {
                        image_labels_[slot - 1]->setText("Image failed: " + response.error);
                        return;
                      }
                      QImage image = QImage::fromData(response.raw_body);
                      if (image.isNull()) {
                        image_labels_[slot - 1]->setText("Invalid PNG response");
                        return;
                      }
                      set_slot_image(slot, QPixmap::fromImage(image));
                    });
  }
#endif
}

void BestOfFourWidget::submit_pick(int selected_slot) {
  if (!active_) return;
  last_selected_slot_ = selected_slot;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) {
    set_error("Control server is offline.");
    return;
  }
  const std::string reason = selected_slot == 0
      ? reject_reason_box_->currentData().toString().toStdString()
      : std::string();
  const auto payload = build_four_pick_payload(
      sheet_.sheet_id, reviewer_edit_->text().trimmed().toStdString(), selected_slot, reason);
  const auto object = QJsonDocument::fromJson(QString::fromStdString(json_lite::dump(payload)).toUtf8()).object();
  for (auto* button : pick_buttons_) button->setEnabled(false);
  reject_button_->setEnabled(false);
  set_error("Appending pick…");
  api_->post_json("/blind4/pick", object, [this, selected_slot](const ApiResponse& response) {
    if (!response.ok) {
      for (auto* button : pick_buttons_) button->setEnabled(true);
      reject_button_->setEnabled(reject_reason_box_->count() > 0);
      set_error("Pick was not logged: " + response.error);
      return;
    }
    const int count = response.json.object().value("pick_count").toInt();
    const QString logged = selected_slot == 0
        ? QString("Reject-all logged. Total picks: %1.").arg(count)
        : QString("Candidate %1 logged. Total picks: %2.").arg(selected_slot).arg(count);
    status_label_->setText(logged);
    fetch_next(logged);
  });
#endif
}

}  // namespace rp::dashboard::blind
