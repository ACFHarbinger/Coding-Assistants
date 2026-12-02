#include "hpo_screen.hpp"

#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonObject>
#include <QPainter>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>

#include "../jobs/json_lite.hpp"
#ifdef RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::hpo {
namespace {

QString cell(double value, int digits = 4) { return QString::number(value, 'f', digits); }

#ifdef RP_DASHBOARD_HAS_API_CLIENT
QString encoded(const QString& text) { return QString::fromUtf8(QUrl::toPercentEncoding(text)); }
#endif

}  // namespace

ParetoPlot::ParetoPlot(QWidget* parent) : QWidget(parent) {
  setMinimumHeight(160);
  setAutoFillBackground(true);
}

void ParetoPlot::set_study(const StudyDetail& study) {
  study_ = study;
  update();
}

void ParetoPlot::paintEvent(QPaintEvent*) {
  QPainter paint(this);
  paint.fillRect(rect(), QColor(24, 26, 32));
  paint.setPen(QColor(180, 186, 198));
  paint.drawText(8, 16, "Pareto");
  if (study_.trials.empty()) return;

  const QRect plot = rect().adjusted(28, 24, -12, -22);
  double xmin = 0, xmax = 1, ymin = 0, ymax = 1;
  bool first = true;
  auto consider = [&](double x, double y) {
    if (first) {
      xmin = xmax = x;
      ymin = ymax = y;
      first = false;
    }
    xmin = std::min(xmin, x);
    xmax = std::max(xmax, x);
    ymin = std::min(ymin, y);
    ymax = std::max(ymax, y);
  };
  for (const TrialRow& trial : study_.trials) {
    if (trial.values.size() >= 2) consider(trial.values[0], trial.values[1]);
    else if (trial.has_objective) consider(static_cast<double>(trial.index), trial.objective);
  }
  if (first) return;
  if (xmax <= xmin) xmax = xmin + 1;
  if (ymax <= ymin) ymax = ymin + 1;
  auto mapx = [&](double x) { return plot.left() + (x - xmin) / (xmax - xmin) * plot.width(); };
  auto mapy = [&](double y) { return plot.bottom() - (y - ymin) / (ymax - ymin) * plot.height(); };

  paint.setPen(QColor(70, 76, 90));
  paint.drawRect(plot);
  for (const TrialRow& trial : study_.trials) {
    double x = 0, y = 0;
    if (trial.values.size() >= 2) {
      x = trial.values[0];
      y = trial.values[1];
    } else if (trial.has_objective) {
      x = static_cast<double>(trial.index);
      y = trial.objective;
    } else {
      continue;
    }
    QColor color = trial.on_pareto ? QColor(242, 176, 76) : QColor(120, 168, 220);
    int radius = trial.representative ? 6 : 4;
    paint.setBrush(color);
    paint.setPen(Qt::NoPen);
    paint.drawEllipse(QPointF(mapx(x), mapy(y)), radius, radius);
  }
}

ImportanceBars::ImportanceBars(QWidget* parent) : QWidget(parent) {
  setMinimumHeight(160);
}

void ImportanceBars::set_study(const StudyDetail& study) {
  study_ = study;
  update();
}

void ImportanceBars::paintEvent(QPaintEvent*) {
  QPainter paint(this);
  paint.fillRect(rect(), QColor(24, 26, 32));
  paint.setPen(QColor(180, 186, 198));
  paint.drawText(8, 16, "Parameter importance");
  if (study_.importance.empty()) {
    paint.drawText(8, 40, "No importance (needs at least 4 successful trials)");
    return;
  }
  const int rows = static_cast<int>(std::min<size_t>(study_.importance.size(), 8));
  const int top = 28;
  const int row_h = std::max(16, (height() - top - 8) / rows);
  double max_eta = 0;
  for (int i = 0; i < rows; ++i) max_eta = std::max(max_eta, study_.importance[static_cast<size_t>(i)].eta2);
  if (max_eta <= 0) max_eta = 1;
  for (int i = 0; i < rows; ++i) {
    const ImportanceRow& row = study_.importance[static_cast<size_t>(i)];
    const int y = top + i * row_h;
    paint.setPen(QColor(180, 186, 198));
    paint.drawText(QRect(8, y, 110, row_h), Qt::AlignVCenter | Qt::AlignLeft,
                   QString::fromStdString(row.name));
    const int bar_x = 122;
    const int bar_w = static_cast<int>((width() - bar_x - 12) * (row.eta2 / max_eta));
    paint.fillRect(bar_x, y + 3, std::max(bar_w, 1), row_h - 6, QColor(94, 168, 140));
  }
}

