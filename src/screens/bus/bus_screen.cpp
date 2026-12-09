#include "bus_screen.hpp"

#include <QAbstractItemView>
#include <QBrush>
#include <QColor>
#include <QHeaderView>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSplitter>

#include "core/json/json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "net/api_client.hpp"
#endif

namespace rp::dashboard::bus {

namespace {

QString qs(const std::string& s) { return QString::fromStdString(s); }

QTableWidgetItem* cell(const QString& text, bool highlight = false) {
  auto* item = new QTableWidgetItem(text);
  item->setFlags(item->flags() & ~Qt::ItemIsEditable);
  if (highlight) {
    // Explicit foreground so warning rows stay readable in light and dark themes.
    item->setBackground(QBrush(QColor(255, 214, 214)));
    item->setForeground(QBrush(QColor(80, 0, 0)));
  }
  return item;
}

QTableWidgetItem* status_cell(const std::string& status) {
  auto* item = cell(qs(status), status == "blocked");
  if (status == "in_progress") {
    item->setBackground(QBrush(QColor(219, 234, 254)));
    item->setForeground(QBrush(QColor(30, 58, 138)));
  } else if (status == "review") {
    item->setBackground(QBrush(QColor(254, 243, 199)));
    item->setForeground(QBrush(QColor(120, 53, 15)));
  } else if (status == "done") {
    item->setBackground(QBrush(QColor(220, 252, 231)));
    item->setForeground(QBrush(QColor(20, 83, 45)));
  }
  return item;
}

}  // namespace

BusWidget::BusWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void BusWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  auto* top = new QHBoxLayout();
  refresh_btn_ = new QPushButton("Refresh", this);
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { reload(); });
  top->addWidget(refresh_btn_);
  top->addStretch();
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  error_label_->setWordWrap(true);
  layout->addWidget(error_label_);

  summary_ = new QLabel("Not loaded yet.", this);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);

  tabs_ = new QTabWidget(this);
  tabs_->addTab(build_board_tab(), "Board");
  tabs_->addTab(build_questions_tab(), "Waiting on Cross");
  tabs_->addTab(build_claims_tab(), "Claims & GPU");
  tabs_->addTab(build_feed_tab(), "Raw Feed");
  layout->addWidget(tabs_, 1);
}

QWidget* BusWidget::build_board_tab() {
  auto* tab = new QWidget(this);
  auto* layout = new QVBoxLayout(tab);

  auto* bar = new QHBoxLayout();
  bar->addWidget(new QLabel("Status:", tab));
  board_filter_ = new QComboBox(tab);
  board_filter_->addItems({"All", "open", "in_progress", "blocked", "review", "done"});
  connect(board_filter_, &QComboBox::currentTextChanged, this, [this] { render_board(); });
  bar->addWidget(board_filter_);
  bar->addSpacing(12);
  board_summary_ = new QLabel("0 tasks", tab);
  bar->addWidget(board_summary_, 1);
  layout->addLayout(bar);

  board_table_ = new QTableWidget(0, 6, tab);
  board_table_->setHorizontalHeaderLabels(
      {"Task", "Status", "Assignee", "Title", "Branch", "Updated"});
  board_table_->horizontalHeader()->setStretchLastSection(true);
  board_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  board_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  board_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  layout->addWidget(board_table_, 1);
  return tab;
}

