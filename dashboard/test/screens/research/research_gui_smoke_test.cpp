// Offscreen GUI smoke test for the Research screen. A tiny in-process fake
// control server (QTcpServer) serves the committed JSON fixtures and generated
// PNGs per the research API contract, so the whole client path runs: lists,
// detail, filters, append forms (incl. server errors), run-cell jump, async
// image tiles, T1 PUT, compare, launch (503 and 202), job poll and cancel,
// Ctrl+K commands, and the Graphs hook. Round 11m: lineage tree, leaderboard,
// queue watcher (incl. ComfyUI 503 and cancel), sweep launch and "Add to
// journal…".

#include <QApplication>
#include <QBuffer>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QElapsedTimer>
#include <QFile>
#include <QHeaderView>
#include <QImage>
#include <QLabel>
#include <QListWidget>
#include <QTextEdit>
#include <QPushButton>
#include <QTabWidget>
#include <QTableWidget>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimer>
#include <QTreeWidget>
#include <QUrl>
#include <QUrlQuery>

#include <cstdlib>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "ui/frame/screen_status_strip.hpp"
#include "support/isolated_settings.hpp"
#include "screens/research/register.hpp"
#include "screens/research/research_insights_panels.hpp"
#include "screens/research/research_journals_panel.hpp"
#include "screens/research/research_net.hpp"
#include "screens/research/research_runs_panel.hpp"
#include "screens/research/research_screen.hpp"

using namespace rp::dashboard::research;

