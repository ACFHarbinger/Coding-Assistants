// Offscreen GUI smoke test for the Research screen. A tiny in-process fake
// control server (QTcpServer) serves the committed JSON fixtures and generated
// PNGs per the research API contract, so the whole client path runs: lists,
// detail, filters, append forms (incl. server errors), run-cell jump, async
// image tiles, SFW PUT, compare, launch (503 and 202), job poll and cancel,
// Ctrl+K commands, and the Graphs hook.

#include <QApplication>
#include <QBuffer>
#include <QCheckBox>
#include <QComboBox>
#include <QElapsedTimer>
#include <QFile>
#include <QHeaderView>
#include <QImage>
#include <QLabel>
#include <QPushButton>
#include <QTabWidget>
#include <QTableWidget>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimer>
#include <QUrl>
#include <QUrlQuery>

#include <cstdlib>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "dashboard/screens/common/screen_status_strip.hpp"
#include "dashboard/testutil/isolated_settings.hpp"
#include "register.hpp"
#include "research_journals_panel.hpp"
#include "research_net.hpp"
#include "research_runs_panel.hpp"
#include "research_screen.hpp"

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
    if (r.method == "GET" && p == "/research/runs/jobs") return "{\"jobs\":[]}";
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
    if (p.startsWith("/research/runs/")) {
      QString rest = p.mid(QStringLiteral("/research/runs/").size());
      if (rest.endsWith("/image")) {
        ++image_requests;
        type = "image/png";
        return png_;
      }
      if (r.method == "PUT" && rest.endsWith("/sfw")) return r.body;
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
  w->set_control_endpoint(fake.url());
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
  expect(tabs->count() == 3 && tabs->tabText(2) == "Graphs", "three tabs");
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
         "search filter + SFW warning badge");
  rp_->set_filter(RunFilter{});

  rp_->select_run("_agent_claude_d3n_neg_calm");
  expect(wait_until([&] { return rp_->detail().name == "_agent_claude_d3n_neg_calm"; }),
         "select run loads detail");
  expect(rp_->notes_text().contains("deleted"), "SFW note shown");
  expect(rp_->metrics_table()->rowCount() == 5, "metrics: composite + 4 components");
  expect(rp_->metrics_table()->horizontalHeaderItem(0)->text().contains("base"), "base vs run");
  expect(rp_->image_tile_count() == 8 * 5, "8 shots x (OG + 2 base + 2 run) tiles");
  expect(wait_until([&] { return rp_->loaded_image_count() >= 40; }, 10000),
         "all 40 tiles loaded asynchronously");
  expect(rp_->sfw_checkbox_count() == 1, "SFW box only under newly rendered images");
  bool sfw_saved = false;
  QObject::connect(rp_, &RunsPanel::sfw_saved, [&](const QString&, bool) { sfw_saved = true; });
  expect(rp_->toggle_sfw("dev3_gym_s101.png", false), "toggle SFW box");
  expect(wait_until([&] { return sfw_saved; }), "SFW PUT saved");
  const Request* put = fake.last("PUT", "/research/runs/");
  expect(put && put->path == "/research/runs/_agent_claude_d3n_neg_calm/sfw" &&
             put->body == "{\"dev3_gym_s101.png\":false}",
         "SFW PUT body");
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

  // Error + retry state: point at a dead port.
  w->set_control_endpoint("http://127.0.0.1:1");
  w->reload();
  expect(wait_until([&] {
           return jp->status_strip()->state() ==
                  rp::dashboard::common::ScreenStatusStrip::State::Error;
         }),
         "unreachable server shows the error strip");
  w->set_control_endpoint(fake.url());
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