QWidget* BusWidget::build_questions_tab() {
  auto* tab = new QWidget(this);
  auto* layout = new QVBoxLayout(tab);

  auto* bar = new QHBoxLayout();
  show_answered_ = new QCheckBox("Show answered", tab);
  connect(show_answered_, &QCheckBox::toggled, this, [this] { reload_questions_only(); });
  bar->addWidget(show_answered_);
  bar->addSpacing(12);
  questions_summary_ = new QLabel("0 waiting on Cross", tab);
  bar->addWidget(questions_summary_, 1);
  layout->addLayout(bar);

  auto* splitter = new QSplitter(Qt::Vertical, tab);

  questions_table_ = new QTableWidget(0, 5, splitter);
  questions_table_->setHorizontalHeaderLabels({"ID", "From", "Task", "Title", "State"});
  questions_table_->horizontalHeader()->setStretchLastSection(true);
  questions_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  questions_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  questions_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  connect(questions_table_, &QTableWidget::currentCellChanged, this,
          [this](int currentRow, int, int, int) { render_selected_question(currentRow); });
  splitter->addWidget(questions_table_);

  auto* detail = new QWidget(splitter);
  auto* dlay = new QVBoxLayout(detail);
  question_title_ = new QLabel("Select a question to view and answer in place.", detail);
  question_title_->setWordWrap(true);
  dlay->addWidget(question_title_);

  question_body_ = new QPlainTextEdit(detail);
  question_body_->setReadOnly(true);
  question_body_->setMinimumHeight(80);
  dlay->addWidget(question_body_, 1);

  options_row_ = new QHBoxLayout();
  dlay->addLayout(options_row_);

  auto* reply_row = new QHBoxLayout();
  reply_edit_ = new QLineEdit(detail);
  reply_edit_->setPlaceholderText("Optional note or free-text answer…");
  send_reply_btn_ = new QPushButton("Send reply", detail);
  send_reply_btn_->setEnabled(false);
  connect(send_reply_btn_, &QPushButton::clicked, this, [this] { submit_answer(""); });
  reply_row->addWidget(reply_edit_, 1);
  reply_row->addWidget(send_reply_btn_);
  dlay->addLayout(reply_row);

  answer_status_ = new QLabel(detail);
  answer_status_->setWordWrap(true);
  dlay->addWidget(answer_status_);

  splitter->addWidget(detail);
  splitter->setStretchFactor(0, 1);
  splitter->setStretchFactor(1, 1);
  layout->addWidget(splitter, 1);
  return tab;
}

QWidget* BusWidget::build_claims_tab() {
  auto* tab = new QWidget(this);
  auto* layout = new QVBoxLayout(tab);

  layout->addWidget(new QLabel("GPU slots", tab));
  gpu_table_ = new QTableWidget(0, 5, tab);
  gpu_table_->setHorizontalHeaderLabels({"Slot", "State", "Held by", "Since", "Claim"});
  gpu_table_->horizontalHeader()->setStretchLastSection(true);
  gpu_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  gpu_table_->setMaximumHeight(140);
  layout->addWidget(gpu_table_);

  layout->addWidget(new QLabel("Open claims (stale ones highlighted)", tab));
  claims_table_ = new QTableWidget(0, 6, tab);
  claims_table_->setHorizontalHeaderLabels({"Since", "Age", "Agent", "GPU", "Claim", "Line"});
  claims_table_->horizontalHeader()->setStretchLastSection(true);
  claims_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  layout->addWidget(claims_table_, 1);
  return tab;
}

QWidget* BusWidget::build_feed_tab() {
  auto* tab = new QWidget(this);
  auto* layout = new QVBoxLayout(tab);

  feed_summary_ = new QLabel("0 events", tab);
  layout->addWidget(feed_summary_);

  auto* splitter = new QSplitter(Qt::Vertical, tab);
  feed_table_ = new QTableWidget(0, 6, splitter);
  feed_table_->setHorizontalHeaderLabels({"When", "Type", "Agent", "Task", "Title", "Line"});
  feed_table_->horizontalHeader()->setStretchLastSection(true);
  feed_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  feed_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  feed_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  connect(feed_table_, &QTableWidget::currentCellChanged, this,
          [this](int currentRow, int, int, int) { render_selected_feed_event(currentRow); });
  splitter->addWidget(feed_table_);

  feed_body_ = new QPlainTextEdit(splitter);
  feed_body_->setReadOnly(true);
  feed_body_->setPlaceholderText("Select an event to read its Markdown body.");
  feed_body_->setMinimumHeight(80);
  splitter->addWidget(feed_body_);
  splitter->setStretchFactor(0, 2);
  splitter->setStretchFactor(1, 1);

  layout->addWidget(splitter, 1);
  return tab;
}

void BusWidget::set_api(ApiClient* api) { api_ = api; }