namespace {

int g_checks = 0;

void expect(bool cond, const std::string& msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

bool wait_until(const std::function<bool()>& pred, int ms = 5000) {
  QElapsedTimer t;
  t.start();
  while (!pred()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  return true;
}

QByteArray fixture(const QString& name) {
  QFile f(QStringLiteral(RP_RESEARCH_FIXTURE_DIR) + "/" + name);
  if (!f.open(QIODevice::ReadOnly)) {
    std::cerr << "missing fixture " << name.toStdString() << "\n";
    std::exit(2);
  }
  return f.readAll();
}

struct Request {
  QByteArray method;
  QString path;
  QUrlQuery query;
  QByteArray body;
};

class FakeControl : public QObject {
 public:
  FakeControl() {
    server_.listen(QHostAddress::LocalHost, 0);
    QObject::connect(&server_, &QTcpServer::newConnection, this, [this]() {
      while (QTcpSocket* s = server_.nextPendingConnection()) {
        QObject::connect(s, &QTcpSocket::readyRead, this, [this, s]() { on_data(s); });
        QObject::connect(s, &QTcpSocket::disconnected, s, &QObject::deleteLater);
      }
    });
    QImage img(64, 36, QImage::Format_RGB32);
    img.fill(QColor(120, 60, 160));
    QBuffer buf(&png_);
    buf.open(QIODevice::WriteOnly);
    img.save(&buf, "PNG");
  }

  QString url() const { return QStringLiteral("http://127.0.0.1:%1").arg(server_.serverPort()); }

  bool comfy_down = false;
  bool lock_held = true;
  QByteArray jobs_list = "{\"jobs\":[]}";
  std::vector<Request> log;
  int image_requests = 0;

  int count(const QByteArray& method, const QString& prefix) const {
    int n = 0;
    for (const auto& r : log) n += (r.method == method && r.path.startsWith(prefix)) ? 1 : 0;
    return n;
  }
  const Request* last(const QByteArray& method, const QString& prefix) const {
    for (auto it = log.rbegin(); it != log.rend(); ++it) {
      if (it->method == method && it->path.startsWith(prefix)) return &*it;
    }
    return nullptr;
  }

 private:
  void on_data(QTcpSocket* s) {
    QByteArray& buf = pending_[s];
    buf += s->readAll();
    const int hdr_end = buf.indexOf("\r\n\r\n");
    if (hdr_end < 0) return;
    const QList<QByteArray> lines = buf.left(hdr_end).split('\n');
    int content_length = 0;
    for (const auto& l : lines) {
      if (l.toLower().startsWith("content-length:")) content_length = l.mid(15).trimmed().toInt();
    }
    if (buf.size() < hdr_end + 4 + content_length) return;
    const QList<QByteArray> first = lines.value(0).trimmed().split(' ');
    Request req;
    req.method = first.value(0);
    const QUrl u(QString::fromUtf8(first.value(1)));
    req.path = u.path();
    req.query = QUrlQuery(u);
    req.body = buf.mid(hdr_end + 4, content_length);
    pending_.remove(s);
    log.push_back(req);
    int status = 200;
    QByteArray type = "application/json";
    const QByteArray body = route(req, status, type);
    QByteArray resp = "HTTP/1.1 " + QByteArray::number(status) + " X\r\nContent-Type: " + type +
                      "\r\nContent-Length: " + QByteArray::number(body.size()) +
                      "\r\nConnection: close\r\n\r\n" + body;
    s->write(resp);
    s->flush();
    s->disconnectFromHost();
  }

  QByteArray job(const QString& id, const QString& status, const QString& name) {
    return QStringLiteral(
               "{\"job\":{\"id\":\"%1\",\"status\":\"%2\",\"name\":\"%3\",\"log_tail\":"
               "[\"line a\",\"line b\"],\"started\":1,\"ended\":null,\"result\":null}}")
        .arg(id, status, name)
        .toUtf8();
  }

  QByteArray route(const Request& r, int& status, QByteArray& type) {
    const QString p = r.path;
    if (r.method == "GET" && p == "/research/journals") return fixture("journals.json");
    if (r.method == "GET" && p == "/research/journals/comfyui-style-recreation") {
      return fixture("journal_comfyui_style_recreation.json");
    }
    if (p == "/research/journals/journal-demo")
      return R"({"id":"journal-demo","briefing":{
        "metrics":[{"title":"Scores","columns":["Sample","Width","Distance"],"rows":[["A","0.3","-1.0"]]}],
        "queue":[{"columns":["ID","Gate"],"rows":[["Q1","First gate"],["Q2","Second gate"]]}],
        "figures":[{"path":"docs/deck/assets/chart.png","digest":"0123456789ab","caption":"Edge comparison"}],
        "notes":[{"title":"What worked","markdown":"Measured widths"}]}})";
    if (p == "/research/journals/journal-demo/figures/0123456789ab") {
      type = "image/png";
      return png_;
    }
    if (r.method == "POST" && p.endsWith("/rows")) {
      if (r.body.contains("\"id\":\"dup_server\"")) {
        status = 409;
        return fixture("error_409.json");
      }
      status = 201;
      return "{\"row\":{}}";
    }
    if (r.method == "POST" && p.endsWith("/sessions")) {
      status = 201;
      return "{\"session\":{}}";
    }
    if (r.method == "GET" && p == "/research/runs") return fixture("runs.json");
    if (r.method == "GET" && p == "/research/runs/jobs") return jobs_list;
    if (r.method == "GET" && p == "/research/runs/lineage") return fixture("lineage.json");
    if (r.method == "GET" && p == "/research/gpu-lock") {
      return lock_held ? "{\"lock\":\"held\"}" : "{\"lock\":\"free\"}";
    }
    if (r.method == "GET" && p == "/research/comfy/queue") {
      if (comfy_down) {
        status = 503;
        return "{\"error\":\"ComfyUI is not answering at http://127.0.0.1:8188/queue (URLError)\"}";
      }
      return fixture("comfy_queue.json");
    }
    if (r.method == "POST" && p == "/research/runs/sweep") {
      status = 202;
      return "{\"jobs\":[{\"id\":\"sweep-1\",\"status\":\"queued\",\"name\":\"_agent_claude_sw_1\"},"
             "{\"id\":\"sweep-2\",\"status\":\"queued\",\"name\":\"_agent_claude_sw_2\"},"
             "{\"id\":\"sweep-3\",\"status\":\"queued\",\"name\":\"_agent_claude_sw_3\"}]}";
    }
    if (r.method == "POST" && p == "/research/runs") {
      if (comfy_down) {
        status = 503;
        return fixture("error_503.json");
      }
      ++launches_;
      status = 202;
      return job(QStringLiteral("job-%1").arg(launches_), "queued", "_agent_claude_smoke");
    }
    if (p.startsWith("/research/runs/jobs/")) {
      const QString rest = p.mid(QStringLiteral("/research/runs/jobs/").size());
      if (r.method == "POST" && rest.endsWith("/cancel")) {
        const QString id = rest.left(rest.size() - 7);
        cancelled_.insert(id.toStdString());
        return job(id, "cancelled", "_agent_claude_smoke");
      }
      const bool c = cancelled_.count(rest.toStdString()) > 0;
      return job(rest, c ? "cancelled" : "done", "_agent_claude_smoke");
    }
    if (r.method == "GET" && p == "/research/runs/t1-batch") {
      return R"({"shot":"dev3_gym","seed":101,"file":"dev3_gym_s101.png","count":2,)"
             R"("already_checked":0,"would_mark":2,"images":[)"
             R"({"run":"run_left","file":"dev3_gym_s101.png","checked":false},)"
             R"({"run":"run_right","file":"dev3_gym_s101.png","checked":false}]})";
    }
    if (r.method == "POST" && p == "/research/runs/t1-batch") {
      return R"({"batch_id":"12345678-1234-1234-1234-1234567890ab","shot":"dev3_gym",)"
             R"("seed":101,"file":"dev3_gym_s101.png","count":2,"already_checked":0,)"
             R"("marked":2,"images":[]})";
    }
    if (r.method == "POST" && p == "/research/runs/t1-batch/undo") {
      return R"({"batch_id":"12345678-1234-1234-1234-1234567890ab","undone":true,"restored":2})";
    }
    if (p.startsWith("/research/runs/")) {
      QString rest = p.mid(QStringLiteral("/research/runs/").size());
      if (rest.endsWith("/image")) {
        ++image_requests;
        type = "image/png";
        return png_;
      }
      if (r.method == "PUT" && rest.endsWith("/t1")) return r.body;
      if (rest.endsWith("/graph")) {
        return "{\"3\": {\"class_type\": \"KSampler\", \"inputs\": {\"seed\": 101, \"model\": [\"4\", 0]}},"
               " \"4\": {\"class_type\": \"CheckpointLoaderSimple\", \"inputs\": {\"ckpt_name\": \"placeholder.safetensors\"}}}";
      }
      if (r.method == "GET") {
        QByteArray d = fixture("run_detail.json");
        d.replace("\"name\": \"_agent_claude_d3n_neg_calm\"",
                  "\"name\": \"" + QUrl::fromPercentEncoding(rest.toUtf8()).toUtf8() + "\"");
        return d;
      }
    }
    status = 404;
    return "{\"error\":\"not found\"}";
  }

