#include "telemetry_panel.hpp"

#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QListWidget>
#include <QMessageBox>
#include <QPointer>
#include <QPushButton>
#include <QTableWidget>
#include <QVBoxLayout>

#include "dashboard/core/api/api_client.hpp"
#include "qt_json.hpp"

namespace rp::dashboard::playtests {

namespace {
QTableWidget* make_table(const QStringList& headers, QWidget* parent) {
  auto* t = new QTableWidget(0, headers.size(), parent);
  t->setHorizontalHeaderLabels(headers);
  t->horizontalHeader()->setStretchLastSection(true);
  t->verticalHeader()->setVisible(false);
  t->setEditTriggers(QAbstractItemView::NoEditTriggers);
  t->setSelectionMode(QAbstractItemView::NoSelection);
  return t;
}
}  // namespace

TelemetryPanel::TelemetryPanel(QWidget* parent) : QWidget(parent) {
  auto* layout = new QVBoxLayout(this);
  auto* bar = new QHBoxLayout();
  auto* import_btn = new QPushButton(tr("Import file..."), this);
  auto* newest_btn = new QPushButton(tr("Import newest run"), this);
  auto* cand_btn = new QPushButton(tr("Refresh candidates"), this);
  auto* delete_btn = new QPushButton(tr("Delete import"), this);
  bar->addWidget(import_btn);
  bar->addWidget(newest_btn);
  bar->addWidget(cand_btn);
  bar->addWidget(delete_btn);
  bar->addStretch();
  layout->addLayout(bar);
  message_ = new QLabel(this);
  message_->setWordWrap(true);
  layout->addWidget(message_);

  auto* lists = new QHBoxLayout();
  auto* left = new QVBoxLayout();
  left->addWidget(new QLabel(tr("Imported runs"), this));
  runs_ = new QListWidget(this);
  left->addWidget(runs_);
  left->addWidget(new QLabel(tr("Newest local runs (candidates)"), this));
  folder_ = new QLabel(this);
  folder_->setWordWrap(true);
  left->addWidget(folder_);
  candidates_ = new QListWidget(this);
  left->addWidget(candidates_);
  lists->addLayout(left, 1);

  auto* right = new QVBoxLayout();
  right->addWidget(new QLabel(tr("Summary"), this));
  summary_ = make_table({tr("Stat"), tr("Value")}, this);
  right->addWidget(summary_, 2);
  right->addWidget(new QLabel(tr("Cards played (by id)"), this));
  cards_ = make_table({tr("Card"), tr("Plays")}, this);
  right->addWidget(cards_, 1);
  lists->addLayout(right, 2);
  layout->addLayout(lists, 1);

  connect(import_btn, &QPushButton::clicked, this, [this] {
    const QString f = QFileDialog::getOpenFileName(this, tr("Import telemetry run"), QString(),
                                                   tr("Telemetry (*.jsonl *.ndjson)"));
    if (!f.isEmpty()) import_file(f);
  });
  connect(newest_btn, &QPushButton::clicked, this, [this] { import_newest(); });
  connect(cand_btn, &QPushButton::clicked, this, [this] { refresh_candidates(); });
  connect(delete_btn, &QPushButton::clicked, this, [this] {
    const int row = runs_->currentRow();
    if (!api_ || sid_.empty() || row < 0 || row >= static_cast<int>(items_.size())) return;
    if (QMessageBox::question(this, tr("Delete telemetry"),
                              tr("Delete the imported run \"%1\"?")
                                  .arg(QString::fromStdString(items_[row].filename))) !=
        QMessageBox::Yes)
      return;
    QPointer<TelemetryPanel> self(this);
    api_->delete_json(QString::fromStdString(telemetry_path(sid_, items_[row].id)),
                      [self](const ApiResponse& r) {
                        if (!self) return;
                        if (!r.ok) return self->set_message(error_text(r), true);
                        self->set_message(tr("Telemetry import deleted."));
                        emit self->session_changed();
                      });
  });
  connect(runs_, &QListWidget::currentRowChanged, this, [this](int row) { show_item(row); });
}

void TelemetryPanel::set_session(const std::string& sid, const std::vector<TelemetryItem>& items) {
  const QString keep = runs_->currentItem() ? runs_->currentItem()->data(Qt::UserRole).toString()
                                            : QString();
  sid_ = sid;
  items_ = items;
  ++generation_;
  runs_->blockSignals(true);
  runs_->clear();
  int select = items_.empty() ? -1 : 0;
  for (int i = 0; i < static_cast<int>(items_.size()); ++i) {
    const auto& it = items_[i];
    auto* li = new QListWidgetItem(QStringLiteral("%1  (%2, %3)")
                                       .arg(QString::fromStdString(it.filename),
                                            QString::fromStdString(it.run_id),
                                            QString::fromStdString(format_bytes(it.bytes))),
                                   runs_);
    li->setData(Qt::UserRole, QString::fromStdString(it.id));
    if (li->data(Qt::UserRole).toString() == keep) select = i;
  }
  runs_->blockSignals(false);
  runs_->setCurrentRow(select);
  show_item(select);
}

void TelemetryPanel::clear() {
  set_session(std::string(), {});
  candidates_->clear();
  message_->clear();
}

int TelemetryPanel::summary_row_count() const { return summary_->rowCount(); }

void TelemetryPanel::show_item(int row) {
  summary_->setRowCount(0);
  cards_->setRowCount(0);
  if (row < 0 || row >= static_cast<int>(items_.size())) return;
  auto render = [this](const TelemetrySummary& s) {
    const auto rows = summary_rows(s);
    summary_->setRowCount(static_cast<int>(rows.size()));
    for (int i = 0; i < static_cast<int>(rows.size()); ++i) {
      summary_->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(rows[i].first)));
      summary_->setItem(i, 1, new QTableWidgetItem(QString::fromStdString(rows[i].second)));
    }
    cards_->setRowCount(static_cast<int>(s.cards_by_id.size()));
    for (int i = 0; i < static_cast<int>(s.cards_by_id.size()); ++i) {
      cards_->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(s.cards_by_id[i].first)));
      cards_->setItem(i, 1, new QTableWidgetItem(QString::number(s.cards_by_id[i].second)));
    }
  };
  render(items_[row].summary);
  if (!api_ || sid_.empty()) return;
  // Refresh from the dedicated summary route; keep the embedded copy if it fails.
  const int gen = generation_;
  const std::string tid = items_[row].id;
  QPointer<TelemetryPanel> self(this);
  api_->get_json(QString::fromStdString(telemetry_path(sid_, tid, true)),
                 [self, gen, tid, render](const ApiResponse& r) {
                   if (!self || gen != self->generation_ || !r.ok) return;
                   const int cur = self->runs_->currentRow();
                   if (cur < 0 || cur >= static_cast<int>(self->items_.size()) ||
                       self->items_[cur].id != tid)
                     return;
                   json_lite::Value root;
                   TelemetrySummary s;
                   if (response_value(r, root) && parse_telemetry_summary(root, s)) render(s);
                 });
}