void BusWidget::set_answer_handler(AnswerHandler handler) {
  answer_handler_ = std::move(handler);
}

void BusWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Reading the agent bus…"));

  api_->get_json("/bus/claims", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      error_label_->setText("bus failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(),
                                         root)) {
      status_strip_->settle();
      error_label_->setText("bus: invalid JSON");
      return;
    }
    Report report;
    if (!parse_report(root, report)) {
      status_strip_->settle();
      error_label_->setText("bus: unexpected shape");
      return;
    }
    status_strip_->settle();
    error_label_->clear();
    set_report(report);
  });

  api_->get_json("/bus/board", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      board_summary_->setText("Board unavailable (" + resp.error + ")");
      return;
    }
    rp::dashboard::json_lite::Value root;
    BoardReport board;
    if (rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(),
                                        root) &&
        parse_board_report(root, board)) {
      set_board_report(board);
    }
  });

  reload_questions_only();

  api_->get_json("/bus/feed?limit=100", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      feed_summary_->setText("Feed unavailable (" + resp.error + ")");
      return;
    }
    rp::dashboard::json_lite::Value root;
    FeedReport feed;
    if (rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(),
                                        root) &&
        parse_feed_report(root, feed)) {
      set_feed_report(feed);
    }
  });
#endif
}

void BusWidget::reload_questions_only() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  const QString path =
      show_answered_->isChecked() ? QStringLiteral("/bus/questions?all=1")
                                  : QStringLiteral("/bus/questions");
  api_->get_json(path, [this](const ApiResponse& resp) {
    if (!resp.ok) {
      questions_summary_->setText("Questions unavailable (" + resp.error + ")");
      return;
    }
    rp::dashboard::json_lite::Value root;
    QuestionsReport qr;
    if (rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(),
                                        root) &&
        parse_questions_report(root, qr)) {
      set_questions_report(qr);
    }
  });
#endif
}

void BusWidget::set_report(const Report& report) {
  report_ = report;
  claims_loaded_ = true;
  render_claims();
  render_summary();
}

void BusWidget::set_board_report(const BoardReport& report) {
  board_report_ = report;
  board_loaded_ = true;
  render_board();
  render_summary();
}

void BusWidget::set_questions_report(const QuestionsReport& report) {
  questions_report_ = report;
  questions_loaded_ = true;
  render_questions();
  render_summary();
}

void BusWidget::set_feed_report(const FeedReport& report) {
  feed_report_ = report;
  feed_loaded_ = true;
  render_feed();
  render_summary();
}

void BusWidget::render_summary() {
  if (!claims_loaded_ && !board_loaded_ && !questions_loaded_ && !feed_loaded_) return;
  std::string line;
  if (claims_loaded_) {
    line = summary_line(report_);
  }
  if (board_loaded_) {
    if (!line.empty()) line += " · ";
    line += board_summary_line(board_report_);
  }
  if (questions_loaded_) {
    if (!line.empty()) line += " · ";
    line += questions_summary_line(questions_report_);
  }
  const std::string bus_name = !report_.bus_path_name.empty()
                                   ? report_.bus_path_name
                                   : (!board_report_.bus_path_name.empty()
                                          ? board_report_.bus_path_name
                                          : feed_report_.bus_path_name);
  const int64_t posts = claims_loaded_ ? report_.posts
                                       : (board_loaded_ ? board_report_.posts : feed_report_.posts);
  if (!bus_name.empty()) {
    line += " · " + bus_name + ", " + std::to_string(posts) + " posts";
  }
  if (claims_loaded_) {
    line += " · stale after " + format_age(report_.stale_after_minutes);
  }
  summary_->setText(qs(line));
}

