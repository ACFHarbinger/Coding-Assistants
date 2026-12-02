#include "playtests_screen.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QSlider>
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextBrowser>
#include <QVBoxLayout>

#include "../common/screen_status_strip.hpp"
#include "compare_view.hpp"
#include "dashboard/core/api/api_client.hpp"
#include "media_panel.hpp"
#include "qt_json.hpp"
#include "telemetry_panel.hpp"

namespace rp::dashboard::playtests {

namespace {
QString qs(const std::string& s) { return QString::fromStdString(s); }
}  // namespace

PlaytestsWidget::PlaytestsWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void PlaytestsWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  status_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->addWidget(status_);
  connect(status_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload_list(); });

  main_tabs_ = new QTabWidget(this);
  auto* split = new QSplitter(Qt::Horizontal, main_tabs_);
  split->addWidget(build_list_pane());
  split->addWidget(build_detail_pane());
  split->setStretchFactor(0, 2);
  split->setStretchFactor(1, 3);
  main_tabs_->addTab(split, tr("Sessions"));
  compare_ = new CompareView(main_tabs_);
  main_tabs_->addTab(compare_, tr("Compare"));
  root->addWidget(main_tabs_, 1);
  connect(main_tabs_, &QTabWidget::currentChanged, this, [this](int i) {
    if (i == 1) compare_->reload();
  });
  set_detail_enabled(false);
}

QWidget* PlaytestsWidget::build_list_pane() {
  auto* w = new QWidget(this);
  auto* l = new QVBoxLayout(w);
  auto* filters = new QHBoxLayout();
  f_build_ = new QLineEdit(w);
  f_build_->setPlaceholderText(tr("build"));
  f_proto_ = new QLineEdit(w);
  f_proto_->setPlaceholderText(tr("prototype"));
  f_tester_ = new QLineEdit(w);
  f_tester_->setPlaceholderText(tr("tester"));
  f_status_ = new QComboBox(w);
  f_status_->addItems({tr("any status"), "draft", "final"});
  for (QWidget* x : {static_cast<QWidget*>(f_build_), static_cast<QWidget*>(f_proto_),
                     static_cast<QWidget*>(f_tester_), static_cast<QWidget*>(f_status_)})
    filters->addWidget(x);
  l->addLayout(filters);

  auto* sort = new QHBoxLayout();
  sort->addWidget(new QLabel(tr("Sort"), w));
  f_sort_ = new QComboBox(w);
  f_sort_->addItem(tr("date"), "date");
  f_sort_->addItem(tr("score"), "score");
  f_order_ = new QComboBox(w);
  f_order_->addItem(tr("descending"), "desc");
  f_order_->addItem(tr("ascending"), "asc");
  sort->addWidget(f_sort_);
  sort->addWidget(f_order_);
  auto* refresh = new QPushButton(tr("Refresh"), w);
  auto* add = new QPushButton(tr("New session"), w);
  delete_btn_ = new QPushButton(tr("Delete"), w);
  delete_btn_->setEnabled(false);
  sort->addStretch();
  sort->addWidget(refresh);
  sort->addWidget(add);
  sort->addWidget(delete_btn_);
  l->addLayout(sort);

  table_ = new QTableWidget(0, 7, w);
  table_->setHorizontalHeaderLabels({tr("Date"), tr("Build"), tr("Tester"), tr("Proto"),
                                     tr("Status"), tr("Score"), tr("Media/Tel")});
  table_->horizontalHeader()->setStretchLastSection(true);
  table_->verticalHeader()->setVisible(false);
  table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  table_->setSelectionMode(QAbstractItemView::SingleSelection);
  table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  l->addWidget(table_, 1);
  count_label_ = new QLabel(w);
  l->addWidget(count_label_);

  connect(refresh, &QPushButton::clicked, this, [this] { reload_list(); });
  connect(add, &QPushButton::clicked, this, [this] { new_session(); });
  connect(delete_btn_, &QPushButton::clicked, this, [this] { delete_session(); });
  for (QLineEdit* e : {f_build_, f_proto_, f_tester_})
    connect(e, &QLineEdit::returnPressed, this, [this] { reload_list(); });
  for (QComboBox* c : {f_status_, f_sort_, f_order_})
    connect(c, &QComboBox::currentIndexChanged, this, [this] { reload_list(); });
  connect(table_, &QTableWidget::itemSelectionChanged, this, [this] {
    const auto rows = table_->selectionModel()->selectedRows();
    if (rows.isEmpty()) return;
    const std::string id = table_->item(rows.first().row(), 0)->data(Qt::UserRole).toString().toStdString();
    if (id == current_id_) return;
    if (!confirm_leave()) {
      // restore previous selection
      for (int r = 0; r < table_->rowCount(); ++r) {
        if (table_->item(r, 0)->data(Qt::UserRole).toString().toStdString() == current_id_) {
          table_->blockSignals(true);
          table_->selectRow(r);
          table_->blockSignals(false);
          return;
        }
      }
      return;
    }
    open_session(id);
  });
  return w;
}