  QTcpServer server_;
  QHash<QTcpSocket*, QByteArray> pending_;
  QByteArray png_;
  int launches_ = 0;
  std::set<std::string> cancelled_;
};

int find_visible_row(JournalsPanel* jp, const std::string& id) {
  const auto& rows = jp->visible_rows();
  for (int i = 0; i < static_cast<int>(rows.size()); ++i) {
    if (rows[i].id == id) return i;
  }
  return -1;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  FakeControl fake;

  auto screen = create_research_screen();
  expect(screen != nullptr && screen->descriptor().id == "research", "ResearchScreen registered");
  auto* w = dynamic_cast<ResearchWidget*>(screen->widget());
  expect(w != nullptr, "ResearchWidget cast");
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url(fake.url().toStdString()).url, {}});
  w->set_api_client(&api);
  w->resize(1500, 950);
  w->show();

  // Ctrl+K commands.
  auto cmds = screen->commands();
  auto find_cmd = [&cmds](const std::string& label) -> rp::dashboard::ScreenCommand* {
    for (auto& c : cmds) {
      if (c.label == label) return &c;
    }
    return nullptr;
  };
  expect(find_cmd("Research: open journal") && find_cmd("Research: add result") &&
             find_cmd("Research: launch experiment"),
         "three Research Ctrl+K commands");

  // Graphs placeholder + hook.
  auto* tabs = w->tabs();
  expect(tabs->count() == 4 && tabs->tabText(2) == "Graphs" && tabs->tabText(3) == "Bench Lab",
         "four tabs (Bench Lab last)");