void BusWidget::render_board() {
  board_summary_->setText(qs(board_summary_line(board_report_)));
  const QString filter = board_filter_->currentText();
  std::vector<const BoardItem*> shown;
  for (const auto& item : board_report_.items) {
    if (filter == "All" || qs(item.status) == filter) {
      shown.push_back(&item);
    }
  }
  board_table_->setRowCount(static_cast<int>(shown.size()));
  for (int i = 0; i < static_cast<int>(shown.size()); ++i) {
    const auto& item = *shown[static_cast<size_t>(i)];
    board_table_->setItem(i, 0, cell(qs(item.task)));
    board_table_->setItem(i, 1, status_cell(item.status));
    board_table_->setItem(i, 2, cell(qs(item.assignee.empty() ? item.from : item.assignee)));
    board_table_->setItem(i, 3, cell(qs(item.title)));
    board_table_->setItem(i, 4, cell(qs(item.branch)));
    board_table_->setItem(i, 5, cell(qs(item.updated_at)));
  }
}

void BusWidget::render_questions() {
  questions_summary_->setText(qs(questions_summary_line(questions_report_)));
  if (questions_report_.waiting_count > 0) {
    tabs_->setTabText(
        1, QString("Waiting on Cross (%1)").arg(questions_report_.waiting_count));
  } else {
    tabs_->setTabText(1, "Waiting on Cross");
  }

  questions_table_->setRowCount(static_cast<int>(questions_report_.questions.size()));
  for (int i = 0; i < static_cast<int>(questions_report_.questions.size()); ++i) {
    const auto& q = questions_report_.questions[static_cast<size_t>(i)];
    questions_table_->setItem(i, 0, cell(qs(q.id)));
    questions_table_->setItem(i, 1, cell(qs(q.from)));
    questions_table_->setItem(i, 2, cell(qs(q.task)));
    questions_table_->setItem(i, 3, cell(qs(q.title)));
    questions_table_->setItem(i, 4, status_cell(q.answered ? "done" : "blocked"));
  }
  if (!questions_report_.questions.empty()) {
    questions_table_->selectRow(0);
    render_selected_question(0);
  } else {
    selected_question_id_.clear();
    clear_option_buttons();
    question_title_->setText("No questions waiting on Cross.");
    question_body_->clear();
    send_reply_btn_->setEnabled(false);
  }
}

void BusWidget::clear_option_buttons() {
  for (auto* btn : option_buttons_) {
    options_row_->removeWidget(btn);
    btn->deleteLater();
  }
  option_buttons_.clear();
}

void BusWidget::render_selected_question(int row) {
  clear_option_buttons();
  if (row < 0 || row >= static_cast<int>(questions_report_.questions.size())) {
    selected_question_id_.clear();
    send_reply_btn_->setEnabled(false);
    return;
  }
  const auto& q = questions_report_.questions[static_cast<size_t>(row)];
  selected_question_id_ = q.id;
  question_title_->setText(qs(q.title + " (" + q.from + ", " + q.id + ")"));

  std::string body_text = q.body;
  if (!q.answers.empty()) {
    body_text += "\n\n--- Answers ---";
    for (const auto& a : q.answers) {
      body_text += "\n[" + a.ts + "] " + a.from + ": " + a.body;
    }
  }
  question_body_->setPlainText(qs(body_text));

  for (const auto& opt : q.options) {
    const QString label = opt.label.empty() ? qs(opt.key)
                                            : qs("(" + opt.key + ") " + opt.label);
    auto* btn = new QPushButton(label, this);
    const std::string key = opt.key;
    connect(btn, &QPushButton::clicked, this, [this, key] { submit_answer(key); });
    options_row_->addWidget(btn);
    option_buttons_.push_back(btn);
  }
  send_reply_btn_->setEnabled(true);
}

void BusWidget::submit_answer(const std::string& option_key) {
  if (selected_question_id_.empty()) return;
  const std::string note = reply_edit_->text().trimmed().toStdString();
  if (option_key.empty() && note.empty()) {
    answer_status_->setText("Enter a reply or click an option button.");
    return;
  }
  if (answer_handler_) {
    answer_handler_(selected_question_id_, option_key, note);
    reply_edit_->clear();
    answer_status_->setText(qs("Answered " + selected_question_id_ +
                               (option_key.empty() ? "" : " (" + option_key + ")")));
    return;
  }
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  QJsonObject payload;
  payload.insert("reply_to", qs(selected_question_id_));
  if (!option_key.empty()) payload.insert("option", qs(option_key));
  if (!note.empty()) payload.insert("body", qs(note));
  answer_status_->setText("Sending answer…");
  api_->post_json("/bus/answer", payload, [this](const ApiResponse& resp) {
    if (!resp.ok) {
      answer_status_->setText("Answer failed: " + resp.error);
      return;
    }
    reply_edit_->clear();
    answer_status_->setText("Answer recorded on bus.");
    reload();
  });
#endif
}