QWidget* PlaytestsWidget::build_detail_pane() {
  auto* w = new QWidget(this);
  auto* l = new QVBoxLayout(w);
  detail_tabs_ = new QTabWidget(w);

  // Metadata
  auto* meta = new QWidget(detail_tabs_);
  auto* form = new QFormLayout(meta);
  commit_ = new QLineEdit(meta);
  version_ = new QLineEdit(meta);
  platform_ = new QComboBox(meta);
  platform_->setEditable(true);
  platform_->addItems({"", "linux", "windows", "macos", "steamdeck"});
  tester_ = new QLineEdit(meta);
  tester_->setMaxLength(32);
  prototype_ = new QLineEdit(meta);
  prototype_->setMaxLength(16);
  duration_ = new QLineEdit(meta);
  duration_->setPlaceholderText(tr("seconds, blank = unknown"));
  status_box_ = new QComboBox(meta);
  status_box_->addItems({"draft", "final"});
  meta_info_ = new QLabel(meta);
  form->addRow(tr("Build commit"), commit_);
  form->addRow(tr("Build version"), version_);
  form->addRow(tr("Platform"), platform_);
  form->addRow(tr("Tester handle"), tester_);
  form->addRow(tr("Prototype tag"), prototype_);
  form->addRow(tr("Duration (s)"), duration_);
  form->addRow(tr("Status"), status_box_);
  form->addRow(QString(), meta_info_);
  detail_tabs_->addTab(meta, tr("Metadata"));

  // Notes
  auto* notes = new QWidget(detail_tabs_);
  auto* nl = new QHBoxLayout(notes);
  notes_ = new QPlainTextEdit(notes);
  notes_->setPlaceholderText(tr("Markdown notes"));
  preview_ = new QTextBrowser(notes);
  nl->addWidget(notes_, 1);
  nl->addWidget(preview_, 1);
  detail_tabs_->addTab(notes, tr("Notes"));

  // Scores
  auto* scores = new QWidget(detail_tabs_);
  auto* sl = new QVBoxLayout(scores);
  auto* grid = new QFormLayout();
  for (int i = 0; i < kScoreCount; ++i) {
    auto* row = new QHBoxLayout();
    sliders_[i] = new QSlider(Qt::Horizontal, scores);
    sliders_[i]->setRange(1, 10);
    sliders_[i]->setValue(5);
    sliders_[i]->setTickInterval(1);
    sliders_[i]->setTickPosition(QSlider::TicksBelow);
    score_labels_[i] = new QLabel(scores);
    score_labels_[i]->setMinimumWidth(40);
    unset_[i] = new QCheckBox(tr("unset"), scores);
    row->addWidget(sliders_[i], 1);
    row->addWidget(score_labels_[i]);
    row->addWidget(unset_[i]);
    grid->addRow(qs(kScoreNames[i]), row);
    connect(sliders_[i], &QSlider::valueChanged, this, [this, i] {
      update_score_label(i);
      mark_dirty();
    });
    connect(unset_[i], &QCheckBox::toggled, this, [this, i] {
      sliders_[i]->setEnabled(!unset_[i]->isChecked());
      update_score_label(i);
      mark_dirty();
    });
  }
  sl->addLayout(grid);
  sl->addWidget(new QLabel(tr("Custom scores"), scores));
  custom_table_ = new QTableWidget(0, 3, scores);
  custom_table_->setHorizontalHeaderLabels({tr("Name"), tr("Value (1-10)"), tr("Comment")});
  custom_table_->horizontalHeader()->setStretchLastSection(true);
  sl->addWidget(custom_table_, 1);
  auto* crow = new QHBoxLayout();
  auto* add_c = new QPushButton(tr("Add row"), scores);
  auto* rm_c = new QPushButton(tr("Remove row"), scores);
  crow->addWidget(add_c);
  crow->addWidget(rm_c);
  crow->addStretch();
  sl->addLayout(crow);
  detail_tabs_->addTab(scores, tr("Scores"));
  connect(add_c, &QPushButton::clicked, this, [this] {
    add_custom_row({"", 5, ""});
    mark_dirty();
  });
  connect(rm_c, &QPushButton::clicked, this, [this] {
    const int r = custom_table_->currentRow();
    if (r >= 0) {
      custom_table_->removeRow(r);
      mark_dirty();
    }
  });

  media_ = new MediaPanel(detail_tabs_);
  telemetry_ = new TelemetryPanel(detail_tabs_);
  detail_tabs_->addTab(media_, tr("Media"));
  detail_tabs_->addTab(telemetry_, tr("Telemetry"));
  l->addWidget(detail_tabs_, 1);

  auto* bar = new QHBoxLayout();
  save_btn_ = new QPushButton(tr("Save session"), w);
  save_msg_ = new QLabel(w);
  save_msg_->setWordWrap(true);
  bar->addWidget(save_btn_);
  bar->addWidget(save_msg_, 1);
  l->addLayout(bar);

  connect(save_btn_, &QPushButton::clicked, this, [this] { save_session(); });
  for (QLineEdit* e : {commit_, version_, tester_, prototype_, duration_})
    connect(e, &QLineEdit::textEdited, this, [this] { mark_dirty(); });
  connect(platform_, &QComboBox::editTextChanged, this, [this] { mark_dirty(); });
  connect(status_box_, &QComboBox::currentIndexChanged, this, [this] { mark_dirty(); });
  connect(notes_, &QPlainTextEdit::textChanged, this, [this] {
    render_preview();
    mark_dirty();
  });
  connect(custom_table_, &QTableWidget::itemChanged, this, [this] { mark_dirty(); });

  connect(media_, &MediaPanel::session_changed, this, [this] { reload_current(); });
  connect(telemetry_, &TelemetryPanel::session_changed, this, [this] { reload_current(); });
  for (int i = 0; i < kScoreCount; ++i) update_score_label(i);
  return w;
}