HpoWidget::HpoWidget(QWidget* parent) : QWidget(parent) {
  studies_ = new QListWidget(this);
  refresh_ = new QPushButton("Refresh", this);
  sheet_ = new QPushButton("Build sheet", this);
  sheet_->setEnabled(false);
  summary_ = new QLabel("Select a study under temp/hpo.", this);
  summary_->setWordWrap(true);
  status_ = new QLabel(this);
  pareto_ = new ParetoPlot(this);
  importance_ = new ImportanceBars(this);
  trials_ = new QTableWidget(0, 5, this);
  trials_->setHorizontalHeaderLabels({"#", "status", "objective", "fidelity", "params"});
  trials_->horizontalHeader()->setStretchLastSection(true);
  trials_->setSelectionBehavior(QAbstractItemView::SelectRows);
  trials_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  files_ = new QListWidget(this);
  preview_ = new QLabel(this);
  preview_->setMinimumSize(160, 120);
  preview_->setAlignment(Qt::AlignCenter);
  preview_->setStyleSheet("background:#181a20; color:#b4bac6;");

  auto* left = new QVBoxLayout;
  left->addWidget(refresh_);
  left->addWidget(sheet_);
  left->addWidget(studies_, 1);
  left->addWidget(status_);
  auto* left_wrap = new QWidget(this);
  left_wrap->setLayout(left);

  auto* plots = new QHBoxLayout;
  plots->addWidget(pareto_, 1);
  plots->addWidget(importance_, 1);
  auto* plots_wrap = new QWidget(this);
  plots_wrap->setLayout(plots);

  auto* media = new QHBoxLayout;
  media->addWidget(files_, 1);
  media->addWidget(preview_, 1);
  auto* media_wrap = new QWidget(this);
  media_wrap->setLayout(media);

  auto* right = new QVBoxLayout;
  right->addWidget(summary_);
  right->addWidget(plots_wrap);
  right->addWidget(trials_, 1);
  right->addWidget(media_wrap, 1);
  auto* right_wrap = new QWidget(this);
  right_wrap->setLayout(right);

  auto* split = new QSplitter(this);
  split->addWidget(left_wrap);
  split->addWidget(right_wrap);
  split->setStretchFactor(1, 1);
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(8, 8, 8, 8);
  root->addWidget(split);

  connect(refresh_, &QPushButton::clicked, this, [this] { reload(); });
  connect(sheet_, &QPushButton::clicked, this, [this] {
    if (!api_ || study_.name.empty()) return;
#ifdef RP_DASHBOARD_HAS_API_CLIENT
    status_->setText("Building comparison sheet");
    const QString path = "/hpo/studies/" + encoded(QString::fromStdString(study_.name)) + "/sheet";
    api_->post_json(path, QJsonObject{{"top", 3}}, [this, path](const ApiResponse& response) {
      if (!response.ok) {
        status_->setText(response.error.isEmpty() ? "Sheet build failed" : response.error);
        return;
      }
      api_->get_bytes(path, [this](const ApiResponse& image) {
        if (!image.ok) {
          status_->setText(image.error.isEmpty() ? "Sheet request failed" : image.error);
          return;
        }
        show_image(image.raw_body);
        status_->setText("Comparison sheet");
      });
    });
#else
    status_->setText("Control API is not linked in this build");
#endif
  });
  connect(studies_, &QListWidget::currentTextChanged, this, [this](const QString& name) {
    if (name.isEmpty() || !api_) return;
    status_->setText("Loading " + name);
#ifdef RP_DASHBOARD_HAS_API_CLIENT
    api_->get_json("/hpo/studies/" + encoded(name), [this](const ApiResponse& response) {
      if (!response.ok) {
        status_->setText(response.error.isEmpty() ? "Study request failed" : response.error);
        return;
      }
      show_study(response.raw_body.toStdString());
    });
#else
    status_->setText("Control API is not linked in this build");
#endif
  });
  connect(trials_, &QTableWidget::currentCellChanged, this, [this](int row, int, int, int) {
    if (row < 0 || !api_ || study_.name.empty()) return;
    auto* item = trials_->item(row, 0);
    if (!item) return;
    const int index = item->text().toInt();
#ifdef RP_DASHBOARD_HAS_API_CLIENT
    api_->get_json("/hpo/studies/" + encoded(QString::fromStdString(study_.name)) + "/trials/" +
                       QString::number(index) + "/files",
                   [this, index](const ApiResponse& response) {
                     if (!response.ok) {
                       status_->setText(response.error.isEmpty() ? "File list failed" : response.error);
                       return;
                     }
                     show_files(index, response.raw_body.toStdString());
                   });
#else
    (void)index;
    status_->setText("Control API is not linked in this build");
#endif
  });
  connect(files_, &QListWidget::currentItemChanged, this, [this](QListWidgetItem* current, QListWidgetItem*) {
    if (!current || !api_ || study_.name.empty()) return;
    const int index = current->data(Qt::UserRole).toInt();
    const QString rel = current->data(Qt::UserRole + 1).toString();
#ifdef RP_DASHBOARD_HAS_API_CLIENT
    api_->get_bytes("/hpo/studies/" + encoded(QString::fromStdString(study_.name)) + "/trials/" +
                        QString::number(index) + "/media?rel=" + encoded(rel),
                    [this](const ApiResponse& response) {
                      if (!response.ok) {
                        status_->setText(response.error.isEmpty() ? "Image request failed" : response.error);
                        return;
                      }
                      show_image(response.raw_body);
                    });
#else
    (void)index;
    (void)rel;
    status_->setText("Control API is not linked in this build");
#endif
  });
}