void BusWidget::render_claims() {
  if (!claims_loaded_) return;
  gpu_table_->setRowCount(static_cast<int>(report_.gpu_slots.size()));
  for (int i = 0; i < static_cast<int>(report_.gpu_slots.size()); ++i) {
    const auto& s = report_.gpu_slots[static_cast<size_t>(i)];
    gpu_table_->setItem(i, 0, cell(QString::number(s.slot), s.stale));
    gpu_table_->setItem(i, 1, cell(s.held ? "held" : "free", s.stale));
    gpu_table_->setItem(i, 2, cell(qs(s.holder), s.stale));
    gpu_table_->setItem(
        i, 3, cell(s.held ? qs(s.since + " (" + format_age(s.age_minutes) + ")") : "", s.stale));
    gpu_table_->setItem(i, 4, cell(qs(s.title), s.stale));
  }

  claims_table_->setRowCount(static_cast<int>(report_.open_claims.size()));
  for (int i = 0; i < static_cast<int>(report_.open_claims.size()); ++i) {
    const auto& c = report_.open_claims[static_cast<size_t>(i)];
    claims_table_->setItem(i, 0, cell(qs(c.ts) + (c.time_known ? "" : " (date only)"), c.stale));
    claims_table_->setItem(
        i, 1, cell(qs(format_age(c.age_minutes)) + (c.stale ? " STALE" : ""), c.stale));
    claims_table_->setItem(i, 2, cell(qs(c.agent_label.empty() ? c.agent : c.agent_label), c.stale));
    claims_table_->setItem(i, 3, cell(qs(slots_text(c.gpu_slot_ids)), c.stale));
    claims_table_->setItem(i, 4, cell(qs(c.title), c.stale));
    claims_table_->setItem(i, 5, cell(QString::number(c.line), c.stale));
  }
}

void BusWidget::render_feed() {
  feed_summary_->setText(qs(feed_summary_line(feed_report_)));
  feed_table_->setRowCount(static_cast<int>(feed_report_.events.size()));
  for (int i = 0; i < static_cast<int>(feed_report_.events.size()); ++i) {
    const auto& ev = feed_report_.events[static_cast<size_t>(i)];
    feed_table_->setItem(i, 0, cell(qs(ev.when)));
    feed_table_->setItem(i, 1, cell(qs(ev.kind)));
    feed_table_->setItem(i, 2, cell(qs(ev.agent)));
    feed_table_->setItem(i, 3, cell(qs(ev.task)));
    feed_table_->setItem(i, 4, cell(qs(ev.title)));
    feed_table_->setItem(i, 5, cell(QString::number(ev.line)));
  }
  if (!feed_report_.events.empty()) {
    const int last = static_cast<int>(feed_report_.events.size()) - 1;
    feed_table_->selectRow(last);
    render_selected_feed_event(last);
  } else {
    feed_body_->clear();
  }
}

void BusWidget::render_selected_feed_event(int row) {
  if (row < 0 || row >= static_cast<int>(feed_report_.events.size())) {
    feed_body_->clear();
    return;
  }
  const auto& ev = feed_report_.events[static_cast<size_t>(row)];
  feed_body_->setPlainText(qs(ev.body.empty() ? ev.title : ev.body));
}

BusScreen::BusScreen(QWidget* parent) { widget_ = new BusWidget(parent); }

rp::dashboard::ScreenDescriptor BusScreen::descriptor() const {
  return {"bus", "Agent Bus", "Command & Telemetry",
          "Board, waiting questions (answer in place), claims & GPU slots, and raw feed"};
}

void BusScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void BusScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }

}  // namespace rp::dashboard::bus