void PlaytestsWidget::set_api(rp::dashboard::ApiClient* api) {
  api_ = api;
  media_->set_api(api);
  telemetry_->set_api(api);
  compare_->set_api(api);
}

int PlaytestsWidget::row_count() const { return table_->rowCount(); }

void PlaytestsWidget::mark_dirty() {
  if (loading_form_) return;
  dirty_ = true;
  save_msg_->setStyleSheet(QString());
  save_msg_->setText(tr("Unsaved changes"));
}

void PlaytestsWidget::update_score_label(int i) {
  score_labels_[i]->setText(unset_[i]->isChecked() ? QStringLiteral("-")
                                                   : QString::number(sliders_[i]->value()));
}

void PlaytestsWidget::render_preview() { preview_->setMarkdown(notes_->toPlainText()); }

void PlaytestsWidget::set_detail_enabled(bool on) {
  detail_tabs_->setEnabled(on);
  save_btn_->setEnabled(on);
  delete_btn_->setEnabled(on);
}

ListFilter PlaytestsWidget::current_filter() const {
  ListFilter f;
  f.build = f_build_->text().trimmed().toStdString();
  f.prototype = f_proto_->text().trimmed().toStdString();
  f.tester = f_tester_->text().trimmed().toStdString();
  f.status = f_status_->currentIndex() == 0 ? std::string() : f_status_->currentText().toStdString();
  f.sort = f_sort_->currentData().toString().toStdString();
  f.order = f_order_->currentData().toString().toStdString();
  return f;
}

void PlaytestsWidget::reload_list() {
  if (!api_) return;
  const int gen = ++list_gen_;
  status_->set_loading(tr("Loading playtest sessions..."));
  QPointer<PlaytestsWidget> self(this);
  api_->get_json(qs(build_list_path(current_filter())), [self, gen](const ApiResponse& r) {
    if (!self || gen != self->list_gen_) return;
    if (!r.ok) {
      self->status_->set_error(error_text(r));
      return;
    }
    json_lite::Value root;
    SessionList list;
    if (!response_value(r, root) || !parse_session_list(root, list)) {
      self->status_->set_error(tr("Unexpected sessions response"));
      return;
    }
    self->status_->clear();
    self->set_session_rows(list);
    if (list.sessions.empty()) {
      self->status_->set_empty(tr("No playtest sessions yet"),
                               tr("Press New session to record one."));
    }
  });
}