void TelemetryPanel::set_message(const QString& text, bool error) {
  message_->setStyleSheet(error ? QStringLiteral("color: #c0392b;") : QString());
  message_->setText(text);
}

void TelemetryPanel::import_file(const QString& path) {
  if (!api_ || sid_.empty()) return set_message(tr("Select a session first."), true);
  const QFileInfo info(path);
  if (!is_jsonl_name(info.fileName().toStdString()))
    return set_message(tr("Only .jsonl / .ndjson telemetry files can be imported."), true);
  auto* file = new QFile(path);
  if (!file->open(QIODevice::ReadOnly)) {
    delete file;
    return set_message(tr("Cannot read %1").arg(info.fileName()), true);
  }
  set_message(tr("Importing %1...").arg(info.fileName()));
  QPointer<TelemetryPanel> self(this);
  api_->post_device(
      QString::fromStdString(telemetry_path(sid_)), file,
      {{"X-File-Name", QByteArray::fromStdString(percent_encode(info.fileName().toStdString()))}},
      [self](const ApiResponse& r) {
        if (!self) return;
        if (!r.ok) return self->set_message(error_text(r), true);
        self->set_message(tr("Telemetry imported."));
        emit self->session_changed();
      });
}

void TelemetryPanel::import_newest() {
  if (!api_ || sid_.empty()) return set_message(tr("Select a session first."), true);
  set_message(tr("Importing newest run..."));
  QPointer<TelemetryPanel> self(this);
  api_->post_json(QString::fromStdString(telemetry_path(sid_)), QJsonObject{{"auto", true}},
                  [self](const ApiResponse& r) {
                    if (!self) return;
                    if (!r.ok) return self->set_message(error_text(r), true);
                    self->set_message(tr("Newest run imported."));
                    emit self->session_changed();
                  });
}

void TelemetryPanel::refresh_candidates() {
  if (!api_) return;
  QPointer<TelemetryPanel> self(this);
  api_->get_json("/playtests/telemetry/candidates", [self](const ApiResponse& r) {
    if (!self) return;
    if (!r.ok) return self->set_message(error_text(r), true);
    json_lite::Value root;
    CandidateList list;
    if (!response_value(r, root) || !parse_candidates(root, list))
      return self->set_message(tr("Unexpected candidates response"), true);
    self->folder_->setText(QString::fromStdString(list.folder));
    self->candidates_->clear();
    for (const auto& c : list.runs) {
      self->candidates_->addItem(QStringLiteral("%1  [%2, %3]")
                                     .arg(QString::fromStdString(c.path_name),
                                          QString::fromStdString(c.run_id),
                                          QString::fromStdString(format_bytes(c.bytes))));
    }
    if (list.runs.empty()) self->set_message(tr("No local telemetry runs found."));
  });
}

}  // namespace rp::dashboard::playtests