void HpoWidget::set_api(ApiClient* api) {
  api_ = api;
  if (api_) reload();
}

void HpoWidget::reload() {
  if (!api_) {
    status_->setText("Control API is not attached");
    return;
  }
  status_->setText("Loading studies");
#ifdef RP_DASHBOARD_HAS_API_CLIENT
  api_->get_json("/hpo/studies", [this](const ApiResponse& response) {
    if (!response.ok) {
      status_->setText(response.error.isEmpty() ? "Could not list studies" : response.error);
      return;
    }
    show_list(response.raw_body.toStdString());
  });
#else
  status_->setText("Control API is not linked in this build");
#endif
}

void HpoWidget::show_list(const std::string& json) {
  std::vector<StudyRow> rows;
  if (!parse_study_list(json, rows)) {
    status_->setText("Study list was not valid JSON");
    return;
  }
  studies_->clear();
  for (const StudyRow& row : rows) studies_->addItem(QString::fromStdString(row.name));
  status_->setText(QString::number(static_cast<int>(rows.size())) + " studies");
}

void HpoWidget::show_study(const std::string& json) {
  if (!parse_study(json, study_)) {
    status_->setText("Study detail was not valid JSON");
    return;
  }
  QString best = "none";
  for (const TrialRow& trial : study_.trials) {
    if (trial.representative && trial.has_objective) best = cell(trial.objective);
  }
  summary_->setText(QString::fromStdString(study_.name + " · " + study_.strategy + " · " + study_.evaluator) +
                    "  budget " + QString::number(study_.budget) + "  trials " +
                    QString::number(study_.n_trials) + "  failed " + QString::number(study_.n_failed) +
                    "  representative " + best);
  pareto_->set_study(study_);
  importance_->set_study(study_);
  trials_->setRowCount(static_cast<int>(study_.trials.size()));
  for (int i = 0; i < static_cast<int>(study_.trials.size()); ++i) {
    const TrialRow& trial = study_.trials[static_cast<size_t>(i)];
    trials_->setItem(i, 0, new QTableWidgetItem(QString::number(trial.index)));
    trials_->setItem(i, 1, new QTableWidgetItem(QString::fromStdString(trial.status)));
    trials_->setItem(i, 2, new QTableWidgetItem(trial.has_objective ? cell(trial.objective) : QString()));
    trials_->setItem(i, 3, new QTableWidgetItem(trial.has_fidelity ? QString::number(trial.fidelity) : QString()));
    auto* params = new QTableWidgetItem(QString::fromStdString(trial.params));
    if (trial.on_pareto) params->setToolTip("On the Pareto front");
    trials_->setItem(i, 4, params);
  }
  files_->clear();
  preview_->clear();
  sheet_->setEnabled(true);
  status_->setText("Ready");
}

void HpoWidget::show_files(int index, const std::string& json) {
  files_->clear();
  rp::dashboard::json_lite::Value root;
  if (!rp::dashboard::json_lite::parse(json, root) || !root.is_object()) {
    status_->setText("File list was not valid JSON");
    return;
  }
  const auto* list = root.find("files");
  if (!list || !list->is_array()) return;
  for (const auto& row : list->arr_val) {
    if (!row.is_object()) continue;
    auto* item = new QListWidgetItem(QString::fromStdString(row.string_or("rel")));
    item->setData(Qt::UserRole, index);
    item->setData(Qt::UserRole + 1, QString::fromStdString(row.string_or("rel")));
    files_->addItem(item);
  }
  status_->setText(QString::number(files_->count()) + " images");
}

void HpoWidget::show_image(const QByteArray& bytes) {
  QPixmap pixmap;
  if (!pixmap.loadFromData(bytes)) {
    preview_->setText("Not a readable image");
    return;
  }
  preview_->setPixmap(pixmap.scaled(preview_->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation));
}

#if RP_HPO_HAS_SCREEN_IFACE
HpoScreen::HpoScreen(QWidget* parent) : widget_(new HpoWidget(parent)) {}

ScreenDescriptor HpoScreen::descriptor() const {
  return {"hpo", "HPO Studies", "Creation & Pipeline",
          "HPO studies: Pareto front, parameter importance, trials, trial images, comparison sheet"};
}

QWidget* HpoScreen::widget() { return widget_; }

void HpoScreen::attach(const ScreenContext& ctx) { widget_->set_api(ctx.api); }

void HpoScreen::on_activated(const NavigationRequest&) {
  if (widget_) widget_->reload();
}
#endif

}  // namespace rp::dashboard::hpo