void PlaytestsWidget::set_session_rows(const SessionList& list) {
  list_ = list;
  table_->blockSignals(true);
  table_->setRowCount(static_cast<int>(list.sessions.size()));
  int select = -1;
  for (int i = 0; i < static_cast<int>(list.sessions.size()); ++i) {
    const auto& s = list.sessions[i];
    auto put = [&](int col, const QString& text) {
      auto* it = new QTableWidgetItem(text);
      if (col == 0) it->setData(Qt::UserRole, qs(s.id));
      table_->setItem(i, col, it);
    };
    put(0, qs(s.created_at.substr(0, 16)));
    put(1, qs(s.build));
    put(2, qs(s.tester));
    put(3, qs(s.prototype));
    put(4, qs(s.status));
    put(5, qs(format_score(s.score_avg)));
    put(6, QStringLiteral("%1 / %2").arg(s.media_count).arg(s.telemetry_count));
    if (s.id == current_id_) select = i;
  }
  if (select >= 0) table_->selectRow(select);
  table_->blockSignals(false);
  count_label_->setText(tr("%1 of %2 sessions").arg(list.sessions.size()).arg(list.total));
}

bool PlaytestsWidget::confirm_leave() {
  if (!dirty_ || current_id_.empty()) return true;
  const auto choice = QMessageBox::question(
      this, tr("Unsaved changes"), tr("Save changes to the current session first?"),
      QMessageBox::Save | QMessageBox::Discard | QMessageBox::Cancel);
  if (choice == QMessageBox::Cancel) return false;
  if (choice == QMessageBox::Save) save_session();
  return true;
}

void PlaytestsWidget::open_session(const std::string& id) {
  if (!api_) return;
  const int gen = ++session_gen_;
  QPointer<PlaytestsWidget> self(this);
  api_->get_json(qs(session_path(id)), [self, gen, id](const ApiResponse& r) {
    if (!self || gen != self->session_gen_) return;
    if (!r.ok) {
      self->save_msg_->setStyleSheet(QStringLiteral("color: #c0392b;"));
      self->save_msg_->setText(error_text(r));
      return;
    }
    json_lite::Value root;
    Session s;
    if (!response_value(r, root) || !parse_session(root, s)) {
      self->save_msg_->setText(tr("Unexpected session response"));
      return;
    }
    self->show_session(s);
  });
}

void PlaytestsWidget::reload_current() {
  if (!current_id_.empty()) open_session(current_id_);
  reload_list();
}

void PlaytestsWidget::add_custom_row(const CustomScore& c) {
  loading_form_ = true;
  const int r = custom_table_->rowCount();
  custom_table_->insertRow(r);
  custom_table_->setItem(r, 0, new QTableWidgetItem(qs(c.name)));
  auto* spin = new QSpinBox(custom_table_);
  spin->setRange(1, 10);
  spin->setValue(c.value);
  connect(spin, &QSpinBox::valueChanged, this, [this] { mark_dirty(); });
  custom_table_->setCellWidget(r, 1, spin);
  custom_table_->setItem(r, 2, new QTableWidgetItem(qs(c.comment)));
  loading_form_ = false;
}

void PlaytestsWidget::show_session(const Session& s) {
  session_ = s;
  current_id_ = s.id;
  loading_form_ = true;
  commit_->setText(qs(s.build_commit));
  version_->setText(qs(s.build_version));
  platform_->setCurrentText(qs(s.platform));
  tester_->setText(qs(s.tester));
  prototype_->setText(qs(s.prototype));
  duration_->setText(s.duration_s ? QString::number(*s.duration_s) : QString());
  status_box_->setCurrentText(qs(s.status));
  meta_info_->setText(tr("id %1 - created %2 - updated %3")
                          .arg(qs(s.id.substr(0, 8)), qs(s.created_at), qs(s.updated_at)));
  notes_->setPlainText(qs(s.notes));
  render_preview();
  for (int i = 0; i < kScoreCount; ++i) {
    unset_[i]->setChecked(!s.scores[i]);
    sliders_[i]->setEnabled(s.scores[i].has_value());
    sliders_[i]->setValue(s.scores[i].value_or(5));
    update_score_label(i);
  }
  custom_table_->setRowCount(0);
  loading_form_ = false;
  for (const auto& c : s.custom_scores) add_custom_row(c);
  loading_form_ = true;
  media_->set_session(s.id, s.media);
  telemetry_->set_session(s.id, s.telemetry);
  loading_form_ = false;
  dirty_ = false;
  save_msg_->clear();
  set_detail_enabled(true);
  // keep the list selection aligned with the open session
  for (int r = 0; r < table_->rowCount(); ++r) {
    if (table_->item(r, 0)->data(Qt::UserRole).toString().toStdString() == s.id &&
        !table_->item(r, 0)->isSelected()) {
      table_->blockSignals(true);
      table_->selectRow(r);
      table_->blockSignals(false);
      break;
    }
  }
}