// register.cpp wires the graph editor in when it is built; otherwise the
  // placeholder stays. Either way the tab holds a widget.
  expect(tabs->widget(2) != nullptr, "graphs tab present");

  // --- journals -------------------------------------------------------------
  JournalsPanel* jp = w->journals();
  RunsPanel* rp_ = w->runs();
  screen->on_activated({"research", {}});
  const bool loaded_ok = wait_until([&] { return jp->detail().id == "comfyui-style-recreation"; });
  if (!loaded_ok) {
    std::cerr << "requests seen: " << fake.log.size() << " strip: "
              << jp->status_strip()->text().toStdString() << "\n";
    for (const auto& r : fake.log) std::cerr << "  " << r.method.toStdString() << " " << r.path.toStdString() << "\n";
  }
  expect(loaded_ok,
         "journal list + first journal loaded from the fake server");
  expect(jp->journals().size() == 2, "two journals listed");
  expect(wait_until([&] { return rp_->runs().size() == 5; }), "runs loaded");
  expect(jp->visible_rows().size() == 42 && jp->table()->rowCount() == 42, "42 table rows");

  auto* table = jp->table();
  const int g = find_visible_row(jp, "g_cfg30");
  expect(g >= 0, "g_cfg30 row visible");
  const QColor dev_fg = table->item(g, static_cast<int>(RowColumn::Dev))->foreground().color();
  const QColor eval_fg = table->item(g, static_cast<int>(RowColumn::Eval))->foreground().color();
  expect(dev_fg.red() > dev_fg.green() && eval_fg.green() > eval_fg.red(),
         "negative DEV delta red, positive EVAL delta green");
  expect(table->item(g, static_cast<int>(RowColumn::Id))->background().color().alpha() > 0,
         "candidate row highlighted");
  const int drop_row = find_visible_row(jp, "g_cfg45");
  expect(table->item(drop_row, 0)->background().style() == Qt::NoBrush, "drop row not highlighted");
  expect(table->item(g, static_cast<int>(RowColumn::Eval))->text() == "0.6868 (+0.0200)",
         "markdown stripped from score cell");

  RowFilter f;
  f.verdict = "candidate";
  jp->set_filter(f);
  expect(jp->visible_rows().size() == 5 && table->rowCount() == 5, "verdict filter");
  f = {};
  f.base = "c3";
  f.text = "refstyle";
  jp->set_filter(f);
  expect(jp->visible_rows().size() == 2, "base + text filter");
  jp->set_filter(RowFilter{});
  jp->sort_by(RowColumn::Eval, false);
  expect(jp->visible_rows().front().id == "g_cfg30", "sort EVAL desc");
  table->horizontalHeader()->sectionClicked(static_cast<int>(RowColumn::Eval));
  expect(jp->visible_rows().front().id == "j13", "header click toggles to EVAL asc");

  // Add-result form: locked note, local validation, server 409, success.
  w->add_result();
  expect(w->current_tab() == ResearchWidget::JournalsTab && jp->inner_tabs()->currentIndex() == 2,
         "Ctrl+K add result opens the Append form");
  auto* vc = jp->verdict_combo();
  const int locked_idx = vc->findData("locked");
  expect(locked_idx >= 0 && vc->itemText(locked_idx).contains("overseer decides"),
         "locked option carries the overseer note");
  vc->setCurrentIndex(locked_idx);
  expect(!jp->locked_note()->isHidden(), "locked note shown when locked picked");
  vc->setCurrentIndex(vc->findData("pending"));
  expect(jp->locked_note()->isHidden(), "locked note hidden otherwise");

  jp->fill_add_result(AddRowForm{});
  jp->submit_add_result();
  expect(jp->add_result_message().contains("ID is required"), "local validation inline");
  AddRowForm row;
  row.id = "g_cfg30";
  row.base = "c3";
  row.shots = "all";
  row.change = "dup";
  row.verdict = "pending";
  row.run = "_agent_claude_x";
  jp->fill_add_result(row);
  jp->submit_add_result();
  expect(jp->add_result_message().contains("already exists"), "duplicate caught locally");
  const int posts_before = fake.count("POST", "/research/journals/");
  row.id = "dup_server";
  jp->fill_add_result(row);
  jp->submit_add_result();
  expect(wait_until([&] { return jp->add_result_message().contains("409"); }),
         "server 409 shown inline");
  expect(jp->add_result_message().contains("duplicate row id"), "server error text shown");
  bool appended = false;
  QObject::connect(jp, &JournalsPanel::row_appended, [&](const QString&) { appended = true; });
  row.id = "g_cfg30b";
  row.change = "`cfg` 3.0 on seeds 303/404";
  jp->fill_add_result(row);
  jp->submit_add_result();
  expect(wait_until([&] { return appended; }), "row appended (201)");
  const Request* rowpost = fake.last("POST", "/research/journals/");
  expect(rowpost && rowpost->path == "/research/journals/comfyui-style-recreation/rows" &&
             rowpost->body.contains("\"session_anchor\"") &&
             rowpost->body.contains("\"dev\":\"\xe2\x80\x94\""),
         "row POST body: anchor + em dash for blank DEV");
  expect(fake.count("POST", "/research/journals/") == posts_before + 2, "two row POSTs sent");

  bool sess_ok = false;
  QObject::connect(jp, &JournalsPanel::session_appended, [&](const QString&) { sess_ok = true; });
  jp->fill_new_session({"2026-12-01", "Seed re-check (smoke)", "notes"});
  jp->submit_new_session();
  expect(wait_until([&] { return sess_ok; }), "session inserted (201)");
  expect(fake.last("POST", "/research/journals/")->body.contains("\"date\":\"2026-12-01\""),
         "session POST body");

  // Run cell -> Runs tab with that run selected.
  jp->set_filter(RowFilter{});
  expect(wait_until([&] { return jp->visible_rows().size() >= 42; }), "rows after reload");
  const int g2 = find_visible_row(jp, "g_cfg30");
  table->cellClicked(g2, static_cast<int>(RowColumn::Run));
  expect(w->current_tab() == ResearchWidget::RunsTab, "Run cell switches to Runs tab");
  expect(rp_->selected_run() == "_agent_claude_g_cfg30", "clicked run selected");
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_g_cfg30"; }),
         "run detail loaded after jump");

  // --- runs ------------------------------------------------------------------
  RunFilter rf;
  rf.agent = "codex";
  rp_->set_filter(rf);
  expect(rp_->visible_runs().size() == 1, "agent filter");
  rf = {};
  rf.text = "neg_calm";
  rp_->set_filter(rf);
  expect(rp_->visible_runs().size() == 1 && rp_->run_table()->item(0, 7)->text() == "⚠",
         "search filter + T1 warning badge");
  rp_->set_filter(RunFilter{});

  rp_->select_run("_agent_claude_d3n_neg_calm");
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_d3n_neg_calm"; }),
         "select run loads detail");
  expect(rp_->notes_text().contains("deleted"), "T1 note shown");
  expect(rp_->metrics_table()->rowCount() == 5, "metrics: composite + 4 components");
  expect(rp_->metrics_table()->horizontalHeaderItem(0)->text().contains("base"), "base vs run");
  expect(rp_->image_tile_count() == 8 * 5, "8 shots x (OG + 2 base + 2 run) tiles");
  expect(wait_until([&] { return rp_->loaded_image_count() >= 40; }, 10000),
         "all 40 tiles loaded asynchronously");
  expect(rp_->t1_checkbox_count() == 1, "T1 box only under newly rendered images");
  bool t1_saved = false;
  QObject::connect(rp_, &RunsPanel::t1_saved, [&](const QString&, bool) { t1_saved = true; });
  expect(rp_->toggle_t1("dev3_gym_s101.png", false), "toggle T1 box");
  expect(wait_until([&] { return t1_saved; }), "T1 PUT saved");
  const Request* put = fake.last("PUT", "/research/runs/");
  expect(put && put->path == "/research/runs/_agent_claude_d3n_neg_calm/t1" &&
             put->body == "{\"dev3_gym_s101.png\":false}",
         "T1 PUT body");
  expect(rp_->t1_batch_button_count() == rp_->t1_checkbox_count(),
         "a mark-across-runs button sits on every T1-checked tile");
  expect(rp_->trigger_t1_batch("dev3_gym_s101.png"), "tile button opens the shot+seed dialog");
  expect(wait_until([&] { return rp_->t1_batch_dialog() != nullptr; }), "confirm dialog opens");
  {
    QDialog* batch = rp_->t1_batch_dialog();
    expect(batch && batch->objectName() == "researchT1BatchDialog" && batch->isVisible(),
           "dialog is the T1 batch confirm");
    auto* summary = batch->findChild<QLabel*>("researchT1BatchSummary");
    expect(summary && summary->text().contains("2"), "dialog shows the image count");
    const Request* preview = fake.last("GET", "/research/runs/t1-batch");
    expect(preview && preview->query.queryItemValue("shot") == "dev3_gym" &&
               preview->query.queryItemValue("seed") == "101",
           "preview is a GET with shot and seed");
    const int posts_before = fake.count("POST", "/research/runs/t1-batch");
    auto* confirm = batch->findChild<QPushButton*>("researchT1BatchConfirm");
    expect(confirm && confirm->isEnabled(), "confirm is enabled when images would be marked");
    if (confirm) confirm->click();
    expect(wait_until([&] { return fake.count("POST", "/research/runs/t1-batch") == posts_before + 1; }),
           "confirm posts the batch");
    expect(wait_until([&] { return rp_->last_t1_batch_id() == "12345678-1234-1234-1234-1234567890ab"; }),
           "batch id kept for undo");
    expect(rp_->t1_batch_undo_button() && rp_->t1_batch_undo_button()->isEnabled(),
           "header Undo last T1 batch is enabled");
    rp_->t1_batch_undo_button()->click();
    expect(wait_until([&] { return fake.last("POST", "/research/runs/t1-batch/undo") != nullptr; }),
           "undo posts the batch id");
    expect(wait_until([&] { return rp_->last_t1_batch_id().isEmpty(); }), "undo clears the stored batch");
    if (rp_->t1_batch_dialog()) rp_->t1_batch_dialog()->close();
  }
  const Request* img = fake.last("GET", "/research/runs/_agent_claude_d3n_neg_calm/image");
  expect(img && !img->query.queryItemValue("set").isEmpty(), "image route carries set=");

  // Open graph: fetches the run's API-format graph and hands it to the Graphs tab.
  {
    auto* gbtn = rp_->findChild<QPushButton*>("researchOpenGraph");
    expect(gbtn && gbtn->isVisibleTo(rp_), "Open graph button shown when the run has graphs");
    QByteArray got;
    QString got_name;
    QObject::connect(rp_, &RunsPanel::graph_requested, rp_, [&](const QByteArray& j, const QString& n) {
      got = j;
      got_name = n;
    });
    if (gbtn) gbtn->click();
    expect(wait_until([&] { return !got.isEmpty(); }), "graph fetched");
    const Request* g = fake.last("GET", "/research/runs/_agent_claude_d3n_neg_calm/graph");
    expect(g && g->query.queryItemValue("file") == "dev3_gym_s101.json", "graph route carries file=");
    expect(got.contains("KSampler") && got_name.endsWith("dev3_gym_s101.json"), "graph payload + name");
  }

  rp_->set_compare("_agent_claude_g_cfg30");
  expect(wait_until([&] {
           return rp_->metrics_table()->horizontalHeaderItem(1)->text().contains("g_cfg30");
         }),
         "compare two runs side by side");
  expect(rp_->image_tile_count() == 40, "compare grid keeps 5 tiles per shot");
  rp_->set_compare(QString());

  // --- launch ------------------------------------------------------------------
  w->launch_experiment();
  LaunchDialog* dlg = rp_->launch_dialog();
  expect(dlg && dlg->isVisible() && w->current_tab() == ResearchWidget::RunsTab,
         "Ctrl+K launch opens the dialog");
  LaunchForm lf;
  lf.name = "../bad";
  lf.agent = "claude";
  lf.base = "_agent_claude_c3_d4a_d5a";
  lf.shots = "all";
  lf.edit = "w['cfg']=3.0";
  const int launches_before = fake.count("POST", "/research/runs");
  dlg->set_form(lf);
  dlg->submit();
  expect(!dlg->error_text().isEmpty() && fake.count("POST", "/research/runs") == launches_before,
         "invalid launch blocked locally");
  lf.name = "smoke";
  lf.shots = "dev3_gym,dev5_cheer_stand";
  dlg->set_form(lf);
  expect(dlg->form().shots == "dev3_gym,dev5_cheer_stand", "shot checkboxes round-trip");
  fake.comfy_down = true;
  dlg->submit();
  expect(wait_until([&] { return dlg->error_text().contains("ComfyUI is down"); }),
         "503 shows 'ComfyUI is down' in the dialog");
  expect(dlg->isVisible(), "dialog stays open on 503");
  fake.comfy_down = false;
  dlg->submit();
  expect(wait_until([&] { return rp_->job_id() == "job-1"; }), "202 shows the job");
  expect(!dlg->isVisible(), "dialog closes after launch");
  expect(rp_->job_status_text().contains("queued"), "queued status shown");
  const Request* lp = fake.last("POST", "/research/runs");
  expect(lp && lp->body.contains("\"shots\":\"dev3_gym,dev5_cheer_stand\"") &&
             lp->body.contains("\"agent\":\"claude\""),
         "launch POST body");
  rp_->cancel_job();
  expect(wait_until([&] { return rp_->job_status_text().contains("cancelled"); }),
         "cancel shows cancelled");

  w->launch_experiment();
  lf.name = "smoke2";
  dlg->set_form(lf);
  dlg->submit();
  expect(wait_until([&] { return rp_->job_id() == "job-2"; }), "second launch");
  expect(wait_until([&] { return rp_->job_status_text().contains("done"); }, 6000),
         "job polled to done");

  // --- round 11m: lineage, leaderboard, queue watcher, sweep, add to journal --
  // The finished job reloads the runs and selects its run; let that settle first.
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_smoke"; }), "finished job's run selected");
  expect(wait_until([&] { return rp_->lineage_nodes().size() == 12; }), "lineage loaded with the runs");
  auto* side = rp_->side_tabs();
  expect(side && side->count() == 4 && side->tabText(1) == "Lineage" && side->tabText(2) == "Leaderboard" &&
             side->tabText(3) == "Queue",
         "four side views next to the run list");
  rp_->show_side_view(RunsPanel::LineageSide);
  LineageView* lv = rp_->lineage_view();
  expect(lv->isVisible() && lv->tree()->topLevelItemCount() == 3, "three lineage roots");
  QTreeWidgetItem* c3_item = lv->item_for("_agent_claude_c3_d4a_d5a");
  expect(c3_item && c3_item->parent() &&
             c3_item->parent()->data(0, Qt::UserRole + 1).toString() == "_dev8_t1_baseline_v2_20261130" &&
             c3_item->childCount() == 4,
         "c3 sits under the v2 baseline with its four children");
  expect(c3_item->text(4) == "candidate" && c3_item->foreground(4).color() == QColor("#f39c12") &&
             c3_item->background(0).color().alpha() > 0,
         "candidate verdict coloured");
  expect(c3_item->text(2) == "0.7549 (+0.0041)", "node shows DEV with Δ vs base: " + c3_item->text(2).toStdString());
  QTreeWidgetItem* g30_item = lv->item_for("_agent_claude_g_cfg30");
  expect(g30_item && g30_item->foreground(2).color().red() > g30_item->foreground(2).color().green(),
         "negative DEV delta red in the tree");
  lv->tree()->itemClicked(g30_item, 0);
  expect(rp_->selected_run() == "_agent_claude_g_cfg30", "lineage click selects the run in the browser");
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_g_cfg30"; }), "lineage click loads detail");

  rp_->show_side_view(RunsPanel::LeaderboardSide);
  LeaderboardView* lb = rp_->leaderboard_view();
  expect(lb->visible_rows().size() == 12 && lb->table()->rowCount() == 12, "leaderboard lists every run");
  expect(lb->visible_rows().front().name == "_agent_claude_g_cfg30", "leaderboard defaults to EVAL desc");
  lb->table()->horizontalHeader()->sectionClicked(static_cast<int>(BoardColumn::DevDelta));
  expect(lb->visible_rows().front().name == "_agent_claude_c3_d4a_d5a", "header click sorts by Δ DEV desc");
  int x1_row = -1;
  for (int i = 0; i < lb->table()->rowCount(); ++i) {
    if (lb->table()->item(i, 0)->data(Qt::UserRole + 1).toString() == "_agent_x1_t1_cfg50_s4") x1_row = i;
  }
  expect(x1_row >= 0 &&
             lb->table()->item(x1_row, static_cast<int>(BoardColumn::Seeds))->text() == "303/404/505/606" &&
             lb->table()->item(x1_row, static_cast<int>(BoardColumn::Seeds))->foreground().color() ==
                 QColor("#f39c12"),
         "other seeds shown in amber");
  auto* seeds_combo = lb->findChild<QComboBox*>("researchBoardSeeds");
  seeds_combo->setCurrentIndex(seeds_combo->findData(1));
  expect(lb->visible_rows().size() == 11, "only 101/202 filter");
  seeds_combo->setCurrentIndex(seeds_combo->findData(0));
  auto* verdict_combo = lb->findChild<QComboBox*>("researchBoardVerdict");
  verdict_combo->setCurrentIndex(verdict_combo->findData("drop"));
  expect(lb->visible_rows().size() == 2, "verdict filter (drop)");
  LeaderboardFilter lbf;
  lbf.agent = "co";
  lb->set_filter(lbf);
  expect(lb->visible_rows().size() == 1 && lb->visible_rows()[0].name == "_agent_codex_c3_bikini_frame",
         "agent prefix filter");
  lb->table()->cellClicked(0, 0);
  expect(rp_->selected_run() == "_agent_codex_c3_bikini_frame", "leaderboard click selects the run");
  lb->set_filter(LeaderboardFilter{});

  fake.jobs_list =
      "{\"jobs\":[{\"id\":\"qjob1\",\"status\":\"running\",\"name\":\"_agent_claude_sw_1\",\"log_tail\":[],"
      "\"started\":1,\"ended\":null,\"result\":null},{\"id\":\"qjob0\",\"status\":\"done\",\"name\":"
      "\"_agent_claude_g_cfg30\",\"log_tail\":[],\"started\":1,\"ended\":61,\"result\":{\"dev\":{\"base\":"
      "0.75,\"value\":0.76,\"delta\":0.01},\"eval\":null}}]}";
  rp_->show_side_view(RunsPanel::QueueSide);
  QueueWatcher* qw = rp_->queue_watcher();
  expect(qw->is_polling() && qw->poll_interval_ms() == 2000, "queue watcher polls every 2 s while visible");
  expect(wait_until([&] { return qw->jobs_table()->rowCount() == 2 && qw->comfy_text().contains("1 running"); }),
         "launcher jobs + ComfyUI queue shown");
  expect(wait_until([&] { return qw->gpu_text().startsWith("held"); }), "GPU lock held shown");
  expect(qw->jobs_table()->item(1, 2)->text() == "1:00" && qw->jobs_table()->item(1, 3)->text().contains("+0.0100"),
         "elapsed + result columns");
  qw->jobs_table()->selectRow(1);
  expect(!qw->cancel_button()->isEnabled(), "cancel disabled for a finished job");
  qw->jobs_table()->selectRow(0);
  expect(qw->cancel_button()->isEnabled(), "cancel enabled for a running job");
  const int cancels_before = fake.count("POST", "/research/runs/jobs/qjob1/cancel");
  qw->cancel_button()->click();
  expect(wait_until([&] { return fake.count("POST", "/research/runs/jobs/qjob1/cancel") == cancels_before + 1; }),
         "queue Cancel posts to the overseer cancel route");
  fake.comfy_down = true;
  fake.lock_held = false;
  const int polls_before = fake.count("GET", "/research/comfy/queue");
  expect(wait_until([&] { return fake.count("GET", "/research/comfy/queue") > polls_before + 0; }, 4000),
         "timer polls again within ~2 s");
  expect(wait_until([&] { return qw->comfy_text().contains("not answering") && qw->gpu_text() == "free"; }),
         "ComfyUI 503 + free lock shown");
  fake.comfy_down = false;
  fake.jobs_list = "{\"jobs\":[]}";
  rp_->show_side_view(RunsPanel::ListView);
  expect(!qw->is_polling(), "queue watcher stops polling when hidden");

  // Sweep launch.
  w->launch_experiment();
  LaunchForm sw;
  sw.name = "sw";
  sw.agent = "claude";
  sw.base = "_agent_claude_c3_d4a_d5a";
  sw.shots = "all";
  sw.edit = "w['cfg']={v}";
  dlg->set_form(sw);
  dlg->set_sweep(true);
  dlg->set_sweep_values("3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0");
  const int sweeps_before = fake.count("POST", "/research/runs/sweep");
  dlg->submit();
  expect(dlg->error_text().contains("capped at 12") && fake.count("POST", "/research/runs/sweep") == sweeps_before,
         "13 values refused locally (cap 12)");
  dlg->set_sweep_values("3.0, 3.5, 4.0");
  expect(dlg->preview_text().contains("_agent_claude_sw_3") && dlg->preview_text().contains("w['cfg']=3.5"),
         "sweep preview lists the jobs");
  dlg->submit();
  expect(wait_until([&] { return fake.count("POST", "/research/runs/sweep") == sweeps_before + 1; }),
         "sweep POSTed");
  const Request* swp = fake.last("POST", "/research/runs/sweep");
  expect(swp && swp->body.contains("\"template\":\"w['cfg']={v}\"") &&
             swp->body.contains("\"values\":[\"3.0\",\"3.5\",\"4.0\"]"),
         "sweep body: template + values");
  expect(wait_until([&] { return !dlg->isVisible(); }), "dialog closes after the sweep is queued");
  dlg->set_sweep(false);

  // Add to journal from a run.
  rp_->select_run("_agent_claude_d3n_neg_calm");
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_d3n_neg_calm"; }), "run for journal row");
  auto* add_btn = rp_->findChild<QPushButton*>("researchAddToJournal");
  expect(add_btn && add_btn->isVisibleTo(rp_), "Add to journal… shown in the run detail");
  add_btn->click();
  expect(w->current_tab() == ResearchWidget::JournalsTab && jp->inner_tabs()->currentIndex() == 2,
         "Add to journal… opens the Add result form");
  const AddRowForm pre = jp->add_result_form();
  expect(pre.id == "d3n_neg_calm" && pre.base == "c3" && pre.run == "_agent_claude_d3n_neg_calm",
         "prefill: ID without _agent_claude_, base as journal ID, run");
  expect(pre.dev == "0.7546 (\xe2\x88\x92" "0.0003)" && pre.eval == "0.6740 (+0.0072)",
         "prefill: DEV/EVAL in journal format with U+2212");
  expect(pre.change.find("add_neg") != std::string::npos && pre.verdict.empty(),
         "prefill: change from change.txt, verdict left for the user");
  AddRowForm with_shots = pre;
  with_shots.shots = "dev3_gym";  // the fixture's run detail has no shots field
  jp->fill_add_result(with_shots);
  const int row_posts = fake.count("POST", "/research/journals/");
  jp->submit_add_result();
  expect(jp->add_result_message().contains("Pick a verdict") &&
             fake.count("POST", "/research/journals/") == row_posts,
         "verdict still required");
  w->show_tab(ResearchWidget::RunsTab);

  // Deep link to a side view.
  screen->on_activated({"research", {{"tab", "runs"}, {"view", "leaderboard"}}});
  expect(rp_->side_view() == RunsPanel::LeaderboardSide, "deep link view=leaderboard");
  rp_->show_side_view(RunsPanel::ListView);

  // Ctrl+K open journal.
  find_cmd("Research: open journal")->invoke();
  expect(w->current_tab() == ResearchWidget::JournalsTab, "Ctrl+K open journal");

  // Deep link.
  screen->on_activated({"research", {{"run", "_agent_codex_c3_bikini_frame"}}});
  expect(w->current_tab() == ResearchWidget::RunsTab &&
             rp_->selected_run() == "_agent_codex_c3_bikini_frame",
         "deep link run= selects run");

  // Graphs hook.
  auto* editor = new QLabel("graph editor stand-in");
  static_cast<ResearchScreen*>(screen.get())->set_graphs_widget(editor);
  expect(tabs->widget(2) == editor && w->graphs_widget() == editor, "graphs hook installs widget");
  w->set_graphs_widget(nullptr);
  expect(tabs->widget(2)->findChild<QLabel*>() != nullptr && w->graphs_widget() == nullptr,
         "graphs hook restores placeholder");

  JournalsPanel paper_panel(w->client());
  paper_panel.show();
  paper_panel.select_journal("journal-demo");
  expect(wait_until([&] { return paper_panel.detail().id == "journal-demo"; }), "paper journal opened");
  auto* briefing = qobject_cast<QTabWidget*>(paper_panel.inner_tabs()->currentWidget());
  expect(briefing && briefing->count() == 4, "paper opens on its briefing");
  auto* measure = briefing->findChild<QComboBox*>("paperMeasure");
  expect(measure && measure->count() == 2, "both metric series available");
  measure->setCurrentIndex(1);
  briefing->setCurrentIndex(1);
  expect(wait_until([&] { return fake.count("GET", "/research/journals/journal-demo/figures/") == 1; }),
         "paper figure fetched from its journal");
  auto* thumbnails = briefing->currentWidget()->findChild<QListWidget*>();
  expect(wait_until([&] { return thumbnails && thumbnails->count() == 1 &&
                                !thumbnails->item(0)->icon().isNull(); }), "screened figure decoded");
  briefing->setCurrentIndex(2);
  auto* queue = briefing->currentWidget()->findChild<QListWidget*>();
  queue->setCurrentRow(1);
  expect(briefing->currentWidget()->findChild<QTextEdit*>()->toPlainText().contains("Second gate"),
         "queue selection displays experiment gate");
  briefing->setCurrentIndex(3);
  expect(qobject_cast<QTextEdit*>(briefing->currentWidget())->toPlainText().contains("Measured widths"),
         "paper lessons visible");
  paper_panel.select_journal("comfyui-style-recreation");
  expect(wait_until([&] { return paper_panel.inner_tabs()->count() == 3; }), "switching clears the paper briefing");

  // Error + retry state: point at a dead port.
  rp::dashboard::ApiClient closed_port(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
  w->set_api_client(&closed_port);
  w->reload();
  expect(wait_until([&] {
           return jp->status_strip()->state() ==
                  rp::dashboard::common::ScreenStatusStrip::State::Error;
         }),
         "unreachable server shows the error strip");
  w->set_api_client(&api);
  jp->status_strip()->retry_clicked();
  expect(wait_until([&] {
           return jp->status_strip()->state() !=
                  rp::dashboard::common::ScreenStatusStrip::State::Error;
         }),
         "retry recovers");

  w->client()->wait_for_decodes();
  QApplication::processEvents();
  std::cout << "research_gui_smoke_test: ALL PASS (" << g_checks << " checks)\n";
  return 0;
}