Session PlaytestsWidget::collect_session() const {
  Session s = session_;
  s.build_commit = commit_->text().trimmed().toStdString();
  s.build_version = version_->text().trimmed().toStdString();
  s.platform = platform_->currentText().trimmed().toStdString();
  s.tester = tester_->text().trimmed().toStdString();
  s.prototype = prototype_->text().trimmed().toStdString();
  bool ok = false;
  const double d = duration_->text().trimmed().toDouble(&ok);
  s.duration_s = ok ? std::optional<double>(d) : std::nullopt;
  s.status = status_box_->currentText().toStdString();
  s.notes = notes_->toPlainText().toStdString();
  for (int i = 0; i < kScoreCount; ++i) {
    s.scores[i] = unset_[i]->isChecked() ? std::nullopt : std::optional<int>(sliders_[i]->value());
  }
  s.custom_scores.clear();
  for (int r = 0; r < custom_table_->rowCount(); ++r) {
    CustomScore c;
    if (auto* it = custom_table_->item(r, 0)) c.name = it->text().trimmed().toStdString();
    if (auto* sp = qobject_cast<QSpinBox*>(custom_table_->cellWidget(r, 1))) c.value = sp->value();
    if (auto* it = custom_table_->item(r, 2)) c.comment = it->text().toStdString();
    s.custom_scores.push_back(c);
  }
  return s;
}

void PlaytestsWidget::save_session() {
  if (!api_ || current_id_.empty()) return;
  const Session s = collect_session();
  const std::string err = validate_session(s);
  if (!err.empty()) {
    save_msg_->setStyleSheet(QStringLiteral("color: #c0392b;"));
    save_msg_->setText(qs(err));
    return;
  }
  save_msg_->setStyleSheet(QString());
  save_msg_->setText(tr("Saving..."));
  QPointer<PlaytestsWidget> self(this);
  api_->patch_json(qs(session_path(current_id_)), to_qjson(build_session_payload(s)),
                   [self](const ApiResponse& r) {
                     if (!self) return;
                     if (!r.ok) {
                       self->save_msg_->setStyleSheet(QStringLiteral("color: #c0392b;"));
                       self->save_msg_->setText(error_text(r));
                       return;
                     }
                     json_lite::Value root;
                     Session saved;
                     if (response_value(r, root) && parse_session(root, saved)) self->show_session(saved);
                     self->dirty_ = false;
                     self->save_msg_->setText(tr("Saved."));
                     self->reload_list();
                   });
}

void PlaytestsWidget::new_session() {
  if (!api_) return;
  if (!confirm_leave()) return;
  QPointer<PlaytestsWidget> self(this);
  api_->post_json("/playtests/sessions", QJsonObject{{"status", "draft"}},
                  [self](const ApiResponse& r) {
                    if (!self) return;
                    if (!r.ok) {
                      self->status_->set_error(error_text(r));
                      return;
                    }
                    json_lite::Value root;
                    Session s;
                    if (response_value(r, root) && parse_session(root, s)) {
                      self->show_session(s);
                    }
                    self->reload_list();
                  });
}

void PlaytestsWidget::delete_session() {
  if (!api_ || current_id_.empty()) return;
  if (QMessageBox::question(this, tr("Delete session"),
                            tr("Delete this playtest session and all of its media and telemetry? "
                               "This cannot be undone.")) != QMessageBox::Yes)
    return;
  const std::string id = current_id_;
  QPointer<PlaytestsWidget> self(this);
  api_->delete_json(qs(session_path(id)), [self, id](const ApiResponse& r) {
    if (!self) return;
    if (!r.ok) {
      self->status_->set_error(error_text(r));
      return;
    }
    if (self->current_id_ == id) {
      self->current_id_.clear();
      self->dirty_ = false;
      self->media_->clear();
      self->telemetry_->clear();
      self->set_detail_enabled(false);
      self->save_msg_->clear();
    }
    self->reload_list();
  });
}

PlaytestsScreen::PlaytestsScreen(QWidget* parent) { widget_ = new PlaytestsWidget(parent); }

rp::dashboard::ScreenDescriptor PlaytestsScreen::descriptor() const {
  return {"playtests", "Playtests", "Command & Telemetry",
          "Playtest sessions: notes, scores, media, telemetry, and build comparison"};
}

void PlaytestsScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void PlaytestsScreen::on_activated(const rp::dashboard::NavigationRequest&) {
  widget_->reload_list();
}

}  // namespace rp::dashboard::playtests
